"""Kalyeah Gate 1.5 High-Poly Sculpt Intake & Normalization Preprocessor (Blender 5.2.2 LTS, v4.0.0).

Zero external pip dependencies (pure bpy + bmesh + mathutils + numpy).
Prepares hand-made high-poly sculpts (Blender, or ZBrush via FBX / OBJ / glTF) before canonical
wrapping. Kalyeah uses no image-to-3D generation; this script only normalizes sculpts. Runs before wrapping in kalyeah_wrap_template.py:
  1. Welds glTF/UV-split duplicate vertices, strips loose/degenerate geometry, and recalculates outward normals.
  2. Auto-orients upright (+Z) and facing Kalyeah forward (-Y) using upper-torso PCA + feet/nose front voting.
  3. Proportion-normalizes strictly to archetype target height (kid=1.50m, agile=1.75m, heavy=2.02m, or custom)
     and grounds strictly on Z=0.0, centered symmetrically on X=0.0, Y=0.0 with clean (1,1,1) applied transforms.
  4. Audits left-right symmetry via BVH mirror distance (median & 95th percentile mm) + Gate 1.5 salvage checks
     (inner-leg/ankle fusion detection & arm A-pose elevation estimate).
  5. Emits canonical 3D landmark anchor JSON (stage0_landmarks.json) ready for kalyeah_wrap_template.py!

Usage (Headless):
  blender -b --factory-startup --python-exit-code 1 \
    -P kalyeah_prep_highpoly.py -- --in-file hero_bare_high.fbx --archetype agile \
    --landmarks-out stage0_landmarks.json --save stage0_highpoly_source.blend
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
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree


SPEC_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "resources", "kalyeah_spec.json")
with open(SPEC_PATH, "r", encoding="utf-8") as _f:
    _ARCH = json.load(_f)["archetypes"]
ARCHETYPE_HEIGHTS_M = {k: float(_ARCH[f"base_{k}"]["canonical_height_m"]) for k in ("kid", "agile", "heavy")}


def _import_highpoly(filepath):
    ext = os.path.splitext(filepath)[1].lower()
    abs_path = os.path.abspath(filepath)
    before = set(bpy.data.objects)
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=abs_path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=abs_path)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=abs_path)
    elif ext == ".blend":
        bpy.ops.wm.open_mainfile(filepath=abs_path)
        return [o for o in bpy.context.scene.objects if o.type == "MESH"]
    else:
        raise ValueError(f"Unsupported highpoly input format: {ext}")
    return [o for o in bpy.data.objects if o not in before and o.type == "MESH"]


def _get_world_verts_np(ob):
    mesh = ob.data
    n = len(mesh.vertices)
    if n == 0:
        return np.zeros((0, 3), dtype=np.float64)
    co = np.empty(n * 3, dtype=np.float64)
    mesh.vertices.foreach_get("co", co)
    co = co.reshape((n, 3))
    mw = np.array(ob.matrix_world, dtype=np.float64)
    return (co @ mw[:3, :3].T) + mw[:3, 3]


def _bake_transform_into_mesh(ob, mat4):
    """Apply an arbitrary 4x4 transform directly to mesh vertices and reset ob.matrix_world to Identity."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.transform(bm, matrix=mat4, verts=bm.verts)
    bm.normal_update()
    bm.to_mesh(ob.data)
    bm.free()
    ob.matrix_world = Matrix.Identity(4)
    ob.data.update()


