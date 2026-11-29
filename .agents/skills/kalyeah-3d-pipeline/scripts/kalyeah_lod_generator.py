"""Kalyeah Protected-Topology LOD1/LOD2 & Mobile Bone-LOD Weight Stripper (Blender 5.2.2 LTS, v4.0.0).

Zero external pip dependencies (pure bpy + re + json).
Generates Unity LODGroup-ready _LOD1 (~50% tris, <=55 deform bones, <=6 springs, <=4 weights)
and _LOD2 (~25% tris, <=32 deform bones, 0 springs, strict <=2 weights) while:
  1. Preserving custom split normals via TRIANGULATE modifier (keep_custom_normals=True) +
     DATA_TRANSFER (CUSTOM_NORMAL from LOD0) instead of destructive bmesh.ops.triangulate.
  2. Delimiting decimation along UV seams, sharp edges, and material boundaries while protecting
     both full-body upper-22% heads AND standalone head/face/hair/mask meshes.
  3. Reading bone-LOD budgets & drop prefixes from resources/kalyeah_spec.json with collision-free
     token matching (so "ring" NEVER collapses "spring" or "earring"!).
  4. Organizing generated LOD1/LOD2 into dedicated hidden collections so active LOD0 stays clean.
  5. Enforcing strict <0.01 weight pruning (with strongest-group fallback) and asserting actual
     decimated triangle counts, bone counts, and spring counts against locked v4.0 caps.

Usage (Headless):
  blender -b hero.blend --factory-startup --python-exit-code 1 \
    -P kalyeah_lod_generator.py -- --objects SM_Hero_Body --armature Armature --save hero_lods.blend
"""

import argparse
import json
import os
import re
import sys

try:
    import bpy  # noqa: F401
except ImportError:
    raise SystemExit((__doc__ or "") + "\nThis script runs inside Blender 5.2.2 LTS. See Usage above.")
import bpy

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC_PATH = os.path.join(SKILL_DIR, "resources", "kalyeah_spec.json")

HEAD_OBJECT_KEYWORDS = ("head", "face", "mask", "helmet", "hair", "hood", "hat", "brow", "eye", "jaw")
HEAD_BONE_NAMES = {"head", "neck", "jaw", "eye_l", "eye_r", "eyelid_upper_l", "eyelid_lower_l", "eyelid_upper_r", "eyelid_lower_r"}
PROTECTED_CORE_BONES = {
    "root", "hips", "spine", "chest", "upper_chest", "neck", "head",
    "shoulder_l", "upper_arm_l", "lower_arm_l", "hand_l",
    "shoulder_r", "upper_arm_r", "lower_arm_r", "hand_r",
    "upper_leg_l", "lower_leg_l", "foot_l",
    "upper_leg_r", "lower_leg_r", "foot_r",
}


def load_spec(spec_path=SPEC_PATH):
    with open(spec_path, "r", encoding="utf-8") as f:
        return json.load(f)


def _bone_tokens(name):
    return set(t for t in re.split(r"[_\-\.\s]+", name.lower()) if t)


def _bone_matches_patterns(bone_name, patterns):
    """Collision-safe bone matcher: prefix entries ('def_cape_') use startswith; bare words ('ring')
    use exact token match so 'ring' NEVER matches 'spring' or 'earring'!
    """
    low = bone_name.lower()
    toks = _bone_tokens(bone_name)
    for pat in patterns:
        pl = pat.lower()
        if pl.endswith("_"):
            if low.startswith(pl):
                return True
        else:
            if pl in toks:
                return True
    return False


def _is_spring_bone(bone_name, spring_prefixes):
    return _bone_matches_patterns(bone_name, tuple(spring_prefixes) + ("spring_", "spring"))


def _bone_depth(bone):
    d = 0
    cur = bone.parent
    while cur is not None:
        d += 1
        cur = cur.parent
    return d


