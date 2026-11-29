"""Kalyeah Stylized VALORANT Foliage & Tree Prep Tool (Blender 5.2.2 LTS, v4.0.0).

Zero external pip dependencies (pure bpy + bmesh + mathutils + numpy).
Automates the three mobile TBDR foliage laws required by Kalyeah_Foliage_WindCard_URP.shader:
  1. Tight Leaf-Card Alpha Coverage Check (< 20% dead alpha):
     Rasterizes every UV-mapped foliage triangle onto the linked alpha texture in pure NumPy
     and enforces dead_alpha_pct <= 20.0% to eliminate mobile TBDR quad overdraw waste.
  2. Spherical Canopy Dome Custom Normal Transfer:
     Computes soft bottom-biased spherical canopy normals and applies them via Blender 5.2
     mesh.normals_split_custom_set() (zero deprecated use_auto_smooth!) so foliage cards read
     as cohesive painterly VALORANT cloud-like volumes instead of dark sharp X-planes.
  3. Vertex-Color Wind-Weight Baker (Color Attribute 'Color', BYTE_COLOR, CORNER):
       - R = Branch Phase (deterministic per-island hash in [0, 1] for async branch sway)
       - G = Tip Flutter (radial distance from stem/canopy core + UV tip bias in [0, 1])
       - B = Trunk Sway (normalized world height^1.6, locked to 0.0 at ground roots)
       - A = Canopy AO (inner-crown ambient occlusion gradient [0.28, 1.0])

Usage (Headless):
  blender -b tree.blend --factory-startup --python-exit-code 1 \
    -P kalyeah_foliage_prep.py -- --canopy SM_Tree_Canopy --trunk SM_Tree_Trunk \
    --alpha-image ./T_LeafCard_BaseMap.png --save tree_prepped.blend --out-json foliage_qa.json
"""

import argparse
import hashlib
import json
import math
import os
import sys
from collections import deque

try:
    import bpy  # noqa: F401
except ImportError:
    raise SystemExit((__doc__ or "") + "\nThis script runs inside Blender 5.2.2 LTS. See Usage above.")
import bmesh
import bpy
import numpy as np
from mathutils import Vector

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC_PATH = os.path.join(SKILL_DIR, "resources", "kalyeah_spec.json")


def load_spec(spec_path=SPEC_PATH):
    with open(spec_path, "r", encoding="utf-8") as f:
        return json.load(f)


def _find_alpha_image(mesh_ob, explicit_path=""):
    """Load explicit PNG or locate BaseColor/Alpha TEX_IMAGE node on mesh_ob."""
    if explicit_path and os.path.exists(explicit_path):
        im = bpy.data.images.load(os.path.abspath(explicit_path), check_existing=False)
        return im, True
    for slot in mesh_ob.material_slots:
        mat = slot.material
        if not mat or not mat.node_tree:
            continue
        for node in mat.node_tree.nodes:
            if node.type == "TEX_IMAGE" and node.image and node.image.size[0] > 0:
                return node.image, False
    return None, False