def _weld_and_clean(ob, weld_dist=0.0005):
    """Weld glTF/scan duplicate vertices, delete loose/degenerate geometry, and fix outward normals."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    verts_before = len(bm.verts)
    if weld_dist > 0.0:
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=weld_dist)
    # Remove loose verts
    loose = [v for v in bm.verts if len(v.link_faces) == 0]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    # Remove zero-area degenerate faces
    degen = [f for f in bm.faces if f.calc_area() < 1e-10]
    if degen:
        bmesh.ops.delete(bm, geom=degen, context="FACES")
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    verts_after = len(bm.verts)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    return verts_before, verts_after


def _auto_orient_to_kalyeah(ob, auto_orient=True, rotate_z_deg=0.0, flip_forward=False):
    """Ensure upright +Z and facing -Y (shoulders along X, feet/nose protruding toward -Y)."""
    # First bake current object matrix_world into mesh vertices so we operate in clean world coords
    _bake_transform_into_mesh(ob, ob.matrix_world.copy())
    rot_applied = {"pitch_x_deg": 0.0, "yaw_z_deg": 0.0, "flipped_180": False}

    if auto_orient:
        pts = _get_world_verts_np(ob)
        if len(pts) >= 16:
            spans = pts.max(axis=0) - pts.min(axis=0)
            # 1. Upright check: if Y is significantly taller than Z (unconverted Y-up mesh), pitch +90 deg X
            if spans[1] > spans[2] * 1.25 and spans[1] > spans[0] * 1.15:
                _bake_transform_into_mesh(ob, Matrix.Rotation(math.radians(90.0), 4, "X"))
                rot_applied["pitch_x_deg"] = 90.0
                pts = _get_world_verts_np(ob)

            # 2. Align shoulder-width major horizontal axis with world X via XY PCA on upper torso (55%-82% H)
            z0, z1 = float(pts[:, 2].min()), float(pts[:, 2].max())
            h = max(1e-4, z1 - z0)
            torso = pts[(pts[:, 2] >= z0 + 0.55 * h) & (pts[:, 2] <= z0 + 0.82 * h)]
            if len(torso) >= 12:
                xy = torso[:, :2] - torso[:, :2].mean(axis=0)
                cov = (xy.T @ xy) / max(1, len(xy))
                eigvals, eigvecs = np.linalg.eigh(cov)
                # Major eigenvector corresponds to largest eigenvalue (index 1)
                major = eigvecs[:, 1]
                # Only snap yaw if clearly elongated (shoulder width > 1.12x chest depth)
                if eigvals[1] > eigvals[0] * 1.15:
                    ang = math.atan2(float(major[1]), float(major[0]))
                    # Rotate by -ang so major axis aligns with world +X
                    yaw_rad = -ang
                    # Snap to nearest 90-deg if within 6 deg for crisp ortho scans
                    nearest_90 = round(yaw_rad / (math.pi * 0.5)) * (math.pi * 0.5)
                    if abs(yaw_rad - nearest_90) < math.radians(6.0):
                        yaw_rad = nearest_90
                    if abs(yaw_rad) > math.radians(2.0):
                        _bake_transform_into_mesh(ob, Matrix.Rotation(yaw_rad, 4, "Z"))
                        rot_applied["yaw_z_deg"] += round(math.degrees(yaw_rad), 2)
                        pts = _get_world_verts_np(ob)

            # 3. Front (-Y) vs Back (+Y) voting from feet protrusion (Z: 0..8% H) & face/nose (Z: 84..95% H)
            z0, z1 = float(pts[:, 2].min()), float(pts[:, 2].max())
            h = max(1e-4, z1 - z0)
            pelvis = pts[(pts[:, 2] >= z0 + 0.42 * h) & (pts[:, 2] <= z0 + 0.58 * h)]
            pelvis_y = float(np.median(pelvis[:, 1])) if len(pelvis) > 0 else float(np.median(pts[:, 1]))

            front_score = 0.0  # Negative means front is currently facing -Y (correct); positive means +Y (flip!)
            feet = pts[pts[:, 2] <= z0 + 0.08 * h]
            if len(feet) >= 8:
                foot_y_min = float(np.percentile(feet[:, 1], 5))
                foot_y_max = float(np.percentile(feet[:, 1], 95))
                protrude_neg = pelvis_y - foot_y_min
                protrude_pos = foot_y_max - pelvis_y
                if abs(protrude_pos - protrude_neg) > 0.015 * h:
                    front_score += 1.0 if protrude_pos > protrude_neg else -1.0

            head_mid = pts[(pts[:, 2] >= z0 + 0.84 * h) & (pts[:, 2] <= z0 + 0.94 * h) & (np.abs(pts[:, 0]) <= 0.08 * h)]
            if len(head_mid) >= 8:
                head_y_med = float(np.median(head_mid[:, 1]))
                nose_neg = head_y_med - float(np.percentile(head_mid[:, 1], 2))
                nose_pos = float(np.percentile(head_mid[:, 1], 98)) - head_y_med
                if abs(nose_pos - nose_neg) > 0.008 * h:
                    front_score += 0.7 if nose_pos > nose_neg else -0.7

            if front_score > 0.4:
                _bake_transform_into_mesh(ob, Matrix.Rotation(math.pi, 4, "Z"))
                rot_applied["yaw_z_deg"] += 180.0
                rot_applied["flipped_180"] = True

    if abs(rotate_z_deg) > 1e-4:
        _bake_transform_into_mesh(ob, Matrix.Rotation(math.radians(rotate_z_deg), 4, "Z"))
        rot_applied["yaw_z_deg"] += round(rotate_z_deg, 2)

    if flip_forward:
        _bake_transform_into_mesh(ob, Matrix.Rotation(math.pi, 4, "Z"))
        rot_applied["yaw_z_deg"] += 180.0
        rot_applied["flipped_180"] = not rot_applied["flipped_180"]

    return rot_applied


def _normalize_scale_and_ground(ob, target_height_m):
    """Uniformly scale mesh to target_height_m, center on X=0/Y=0, and ground strictly at Z=0.0."""
    pts = _get_world_verts_np(ob)
    if len(pts) == 0:
        return {"orig_height_m": 0.0, "scale_factor": 1.0, "final_height_m": 0.0}

    z_min, z_max = float(pts[:, 2].min()), float(pts[:, 2].max())
    orig_h = max(1e-5, z_max - z_min)
    scale = float(target_height_m) / orig_h

    # Center X using full bbox midpoint (preserves symmetry), center Y using torso/pelvis median
    cx = 0.5 * (float(pts[:, 0].min()) + float(pts[:, 0].max()))
    pelvis = pts[(pts[:, 2] >= z_min + 0.42 * orig_h) & (pts[:, 2] <= z_min + 0.58 * orig_h)]
    cy = float(np.median(pelvis[:, 1])) if len(pelvis) > 0 else 0.5 * (float(pts[:, 1].min()) + float(pts[:, 1].max()))

    # Translate to (0,0,0) then scale uniformly
    t_mat = Matrix.Scale(scale, 4) @ Matrix.Translation(Vector((-cx, -cy, -z_min)))
    _bake_transform_into_mesh(ob, t_mat)

    pts2 = _get_world_verts_np(ob)
    return {
        "orig_height_m": round(orig_h, 4),
        "scale_factor": round(scale, 5),
        "final_height_m": round(float(pts2[:, 2].max() - pts2[:, 2].min()), 4),
        "final_min_z_m": round(float(pts2[:, 2].min()), 5),
    }


def _audit_symmetry(ob, sample_limit=2000):
    """Measure bilateral X-symmetry error using BVHTree mirror distance."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bvh = BVHTree.FromBMesh(bm)
    pos_verts = [v.co.copy() for v in bm.verts if v.co.x > 0.01]
    bm.free()

    if not pos_verts:
        return {"symmetry_median_err_mm": 0.0, "symmetry_p95_err_mm": 0.0, "symmetry_score_0_1": 1.0, "is_symmetric": True}

    step = max(1, len(pos_verts) // sample_limit)
    sampled = pos_verts[::step]
    dists_mm = []
    for p in sampled:
        mirrored = Vector((-p.x, p.y, p.z))
        loc, _, _, dist = bvh.find_nearest(mirrored)
        if loc is not None:
            dists_mm.append(float(dist) * 1000.0)

    if not dists_mm:
        return {"symmetry_median_err_mm": 0.0, "symmetry_p95_err_mm": 0.0, "symmetry_score_0_1": 1.0, "is_symmetric": True}

    arr = np.array(dists_mm, dtype=np.float64)
    med = float(np.median(arr))
    p95 = float(np.percentile(arr, 95.0))
    score = max(0.0, min(1.0, 1.0 - (p95 / 60.0)))
    return {
        "sampled_verts": len(sampled),
        "symmetry_median_err_mm": round(med, 2),
        "symmetry_p95_err_mm": round(p95, 2),
        "symmetry_score_0_1": round(score, 4),
        "is_symmetric": bool(p95 < 25.0),
    }


def _extract_landmarks_and_salvage_checks(ob):
    """Extract canonical 3D landmark anchors & Gate 1.5 salvage checks (fused legs / arm A-pose angle)."""
    pts = _get_world_verts_np(ob)
    h = float(pts[:, 2].max() - pts[:, 2].min()) if len(pts) > 0 else 1.75

    def _slice(z_lo_r, z_hi_r, x_lo=None, x_hi=None):
        mask = (pts[:, 2] >= z_lo_r * h) & (pts[:, 2] <= z_hi_r * h)
        if x_lo is not None:
            mask &= pts[:, 0] >= x_lo
        if x_hi is not None:
            mask &= pts[:, 0] <= x_hi
        return pts[mask]

    def _v3(arr, fallback):
        if len(arr) == 0:
            return [round(float(c), 4) for c in fallback]
        m = np.median(arr, axis=0)
        return [round(float(m[0]), 4), round(float(m[1]), 4), round(float(m[2]), 4)]

    # Crown & Front facial landmarks
    top_idx = int(np.argmax(pts[:, 2]))
    crown = [round(float(c), 4) for c in pts[top_idx]]
    head_front = _slice(0.84, 0.94, -0.05 * h, 0.05 * h)
    if len(head_front) > 0:
        nose_pt = head_front[int(np.argmin(head_front[:, 1]))]
        nose_tip = [round(float(c), 4) for c in nose_pt]
    else:
        nose_tip = [0.0, -0.10 * h, 0.90 * h]

    chin_s = _slice(0.81, 0.86, -0.04 * h, 0.04 * h)
    chin = [round(float(c), 4) for c in chin_s[int(np.argmin(chin_s[:, 1]))]] if len(chin_s) > 0 else [0.0, -0.08 * h, 0.84 * h]

    neck_base = _v3(_slice(0.79, 0.83, -0.06 * h, 0.06 * h), (0.0, 0.0, 0.81 * h))
    sternum_s = _slice(0.68, 0.75, -0.05 * h, 0.05 * h)
    sternum = [round(float(c), 4) for c in sternum_s[int(np.argmin(sternum_s[:, 1]))]] if len(sternum_s) > 0 else [0.0, -0.10 * h, 0.72 * h]
    navel_s = _slice(0.56, 0.62, -0.05 * h, 0.05 * h)
    navel = [round(float(c), 4) for c in navel_s[int(np.argmin(navel_s[:, 1]))]] if len(navel_s) > 0 else [0.0, -0.09 * h, 0.59 * h]
    pelvis_center = _v3(_slice(0.49, 0.55, -0.12 * h, 0.12 * h), (0.0, 0.0, 0.52 * h))
    crotch = _v3(_slice(0.45, 0.49, -0.03 * h, 0.03 * h), (0.0, 0.0, 0.47 * h))

    # Bilateral landmarks (+X = Left, -X = Right for -Y facing Kalyeah hero!)
    landmarks = {
        "crown": crown,
        "nose_tip": nose_tip,
        "chin": chin,
        "neck_base": neck_base,
        "sternum": sternum,
        "navel": navel,
        "pelvis_center": pelvis_center,
        "crotch": crotch,
    }

    arm_angles = []
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        x_lo, x_hi = (0.01 * h, 1.5 * h) if sgn > 0 else (-1.5 * h, -0.01 * h)
        # Eye
        eye_s = _slice(0.89, 0.93, *( (0.015 * h, 0.055 * h) if sgn > 0 else (-0.055 * h, -0.015 * h) ))
        landmarks[f"eye_{side}"] = [round(float(c), 4) for c in eye_s[int(np.argmin(eye_s[:, 1]))]] if len(eye_s) > 0 else [round(sgn * 0.03 * h, 4), round(-0.08 * h, 4), round(0.91 * h, 4)]

        # Shoulder, wrist (extreme lateral point in upper/mid body), elbow midpoint
        sh_s = _slice(0.76, 0.83, *( (0.08 * h, 0.24 * h) if sgn > 0 else (-0.24 * h, -0.08 * h) ))
        sh_pt = _v3(sh_s, (sgn * 0.12 * h, 0.0, 0.80 * h))
        landmarks[f"shoulder_{side}"] = sh_pt

        arm_band = _slice(0.35, 0.90, x_lo, x_hi)
        if len(arm_band) > 0:
            w_idx = int(np.argmax(arm_band[:, 0])) if sgn > 0 else int(np.argmin(arm_band[:, 0]))
            wr_pt = [round(float(c), 4) for c in arm_band[w_idx]]
        else:
            wr_pt = [round(sgn * 0.36 * h, 4), 0.0, round(0.54 * h, 4)]
        landmarks[f"wrist_{side}"] = wr_pt
        landmarks[f"elbow_{side}"] = [
            round(0.5 * (sh_pt[0] + wr_pt[0]), 4),
            round(0.5 * (sh_pt[1] + wr_pt[1]), 4),
            round(0.5 * (sh_pt[2] + wr_pt[2]), 4),
        ]
        # Arm A-pose angle below horizontal
        dx_a = abs(wr_pt[0] - sh_pt[0])
        dz_a = sh_pt[2] - wr_pt[2]
        if dx_a > 0.02:
            arm_angles.append(math.degrees(math.atan2(dz_a, dx_a)))

        # Legs & feet
        landmarks[f"hip_{side}"] = _v3(_slice(0.48, 0.54, x_lo, x_hi), (sgn * 0.06 * h, 0.0, 0.51 * h))
        landmarks[f"knee_{side}"] = _v3(_slice(0.25, 0.31, x_lo, x_hi), (sgn * 0.06 * h, 0.0, 0.28 * h))
        landmarks[f"ankle_{side}"] = _v3(_slice(0.04, 0.09, x_lo, x_hi), (sgn * 0.06 * h, 0.01 * h, 0.06 * h))
        foot_s = _slice(0.00, 0.06, x_lo, x_hi)
        if len(foot_s) > 0:
            landmarks[f"toe_{side}"] = [round(float(c), 4) for c in foot_s[int(np.argmin(foot_s[:, 1]))]]
            landmarks[f"heel_{side}"] = [round(float(c), 4) for c in foot_s[int(np.argmax(foot_s[:, 1]))]]
        else:
            landmarks[f"toe_{side}"] = [round(sgn * 0.06 * h, 4), round(-0.10 * h, 4), 0.01]
            landmarks[f"heel_{side}"] = [round(sgn * 0.06 * h, 4), round(0.05 * h, 4), 0.01]

    # Gate 1.5 salvage warnings: check fused ankles/inner thighs & extreme arm pose
    salvage_warnings = []
    ankle_mid_verts = _slice(0.05, 0.22, -0.012 * h, 0.012 * h)
    if len(ankle_mid_verts) > 10:
        salvage_warnings.append(
            f"Possible fused inner legs/ankles detected ({len(ankle_mid_verts)} verts within +/-1.2% H of X=0 below knees)."
        )
    mean_arm_drop_deg = round(float(np.mean(arm_angles)), 1) if arm_angles else 35.0
    if mean_arm_drop_deg < 10.0:
        salvage_warnings.append(f"Arms appear near T-pose ({mean_arm_drop_deg} deg drop vs 35 deg Kalyeah A-pose).")
    elif mean_arm_drop_deg > 65.0:
        salvage_warnings.append(
            f"Arms hang close to sides ({mean_arm_drop_deg} deg drop) — inspect underarms/hands for fusion before wrapping!"
        )

    return landmarks, {
        "estimated_arm_drop_deg": mean_arm_drop_deg,
        "salvage_warnings": salvage_warnings,
    }


def run(
    in_file="",
    objects=None,
    archetype="agile",
    target_height_m=None,
    weld_dist=0.0005,
    auto_orient=True,
    rotate_z_deg=0.0,
    flip_forward=False,
    join_parts=True,
    output_name="HP_Hero_Normalized",
    landmarks_out="",
    save_blend="",
):
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    if in_file:
        # Clear default startup primitives when importing fresh
        for o in list(bpy.data.objects):
            if o.name in {"Cube", "Light", "Camera"}:
                bpy.data.objects.remove(o, do_unlink=True)
        targets = _import_highpoly(in_file)
    elif objects:
        targets = [bpy.data.objects[n] for n in objects if n in bpy.data.objects and bpy.data.objects[n].type == "MESH"]
    else:
        targets = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.visible_get()]

    if not targets:
        return {"ok": False, "error": "No high-poly MESH objects found to prepare."}

    # Join multi-part sculpt meshes into one clean high-poly surface if requested
    if join_parts and len(targets) > 1:
        for o in bpy.context.scene.objects:
            o.select_set(False)
        for t in targets:
            t.select_set(True)
        bpy.context.view_layer.objects.active = targets[0]
        bpy.ops.object.join()
        ob = bpy.context.view_layer.objects.active
    else:
        ob = targets[0]

    ob.name = output_name
    height_m = float(target_height_m) if target_height_m is not None else ARCHETYPE_HEIGHTS_M.get(archetype, 1.75)

    # 1. Weld glTF doubles & clean topology
    v_before, v_after = _weld_and_clean(ob, weld_dist=weld_dist)
    # 2. Auto-orient facing -Y, upright +Z
    orient_info = _auto_orient_to_kalyeah(ob, auto_orient=auto_orient, rotate_z_deg=rotate_z_deg, flip_forward=flip_forward)
    # 3. Scale to archetype target height & ground strictly on Z=0
    scale_info = _normalize_scale_and_ground(ob, target_height_m=height_m)
    # 4. Symmetry & Gate 1.5 landmark anchor extraction
    sym_info = _audit_symmetry(ob)
    landmarks, salvage_info = _extract_landmarks_and_salvage_checks(ob)

    landmarks_payload = {
        "schema_version": "4.0.0",
        "source_mesh": ob.name,
        "archetype": archetype,
        "target_height_m": height_m,
        "forward_axis": "-Y",
        "up_axis": "+Z",
        "ground_z": 0.0,
        "symmetry": sym_info,
        "salvage": salvage_info,
        "landmarks": landmarks,
    }

    lm_path = ""
    if landmarks_out:
        lm_path = os.path.abspath(landmarks_out)
        os.makedirs(os.path.dirname(lm_path), exist_ok=True)
        with open(lm_path, "w", encoding="utf-8") as lf:
            json.dump(landmarks_payload, lf, indent=2)

    if save_blend:
        abs_save = os.path.abspath(save_blend)
        os.makedirs(os.path.dirname(abs_save), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=abs_save)

    return {
        "ok": True,
        "object": ob.name,
        "archetype": archetype,
        "target_height_m": height_m,
        "verts_before_weld": v_before,
        "verts_after_weld": v_after,
        "doubles_welded": max(0, v_before - v_after),
        "orientation": orient_info,
        "normalization": scale_info,
        "symmetry": sym_info,
        "salvage": salvage_info,
        "landmark_count": len(landmarks),
        "landmarks_out": lm_path,
        "save_blend": os.path.abspath(save_blend) if save_blend else "",
    }