def _active_deform_vgroups(obs, arm_ob):
    """Return set of deform bone names actually present with >0 weight across obs."""
    if not arm_ob or arm_ob.type != "ARMATURE":
        return set()
    deform_names = {b.name for b in arm_ob.data.bones if b.use_deform}
    used = set()
    for ob in obs:
        idx_to_name = {vg.index: vg.name for vg in ob.vertex_groups if vg.name in deform_names}
        if not idx_to_name:
            continue
        for v in ob.data.vertices:
            for g in v.groups:
                if g.group in idx_to_name and g.weight > 1e-6:
                    used.add(idx_to_name[g.group])
    return used


def _collapse_bone_set_on_objects(obs, arm_ob, drop_set):
    """Merge vertex-group weights of bones in drop_set cleanly onto their nearest surviving ancestor."""
    if not arm_ob or arm_ob.type != "ARMATURE" or not drop_set:
        return 0
    bones = arm_ob.data.bones
    remap = {}
    for bname in drop_set:
        if bname not in bones:
            continue
        cur = bones[bname].parent
        while cur is not None and cur.name in drop_set:
            cur = cur.parent
        if cur is not None:
            remap[bname] = cur.name

    merged_total = 0
    for ob in obs:
        for child_name, parent_name in remap.items():
            vg_child = ob.vertex_groups.get(child_name)
            if vg_child is None:
                continue
            vg_parent = ob.vertex_groups.get(parent_name) or ob.vertex_groups.new(name=parent_name)
            c_idx = vg_child.index
            for v in ob.data.vertices:
                for g in v.groups:
                    if g.group == c_idx and g.weight > 1e-6:
                        vg_parent.add([v.index], g.weight, "ADD")
                        break
            ob.vertex_groups.remove(vg_child)
            merged_total += 1
    return merged_total


def collapse_bone_lod_weights(
    ob_or_obs,
    arm_ob,
    drop_prefixes=None,
    max_bones=32,
    max_springs=0,
    lod_level=2,
    spec=None,
):
    """Enforce LOD1 (<=55 bones, <=6 springs) or LOD2 (<=32 bones, 0 springs) bone-LOD reduction."""
    if not arm_ob or arm_ob.type != "ARMATURE":
        return {"collapsed_groups": 0, "active_deform_bones": 0, "active_spring_bones": 0}

    obs = ob_or_obs if isinstance(ob_or_obs, (list, tuple)) else [ob_or_obs]
    spec = spec or load_spec()
    lod_cfg = spec.get("lod_generation", {})
    skel_cfg = spec.get("skeleton_contract", {})
    spring_prefixes = tuple(skel_cfg.get("dynamic_leaf_prefixes", ("def_cape_", "def_hair_", "def_cloth_", "def_strap_")))
    hierarchy = skel_cfg.get("bone_hierarchy", {})
    bones = arm_ob.data.bones

    active = _active_deform_vgroups(obs, arm_ob)
    drop_set = set()

    # 1. Enforce dynamic spring cap (drop deepest distal spring bones first!)
    active_springs = [b for b in active if _is_spring_bone(b, spring_prefixes) and b in bones]
    if max_springs <= 0:
        drop_set.update(active_springs)
    elif len(active_springs) > max_springs:
        active_springs.sort(key=lambda n: (_bone_depth(bones[n]), n), reverse=True)
        drop_set.update(active_springs[: len(active_springs) - max_springs])

    # 2. Apply spec lod_strip_at policy & drop_prefixes
    if lod_level == 1:
        # Proactively strip LOD1-marked leaf bones (eyelids, distal fingers) when needed or marked
        lod1_strip = {n for n, info in hierarchy.items() if info.get("lod_strip_at") == "LOD1" and n in active}
        if len(active - drop_set) > max_bones:
            drop_set.update(lod1_strip)
    elif lod_level >= 2:
        if drop_prefixes is None:
            drop_prefixes = tuple(
                lod_cfg.get(
                    "lod2_collapse_bone_prefixes",
                    ("def_cape_", "def_hair_", "def_cloth_", "def_strap_", "thumb_", "index_", "middle_", "ring_", "pinky_", "finger_", "eyelid_"),
                )
            )
        for bname in active:
            if _bone_matches_patterns(bname, drop_prefixes):
                drop_set.add(bname)
        for n, info in hierarchy.items():
            if info.get("lod_strip_at") in ("LOD1", "LOD2") and n in active:
                drop_set.add(n)

    # 3. Greedy fallback: if active bones STILL exceed max_bones, collapse deepest non-core leaf bones
    surviving = active - drop_set
    if len(surviving) > max_bones:
        candidates = [
            b for b in surviving
            if b in bones and b.lower() not in PROTECTED_CORE_BONES and bones[b].parent is not None
        ]
        # Prefer dropping springs -> fingers/eyelids -> twists/face -> deepest leaves
        def _drop_priority(bname):
            info = hierarchy.get(bname, {})
            role = info.get("role", "")
            role_rank = {
                "face_opt": 5,
                "finger": 4,
                "face": 3,
                "twist": 2,
            }.get(role, 1)
            if _is_spring_bone(bname, spring_prefixes):
                role_rank = 6
            return (role_rank, _bone_depth(bones[bname]), bname)

        candidates.sort(key=_drop_priority, reverse=True)
        need_drop = len(surviving) - max_bones
        drop_set.update(candidates[:need_drop])

    collapsed = _collapse_bone_set_on_objects(obs, arm_ob, drop_set)

    # Clean out empty/unused deform vertex groups by NAME (never mutable index!) so group count matches active bones
    for ob in obs:
        idx_to_name = {vg.index: vg.name for vg in ob.vertex_groups}
        used_names = set()
        for v in ob.data.vertices:
            for g in v.groups:
                if g.weight > 1e-6 and g.group in idx_to_name:
                    used_names.add(idx_to_name[g.group])
        for vg in list(ob.vertex_groups):
            if vg.name not in used_names and vg.name in bones:
                ob.vertex_groups.remove(vg)

    final_active = _active_deform_vgroups(obs, arm_ob)
    final_springs = [b for b in final_active if _is_spring_bone(b, spring_prefixes)]
    return {
        "collapsed_groups": collapsed,
        "dropped_bones": sorted(drop_set),
        "active_deform_bones": len(final_active),
        "active_spring_bones": len(final_springs),
    }


