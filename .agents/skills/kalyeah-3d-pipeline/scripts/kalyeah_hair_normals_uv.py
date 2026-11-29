"""Kalyeah Stylized VALORANT Hair Processor: Dome Normals, Ribbon UV Rectification & Root-to-Tip Gradient (Blender 5.2.2 LTS, v4.0.0).

Zero external pip dependencies (pure bpy + bmesh + mathutils + numpy).
Implements the complete Kalyeah stylized VALORANT hair lookdev geometry prep:
  1. Spherical Dome DATA_TRANSFER Custom Normals (60-75% blend, default 0.68):
     Generates an enveloping smooth ellipsoidal dome around the skull/hair volume, transfers
     CUSTOM_NORMAL onto hair loops at the exact mix factor so hair catches a broad, clean
     VALORANT halo highlight instead of noisy faceted strand shading!
  2. Vertical Ribbon UV Rectification:
     Walks quad-strip hair ribbons (and falls back cleanly for sculpted clumps) into straight
     vertical columns with U = strand width [0..1] and V = root (0.0) -> tip (1.0), packed
     cleanly with Kalyeah gutter spacing.
  3. Root-to-Tip Vertex-Color Gradient (0.75x -> 1.12x):
     Bakes Blender 5.2 FLOAT_COLOR ('Col') encoding exact root-to-tip value multiplier
     (0.75 at skull roots -> 1.12 at sunlit tips) in RGB and normalized t [0.0 -> 1.0] in Alpha.

Usage (Headless):
  blender -b hero.blend --factory-startup --python-exit-code 1 \
    -P kalyeah_hair_normals_uv.py -- --object SK_Hero_Hair --dome-blend 0.68 --save hero_hair_prepped.blend
"""

import argparse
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
from mathutils import Matrix, Vector


def _compute_skull_center_and_radii(hair_ob, head_ob=None, arm_ob=None):
    """Estimate smooth dome center & ellipsoidal radii enveloping the hair volume."""
    bm = bmesh.new()
    bm.from_mesh(hair_ob.data)
    mw = hair_ob.matrix_world
    pts = [mw @ v.co for v in bm.verts]
    bm.free()
    if not pts:
        return Vector((0.0, 0.0, 1.5)), Vector((0.15, 0.15, 0.15))

    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    zs = [p.z for p in pts]
    bmin = Vector((min(xs), min(ys), min(zs)))
    bmax = Vector((max(xs), max(ys), max(zs)))
    bcenter = 0.5 * (bmin + bmax)
    bradii = Vector((
        max(0.08, 0.5 * (bmax.x - bmin.x)),
        max(0.08, 0.5 * (bmax.y - bmin.y)),
        max(0.08, 0.5 * (bmax.z - bmin.z)),
    ))

    # Anchor skull center to head mesh or head bone if provided (keeps halo centered on cranium!)
    center = bcenter.copy()
    center.z = bmin.z + 0.42 * (bmax.z - bmin.z)  # Slightly below hair centroid inside skull
    if head_ob is not None and head_ob.type == "MESH":
        hpts = [head_ob.matrix_world @ v.co for v in head_ob.data.vertices]
        if hpts:
            center = sum(hpts, Vector((0.0, 0.0, 0.0))) / len(hpts)
    elif arm_ob is not None and arm_ob.type == "ARMATURE":
        hb = arm_ob.data.bones.get("head") or next((b for b in arm_ob.data.bones if b.name.lower() == "head"), None)
        if hb is not None:
            center = arm_ob.matrix_world @ hb.head_local.lerp(hb.tail_local, 0.5)

    radii = Vector((bradii.x * 1.18, bradii.y * 1.18, bradii.z * 1.18))
    return center, radii