def _parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Kalyeah Gate 1.5 high-poly sculpt intake preprocessor")
    p.add_argument("--in-file", default="")
    p.add_argument("--objects", nargs="*", default=None)
    p.add_argument("--archetype", choices=["kid", "agile", "heavy", "custom"], default="agile")
    p.add_argument("--target-height", type=float, default=None)
    p.add_argument("--weld-dist", type=float, default=0.0005)
    p.add_argument("--no-auto-orient", action="store_true")
    p.add_argument("--rotate-z", type=float, default=0.0)
    p.add_argument("--flip-forward", action="store_true")
    p.add_argument("--no-join", action="store_true")
    p.add_argument("--output-name", default="HP_Hero_Normalized")
    p.add_argument("--landmarks-out", default="")
    p.add_argument("--save", default="")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    res = run(
        in_file=args.in_file,
        objects=args.objects,
        archetype=args.archetype,
        target_height_m=args.target_height,
        weld_dist=args.weld_dist,
        auto_orient=not args.no_auto_orient,
        rotate_z_deg=args.rotate_z,
        flip_forward=args.flip_forward,
        join_parts=not args.no_join,
        output_name=args.output_name,
        landmarks_out=args.landmarks_out,
        save_blend=args.save,
    )
    print("@@JSON@@" + json.dumps(res))
    if not res.get("ok"):
        sys.exit(1)
