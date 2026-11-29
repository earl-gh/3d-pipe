"""Kalyeah Mixamo/Cascadeur -> Unity Generic Animation Retargeter & Swing-Twist Baker (Blender 5.2.2 LTS, v4.0.0).

Zero external pip dependencies (pure bpy + mathutils + bpy_extras.anim_utils).
Upgraded for Kalyeah v4.0.0:
  1. World-space retargeting honoring src_arm.matrix_world + automatic T-pose -> 35 deg A-pose
     rest-pose limb delta compensation (zero ribcage clipping or double-rotated elbows).
  2. World-space hip translation with hip-height ratio scaling:
     - In-place mode clamps WORLD horizontal (X, Y) while preserving vertical WORLD Z hip bob!
     - Root-motion mode (--root-motion) projects horizontal (X, Y) onto the grounded `root` bone
       (Z=0) while keeping vertical Z hip bob on `hips`.
  3. Exact quaternion swing-twist decomposition supporting BOTH child AND sibling twist hierarchies
     for `lower_arm_twist_L/R`, `upper_arm_twist_L/R`, and `upper_leg_twist_L/R` — zero shoulder/hip shred!
  4. Full v4.0 skeleton alias map covering `root`, `jaw`, `eye_L/R`, and all 30 finger bones.
  5. Quaternion hemisphere continuity (q.dot(prev_q) < 0 flip) + exact frame 0 == frame N pose
     and smooth cyclic Bezier tangent slope matching across loop seams.
  6. Batch manifest mode (--manifest <anim_manifest.json>) + Animation Event JSON sidecar
     (--events-out) emitting canonical AE_Footstep_L/R, AE_Smear_On/Off, AE_HitWindow_Start/End,
     AE_CancelWindow, and AE_Ult_Glow events.

Usage (Headless):
  blender -b master_rig.blend --factory-startup --python-exit-code 1 \
    -P kalyeah_anim_retarget.py -- --target-arm Rig_Hero --src-fbx run_mixamo.fbx \
    --clip-name Run_F --loop --out-fbx ./export/SK_Hero@Run_F.fbx --events-out ./export/SK_Hero@Run_F.events.json

  blender -b master_rig.blend --factory-startup --python-exit-code 1 \
    -P kalyeah_anim_retarget.py -- --target-arm Rig_Hero --manifest anim_manifest.json --out-dir ./export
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
import bpy
from bpy_extras import anim_utils
from mathutils import Matrix, Quaternion, Vector


def _finger_aliases():
    """Generate comprehensive Mixamo / Rigify / UE / Cascadeur aliases for all 30 finger bones."""
    out = {}
    fingers = [
        ("thumb", "thumb", "thumb"),
        ("index", "index", "f_index"),
        ("middle", "middle", "f_middle"),
        ("ring", "ring", "f_ring"),
        ("pinky", "pinky", "f_pinky"),
    ]
    sides = [("L", "l", "left"), ("R", "r", "right")]
    for suf, low, mix_side in sides:
        for fname, ue_name, rig_name in fingers:
            for idx in (1, 2, 3):
                canon = f"{fname}_0{idx}_{suf}"
                extra = []
                if fname == "pinky":
                    extra.extend([
                        f"little_0{idx}_{low}",
                        f"little{idx}_{low}",
                        f"mixamorig:{mix_side}handlittle{idx}",
                        f"{mix_side}handlittle{idx}",
                    ])
                out[canon] = [
                    f"{fname}_0{idx}_{low}",
                    f"{fname}_{idx}_{low}",
                    f"{fname}{idx}_{low}",
                    f"def_{fname}_0{idx}_{low}",
                    f"mixamorig:{mix_side}hand{fname}{idx}",
                    f"{mix_side}hand{fname}{idx}",
                    f"{rig_name}.0{idx}.{low}",
                    f"{fname}.0{idx}.{low}",
                    f"{ue_name}_0{idx}_{low}",
                    *extra,
                ]
    return out


# Canonical Mixamo / Rigify / UE / Cascadeur -> Kalyeah v4.0 Generic Master bone alias map
BONE_ALIASES = {
    "root": ["root", "def_root", "armature_root", "root_motion"],
    "hips": ["hips", "pelvis", "mixamorig:hips", "def_pelvis", "def_hips"],
    "spine": ["spine", "spine_01", "mixamorig:spine", "def_spine_01", "def_spine"],
    "chest": ["chest", "spine1", "spine_02", "mixamorig:spine1", "def_spine_02", "def_chest"],
    "upper_chest": ["upper_chest", "spine2", "spine_03", "mixamorig:spine2", "def_spine_03", "def_upper_chest"],
    "neck": ["neck", "neck_01", "mixamorig:neck", "def_neck"],
    "head": ["head", "mixamorig:head", "def_head"],
    "jaw": ["jaw", "def_jaw", "mixamorig:jaw", "jaw_01"],
    "eye_L": ["eye_l", "lefteye", "mixamorig:lefteye", "def_eye_l", "eye.l"],
    "eye_R": ["eye_r", "righteye", "mixamorig:righteye", "def_eye_r", "eye.r"],
    "shoulder_L": ["shoulder_l", "clavicle_l", "mixamorig:leftshoulder", "shoulder.l", "def_clavicle_l"],
    "upper_arm_L": ["upper_arm_l", "upperarm_l", "mixamorig:leftarm", "upper_arm.l", "def_upperarm_l"],
    "lower_arm_L": ["lower_arm_l", "lowerarm_l", "mixamorig:leftforearm", "forearm.l", "lower_arm.l", "def_lowerarm_l"],
    "hand_L": ["hand_l", "mixamorig:lefthand", "hand.l", "def_hand_l"],
    "shoulder_R": ["shoulder_r", "clavicle_r", "mixamorig:rightshoulder", "shoulder.r", "def_clavicle_r"],
    "upper_arm_R": ["upper_arm_r", "upperarm_r", "mixamorig:rightarm", "upper_arm.r", "def_upperarm_r"],
    "lower_arm_R": ["lower_arm_r", "lowerarm_r", "mixamorig:rightforearm", "forearm.r", "lower_arm.r", "def_lowerarm_r"],
    "hand_R": ["hand_r", "mixamorig:righthand", "hand.r", "def_hand_r"],
    "upper_leg_L": ["upper_leg_l", "thigh_l", "mixamorig:leftupleg", "thigh.l", "upper_leg.l", "def_thigh_l"],
    "lower_leg_L": ["lower_leg_l", "calf_l", "shin_l", "mixamorig:leftleg", "shin.l", "lower_leg.l", "def_calf_l"],
    "foot_L": ["foot_l", "mixamorig:leftfoot", "foot.l", "def_foot_l"],
    "toe_L": ["toe_l", "ball_l", "mixamorig:lefttoebase", "toe.l", "def_toe_l"],
    "upper_leg_R": ["upper_leg_r", "thigh_r", "mixamorig:rightupleg", "thigh.r", "upper_leg.r", "def_thigh_r"],
    "lower_leg_R": ["lower_leg_r", "calf_r", "shin_r", "mixamorig:rightleg", "shin.r", "lower_leg.r", "def_calf_r"],
    "foot_R": ["foot_r", "mixamorig:rightfoot", "foot.r", "def_foot_r"],
    "toe_R": ["toe_r", "ball_r", "mixamorig:righttoebase", "toe.r", "def_toe_r"],
    **_finger_aliases(),
}

# Canonical Kalyeah v4.0 Animation Event contract names
CANONICAL_ANIM_EVENTS = {
    "AE_Footstep_L",
    "AE_Footstep_R",
    "AE_Smear_On",
    "AE_Smear_Off",
    "AE_HitWindow_Start",
    "AE_HitWindow_End",
    "AE_CancelWindow",
    "AE_Ult_Glow",
}

# Limb bones whose rest +Y axis matches the physical limb axis (safe for T-pose -> 35 deg A-pose rest alignment)
_ARM_ALIGN_PREFIXES = (
    "upper_arm_", "lower_arm_", "hand_",
    "thumb_", "index_", "middle_", "ring_", "pinky_",
)
_LEG_ALIGN_PREFIXES = ("upper_leg_", "lower_leg_")


def extract_swing_twist(q, twist_axis=Vector((0.0, 1.0, 0.0))):
    """Exact quaternion swing-twist decomposition: q == q_swing @ q_twist (zero Euler gimbal flip)."""
    qn = q.normalized()
    axis = twist_axis.normalized()
    proj = axis * Vector((qn.x, qn.y, qn.z)).dot(axis)
    qt = Quaternion((qn.w, proj.x, proj.y, proj.z))
    if qt.magnitude < 1e-8:
        qt = Quaternion((1.0, 0.0, 0.0, 0.0))
    else:
        qt.normalize()
    if qt.w < 0.0:
        qt = -qt
    qs = (qn @ qt.inverted()).normalized()
    if qs.w < 0.0:
        qs = -qs
    return qs, qt


def extract_twist_quaternion(q, twist_axis=Vector((0.0, 1.0, 0.0))):
    """Backwards-compatible helper returning only the twist component."""
    _, qt = extract_swing_twist(q, twist_axis)
    return qt


def _scale_twist(q_twist, ratio):
    axis, angle = q_twist.to_axis_angle()
    if axis.length < 1e-8 or abs(angle) < 1e-8:
        return Quaternion((1.0, 0.0, 0.0, 0.0))
    return Quaternion(axis, angle * ratio).normalized()


def _ensure_channelbag(arm_ob, action_name):
    ad = arm_ob.animation_data or arm_ob.animation_data_create()
    action = bpy.data.actions.new(name=action_name)
    ad.action = action
    slot = ad.action_slot
    if slot is None:
        slot = action.slots.new(id_type="OBJECT", name=arm_ob.name)
        ad.action_slot = slot
    cb = anim_utils.action_ensure_channelbag_for_slot(action, slot)
    return action, slot, cb


def _key_quat(cb, bone_name, frame, q, interp="BEZIER"):
    dp = f'pose.bones["{bone_name}"].rotation_quaternion'
    for i, val in enumerate((q.w, q.x, q.y, q.z)):
        fc = cb.fcurves.find(dp, index=i) or cb.fcurves.new(dp, index=i, group_name=bone_name)
        kp = fc.keyframe_points.insert(frame, float(val), options={"FAST"})
        kp.interpolation = interp


def _key_loc(cb, bone_name, frame, loc, interp="BEZIER"):
    dp = f'pose.bones["{bone_name}"].location'
    for i, val in enumerate((loc.x, loc.y, loc.z)):
        fc = cb.fcurves.find(dp, index=i) or cb.fcurves.new(dp, index=i, group_name=bone_name)
        kp = fc.keyframe_points.insert(frame, float(val), options={"FAST"})
        kp.interpolation = interp


def _resolve_bone_map(src_arm, dst_arm):
    """Map target bone name -> (source bone name, canonical name)."""
    src_low = {b.name.lower(): b.name for b in src_arm.pose.bones}
    dst_low = {b.name.lower(): b.name for b in dst_arm.pose.bones}
    mapping = {}
    canon_by_dst = {}
    for canonical, aliases in BONE_ALIASES.items():
        s_name = next((src_low[a] for a in aliases if a in src_low), None)
        d_name = next((dst_low[a] for a in aliases if a in dst_low), None)
        if s_name and d_name and d_name not in mapping:
            mapping[d_name] = s_name
            canon_by_dst[d_name] = canonical
    # Direct exact-name fallback for custom/secondary bones (cape, hair, jaw, weapon props)
    for b in dst_arm.pose.bones:
        if b.name not in mapping and b.name.lower() in src_low:
            # Skip twist bones from direct mapping when driven analytically by swing-twist
            if "twist" in b.name.lower():
                continue
            mapping[b.name] = src_low[b.name.lower()]
            canon_by_dst[b.name] = b.name
    return mapping, canon_by_dst


def _find_bone_by_aliases(arm_ob, canonical_key):
    aliases = BONE_ALIASES.get(canonical_key, [canonical_key.lower()])
    low_map = {b.name.lower(): b.name for b in arm_ob.data.bones}
    if canonical_key in arm_ob.data.bones:
        return canonical_key
    for a in aliases:
        if a in low_map:
            return low_map[a]
    return None


def _get_action_frame_range(arm_ob):
    ad = arm_ob.animation_data
    if ad and ad.action:
        r0, r1 = ad.action.frame_range
        return int(round(r0)), int(round(r1))
    return bpy.context.scene.frame_start, bpy.context.scene.frame_end


def _bone_depth(bone):
    d = 0
    cur = bone.parent
    while cur is not None:
        d += 1
        cur = cur.parent
    return d


def _estimate_armature_ground_z(arm_ob):
    zs = []
    mw = arm_ob.matrix_world
    for b in arm_ob.data.bones:
        zs.append((mw @ b.head_local).z)
        zs.append((mw @ b.tail_local).z)
    return min(zs) if zs else 0.0


def _compute_yaw_alignment(src_arm, dst_arm, bone_map, canon_by_dst):
    """Compute world-Z yaw alignment if source and target face different horizontal directions."""
    dst_by_canon = {c: d for d, c in canon_by_dst.items()}
    pair_candidates = [("upper_arm_L", "upper_arm_R"), ("upper_leg_L", "upper_leg_R"), ("shoulder_L", "shoulder_R")]
    for c_l, c_r in pair_candidates:
        if c_l in dst_by_canon and c_r in dst_by_canon:
            d_l, d_r = dst_by_canon[c_l], dst_by_canon[c_r]
            s_l, s_r = bone_map[d_l], bone_map[d_r]
            v_s = (src_arm.matrix_world @ src_arm.data.bones[s_l].head_local) - (
                src_arm.matrix_world @ src_arm.data.bones[s_r].head_local
            )
            v_d = (dst_arm.matrix_world @ dst_arm.data.bones[d_l].head_local) - (
                dst_arm.matrix_world @ dst_arm.data.bones[d_r].head_local
            )
            v_s.z = 0.0
            v_d.z = 0.0
            if v_s.length > 1e-4 and v_d.length > 1e-4:
                ang_s = math.atan2(v_s.y, v_s.x)
                ang_d = math.atan2(v_d.y, v_d.x)
                delta = ang_d - ang_s
                # Wrap to [-pi, pi]
                delta = (delta + math.pi) % (2.0 * math.pi) - math.pi
                if abs(delta) > math.radians(10.0):
                    return Quaternion(Vector((0.0, 0.0, 1.0)), delta), math.degrees(delta)
                return Quaternion((1.0, 0.0, 0.0, 0.0)), 0.0
    return Quaternion((1.0, 0.0, 0.0, 0.0)), 0.0


def _apply_cyclic_tangents(cb, is_loop):
    """Set smooth Bezier handles; for cyclic loops enforce matching wraparound slopes at frame 0 and N."""
    for fc in cb.fcurves:
        kps = fc.keyframe_points
        n = len(kps)
        if n == 0:
            continue
        if n >= 3 and is_loop:
            for i in range(1, n - 1):
                kps[i].interpolation = "BEZIER"
                kps[i].handle_left_type = "AUTO_CLAMPED"
                kps[i].handle_right_type = "AUTO_CLAMPED"
            fc.update()
            # Catmull-Rom cyclic tangent across wrap seam (frame N-1 -> 0/N -> 1)
            dt_prev = max(1e-4, kps[-1].co.x - kps[-2].co.x)
            dt_next = max(1e-4, kps[1].co.x - kps[0].co.x)
            slope = (kps[1].co.y - kps[-2].co.y) / (dt_prev + dt_next)
            h_prev = dt_prev / 3.0
            h_next = dt_next / 3.0

            kp0 = kps[0]
            kpN = kps[-1]
            kp0.interpolation = "BEZIER"
            kpN.interpolation = "BEZIER"
            kp0.handle_left_type = "FREE"
            kp0.handle_right_type = "FREE"
            kpN.handle_left_type = "FREE"
            kpN.handle_right_type = "FREE"
            kp0.handle_left = (kp0.co.x - h_prev, kp0.co.y - slope * h_prev)
            kp0.handle_right = (kp0.co.x + h_next, kp0.co.y + slope * h_next)
            kpN.handle_left = (kpN.co.x - h_prev, kpN.co.y - slope * h_prev)
            kpN.handle_right = (kpN.co.x + h_next, kpN.co.y + slope * h_next)
            fc.update()
        else:
            for kp in kps:
                kp.interpolation = "BEZIER"
                kp.handle_left_type = "AUTO_CLAMPED"
                kp.handle_right_type = "AUTO_CLAMPED"
            fc.update()


def _detect_footsteps(foot_z_series, event_name, fps, out_len):
    """Detect ground-contact footstep frames from world-Z trajectory local minima."""
    if len(foot_z_series) < 4:
        return []
    min_z = min(foot_z_series)
    max_z = max(foot_z_series)
    if (max_z - min_z) < 0.025:
        return []  # Foot never lifts (idle / stationary)
    thresh = min_z + min(0.045, (max_z - min_z) * 0.25)
    events = []
    last_f = -10
    for f in range(1, len(foot_z_series) - 1):
        z_prev, z_cur, z_next = foot_z_series[f - 1], foot_z_series[f], foot_z_series[f + 1]
        if z_cur <= thresh and z_cur <= z_prev and z_cur < z_next and (f - last_f) >= 6:
            events.append({
                "name": event_name,
                "frame": f,
                "time_sec": round(f / float(fps), 4),
                "normalized_time": round(f / float(max(1, out_len)), 4),
                "string_param": "",
                "float_param": 1.0,
                "int_param": 0,
            })
            last_f = f
    return events


def _build_events_sidecar(
    clip_name,
    fps,
    out_len,
    is_loop,
    in_place,
    foot_l_z,
    foot_r_z,
    explicit_events=None,
):
    """Build Unity OnPostprocessAnimation-ready Animation Event JSON sidecar."""
    events = []
    if explicit_events:
        for ev in explicit_events:
            f = int(ev.get("frame", 0))
            f = max(0, min(out_len, f))
            ev_name = str(ev.get("name") or ev.get("event") or "AE_Custom")
            rec = {
                "name": ev_name,
                "event": ev_name,
                "frame": f,
                "time_sec": round(f / float(fps), 4),
                "normalized_time": round(f / float(max(1, out_len)), 4),
                "string_param": str(ev.get("string_param", ev.get("surface_query", ev.get("socket", "")))),
                "float_param": float(ev.get("float_param", ev.get("intensity", 0.0))),
                "int_param": int(ev.get("int_param", 0)),
                "interrupt_safe_teardown": bool(ev.get("interrupt_safe_teardown", ev_name in ("AE_Smear_On", "AE_Smear_Off", "AE_HitWindow_Start", "AE_HitWindow_End", "AE_CancelWindow", "AE_Ult_Glow"))),
            }
            for extra_k in ("surface_query", "socket", "hitbox_id", "vfx_id", "intensity"):
                if extra_k in ev:
                    rec[extra_k] = ev[extra_k]
            events.append(rec)
    else:
        events.extend(_detect_footsteps(foot_l_z, "AE_Footstep_L", fps, out_len))
        events.extend(_detect_footsteps(foot_r_z, "AE_Footstep_R", fps, out_len))

        low = clip_name.lower()
        is_combat = any(k in low for k in ("melee", "attack", "slash", "slam", "swing", "strike", "combo"))
        is_ult = any(k in low for k in ("ult", "ultimate", "super"))
        if is_combat and out_len >= 6:
            start_act = min(4, max(1, out_len // 5))
            end_act = min(out_len - 1, start_act + max(2, out_len // 4))
            cancel_f = min(out_len, end_act + 2)
            for name, fr, fval in (
                ("AE_Smear_On", start_act, 1.0),
                ("AE_HitWindow_Start", start_act, 1.0),
                ("AE_HitWindow_End", end_act, 0.0),
                ("AE_Smear_Off", end_act, 0.0),
                ("AE_CancelWindow", cancel_f, 1.0),
            ):
                events.append({
                    "name": name,
                    "frame": fr,
                    "time_sec": round(fr / float(fps), 4),
                    "normalized_time": round(fr / float(max(1, out_len)), 4),
                    "string_param": "",
                    "float_param": fval,
                    "int_param": 0,
                })
        if is_ult and out_len >= 4:
            on_f = min(2, out_len // 6)
            off_f = max(on_f + 1, out_len - 2)
            for fr, fval in ((on_f, 1.0), (off_f, 0.0)):
                events.append({
                    "name": "AE_Ult_Glow",
                    "frame": fr,
                    "time_sec": round(fr / float(fps), 4),
                    "normalized_time": round(fr / float(max(1, out_len)), 4),
                    "string_param": "",
                    "float_param": fval,
                    "int_param": 0,
                })

    events.sort(key=lambda e: (e["frame"], e["name"]))
    return {
        "schema_version": "4.0.0",
        "clip_name": clip_name,
        "fps": fps,
        "frame_count": out_len,
        "duration_sec": round(out_len / float(fps), 4),
        "is_loop": bool(is_loop),
        "root_motion": bool(not in_place),
        "canonical_event_contract": sorted(CANONICAL_ANIM_EVENTS),
        "events": events,
    }


def run(
    target_arm_name,
    src_fbx="",
    src_arm_name="",
    clip_name="RetargetedClip",
    trim_start=None,
    trim_end=None,
    is_loop=False,
    in_place=True,
    rest_align="auto",
    out_fbx="",
    events_out="",
    explicit_events=None,
    save_blend="",
):
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    dst_arm = bpy.data.objects.get(target_arm_name)
    if dst_arm is None or dst_arm.type != "ARMATURE":
        return {"ok": False, "error": f"Target armature '{target_arm_name}' not found."}

    imported_objs = []
    if src_fbx:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.abspath(src_fbx))
        imported_objs = [o for o in bpy.data.objects if o not in before]
        src_arm = next((o for o in imported_objs if o.type == "ARMATURE"), None)
        if src_arm is None:
            return {"ok": False, "error": f"No armature found inside {src_fbx}"}
    else:
        src_arm = bpy.data.objects.get(src_arm_name)
        if src_arm is None or src_arm.type != "ARMATURE":
            return {"ok": False, "error": f"Source armature '{src_arm_name}' not found."}

    try:
        bone_map, canon_by_dst = _resolve_bone_map(src_arm, dst_arm)
        if not bone_map:
            return {"ok": False, "error": "Zero matching bones found between source and target armatures."}

        f0, f1 = _get_action_frame_range(src_arm)
        start_f = f0 if (trim_start is None or int(trim_start) <= 0) else max(f0, int(trim_start))
        end_f = f1 if (trim_end is None or int(trim_end) <= 0) else min(f1, int(trim_end))
        if end_f <= start_f:
            end_f = start_f + 1

        # Prepare quaternion rotation mode on all target pose bones
        for pb in dst_arm.pose.bones:
            pb.rotation_mode = "QUATERNION"

        # World rotation bases of source and target armature objects (honors src_arm.matrix_world!)
        R_s_arm = src_arm.matrix_world.to_3x3().normalized().to_quaternion()
        R_d_arm = dst_arm.matrix_world.to_3x3().normalized().to_quaternion()
        Q_yaw_align, yaw_align_deg = _compute_yaw_alignment(src_arm, dst_arm, bone_map, canon_by_dst)

        # Precompute rest-pose world orientations for every bone on both armatures
        Q_s_rest_world = {
            b.name: (R_s_arm @ b.matrix_local.to_quaternion()).normalized()
            for b in src_arm.data.bones
        }
        Q_d_rest_world = {
            b.name: (R_d_arm @ b.matrix_local.to_quaternion()).normalized()
            for b in dst_arm.data.bones
        }

        # Precompute T-pose -> 35 deg A-pose (or arbitrary limb) rest-pose alignment deltas
        Q_rest_align = {}
        rest_align_angles_deg = {}
        for d_name, s_name in bone_map.items():
            canon = canon_by_dst.get(d_name, d_name)
            q_al = Quaternion((1.0, 0.0, 0.0, 0.0))
            if rest_align != "none":
                dir_s = (Q_yaw_align @ (Q_s_rest_world[s_name] @ Vector((0.0, 1.0, 0.0)))).normalized()
                dir_d = (Q_d_rest_world[d_name] @ Vector((0.0, 1.0, 0.0))).normalized()
                diff_ang = dir_d.angle(dir_s)
                is_arm = canon.startswith(_ARM_ALIGN_PREFIXES)
                is_leg = canon.startswith(_LEG_ALIGN_PREFIXES)
                if is_arm and math.radians(3.0) <= diff_ang <= math.radians(65.0):
                    q_al = dir_d.rotation_difference(dir_s).normalized()
                    rest_align_angles_deg[d_name] = round(math.degrees(diff_ang), 2)
                elif is_leg and math.radians(3.0) <= diff_ang <= math.radians(35.0):
                    q_al = dir_d.rotation_difference(dir_s).normalized()
                    rest_align_angles_deg[d_name] = round(math.degrees(diff_ang), 2)
            Q_rest_align[d_name] = q_al

        # Topological order (parents strictly before children)
        dst_bones_topo = sorted(dst_arm.data.bones, key=_bone_depth)

        # Identify root & hips bones and compute hip-height ratio for world translation scaling
        dst_root_name = _find_bone_by_aliases(dst_arm, "root")
        dst_hips_name = _find_bone_by_aliases(dst_arm, "hips")
        src_hips_name = bone_map.get(dst_hips_name) if dst_hips_name else None

        src_ground_z = _estimate_armature_ground_z(src_arm)
        dst_ground_z = _estimate_armature_ground_z(dst_arm)
        height_ratio = 1.0
        src_hips_rest_world = Vector((0.0, 0.0, 0.0))
        dst_hips_rest_world = Vector((0.0, 0.0, 0.0))
        if src_hips_name and dst_hips_name:
            src_hips_rest_world = src_arm.matrix_world @ src_arm.data.bones[src_hips_name].head_local
            dst_hips_rest_world = dst_arm.matrix_world @ dst_arm.data.bones[dst_hips_name].head_local
            src_hip_h = max(0.15, src_hips_rest_world.z - src_ground_z)
            dst_hip_h = max(0.15, dst_hips_rest_world.z - dst_ground_z)
            height_ratio = dst_hip_h / src_hip_h

        # Twist bone specs: (twist_bone, host_limb_bone, driver_bone, mode, ratio)
        #   mode == "distal": forearm twist follows +ratio of child hand twist
        #   mode == "proximal": upper_arm / upper_leg twist removes/splits host limb twist
        raw_twist_specs = [
            ("lower_arm_twist_L", "lower_arm_L", "hand_L", "distal", 0.50),
            ("lower_arm_twist_R", "lower_arm_R", "hand_R", "distal", 0.50),
            ("upper_arm_twist_L", "upper_arm_L", "upper_arm_L", "proximal", 0.50),
            ("upper_arm_twist_R", "upper_arm_R", "upper_arm_R", "proximal", 0.50),
            ("upper_leg_twist_L", "upper_leg_L", "upper_leg_L", "proximal", 0.50),
            ("upper_leg_twist_R", "upper_leg_R", "upper_leg_R", "proximal", 0.50),
        ]
        dst_low_map = {b.name.lower(): b.name for b in dst_arm.data.bones}
        active_twists = []
        twist_hierarchy = {}
        for tw_c, host_c, drv_c, mode, ratio in raw_twist_specs:
            tw_name = dst_low_map.get(tw_c.lower())
            host_name = _find_bone_by_aliases(dst_arm, host_c)
            drv_name = _find_bone_by_aliases(dst_arm, drv_c)
            if tw_name and host_name and drv_name:
                tw_bone = dst_arm.data.bones[tw_name]
                is_child = bool(tw_bone.parent and tw_bone.parent.name == host_name)
                hier = "child" if is_child else "sibling"
                twist_hierarchy[tw_name] = hier
                active_twists.append((tw_name, host_name, drv_name, mode, ratio, is_child))

        twist_bone_names = {t[0] for t in active_twists}
        # Remove twist bones from direct map so swing-twist drives them cleanly
        for tw_n in twist_bone_names:
            bone_map.pop(tw_n, None)

        action, slot, cb = _ensure_channelbag(dst_arm, clip_name)
        scene = bpy.context.scene
        fps = int(scene.render.fps) or 60

        frame_zero_pose = {}
        prev_q = {}
        hips_start_scaled_xy = None
        hips_world_z_samples = []
        hips_world_xy_drift_max = 0.0
        foot_l_name = _find_bone_by_aliases(src_arm, "foot_L")
        foot_r_name = _find_bone_by_aliases(src_arm, "foot_R")
        foot_l_z = []
        foot_r_z = []

        def _hemisphere_safe(b_name, q):
            qn = q.normalized()
            if b_name in prev_q and qn.dot(prev_q[b_name]) < 0.0:
                qn = -qn
            prev_q[b_name] = qn.copy()
            return qn

        out_len = end_f - start_f
        for idx in range(out_len + 1):
            src_f = start_f + idx
            out_f = idx
            scene.frame_set(src_f)
            bpy.context.view_layer.update()

            if foot_l_name:
                foot_l_z.append((src_arm.matrix_world @ src_arm.pose.bones[foot_l_name].matrix.translation).z)
            if foot_r_name:
                foot_r_z.append((src_arm.matrix_world @ src_arm.pose.bones[foot_r_name].matrix.translation).z)

            # Exact frame 0 == frame N pose equality on cyclic loops (hemisphere-continuous!)
            if is_loop and idx == out_len and frame_zero_pose:
                for b_name, (q0, loc0) in frame_zero_pose.items():
                    q_loop = _hemisphere_safe(b_name, q0)
                    _key_quat(cb, b_name, out_f, q_loop)
                    if loc0 is not None:
                        _key_loc(cb, b_name, out_f, loc0)
                continue

            world_q = {}
            baked_local_q = {}
            root_world_disp = Vector((0.0, 0.0, 0.0))

            # Precompute world hips translation delta for this frame
            hips_scaled_delta = None
            if src_hips_name and dst_hips_name:
                spb_h = src_arm.pose.bones[src_hips_name]
                src_hips_world_f = src_arm.matrix_world @ spb_h.matrix.translation
                delta_world = Q_yaw_align @ (src_hips_world_f - src_hips_rest_world)
                hips_scaled_delta = delta_world * height_ratio
                if hips_start_scaled_xy is None:
                    hips_start_scaled_xy = (hips_scaled_delta.x, hips_scaled_delta.y)

            # Step 1: Topological rotation & root/hips translation solve
            M_root_rest_world = (
                dst_arm.matrix_world @ dst_arm.data.bones[dst_root_name].matrix_local
                if dst_root_name
                else Matrix.Identity(4)
            )
            M_root_pose_world = M_root_rest_world.copy()

            if dst_root_name and (not in_place) and hips_scaled_delta is not None:
                # Project horizontal displacement strictly onto grounded root bone (Z=0)!
                root_world_disp = Vector((
                    hips_scaled_delta.x - hips_start_scaled_xy[0],
                    hips_scaled_delta.y - hips_start_scaled_xy[1],
                    0.0,
                ))
                root_target_world = M_root_rest_world.translation + root_world_disp
                root_loc_local = M_root_rest_world.inverted() @ root_target_world
                q_root = _hemisphere_safe(dst_root_name, Quaternion((1.0, 0.0, 0.0, 0.0)))
                _key_quat(cb, dst_root_name, out_f, q_root)
                _key_loc(cb, dst_root_name, out_f, root_loc_local)
                M_root_pose_world = M_root_rest_world @ Matrix.Translation(root_loc_local)
                world_q[dst_root_name] = Q_d_rest_world[dst_root_name]
                baked_local_q[dst_root_name] = q_root
                if idx == 0:
                    frame_zero_pose[dst_root_name] = (q_root.copy(), root_loc_local.copy())
            elif dst_root_name and in_place:
                # Keep root locked cleanly at (0,0,0) in in-place mode
                q_root = _hemisphere_safe(dst_root_name, Quaternion((1.0, 0.0, 0.0, 0.0)))
                loc_zero = Vector((0.0, 0.0, 0.0))
                _key_quat(cb, dst_root_name, out_f, q_root)
                _key_loc(cb, dst_root_name, out_f, loc_zero)
                world_q[dst_root_name] = Q_d_rest_world[dst_root_name]
                baked_local_q[dst_root_name] = q_root
                if idx == 0:
                    frame_zero_pose[dst_root_name] = (q_root.copy(), loc_zero.copy())

            for db in dst_bones_topo:
                d_name = db.name
                if d_name == dst_root_name and d_name in baked_local_q:
                    continue
                if d_name in twist_bone_names:
                    # Wait for pass 2 after drivers are solved
                    if db.parent and db.parent.name in world_q and db.use_inherit_rotation:
                        world_q[d_name] = (
                            world_q[db.parent.name]
                            @ Q_d_rest_world[db.parent.name].inverted()
                            @ Q_d_rest_world[d_name]
                        ).normalized()
                    else:
                        world_q[d_name] = Q_d_rest_world[d_name]
                    continue

                if db.parent and db.parent.name in world_q and db.use_inherit_rotation:
                    q_parent_driven = (
                        world_q[db.parent.name]
                        @ Q_d_rest_world[db.parent.name].inverted()
                        @ Q_d_rest_world[d_name]
                    ).normalized()
                else:
                    q_parent_driven = Q_d_rest_world[d_name]

                if d_name not in bone_map:
                    world_q[d_name] = q_parent_driven
                    continue

                s_name = bone_map[d_name]
                spb = src_arm.pose.bones[s_name]
                Q_s_pose_world = (R_s_arm @ spb.matrix.to_quaternion()).normalized()
                Q_s_delta_world = (Q_s_pose_world @ Q_s_rest_world[s_name].inverted()).normalized()
                Q_s_delta_aligned = (Q_yaw_align @ Q_s_delta_world @ Q_yaw_align.inverted()).normalized()

                Q_d_target_world = (Q_s_delta_aligned @ Q_rest_align[d_name] @ Q_d_rest_world[d_name]).normalized()
                q_local = (q_parent_driven.inverted() @ Q_d_target_world).normalized()
                q_local = _hemisphere_safe(d_name, q_local)

                _key_quat(cb, d_name, out_f, q_local)
                world_q[d_name] = Q_d_target_world
                baked_local_q[d_name] = q_local

                loc_to_key = None
                if d_name == dst_hips_name and hips_scaled_delta is not None:
                    # Build hips rest-inherited reference frame (accounts for root bone if parented!)
                    M_hips_rest_world = dst_arm.matrix_world @ db.matrix_local
                    if dst_root_name and db.parent and db.parent.name == dst_root_name:
                        M_hips_ref = M_root_pose_world @ M_root_rest_world.inverted() @ M_hips_rest_world
                    else:
                        M_hips_ref = M_hips_rest_world

                    if in_place:
                        # Clamp WORLD horizontal X/Y to 0, PRESERVE vertical WORLD Z hip bob!
                        target_hips_world = dst_hips_rest_world + Vector((0.0, 0.0, hips_scaled_delta.z))
                    else:
                        # Root-motion: world horizontal follows root_world_disp (or hips if no root bone)
                        dx = hips_scaled_delta.x - hips_start_scaled_xy[0]
                        dy = hips_scaled_delta.y - hips_start_scaled_xy[1]
                        target_hips_world = dst_hips_rest_world + Vector((dx, dy, hips_scaled_delta.z))

                    loc_local = M_hips_ref.inverted() @ target_hips_world
                    _key_loc(cb, d_name, out_f, loc_local)
                    loc_to_key = loc_local

                    # Telemetry verification of world-space hips trajectory
                    actual_hips_world = M_hips_ref @ loc_local
                    hips_world_z_samples.append(actual_hips_world.z)
                    xy_err = math.hypot(
                        actual_hips_world.x - dst_hips_rest_world.x,
                        actual_hips_world.y - dst_hips_rest_world.y,
                    )
                    if in_place:
                        hips_world_xy_drift_max = max(hips_world_xy_drift_max, xy_err)

                if idx == 0:
                    frame_zero_pose[d_name] = (
                        q_local.copy(),
                        loc_to_key.copy() if loc_to_key is not None else None,
                    )

            # Step 2: Bake exact quaternion swing-twist bones for BOTH child & sibling hierarchies
            for tw_name, host_name, drv_name, mode, ratio, is_child in active_twists:
                q_host = baked_local_q.get(host_name, Quaternion((1.0, 0.0, 0.0, 0.0)))
                q_drv = baked_local_q.get(drv_name, Quaternion((1.0, 0.0, 0.0, 0.0)))

                if mode == "distal":
                    # Forearm pronation/supination twist from child hand
                    _, q_hand_tw = extract_swing_twist(q_drv, Vector((0.0, 1.0, 0.0)))
                    q_half = _scale_twist(q_hand_tw, ratio)
                    if is_child:
                        # Child of lower_arm: inherits lower_arm swing/twist -> apply only +ratio hand twist
                        q_tw_host_space = q_half
                    else:
                        # Sibling of lower_arm: must carry full lower_arm rotation + hand half-twist!
                        q_tw_host_space = (q_host @ q_half).normalized()
                else:
                    # Proximal (upper_arm_twist / upper_leg_twist)
                    q_swing, q_twist = extract_swing_twist(q_host, Vector((0.0, 1.0, 0.0)))
                    if is_child:
                        # Child of upper_arm/upper_leg: already inherits swing*twist -> counter-twist -ratio!
                        q_tw_host_space = _scale_twist(q_twist, -ratio)
                    else:
                        # Sibling of upper_arm/upper_leg: carry 100% swing + (1 - ratio) twist!
                        q_tw_host_space = (q_swing @ _scale_twist(q_twist, 1.0 - ratio)).normalized()

                # Express rotation in tw_name's local rest basis if twist bone roll differs from host bone
                q_rel_rest = Q_d_rest_world[tw_name].inverted() @ Q_d_rest_world[host_name]
                q_tw_local = (q_rel_rest @ q_tw_host_space @ q_rel_rest.inverted()).normalized()
                q_tw_local = _hemisphere_safe(tw_name, q_tw_local)
                _key_quat(cb, tw_name, out_f, q_tw_local)
                if idx == 0:
                    frame_zero_pose[tw_name] = (q_tw_local.copy(), None)

        _apply_cyclic_tangents(cb, is_loop=is_loop)

        scene.frame_start = 0
        scene.frame_end = out_len

        # Animation Event sidecar JSON
        events_payload = _build_events_sidecar(
            clip_name=clip_name,
            fps=fps,
            out_len=out_len,
            is_loop=is_loop,
            in_place=in_place,
            foot_l_z=foot_l_z,
            foot_r_z=foot_r_z,
            explicit_events=explicit_events,
        )
        events_path = ""
        if events_out:
            events_path = os.path.abspath(events_out)
            os.makedirs(os.path.dirname(events_path), exist_ok=True)
            with open(events_path, "w", encoding="utf-8") as ef:
                json.dump(events_payload, ef, indent=2)

        if save_blend:
            os.makedirs(os.path.dirname(os.path.abspath(save_blend)), exist_ok=True)
            bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(save_blend))

        fbx_bytes = 0
        if out_fbx:
            os.makedirs(os.path.dirname(os.path.abspath(out_fbx)), exist_ok=True)
            for o in bpy.context.scene.objects:
                o.select_set(False)
            dst_arm.select_set(True)
            bpy.context.view_layer.objects.active = dst_arm
            bpy.ops.export_scene.fbx(
                filepath=os.path.abspath(out_fbx),
                use_selection=True,
                object_types={"ARMATURE"},
                global_scale=1.0,
                apply_scale_options="FBX_SCALE_ALL",
                axis_forward="-Z",
                axis_up="Y",
                bake_space_transform=False,
                use_armature_deform_only=True,
                armature_nodetype="NULL",
                add_leaf_bones=False,
                bake_anim=True,
                bake_anim_use_all_actions=False,
                bake_anim_use_nla_strips=False,
                bake_anim_force_startend_keying=True,
                bake_anim_simplify_factor=0.0,
            )
            fbx_bytes = os.path.getsize(os.path.abspath(out_fbx))

        hips_z_range = (
            round(max(hips_world_z_samples) - min(hips_world_z_samples), 5)
            if hips_world_z_samples
            else 0.0
        )

        return {
            "ok": True,
            "clip_name": clip_name,
            "mapped_bones": len(bone_map),
            "twist_bones_baked": [t[0] for t in active_twists],
            "twist_hierarchy": twist_hierarchy,
            "hip_height_ratio": round(height_ratio, 4),
            "yaw_align_deg": round(yaw_align_deg, 2),
            "rest_pose_aligned_bones": rest_align_angles_deg,
            "hips_world_z_bob_range_m": hips_z_range,
            "in_place_world_xy_drift_max_m": round(hips_world_xy_drift_max, 6),
            "frame_range_out": [0, out_len],
            "is_loop": is_loop,
            "in_place": in_place,
            "fcurves": len(cb.fcurves),
            "events_count": len(events_payload["events"]),
            "events_out": events_path,
            "out_fbx": os.path.abspath(out_fbx) if out_fbx else "",
            "fbx_bytes": fbx_bytes,
        }
    finally:
        for o in imported_objs:
            if o.name in bpy.data.objects:
                data = o.data
                bpy.data.objects.remove(o, do_unlink=True)
                if data is not None and data.users == 0:
                    if isinstance(data, bpy.types.Armature):
                        bpy.data.armatures.remove(data)
                    elif isinstance(data, bpy.types.Mesh):
                        bpy.data.meshes.remove(data)


def run_manifest(manifest_path, target_arm_override="", out_dir_override="", rest_align="auto"):
    """Batch retarget all clips defined in an anim_manifest.json file."""
    manifest_abs = os.path.abspath(manifest_path)
    manifest_dir = os.path.dirname(manifest_abs)
    with open(manifest_abs, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    target_arm = target_arm_override or manifest.get("target_arm") or manifest.get("target_armature") or ""
    if not target_arm:
        arm = next((o for o in bpy.context.scene.objects if o.type == "ARMATURE"), None)
        target_arm = arm.name if arm else ""
    hero_name = manifest.get("hero_name", "Hero")
    out_dir = out_dir_override or manifest.get("out_dir", "")
    if out_dir and not os.path.isabs(out_dir):
        out_dir = os.path.normpath(os.path.join(manifest_dir, out_dir))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    events_out_dir = manifest.get("events_out_dir", "")
    if events_out_dir and not os.path.isabs(events_out_dir):
        events_out_dir = os.path.normpath(os.path.join(manifest_dir, events_out_dir))
    if events_out_dir:
        os.makedirs(events_out_dir, exist_ok=True)

    clips = manifest.get("clips", [])
    if not clips:
        return {"ok": False, "error": f"Manifest {manifest_abs} contains zero clips."}

    results = []
    all_ok = True
    for entry in clips:
        cname = entry.get("clip_name") or entry.get("name") or "Clip"
        src_fbx = entry.get("src_fbx", "")
        if src_fbx and not os.path.isabs(src_fbx):
            src_fbx = os.path.normpath(os.path.join(manifest_dir, src_fbx))
        src_arm = entry.get("src_arm", "")
        is_loop = bool(entry.get("loop", entry.get("is_loop", False)))
        if "in_place" in entry:
            in_place = bool(entry["in_place"])
        else:
            in_place = not bool(entry.get("root_motion", False))

        out_fbx = entry.get("out_fbx", "")
        if out_fbx and not os.path.isabs(out_fbx):
            out_fbx = os.path.normpath(os.path.join(out_dir or manifest_dir, out_fbx))
        elif not out_fbx and out_dir:
            out_fbx = os.path.join(out_dir, f"SK_{hero_name}@{cname}.fbx")

        ev_out = entry.get("events_out", "")
        if ev_out and not os.path.isabs(ev_out):
            ev_out = os.path.normpath(os.path.join(events_out_dir or out_dir or manifest_dir, ev_out))
        elif not ev_out and (events_out_dir or out_fbx):
            base_ev_name = f"SK_{hero_name}@{cname}.events.json" if events_out_dir else (os.path.splitext(out_fbx)[0] + ".events.json")
            ev_out = os.path.join(events_out_dir, base_ev_name) if events_out_dir else base_ev_name

        res = run(
            target_arm_name=target_arm,
            src_fbx=src_fbx,
            src_arm_name=src_arm,
            clip_name=cname,
            trim_start=entry.get("trim_start"),
            trim_end=entry.get("trim_end"),
            is_loop=is_loop,
            in_place=in_place,
            rest_align=entry.get("rest_align", rest_align),
            out_fbx=out_fbx,
            events_out=ev_out,
            explicit_events=entry.get("events"),
        )
        results.append(res)
        if not res.get("ok"):
            all_ok = False

    return {
        "ok": all_ok,
        "mode": "manifest",
        "manifest": manifest_abs,
        "target_arm": target_arm,
        "clip_count": len(results),
        "clips": results,
    }


def _parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Kalyeah v4.0 Channelbags Animation Retargeter & Swing-Twist Baker")
    p.add_argument("--target-arm", default="")
    p.add_argument("--src-fbx", default="")
    p.add_argument("--src-arm", default="")
    p.add_argument("--clip-name", default="RetargetedClip")
    p.add_argument("--trim-start", type=int, default=None)
    p.add_argument("--trim-end", type=int, default=None)
    p.add_argument("--loop", action="store_true")
    p.add_argument("--root-motion", action="store_true")
    p.add_argument("--rest-align", choices=["auto", "none"], default="auto")
    p.add_argument("--out-fbx", default="")
    p.add_argument("--events-out", default="")
    p.add_argument("--manifest", default="")
    p.add_argument("--out-dir", default="")
    p.add_argument("--save", default="")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    if args.manifest:
        res = run_manifest(
            manifest_path=args.manifest,
            target_arm_override=args.target_arm,
            out_dir_override=args.out_dir,
            rest_align=args.rest_align,
        )
    else:
        if not args.target_arm:
            print('@@JSON@@{"ok": false, "error": "--target-arm is required when --manifest is not set."}')
            sys.exit(1)
        res = run(
            target_arm_name=args.target_arm,
            src_fbx=args.src_fbx,
            src_arm_name=args.src_arm,
            clip_name=args.clip_name,
            trim_start=args.trim_start,
            trim_end=args.trim_end,
            is_loop=args.loop,
            in_place=not args.root_motion,
            rest_align=args.rest_align,
            out_fbx=args.out_fbx,
            events_out=args.events_out,
            save_blend=args.save,
        )
    print("@@JSON@@" + json.dumps(res))
    if not res.get("ok"):
        sys.exit(1)
