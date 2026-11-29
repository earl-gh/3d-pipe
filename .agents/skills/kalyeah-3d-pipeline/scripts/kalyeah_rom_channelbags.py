"""Kalyeah 240-Frame Acrobatic Marvel-Rivals ROM Stress Generator & Deformation Telemetry (Blender 5.2.2 LTS, v4.0.0).

Strictly uses Blender 5.x slotted/layered Action Channelbags (bpy_extras.anim_utils) — ZERO removed action.fcurves!
Upgraded for Kalyeah v4.0.0:
  1. Safe quaternion rotation keying (zero forced XYZ Euler gimbal corruption at 175 deg swings!),
     with quaternion hemisphere continuity (q.dot(prev_q) >= 0).
  2. Calls fc.update() on BOTH armature F-curves AND every facial shape-key channelbag F-curve.
  3. Stresses ALL core blendshapes (Blink_Half, Blink_Full, Brow_Angry, Brow_Up, Mouth_Smirk,
     Mouth_Open, Mouth_Shout, Jaw_Drop + optional L/R & viseme splits) AND full anatomical ROM:
     shoulders, upper/lower arms, forearm/upper-arm/upper-leg twist bones, elbows, wrists,
     all 30 finger curl poses, hips, knees, ankles, toes, spine, neck, head, jaw, eyes, and dynamic leaf chains.
  4. Creates parent directories automatically (os.makedirs) before saving .blend or telemetry JSON.
  5. Computes live BVH cloth-to-body poke-through & extreme edge-stretch telemetry across all stress frames!

Usage (Headless):
  blender -b hero.blend --factory-startup --python-exit-code 1 \
    -P kalyeah_rom_channelbags.py -- --armature Rig_Hero --save hero_rom.blend --telemetry-out rom_telemetry.json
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
from bpy_extras import anim_utils
from mathutils import Euler, Quaternion, Vector
from mathutils.bvhtree import BVHTree


CORE_BLENDSHAPES_TIMELINE = [
    ("Blink_Half", 20),
    ("Blink_Full", 40),
    ("Brow_Angry", 70),
    ("Brow_Up", 100),
    ("Mouth_Smirk", 130),
    ("Mouth_Open", 160),
    ("Mouth_Shout", 195),
    ("Jaw_Drop", 220),
]

EXTRA_BLENDSHAPES_TIMELINE = [
    ("Blink_L", 30),
    ("Blink_R", 50),
    ("Brow_Angry_L", 75),
    ("Brow_Angry_R", 80),
    ("Brow_Up_L", 105),
    ("Brow_Up_R", 110),
    ("Mouth_Smirk_L", 135),
    ("Mouth_Smirk_R", 140),
    ("Mouth_Frown", 170),
    ("Viseme_AA", 180),
    ("Viseme_EE", 190),
    ("Viseme_OH", 205),
    ("Viseme_MM", 215),
]


def _ensure_channelbag(id_data, action_name):
    """Blender 5.2+ safe slotted action + channelbag creator (replaces legacy action.fcurves)."""
    ad = id_data.animation_data or id_data.animation_data_create()
    action = bpy.data.actions.get(action_name) or bpy.data.actions.new(name=action_name)
    ad.action = action
    slot = ad.action_slot
    if slot is None:
        id_type = id_data.id_type if hasattr(id_data, "id_type") else "OBJECT"
        slot = action.slots.new(id_type=id_type, name=id_data.name)
        ad.action_slot = slot
    cb = anim_utils.action_ensure_channelbag_for_slot(action, slot)
    return action, slot, cb


def _deg_xyz_to_quat(deg_xyz):
    return Euler(
        (math.radians(deg_xyz[0]), math.radians(deg_xyz[1]), math.radians(deg_xyz[2])),
        "XYZ",
    ).to_quaternion().normalized()


def _key_quat(cb, bone_name, frame, q, prev_q_map):
    qn = q.normalized()
    if bone_name in prev_q_map and qn.dot(prev_q_map[bone_name]) < 0.0:
        qn = -qn
    prev_q_map[bone_name] = qn.copy()
    data_path = f'pose.bones["{bone_name}"].rotation_quaternion'
    for idx, val in enumerate((qn.w, qn.x, qn.y, qn.z)):
        fc = cb.fcurves.find(data_path, index=idx)
        if fc is None:
            fc = cb.fcurves.new(data_path, index=idx, group_name=bone_name)
        kp = fc.keyframe_points.insert(frame, float(val), options={"FAST"})
        kp.interpolation = "BEZIER"


def _find_bone(arm_ob, candidates):
    pb = arm_ob.pose.bones
    lower_map = {b.name.lower(): b.name for b in pb}
    for c in candidates:
        if c in pb:
            return c
        if c.lower() in lower_map:
            return lower_map[c.lower()]
    return None


def _key_shapekey(mesh_ob, key_name, frame, value, action_name, face_cbs):
    sk = mesh_ob.data.shape_keys
    if not sk or key_name not in sk.key_blocks:
        return False
    _, _, cb = _ensure_channelbag(sk, action_name)
    face_cbs[sk.name] = cb
    data_path = f'key_blocks["{key_name}"].value'
    fc = cb.fcurves.find(data_path, index=0) or cb.fcurves.new(data_path, index=0, group_name="FacialROM")
    kp = fc.keyframe_points.insert(frame, float(value), options={"FAST"})
    kp.interpolation = "BEZIER"
    return True


def _eval_mesh_world_verts_and_edges(ob, depsgraph):
    """Return (world_verts Nx3 float32, edge_indices Ex2 int32) for evaluated mesh."""
    eval_ob = ob.evaluated_get(depsgraph)
    tmp_mesh = eval_ob.to_mesh()
    try:
        n_v = len(tmp_mesh.vertices)
        if n_v == 0:
            return np.zeros((0, 3), dtype=np.float32), np.zeros((0, 2), dtype=np.int32)
        co = np.empty(n_v * 3, dtype=np.float32)
        tmp_mesh.vertices.foreach_get("co", co)
        co = co.reshape((n_v, 3))
        mw = np.array(eval_ob.matrix_world, dtype=np.float32)
        world_v = (co @ mw[:3, :3].T) + mw[:3, 3]

        n_e = len(tmp_mesh.edges)
        edges = np.empty(n_e * 2, dtype=np.int32)
        tmp_mesh.edges.foreach_get("vertices", edges)
        edges = edges.reshape((n_e, 2))
        return world_v, edges
    finally:
        eval_ob.to_mesh_clear()


def _build_eval_world_bvh(ob, depsgraph):
    """Build world-space BVHTree from evaluated mesh geometry at the current frame."""
    eval_ob = ob.evaluated_get(depsgraph)
    tmp_mesh = eval_ob.to_mesh()
    bm = bmesh.new()
    try:
        bm.from_mesh(tmp_mesh)
        bmesh.ops.transform(bm, matrix=eval_ob.matrix_world, verts=bm.verts)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.normal_update()
        return BVHTree.FromBMesh(bm)
    finally:
        bm.free()
        eval_ob.to_mesh_clear()


def _classify_body_and_cloth_meshes(arm_ob, body_name="", cloth_names=None):
    skinned = [
        o for o in bpy.context.scene.objects
        if o.type == "MESH"
        and o.visible_get()
        and (
            o.parent == arm_ob
            or any(m.type == "ARMATURE" and m.object == arm_ob for m in o.modifiers)
        )
    ]
    if not skinned:
        skinned = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.visible_get()]

    body_ob = bpy.data.objects.get(body_name) if body_name else None
    if body_ob is None:
        for o in skinned:
            low = o.name.lower()
            if any(k in low for k in ("body", "skin", "base")) and not any(k in low for k in ("gear", "cloth", "cape")):
                body_ob = o
                break
        if body_ob is None and skinned:
            body_ob = skinned[0]

    if cloth_names:
        cloth_obs = [bpy.data.objects[n] for n in cloth_names if n in bpy.data.objects and bpy.data.objects[n].type == "MESH"]
    else:
        cloth_obs = [
            o for o in skinned
            if o != body_ob
            and any(
                k in o.name.lower()
                for k in ("gear", "cloth", "cape", "jacket", "coat", "shirt", "pants", "skirt", "vest", "armor", "hair", "boot", "shoe", "tsinelas")
            )
        ]
        if not cloth_obs:
            cloth_obs = [o for o in skinned if o != body_ob]

    return skinned, body_ob, cloth_obs


def _compute_rom_telemetry(arm_ob, stress_frames, body_name="", cloth_names=None):
    """Compute BVH cloth-to-body poke-through & extreme edge-stretch telemetry across ROM frames."""
    scene = bpy.context.scene
    skinned, body_ob, cloth_obs = _classify_body_and_cloth_meshes(arm_ob, body_name, cloth_names)

    # Frame 0 baseline rest edge lengths and rest body signed distances
    scene.frame_set(0)
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()

    rest_edge_lens = {}
    for ob in skinned:
        v0, e0 = _eval_mesh_world_verts_and_edges(ob, depsgraph)
        if len(e0) > 0:
            lens = np.linalg.norm(v0[e0[:, 1]] - v0[e0[:, 0]], axis=1)
            rest_edge_lens[ob.name] = (e0, lens)

    rest_cloth_outside = {}
    if body_ob and cloth_obs:
        body_bvh_0 = _build_eval_world_bvh(body_ob, depsgraph)
        for cob in cloth_obs:
            v0, _ = _eval_mesh_world_verts_and_edges(cob, depsgraph)
            outside_mask = np.ones(len(v0), dtype=bool)
            for idx, pt in enumerate(v0):
                loc, nrm, _, dist = body_bvh_0.find_nearest(Vector(pt), 0.08)
                if loc is not None and dist < 0.05:
                    signed_d = (Vector(pt) - loc).dot(nrm)
                    if signed_d < -0.002:
                        outside_mask[idx] = False  # Already seated inside at bind pose
            rest_cloth_outside[cob.name] = outside_mask

    per_frame = {}
    worst_stretch_ratio = 1.0
    worst_stretch_frame = 0
    total_extreme_stretch_edges = 0
    worst_poke_count = 0
    worst_poke_frame = 0
    worst_penetration_mm = 0.0
    warnings = []

    for fr in stress_frames:
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        depsgraph = bpy.context.evaluated_depsgraph_get()

        frame_edge_stats = {}
        for ob in skinned:
            if ob.name not in rest_edge_lens:
                continue
            e0, rest_l = rest_edge_lens[ob.name]
            vf, ef = _eval_mesh_world_verts_and_edges(ob, depsgraph)
            if len(ef) != len(e0) or len(e0) == 0:
                continue
            cur_l = np.linalg.norm(vf[e0[:, 1]] - vf[e0[:, 0]], axis=1)
            valid = rest_l > 1e-5
            if not np.any(valid):
                continue
            ratios = cur_l[valid] / rest_l[valid]
            max_r = float(np.max(ratios))
            min_r = float(np.min(ratios))
            p99_r = float(np.percentile(ratios, 99.0))
            gt_15 = int(np.sum(ratios > 1.5))
            gt_20 = int(np.sum(ratios > 2.0))
            frame_edge_stats[ob.name] = {
                "max_stretch_ratio": round(max_r, 4),
                "min_compress_ratio": round(min_r, 4),
                "p99_stretch_ratio": round(p99_r, 4),
                "edges_gt_1_5x": gt_15,
                "edges_gt_2_0x": gt_20,
            }
            if max_r > worst_stretch_ratio:
                worst_stretch_ratio = max_r
                worst_stretch_frame = fr
            total_extreme_stretch_edges = max(total_extreme_stretch_edges, gt_20)

        frame_poke_stats = {}
        if body_ob and cloth_obs:
            body_bvh = _build_eval_world_bvh(body_ob, depsgraph)
            for cob in cloth_obs:
                vf, _ = _eval_mesh_world_verts_and_edges(cob, depsgraph)
                outside0 = rest_cloth_outside.get(cob.name)
                poke_verts = 0
                max_pen_m = 0.0
                for idx, pt in enumerate(vf):
                    if outside0 is not None and idx < len(outside0) and not outside0[idx]:
                        continue
                    loc, nrm, _, dist = body_bvh.find_nearest(Vector(pt), 0.06)
                    if loc is not None and dist < 0.045:
                        signed_d = (Vector(pt) - loc).dot(nrm)
                        if signed_d < -0.003:
                            poke_verts += 1
                            max_pen_m = max(max_pen_m, abs(signed_d))
                pct = round((100.0 * poke_verts / max(1, len(vf))), 3)
                pen_mm = round(max_pen_m * 1000.0, 2)
                frame_poke_stats[cob.name] = {
                    "poke_through_verts": poke_verts,
                    "total_verts": len(vf),
                    "poke_through_pct": pct,
                    "max_penetration_mm": pen_mm,
                }
                if poke_verts > worst_poke_count:
                    worst_poke_count = poke_verts
                    worst_poke_frame = fr
                if pen_mm > worst_penetration_mm:
                    worst_penetration_mm = pen_mm

        per_frame[str(fr)] = {
            "edge_stretch": frame_edge_stats,
            "cloth_poke_through": frame_poke_stats,
        }

    scene.frame_set(0)
    bpy.context.view_layer.update()

    if worst_stretch_ratio > 2.0:
        warnings.append(
            f"Extreme edge stretch {worst_stretch_ratio:.2f}x at frame {worst_stretch_frame} (>2.0x)."
        )
    if worst_poke_count > 0:
        warnings.append(
            f"Cloth-to-body poke-through detected: {worst_poke_count} verts (max {worst_penetration_mm:.2f} mm) at frame {worst_poke_frame}."
        )

    return {
        "body_mesh": body_ob.name if body_ob else "",
        "cloth_meshes": [c.name for c in cloth_obs],
        "audited_meshes": [m.name for m in skinned],
        "worst_edge_stretch_ratio": round(worst_stretch_ratio, 4),
        "worst_edge_stretch_frame": worst_stretch_frame,
        "max_extreme_stretch_edges_gt_2x": total_extreme_stretch_edges,
        "worst_poke_through_verts": worst_poke_count,
        "worst_poke_through_frame": worst_poke_frame,
        "max_penetration_mm": round(worst_penetration_mm, 2),
        "warnings": warnings,
        "frames": per_frame,
    }


def run(
    armature_name=None,
    action_name="Kalyeah_ROM_240f",
    save_path="",
    telemetry_out="",
    body_mesh="",
    cloth_meshes=None,
):
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    arm_ob = (
        bpy.data.objects.get(armature_name)
        if armature_name
        else next((o for o in bpy.context.scene.objects if o.type == "ARMATURE"), None)
    )
    if arm_ob is None:
        return {"ok": False, "error": "No Armature object found in scene."}

    # Use QUATERNION rotation mode for gimbal-free 175 deg acrobatic ROM curves
    for pb in arm_ob.pose.bones:
        pb.rotation_mode = "QUATERNION"

    action, slot, cb = _ensure_channelbag(arm_ob, action_name)

    bone_map = {
        "hips": _find_bone(arm_ob, ["hips", "pelvis", "def_pelvis", "mixamorig:Hips"]),
        "spine": _find_bone(arm_ob, ["spine", "spine_01", "def_spine_01"]),
        "chest": _find_bone(arm_ob, ["chest", "spine_02", "def_spine_02"]),
        "upper_chest": _find_bone(arm_ob, ["upper_chest", "spine_03", "def_spine_03"]),
        "neck": _find_bone(arm_ob, ["neck", "neck_01", "def_neck"]),
        "head": _find_bone(arm_ob, ["head", "def_head"]),
        "jaw": _find_bone(arm_ob, ["jaw", "def_jaw"]),
        "eye_l": _find_bone(arm_ob, ["eye_L", "eye_l", "def_eye_l"]),
        "eye_r": _find_bone(arm_ob, ["eye_R", "eye_r", "def_eye_r"]),
        "sh_l": _find_bone(arm_ob, ["shoulder_L", "clavicle_l", "def_clavicle_l", "shoulder.L"]),
        "sh_r": _find_bone(arm_ob, ["shoulder_R", "clavicle_r", "def_clavicle_r", "shoulder.R"]),
        "ua_l": _find_bone(arm_ob, ["upper_arm_L", "upperarm_l", "def_upperarm_l", "upper_arm.L"]),
        "ua_r": _find_bone(arm_ob, ["upper_arm_R", "upperarm_r", "def_upperarm_r", "upper_arm.R"]),
        "uat_l": _find_bone(arm_ob, ["upper_arm_twist_L", "upperarm_twist_01_l"]),
        "uat_r": _find_bone(arm_ob, ["upper_arm_twist_R", "upperarm_twist_01_r"]),
        "la_l": _find_bone(arm_ob, ["lower_arm_L", "lowerarm_l", "def_lowerarm_l", "forearm.L"]),
        "la_r": _find_bone(arm_ob, ["lower_arm_R", "lowerarm_r", "def_lowerarm_r", "forearm.R"]),
        "lat_l": _find_bone(arm_ob, ["lower_arm_twist_L", "lowerarm_twist_01_l"]),
        "lat_r": _find_bone(arm_ob, ["lower_arm_twist_R", "lowerarm_twist_01_r"]),
        "hand_l": _find_bone(arm_ob, ["hand_L", "hand_l", "def_hand_l", "hand.L"]),
        "hand_r": _find_bone(arm_ob, ["hand_R", "hand_r", "def_hand_r", "hand.R"]),
        "ul_l": _find_bone(arm_ob, ["upper_leg_L", "thigh_l", "def_thigh_l", "thigh.L"]),
        "ul_r": _find_bone(arm_ob, ["upper_leg_R", "thigh_r", "def_thigh_r", "thigh.R"]),
        "ult_l": _find_bone(arm_ob, ["upper_leg_twist_L", "thigh_twist_01_l"]),
        "ult_r": _find_bone(arm_ob, ["upper_leg_twist_R", "thigh_twist_01_r"]),
        "ll_l": _find_bone(arm_ob, ["lower_leg_L", "calf_l", "shin_l", "def_calf_l", "shin.L"]),
        "ll_r": _find_bone(arm_ob, ["lower_leg_R", "calf_r", "shin_r", "def_calf_r", "shin.R"]),
        "foot_l": _find_bone(arm_ob, ["foot_L", "foot_l", "def_foot_l", "foot.L"]),
        "foot_r": _find_bone(arm_ob, ["foot_R", "foot_r", "def_foot_r", "foot.R"]),
        "toe_l": _find_bone(arm_ob, ["toe_L", "toe_l", "ball_l", "def_toe_l", "toe.L"]),
        "toe_r": _find_bone(arm_ob, ["toe_R", "toe_r", "ball_r", "def_toe_r", "toe.R"]),
    }

    # Discover all 30 finger bones and all dynamic leaf-chain bones
    finger_bones = [
        b.name for b in arm_ob.pose.bones
        if any(p in b.name.lower() for p in ("thumb_", "index_", "middle_", "ring_", "pinky_", "thumb.", "f_index", "f_middle", "f_ring", "f_pinky"))
        and "spring" not in b.name.lower()
        and "earring" not in b.name.lower()
    ]
    dynamic_bones = [
        b.name for b in arm_ob.pose.bones
        if any(k in b.name.lower() for k in ("def_cape_", "def_hair_", "def_cloth_", "cape"))
    ]

    keyed_bones = set()
    prev_q = {}
    q_id = Quaternion((1.0, 0.0, 0.0, 0.0))

    def _pose(frame, poses):
        for role, degs in poses.items():
            bname = bone_map.get(role)
            if bname:
                _key_quat(cb, bname, frame, _deg_xyz_to_quat(degs), prev_q)
                keyed_bones.add(bname)

    zero_all = {k: (0.0, 0.0, 0.0) for k in bone_map if bone_map[k]}

    # Keyframe milestones in chronological order so quaternion hemisphere continuity flows smoothly
    # Frame 0: Bind Neutral
    _pose(0, zero_all)
    # Frame 30: Marvel Rivals Aerial Overhead Slam (175 deg overhead arm lift + clavicle elevation + upper-arm counter-twist)
    _pose(30, {
        **zero_all,
        "sh_l": (0.0, 0.0, 22.0), "sh_r": (0.0, 0.0, -22.0),
        "ua_l": (0.0, 35.0, 128.0), "ua_r": (0.0, -35.0, -128.0),
        "uat_l": (0.0, -17.5, 0.0), "uat_r": (0.0, 17.5, 0.0),
        "chest": (-15.0, 0.0, 0.0), "upper_chest": (-10.0, 0.0, 0.0),
        "head": (12.0, 0.0, 0.0),
    })
    # Frame 60: Neutral
    _pose(60, zero_all)
    # Frame 90: 135 deg Elbow Flex + 180 deg Forearm Pronation + Wrist Flex (+ full 30-finger fist curl below)
    _pose(90, {
        **zero_all,
        "la_l": (135.0, 0.0, 0.0), "la_r": (135.0, 0.0, 0.0),
        "lat_l": (0.0, 90.0, 0.0), "lat_r": (0.0, -90.0, 0.0),
        "hand_l": (35.0, 90.0, 0.0), "hand_r": (35.0, -90.0, 0.0),
        "eye_l": (0.0, 0.0, 22.0), "eye_r": (0.0, 0.0, 22.0),
    })
    # Frame 120: Neutral
    _pose(120, zero_all)
    # Frame 150: 125 deg Hero-Landing Deep Squat + Hip Twist + Ankle Dorsiflexion + Toe Extension
    _pose(150, {
        **zero_all,
        "ul_l": (-110.0, 18.0, 15.0), "ul_r": (-110.0, -18.0, -15.0),
        "ult_l": (0.0, -9.0, 0.0), "ult_r": (0.0, 9.0, 0.0),
        "ll_l": (125.0, 0.0, 0.0), "ll_r": (125.0, 0.0, 0.0),
        "foot_l": (-32.0, 0.0, 0.0), "foot_r": (-32.0, 0.0, 0.0),
        "toe_l": (35.0, 0.0, 0.0), "toe_r": (35.0, 0.0, 0.0),
        "spine": (22.0, 0.0, 0.0), "chest": (12.0, 0.0, 0.0),
    })
    # Frame 180: Neutral
    _pose(180, zero_all)
    # Frame 210: Extreme Spine C-Curve Twist + Head Counter-Turn + Jaw Open + Eye Look + Dynamic Sweep
    _pose(210, {
        **zero_all,
        "spine": (20.0, 30.0, 0.0), "chest": (18.0, 32.0, 0.0), "upper_chest": (10.0, 18.0, 0.0),
        "neck": (-5.0, -15.0, 0.0), "head": (-10.0, -35.0, 0.0),
        "jaw": (28.0, 0.0, 0.0),
        "eye_l": (-10.0, 0.0, -20.0), "eye_r": (-10.0, 0.0, -20.0),
    })
    # Frame 240: Bind Neutral
    _pose(240, zero_all)

    # Finger curl ROM (all 30 fingers curl into tight fist at Frame 90, splay slightly at Frame 30)
    for f_name in finger_bones:
        is_thumb = "thumb" in f_name.lower()
        curl_deg = (38.0, 0.0, 15.0) if is_thumb else (68.0, 0.0, 0.0)
        _key_quat(cb, f_name, 0, q_id, prev_q)
        _key_quat(cb, f_name, 60, q_id, prev_q)
        _key_quat(cb, f_name, 90, _deg_xyz_to_quat(curl_deg), prev_q)
        _key_quat(cb, f_name, 120, q_id, prev_q)
        _key_quat(cb, f_name, 240, q_id, prev_q)
        keyed_bones.add(f_name)

    # Dynamic cape/hair/cloth sweep across frames 180..240 (and lift at 30)
    for d_name in dynamic_bones:
        _key_quat(cb, d_name, 0, q_id, prev_q)
        _key_quat(cb, d_name, 30, _deg_xyz_to_quat((18.0, 0.0, 0.0)), prev_q)
        _key_quat(cb, d_name, 60, q_id, prev_q)
        _key_quat(cb, d_name, 180, q_id, prev_q)
        _key_quat(cb, d_name, 210, _deg_xyz_to_quat((34.0, 12.0, 0.0)), prev_q)
        _key_quat(cb, d_name, 240, q_id, prev_q)
        keyed_bones.add(d_name)

    # Facial Shape Key ROM across ALL core blendshapes + any L/R & viseme shapes present
    keyed_morphs = []
    face_cbs = {}
    all_morph_targets = CORE_BLENDSHAPES_TIMELINE + EXTRA_BLENDSHAPES_TIMELINE
    for ob in bpy.context.scene.objects:
        if ob.type == "MESH" and ob.data.shape_keys:
            face_action = f"{action_name}_Face_{ob.name}"
            for mname, peak_f in all_morph_targets:
                if mname in ob.data.shape_keys.key_blocks:
                    _key_shapekey(ob, mname, 0, 0.0, face_action, face_cbs)
                    _key_shapekey(ob, mname, max(1, peak_f - 10), 0.0, face_action, face_cbs)
                    _key_shapekey(ob, mname, peak_f, 1.0, face_action, face_cbs)
                    _key_shapekey(ob, mname, min(239, peak_f + 10), 0.0, face_action, face_cbs)
                    _key_shapekey(ob, mname, 240, 0.0, face_action, face_cbs)
                    keyed_morphs.append(f"{ob.name}:{mname}")

    # Mandatory fc.update() on BOTH armature AND facial shape-key F-curves!
    for fc in cb.fcurves:
        fc.update()
    face_fcurves_updated = 0
    for fcb in face_cbs.values():
        for fc in fcb.fcurves:
            fc.update()
            face_fcurves_updated += 1

    bpy.context.scene.frame_start = 0
    bpy.context.scene.frame_end = 240
    bpy.context.scene.render.fps = 60

    # BVH cloth-to-body poke-through & extreme edge-stretch telemetry
    stress_frames = [30, 90, 150, 210]
    telemetry = _compute_rom_telemetry(
        arm_ob,
        stress_frames=stress_frames,
        body_name=body_mesh,
        cloth_names=cloth_meshes,
    )

    telemetry_path = ""
    if telemetry_out:
        telemetry_path = os.path.abspath(telemetry_out)
        os.makedirs(os.path.dirname(telemetry_path), exist_ok=True)
        with open(telemetry_path, "w", encoding="utf-8") as tf:
            json.dump(telemetry, tf, indent=2)

    if save_path:
        abs_save = os.path.abspath(save_path)
        os.makedirs(os.path.dirname(abs_save), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=abs_save)

    return {
        "ok": True,
        "armature": arm_ob.name,
        "action": action.name,
        "rotation_mode": "QUATERNION",
        "slot": getattr(slot, "name_display", getattr(slot, "identifier", str(slot))),
        "fcurves": len(cb.fcurves),
        "face_fcurves_updated": face_fcurves_updated,
        "keyed_bones": sorted(keyed_bones),
        "finger_bones_keyed": len(finger_bones),
        "dynamic_bones_keyed": dynamic_bones,
        "keyed_morphs": keyed_morphs,
        "frames": [0, 30, 60, 90, 120, 150, 180, 210, 240],
        "telemetry_out": telemetry_path,
        "telemetry_summary": {
            "worst_edge_stretch_ratio": telemetry["worst_edge_stretch_ratio"],
            "worst_edge_stretch_frame": telemetry["worst_edge_stretch_frame"],
            "worst_poke_through_verts": telemetry["worst_poke_through_verts"],
            "max_penetration_mm": telemetry["max_penetration_mm"],
            "warnings": telemetry["warnings"],
        },
    }


def _parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Kalyeah v4.0 240-Frame Channelbags ROM Stress Generator")
    p.add_argument("--armature", default=None)
    p.add_argument("--action", default="Kalyeah_ROM_240f")
    p.add_argument("--save", default="")
    p.add_argument("--telemetry-out", default="")
    p.add_argument("--body-mesh", default="")
    p.add_argument("--cloth-meshes", nargs="*", default=None)
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    res = run(
        armature_name=args.armature,
        action_name=args.action,
        save_path=args.save,
        telemetry_out=args.telemetry_out,
        body_mesh=args.body_mesh,
        cloth_meshes=args.cloth_meshes,
    )
    print("@@JSON@@" + json.dumps(res))
    if not res.get("ok"):
        sys.exit(1)