def apply_spherical_dome_normals(hair_ob, dome_blend=0.68, head_ob=None, arm_ob=None):
    """Transfer custom normals from a smooth spherical/ellipsoidal dome at 60-75% blend."""
    blend = max(0.0, min(1.0, float(dome_blend)))
    center, radii = _compute_skull_center_and_radii(hair_ob, head_ob=head_ob, arm_ob=arm_ob)

    # Enable smooth shading on hair faces prior to transfer
    for p in hair_ob.data.polygons:
        p.use_smooth = True

    # Build temporary smooth ellipsoidal dome mesh
    bm_dome = bmesh.new()
    bmesh.ops.create_uvsphere(bm_dome, u_segments=32, v_segments=16, radius=1.0)
    for v in bm_dome.verts:
        v.co = Vector((v.co.x * radii.x, v.co.y * radii.y, v.co.z * radii.z)) + center
    for f in bm_dome.faces:
        f.smooth = True
    dome_mesh = bpy.data.meshes.new("__kalyeah_hair_dome_mesh")
    bm_dome.to_mesh(dome_mesh)
    bm_dome.free()
    dome_ob = bpy.data.objects.new("__kalyeah_hair_dome", dome_mesh)
    bpy.context.scene.collection.objects.link(dome_ob)

    try:
        # Capture pre-transfer normals for alignment telemetry
        pre_normals = np.array([tuple(cn.vector) for cn in hair_ob.data.corner_normals], dtype=np.float32)

        dt = hair_ob.modifiers.new("HairDomeNormals", "DATA_TRANSFER")
        dt.object = dome_ob
        dt.use_loop_data = True
        dt.data_types_loops = {"CUSTOM_NORMAL"}
        dt.loop_mapping = "NEAREST_POLYNOR"
        dt.mix_mode = "REPLACE"
        dt.mix_factor = blend
        with bpy.context.temp_override(object=hair_ob, active_object=hair_ob, selected_objects=[hair_ob]):
            bpy.ops.object.modifier_apply(modifier=dt.name)

        post_normals = np.array([tuple(cn.vector) for cn in hair_ob.data.corner_normals], dtype=np.float32)
        mean_dot = 1.0
        if len(pre_normals) > 0 and len(pre_normals) == len(post_normals):
            dots = np.sum(pre_normals * post_normals, axis=1)
            mean_dot = float(np.mean(np.clip(dots, -1.0, 1.0)))

        return {
            "dome_blend": round(blend, 3),
            "in_recommended_60_75_range": bool(0.60 <= blend <= 0.75),
            "dome_center": [round(c, 4) for c in center],
            "dome_radii": [round(r, 4) for r in radii],
            "has_custom_normals": bool(hair_ob.data.has_custom_normals),
            "mean_pre_post_normal_dot": round(mean_dot, 4),
        }
    finally:
        bpy.data.objects.remove(dome_ob, do_unlink=True)
        if dome_mesh.users == 0:
            bpy.data.meshes.remove(dome_mesh)


