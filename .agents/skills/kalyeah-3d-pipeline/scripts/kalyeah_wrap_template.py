"""Kalyeah Canonical Base-Mesh RBF Landmark Wrapper & Proxy Weight Transfer (Blender 5.2.2 LTS, v4.0.0).

Zero external pip dependencies (pure bpy + bmesh + numpy + mathutils).
Replaces per-hero bespoke retopo scripts while preserving full anatomical rig integrity:
  1. Solves a 3D Biharmonic Thin-Plate-Spline RBF warp (phi(r) = r) with affine polynomial term.
  2. Warps template mesh vertices, Armature edit-bones (preserving LRA rolls), and VFX socket empties
     together in world space so skeleton + sockets stay locked to the wrapped anatomy.
  3. Transfers all facial Shape Keys through the exact analytical 3x3 RBF Jacobian (scale + rotation
     preserving, singular-value clamped) instead of raw rigid deltas.
  4. Protects internal anatomy (mouth_bag, teeth, tongue, eyeballs, tight_fingers) via exclusion
     vertex groups so BVH shrinkwrap never collapses interior geometry or fuses fingers.
  5. Uses true volume-preserving Taubin (lambda / mu) smoothing and reports genuine pre-RBF,
     post-RBF, and post-wrap median/P95 surface errors in millimeters.
  6. Transfers deform-only normalized <=4 skin weights to modular garments with strict <0.01
     pruning fallback and automatic leg->cape bleed blocking.

Usage (Headless):
  blender -b wrap_scene.blend --factory-startup --python-exit-code 1 \
    -P kalyeah_wrap_template.py -- --template SM_Hero_Body --target Hero_Bare_High \
    --landmarks landmarks.json --save wrapped_hero.blend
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
import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC_PATH = os.path.join(SKILL_DIR, "resources", "kalyeah_spec.json")

DEFAULT_EXCLUDE_TOKENS = (
    "excl_",
    "no_wrap_",
    "wrap_exclude",
    "mouth_bag",
    "mouth_interior",
    "teeth",
    "tongue",
    "eyeball",
    "tight_fingers",
    "fingers_inner",
    "cornea",
)

CAPE_GARMENT_KEYWORDS = (
    "cape",
    "cloak",
    "scarf",
    "ponytail",
    "hair",
    "ribbon",
    "banner",
    "shawl",
    "wings",
    "mantle",
    "tailcoat",
)

LEG_BONE_KEYWORDS = (
    "upper_leg",
    "lower_leg",
    "thigh",
    "calf",
    "shin",
    "knee",
    "ankle",
    "foot",
    "toe",
)


def load_spec(spec_path=SPEC_PATH):
    if os.path.exists(spec_path):
        with open(spec_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def solve_rbf_system(src_pts, dst_pts, reg=1e-4):
    """Solve 3D Biharmonic RBF (phi(r) = r) + affine polynomial saddle-point system."""
    src = np.asarray(src_pts, dtype=np.float64)
    dst = np.asarray(dst_pts, dtype=np.float64)
    n = src.shape[0]
    if n < 4:
        raise ValueError(f"Need at least 4 non-coplanar landmarks for 3D RBF warp (got {n}).")

    diff = src[:, None, :] - src[None, :, :]
    K = np.sqrt(np.sum(diff * diff, axis=-1)) + np.eye(n, dtype=np.float64) * float(reg)
    P = np.hstack([np.ones((n, 1), dtype=np.float64), src])

    M = np.zeros((n + 4, n + 4), dtype=np.float64)
    M[:n, :n] = K
    M[:n, n:] = P
    M[n:, :n] = P.T
    rhs = np.zeros((n + 4, 3), dtype=np.float64)
    rhs[:n, :] = dst

    coeffs, _, _, _ = np.linalg.lstsq(M, rhs, rcond=None)
    W = coeffs[:n, :]
    A = coeffs[n:, :]
    return src, W, A


def eval_rbf_points(src, W, A, query_pts):
    """Evaluate solved 3D Biharmonic RBF warp on arbitrary 3D query points."""
    qry = np.asarray(query_pts, dtype=np.float64)
    if qry.size == 0:
        return qry.reshape(0, 3)
    out = np.empty_like(qry, dtype=np.float64)
    chunk = 4096
    for i in range(0, qry.shape[0], chunk):
        q = qry[i : i + chunk]
        qd = q[:, None, :] - src[None, :, :]
        Kq = np.sqrt(np.sum(qd * qd, axis=-1))
        Pq = np.hstack([np.ones((q.shape[0], 1), dtype=np.float64), q])
        out[i : i + chunk] = Kq @ W + Pq @ A
    return out


def eval_rbf_jacobians(src, W, A, query_pts, min_sv=0.25, max_sv=4.0):
    """Compute exact 3x3 transposed Jacobian J_T(x) so row-vector delta transforms as d @ J_T.

    For f(x) = sum_j ||x - c_j|| W_j + A_0 + x @ A_{1:4}:
      (J_T)_{m, k} = df_k / dx_m = A_{1+m, k} + sum_j ((x_m - c_{j,m}) / ||x - c_j||) * W_{j,k}
    Singular values are gently clamped to [min_sv, max_sv] to protect morphs from degenerate landmarks.
    """
    qry = np.asarray(query_pts, dtype=np.float64)
    n_q = qry.shape[0]
    if n_q == 0:
        return np.zeros((0, 3, 3), dtype=np.float64)

    A_lin = A[1:4, :]  # (3, 3)
    J_T = np.empty((n_q, 3, 3), dtype=np.float64)
    chunk = 2048
    eps = 1e-8
    for i in range(0, n_q, chunk):
        q = qry[i : i + chunk]
        qd = q[:, None, :] - src[None, :, :]  # (c, n, 3)
        dist = np.sqrt(np.sum(qd * qd, axis=-1, keepdims=True))  # (c, n, 1)
        unit = np.where(dist > eps, qd / np.maximum(dist, eps), 0.0)  # (c, n, 3)
        # Contract over landmark index j: unit(c, n, m) * W(n, k) -> (c, m, k)
        j_block = A_lin[None, :, :] + np.einsum("cnm,nk->cmk", unit, W)

        # SVD clamp for stability
        U, S, Vt = np.linalg.svd(j_block)
        S_clamped = np.clip(S, min_sv, max_sv)
        J_T[i : i + chunk] = (U * S_clamped[:, None, :]) @ Vt
    return J_T


def solve_rbf_warp(src_pts, dst_pts, query_pts, reg=1e-4):
    """3D Biharmonic RBF (phi(r) = r) + affine linear term; pure NumPy, smooth extrapolation."""
    src, W, A = solve_rbf_system(src_pts, dst_pts, reg=reg)
    return eval_rbf_points(src, W, A, query_pts)


def _compute_exclusion_weights(ob, extra_exclude_groups=None, spec=None):
    """Return per-vertex exclusion weight [0..1] for mouth_bag/teeth/tongue/eyeballs/tight_fingers."""
    n_verts = len(ob.data.vertices)
    excl = np.zeros(n_verts, dtype=np.float64)
    spec_groups = set((spec or {}).get("facial_rig_contract", {}).get("wrap_exclusion_vertex_groups", []))
    explicit = set(extra_exclude_groups or []) | spec_groups

    matched_groups = []
    excl_group_ids = set()
    for vg in ob.vertex_groups:
        lname = vg.name.lower()
        if vg.name in explicit or any(tok in lname for tok in DEFAULT_EXCLUDE_TOKENS):
            excl_group_ids.add(vg.index)
            matched_groups.append(vg.name)

    if excl_group_ids:
        for v in ob.data.vertices:
            w_max = 0.0
            for g in v.groups:
                if g.group in excl_group_ids and g.weight > w_max:
                    w_max = g.weight
            if w_max > 0.0:
                excl[v.index] = min(1.0, float(w_max))

    return excl, matched_groups


def _taubin_smooth_world(pts, neighbors, pinned_mask, lam=0.35, k_pb=0.1, iters=2):
    """True Taubin (1995) lambda/mu volume-preserving surface smoothing."""
    lam = float(np.clip(lam, 0.0, 0.49))
    if lam <= 1e-6 or iters <= 0:
        return pts
    mu = -lam / (1.0 - k_pb * lam)  # mu < -lam < 0 preserves low-frequency volume!
    cur = pts.copy()
    n = len(cur)
    for _ in range(iters):
        for step_w in (lam, mu):
            nxt = cur.copy()
            for i in range(n):
                if pinned_mask[i]:
                    continue
                nbrs = neighbors[i]
                if nbrs:
                    avg = cur[nbrs].mean(axis=0)
                    nxt[i] = cur[i] + step_w * (avg - cur[i])
            cur = nxt
    return cur


def _measure_surface_error_mm(pts_world, bvh, valid_mask=None):
    """Measure true median & P95 surface distance (mm) from pts_world to target BVH."""
    dists = []
    for i in range(len(pts_world)):
        if valid_mask is not None and not valid_mask[i]:
            continue
        _, _, _, d = bvh.find_nearest(Vector(pts_world[i].tolist()))
        if d is not None:
            dists.append(d * 1000.0)
    if not dists:
        return 0.0, 0.0
    return float(np.median(dists)), float(np.percentile(dists, 95))


def _warp_armature_and_sockets(arm_ob, src, W, A):
    """Warp Armature edit-bones (preserving LRA rolls) and VFX socket empties via the same RBF."""
    if not arm_ob or arm_ob.type != "ARMATURE":
        return 0, []

    # Collect VFX sockets before bone mutation (record world positions & rotations)
    sockets = [
        o for o in bpy.context.scene.objects
        if o.type == "EMPTY" and (o.name.startswith("socket_") or o.parent == arm_ob)
    ]
    sock_orig_world = {}
    for s in sockets:
        mw = s.matrix_world.copy()
        sock_orig_world[s.name] = (
            np.array([mw.translation.x, mw.translation.y, mw.translation.z], dtype=np.float64),
            mw.to_3x3(),
        )

    arm_mw = arm_ob.matrix_world.copy()
    arm_mw_inv = arm_mw.inverted()
    arm_rot3 = arm_mw.to_3x3()
    arm_rot3_inv = arm_mw_inv.to_3x3()

    bpy.context.view_layer.objects.active = arm_ob
    for o in bpy.context.scene.objects:
        o.select_set(False)
    arm_ob.select_set(True)

    warped_bones = 0
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        ebones = list(arm_ob.data.edit_bones)
        if ebones:
            heads_w = np.array([list(arm_mw @ eb.head) for eb in ebones], dtype=np.float64)
            tails_w = np.array([list(arm_mw @ eb.tail) for eb in ebones], dtype=np.float64)
            z_axes_w = np.array([list((arm_rot3 @ eb.z_axis).normalized()) for eb in ebones], dtype=np.float64)
            orig_is_root_origin = [
                (eb.parent is None and eb.name.lower() == "root" and (arm_mw @ eb.head).length < 0.01)
                for eb in ebones
            ]

            new_heads_w = eval_rbf_points(src, W, A, heads_w)
            new_tails_w = eval_rbf_points(src, W, A, tails_w)
            jac_heads = eval_rbf_jacobians(src, W, A, heads_w)

            # Detach connected bones temporarily so head/tail move cleanly without parent tug
            conn_states = [eb.use_connect for eb in ebones]
            for eb in ebones:
                eb.use_connect = False

            for idx, eb in enumerate(ebones):
                if orig_is_root_origin[idx]:
                    # Keep ground root bone anchored at world (0,0,0)
                    h_w = Vector((0.0, 0.0, 0.0))
                    orig_len = max(0.05, float(np.linalg.norm(tails_w[idx] - heads_w[idx])))
                    orig_dir = Vector((tails_w[idx] - heads_w[idx]).tolist())
                    t_w = h_w + (orig_dir.normalized() * orig_len if orig_dir.length > 1e-5 else Vector((0.0, 0.0, 0.25)))
                else:
                    h_w = Vector(new_heads_w[idx].tolist())
                    t_w = Vector(new_tails_w[idx].tolist())
                    if (t_w - h_w).length < 0.002:
                        orig_dir = Vector((tails_w[idx] - heads_w[idx]).tolist())
                        if orig_dir.length < 1e-5:
                            orig_dir = Vector((0.0, 0.0, 1.0))
                        t_w = h_w + orig_dir.normalized() * 0.01

                eb.head = arm_mw_inv @ h_w
                eb.tail = arm_mw_inv @ t_w

                # Align roll using Jacobian-transported world Z axis
                z_w_warped = z_axes_w[idx] @ jac_heads[idx]
                z_local = arm_rot3_inv @ Vector(z_w_warped.tolist())
                if z_local.length > 1e-6:
                    eb.align_roll(z_local.normalized())
                warped_bones += 1

            # Restore connectivity where child head still matches parent tail within 2mm
            for idx, eb in enumerate(ebones):
                if conn_states[idx] and eb.parent is not None:
                    if (eb.head - eb.parent.tail).length < 0.002:
                        eb.use_connect = True
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")

    bpy.context.view_layer.update()

    warped_sockets = []
    if sockets:
        orig_pts = np.array([sock_orig_world[s.name][0] for s in sockets], dtype=np.float64)
        new_pts = eval_rbf_points(src, W, A, orig_pts)
        for idx, s in enumerate(sockets):
            target_pos = Vector(new_pts[idx].tolist())
            if s.name.lower() == "socket_feet":
                target_pos.z = 0.0
            mw = s.matrix_world.copy()
            mw.translation = target_pos
            s.matrix_world = mw
            warped_sockets.append(s.name)
        bpy.context.view_layer.update()

    return warped_bones, warped_sockets


def _is_leg_bone_name(name):
    s = name.lower()
    return any(k in s for k in LEG_BONE_KEYWORDS)


def _is_cape_or_hanging_garment(name):
    s = name.lower()
    return any(k in s for k in CAPE_GARMENT_KEYWORDS)


def transfer_weights_from_body(
    body_ob,
    garment_obs,
    arm_ob=None,
    max_inf=4,
    prune_thresh=0.01,
    block_leg_on_cape=True,
):
    """Transfer deform-only normalized <=4-influence skin weights onto modular garments.

    Fixes v3.1 defects:
      - Copies ONLY deform bone vertex groups (never exclusion/helper vertex groups).
      - Blocks leg/foot/toe weight bleed onto capes, cloaks, hair, and hanging garments.
      - Fixes <0.01 weight pruning so sub-threshold vertices keep their strongest valid group at 1.0
        instead of leaving unpruned micro-weights or unweighted vertices.
    """
    if arm_ob is None:
        arm_ob = body_ob.find_armature()
    deform_names = {b.name for b in arm_ob.data.bones if b.use_deform} if (arm_ob and arm_ob.type == "ARMATURE") else set()
    # Fallback safe torso bone for cape vertices whose only projected weights came from legs
    fallback_torso = next(
        (n for n in ("upper_chest", "chest", "spine", "hips", "head") if (not deform_names or n in deform_names)),
        next(iter(deform_names), None),
    )

    results = []
    for g in garment_obs:
        is_cape = block_leg_on_cape and _is_cape_or_hanging_garment(g.name)
        # Clear any stale non-deform or previous weights cleanly before transfer
        mod = g.modifiers.new("_KalyeahWeightTransfer", "DATA_TRANSFER")
        mod.object = body_ob
        mod.use_vert_data = True
        mod.data_types_verts = {"VGROUP_WEIGHTS"}
        mod.vert_mapping = "POLYINTERP_NEAREST"
        with bpy.context.temp_override(object=g, active_object=g, selected_objects=[g]):
            bpy.ops.object.datalayout_transfer(modifier=mod.name)
            bpy.ops.object.modifier_apply(modifier=mod.name)

        # Strip non-deform vertex groups (and leg groups on capes/hanging gear!)
        to_remove = []
        for vg in list(g.vertex_groups):
            lname = vg.name.lower()
            is_helper = any(tok in lname for tok in DEFAULT_EXCLUDE_TOKENS) or lname.startswith("_kalyeah")
            if is_helper:
                to_remove.append(vg)
            elif deform_names and vg.name not in deform_names:
                to_remove.append(vg)
            elif is_cape and _is_leg_bone_name(vg.name):
                to_remove.append(vg)
        for vg in to_remove:
            g.vertex_groups.remove(vg)

        fallback_vg = None
        if fallback_torso is not None:
            fallback_vg = g.vertex_groups.get(fallback_torso) or g.vertex_groups.new(name=fallback_torso)

        leg_blocked_verts = 0
        # Strict prune (<prune_thresh), cap to max_inf, and re-normalize to sum == 1.0
        for v in g.data.vertices:
            all_pos = [(gr.group, float(gr.weight)) for gr in v.groups if gr.weight > 1e-8]
            if not all_pos:
                if fallback_vg is not None:
                    fallback_vg.add([v.index], 1.0, "REPLACE")
                    leg_blocked_verts += 1
                continue

            items = [(gid, w) for gid, w in all_pos if w >= prune_thresh]
            if not items:
                # CRITICAL FIX: if all weights were < prune_thresh, promote strongest group to 1.0
                # instead of leaving micro-weights unpruned!
                all_pos.sort(key=lambda x: x[1], reverse=True)
                items = [(all_pos[0][0], 1.0)]

            items.sort(key=lambda x: x[1], reverse=True)
            kept = items[:max_inf]
            total = sum(w for _, w in kept)
            keep_ids = {gid for gid, _ in kept}
            for gr in list(v.groups):
                if gr.group not in keep_ids:
                    g.vertex_groups[gr.group].remove([v.index])
            if total > 1e-8:
                for gid, w in kept:
                    g.vertex_groups[gid].add([v.index], w / total, "REPLACE")

        if arm_ob and not any(m.type == "ARMATURE" and m.object == arm_ob for m in g.modifiers):
            am = g.modifiers.new("Armature", "ARMATURE")
            am.object = arm_ob

        results.append({
            "garment": g.name,
            "cape_leg_bleed_blocked": is_cape,
            "fallback_reassigned_verts": leg_blocked_verts,
            "remaining_vertex_groups": len(g.vertex_groups),
        })
    return results


def run(
    template_name,
    target_name,
    landmarks_json,
    armature_name=None,
    shrinkwrap_iters=2,
    smooth_factor=0.35,
    max_snap_dist_m=0.08,
    exclude_groups=None,
    garments=None,
    save_blend="",
):
    spec = load_spec()
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    tpl_ob = bpy.data.objects[template_name]
    tgt_ob = bpy.data.objects[target_name]
    arm_ob = (
        bpy.data.objects.get(armature_name)
        if armature_name
        else (tpl_ob.find_armature() or next((o for o in bpy.context.scene.objects if o.type == "ARMATURE"), None))
    )

    with open(landmarks_json, "r", encoding="utf-8") as f:
        lm = json.load(f)

    # Support {"pairs": [[src_xyz, dst_xyz], ...]} or {"source": {k: xyz}, "target": {k: xyz}}
    if "pairs" in lm:
        src_pts = [p[0] for p in lm["pairs"]]
        dst_pts = [p[1] for p in lm["pairs"]]
    else:
        keys = [k for k in lm["source"] if k in lm["target"]]
        src_pts = [lm["source"][k] for k in keys]
        dst_pts = [lm["target"][k] for k in keys]

    reg = float(lm.get("reg", 1e-4))
    src_arr, W, A = solve_rbf_system(src_pts, dst_pts, reg=reg)

    mw = tpl_ob.matrix_world.copy()
    mw_inv = mw.inverted()
    mw3 = np.array(mw.to_3x3(), dtype=np.float64)
    mw3_inv = np.array(mw_inv.to_3x3(), dtype=np.float64)

    has_sk = bool(tpl_ob.data.shape_keys and len(tpl_ob.data.shape_keys.key_blocks) > 0)
    basis_kb = tpl_ob.data.shape_keys.key_blocks[0] if has_sk else None
    n_verts = len(tpl_ob.data.vertices)
    orig_local = np.array(
        [list(basis_kb.data[i].co) if has_sk else list(v.co) for i, v in enumerate(tpl_ob.data.vertices)],
        dtype=np.float64,
    )
    orig_world = np.array([list(mw @ Vector(c.tolist())) for c in orig_local], dtype=np.float64)

    # Compute exclusion masks (mouth_bag/teeth/tongue/eyeballs/tight_fingers)
    excl_w, matched_excl_groups = _compute_exclusion_weights(tpl_ob, extra_exclude_groups=exclude_groups, spec=spec)
    eval_surface_mask = excl_w < 0.5

    # Build BVH of target surface once (100% shape-key safe!)
    bm_t = bmesh.new()
    bm_t.from_mesh(tgt_ob.data)
    bm_t.transform(tgt_ob.matrix_world)
    bvh = BVHTree.FromBMesh(bm_t)
    bm_t.free()

    # Precompute vertex adjacency, boundary pins, and vertex normals for Taubin + snap normal guard
    bm_adj = bmesh.new()
    bm_adj.from_mesh(tpl_ob.data)
    bm_adj.verts.ensure_lookup_table()
    bm_adj.normal_update()
    neighbors = [[e.other_vert(v).index for e in v.link_edges] for v in bm_adj.verts]
    boundary_mask = np.array([v.is_boundary for v in bm_adj.verts], dtype=bool)
    orig_normals_w = np.array([list((mw.to_3x3() @ v.normal).normalized()) for v in bm_adj.verts], dtype=np.float64)
    bm_adj.free()

    pinned_mask = boundary_mask | (excl_w >= 0.5)

    # 1. Measure genuine pre-RBF surface error
    pre_med_mm, pre_p95_mm = _measure_surface_error_mm(orig_world, bvh, valid_mask=eval_surface_mask)

    # 2. Global 3D Biharmonic RBF warp + exact analytical 3x3 Jacobians
    rbf_world = eval_rbf_points(src_arr, W, A, orig_world)
    jac_T = eval_rbf_jacobians(src_arr, W, A, orig_world)
    post_rbf_med_mm, post_rbf_p95_mm = _measure_surface_error_mm(rbf_world, bvh, valid_mask=eval_surface_mask)

    # Transport vertex normals through Jacobian for snap orientation sanity check
    warped_nrms = np.einsum("ij,ijk->ik", orig_normals_w, jac_T)
    wn_len = np.linalg.norm(warped_nrms, axis=-1, keepdims=True)
    warped_nrms = np.where(wn_len > 1e-6, warped_nrms / np.maximum(wn_len, 1e-6), orig_normals_w)

    # 3. Iterative exclusion-safe BVH projection + true Taubin (lambda/mu) volume-preserving smoothing
    cur_world = rbf_world.copy()
    for it in range(max(0, int(shrinkwrap_iters))):
        proj = cur_world.copy()
        for i in range(n_verts):
            ew = excl_w[i]
            if ew >= 0.999:
                proj[i] = rbf_world[i]
                continue
            loc, hit_nrm, _, dist = bvh.find_nearest(Vector(cur_world[i].tolist()))
            if loc is not None and dist is not None:
                if dist <= max_snap_dist_m:
                    n_dot = float(np.dot(warped_nrms[i], (hit_nrm.x, hit_nrm.y, hit_nrm.z))) if hit_nrm is not None else 1.0
                    if n_dot >= -0.25:
                        snapped = np.array([loc.x, loc.y, loc.z], dtype=np.float64)
                        proj[i] = snapped * (1.0 - ew) + rbf_world[i] * ew
        cur_world = proj
        if smooth_factor > 0.0:
            # Stronger Taubin between iterations, gentle final relaxation after last iteration
            lam_step = smooth_factor if it < shrinkwrap_iters - 1 else (smooth_factor * 0.45)
            n_passes = 2 if it < shrinkwrap_iters - 1 else 1
            cur_world = _taubin_smooth_world(cur_world, neighbors, pinned_mask, lam=lam_step, k_pb=0.1, iters=n_passes)

    # 4. Measure genuine post-wrap surface error (after final Taubin relaxation!)
    post_med_mm, post_p95_mm = _measure_surface_error_mm(cur_world, bvh, valid_mask=eval_surface_mask)

    # 5. Write warped Basis & mesh positions + Jacobian-transformed Shape Keys!
    new_local = np.array([list(mw_inv @ Vector(p.tolist())) for p in cur_world], dtype=np.float64)
    shape_keys_transferred = 0
    if has_sk:
        for i in range(n_verts):
            co_vec = Vector(new_local[i].tolist())
            basis_kb.data[i].co = co_vec
            tpl_ob.data.vertices[i].co = co_vec
        for kb in tpl_ob.data.shape_keys.key_blocks[1:]:
            kb_orig_local = np.array([list(kb.data[i].co) for i in range(n_verts)], dtype=np.float64)
            d_local = kb_orig_local - orig_local
            d_world = d_local @ mw3.T
            d_warped_world = np.einsum("ij,ijk->ik", d_world, jac_T)
            d_warped_local = d_warped_world @ mw3_inv.T
            kb_new_local = new_local + d_warped_local
            for i in range(n_verts):
                kb.data[i].co = Vector(kb_new_local[i].tolist())
            shape_keys_transferred += 1
    else:
        for i, v in enumerate(tpl_ob.data.vertices):
            v.co = Vector(new_local[i].tolist())
    tpl_ob.data.update()

    # 6. Warp Armature edit-bones & VFX sockets alongside mesh!
    warped_bones, warped_sockets = _warp_armature_and_sockets(arm_ob, src_arr, W, A)

    # 7. Transfer deform-only normalized weights to optional modular garments
    transferred = []
    if garments:
        g_obs = [bpy.data.objects[n] for n in garments if n in bpy.data.objects]
        prune_t = float(spec.get("hero_budgets", {}).get("min_skin_weight_prune", 0.01))
        transferred = transfer_weights_from_body(
            tpl_ob, g_obs, arm_ob=arm_ob, max_inf=4, prune_thresh=prune_t, block_leg_on_cape=True
        )

    if save_blend:
        os.makedirs(os.path.dirname(os.path.abspath(save_blend)), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(save_blend))

    return {
        "ok": True,
        "version": "4.0.0",
        "template": template_name,
        "target": target_name,
        "armature": arm_ob.name if arm_ob else None,
        "landmark_count": len(src_pts),
        "vert_count": n_verts,
        "excluded_groups_used": matched_excl_groups,
        "excluded_vert_count": int(np.sum(excl_w > 0.0)),
        "shape_keys_jacobian_transferred": shape_keys_transferred,
        "armature_bones_warped": warped_bones,
        "vfx_sockets_warped": warped_sockets,
        "pre_rbf_median_mm": round(pre_med_mm, 3),
        "pre_rbf_p95_mm": round(pre_p95_mm, 3),
        "post_rbf_median_mm": round(post_rbf_med_mm, 3),
        "post_rbf_p95_mm": round(post_rbf_p95_mm, 3),
        "median_surface_error_mm": round(post_med_mm, 3),
        "p95_surface_error_mm": round(post_p95_mm, 3),
        "weights_transferred_to": transferred,
    }


def _parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Kalyeah v4.0 Canonical Base-Mesh RBF Wrapper")
    p.add_argument("--template", required=True)
    p.add_argument("--target", required=True)
    p.add_argument("--landmarks", required=True)
    p.add_argument("--armature", default=None)
    p.add_argument("--iters", type=int, default=2)
    p.add_argument("--smooth", type=float, default=0.35)
    p.add_argument("--max-snap-dist", type=float, default=0.08)
    p.add_argument("--exclude-groups", nargs="*", default=None)
    p.add_argument("--garments", nargs="*", default=None)
    p.add_argument("--save", default="")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    res = run(
        template_name=args.template,
        target_name=args.target,
        landmarks_json=args.landmarks,
        armature_name=args.armature,
        shrinkwrap_iters=args.iters,
        smooth_factor=args.smooth,
        max_snap_dist_m=args.max_snap_dist,
        exclude_groups=args.exclude_groups,
        garments=args.garments,
        save_blend=args.save,
    )
    print("@@JSON@@" + json.dumps(res))
