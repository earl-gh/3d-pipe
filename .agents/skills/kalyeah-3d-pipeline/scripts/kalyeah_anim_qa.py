"""Kalyeah Headless Animation Clip & Event Sidecar QA Validator (Blender 5.2.2 LTS, v4.0.0).

Zero external pip dependencies (pure bpy + mathutils + bpy_extras.anim_utils).
Strictly uses Blender 5.2 slotted Action Channelbags (NEVER removed legacy action.fcurves!).
Validates skeletal animation clips against Kalyeah Unity Generic runtime contracts:
  1. Single-frame rotation spikes > 150 deg (both quaternion geodesic velocity AND raw Euler
     gimbal jumps) plus quaternion hemisphere sign-flip discontinuities (q_t . q_{t-1} < 0).
  2. Loop start/end pose & velocity seam continuity (eliminates 1-frame cyclic loop hitches).
  3. Non-unit bone scale keys (|scale - 1.0| > 0.005 breaks Unity Generic / Magica Cloth).
  4. Root-motion drift & ground-plane lock (--in-place horizontal drift + Z-bob preservation
     check vs. --root-motion ground contact & monotonic travel).
  5. Animation Event JSON sidecar contract (AE_* prefix registry, frame/time bounds,
     balanced Start/End & On/Off pairs, and interrupt_safe_teardown flags for Unity
     StateMachineBehaviour.OnStateExit).

Usage (Headless):
  blender -b hero_rom.blend --factory-startup --python-exit-code 1 \
    -P kalyeah_anim_qa.py -- --armature Armature --loop --in-place \
    --events-json ./anim_events/Run_F.events.json --out-json ./qa/anim_qa.json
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
from mathutils import Euler, Quaternion, Vector

ALLOWED_AE_PREFIXES = (
    "AE_Footstep_L",
    "AE_Footstep_R",
    "AE_Smear_On",
    "AE_Smear_Off",
    "AE_HitWindow_Start",
    "AE_HitWindow_End",
    "AE_CancelWindow",
    "AE_Ult_Glow",
    "AE_VFX_Trigger",
    "AE_SFX_Trigger",
    "AE_Invuln_Start",
    "AE_Invuln_End",
)

PAIRED_AE_EVENTS = (
    ("AE_HitWindow_Start", "AE_HitWindow_End"),
    ("AE_Smear_On", "AE_Smear_Off"),
    ("AE_Invuln_Start", "AE_Invuln_End"),
)

INTERRUPT_REQUIRED_EVENTS = {
    "AE_Smear_On",
    "AE_Smear_Off",
    "AE_HitWindow_Start",
    "AE_HitWindow_End",
    "AE_Ult_Glow",
    "AE_Invuln_Start",
    "AE_Invuln_End",
}


def _get_channelbag(arm_ob, action=None):
    """Blender 5.2+ safe channelbag lookup (zero legacy action.fcurves)."""
    ad = arm_ob.animation_data
    act = action or (ad.action if ad else None)
    if act is None:
        return None, None
    slot = ad.action_slot if (ad and ad.action == act and ad.action_slot) else None
    if slot is None and len(act.slots) > 0:
        slot = act.slots[0]
    if slot is None:
        return act, None
    cb = anim_utils.action_get_channelbag_for_slot(act, slot)
    return act, cb


def _quat_geodesic_deg(q1, q2):
    """Unsigned shortest geodesic angle between two unit quaternions in degrees."""
    d = abs(q1.normalized().dot(q2.normalized()))
    d = max(-1.0, min(1.0, d))
    return math.degrees(2.0 * math.acos(d))


def _bone_local_quat(pb):
    """Read evaluated bone local rotation as a unit Quaternion regardless of rotation_mode."""
    if pb.rotation_mode == "QUATERNION":
        return pb.rotation_quaternion.normalized()
    if pb.rotation_mode == "AXIS_ANGLE":
        aa = pb.rotation_axis_angle
        return Quaternion(Vector((aa[1], aa[2], aa[3])), aa[0]).normalized()
    return pb.rotation_euler.to_quaternion().normalized()


def _find_bone_name(arm_ob, candidates):
    low = {b.name.lower(): b.name for b in arm_ob.pose.bones}
    for c in candidates:
        if c in arm_ob.pose.bones:
            return c
        if c.lower() in low:
            return low[c.lower()]
    return None


def validate_events_sidecar(events_path, frame_start, frame_end):
    """Validate Animation Event JSON sidecar contract (AE_* prefixes, bounds, paired teardown)."""
    errors = []
    warnings = []
    if not os.path.exists(events_path):
        return {"present": False, "pass": False, "errors": [f"Events sidecar not found: {events_path}"], "warnings": []}

    with open(events_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    events = data.get("events", [])
    if not isinstance(events, list):
        return {"present": True, "pass": False, "errors": ["Events sidecar 'events' must be a list."], "warnings": []}

    ev_frames = {}
    for idx, ev in enumerate(events):
        name = ev.get("event", "")
        if not name or not any(name == p or name.startswith(p + "_") for p in ALLOWED_AE_PREFIXES):
            errors.append(f"Event #{idx} '{name}' violates canonical AE_* prefix contract.")
        frame = ev.get("frame")
        norm_t = ev.get("normalized_time")
        if frame is not None:
            if frame < frame_start or frame > frame_end:
                errors.append(f"Event #{idx} '{name}' frame={frame} outside clip [{frame_start}, {frame_end}].")
            ev_frames.setdefault(name, []).append(float(frame))
        elif norm_t is not None:
            if norm_t < 0.0 or norm_t > 1.0:
                errors.append(f"Event #{idx} '{name}' normalized_time={norm_t} outside [0.0, 1.0].")
            ev_frames.setdefault(name, []).append(frame_start + float(norm_t) * max(1, frame_end - frame_start))
        else:
            errors.append(f"Event #{idx} '{name}' missing both 'frame' and 'normalized_time'.")

        if name in INTERRUPT_REQUIRED_EVENTS and not ev.get("interrupt_safe_teardown", False):
            errors.append(
                f"Event #{idx} '{name}' must set 'interrupt_safe_teardown': true for Unity StateMachineBehaviour.OnStateExit cleanup."
            )

    for start_ev, end_ev in PAIRED_AE_EVENTS:
        starts = sorted(ev_frames.get(start_ev, []))
        ends = sorted(ev_frames.get(end_ev, []))
        if len(starts) != len(ends):
            errors.append(f"Unbalanced event pair: {len(starts)}x {start_ev} vs {len(ends)}x {end_ev}.")
        else:
            for s_f, e_f in zip(starts, ends):
                if e_f <= s_f:
                    errors.append(f"Invalid ordering: {end_ev} (frame {e_f}) <= {start_ev} (frame {s_f}).")

    return {
        "present": True,
        "event_count": len(events),
        "errors": errors,
        "warnings": warnings,
        "pass": len(errors) == 0,
    }


def validate_armature_action(
    arm_ob,
    action_name="",
    loop=False,
    in_place=False,
    root_motion=False,
    spike_deg=150.0,
    scale_tol=0.005,
    loop_pose_deg_tol=1.0,
    loop_pos_m_tol=0.005,
    loop_vel_deg_tol=15.0,
    drift_tol_m=0.01,
    events_json="",
):
    errors = []
    warnings = []

    action = bpy.data.actions.get(action_name) if action_name else None
    if action is not None:
        ad = arm_ob.animation_data or arm_ob.animation_data_create()
        ad.action = action
        if ad.action_slot is None and len(action.slots) > 0:
            ad.action_slot = action.slots[0]

    act, cb = _get_channelbag(arm_ob, action=action)
    if act is None:
        return {"pass": False, "errors": [f"Armature '{arm_ob.name}' has no assigned Action."], "warnings": [], "metrics": {}}

    f_start, f_end = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
    if f_end <= f_start:
        f_start, f_end = int(bpy.context.scene.frame_start), int(bpy.context.scene.frame_end)
    frame_count = max(1, f_end - f_start + 1)

    # 1. Raw F-Curve Channelbag Inspection (Euler >150deg spikes, non-unit scale curves, quat sign flips)
    raw_euler_spikes = []
    quat_sign_flips = []
    scale_fcurve_violations = []

    if cb is not None:
        euler_curves = {}
        quat_curves = {}
        for fc in cb.fcurves:
            dp = fc.data_path
            if ".scale" in dp:
                for kp in fc.keyframe_points:
                    if abs(kp.co[1] - 1.0) > scale_tol:
                        scale_fcurve_violations.append({"data_path": dp, "index": fc.array_index, "frame": round(kp.co[0], 2), "value": round(kp.co[1], 4)})
            elif ".rotation_euler" in dp:
                euler_curves.setdefault(dp, {})[fc.array_index] = fc
            elif ".rotation_quaternion" in dp:
                quat_curves.setdefault(dp, {})[fc.array_index] = fc

        for dp, axis_map in euler_curves.items():
            for axis_idx, fc in axis_map.items():
                prev_v = None
                for f in range(f_start, f_end + 1):
                    v = math.degrees(fc.evaluate(f))
                    if prev_v is not None and abs(v - prev_v) > spike_deg:
                        raw_euler_spikes.append({"data_path": dp, "axis": axis_idx, "frame": f, "delta_deg": round(abs(v - prev_v), 2)})
                    prev_v = v

        for dp, axis_map in quat_curves.items():
            if len(axis_map) == 4:
                prev_q = None
                for f in range(f_start, f_end + 1):
                    q = Quaternion((axis_map[0].evaluate(f), axis_map[1].evaluate(f), axis_map[2].evaluate(f), axis_map[3].evaluate(f)))
                    if q.magnitude > 1e-6:
                        q.normalize()
                        if prev_q is not None and q.dot(prev_q) < -0.05:
                            quat_sign_flips.append({"data_path": dp, "frame": f, "dot": round(q.dot(prev_q), 4)})
                        prev_q = q

    # 2. Full Frame-by-Frame Evaluated Pose Audit
    scene = bpy.context.scene
    orig_frame = scene.frame_current
    bone_names = [b.name for b in arm_ob.pose.bones]
    root_name = _find_bone_name(arm_ob, ["root", "Root"])
    hips_name = _find_bone_name(arm_ob, ["hips", "pelvis", "mixamorig:hips", "def_pelvis"])

    pose_quats = {bn: [] for bn in bone_names}
    pose_locs = {bn: [] for bn in bone_names}
    world_root_pos = []
    world_hips_pos = []
    geodesic_spikes = []
    eval_scale_violations = []

    try:
        for f in range(f_start, f_end + 1):
            scene.frame_set(f)
            bpy.context.view_layer.update()
            for pb in arm_ob.pose.bones:
                q = _bone_local_quat(pb)
                loc = pb.location.copy()
                sc = pb.scale.copy()
                if any(abs(s - 1.0) > scale_tol for s in sc):
                    if len(eval_scale_violations) < 32:
                        eval_scale_violations.append({"bone": pb.name, "frame": f, "scale": [round(s, 4) for s in sc]})
                if pose_quats[pb.name]:
                    ang = _quat_geodesic_deg(pose_quats[pb.name][-1], q)
                    if ang > spike_deg:
                        geodesic_spikes.append({"bone": pb.name, "frame": f, "delta_deg": round(ang, 2)})
                pose_quats[pb.name].append(q)
                pose_locs[pb.name].append(loc)

            if root_name:
                world_root_pos.append((arm_ob.matrix_world @ arm_ob.pose.bones[root_name].matrix.translation).copy())
            if hips_name:
                world_hips_pos.append((arm_ob.matrix_world @ arm_ob.pose.bones[hips_name].matrix.translation).copy())
    finally:
        scene.frame_set(orig_frame)

    if raw_euler_spikes:
        errors.append(f"Detected {len(raw_euler_spikes)} raw Euler rotation spikes > {spike_deg} deg (gimbal flip risk).")
    if geodesic_spikes:
        errors.append(f"Detected {len(geodesic_spikes)} evaluated single-frame rotation spikes > {spike_deg} deg.")
    if quat_sign_flips:
        warnings.append(f"Detected {len(quat_sign_flips)} quaternion hemisphere sign flips (q.dot(prev_q) < 0); verify Unity slerp continuity.")
    if scale_fcurve_violations or eval_scale_violations:
        errors.append(
            f"Non-unit scale keys detected ({len(scale_fcurve_violations)} curve keys, {len(eval_scale_violations)} evaluated frames outside 1.0 +/- {scale_tol})."
        )

    # 3. Loop Start/End Pose & Velocity Seam Continuity
    loop_metrics = {"checked": bool(loop)}
    if loop and frame_count >= 3:
        max_pose_deg = 0.0
        max_pose_bone = ""
        max_pos_m = 0.0
        max_vel_deg = 0.0
        max_vel_bone = ""
        for bn in bone_names:
            qs = pose_quats[bn]
            ls = pose_locs[bn]
            d_pose = _quat_geodesic_deg(qs[0], qs[-1])
            if d_pose > max_pose_deg:
                max_pose_deg = d_pose
                max_pose_bone = bn
            d_loc = (ls[-1] - ls[0]).length
            if d_loc > max_pos_m:
                max_pos_m = d_loc

            # Velocity seam: incoming delta (end - end-1) vs outgoing delta (start+1 - start)
            q_out = qs[0].inverted() @ qs[1]
            q_in = qs[-2].inverted() @ qs[-1]
            d_vel = _quat_geodesic_deg(q_in, q_out)
            if d_vel > max_vel_deg:
                max_vel_deg = d_vel
                max_vel_bone = bn

        loop_metrics.update({
            "max_start_end_rot_deg": round(max_pose_deg, 3),
            "worst_pose_bone": max_pose_bone,
            "max_start_end_loc_m": round(max_pos_m, 5),
            "max_velocity_seam_deg": round(max_vel_deg, 3),
            "worst_velocity_bone": max_vel_bone,
            "pose_pass": max_pose_deg <= loop_pose_deg_tol and max_pos_m <= loop_pos_m_tol,
            "velocity_pass": max_vel_deg <= loop_vel_deg_tol,
        })
        if not loop_metrics["pose_pass"]:
            errors.append(
                f"Loop pose mismatch: '{max_pose_bone}' start-vs-end delta {max_pose_deg:.2f} deg (tol {loop_pose_deg_tol}), loc {max_pos_m:.4f} m."
            )
        if not loop_metrics["velocity_pass"]:
            warnings.append(
                f"Loop velocity seam hitch on '{max_vel_bone}': tangent velocity jump {max_vel_deg:.2f} deg/frame (tol {loop_vel_deg_tol})."
            )

    # 4. Root-Motion & In-Place Drift Audit
    rm_metrics = {"in_place": bool(in_place), "root_motion": bool(root_motion)}
    track_pts = world_hips_pos if world_hips_pos else world_root_pos
    if track_pts:
        xy_drift = math.hypot(track_pts[-1].x - track_pts[0].x, track_pts[-1].y - track_pts[0].y)
        zs = [p.z for p in track_pts]
        z_bob_range = max(zs) - min(zs)
        rm_metrics["hips_xy_drift_m"] = round(xy_drift, 5)
        rm_metrics["hips_z_bob_range_m"] = round(z_bob_range, 5)
        if in_place and xy_drift > drift_tol_m:
            errors.append(f"In-place clip horizontal XY drift {xy_drift:.4f} m exceeds tolerance {drift_tol_m} m.")
        if in_place and loop and z_bob_range < 1e-4 and frame_count > 10:
            warnings.append("In-place loop has zero vertical Z hip bob (verify in_place did not clamp vertical world Z).")

    if root_motion and world_root_pos:
        max_root_z_dev = max(abs(p.z - world_root_pos[0].z) for p in world_root_pos)
        total_rm_xy = math.hypot(world_root_pos[-1].x - world_root_pos[0].x, world_root_pos[-1].y - world_root_pos[0].y)
        rm_metrics["root_max_z_deviation_m"] = round(max_root_z_dev, 5)
        rm_metrics["root_total_xy_travel_m"] = round(total_rm_xy, 4)
        if max_root_z_dev > 0.02:
            warnings.append(f"Root-motion bone deviates {max_root_z_dev:.4f} m vertically from ground plane.")

    # 5. Animation Event JSON Sidecar Audit
    events_report = {"present": False, "pass": True}
    if events_json:
        events_report = validate_events_sidecar(events_json, f_start, f_end)
        errors.extend(events_report.get("errors", []))
        warnings.extend(events_report.get("warnings", []))

    return {
        "schema_version": "4.0.0",
        "tool": "kalyeah_anim_qa",
        "armature": arm_ob.name,
        "action": act.name,
        "frame_range": [f_start, f_end],
        "frame_count": frame_count,
        "bone_count": len(bone_names),
        "pass": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "metrics": {
            "raw_euler_spikes": raw_euler_spikes[:16],
            "geodesic_spikes": geodesic_spikes[:16],
            "quat_sign_flips": quat_sign_flips[:16],
            "scale_fcurve_violations": scale_fcurve_violations[:16],
            "eval_scale_violations": eval_scale_violations[:16],
            "loop": loop_metrics,
            "root_motion": rm_metrics,
            "events_sidecar": events_report,
        },
    }


def run(
    armature_name="",
    action_name="",
    fbx_path="",
    loop=False,
    in_place=False,
    root_motion=False,
    spike_deg=150.0,
    events_json="",
    out_json="",
):
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    tmp_scene = None
    orig_scene = bpy.context.scene
    try:
        if fbx_path:
            tmp_scene = bpy.data.scenes.new("_kalyeah_anim_qa_fbx")
            bpy.context.window.scene = tmp_scene
            bpy.ops.import_scene.fbx(filepath=os.path.abspath(fbx_path))

        arm_ob = (
            bpy.data.objects.get(armature_name)
            if armature_name
            else next((o for o in bpy.context.scene.objects if o.type == "ARMATURE"), None)
        )
        if arm_ob is None:
            return {"pass": False, "errors": ["No Armature object found to validate."], "warnings": [], "metrics": {}}

        report = validate_armature_action(
            arm_ob,
            action_name=action_name,
            loop=loop,
            in_place=in_place,
            root_motion=root_motion,
            spike_deg=spike_deg,
            events_json=events_json,
        )
        if out_json:
            os.makedirs(os.path.dirname(os.path.abspath(out_json)), exist_ok=True)
            with open(out_json, "w", encoding="utf-8") as f:
                json.dump(report, f, indent=2)
        return report
    finally:
        if tmp_scene is not None:
            bpy.context.window.scene = orig_scene
            for o in list(tmp_scene.objects):
                bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.scenes.remove(tmp_scene)


def _parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Kalyeah v4.0 Headless Animation & Event Sidecar QA Validator")
    p.add_argument("--armature", default="")
    p.add_argument("--action", default="")
    p.add_argument("--fbx", default="")
    p.add_argument("--loop", action="store_true")
    p.add_argument("--in-place", action="store_true")
    p.add_argument("--root-motion", action="store_true")
    p.add_argument("--spike-deg", type=float, default=150.0)
    p.add_argument("--events-json", default="")
    p.add_argument("--out-json", default="")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    report = run(
        armature_name=args.armature,
        action_name=args.action,
        fbx_path=args.fbx,
        loop=args.loop,
        in_place=args.in_place,
        root_motion=args.root_motion,
        spike_deg=args.spike_deg,
        events_json=args.events_json,
        out_json=args.out_json,
    )
    print(json.dumps(report, indent=2))
    if not report.get("pass", False):
        sys.exit(1)