def check_leaf_card_alpha_coverage(mesh_ob, alpha_image_path="", alpha_cutoff=0.5, max_dead_alpha_pct=20.0, max_grid=512):
    """Rasterize mesh UV triangles onto alpha texture and compute exact dead-alpha percentage."""
    img, owned = _find_alpha_image(mesh_ob, alpha_image_path)
    if img is None:
        return {
            "checked": False,
            "pass": True,
            "warning": f"[{mesh_ob.name}] No alpha texture linked or passed via --alpha-image; skipped alpha waste check.",
        }

    try:
        w, h = img.size[0], img.size[1]
        if w == 0 or h == 0:
            return {"checked": False, "pass": False, "error": f"Image '{img.name}' has zero dimensions."}
        px = np.empty(len(img.pixels), dtype=np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(h, w, img.channels)
        # Blender image pixels are bottom-up: row 0 == UV v=0, row h-1 == UV v=1!
        alpha = px[:, :, 3] if img.channels >= 4 else px[:, :, 0]

        # Downsample cleanly if larger than max_grid for fast vectorized rasterization
        step_y = max(1, h // max_grid)
        step_x = max(1, w // max_grid)
        alpha_ds = alpha[::step_y, ::step_x]
        gh, gw = alpha_ds.shape

        bm = bmesh.new()
        bm.from_mesh(mesh_ob.data)
        uv_layer = bm.loops.layers.uv.active
        if uv_layer is None:
            bm.free()
            return {"checked": False, "pass": False, "error": f"[{mesh_ob.name}] Missing active UV layer."}

        total_tri_px = 0
        dead_tri_px = 0
        for f in bm.faces:
            uvs = [l[uv_layer].uv for l in f.loops]
            for i in range(1, len(uvs) - 1):
                p0, p1, p2 = uvs[0], uvs[i], uvs[i + 1]
                u0, v0 = max(0.0, min(1.0, p0.x)), max(0.0, min(1.0, p0.y))
                u1, v1 = max(0.0, min(1.0, p1.x)), max(0.0, min(1.0, p1.y))
                u2, v2 = max(0.0, min(1.0, p2.x)), max(0.0, min(1.0, p2.y))
                x0 = max(0, min(gw - 1, int(math.floor(min(u0, u1, u2) * gw))))
                x1 = max(0, min(gw - 1, int(math.ceil(max(u0, u1, u2) * gw)) - 1))
                y0 = max(0, min(gh - 1, int(math.floor(min(v0, v1, v2) * gh))))
                y1 = max(0, min(gh - 1, int(math.ceil(max(v0, v1, v2) * gh)) - 1))
                if x1 < x0 or y1 < y0:
                    continue
                xs = (np.arange(x0, x1 + 1, dtype=np.float32) + 0.5) / gw
                ys = (np.arange(y0, y1 + 1, dtype=np.float32) + 0.5) / gh
                gx, gy = np.meshgrid(xs, ys)
                denom = (v1 - v2) * (u0 - u2) + (u2 - u1) * (v0 - v2)
                if abs(denom) < 1e-10:
                    continue
                w0 = ((v1 - v2) * (gx - u2) + (u2 - u1) * (gy - v2)) / denom
                w1 = ((v2 - v0) * (gx - u2) + (u0 - u2) * (gy - v2)) / denom
                w2 = 1.0 - w0 - w1
                inside = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
                n_in = int(inside.sum())
                if n_in == 0:
                    continue
                patch_a = alpha_ds[y0 : y1 + 1, x0 : x1 + 1]
                n_dead = int((inside & (patch_a < alpha_cutoff)).sum())
                total_tri_px += n_in
                dead_tri_px += n_dead
        bm.free()

        dead_pct = 100.0 * float(dead_tri_px) / float(max(1, total_tri_px))
        return {
            "checked": True,
            "image": img.name,
            "rasterized_uv_pixels": int(total_tri_px),
            "dead_alpha_pixels": int(dead_tri_px),
            "dead_alpha_pct": round(dead_pct, 2),
            "opaque_coverage_pct": round(100.0 - dead_pct, 2),
            "max_allowed_dead_alpha_pct": round(max_dead_alpha_pct, 2),
            "pass": bool(dead_pct <= max_dead_alpha_pct),
        }
    finally:
        if owned:
            bpy.data.images.remove(img)


def apply_spherical_dome_normals(canopy_ob, dome_center_z_ratio=0.38, dome_mix=0.85):
    """Apply smooth spherical canopy dome custom normals via Blender 5.2 normals_split_custom_set()."""
    mesh = canopy_ob.data
    if len(mesh.polygons) == 0 or len(mesh.loops) == 0:
        return {"applied": False, "error": f"[{canopy_ob.name}] Empty mesh."}

    # Ensure smooth shading on all polygons (Blender 5.2 has no mesh.use_auto_smooth!)
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()

    n_verts = len(mesh.vertices)
    v_co = np.empty(n_verts * 3, dtype=np.float64)
    mesh.vertices.foreach_get("co", v_co)
    v_co = v_co.reshape(n_verts, 3)

    vmin = v_co.min(axis=0)
    vmax = v_co.max(axis=0)
    cx = 0.5 * (vmin[0] + vmax[0])
    cy = 0.5 * (vmin[1] + vmax[1])
    cz = vmin[2] + float(dome_center_z_ratio) * max(1e-4, vmax[2] - vmin[2])
    center = np.array([cx, cy, cz], dtype=np.float64)

    # Original vertex/loop normals
    n_loops = len(mesh.loops)
    l_vidx = np.empty(n_loops, dtype=np.int32)
    l_nrm = np.empty(n_loops * 3, dtype=np.float64)
    mesh.loops.foreach_get("vertex_index", l_vidx)
    mesh.loops.foreach_get("normal", l_nrm)
    l_nrm = l_nrm.reshape(n_loops, 3)

    # Radial dome normal from bottom-biased canopy center
    radial = v_co[l_vidx] - center[None, :]
    r_len = np.linalg.norm(radial, axis=1, keepdims=True)
    dome_nrm = np.where(r_len > 1e-6, radial / np.maximum(r_len, 1e-6), np.array([0.0, 0.0, 1.0]))

    mix = max(0.0, min(1.0, float(dome_mix)))
    blended = (1.0 - mix) * l_nrm + mix * dome_nrm
    b_len = np.linalg.norm(blended, axis=1, keepdims=True)
    blended = np.where(b_len > 1e-6, blended / np.maximum(b_len, 1e-6), dome_nrm)

    mesh.normals_split_custom_set([tuple(n) for n in blended.tolist()])
    mesh.update()

    alignment = float(np.mean(np.sum(blended * dome_nrm, axis=1)))
    return {
        "applied": True,
        "dome_center_local": [round(float(x), 4) for x in center],
        "dome_mix": round(mix, 3),
        "loop_count": int(n_loops),
        "mean_dome_alignment_dot": round(alignment, 4),
    }


def _compute_vert_island_ids(mesh):
    """BFS connected component labeling per vertex for deterministic branch phase hashing."""
    n = len(mesh.vertices)
    adj = [[] for _ in range(n)]
    for e in mesh.edges:
        a, b = e.vertices[0], e.vertices[1]
        adj[a].append(b)
        adj[b].append(a)
    island = np.full(n, -1, dtype=np.int32)
    cur = 0
    for start in range(n):
        if island[start] != -1:
            continue
        q = deque([start])
        island[start] = cur
        while q:
            u = q.popleft()
            for v in adj[u]:
                if island[v] == -1:
                    island[v] = cur
                    q.append(v)
        cur += 1
    return island, cur


def bake_wind_vertex_colors(
    tree_objs,
    canopy_names=None,
    color_attr_name="Color",
    ao_min=0.28,
    ao_max=1.0,
):
    """Bake Kalyeah Foliage Wind Vertex Colors: R=branch phase, G=tip flutter, B=trunk sway, A=canopy AO."""
    canopy_set = set(canopy_names or [])
    # Compute shared tree world Z bounds so trunk + canopy sway stay 100% seamless
    all_zs = []
    for ob in tree_objs:
        mw = ob.matrix_world
        for c in ob.bound_box:
            all_zs.append((mw @ Vector(c)).z)
    tree_zmin = min(all_zs) if all_zs else 0.0
    tree_zmax = max(all_zs) if all_zs else 1.0
    tree_h = max(0.1, tree_zmax - tree_zmin)

    stats = {}
    for ob in tree_objs:
        mesh = ob.data
        is_canopy = (ob.name in canopy_set) if canopy_set else ("trunk" not in ob.name.lower() and "bark" not in ob.name.lower())

        ca = mesh.color_attributes.get(color_attr_name)
        if ca is not None and (ca.domain != "CORNER" or ca.data_type != "BYTE_COLOR"):
            mesh.color_attributes.remove(ca)
            ca = None
        if ca is None:
            ca = mesh.color_attributes.new(name=color_attr_name, type="BYTE_COLOR", domain="CORNER")

        n_verts = len(mesh.vertices)
        n_loops = len(mesh.loops)
        if n_verts == 0 or n_loops == 0:
            continue

        # World-space vertex positions
        mw = ob.matrix_world
        v_local = np.empty(n_verts * 3, dtype=np.float64)
        mesh.vertices.foreach_get("co", v_local)
        v_local = v_local.reshape(n_verts, 3)
        rot_sc = np.array(mw.to_3x3(), dtype=np.float64)
        trans = np.array(mw.translation, dtype=np.float64)
        v_world = v_local @ rot_sc.T + trans

        # Per-island deterministic branch phase (R)
        island_ids, n_islands = _compute_vert_island_ids(mesh)
        island_phase = np.zeros(max(1, n_islands), dtype=np.float64)
        for iid in range(n_islands):
            digest = hashlib.md5(f"{ob.name}_island_{iid}".encode("utf-8")).digest()
            island_phase[iid] = int.from_bytes(digest[:4], "little") / float(0xFFFFFFFF)

        # Canopy bounds for radial flutter & inner-crown AO
        c_min = v_world.min(axis=0)
        c_max = v_world.max(axis=0)
        c_center = np.array([0.5 * (c_min[0] + c_max[0]), 0.5 * (c_min[1] + c_max[1]), c_min[2] + 0.40 * max(0.1, c_max[2] - c_min[2])])
        radii = np.linalg.norm(v_world - c_center[None, :], axis=1)
        r_max = max(0.05, float(radii.max()))
        r_norm = np.clip(radii / r_max, 0.0, 1.0)
        z_local_norm = np.clip((v_world[:, 2] - c_min[2]) / max(0.05, c_max[2] - c_min[2]), 0.0, 1.0)

        # Trunk sway (B): locked strictly to 0.0 at ground roots
        h_norm = np.clip((v_world[:, 2] - tree_zmin) / tree_h, 0.0, 1.0)
        trunk_sway = np.power(h_norm, 1.6)

        l_vidx = np.empty(n_loops, dtype=np.int32)
        mesh.loops.foreach_get("vertex_index", l_vidx)

        # Optional UV tip weight for flutter
        uv_layer = mesh.uv_layers.active
        if uv_layer is not None:
            uvs = np.empty(n_loops * 2, dtype=np.float64)
            uv_layer.data.foreach_get("uv", uvs)
            uv_v = np.clip(uvs.reshape(n_loops, 2)[:, 1], 0.0, 1.0)
        else:
            uv_v = np.ones(n_loops, dtype=np.float64)

        if is_canopy:
            col_r = island_phase[island_ids[l_vidx]]
            col_g = np.clip(0.65 * r_norm[l_vidx] + 0.35 * uv_v, 0.0, 1.0)
            col_b = trunk_sway[l_vidx]
            ao_factor = np.clip(0.55 * r_norm[l_vidx] + 0.45 * z_local_norm[l_vidx], 0.0, 1.0)
            col_a = ao_min + (ao_max - ao_min) * ao_factor
        else:
            # Trunk/bark: zero tip flutter, smooth trunk sway, gentle root-to-crown AO
            col_r = np.zeros(n_loops, dtype=np.float64)
            col_g = np.zeros(n_loops, dtype=np.float64)
            col_b = trunk_sway[l_vidx]
            col_a = np.clip(0.45 + 0.55 * h_norm[l_vidx], 0.0, 1.0)

        rgba = np.stack([col_r, col_g, col_b, col_a], axis=-1).astype(np.float32)
        ca.data.foreach_set("color", rgba.ravel())
        mesh.update()

        stats[ob.name] = {
            "role": "canopy" if is_canopy else "trunk",
            "island_count": int(n_islands),
            "R_branch_phase_range": [round(float(col_r.min()), 3), round(float(col_r.max()), 3)],
            "G_tip_flutter_range": [round(float(col_g.min()), 3), round(float(col_g.max()), 3)],
            "B_trunk_sway_range": [round(float(col_b.min()), 3), round(float(col_b.max()), 3)],
            "A_canopy_ao_range": [round(float(col_a.min()), 3), round(float(col_a.max()), 3)],
        }
    return stats


def run(
    canopy_names=None,
    trunk_names=None,
    alpha_image="",
    alpha_cutoff=0.5,
    dome_z_ratio=0.38,
    dome_mix=0.85,
    color_attr="Color",
    save_blend="",
    out_json="",
    spec_path=SPEC_PATH,
):
    spec = load_spec(spec_path)
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    all_meshes = [o for o in bpy.context.scene.objects if o.visible_get() and o.type == "MESH"]
    if canopy_names:
        canopy_objs = [bpy.data.objects[n] for n in canopy_names if n in bpy.data.objects and bpy.data.objects[n].type == "MESH"]
    else:
        canopy_objs = [o for o in all_meshes if "trunk" not in o.name.lower() and "bark" not in o.name.lower()]

    if trunk_names:
        trunk_objs = [bpy.data.objects[n] for n in trunk_names if n in bpy.data.objects and bpy.data.objects[n].type == "MESH"]
    else:
        trunk_objs = [o for o in all_meshes if o not in canopy_objs]

    tree_objs = list(dict.fromkeys(trunk_objs + canopy_objs))
    if not tree_objs:
        return {"pass": False, "error": "No visible foliage/tree MESH objects found."}

    max_dead_alpha = float(spec.get("non_character_budgets", {}).get("foliage_max_empty_alpha_pct", 20.0))
    tri_budget = spec.get("non_character_budgets", {}).get("foliage_tree_tris", [1500, 4500])

    total_tris = sum(sum(max(0, len(p.vertices) - 2) for p in o.data.polygons) for o in tree_objs)
    alpha_reports = {}
    dome_reports = {}
    overall_pass = True

    for ob in canopy_objs:
        a_rep = check_leaf_card_alpha_coverage(
            ob, alpha_image_path=alpha_image, alpha_cutoff=alpha_cutoff, max_dead_alpha_pct=max_dead_alpha
        )
        alpha_reports[ob.name] = a_rep
        if not a_rep.get("pass", True):
            overall_pass = False

        d_rep = apply_spherical_dome_normals(ob, dome_center_z_ratio=dome_z_ratio, dome_mix=dome_mix)
        dome_reports[ob.name] = d_rep
        if not d_rep.get("applied", False):
            overall_pass = False

    vc_stats = bake_wind_vertex_colors(
        tree_objs,
        canopy_names=[o.name for o in canopy_objs],
        color_attr_name=color_attr,
    )

    warnings = []
    if total_tris > tri_budget[1]:
        overall_pass = False
        warnings.append(f"Tree total tris {total_tris} exceeds foliage_tree_tris max {tri_budget[1]}.")
    elif total_tris < tri_budget[0]:
        warnings.append(f"Tree total tris {total_tris} is below standard hero-tree range {tri_budget[0]}-{tri_budget[1]} (fine for bush/cluster).")

    report = {
        "schema_version": "4.0.0",
        "tool": "kalyeah_foliage_prep",
        "pass": bool(overall_pass),
        "total_tris": int(total_tris),
        "tree_tri_budget": tri_budget,
        "canopy_objects": [o.name for o in canopy_objs],
        "trunk_objects": [o.name for o in trunk_objs],
        "alpha_coverage_qa": alpha_reports,
        "dome_normals": dome_reports,
        "wind_vertex_colors": vc_stats,
        "warnings": warnings,
    }

    if save_blend:
        os.makedirs(os.path.dirname(os.path.abspath(save_blend)), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(save_blend))
        report["saved_blend"] = os.path.abspath(save_blend)

    if out_json:
        os.makedirs(os.path.dirname(os.path.abspath(out_json)), exist_ok=True)
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
    return report


def _parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Kalyeah v4.0 Stylized VALORANT Foliage & Tree Prep")
    p.add_argument("--canopy", nargs="*", default=None)
    p.add_argument("--trunk", nargs="*", default=None)
    p.add_argument("--alpha-image", default="")
    p.add_argument("--alpha-cutoff", type=float, default=0.5)
    p.add_argument("--dome-z-ratio", type=float, default=0.38)
    p.add_argument("--dome-mix", type=float, default=0.85)
    p.add_argument("--color-attr", default="Color")
    p.add_argument("--save", default="")
    p.add_argument("--out-json", default="")
    p.add_argument("--spec", default=SPEC_PATH)
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    res = run(
        canopy_names=args.canopy,
        trunk_names=args.trunk,
        alpha_image=args.alpha_image,
        alpha_cutoff=args.alpha_cutoff,
        dome_z_ratio=args.dome_z_ratio,
        dome_mix=args.dome_mix,
        color_attr=args.color_attr,
        save_blend=args.save,
        out_json=args.out_json,
        spec_path=args.spec,
    )
    print(json.dumps(res, indent=2))
    if not res.get("pass", False):
        sys.exit(1)
