"""Kalyeah Declarative Distant Vista & Mid-Ground Skyline Builder (Blender 5.2.2 LTS, v4.0.0).

Zero external pip dependencies (pure bpy + bmesh + numpy).
Upgraded for Kalyeah v4.0.0:
  1. Fixes Ring-3 haze_weight vertex-color algebra: normalizes across configured min/max Ring-3 ridge
     radii (or explicit per-ridge haze_weight) so inner vs. outer ridges cleanly map from 0.55 to 0.85
     depth parallax instead of collapsing to 1.0!
  2. Eliminates random Ring-2 building box overlaps via 2D spacing/footprint collision rejection,
     and maps separate UV bands for Facades (V: 0.00-0.75) vs. Roof Caps (V: 0.75-1.00 — zero rooftop windows!).
  3. Honors `playable_ring1_radius_m` (prevents any Ring-2/3 intrusion into playable arena) and
     `calm_background_srgb_range` ([45, 165] sRGB, saturation <= 0.45) on generated vista materials.
  4. Enforces locked v4.0 Vista Ring 2+3 draw call cap (<= 16) and guards empty recipe/created list cleanly.

Vertex Color Channel Contract ('Col'):
  VC.R = Normalized Height (0.0 valley base -> 1.0 peak) for vertical mist clearing
  VC.G = Normalized Radial Distance / Atmospheric Haze Weight (Ring-2 ~0.15..0.50, Ring-3 0.55..0.85)
  VC.B = Silhouette Depth Layer ID
  VC.A = 1.0

Usage (Headless):
  blender -b --factory-startup --python-exit-code 1 \
    -P kalyeah_vista_builder.py -- --recipe arena_vista_recipe.json --out-fbx SM_Arena_Vista.fbx
"""

import argparse
import colorsys
import json
import math
import os
import sys

try:
    import bpy  # noqa: F401
except ImportError:
    raise SystemExit((__doc__ or "") + "\nThis script runs inside Blender 5.2.2 LTS. See Usage above.")
import bmesh
import bpy
import numpy as np
from mathutils import Vector

SPEC_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "resources", "kalyeah_spec.json")
with open(SPEC_PATH, "r", encoding="utf-8") as _f:
    MAX_VISTA_DRAW_CALLS = int(json.load(_f)["non_character_budgets"]["vista_rings"]["ring2_plus_ring3_draw_call_cap"])


def _srgb_to_linear(c):
    c = max(0.0, min(1.0, float(c)))
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _clamp_calm_rgb_srgb(rgb_01, srgb_range=(45, 165), max_sat=0.45):
    """Clamp an sRGB [0..1] color to Kalyeah Calm Background luminance & saturation limits."""
    lo = max(0.0, min(1.0, float(srgb_range[0]) / 255.0))
    hi = max(lo + 0.01, min(1.0, float(srgb_range[1]) / 255.0))
    h, s, v = colorsys.rgb_to_hsv(rgb_01[0], rgb_01[1], rgb_01[2])
    s = min(s, max_sat)
    v = max(lo, min(hi, v))
    r, g, b = colorsys.hsv_to_rgb(h, s, v)
    return (r, g, b)


def _create_calm_vista_material(name, base_srgb_01, srgb_range=(45, 165)):
    clamped = _clamp_calm_rgb_srgb(base_srgb_01, srgb_range=srgb_range, max_sat=0.45)
    lin = tuple(_srgb_to_linear(c) for c in clamped)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (lin[0], lin[1], lin[2], 1.0)
        bsdf.inputs["Roughness"].default_value = 0.90
        bsdf.inputs["Metallic"].default_value = 0.0
    mat["kalyeah_calm_srgb_range"] = [int(srgb_range[0]), int(srgb_range[1])]
    mat["kalyeah_base_srgb_255"] = [round(c * 255.0, 1) for c in clamped]
    return mat


def _bake_vista_vertex_colors(
    mesh_ob,
    min_z,
    max_z,
    min_r,
    max_r,
    haze_out_min=0.0,
    haze_out_max=1.0,
    fixed_haze=None,
    layer_val=0.5,
):
    """Write Blender 5.2 ByteColor attribute ('Col') encoding height (R) and radial haze (G)."""
    mesh = mesh_ob.data
    col_attr = mesh.color_attributes.get("Col") or mesh.color_attributes.new(
        name="Col", type="BYTE_COLOR", domain="CORNER"
    )
    z_span = max(1e-3, max_z - min_z)
    r_span = max(1e-3, max_r - min_r)

    verts = mesh.vertices
    g_vals = []
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            v = verts[mesh.loops[li].vertex_index].co
            h_norm = max(0.0, min(1.0, (v.z - min_z) / z_span))
            if fixed_haze is not None:
                r_norm = max(0.0, min(1.0, float(fixed_haze)))
            else:
                rad = math.hypot(v.x, v.y)
                t_rad = max(0.0, min(1.0, (rad - min_r) / r_span))
                r_norm = haze_out_min + t_rad * (haze_out_max - haze_out_min)
                r_norm = max(0.0, min(1.0, r_norm))
            col_attr.data[li].color = (h_norm, r_norm, max(0.0, min(1.0, layer_val)), 1.0)
            g_vals.append(col_attr.data[li].color[1])

    mean_g = float(np.mean(g_vals)) if g_vals else 0.0
    return round(mean_g, 4)


