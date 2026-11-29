"""Kalyeah Hard-Surface Weapon/Prop Prep, Mechanical Rig & Mobile VFX Mesh Builder (Blender 5.2.2 LTS, v4.0.0).

Zero external pip dependencies (pure bpy + bmesh + mathutils + bpy_extras.anim_utils).
Four modular hard-surface & ability-VFX production workflows in one zero-dependency Blender 5.2 tool:
  1. 1-Segment Bevel + Face-Weighted Normals (FWN) (--apply-fwn):
     Adds 1-segment angle-limited chamfer bevel + smooth shading + WEIGHTED_NORMAL (FACE_AREA, keep_sharp),
     then safely resolves any bevel n-gons while preserving custom split normals via DATA_TRANSFER!
  2. Exploded High/Low Bake Layout (--explode-bake / --unexplode):
     Deterministically separates mechanical sub-parts (moving matched *_high / *_HP counterparts by
     identical offset vectors!) so Cycles AO & Normal baking has ZERO cross-part occlusion, while storing
     exact rest offsets in custom properties & Blender 5.2 Channelbags (frame 0 rest, frame 1 exploded).
  3. Canonical Kalyeah v4.0 Weapon Mechanical Skeleton & Sockets (--build-rig):
     Creates Rig_<WeaponName> grounded at grip (0,0,0), facing -Y, +Z up:
       - Deform bones: wpn_root, wpn_slide, wpn_mag, wpn_trigger, wpn_core
       - VFX / IK Empty Sockets: socket_muzzle, socket_grip_L, socket_shell_eject, socket_holster, socket_ads_eye
     Automatically skins matching sub-meshes rigidly (1.0) to their mechanical bones!
  4. Procedural 40-80 Tri Mobile VFX Mesh Generator (--build-vfx smear|shockwave|beam|all):
     Builds mobile TBDR-safe VFX meshes strictly within 40-80 triangles with rectified/polar UVs and
     vertex-color erosion/softness/phase/fade masks ('Col'):
       - VFX_Melee_SmearArc (64 tris, rectified sweep U/V)
       - VFX_Shockwave_Ring (64 tris, polar radial U=angle, V=radius)
       - VFX_Energy_Beam    (48 tris, open octagonal cylinder scrolling V)

Usage (Headless):
  blender -b weapon.blend --factory-startup --python-exit-code 1 \
    -P kalyeah_hardsurface_weapon_prep.py -- --weapon-name Rifle_01 --apply-fwn --build-rig --save weapon_rigged.blend

  blender -b --factory-startup --python-exit-code 1 \
    -P kalyeah_hardsurface_weapon_prep.py -- --build-vfx all --save vfx_kit.blend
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
from bpy_extras import anim_utils
from mathutils import Matrix, Vector


WEAPON_DEFORM_BONES = ("wpn_root", "wpn_slide", "wpn_mag", "wpn_trigger", "wpn_core")
WEAPON_SOCKETS = ("socket_muzzle", "socket_grip_L", "socket_shell_eject", "socket_holster", "socket_ads_eye")

_EXPLODE_DIRS = [
    Vector((0.0, 0.0, 0.0)),
    Vector((0.0, 0.0, 1.0)),
    Vector((0.0, 0.0, -1.0)),
    Vector((0.0, -1.0, 0.0)),
    Vector((0.0, 1.0, 0.0)),
    Vector((1.0, 0.0, 0.0)),
    Vector((-1.0, 0.0, 0.0)),
]


def _ensure_channelbag(ob, action_name):
    ad = ob.animation_data or ob.animation_data_create()
    action = bpy.data.actions.get(action_name) or bpy.data.actions.new(name=action_name)
    ad.action = action
    slot = ad.action_slot
    if slot is None:
        slot = action.slots.new(id_type="OBJECT", name=ob.name)
        ad.action_slot = slot
    cb = anim_utils.action_ensure_channelbag_for_slot(action, slot)
    return action, slot, cb


def apply_bevel_and_fwn(ob, bevel_width=0.004, bevel_angle_deg=35.0):
    """Apply 1-segment bevel + Face-Weighted Normals while preserving custom split normals with 0 n-gons."""
    # 1-segment angle-limited bevel
    bev = ob.modifiers.new("KalyeahBevel1Seg", "BEVEL")
    bev.affect = "EDGES"
    bev.offset_type = "OFFSET"
    bev.width = float(bevel_width)
    bev.segments = 1
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(float(bevel_angle_deg))
    bev.harden_normals = False
    with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob]):
        bpy.ops.object.modifier_apply(modifier=bev.name)

    # Smooth shade all faces & apply Weighted Normal (FACE_AREA, keep_sharp=True)
    for p in ob.data.polygons:
        p.use_smooth = True
    wn = ob.modifiers.new("KalyeahFWN", "WEIGHTED_NORMAL")
    wn.mode = "FACE_AREA"
    wn.weight = 50
    wn.keep_sharp = True
    with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob]):
        bpy.ops.object.modifier_apply(modifier=wn.name)

    # If bevel created any n-gons, triangulate cleanly while transferring FWN custom normals!
    ngons_before = sum(1 for p in ob.data.polygons if len(p.vertices) > 4)
    if ngons_before > 0:
        donor = ob.copy()
        donor.data = ob.data.copy()
        donor.name = f"__kalyeah_fwn_src_{ob.name}"
        bpy.context.scene.collection.objects.link(donor)
        try:
            tri = ob.modifiers.new("ResolveNgons", "TRIANGULATE")
            tri.quad_method = "FIXED"
            tri.ngon_method = "BEAUTY"
            tri.min_vertices = 5  # Only split n-gons; preserve clean quads!
            with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob]):
                bpy.ops.object.modifier_apply(modifier=tri.name)

            dt = ob.modifiers.new("KeepFWN", "DATA_TRANSFER")
            dt.object = donor
            dt.use_loop_data = True
            dt.data_types_loops = {"CUSTOM_NORMAL"}
            dt.loop_mapping = "POLYINTERP_LNORPROJ"
            with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob]):
                bpy.ops.object.modifier_apply(modifier=dt.name)
        finally:
            dm = donor.data
            bpy.data.objects.remove(donor, do_unlink=True)
            if dm.users == 0:
                bpy.data.meshes.remove(dm)

    ngons_after = sum(1 for p in ob.data.polygons if len(p.vertices) > 4)
    tris = sum(max(0, len(p.vertices) - 2) for p in ob.data.polygons)
    return {
        "object": ob.name,
        "tris": tris,
        "ngons": ngons_after,
        "has_custom_normals": bool(ob.data.has_custom_normals),
    }


def explode_bake_layout(target_obs, explode_dist=0.40, unexplode=False):
    """Explode or restore mechanical sub-parts + paired highpoly meshes for zero-occlusion Cycles baking."""
    if unexplode:
        restored = []
        for ob in target_obs:
            if "kalyeah_rest_loc" in ob:
                loc = tuple(float(c) for c in ob["kalyeah_rest_loc"])
                ob.location = Vector(loc)
                restored.append(ob.name)
        return {"action": "unexplode", "restored_objects": restored}

    # Group low/high pairs by stripped base name so matched pairs shift by identical offset!
    def _base_key(name):
        low = name.lower()
        for suf in ("_high", "_hp", "_low", "_lp", "_cage"):
            if low.endswith(suf):
                return low[: -len(suf)]
        return low

    groups = {}
    for ob in target_obs:
        groups.setdefault(_base_key(ob.name), []).append(ob)

    offsets_applied = {}
    for idx, (gkey, obs) in enumerate(sorted(groups.items())):
        direction = _EXPLODE_DIRS[idx % len(_EXPLODE_DIRS)]
        ring = 1 + (idx // len(_EXPLODE_DIRS))
        offset = direction * (float(explode_dist) * ring)
        for ob in obs:
            if "kalyeah_rest_loc" not in ob:
                ob["kalyeah_rest_loc"] = [float(ob.location.x), float(ob.location.y), float(ob.location.z)]
            rest_loc = Vector(tuple(float(c) for c in ob["kalyeah_rest_loc"]))
            exp_loc = rest_loc + offset

            # Store frame 0 = assembled rest, frame 1 = exploded bake pose in Blender 5.2 Channelbags
            _, _, cb = _ensure_channelbag(ob, f"Kalyeah_Explode_{ob.name}")
            for ax_i in range(3):
                fc = cb.fcurves.find("location", index=ax_i) or cb.fcurves.new("location", index=ax_i, group_name="Explode")
                kp0 = fc.keyframe_points.insert(0, float(rest_loc[ax_i]), options={"FAST"})
                kp1 = fc.keyframe_points.insert(1, float(exp_loc[ax_i]), options={"FAST"})
                kp0.interpolation = "CONSTANT"
                kp1.interpolation = "CONSTANT"
                fc.update()

            ob.location = exp_loc
            offsets_applied[ob.name] = [round(c, 4) for c in offset]

    return {"action": "explode", "group_count": len(groups), "offsets_m": offsets_applied}


def build_weapon_rig_and_sockets(weapon_obs, weapon_name="Weapon"):
    """Build Kalyeah v4.0 Weapon Armature (wpn_root/slide/mag/trigger/core + 5 sockets) and auto-skin parts."""
    # Compute combined world bounding box of weapon geometry (fallback defaults if empty)
    pts = []
    for ob in weapon_obs:
        mw = ob.matrix_world
        for v in ob.data.vertices:
            pts.append(mw @ v.co)

    if pts:
        x0, x1 = min(p.x for p in pts), max(p.x for p in pts)
        y0, y1 = min(p.y for p in pts), max(p.y for p in pts)  # -Y is muzzle forward!
        z0, z1 = min(p.z for p in pts), max(p.z for p in pts)
    else:
        x0, x1, y0, y1, z0, z1 = -0.04, 0.04, -0.55, 0.15, -0.08, 0.14

    cx = 0.5 * (x0 + x1)
    y_len = max(0.20, y1 - y0)
    z_len = max(0.08, z1 - z0)

    def _part_center(keywords, fallback):
        for ob in weapon_obs:
            if any(k in ob.name.lower() for k in keywords):
                vpts = [ob.matrix_world @ v.co for v in ob.data.vertices]
                if vpts:
                    return sum(vpts, Vector((0.0, 0.0, 0.0))) / len(vpts)
        return Vector(fallback)

    p_root = Vector((0.0, 0.0, 0.0))
    p_slide = _part_center(("slide", "bolt", "charge"), (cx, y0 + 0.45 * y_len, z0 + 0.78 * z_len))
    p_mag = _part_center(("mag", "clip", "drum"), (cx, y0 + 0.58 * y_len, z0 + 0.25 * z_len))
    p_trigger = _part_center(("trigger",), (cx, y0 + 0.72 * y_len, z0 + 0.42 * z_len))
    p_core = _part_center(("core", "energy", "barrel", "coil"), (cx, y0 + 0.35 * y_len, z0 + 0.60 * z_len))

    arm_name = f"Rig_{weapon_name}"
    arm_data = bpy.data.armatures.new(arm_name + "_Data")
    arm_ob = bpy.data.objects.new(arm_name, arm_data)
    bpy.context.scene.collection.objects.link(arm_ob)

    for o in bpy.context.scene.objects:
        o.select_set(False)
    arm_ob.select_set(True)
    bpy.context.view_layer.objects.active = arm_ob

    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    b_root = eb.new("wpn_root")
    b_root.head = p_root
    b_root.tail = p_root + Vector((0.0, -0.15, 0.0))
    b_root.use_deform = True

    bone_specs = [
        ("wpn_slide", p_slide, Vector((0.0, -0.10, 0.0))),
        ("wpn_mag", p_mag, Vector((0.0, 0.0, -0.10))),
        ("wpn_trigger", p_trigger, Vector((0.0, 0.0, -0.04))),
        ("wpn_core", p_core, Vector((0.0, -0.10, 0.0))),
    ]
    for bname, head_p, delta in bone_specs:
        b = eb.new(bname)
        b.head = head_p
        b.tail = head_p + delta
        b.parent = b_root
        b.use_deform = True

    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in arm_ob.pose.bones:
        pb.rotation_mode = "QUATERNION"

    # Create all 5 mandatory weapon sockets bone-parented to wpn_root (strict (1,1,1) scale!)
    socket_positions = {
        "socket_muzzle": Vector((cx, y0, z0 + 0.65 * z_len)),
        "socket_grip_L": Vector((cx, y0 + 0.32 * y_len, z0 + 0.38 * z_len)),
        "socket_shell_eject": Vector((x1 + 0.005, y0 + 0.55 * y_len, z0 + 0.72 * z_len)),
        "socket_holster": Vector((cx, y0 + 0.50 * y_len, z0 + 0.50 * z_len)),
        "socket_ads_eye": Vector((cx, y1 - 0.06, z1 + 0.035)),
    }
    root_bone = arm_ob.data.bones["wpn_root"]
    root_tail_mat = Matrix.Translation(root_bone.tail_local) @ root_bone.matrix_local.to_3x3().to_4x4()
    created_sockets = []
    for sname, spos in socket_positions.items():
        emp = bpy.data.objects.get(sname)
        if emp is None or emp.type != "EMPTY":
            emp = bpy.data.objects.new(sname, None)
            bpy.context.scene.collection.objects.link(emp)
        emp.empty_display_type = "ARROWS"
        emp.empty_display_size = 0.05
        emp.parent = arm_ob
        emp.parent_type = "BONE"
        emp.parent_bone = "wpn_root"
        emp.matrix_parent_inverse = root_tail_mat.inverted()
        emp.matrix_world = Matrix.Translation(spos)
        emp.scale = (1.0, 1.0, 1.0)
        created_sockets.append({"name": sname, "pos": [round(c, 4) for c in spos]})

    # Rigidly skin weapon meshes to matching mechanical bones
    skinned_parts = []
    for ob in weapon_obs:
        low = ob.name.lower()
        if any(k in low for k in ("slide", "bolt", "charge")):
            bname = "wpn_slide"
        elif any(k in low for k in ("mag", "clip", "drum")):
            bname = "wpn_mag"
        elif "trigger" in low:
            bname = "wpn_trigger"
        elif any(k in low for k in ("core", "coil", "energy")):
            bname = "wpn_core"
        else:
            bname = "wpn_root"

        ob.vertex_groups.clear()
        vg = ob.vertex_groups.new(name=bname)
        all_v = list(range(len(ob.data.vertices)))
        if all_v:
            vg.add(all_v, 1.0, "REPLACE")
        mod = next((m for m in ob.modifiers if m.type == "ARMATURE"), None) or ob.modifiers.new("Armature", "ARMATURE")
        mod.object = arm_ob
        skinned_parts.append({"object": ob.name, "bone": bname})

    return {
        "armature": arm_ob.name,
        "bones": list(WEAPON_DEFORM_BONES),
        "sockets": created_sockets,
        "skinned_parts": skinned_parts,
    }


def _assign_vfx_vertex_colors(mesh, per_vert_rgba):
    col = mesh.color_attributes.get("Col") or mesh.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            col.data[li].color = per_vert_rgba[vi]


def build_vfx_smear_arc(name="VFX_Melee_SmearArc", inner_r=0.45, outer_r=1.25, arc_deg=130.0, segs=16):
    """Build 64-tri (strictly within 40-80 tri budget!) melee smear ribbon arc with rectified UVs & erosion VC."""
    # segs=16 x 2 width strips = 32 quads = 64 triangles!
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    arc_rad = math.radians(float(arc_deg))
    rows = 3  # inner, mid (peak opacity/ridge), outer

    grid = []
    rgba_by_idx = {}
    for i in range(segs + 1):
        u = i / float(segs)
        ang = -0.5 * arc_rad + u * arc_rad
        # Taper ribbon width cleanly at trailing tail (u=0) -> full width at leading edge (u=1)
        taper = 0.20 + 0.80 * (u ** 0.75)
        r_mid = 0.5 * (inner_r + outer_r)
        half_w = 0.5 * (outer_r - inner_r) * taper
        ring_vs = []
        for j in range(rows):
            v_param = j / float(rows - 1)  # 0=inner, 0.5=mid, 1=outer
            r = (r_mid - half_w) + v_param * (2.0 * half_w)
            # Subtle upward cup at mid ridge for 3P readability
            z_cup = 0.03 * math.sin(v_param * math.pi) * taper
            x = r * math.sin(ang)
            y = -r * math.cos(ang)  # Sweeps in front of -Y facing hero
            bv = bm.verts.new((x, y, z_cup))
            ring_vs.append((bv, u, v_param))
        grid.append(ring_vs)

    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    for i in range(segs + 1):
        for j in range(rows):
            bv, u, v_param = grid[i][j]
            erosion = u  # R: 0 tail -> 1 leading blade edge
            soft = math.sin(v_param * math.pi)  # G: 0 at inner/outer edge, 1 center
            phase = u  # B: sweep phase
            fade = u * soft  # A: soft alpha fade at edges and tail
            rgba_by_idx[bv.index] = (erosion, soft, phase, fade)

    for i in range(segs):
        for j in range(rows - 1):
            v00, u00, vp00 = grid[i][j]
            v10, u10, vp10 = grid[i + 1][j]
            v11, u11, vp11 = grid[i + 1][j + 1]
            v01, u01, vp01 = grid[i][j + 1]
            f = bm.faces.new((v00, v10, v11, v01))
            f.smooth = True
            for l, uv in zip(f.loops, [(u00, vp00), (u10, vp10), (u11, vp11), (u01, vp01)]):
                l[uv_layer].uv = uv

    bmesh.ops.triangulate(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    _assign_vfx_vertex_colors(mesh, rgba_by_idx)
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob, {"name": ob.name, "type": "smear", "tris": len(mesh.polygons), "within_40_80_budget": 40 <= len(mesh.polygons) <= 80}


def build_vfx_shockwave_ring(name="VFX_Shockwave_Ring", inner_r=0.45, outer_r=1.80, dome_h=0.14, segs=16):
    """Build 64-tri (strictly within 40-80 tri budget!) polar-UV shockwave ring / ground AoE telegraph."""
    # segs=16 x 2 concentric rings = 32 quads = 64 triangles!
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    rows = 3  # inner, peak ridge, outer

    rings = []
    rgba_by_idx = {}
    for j in range(rows):
        v_rad = j / float(rows - 1)
        r = inner_r + v_rad * (outer_r - inner_r)
        z = dome_h * math.sin(v_rad * math.pi)
        ring_vs = []
        for i in range(segs):
            a = 2.0 * math.pi * (i / float(segs))
            bv = bm.verts.new((r * math.cos(a), r * math.sin(a), z))
            ring_vs.append(bv)
        rings.append((ring_vs, v_rad))

    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    for j in range(rows):
        ring_vs, v_rad = rings[j]
        for i, bv in enumerate(ring_vs):
            u_ang = i / float(segs)
            soft = math.sin(v_rad * math.pi)
            rgba_by_idx[bv.index] = (v_rad, soft, u_ang, soft)

    for j in range(rows - 1):
        r0, vr0 = rings[j]
        r1, vr1 = rings[j + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            u0 = i / float(segs)
            u1 = (i + 1) / float(segs)
            f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
            f.smooth = True
            for l, uv in zip(f.loops, [(u0, vr0), (u1, vr0), (u1, vr1), (u0, vr1)]):
                l[uv_layer].uv = uv

    bmesh.ops.triangulate(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    _assign_vfx_vertex_colors(mesh, rgba_by_idx)
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob, {"name": ob.name, "type": "shockwave", "tris": len(mesh.polygons), "within_40_80_budget": 40 <= len(mesh.polygons) <= 80}


def build_vfx_energy_beam(name="VFX_Energy_Beam", radius=0.12, length=4.0, sides=8, len_segs=3):
    """Build 48-tri (strictly within 40-80 tri budget!) open octagonal energy beam/tether mesh."""
    # sides=8 x len_segs=3 = 24 quads = 48 triangles (zero wasted end caps!)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    rings = []
    rgba_by_idx = {}
    for j in range(len_segs + 1):
        v_len = j / float(len_segs)
        y = -v_len * length  # Fires along Kalyeah -Y forward axis
        # Slight pinch at origin & tip
        r_cur = radius * (0.75 + 0.25 * math.sin(v_len * math.pi))
        ring_vs = []
        for i in range(sides):
            a = 2.0 * math.pi * (i / float(sides))
            bv = bm.verts.new((r_cur * math.cos(a), y, r_cur * math.sin(a)))
            ring_vs.append(bv)
        rings.append((ring_vs, v_len))

    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    for j in range(len_segs + 1):
        ring_vs, v_len = rings[j]
        end_taper = math.sin(v_len * math.pi) if j in (0, len_segs) else 1.0
        for i, bv in enumerate(ring_vs):
            u_circ = i / float(sides)
            rgba_by_idx[bv.index] = (v_len, 1.0, u_circ, end_taper)

    for j in range(len_segs):
        r0, vl0 = rings[j]
        r1, vl1 = rings[j + 1]
        for i in range(sides):
            ni = (i + 1) % sides
            u0 = i / float(sides)
            u1 = (i + 1) / float(sides)
            f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
            f.smooth = True
            for l, uv in zip(f.loops, [(u0, vl0), (u1, vl0), (u1, vl1), (u0, vl1)]):
                l[uv_layer].uv = uv

    bmesh.ops.triangulate(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    _assign_vfx_vertex_colors(mesh, rgba_by_idx)
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob, {"name": ob.name, "type": "beam", "tris": len(mesh.polygons), "within_40_80_budget": 40 <= len(mesh.polygons) <= 80}


def run(
    objects=None,
    weapon_name="Weapon",
    apply_fwn=False,
    bevel_width=0.004,
    bevel_angle_deg=35.0,
    explode_bake=False,
    unexplode=False,
    explode_dist=0.40,
    build_rig=False,
    build_vfx="",
    save_blend="",
):
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    if objects:
        targets = [bpy.data.objects[n] for n in objects if n in bpy.data.objects and bpy.data.objects[n].type == "MESH"]
    else:
        targets = [
            o for o in bpy.context.scene.objects
            if o.type == "MESH" and o.visible_get() and not o.name.startswith("VFX_")
        ]

    fwn_results = []
    if apply_fwn:
        for ob in targets:
            fwn_results.append(apply_bevel_and_fwn(ob, bevel_width=bevel_width, bevel_angle_deg=bevel_angle_deg))

    explode_info = None
    if explode_bake or unexplode:
        explode_info = explode_bake_layout(targets, explode_dist=explode_dist, unexplode=unexplode)

    rig_info = None
    if build_rig:
        rig_info = build_weapon_rig_and_sockets(targets, weapon_name=weapon_name)

    vfx_results = []
    if build_vfx:
        kinds = ["smear", "shockwave", "beam"] if build_vfx == "all" else [build_vfx]
        for k in kinds:
            if k == "smear":
                _, info = build_vfx_smear_arc()
                vfx_results.append(info)
            elif k == "shockwave":
                _, info = build_vfx_shockwave_ring()
                vfx_results.append(info)
            elif k == "beam":
                _, info = build_vfx_energy_beam()
                vfx_results.append(info)

    if save_blend:
        abs_save = os.path.abspath(save_blend)
        os.makedirs(os.path.dirname(abs_save), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=abs_save)

    vfx_budget_ok = all(v.get("within_40_80_budget", True) for v in vfx_results)
    return {
        "ok": vfx_budget_ok,
        "weapon_name": weapon_name,
        "fwn_results": fwn_results,
        "explode_bake": explode_info,
        "weapon_rig": rig_info,
        "vfx_meshes": vfx_results,
        "save_blend": os.path.abspath(save_blend) if save_blend else "",
    }


def _parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Kalyeah v4.0 Hard-Surface Weapon Prep, Mechanical Rig & VFX Mesh Builder")
    p.add_argument("--objects", nargs="*", default=None)
    p.add_argument("--weapon-name", default="Weapon")
    p.add_argument("--apply-fwn", action="store_true")
    p.add_argument("--bevel-width", type=float, default=0.004)
    p.add_argument("--bevel-angle-deg", type=float, default=35.0)
    p.add_argument("--explode-bake", action="store_true")
    p.add_argument("--unexplode", action="store_true")
    p.add_argument("--explode-dist", type=float, default=0.40)
    p.add_argument("--build-rig", action="store_true")
    p.add_argument("--build-vfx", choices=["", "smear", "shockwave", "beam", "all"], default="")
    p.add_argument("--save", default="")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    res = run(
        objects=args.objects,
        weapon_name=args.weapon_name,
        apply_fwn=args.apply_fwn,
        bevel_width=args.bevel_width,
        bevel_angle_deg=args.bevel_angle_deg,
        explode_bake=args.explode_bake,
        unexplode=args.unexplode,
        explode_dist=args.explode_dist,
        build_rig=args.build_rig,
        build_vfx=args.build_vfx,
        save_blend=args.save,
    )
    print("@@JSON@@" + json.dumps(res))
    if not res.get("ok"):
        sys.exit(1)
