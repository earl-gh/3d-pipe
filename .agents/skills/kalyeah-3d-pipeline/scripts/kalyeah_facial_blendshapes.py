"""Kalyeah Facial Blendshape Transfer, L/R Splitting & Cornea Clearance QA (Blender 5.2.2 LTS, v4.0.0).

Zero external pip dependencies (pure bpy + bmesh + mathutils + numpy).
Implements Kalyeah v4.0 facial rig production automation:
  1. Jacobian-Aware Facial Morph Transfer (--transfer-from SRC --target DST):
     Computes per-vertex 1-ring affine deformation gradient J_i (with SVD singular-value
     clamping) between source Basis and target Basis so transferred expressions scale and
     rotate naturally with hero head proportions (NOT rigid raw Euclidean deltas!).
     Also supports cross-topology transfer via BVH nearest surface point + tangent-frame mapping.
  2. Symmetric-to-L/R Vertex-Mask Splitting (--split-lr):
     Splits symmetric morphs (e.g. Mouth_Smile -> Mouth_Smile_L / Mouth_Smile_R) across
     the X=0 midline using a C1 smoothstep feather so mask_L + mask_R == 1.0 identically
     (zero midline crease, exact additive reconstruction!).
  3. Progressive Blink_Half -> Blink_Full Eyeball/Cornea Penetration Clearance Checker
     (--check-blink, optional --fix-cornea-clip):
     Compares linear Blink_Full vs. progressive 2-stage Blink_Half -> Blink_Full across
     t in [0..1] against eyeball meshes/spheres, reports min_clearance_mm, and optionally
     pushes penetrating eyelid vertices radially outward to guarantee >= 0.5 mm clearance!

Usage (Headless):
  blender -b hero.blend --factory-startup --python-exit-code 1 \
    -P kalyeah_facial_blendshapes.py -- --target SK_Hero_Body \
    --split-lr --check-blink --fix-cornea-clip --out-json ./qa/facial_report.json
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
from mathutils import Vector
from mathutils.bvhtree import BVHTree

DEFAULT_SYMMETRIC_SPLIT_KEYS = (
    "Blink_Half",
    "Blink_Full",
    "Brow_Up",
    "Brow_Angry",
    "Mouth_Smile",
    "Mouth_Smirk",
    "Eye_Squint",
    "Cheek_Puff",
    "Smile",
)


def _mesh_coords_and_normals(mesh):
    n = len(mesh.vertices)
    coords = np.empty(n * 3, dtype=np.float64)
    normals = np.empty(n * 3, dtype=np.float64)
    mesh.vertices.foreach_get("co", coords)
    mesh.vertices.foreach_get("normal", normals)
    return coords.reshape(n, 3), normals.reshape(n, 3)


def _vertex_adjacency(mesh):
    adj = [[] for _ in range(len(mesh.vertices))]
    for e in mesh.edges:
        a, b = e.vertices[0], e.vertices[1]
        adj[a].append(b)
        adj[b].append(a)
    return adj


def _compute_per_vertex_jacobians(src_mesh, dst_mesh, sv_min=0.45, sv_max=2.25, reg=1e-6):
    """Estimate per-vertex 3x3 local deformation gradient J_i from 1-ring edge vectors + normal."""
    src_co, src_no = _mesh_coords_and_normals(src_mesh)
    dst_co, dst_no = _mesh_coords_and_normals(dst_mesh)
    adj = _vertex_adjacency(src_mesh)
    n = len(src_co)
    jacs = np.broadcast_to(np.eye(3, dtype=np.float64), (n, 3, 3)).copy()

    eye3 = np.eye(3, dtype=np.float64)
    for i in range(n):
        nbrs = adj[i]
        if len(nbrs) < 2:
            continue
        ds = src_co[nbrs] - src_co[i]
        dd = dst_co[nbrs] - dst_co[i]
        mean_s = float(np.mean(np.linalg.norm(ds, axis=1)))
        mean_d = float(np.mean(np.linalg.norm(dd, axis=1)))
        if mean_s < 1e-8 or mean_d < 1e-8:
            continue
        # Append scaled surface normal vector to ensure full 3D rank even on planar patches
        ds_aug = np.vstack([ds, src_no[i : i + 1] * mean_s])
        dd_aug = np.vstack([dd, dst_no[i : i + 1] * mean_d])
        lhs = ds_aug.T @ ds_aug + (reg * mean_s * mean_s) * eye3
        rhs = ds_aug.T @ dd_aug
        try:
            J_T = np.linalg.solve(lhs, rhs)
            J = J_T.T
            U, s, Vt = np.linalg.svd(J)
            s_clamped = np.clip(s, sv_min, sv_max)
            J = (U * s_clamped[None, :]) @ Vt
            jacs[i] = J
        except np.linalg.LinAlgError:
            jacs[i] = eye3 * np.clip(mean_d / mean_s, sv_min, sv_max)
    return jacs


def _local_tri_frame(p0, p1, p2):
    e1 = p1 - p0
    e2 = p2 - p0
    l1 = e1.length
    if l1 < 1e-8:
        return np.eye(3, dtype=np.float64), 1.0
    t = e1 / l1
    n = e1.cross(e2)
    nl = n.length
    if nl < 1e-10:
        return np.eye(3, dtype=np.float64), l1
    n /= nl
    b = n.cross(t)
    scale = math.sqrt(max(1e-10, 0.5 * nl))
    return np.column_stack([np.array(t), np.array(b), np.array(n)]), scale


def transfer_morphs_jacobian(src_ob, dst_ob, key_names=None, overwrite=True):
    """Transfer shape keys from src_ob to dst_ob using local 3x3 Jacobian transformation."""
    src_sk = src_ob.data.shape_keys
    if not src_sk or len(src_sk.key_blocks) <= 1:
        return {"transferred": [], "skipped": [], "mode": "none", "warning": f"Source '{src_ob.name}' has no shape keys."}

    if not dst_ob.data.shape_keys:
        dst_ob.shape_key_add(name="Basis", from_mix=False)
    dst_sk = dst_ob.data.shape_keys

    src_basis = np.empty(len(src_ob.data.vertices) * 3, dtype=np.float64)
    src_sk.key_blocks[0].data.foreach_get("co", src_basis)
    src_basis = src_basis.reshape(-1, 3)

    dst_basis = np.empty(len(dst_ob.data.vertices) * 3, dtype=np.float64)
    dst_sk.key_blocks[0].data.foreach_get("co", dst_basis)
    dst_basis = dst_basis.reshape(-1, 3)

    same_topo = (len(src_ob.data.vertices) == len(dst_ob.data.vertices)) and (len(src_ob.data.edges) == len(dst_ob.data.edges))

    if same_topo:
        mode = "same_topology_1ring_jacobian"
        jacs = _compute_per_vertex_jacobians(src_ob.data, dst_ob.data)
    else:
        mode = "cross_topology_bvh_frame_jacobian"
        # Build triangulated BVH on source in world space
        bm_s = bmesh.new()
        bm_s.from_mesh(src_ob.data)
        bmesh.ops.triangulate(bm_s, faces=bm_s.faces)
        bm_s.verts.ensure_lookup_table()
        bm_s.faces.ensure_lookup_table()
        bvh = BVHTree.FromBMesh(bm_s)

        src_tris = []
        for f in bm_s.faces:
            vs = [v.index for v in f.verts]
            src_tris.append(vs)
        mw_s_inv = src_ob.matrix_world.inverted()
        mw_d = dst_ob.matrix_world

        # Precompute correspondence (tri vertex indices, barycentric weights, frame scale)
        corr = []
        dst_no = np.empty(len(dst_ob.data.vertices) * 3, dtype=np.float64)
        dst_ob.data.vertices.foreach_get("normal", dst_no)
        dst_no = dst_no.reshape(-1, 3)

        for vi, dco in enumerate(dst_basis):
            p_src_local = mw_s_inv @ (mw_d @ Vector(dco))
            loc, nrm, face_idx, _ = bvh.find_nearest(p_src_local)
            if face_idx is None:
                corr.append(((0, 0, 0), (1.0, 0.0, 0.0), np.eye(3, dtype=np.float64)))
                continue
            i0, i1, i2 = src_tris[face_idx]
            p0, p1, p2 = Vector(src_basis[i0]), Vector(src_basis[i1]), Vector(src_basis[i2])
            # Barycentric coordinates on triangle
            v0, v1, v2 = p1 - p0, p2 - p0, loc - p0
            d00, d01, d11 = v0.dot(v0), v0.dot(v1), v1.dot(v1)
            d20, d21 = v2.dot(v0), v2.dot(v1)
            denom = d00 * d11 - d01 * d01
            if abs(denom) > 1e-10:
                bw1 = (d11 * d20 - d01 * d21) / denom
                bw2 = (d00 * d21 - d01 * d20) / denom
                bw0 = 1.0 - bw1 - bw2
            else:
                bw0, bw1, bw2 = 1.0, 0.0, 0.0
            # Approximate rotation from source face normal to destination vertex normal
            f_src, _ = _local_tri_frame(p0, p1, p2)
            dn = Vector(dst_no[vi])
            if dn.length > 1e-6:
                dn.normalize()
                q_rot = Vector(f_src[:, 2]).rotation_difference(dn)
                R = np.array(q_rot.to_matrix(), dtype=np.float64)
            else:
                R = np.eye(3, dtype=np.float64)
            corr.append(((i0, i1, i2), (bw0, bw1, bw2), R))
        bm_s.free()

    transferred = []
    skipped = []
    for kb in src_sk.key_blocks[1:]:
        if key_names and kb.name not in key_names:
            continue
        if kb.name in dst_sk.key_blocks:
            if not overwrite:
                skipped.append(kb.name)
                continue
            dst_kb = dst_sk.key_blocks[kb.name]
        else:
            dst_kb = dst_ob.shape_key_add(name=kb.name, from_mix=False)

        src_pos = np.empty(len(src_ob.data.vertices) * 3, dtype=np.float64)
        kb.data.foreach_get("co", src_pos)
        src_delta = src_pos.reshape(-1, 3) - src_basis

        if same_topo:
            dst_delta = np.einsum("nij,nj->ni", jacs, src_delta)
        else:
            dst_delta = np.zeros_like(dst_basis)
            for vi, ((i0, i1, i2), (w0, w1, w2), R) in enumerate(corr):
                d_interp = w0 * src_delta[i0] + w1 * src_delta[i1] + w2 * src_delta[i2]
                dst_delta[vi] = R @ d_interp

        new_pos = (dst_basis + dst_delta).astype(np.float32)
        dst_kb.data.foreach_set("co", new_pos.ravel())
        dst_kb.slider_min = kb.slider_min
        dst_kb.slider_max = kb.slider_max
        transferred.append(kb.name)

    dst_ob.data.update()
    return {"mode": mode, "transferred": transferred, "skipped": skipped}


def split_symmetric_keys_lr(mesh_ob, key_names=None, feather_m=0.012, invert_lr=False, remove_source=False):
    """Split symmetric morphs into _L / _R pairs via C1 smoothstep mask across X=0 midline."""
    sk = mesh_ob.data.shape_keys
    if not sk or len(sk.key_blocks) <= 1:
        return {"split_pairs": [], "error": f"Object '{mesh_ob.name}' has no shape keys to split."}

    n = len(mesh_ob.data.vertices)
    basis = np.empty(n * 3, dtype=np.float64)
    sk.key_blocks[0].data.foreach_get("co", basis)
    basis = basis.reshape(n, 3)

    # Blender canonical convention facing -Y: +X is character Left (_L), -X is character Right (_R)
    xs = -basis[:, 0] if invert_lr else basis[:, 0]
    f_w = max(1e-5, float(feather_m))
    t = np.clip((xs + f_w) / (2.0 * f_w), 0.0, 1.0)
    mask_l = t * t * (3.0 - 2.0 * t)
    mask_r = 1.0 - mask_l  # Guarantees mask_l + mask_r == 1.0 everywhere!

    candidates = []
    if key_names:
        candidates = [k for k in key_names if k in sk.key_blocks and k != sk.key_blocks[0].name]
    else:
        for kb in sk.key_blocks[1:]:
            if kb.name.endswith("_L") or kb.name.endswith("_R"):
                continue
            if any(kb.name == d or kb.name.startswith(d) for d in DEFAULT_SYMMETRIC_SPLIT_KEYS):
                candidates.append(kb.name)

    split_pairs = []
    for kname in candidates:
        kb = sk.key_blocks[kname]
        pos = np.empty(n * 3, dtype=np.float64)
        kb.data.foreach_get("co", pos)
        delta = pos.reshape(n, 3) - basis

        name_l = f"{kname}_L"
        name_r = f"{kname}_R"
        kb_l = sk.key_blocks.get(name_l) or mesh_ob.shape_key_add(name=name_l, from_mix=False)
        kb_r = sk.key_blocks.get(name_r) or mesh_ob.shape_key_add(name=name_r, from_mix=False)

        pos_l = (basis + delta * mask_l[:, None]).astype(np.float32)
        pos_r = (basis + delta * mask_r[:, None]).astype(np.float32)
        kb_l.data.foreach_set("co", pos_l.ravel())
        kb_r.data.foreach_set("co", pos_r.ravel())

        # Verify exact additive reconstruction: (pos_l - basis) + (pos_r - basis) == delta
        recon_err = float(np.max(np.abs((pos_l - basis) + (pos_r - basis) - delta)))
        split_pairs.append({
            "source": kname,
            "left": name_l,
            "right": name_r,
            "max_reconstruction_err_m": round(recon_err, 7),
        })
        if remove_source:
            mesh_ob.shape_key_remove(kb)

    mesh_ob.data.update()
    return {"feather_m": f_w, "split_pairs": split_pairs, "count": len(split_pairs)}


def _detect_eyeball_spheres(mesh_ob, eye_objects=None, eye_radius_fallback=0.0125):
    """Detect eyeball spheres (center_local, radius) from explicit meshes, vertex group, or eye_L/R bones."""
    spheres = []
    mw_inv = mesh_ob.matrix_world.inverted()

    if eye_objects:
        for ename in eye_objects:
            eo = bpy.data.objects.get(ename)
            if eo and eo.type == "MESH" and len(eo.data.vertices) > 0:
                pts = np.array([mw_inv @ (eo.matrix_world @ v.co) for v in eo.data.vertices], dtype=np.float64)
                c = pts.mean(axis=0)
                r = float(np.percentile(np.linalg.norm(pts - c[None, :], axis=1), 98.0))
                spheres.append({"name": eo.name, "center": c, "radius": r})
        if spheres:
            return spheres

    # Auto-detect eyeball meshes in scene
    for eo in bpy.context.scene.objects:
        if eo != mesh_ob and eo.type == "MESH" and any(k in eo.name.lower() for k in ("eyeball", "eye_l", "eye_r", "cornea")):
            pts = np.array([mw_inv @ (eo.matrix_world @ v.co) for v in eo.data.vertices], dtype=np.float64)
            if len(pts) > 0:
                c = pts.mean(axis=0)
                r = float(np.percentile(np.linalg.norm(pts - c[None, :], axis=1), 98.0))
                spheres.append({"name": eo.name, "center": c, "radius": r})
    if spheres:
        return spheres

    # Auto-detect from Armature eye_L / eye_R bones
    arm = next((m.object for m in mesh_ob.modifiers if m.type == "ARMATURE" and m.object), None)
    if arm is None:
        arm = next((o for o in bpy.context.scene.objects if o.type == "ARMATURE"), None)
    if arm is not None:
        for b in arm.data.bones:
            bl = b.name.lower()
            if bl in ("eye_l", "eye_r", "def_eye_l", "def_eye_r"):
                c_w = arm.matrix_world @ b.head_local
                c_l = np.array(mw_inv @ c_w, dtype=np.float64)
                r = max(0.008, min(0.025, float(b.length) * 0.55 if b.length > 0.005 else eye_radius_fallback))
                spheres.append({"name": b.name, "center": c_l, "radius": r})
    return spheres


def check_progressive_blink_clearance(
    mesh_ob,
    eye_objects=None,
    min_clearance_mm=0.5,
    steps=11,
    fix_cornea_clip=False,
    half_key="Blink_Half",
    full_key="Blink_Full",
):
    """Evaluate linear vs progressive Blink_Half -> Blink_Full eyelid clearance over eyeball spheres."""
    sk = mesh_ob.data.shape_keys
    if not sk:
        return {"pass": False, "error": f"Object '{mesh_ob.name}' has no shape keys."}

    kb_basis = sk.key_blocks[0]
    kb_half = sk.key_blocks.get(half_key)
    kb_full = sk.key_blocks.get(full_key)
    if kb_full is None:
        return {"pass": False, "error": f"Missing required blink shape key '{full_key}' on '{mesh_ob.name}'."}

    spheres = _detect_eyeball_spheres(mesh_ob, eye_objects=eye_objects)
    if not spheres:
        return {"pass": False, "error": "No eyeball meshes or eye_L/eye_R bones found for cornea clearance check."}

    n = len(mesh_ob.data.vertices)
    basis = np.empty(n * 3, dtype=np.float64)
    kb_basis.data.foreach_get("co", basis)
    basis = basis.reshape(n, 3)

    d_full = np.empty(n * 3, dtype=np.float64)
    kb_full.data.foreach_get("co", d_full)
    d_full = d_full.reshape(n, 3) - basis

    if kb_half is not None:
        d_half = np.empty(n * 3, dtype=np.float64)
        kb_half.data.foreach_get("co", d_half)
        d_half = d_half.reshape(n, 3) - basis
    else:
        d_half = 0.5 * d_full

    # Identify eyelid vertices moved by blink (exclude vertices belonging to an 'eyeballs' group)
    eyeball_vg = mesh_ob.vertex_groups.get("eyeballs")
    eyeball_vids = set()
    if eyeball_vg is not None:
        for v in mesh_ob.data.vertices:
            if any(g.group == eyeball_vg.index and g.weight > 0.5 for g in v.groups):
                eyeball_vids.add(v.index)

    moved_mag = np.maximum(np.linalg.norm(d_full, axis=1), np.linalg.norm(d_half, axis=1))
    lid_mask = moved_mag > 1e-4
    for vid in eyeball_vids:
        lid_mask[vid] = False
    lid_indices = np.where(lid_mask)[0]

    if lid_indices.size == 0:
        return {"pass": False, "error": f"Shape key '{full_key}' moves 0 eyelid vertices."}

    min_clr_m = float(min_clearance_mm) / 1000.0

    def _eval_path(use_progressive):
        worst_clr = float("inf")
        worst_t = 0.0
        pen_verts = set()
        for s_idx in range(steps):
            t = float(s_idx) / float(max(1, steps - 1))
            if use_progressive and kb_half is not None:
                # 2-stage progressive arc: 0->0.5 ramps Blink_Half (0->1), 0.5->1.0 hands off to Blink_Full
                w_h = 2.0 * t if t <= 0.5 else 2.0 * (1.0 - t)
                w_f = 0.0 if t <= 0.5 else 2.0 * (t - 0.5)
                pos = basis[lid_indices] + w_h * d_half[lid_indices] + w_f * d_full[lid_indices]
            else:
                pos = basis[lid_indices] + t * d_full[lid_indices]

            for sp in spheres:
                c = sp["center"]
                r = sp["radius"]
                dists = np.linalg.norm(pos - c[None, :], axis=1) - r
                # Only judge vertices near this specific eye (within 2.5x radius)
                near = dists < (1.5 * r)
                if not np.any(near):
                    continue
                local_min = float(dists[near].min())
                if local_min < worst_clr:
                    worst_clr = local_min
                    worst_t = t
                bad = lid_indices[near & (dists < min_clr_m)]
                pen_verts.update(int(v) for v in bad)
        return worst_clr, worst_t, len(pen_verts)

    lin_min, lin_t, lin_pen = _eval_path(use_progressive=False)
    prog_min, prog_t, prog_pen = _eval_path(use_progressive=True)
    fixed_verts = 0

    if fix_cornea_clip and prog_min < min_clr_m:
        # Push eyelid vertices in Blink_Half and Blink_Full radially outside eye_radius + min_clr_m
        target_keys = [kb_full] + ([kb_half] if kb_half is not None else [])
        for kb in target_keys:
            arr = np.empty(n * 3, dtype=np.float64)
            kb.data.foreach_get("co", arr)
            arr = arr.reshape(n, 3)
            for vi in lid_indices:
                p = arr[vi]
                for sp in spheres:
                    vec = p - sp["center"]
                    dist = float(np.linalg.norm(vec))
                    req = sp["radius"] + min_clr_m + 0.0002
                    if dist < req and dist > 1e-8:
                        arr[vi] = sp["center"] + (vec / dist) * req
                        fixed_verts += 1
            kb.data.foreach_set("co", arr.astype(np.float32).ravel())

        # Recompute deltas & re-evaluate progressive path (including mid-curve sag)
        d_full = np.empty(n * 3, dtype=np.float64)
        kb_full.data.foreach_get("co", d_full)
        d_full = d_full.reshape(n, 3) - basis
        if kb_half is not None:
            d_half = np.empty(n * 3, dtype=np.float64)
            kb_half.data.foreach_get("co", d_half)
            d_half = d_half.reshape(n, 3) - basis
            # Also guarantee midpoint chord doesn't clip by inflating Blink_Half slightly if needed
            arr_h = basis + d_half
            for vi in lid_indices:
                for sp in spheres:
                    c, r = sp["center"], sp["radius"]
                    for frac in (0.25, 0.5, 0.75):
                        w_h = 2.0 * frac if frac <= 0.5 else 2.0 * (1.0 - frac)
                        w_f = 0.0 if frac <= 0.5 else 2.0 * (frac - 0.5)
                        pm = basis[vi] + w_h * (arr_h[vi] - basis[vi]) + w_f * d_full[vi]
                        vec = pm - c
                        dist = float(np.linalg.norm(vec))
                        req = r + min_clr_m + 0.0002
                        if dist < req and dist > 1e-8 and w_h > 0.1:
                            push = (vec / dist) * ((req - dist) / w_h)
                            arr_h[vi] += push
                            fixed_verts += 1
            kb_half.data.foreach_set("co", arr_h.astype(np.float32).ravel())
            d_half = arr_h - basis
        mesh_ob.data.update()
        prog_min, prog_t, prog_pen = _eval_path(use_progressive=True)

    return {
        "eyeball_spheres_checked": [{"name": s["name"], "radius_mm": round(s["radius"] * 1000.0, 2)} for s in spheres],
        "eyelid_vertices_evaluated": int(lid_indices.size),
        "has_blink_half": kb_half is not None,
        "min_required_clearance_mm": round(min_clearance_mm, 3),
        "linear_blink_min_clearance_mm": round(lin_min * 1000.0, 3),
        "linear_blink_worst_t": round(lin_t, 2),
        "linear_blink_penetrating_verts": int(lin_pen),
        "progressive_blink_min_clearance_mm": round(prog_min * 1000.0, 3),
        "progressive_blink_worst_t": round(prog_t, 2),
        "progressive_blink_penetrating_verts": int(prog_pen),
        "cornea_clip_fixed_adjustments": int(fixed_verts),
        "pass": bool(prog_min >= min_clr_m and prog_pen == 0),
    }


def run(
    target_name="",
    transfer_from="",
    split_lr=False,
    keys=None,
    feather_m=0.012,
    invert_lr=False,
    check_blink=False,
    eye_objects=None,
    min_clearance_mm=0.5,
    fix_cornea_clip=False,
    save_blend="",
    out_json="",
):
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    target_ob = (
        bpy.data.objects.get(target_name)
        if target_name
        else next((o for o in bpy.context.scene.objects if o.type == "MESH" and o.data.shape_keys), None)
    )
    if target_ob is None and target_name:
        return {"pass": False, "error": f"Target mesh '{target_name}' not found."}
    if target_ob is None:
        target_ob = next((o for o in bpy.context.scene.objects if o.type == "MESH"), None)
    if target_ob is None:
        return {"pass": False, "error": "No MESH object found in scene."}

    report = {
        "schema_version": "4.0.0",
        "tool": "kalyeah_facial_blendshapes",
        "target": target_ob.name,
        "pass": True,
    }

    if transfer_from:
        src_ob = bpy.data.objects.get(transfer_from)
        if src_ob is None:
            return {"pass": False, "error": f"Source mesh '{transfer_from}' not found."}
        report["jacobian_transfer"] = transfer_morphs_jacobian(src_ob, target_ob, key_names=keys)

    if split_lr:
        report["lr_split"] = split_symmetric_keys_lr(
            target_ob, key_names=keys, feather_m=feather_m, invert_lr=invert_lr
        )

    if check_blink:
        keys = target_ob.data.shape_keys.key_blocks if target_ob.data.shape_keys else {}
        # The spec (facial_rig_contract) names blinks per side: Blink_Half_L/R, Blink_Full_L/R.
        sides = [s for s in ("L", "R") if f"Blink_Full_{s}" in keys] if "Blink_Full" not in keys else []
        if sides:
            per_side = {
                s: check_progressive_blink_clearance(
                    target_ob,
                    eye_objects=eye_objects,
                    min_clearance_mm=min_clearance_mm,
                    fix_cornea_clip=fix_cornea_clip,
                    half_key=f"Blink_Half_{s}",
                    full_key=f"Blink_Full_{s}",
                )
                for s in sides
            }
            blink_res = {"pass": all(r.get("pass", False) for r in per_side.values()), "per_side": per_side}
        else:
            blink_res = check_progressive_blink_clearance(
                target_ob,
                eye_objects=eye_objects,
                min_clearance_mm=min_clearance_mm,
                fix_cornea_clip=fix_cornea_clip,
            )
        report["cornea_clearance"] = blink_res
        if not blink_res.get("pass", False):
            report["pass"] = False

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
    p = argparse.ArgumentParser(description="Kalyeah v4.0 Facial Blendshape Transfer, L/R Split & Cornea Clearance QA")
    p.add_argument("--target", default="")
    p.add_argument("--transfer-from", default="")
    p.add_argument("--split-lr", action="store_true")
    p.add_argument("--keys", nargs="*", default=None)
    p.add_argument("--feather-m", type=float, default=0.012)
    p.add_argument("--invert-lr", action="store_true")
    p.add_argument("--check-blink", action="store_true")
    p.add_argument("--eye-objects", nargs="*", default=None)
    p.add_argument("--min-clearance-mm", type=float, default=0.5)
    p.add_argument("--fix-cornea-clip", action="store_true")
    p.add_argument("--save", default="")
    p.add_argument("--out-json", default="")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    res = run(
        target_name=args.target,
        transfer_from=args.transfer_from,
        split_lr=args.split_lr,
        keys=args.keys,
        feather_m=args.feather_m,
        invert_lr=args.invert_lr,
        check_blink=args.check_blink,
        eye_objects=args.eye_objects,
        min_clearance_mm=args.min_clearance_mm,
        fix_cornea_clip=args.fix_cornea_clip,
        save_blend=args.save,
        out_json=args.out_json,
    )
    print(json.dumps(res, indent=2))
    if not res.get("pass", False):
        sys.exit(1)