def _boxes_overlap_2d(cx, cy, rad, placed, min_gap=2.0):
    for px, py, prad in placed:
        if math.hypot(cx - px, cy - py) < (rad + prad + min_gap):
            return True
    return False


def build_ring2_skyline_shells(cfg, mat, playable_r1=80.0):
    """Build non-overlapping Ring-2 mid-ground shells with separate facade & roof UVs."""
    rng = np.random.default_rng(int(cfg.get("seed", 42)))
    count = int(cfg.get("building_count", 36))
    raw_r_min = float(cfg.get("radius_min_m", 95.0))
    raw_r_max = float(cfg.get("radius_max_m", 240.0))
    # Honor playable_ring1_radius_m with >= 10m safety buffer
    r_min = max(raw_r_min, playable_r1 + 10.0)
    r_max = max(raw_r_max, r_min + 40.0)
    h_min = float(cfg.get("height_min_m", 18.0))
    h_max = float(cfg.get("height_max_m", 75.0))
    base_z = float(cfg.get("base_z_m", -4.0))
    min_gap = float(cfg.get("min_gap_m", 2.5))

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    placed = []
    skipped = 0

    for i in range(count):
        base_angle = 2.0 * math.pi * i / max(1, count)
        w = float(rng.uniform(14.0, 30.0))
        d = float(rng.uniform(12.0, 24.0))
        h = float(rng.uniform(h_min, h_max))
        bound_r = 0.5 * math.hypot(w, d)

        chosen = None
        for attempt in range(48):
            jitter_ang = float(rng.uniform(-0.08, 0.08)) if attempt < 16 else float(rng.uniform(-0.35, 0.35))
            angle = base_angle + jitter_ang
            dist = float(rng.uniform(r_min + bound_r, max(r_min + bound_r + 1.0, r_max - bound_r)))
            cx, cy = dist * math.cos(angle), dist * math.sin(angle)
            if not _boxes_overlap_2d(cx, cy, bound_r, placed, min_gap=min_gap):
                chosen = (angle, cx, cy, bound_r)
                break

        if chosen is None:
            skipped += 1
            continue

        angle, cx, cy, bound_r = chosen
        placed.append((cx, cy, bound_r))

        # Forward points INWARD toward arena origin (0,0) so we cull unseen outward back & bottom faces!
        inward = Vector((-math.cos(angle), -math.sin(angle), 0.0))
        right = Vector((-inward.y, inward.x, 0.0))

        p = []
        for sz in (base_z, base_z + h):
            for sd in (0.5 * d, -0.5 * d):  # +d/2 = arena-facing front, -d/2 = outward rear
                for sw in (-0.5 * w, 0.5 * w):
                    pt = Vector((cx, cy, sz)) + right * sw + inward * sd
                    p.append(bm.verts.new(pt))
        # Indices: 0:BLF, 1:BRF, 2:BLB, 3:BRB, 4:TLF, 5:TRF, 6:TLB, 7:TRB
        # Separate UV bands: Facades -> V [0.00, 0.75], Roof cap -> V [0.75, 1.00] (zero rooftop windows!)
        u_facade = float(rng.choice([0.0, 0.25, 0.50, 0.75]))
        u_roof = float(rng.choice([0.0, 0.25, 0.50, 0.75]))
        faces_spec = [
            ((0, 1, 5, 4), u_facade, 0.00, 0.75),  # Front facade (arena-facing)
            ((2, 0, 4, 6), u_facade, 0.00, 0.75),  # Left flank facade
            ((1, 3, 7, 5), u_facade, 0.00, 0.75),  # Right flank facade
            ((4, 5, 7, 6), u_roof,   0.75, 1.00),  # Calm roof cap (visible to aerial heroes!)
        ]
        for idxs, u0, v0, v1 in faces_spec:
            f = bm.faces.new([p[k] for k in idxs])
            f.smooth = False
            uvs = [(u0, v0), (u0 + 0.25, v0), (u0 + 0.25, v1), (u0, v1)]
            for l, uv in zip(f.loops, uvs):
                l[uv_layer].uv = uv

    # Verify zero pairwise overlap among placed buildings
    overlap_count = 0
    for a in range(len(placed)):
        for b in range(a + 1, len(placed)):
            if math.hypot(placed[a][0] - placed[b][0], placed[a][1] - placed[b][1]) < (placed[a][2] + placed[b][2]):
                overlap_count += 1

    bmesh.ops.triangulate(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("SM_Vista_Ring2_Skyline_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new("SM_Vista_Ring2_Skyline", mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(mat)
    mean_haze = _bake_vista_vertex_colors(
        ob,
        base_z,
        base_z + h_max,
        r_min,
        r_max,
        haze_out_min=0.15,
        haze_out_max=0.48,
        fixed_haze=None,
        layer_val=0.35,
    )
    meta = {
        "placed_buildings": len(placed),
        "skipped_due_to_crowding": skipped,
        "overlap_count": overlap_count,
        "clamped_radius_min_m": round(r_min, 2),
        "mean_haze_g": mean_haze,
    }
    return ob, meta


def build_ring3_horizon_ridge(cfg, idx, total_ridges, r3_min_radius, r3_max_radius, mat, min_safe_radius=300.0):
    """Build concentric Ring-3 distant mountain/horizon strip with accurate 0.55..0.85 depth parallax haze."""
    radius = max(float(cfg.get("radius_m", 650.0)), min_safe_radius)
    segs = max(16, int(cfg.get("segments", 72)))
    base_z = float(cfg.get("base_z_m", -25.0))
    min_h = float(cfg.get("peak_min_m", 45.0))
    max_h = float(cfg.get("peak_max_m", 160.0))
    seed = int(cfg.get("seed", 100 + idx * 17))
    rng = np.random.default_rng(seed)

    # Multi-octave smooth organic silhouette profile (periodic around 360 deg!)
    thetas = np.linspace(0.0, 2.0 * math.pi, segs, endpoint=False)
    profile = np.zeros(segs, dtype=np.float32)
    for freq, amp in ((2, 0.45), (5, 0.30), (11, 0.15), (19, 0.10)):
        phase = float(rng.uniform(0.0, 2.0 * math.pi))
        profile += amp * np.sin(freq * thetas + phase)
    profile = (profile - profile.min()) / max(1e-5, profile.max() - profile.min())
    heights = min_h + profile * (max_h - min_h)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    bot_verts = []
    top_verts = []
    for i in range(segs):
        a = float(thetas[i])
        x, y = radius * math.cos(a), radius * math.sin(a)
        bot_verts.append(bm.verts.new((x, y, base_z)))
        top_verts.append(bm.verts.new((x, y, base_z + float(heights[i]))))

    for i in range(segs):
        j = (i + 1) % segs
        # Winding faces INWARD toward arena (0, 0)
        f = bm.faces.new((bot_verts[j], bot_verts[i], top_verts[i], top_verts[j]))
        f.smooth = True
        u0, u1 = (i / segs) * 4.0, ((i + 1) / segs) * 4.0
        for l, uv in zip(f.loops, [(u1, 0.0), (u0, 0.0), (u0, 1.0), (u1, 1.0)]):
            l[uv_layer].uv = uv

    bmesh.ops.triangulate(bm, faces=bm.faces)
    name = cfg.get("name", f"SM_Vista_Ring3_Ridge_{idx + 1:02d}")
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(mat)

    # Fixed Ring-3 parallax haze algebra:
    # Normalize across configured [r3_min_radius, r3_max_radius] -> [0.55, 0.85], honoring explicit haze_weight!
    if "haze_weight" in cfg and cfg["haze_weight"] is not None:
        target_haze = max(0.0, min(1.0, float(cfg["haze_weight"])))
    elif total_ridges > 1 and (r3_max_radius - r3_min_radius) > 1e-3:
        t_rad = max(0.0, min(1.0, (radius - r3_min_radius) / (r3_max_radius - r3_min_radius)))
        target_haze = 0.55 + t_rad * (0.85 - 0.55)
    else:
        target_haze = 0.70

    layer_val = 0.60 if total_ridges <= 1 else (0.60 + 0.35 * (idx / float(max(1, total_ridges - 1))))
    mean_haze = _bake_vista_vertex_colors(
        ob,
        base_z,
        base_z + max_h,
        r3_min_radius,
        max(r3_max_radius, r3_min_radius + 1.0),
        fixed_haze=target_haze,
        layer_val=min(1.0, layer_val),
    )
    return ob, {"name": name, "radius_m": radius, "target_haze": round(target_haze, 4), "mean_haze_g": mean_haze}


def run(recipe_path, out_fbx="", save_blend=""):
    with open(recipe_path, "r", encoding="utf-8") as f:
        recipe = json.load(f)

    # Clear default startup primitives if building fresh
    for o in list(bpy.data.objects):
        if o.name in {"Cube", "Light", "Camera"}:
            bpy.data.objects.remove(o, do_unlink=True)

    playable_r1 = float(recipe.get("playable_ring1_radius_m", 80.0))
    calm_srgb = recipe.get("calm_background_srgb_range", [45, 165])
    if not isinstance(calm_srgb, (list, tuple)) or len(calm_srgb) != 2:
        calm_srgb = [45, 165]

    mat_r2 = _create_calm_vista_material("M_Vista_Ring2_Facade", (0.46, 0.48, 0.54), srgb_range=calm_srgb)
    mat_r3 = _create_calm_vista_material("M_Vista_Ring3_Horizon", (0.42, 0.49, 0.58), srgb_range=calm_srgb)

    created = []
    ring2_meta = None
    ring3_meta = []

    r2_outer_edge = playable_r1 + 80.0
    if "ring2_skyline" in recipe and recipe["ring2_skyline"]:
        r2_ob, ring2_meta = build_ring2_skyline_shells(recipe["ring2_skyline"], mat_r2, playable_r1=playable_r1)
        created.append(r2_ob)
        r2_outer_edge = max(r2_outer_edge, float(recipe["ring2_skyline"].get("radius_max_m", 240.0)) + 40.0)

    ring3_ridges = recipe.get("ring3_ridges", [])
    if ring3_ridges:
        r3_radii = [max(float(r.get("radius_m", 650.0)), r2_outer_edge) for r in ring3_ridges]
        r3_min_r = min(r3_radii)
        r3_max_r = max(r3_radii)
        for idx, ridge_cfg in enumerate(ring3_ridges):
            r3_ob, r3_info = build_ring3_horizon_ridge(
                ridge_cfg,
                idx=idx,
                total_ridges=len(ring3_ridges),
                r3_min_radius=r3_min_r,
                r3_max_radius=r3_max_r,
                mat=mat_r3,
                min_safe_radius=r2_outer_edge,
            )
            created.append(r3_ob)
            ring3_meta.append(r3_info)

    # Guard empty created list!
    if not created:
        return {
            "ok": False,
            "error": "Recipe produced zero Ring-2 or Ring-3 vista meshes (nothing to build or export).",
            "arena": recipe.get("arena_name", "KalyeahArena"),
            "objects": [],
        }

    total_tris = sum(len(o.data.polygons) for o in created)
    draw_calls = len({o.data.materials[0].name for o in created if o.data.materials})
    if draw_calls > MAX_VISTA_DRAW_CALLS:
        return {
            "ok": False,
            "error": f"Vista Ring 2+3 draw calls ({draw_calls}) exceed Kalyeah v4.0 locked cap (<= {MAX_VISTA_DRAW_CALLS}).",
            "draw_calls": draw_calls,
        }

    if save_blend:
        os.makedirs(os.path.dirname(os.path.abspath(save_blend)), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(save_blend))

    fbx_bytes = 0
    if out_fbx:
        os.makedirs(os.path.dirname(os.path.abspath(out_fbx)), exist_ok=True)
        for o in bpy.context.scene.objects:
            o.select_set(False)
        for o in created:
            o.select_set(True)
        bpy.context.view_layer.objects.active = created[0]
        bpy.ops.export_scene.fbx(
            filepath=os.path.abspath(out_fbx),
            use_selection=True,
            object_types={"MESH"},
            global_scale=1.0,
            apply_scale_options="FBX_SCALE_ALL",
            axis_forward="-Z",
            axis_up="Y",
            bake_space_transform=True,
            use_mesh_modifiers=True,
            mesh_smooth_type="FACE",
            use_triangles=True,
            use_tspace=False,  # Unlit vista shader needs no tangent buffer!
            bake_anim=False,
        )
        fbx_bytes = os.path.getsize(os.path.abspath(out_fbx))

    return {
        "ok": True,
        "arena": recipe.get("arena_name", "KalyeahArena"),
        "playable_ring1_radius_m": playable_r1,
        "calm_background_srgb_range": list(calm_srgb),
        "objects": [o.name for o in created],
        "draw_calls": draw_calls,
        "max_vista_draw_calls": MAX_VISTA_DRAW_CALLS,
        "total_tris": total_tris,
        "ring2": ring2_meta,
        "ring3_ridges": ring3_meta,
        "out_fbx": os.path.abspath(out_fbx) if out_fbx else "",
        "fbx_bytes": fbx_bytes,
    }


def _parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Kalyeah v4.0 Declarative Ring-2 & Ring-3 Vista Builder")
    p.add_argument("--recipe", required=True)
    p.add_argument("--out-fbx", default="")
    p.add_argument("--save", default="")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    res = run(recipe_path=args.recipe, out_fbx=args.out_fbx, save_blend=args.save)
    print("@@JSON@@" + json.dumps(res))
    if not res.get("ok"):
        sys.exit(1)