def clamp_and_normalize_weights(ob, max_inf=2, prune_thresh=0.01, arm_ob=None):
    """Hard-clamp DEFORM vertex skinning to max_inf weights and normalize every skinned vertex to sum == 1.0.

    Fixes v3.1 bugs:
      - Restricts clamping/normalization strictly to deform bone vertex groups (so non-deform
        excl_*/helper groups NEVER dilute deform weights or consume max_inf slots!).
      - When ALL deform weights on a vertex fall below prune_thresh, promotes the strongest
        deform weight to 1.0 and removes all others (zero leftover micro-weights!).
    """
    if arm_ob is None:
        arm_ob = ob.find_armature()
    if arm_ob and arm_ob.type == "ARMATURE":
        def_names = {b.name for b in arm_ob.data.bones if b.use_deform}
        deform_ids = {vg.index for vg in ob.vertex_groups if vg.name in def_names}
    else:
        deform_ids = {
            vg.index for vg in ob.vertex_groups
            if not vg.name.lower().startswith(("excl_", "no_wrap_", "_kalyeah"))
        }
    if not deform_ids:
        return 0

    clamped = 0
    for v in ob.data.vertices:
        all_pos = [(g.group, float(g.weight)) for g in v.groups if g.group in deform_ids and g.weight > 1e-8]
        if not all_pos:
            continue
        items = [(gid, w) for gid, w in all_pos if w >= prune_thresh]
        if not items:
            all_pos.sort(key=lambda x: x[1], reverse=True)
            items = [(all_pos[0][0], 1.0)]
        if len(items) > max_inf:
            clamped += 1
        items.sort(key=lambda x: x[1], reverse=True)
        kept = items[:max_inf]
        keep_ids = {gid for gid, _ in kept}
        total = sum(w for _, w in kept)
        for g in list(v.groups):
            if g.group in deform_ids and g.group not in keep_ids:
                ob.vertex_groups[g.group].remove([v.index])
        if total > 1e-8:
            for gid, w in kept:
                ob.vertex_groups[gid].add([v.index], w / total, "REPLACE")
    return clamped


