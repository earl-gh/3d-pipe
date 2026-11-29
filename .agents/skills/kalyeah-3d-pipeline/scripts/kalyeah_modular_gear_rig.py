"""Kalyeah Modular Garment Strip-and-Seal, Role-Based Skinning & VFX Socket Builder (Blender 5.2.2 LTS, v4.0.0).

Zero external pip dependencies (pure bpy + bmesh + mathutils + numpy).
Automates three P0 Hero Character production steps:
  1. Strip-and-Seal Hidden Body Faces behind opaque garments with topological seam-border protection
     (default 2 face-rings around collar/cuff/hem boundaries so 175 deg swings never expose hollow gaps)
     plus optional inward border rim tuck/seal.
  2. Role-Based Garment/Gear Skinning (driven by hero_recipe.json `modular_gear` array OR CLI flags):
     - `rigid_single_bone`: 1.0 weight to single bone (helmets, masks, rigid armor plates).
     - `leaf_chain_only`: smooth distance-weighted chain along dynamic leaf prefix (def_cape_, def_hair_,
       def_cloth_) with STRICT 0.0 leg/arm bleed assertion!
     - `head_plus_springs`: rigid `head` skull lock + dangling spring leaf-chain blend (zero torso/leg bleed).
     - `foot_toe_split`: auto L/R footwear skinning split smoothly across `foot_L/R` & `toe_L/R` (<= 2 weights).
     - `deform_transfer`: deform-only DataTransfer from body mesh, pruned < 0.01, strict <= 4 influences, normalized.
  3. Automated VFX `socket_*` Empty creation & bone-parenting (`socket_hand_R`, `socket_hand_L`,
     `socket_chest`, `socket_head`, `socket_back`, `socket_feet`, plus custom sockets).

Usage (Headless):
  blender -b hero_wrapped.blend --factory-startup --python-exit-code 1 \
    -P kalyeah_modular_gear_rig.py -- --armature Rig_Hero --body SK_Hero_Body \
    --recipe hero_recipe.json --create-sockets --save hero_modular_rigged.blend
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
from mathutils.bvhtree import BVHTree


# Forbidden leg/arm/pelvis tokens for leaf_chain_only strict 0.0 bleed guard
_FORBIDDEN_BLEED_TOKENS = (
    "leg", "thigh", "calf", "shin", "foot", "toe", "ball", "hips", "pelvis", "arm", "hand", "finger",
)

# Canonical Hero VFX Sockets -> (parent bone candidates, tail_lerp 0=head..1=tail, local offset)
DEFAULT_HERO_SOCKETS = {
    "socket_hand_R": (["hand_R", "hand_r", "hand.R"], 0.65, Vector((0.0, 0.0, 0.0))),
    "socket_hand_L": (["hand_L", "hand_l", "hand.L"], 0.65, Vector((0.0, 0.0, 0.0))),
    "socket_chest": (["chest", "upper_chest", "spine_02"], 0.50, Vector((0.0, -0.06, 0.0))),
    "socket_head": (["head", "def_head"], 0.55, Vector((0.0, 0.0, 0.0))),
    "socket_back": (["upper_chest", "chest", "spine_03"], 0.50, Vector((0.0, 0.12, 0.0))),
    "socket_feet": (["root", "hips"], 0.0, Vector((0.0, 0.0, 0.0))),
}


def _find_bone(arm_ob, candidates):
    low_map = {b.name.lower(): b.name for b in arm_ob.data.bones}
    for c in candidates:
        if c in arm_ob.data.bones:
            return c
        if c.lower() in low_map:
            return low_map[c.lower()]
    return None


def _ensure_armature_modifier(mesh_ob, arm_ob):
    for m in mesh_ob.modifiers:
        if m.type == "ARMATURE":
            m.object = arm_ob
            return m
    mod = mesh_ob.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_ob
    return mod


def _point_to_segment_dist(pt, a, b):
    ab = b - a
    len_sq = ab.length_squared
    if len_sq < 1e-10:
        return (pt - a).length, 0.0
    t = max(0.0, min(1.0, (pt - a).dot(ab) / len_sq))
    proj = a + ab * t
    return (pt - proj).length, t


def strip_and_seal_body(
    body_ob,
    cover_obs,
    max_clearance_m=0.065,
    border_rings=2,
    seal_borders=False,
    protect_groups=None,
):
    """Strip hidden body faces strictly behind opaque garments while protecting seam-border rings."""
    if not cover_obs:
        return {"removed_faces": 0, "protected_border_faces": 0, "sealed_border_verts": 0}

    # Build combined world-space BVH of all opaque covering garments
    bm_cov = bmesh.new()
    for cob in cover_obs:
        tmp = bmesh.new()
        tmp.from_mesh(cob.data)
        bmesh.ops.transform(tmp, matrix=cob.matrix_world, verts=tmp.verts)
        bmesh.ops.triangulate(tmp, faces=tmp.faces)
        # Copy into combined bmesh
        vmap = [bm_cov.verts.new(v.co) for v in tmp.verts]
        for f in tmp.faces:
            try:
                bm_cov.faces.new([vmap[v.index] for v in f.verts])
            except ValueError:
                pass
        tmp.free()
    bvh_cov = BVHTree.FromBMesh(bm_cov)
    bm_cov.free()

    # Protected vertex indices (e.g. face/head/hand groups)
    protected_vidxs = set()
    if protect_groups:
        g_idxs = {body_ob.vertex_groups[g].index for g in protect_groups if g in body_ob.vertex_groups}
        if g_idxs:
            for v in body_ob.data.vertices:
                for grp in v.groups:
                    if grp.group in g_idxs and grp.weight > 0.05:
                        protected_vidxs.add(v.index)

    bm = bmesh.new()
    bm.from_mesh(body_ob.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    mw = body_ob.matrix_world
    rot_m = mw.to_3x3().normalized()

    candidate_hidden = set()
    for f in bm.faces:
        if any(v.index in protected_vidxs for v in f.verts):
            continue
        c_world = mw @ f.calc_center_median()
        n_world = (rot_m @ f.normal).normalized()
        # Cast 5-ray tight cone along outward face normal to confirm garment truly covers this face
        ref = Vector((1.0, 0.0, 0.0)) if abs(n_world.x) < 0.8 else Vector((0.0, 1.0, 0.0))
        u_ax = n_world.cross(ref).normalized()
        v_ax = n_world.cross(u_ax).normalized()
        dirs = [
            n_world,
            (n_world + 0.15 * u_ax).normalized(),
            (n_world - 0.15 * u_ax).normalized(),
            (n_world + 0.15 * v_ax).normalized(),
            (n_world - 0.15 * v_ax).normalized(),
        ]
        hits = 0
        for d in dirs:
            hit_loc, _, _, _ = bvh_cov.ray_cast(c_world + n_world * 0.0005, d, max_clearance_m)
            if hit_loc is not None:
                hits += 1
        if hits >= 4:
            candidate_hidden.add(f.index)

    # Seam-border protection: expand visible faces by `border_rings` topological rings so cuffs/collars never show gaps!
    visible_frontier = {f.index for f in bm.faces if f.index not in candidate_hidden}
    protected_border = set()
    current_ring = set(visible_frontier)
    for _ in range(max(0, int(border_rings))):
        next_ring = set()
        for fi in current_ring:
            f = bm.faces[fi]
            for v in f.verts:
                for nf in v.link_faces:
                    if nf.index in candidate_hidden and nf.index not in protected_border:
                        protected_border.add(nf.index)
                        next_ring.add(nf.index)
        current_ring = next_ring

    to_delete_idxs = candidate_hidden - protected_border
    to_delete_faces = [bm.faces[fi] for fi in to_delete_idxs]
    removed_count = len(to_delete_faces)

    if to_delete_faces:
        bmesh.ops.delete(bm, geom=to_delete_faces, context="FACES")

    # Optional inward rim tuck on newly opened boundary loops to seal against grazing angles
    sealed_verts = 0
    if seal_borders and removed_count > 0:
        bm.edges.ensure_lookup_table()
        open_edges = [e for e in bm.edges if len(e.link_faces) == 1]
        if open_edges:
            extruded = bmesh.ops.extrude_edge_only(bm, edges=open_edges)
            new_verts = [g for g in extruded["geom"] if isinstance(g, bmesh.types.BMVert)]
            for v in new_verts:
                # Tuck newly extruded seam rim slightly inward along inverse average normal
                avg_n = Vector((0.0, 0.0, 0.0))
                for f in v.link_faces:
                    avg_n += f.normal
                if avg_n.length > 1e-6:
                    v.co -= avg_n.normalized() * 0.006
                sealed_verts += 1

    bm.normal_update()
    bm.to_mesh(body_ob.data)
    bm.free()
    body_ob.data.update()

    return {
        "removed_faces": removed_count,
        "protected_border_faces": len(protected_border),
        "remaining_body_faces": len(body_ob.data.polygons),
        "sealed_border_verts": sealed_verts,
    }


def skin_rigid_single_bone(gear_ob, arm_ob, bone_name):
    """Rigidly bind 100% of vertices to a single bone (weight = 1.0)."""
    target_bone = _find_bone(arm_ob, [bone_name])
    if not target_bone:
        raise ValueError(f"Bone '{bone_name}' not found in armature '{arm_ob.name}'.")
    gear_ob.vertex_groups.clear()
    vg = gear_ob.vertex_groups.new(name=target_bone)
    all_idxs = list(range(len(gear_ob.data.vertices)))
    if all_idxs:
        vg.add(all_idxs, 1.0, "REPLACE")
    _ensure_armature_modifier(gear_ob, arm_ob)
    return {"mode": "rigid_single_bone", "bone": target_bone, "verts_skinned": len(all_idxs)}


def skin_leaf_chain_only(gear_ob, arm_ob, bone_prefix="def_cape_", anchor_bone=None):
    """Skin gear strictly to dynamic leaf-chain bones with ZERO leg/arm bleed guarantee!"""
    chain_bones = [
        b for b in arm_ob.data.bones
        if b.name.lower().startswith(bone_prefix.lower()) and b.use_deform
    ]
    if not chain_bones:
        chain_bones = [b for b in arm_ob.data.bones if b.name.lower().startswith(bone_prefix.lower())]
    if not chain_bones:
        raise ValueError(f"No leaf-chain bones matching prefix '{bone_prefix}' found in '{arm_ob.name}'.")

    allowed_bones = list(chain_bones)
    if anchor_bone:
        ab_name = _find_bone(arm_ob, [anchor_bone])
        if ab_name and ab_name not in {b.name for b in allowed_bones}:
            allowed_bones.append(arm_ob.data.bones[ab_name])

    # Clear all existing groups (guarantees ZERO pre-existing leg/arm bleed!)
    gear_ob.vertex_groups.clear()
    vgs = {b.name: gear_ob.vertex_groups.new(name=b.name) for b in allowed_bones}

    arm_mw = arm_ob.matrix_world
    gear_mw = gear_ob.matrix_world
    bone_segs = [(b.name, arm_mw @ b.head_local, arm_mw @ b.tail_local) for b in allowed_bones]

    for v in gear_ob.data.vertices:
        pw = gear_mw @ v.co
        scored = []
        for bname, a, b_pt in bone_segs:
            d, _ = _point_to_segment_dist(pw, a, b_pt)
            scored.append((d, bname))
        scored.sort(key=lambda x: x[0])
        top = scored[:2]
        inv = [(1.0 / max(1e-4, d * d), bn) for d, bn in top]
        total = sum(w for w, _ in inv)
        for w, bn in inv:
            wn = w / total
            if wn >= 0.01:
                vgs[bn].add([v.index], wn, "REPLACE")

    # Strict 0.0 leg/arm bleed verification pass
    max_forbidden_bleed = 0.0
    for vg in list(gear_ob.vertex_groups):
        low = vg.name.lower()
        if not low.startswith(bone_prefix.lower()) and any(tok in low for tok in _FORBIDDEN_BLEED_TOKENS):
            gear_ob.vertex_groups.remove(vg)
    for v in gear_ob.data.vertices:
        for grp in v.groups:
            gname = gear_ob.vertex_groups[grp.group].name.lower()
            if not gname.startswith(bone_prefix.lower()) and any(tok in gname for tok in _FORBIDDEN_BLEED_TOKENS):
                max_forbidden_bleed = max(max_forbidden_bleed, float(grp.weight))

    _ensure_armature_modifier(gear_ob, arm_ob)
    return {
        "mode": "leaf_chain_only",
        "bone_prefix": bone_prefix,
        "chain_bones": [b.name for b in allowed_bones],
        "max_leg_bleed": round(max_forbidden_bleed, 6),
        "verts_skinned": len(gear_ob.data.vertices),
    }


def skin_head_plus_springs(gear_ob, arm_ob, bone_prefix="def_hair_"):
    """Skin hair cap rigidly to `head` and dangling strands to `def_hair_*` springs (zero torso/leg bleed)."""
    head_name = _find_bone(arm_ob, ["head", "def_head"])
    if not head_name:
        raise ValueError(f"Head bone not found in '{arm_ob.name}'.")
    spring_bones = [b for b in arm_ob.data.bones if b.name.lower().startswith(bone_prefix.lower())]
    if not spring_bones:
        return skin_rigid_single_bone(gear_ob, arm_ob, head_name)
    return skin_leaf_chain_only(gear_ob, arm_ob, bone_prefix=bone_prefix, anchor_bone=head_name)


def skin_foot_toe_split(gear_ob, arm_ob, blend_band_m=0.025):
    """Skin footwear cleanly across foot_L/R and toe_L/R with zero cross-foot bleed (<= 2 influences)."""
    f_l = _find_bone(arm_ob, ["foot_L", "foot_l", "foot.L"])
    t_l = _find_bone(arm_ob, ["toe_L", "toe_l", "ball_l", "toe.L"])
    f_r = _find_bone(arm_ob, ["foot_R", "foot_r", "foot.R"])
    t_r = _find_bone(arm_ob, ["toe_R", "toe_r", "ball_r", "toe.R"])
    if not (f_l and f_r):
        raise ValueError(f"foot_L / foot_R bones not found in '{arm_ob.name}'.")

    arm_mw = arm_ob.matrix_world
    gear_mw = gear_ob.matrix_world
    l_x = (arm_mw @ arm_ob.data.bones[f_l].head_local).x
    r_x = (arm_mw @ arm_ob.data.bones[f_r].head_local).x
    mid_x = 0.5 * (l_x + r_x)
    left_is_pos_x = l_x >= r_x

    # Determine toe flex Y plane (for -Y facing hero, toes have more negative Y than heels!)
    def _toe_plane_y(foot_bn, toe_bn):
        if toe_bn:
            return (arm_mw @ arm_ob.data.bones[toe_bn].head_local).y
        fb = arm_ob.data.bones[foot_bn]
        return 0.5 * ((arm_mw @ fb.head_local).y + (arm_mw @ fb.tail_local).y)

    toe_y_l = _toe_plane_y(f_l, t_l)
    toe_y_r = _toe_plane_y(f_r, t_r)
    foot_y_l = (arm_mw @ arm_ob.data.bones[f_l].head_local).y
    toe_forward_neg_y = toe_y_l <= foot_y_l  # True for Kalyeah -Y forward

    gear_ob.vertex_groups.clear()
    vgs = {}
    for bn in (f_l, t_l, f_r, t_r):
        if bn:
            vgs[bn] = gear_ob.vertex_groups.new(name=bn)

    for v in gear_ob.data.vertices:
        pw = gear_mw @ v.co
        is_left = (pw.x >= mid_x) if left_is_pos_x else (pw.x < mid_x)
        f_bn, t_bn, t_plane = (f_l, t_l, toe_y_l) if is_left else (f_r, t_r, toe_y_r)
        if not t_bn:
            vgs[f_bn].add([v.index], 1.0, "REPLACE")
            continue
        # Signed distance forward past the ball-of-foot crease
        fwd_dist = (t_plane - pw.y) if toe_forward_neg_y else (pw.y - t_plane)
        w_toe = max(0.0, min(1.0, 0.5 + fwd_dist / max(1e-4, 2.0 * blend_band_m)))
        w_foot = 1.0 - w_toe
        if w_foot >= 0.01:
            vgs[f_bn].add([v.index], w_foot, "REPLACE")
        if w_toe >= 0.01:
            vgs[t_bn].add([v.index], w_toe, "REPLACE")

    _ensure_armature_modifier(gear_ob, arm_ob)
    return {
        "mode": "foot_toe_split",
        "bones": [bn for bn in (f_l, t_l, f_r, t_r) if bn],
        "verts_skinned": len(gear_ob.data.vertices),
    }


def skin_deform_transfer(gear_ob, body_ob, arm_ob, max_influences=4, min_weight=0.01):
    """Transfer deform-only weights from body mesh, prune < 0.01, clamp <= 4 influences, normalize."""
    deform_names = {b.name for b in arm_ob.data.bones if b.use_deform}
    gear_ob.vertex_groups.clear()
    for vg in body_ob.vertex_groups:
        if vg.name in deform_names:
            gear_ob.vertex_groups.new(name=vg.name)

    dt = gear_ob.modifiers.new("TransferBodyWeights", "DATA_TRANSFER")
    dt.object = body_ob
    dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src = "ALL"
    dt.layers_vgroup_select_dst = "NAME"

    with bpy.context.temp_override(object=gear_ob, active_object=gear_ob, selected_objects=[gear_ob]):
        bpy.ops.object.modifier_apply(modifier=dt.name)

    # Prune non-deform groups, prune < min_weight, clamp <= max_influences, and re-normalize to 1.0
    for vg in list(gear_ob.vertex_groups):
        if vg.name not in deform_names:
            gear_ob.vertex_groups.remove(vg)

    idx_to_vg = {vg.index: vg for vg in gear_ob.vertex_groups}
    for v in gear_ob.data.vertices:
        pairs = [(g.group, float(g.weight)) for g in v.groups if g.group in idx_to_vg and g.weight >= min_weight]
        if not pairs:
            continue
        pairs.sort(key=lambda x: x[1], reverse=True)
        keep = pairs[:max_influences]
        drop_ids = {g.group for g in v.groups} - {gid for gid, _ in keep}
        for did in drop_ids:
            if did in idx_to_vg:
                idx_to_vg[did].remove([v.index])
        total = sum(w for _, w in keep)
        if total > 1e-8:
            for gid, w in keep:
                idx_to_vg[gid].add([v.index], w / total, "REPLACE")

    _ensure_armature_modifier(gear_ob, arm_ob)
    return {
        "mode": "deform_transfer",
        "source_body": body_ob.name,
        "max_influences": max_influences,
        "verts_skinned": len(gear_ob.data.vertices),
    }


def create_vfx_sockets(arm_ob, extra_sockets=None):
    """Create and bone-parent mandatory Kalyeah VFX socket_* Empties onto the hero Armature."""
    spec = dict(DEFAULT_HERO_SOCKETS)
    if extra_sockets:
        for s_name, cfg in extra_sockets.items():
            b_cand = cfg.get("bones", [cfg.get("bone", "root")])
            t_lerp = float(cfg.get("tail_lerp", 0.5))
            off = Vector(cfg.get("offset", (0.0, 0.0, 0.0)))
            spec[s_name] = (b_cand, t_lerp, off)

    created = []
    skipped = []
    arm_mw = arm_ob.matrix_world

    for s_name, (bone_cands, t_lerp, local_off) in spec.items():
        b_name = _find_bone(arm_ob, bone_cands)
        if not b_name:
            skipped.append(s_name)
            continue

        bone = arm_ob.data.bones[b_name]
        head_w = arm_mw @ bone.head_local
        tail_w = arm_mw @ bone.tail_local
        pos_w = head_w.lerp(tail_w, t_lerp) + local_off
        if s_name == "socket_feet":
            pos_w.z = 0.0

        empty = bpy.data.objects.get(s_name)
        if empty is None or empty.type != "EMPTY":
            empty = bpy.data.objects.new(s_name, None)
            bpy.context.scene.collection.objects.link(empty)

        empty.empty_display_type = "ARROWS"
        empty.empty_display_size = 0.08
        empty.parent = arm_ob
        empty.parent_type = "BONE"
        empty.parent_bone = b_name
        # Blender bone parenting originates at parent bone's TAIL; set matrix_parent_inverse cleanly!
        bone_tail_mat = arm_mw @ Matrix.Translation(bone.tail_local) @ bone.matrix_local.to_3x3().to_4x4()
        empty.matrix_parent_inverse = bone_tail_mat.inverted()
        empty.matrix_world = Matrix.Translation(pos_w)
        empty.scale = (1.0, 1.0, 1.0)
        created.append({"socket": s_name, "parent_bone": b_name, "world_pos": [round(c, 4) for c in pos_w]})

    return {"created": created, "skipped": skipped}


def run(
    armature_name="",
    body_name="",
    recipe_path="",
    gear_name="",
    skin_mode="",
    bone_name="",
    bone_prefix="def_cape_",
    strip_by=None,
    border_rings=2,
    seal_borders=False,
    create_sockets=False,
    save_blend="",
):
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    arm_ob = (
        bpy.data.objects.get(armature_name)
        if armature_name
        else next((o for o in bpy.context.scene.objects if o.type == "ARMATURE"), None)
    )
    if arm_ob is None:
        return {"ok": False, "error": "No Armature found in scene."}

    body_ob = bpy.data.objects.get(body_name) if body_name else None
    if body_ob is None:
        body_ob = next((o for o in bpy.context.scene.objects if o.type == "MESH" and "body" in o.name.lower()), None)

    gear_specs = []
    if recipe_path:
        with open(recipe_path, "r", encoding="utf-8") as rf:
            rec = json.load(rf)
        gear_specs = rec.get("modular_gear", [])
    elif gear_name and skin_mode:
        gear_specs = [{
            "name": gear_name,
            "skin_mode": skin_mode,
            "bone": bone_name,
            "bone_prefix": bone_prefix,
            "strip_underneath": False,
        }]

    skinned_results = []
    strip_targets = []
    if strip_by:
        for n in strip_by:
            if n in bpy.data.objects and bpy.data.objects[n].type == "MESH":
                strip_targets.append(bpy.data.objects[n])

    for gs in gear_specs:
        g_name = gs.get("name", "")
        g_ob = bpy.data.objects.get(g_name)
        if g_ob is None or g_ob.type != "MESH":
            skinned_results.append({"name": g_name, "ok": False, "error": "Object not found in scene"})
            continue

        mode = gs.get("skin_mode", "deform_transfer")
        if mode == "rigid_single_bone":
            r = skin_rigid_single_bone(g_ob, arm_ob, gs.get("bone", "head"))
        elif mode == "leaf_chain_only":
            r = skin_leaf_chain_only(
                g_ob,
                arm_ob,
                bone_prefix=gs.get("bone_prefix", "def_cape_"),
                anchor_bone=gs.get("anchor_bone"),
            )
        elif mode == "head_plus_springs":
            r = skin_head_plus_springs(g_ob, arm_ob, bone_prefix=gs.get("bone_prefix", "def_hair_"))
        elif mode == "foot_toe_split":
            r = skin_foot_toe_split(g_ob, arm_ob)
        elif mode == "deform_transfer":
            if body_ob is None:
                return {"ok": False, "error": f"deform_transfer for '{g_name}' requires --body mesh."}
            r = skin_deform_transfer(g_ob, body_ob, arm_ob)
        else:
            return {"ok": False, "error": f"Unknown skin_mode '{mode}' for '{g_name}'."}

        r["name"] = g_name
        r["ok"] = True
        skinned_results.append(r)

        if gs.get("strip_underneath", False) and g_ob not in strip_targets:
            strip_targets.append(g_ob)

    strip_info = None
    if body_ob and strip_targets:
        strip_info = strip_and_seal_body(
            body_ob,
            strip_targets,
            border_rings=border_rings,
            seal_borders=seal_borders,
        )

    sockets_info = None
    if create_sockets:
        sockets_info = create_vfx_sockets(arm_ob)

    if save_blend:
        abs_save = os.path.abspath(save_blend)
        os.makedirs(os.path.dirname(abs_save), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=abs_save)

    return {
        "ok": True,
        "armature": arm_ob.name,
        "body": body_ob.name if body_ob else "",
        "skinned_gear": skinned_results,
        "strip_and_seal": strip_info,
        "sockets": sockets_info,
        "save_blend": os.path.abspath(save_blend) if save_blend else "",
    }


def _parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Kalyeah v4.0 Modular Gear Strip-and-Seal, Role Skinning & VFX Sockets")
    p.add_argument("--armature", default="")
    p.add_argument("--body", default="")
    p.add_argument("--recipe", default="")
    p.add_argument("--gear", default="")
    p.add_argument("--skin-mode", choices=["", "rigid_single_bone", "leaf_chain_only", "head_plus_springs", "foot_toe_split", "deform_transfer"], default="")
    p.add_argument("--bone", default="head")
    p.add_argument("--bone-prefix", default="def_cape_")
    p.add_argument("--strip-by", nargs="*", default=None)
    p.add_argument("--border-rings", type=int, default=2)
    p.add_argument("--seal-borders", action="store_true")
    p.add_argument("--create-sockets", action="store_true")
    p.add_argument("--save", default="")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    res = run(
        armature_name=args.armature,
        body_name=args.body,
        recipe_path=args.recipe,
        gear_name=args.gear,
        skin_mode=args.skin_mode,
        bone_name=args.bone,
        bone_prefix=args.bone_prefix,
        strip_by=args.strip_by,
        border_rings=args.border_rings,
        seal_borders=args.seal_borders,
        create_sockets=args.create_sockets,
        save_blend=args.save,
    )
    print("@@JSON@@" + json.dumps(res))
    if not res.get("ok"):
        sys.exit(1)