def _connected_face_islands(bm):
    bm.faces.ensure_lookup_table()
    visited = set()
    islands = []
    for f in bm.faces:
        if f.index in visited:
            continue
        comp = []
        stack = [f]
        visited.add(f.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in visited:
                        visited.add(nf.index)
                        stack.append(nf)
        islands.append(comp)
    return islands


def rectify_hair_ribbon_uvs(hair_ob, skull_center, gutter_uv=0.015, root_at_v0=True):
    """Rectify hair strands/ribbons into clean vertical rectangular UV columns (U=width, V=root->tip)."""
    if len(hair_ob.data.uv_layers) == 0:
        hair_ob.data.uv_layers.new(name="UVMap")

    bm = bmesh.new()
    bm.from_mesh(hair_ob.data)
    uv_layer = bm.loops.layers.uv.verify()
    mw = hair_ob.matrix_world

    islands = _connected_face_islands(bm)
    n_isl = max(1, len(islands))
    col_width = max(0.01, (1.0 - gutter_uv * (n_isl + 1)) / float(n_isl))

    # Track per-vertex normalized root-to-tip parameter t [0..1] for vertex-color gradient
    vert_root_tip_t = {}

    for idx, faces in enumerate(islands):
        u0 = gutter_uv + idx * (col_width + gutter_uv)
        u1 = min(1.0 - gutter_uv, u0 + col_width)

        isl_verts = list({v for f in faces for v in f.verts})
        if not isl_verts:
            continue

        # Identify root (highest Z / closest to skull crown) and tip (farthest down/outward from skull)
        # Score = distance from skull crown + downward drop below skull top
        crown_ref = skull_center + Vector((0.0, 0.0, 0.14))
        w_pos = {v.index: (mw @ v.co) for v in isl_verts}
        scores = {v.index: (w_pos[v.index] - crown_ref).length + max(0.0, crown_ref.z - w_pos[v.index].z) * 0.65 for v in isl_verts}
        s_min = min(scores.values())
        s_max = max(scores.values())
        s_span = max(1e-5, s_max - s_min)

        root_v = min(isl_verts, key=lambda v: scores[v.index])
        tip_v = max(isl_verts, key=lambda v: scores[v.index])
        flow_dir = w_pos[tip_v.index] - w_pos[root_v.index]
        if flow_dir.length < 1e-5:
            flow_dir = Vector((0.0, 0.0, -1.0))
        else:
            flow_dir.normalize()

        # Width tangent orthogonal to flow_dir and island average normal
        avg_n = sum((f.normal for f in faces), Vector((0.0, 0.0, 0.0)))
        if avg_n.length < 1e-5:
            avg_n = Vector((0.0, -1.0, 0.0))
        else:
            avg_n = (mw.to_3x3().normalized() @ avg_n).normalized()
        width_dir = flow_dir.cross(avg_n)
        if width_dir.length < 1e-5:
            ref = Vector((1.0, 0.0, 0.0)) if abs(flow_dir.x) < 0.8 else Vector((0.0, 1.0, 0.0))
            width_dir = flow_dir.cross(ref)
        width_dir.normalize()

        # Compute clean rectified (u_norm, v_norm) per vertex in this strand
        # Project onto flow_dir for V, and width_dir for U
        v_projs = {v.index: (w_pos[v.index] - w_pos[root_v.index]).dot(flow_dir) for v in isl_verts}
        u_projs = {v.index: (w_pos[v.index] - w_pos[root_v.index]).dot(width_dir) for v in isl_verts}
        vp_min, vp_max = min(v_projs.values()), max(v_projs.values())
        up_min, up_max = min(u_projs.values()), max(u_projs.values())
        vp_span = max(1e-5, vp_max - vp_min)
        up_span = max(1e-5, up_max - up_min)

        for v in isl_verts:
            t_v = max(0.0, min(1.0, (v_projs[v.index] - vp_min) / vp_span))
            vert_root_tip_t[v.index] = t_v

        for f in faces:
            for l in f.loops:
                vi = l.vert.index
                t_u = max(0.0, min(1.0, (u_projs[vi] - up_min) / up_span))
                t_v = vert_root_tip_t[vi]
                u_val = u0 + t_u * (u1 - u0)
                v_val = (0.02 + 0.96 * t_v) if root_at_v0 else (0.98 - 0.96 * t_v)
                l[uv_layer].uv = Vector((u_val, v_val))

    bm.to_mesh(hair_ob.data)
    bm.free()
    hair_ob.data.update()

    return {
        "rectified_islands": len(islands),
        "column_width_uv": round(col_width, 4),
        "root_at_v0": bool(root_at_v0),
    }, vert_root_tip_t


def bake_root_to_tip_vertex_colors(
    hair_ob,
    vert_root_tip_t,
    root_mult=0.75,
    tip_mult=1.12,
    use_byte_color=False,
):
    """Bake root-to-tip value gradient (0.75x -> 1.12x) into Blender 5.2 color attribute 'Col'."""
    mesh = hair_ob.data
    attr_type = "BYTE_COLOR" if use_byte_color else "FLOAT_COLOR"
    existing = mesh.color_attributes.get("Col")
    if existing is not None:
        mesh.color_attributes.remove(existing)
    col_attr = mesh.color_attributes.new(name="Col", type=attr_type, domain="CORNER")

    # Fallback if UV rectification wasn't run
    if not vert_root_tip_t:
        zs = [v.co.z for v in mesh.vertices]
        z_min, z_max = (min(zs), max(zs)) if zs else (0.0, 1.0)
        z_span = max(1e-5, z_max - z_min)
        vert_root_tip_t = {v.index: max(0.0, min(1.0, (z_max - v.co.z) / z_span)) for v in mesh.vertices}

    rgb_vals = []
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            t = max(0.0, min(1.0, float(vert_root_tip_t.get(vi, 0.5))))
            mult = float(root_mult) + (float(tip_mult) - float(root_mult)) * t
            if use_byte_color:
                # Normalize by tip_mult if clamped to BYTE_COLOR [0..1]
                enc = max(0.0, min(1.0, mult / max(1.0, float(tip_mult))))
                col_attr.data[li].color = (enc, enc, enc, t)
                rgb_vals.append(enc)
            else:
                col_attr.data[li].color = (mult, mult, mult, t)
                rgb_vals.append(mult)

    return {
        "attribute_name": "Col",
        "attribute_type": attr_type,
        "target_gradient_mult": [float(root_mult), float(tip_mult)],
        "actual_min_rgb": round(float(min(rgb_vals)), 4) if rgb_vals else 0.0,
        "actual_max_rgb": round(float(max(rgb_vals)), 4) if rgb_vals else 0.0,
    }


def run(
    object_name="",
    head_name="",
    armature_name="",
    dome_blend=0.68,
    rectify_uv=True,
    root_at_v0=True,
    root_mult=0.75,
    tip_mult=1.12,
    use_byte_color=False,
    save_blend="",
):
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    hair_ob = (
        bpy.data.objects.get(object_name)
        if object_name
        else next(
            (o for o in bpy.context.scene.objects if o.type == "MESH" and "hair" in o.name.lower()),
            next((o for o in bpy.context.scene.objects if o.type == "MESH" and o.visible_get()), None),
        )
    )
    if hair_ob is None or hair_ob.type != "MESH":
        return {"ok": False, "error": f"Hair mesh '{object_name}' not found."}

    head_ob = bpy.data.objects.get(head_name) if head_name else None
    arm_ob = bpy.data.objects.get(armature_name) if armature_name else next(
        (o for o in bpy.context.scene.objects if o.type == "ARMATURE"), None
    )

    dome_info = apply_spherical_dome_normals(hair_ob, dome_blend=dome_blend, head_ob=head_ob, arm_ob=arm_ob)
    skull_center = Vector(dome_info["dome_center"])

    uv_info = None
    vert_t = {}
    if rectify_uv:
        uv_info, vert_t = rectify_hair_ribbon_uvs(hair_ob, skull_center=skull_center, root_at_v0=root_at_v0)

    vc_info = bake_root_to_tip_vertex_colors(
        hair_ob,
        vert_root_tip_t=vert_t,
        root_mult=root_mult,
        tip_mult=tip_mult,
        use_byte_color=use_byte_color,
    )

    if save_blend:
        abs_save = os.path.abspath(save_blend)
        os.makedirs(os.path.dirname(abs_save), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=abs_save)

    return {
        "ok": True,
        "object": hair_ob.name,
        "dome_normals": dome_info,
        "ribbon_uv": uv_info,
        "vertex_color_gradient": vc_info,
        "save_blend": os.path.abspath(save_blend) if save_blend else "",
    }


def _parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Kalyeah v4.0 Stylized VALORANT Hair Processor")
    p.add_argument("--object", default="")
    p.add_argument("--head", default="")
    p.add_argument("--armature", default="")
    p.add_argument("--dome-blend", type=float, default=0.68)
    p.add_argument("--no-rectify-uv", action="store_true")
    p.add_argument("--root-at-v1", action="store_true")
    p.add_argument("--root-mult", type=float, default=0.75)
    p.add_argument("--tip-mult", type=float, default=1.12)
    p.add_argument("--byte-color", action="store_true")
    p.add_argument("--save", default="")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    res = run(
        object_name=args.object,
        head_name=args.head,
        armature_name=args.armature,
        dome_blend=args.dome_blend,
        rectify_uv=not args.no_rectify_uv,
        root_at_v0=not args.root_at_v1,
        root_mult=args.root_mult,
        tip_mult=args.tip_mult,
        use_byte_color=args.byte_color,
        save_blend=args.save,
    )
    print("@@JSON@@" + json.dumps(res))
    if not res.get("ok"):
        sys.exit(1)