def _get_or_create_collection(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def _transfer_custom_normals(src_ob, dst_ob):
    """Transfer custom split normals from src_ob onto dst_ob in rest pose via DATA_TRANSFER modifier."""
    if not getattr(src_ob.data, "has_custom_normals", False):
        return False

    # Mute Armature modifiers temporarily so transfer runs strictly in rest pose
    src_mutes = [(m, m.show_viewport) for m in src_ob.modifiers if m.type == "ARMATURE"]
    dst_mutes = [(m, m.show_viewport) for m in dst_ob.modifiers if m.type == "ARMATURE"]
    for m, _ in src_mutes + dst_mutes:
        m.show_viewport = False
    try:
        dt = dst_ob.modifiers.new("_KalyeahNormalTransfer", "DATA_TRANSFER")
        dt.object = src_ob
        dt.use_loop_data = True
        dt.data_types_loops = {"CUSTOM_NORMAL"}
        dt.loop_mapping = "POLYINTERP_NEAREST"
        with bpy.context.temp_override(object=dst_ob, active_object=dst_ob, selected_objects=[dst_ob]):
            bpy.ops.object.modifier_move_to_index(modifier=dt.name, index=0)
            bpy.ops.object.modifier_apply(modifier=dt.name)
        dst_ob.data.update()
        return bool(getattr(dst_ob.data, "has_custom_normals", False))
    finally:
        for m, prev in src_mutes + dst_mutes:
            m.show_viewport = prev


def _apply_decimate_and_triangulate(dup, src_ob, ratio, delimit, prot_vg_name=None, preserve_custom_normals=True):
    """Apply DECIMATE + TRIANGULATE (keep_custom_normals) + DATA_TRANSFER custom normal preservation."""
    arm_mods = [m for m in dup.modifiers if m.type == "ARMATURE"]
    dec = dup.modifiers.new("_KalyeahLODDecimate", "DECIMATE")
    dec.decimate_type = "COLLAPSE"
    dec.ratio = max(0.02, min(1.0, float(ratio)))
    dec.delimit = set(delimit)
    if prot_vg_name is not None:
        dec.vertex_group = prot_vg_name
        dec.invert_vertex_group = True
        dec.vertex_group_factor = 0.65

    with bpy.context.temp_override(object=dup, active_object=dup, selected_objects=[dup]):
        if arm_mods:
            bpy.ops.object.modifier_move_to_index(modifier=dec.name, index=0)
        bpy.ops.object.modifier_apply(modifier=dec.name)

        # Modifier-based TRIANGULATE preserves custom split normals cleanly (NEVER bmesh.ops.triangulate!)
        tri = dup.modifiers.new("_KalyeahLODTriangulate", "TRIANGULATE")
        tri.quad_method = "FIXED"
        tri.ngon_method = "BEAUTY"
        tri.keep_custom_normals = True
        if arm_mods:
            bpy.ops.object.modifier_move_to_index(modifier=tri.name, index=0)
        bpy.ops.object.modifier_apply(modifier=tri.name)

    if preserve_custom_normals and getattr(src_ob.data, "has_custom_normals", False):
        _transfer_custom_normals(src_ob, dup)

    dup.data.update()


def _build_head_protection_vgroup(dup, head_z_ratio=0.78):
    """Protect head/face geometry on BOTH full-body meshes AND standalone head/hair/mask meshes."""
    if len(dup.data.vertices) == 0:
        return None

    lname = dup.name.lower()
    is_standalone_head = any(k in lname for k in HEAD_OBJECT_KEYWORDS)
    zs = [(dup.matrix_world @ v.co).z for v in dup.data.vertices]
    zmin, zmax = min(zs), max(zs)
    h = max(0.01, zmax - zmin)

    head_vg_ids = {vg.index for vg in dup.vertex_groups if vg.name.lower() in HEAD_BONE_NAMES}
    prot_indices = []

    if is_standalone_head:
        # Standalone head/mask/helmet/hair mesh: protect upper/front facial contour gently (all verts)
        prot_indices = [v.index for v in dup.data.vertices]
    else:
        for v in dup.data.vertices:
            is_head_z = (h >= 0.8) and (((dup.matrix_world @ v.co).z - zmin) / h >= head_z_ratio)
            is_head_w = any(g.group in head_vg_ids and g.weight >= 0.25 for g in v.groups) if head_vg_ids else False
            if is_head_z or is_head_w:
                prot_indices.append(v.index)

    if not prot_indices:
        return None
    # Do not protect 100% of verts at weight 1.0 when standalone (would stall collapse at ratio < 1);
    # use 0.50 on standalone head meshes vs 1.0 on full-body heads.
    w_val = 0.50 if is_standalone_head else 1.0
    vg_name = "_kalyeah_lod_protect"
    prot_vg = dup.vertex_groups.new(name=vg_name)
    prot_vg.add(prot_indices, w_val, "REPLACE")
    return vg_name


def _create_lod_copy(src_ob, ratio, lod_tag, target_col, head_z_ratio=0.78, protect_head=True, strip_morphs=True, preserve_custom_normals=True):
    dup = src_ob.copy()
    dup.data = src_ob.data.copy()
    base_name = src_ob.name[:-5] if src_ob.name.endswith("_LOD0") else src_ob.name
    dup.name = f"{base_name}_{lod_tag}"
    dup.data.name = dup.name + "_Mesh"
    target_col.objects.link(dup)

    if strip_morphs and dup.data.shape_keys:
        for kb in reversed(list(dup.data.shape_keys.key_blocks)):
            dup.shape_key_remove(kb)

    prot_vg_name = _build_head_protection_vgroup(dup, head_z_ratio=head_z_ratio) if protect_head else None
    _apply_decimate_and_triangulate(
        dup,
        src_ob,
        ratio=ratio,
        delimit={"UV", "SHARP", "MATERIAL"},
        prot_vg_name=prot_vg_name,
        preserve_custom_normals=preserve_custom_normals,
    )
    if prot_vg_name is not None and prot_vg_name in dup.vertex_groups:
        dup.vertex_groups.remove(dup.vertex_groups[prot_vg_name])
    return dup


def _count_tris(ob):
    return sum(max(0, len(p.vertices) - 2) for p in ob.data.polygons)


def _enforce_tri_cap(lod_pairs, cap_tris, preserve_custom_normals=True):
    """If combined LOD tris exceed cap_tris (e.g. delimit resisted collapse), run adaptive tightening."""
    if cap_tris is None or cap_tris <= 0:
        return True
    cur_total = sum(_count_tris(lod_ob) for _, lod_ob in lod_pairs)
    if cur_total <= cap_tris:
        return True

    # Pass 1: tighten ratio keeping UV+MATERIAL+SHARP; Pass 2: relax SHARP while transferring LOD0 normals!
    for delimit in ({"UV", "SHARP", "MATERIAL"}, {"UV", "MATERIAL"}):
        cur_total = sum(_count_tris(lod_ob) for _, lod_ob in lod_pairs)
        if cur_total <= cap_tris:
            return True
        scale_ratio = max(0.05, 0.94 * (cap_tris / float(cur_total)))
        for src_ob, lod_ob in lod_pairs:
            _apply_decimate_and_triangulate(
                lod_ob,
                src_ob,
                ratio=scale_ratio,
                delimit=delimit,
                prot_vg_name=None,
                preserve_custom_normals=preserve_custom_normals,
            )

    return sum(_count_tris(lod_ob) for _, lod_ob in lod_pairs) <= cap_tris


def run(
    objects=None,
    armature_name=None,
    lod1_ratio=None,
    lod2_ratio=None,
    lod1_max_tris=None,
    lod2_max_tris=None,
    keep_lods_visible=False,
    save_blend="",
):
    spec = load_spec()
    lod_cfg = spec.get("lod_generation", {})
    hero_cfg = spec.get("hero_budgets", {})

    lod1_ratio = float(lod1_ratio if lod1_ratio is not None else lod_cfg.get("lod1_ratio", 0.50))
    lod2_ratio = float(lod2_ratio if lod2_ratio is not None else lod_cfg.get("lod2_ratio", 0.25))
    head_z_ratio = float(lod_cfg.get("head_protect_min_z_ratio", 0.78))
    strip_m1 = bool(lod_cfg.get("lod1_strip_blendshapes", True))
    strip_m2 = bool(lod_cfg.get("lod2_strip_blendshapes", True))
    preserve_cn = bool(lod_cfg.get("preserve_custom_normals_via_data_transfer", True))
    prune_thresh = float(hero_cfg.get("min_skin_weight_prune", 0.01))

    lod1_max_bones = int(lod_cfg.get("lod1_max_deform_bones", hero_cfg.get("max_deform_bones_lod1", 55)))
    lod1_max_springs = int(lod_cfg.get("lod1_max_dynamic_springs", hero_cfg.get("max_dynamic_spring_bones_lod1", 6)))
    lod2_max_bones = int(lod_cfg.get("lod2_max_deform_bones", hero_cfg.get("max_deform_bones_lod2", 32)))
    lod2_max_springs = int(lod_cfg.get("lod2_max_dynamic_springs", hero_cfg.get("max_dynamic_spring_bones_lod2", 0)))
    lod2_max_inf = int(lod_cfg.get("lod2_max_skin_influences", hero_cfg.get("max_skin_influences_lod2", 2)))

    cap1 = int(lod1_max_tris) if lod1_max_tris is not None else int(hero_cfg.get("lod1_mid_tris", [10000, 13000])[1])
    cap2 = int(lod2_max_tris) if lod2_max_tris is not None else int(hero_cfg.get("lod2_far_budget_tris", [5000, 6500])[1])

    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    if objects:
        targets = [bpy.data.objects[n] for n in objects if n in bpy.data.objects and bpy.data.objects[n].type == "MESH"]
    else:
        targets = [
            o for o in bpy.context.scene.objects
            if o.visible_get() and o.type == "MESH" and not o.name.endswith(("_LOD1", "_LOD2", "_Cage"))
        ]
    arm_ob = (
        bpy.data.objects.get(armature_name)
        if armature_name
        else next((o for o in bpy.context.scene.objects if o.type == "ARMATURE"), None)
    )

    if not targets:
        return {"ok": False, "error": "No LOD0 meshes found."}

    col_lod1 = _get_or_create_collection("Kalyeah_LOD1")
    col_lod2 = _get_or_create_collection("Kalyeah_LOD2")

    lod1_pairs = []
    lod2_pairs = []
    for ob in targets:
        l1 = _create_lod_copy(ob, lod1_ratio, "LOD1", col_lod1, head_z_ratio=head_z_ratio, protect_head=True, strip_morphs=strip_m1, preserve_custom_normals=preserve_cn)
        l2 = _create_lod_copy(ob, lod2_ratio, "LOD2", col_lod2, head_z_ratio=head_z_ratio, protect_head=True, strip_morphs=strip_m2, preserve_custom_normals=preserve_cn)
        lod1_pairs.append((ob, l1))
        lod2_pairs.append((ob, l2))

    # Assert & adaptively tighten decimated tris against locked v4.0 caps
    lod1_within_cap = _enforce_tri_cap(lod1_pairs, cap1, preserve_custom_normals=preserve_cn)
    lod2_within_cap = _enforce_tri_cap(lod2_pairs, cap2, preserve_custom_normals=preserve_cn)

    lod1_obs = [l1 for _, l1 in lod1_pairs]
    lod2_obs = [l2 for _, l2 in lod2_pairs]

    # Enforce LOD1 bone-LOD reduction (<=55 bones, <=6 springs, <=4 weights)
    lod1_bone_stats = collapse_bone_lod_weights(
        lod1_obs, arm_ob, max_bones=lod1_max_bones, max_springs=lod1_max_springs, lod_level=1, spec=spec
    )
    for l1 in lod1_obs:
        clamp_and_normalize_weights(l1, max_inf=4, prune_thresh=prune_thresh, arm_ob=arm_ob)

    # Enforce LOD2 bone-LOD reduction (<=32 bones, 0 springs, <=2 weights)
    lod2_bone_stats = collapse_bone_lod_weights(
        lod2_obs, arm_ob, max_bones=lod2_max_bones, max_springs=lod2_max_springs, lod_level=2, spec=spec
    )
    for l2 in lod2_obs:
        clamp_and_normalize_weights(l2, max_inf=lod2_max_inf, prune_thresh=prune_thresh, arm_ob=arm_ob)

    # Organize LOD visibility cleanly: keep ONLY active LOD0 visible unless requested
    if not keep_lods_visible:
        for ob in lod1_obs + lod2_obs:
            ob.hide_viewport = True
            ob.hide_render = True

    summary = []
    tot_l0 = tot_l1 = tot_l2 = 0
    for (src_ob, l1), (_, l2) in zip(lod1_pairs, lod2_pairs):
        t0, t1, t2 = _count_tris(src_ob), _count_tris(l1), _count_tris(l2)
        tot_l0 += t0
        tot_l1 += t1
        tot_l2 += t2
        summary.append({
            "source": src_ob.name,
            "lod0_tris": t0,
            "lod0_has_custom_normals": bool(getattr(src_ob.data, "has_custom_normals", False)),
            "lod1_name": l1.name,
            "lod1_tris": t1,
            "lod1_has_custom_normals": bool(getattr(l1.data, "has_custom_normals", False)),
            "lod2_name": l2.name,
            "lod2_tris": t2,
            "lod2_has_custom_normals": bool(getattr(l2.data, "has_custom_normals", False)),
            "lod2_max_influences": lod2_max_inf,
        })

    errors = []
    if not lod1_within_cap:
        errors.append(f"Total LOD1 tris {tot_l1} exceeds cap {cap1}.")
    if not lod2_within_cap:
        errors.append(f"Total LOD2 tris {tot_l2} exceeds cap {cap2}.")
    if arm_ob and lod1_bone_stats["active_deform_bones"] > lod1_max_bones:
        errors.append(f"LOD1 deform bones {lod1_bone_stats['active_deform_bones']} exceeds cap {lod1_max_bones}.")
    if arm_ob and lod1_bone_stats["active_spring_bones"] > lod1_max_springs:
        errors.append(f"LOD1 spring bones {lod1_bone_stats['active_spring_bones']} exceeds cap {lod1_max_springs}.")
    if arm_ob and lod2_bone_stats["active_deform_bones"] > lod2_max_bones:
        errors.append(f"LOD2 deform bones {lod2_bone_stats['active_deform_bones']} exceeds cap {lod2_max_bones}.")
    if arm_ob and lod2_bone_stats["active_spring_bones"] > lod2_max_springs:
        errors.append(f"LOD2 spring bones {lod2_bone_stats['active_spring_bones']} exceeds cap {lod2_max_springs}.")

    if save_blend:
        os.makedirs(os.path.dirname(os.path.abspath(save_blend)), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(save_blend))

    return {
        "ok": len(errors) == 0,
        "version": "4.0.0",
        "errors": errors,
        "totals": {"lod0_tris": tot_l0, "lod1_tris": tot_l1, "lod2_tris": tot_l2, "lod1_cap": cap1, "lod2_cap": cap2},
        "lod1_within_cap": lod1_within_cap,
        "lod2_within_cap": lod2_within_cap,
        "lod1_bone_lod": lod1_bone_stats,
        "lod2_bone_lod": lod2_bone_stats,
        "lods_hidden_in_collections": not keep_lods_visible,
        "lods": summary,
    }


def _parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Kalyeah v4.0 Protected LOD1/LOD2 & Mobile Bone-LOD Generator")
    p.add_argument("--objects", nargs="*", default=None)
    p.add_argument("--armature", default=None)
    p.add_argument("--lod1-ratio", type=float, default=None)
    p.add_argument("--lod2-ratio", type=float, default=None)
    p.add_argument("--lod1-max-tris", type=int, default=None)
    p.add_argument("--lod2-max-tris", type=int, default=None)
    p.add_argument("--keep-lods-visible", action="store_true")
    p.add_argument("--save", default="")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    res = run(
        objects=args.objects,
        armature_name=args.armature,
        lod1_ratio=args.lod1_ratio,
        lod2_ratio=args.lod2_ratio,
        lod1_max_tris=args.lod1_max_tris,
        lod2_max_tris=args.lod2_max_tris,
        keep_lods_visible=args.keep_lods_visible,
        save_blend=args.save,
    )
    print("@@JSON@@" + json.dumps(res))
    if not res.get("ok"):
        sys.exit(1)
