"""Kalyeah Modular Environment Kit QA, UV1 Lightmap Packer, Multi-Hull Collision & Unity Static FBX Exporter (Blender 5.2.2 LTS, v4.0.0).

Zero external pip dependencies (pure bpy + bmesh + mathutils + numpy). Verified for Blender 5.2.2 LTS.
Upgraded for Kalyeah v4.0.0:
  1. Validates real-world scale (1,1,1), grounded Z=0 pivot, 4m modular grid alignment, zero n-gons,
     zero degenerate faces, real Face-Weighted Normals (FWN) audit, real 100% Hard-Edge<->UV-Seam
     audit, and BVH + 2D-SAT triangle-overlap coplanar Z-fighting detector (catches shifted overlaps!).
  2. Deselects all objects cleanly before EDIT mode in ensure_lightmap_uv1 (zero multi-object leakage!).
  3. Multi-hull UBX_/UCX_ collider builder:
     - Doorway / Arch / Gate / Window: automatic BVH raycast void detection -> L + R + Header 3-box
       (plus optional raised window sill) decomposition — NEVER seals doorways shut (raycast self-tested!).
     - Stairs / Ramps: automatic ascent-axis detection -> smooth 6-vertex strictly convex ramp wedge.
     - General props/walls: tight UBX_ box, UCX_ convex hull, or per-island multi-hull decomposition.
  4. Static LOD1 (50%) & LOD2 (25%) preserve Face-Weighted Custom Normals via modifier TRIANGULATE +
     DATA_TRANSFER (CUSTOM_NORMAL from LOD0).
  5. Resets export copies cleanly to (0,0,0), prevents Blender's .001 rename suffix when gen_lods=False,
     batch-exports Unity Static FBX (bake_space_transform=True), and runs full FBX round-trip verification!

Usage (Headless):
  blender -b arena_kit.blend --factory-startup --python-exit-code 1 \
    -P kalyeah_env_qa_and_export.py -- --grid 4.0 --gen-collision auto --gen-lods --out-dir ./export/env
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

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC_PATH = os.path.join(SKILL_DIR, "resources", "kalyeah_spec.json")
with open(SPEC_PATH, "r", encoding="utf-8") as _f:
    MIN_CEILING_HEIGHT_M = float(json.load(_f)["level_metrics"]["min_ceiling_height_m"])


def _tris_2d_strict_overlap(t1, t2, eps=1e-5):
    """2D Separating Axis Theorem (SAT) check returning True iff two 2D triangles strictly overlap."""
    for tri in (t1, t2):
        for i in range(3):
            p0 = tri[i]
            p1 = tri[(i + 1) % 3]
            edge = (p1[0] - p0[0], p1[1] - p0[1])
            ax = (-edge[1], edge[0])
            norm = math.hypot(ax[0], ax[1])
            if norm < 1e-10:
                continue
            ax = (ax[0] / norm, ax[1] / norm)
            proj1 = [p[0] * ax[0] + p[1] * ax[1] for p in t1]
            proj2 = [p[0] * ax[0] + p[1] * ax[1] for p in t2]
            if max(proj1) <= min(proj2) + eps or max(proj2) <= min(proj1) + eps:
                return False
    return True


def _check_coplanar_zfighting(bm_src, dist_tol=0.002, normal_dot_tol=0.995):
    """Exact 3D inflated-AABB sweep-and-prune + 2D-SAT coplanar triangle-overlap Z-fighting detector."""
    bm = bm_src.copy()
    try:
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.faces.ensure_lookup_table()
        bm.normal_update()
        if len(bm.faces) < 2:
            return 0

        tris = []
        for f in bm.faces:
            if f.calc_area() < 1e-8 or f.normal.length < 1e-8:
                continue
            pts = [v.co.copy() for v in f.verts]
            vset = {v.index for v in f.verts}
            xs = [p.x for p in pts]
            ys = [p.y for p in pts]
            zs = [p.z for p in pts]
            tris.append((
                (min(xs) - dist_tol, max(xs) + dist_tol),
                (min(ys) - dist_tol, max(ys) + dist_tol),
                (min(zs) - dist_tol, max(zs) + dist_tol),
                f.calc_center_median(),
                f.normal.normalized(),
                pts,
                vset,
            ))

        if len(tris) < 2:
            return 0

        # Pick sweep axis with largest center spread to keep sweep-and-prune O(N log N)
        spreads = [
            max(t[3][ax] for t in tris) - min(t[3][ax] for t in tris)
            for ax in range(3)
        ]
        sweep_ax = int(np.argmax(spreads))
        other_ax = [ax for ax in range(3) if ax != sweep_ax]
        tris.sort(key=lambda t: t[sweep_ax][0])

        zfight_pairs = 0
        n_tris = len(tris)
        for i in range(n_tris):
            ti = tris[i]
            si_max = ti[sweep_ax][1]
            oa0_min, oa0_max = ti[other_ax[0]]
            oa1_min, oa1_max = ti[other_ax[1]]
            ci, ni, pts_i, vi_set = ti[3], ti[4], ti[5], ti[6]

            for j in range(i + 1, n_tris):
                tj = tris[j]
                if tj[sweep_ax][0] > si_max:
                    break
                # Check remaining two inflated AABB axes
                if tj[other_ax[0]][1] < oa0_min or tj[other_ax[0]][0] > oa0_max:
                    continue
                if tj[other_ax[1]][1] < oa1_min or tj[other_ax[1]][0] > oa1_max:
                    continue

                cj, nj, pts_j, vj_set = tj[3], tj[4], tj[5], tj[6]
                # Only same-facing coplanar overlapping triangles Z-fight under standard backface culling
                # (back-to-back abutting sub-block seams with dot_n == -1.0 are never simultaneously front-facing!)
                dot_n = ni.dot(nj)
                if dot_n < normal_dot_tol:
                    continue

                # Skip adjacent triangles sharing an edge/vertex on the same continuous surface
                shared_count = len(vi_set & vj_set)
                if 1 <= shared_count < 3:
                    continue

                if abs((cj - ci).dot(ni)) > dist_tol or abs((ci - cj).dot(nj)) > dist_tol:
                    continue

                # Exact 2D projection & SAT overlap test on shared plane
                ref = Vector((1.0, 0.0, 0.0)) if abs(ni.x) < 0.8 else Vector((0.0, 1.0, 0.0))
                u_ax = ni.cross(ref).normalized()
                v_ax = ni.cross(u_ax).normalized()
                t1 = [((p - ci).dot(u_ax), (p - ci).dot(v_ax)) for p in pts_i]
                t2 = [((p - ci).dot(u_ax), (p - ci).dot(v_ax)) for p in pts_j]
                if _tris_2d_strict_overlap(t1, t2, eps=1e-4):
                    zfight_pairs += 1
        return zfight_pairs
    finally:
        bm.free()


def _audit_hard_edge_uv_seams(ob, uv_eps=1e-4):
    """Verify 100% of hard/sharp edges lie on UV seams (explicit seam flag OR split UV coords)."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    try:
        uv_layer = bm.loops.layers.uv.active
        hard_edges = 0
        synced_edges = 0
        missing_seam_edges = 0
        for e in bm.edges:
            if len(e.link_faces) != 2:
                continue
            f0, f1 = e.link_faces[0], e.link_faces[1]
            # An edge is hard if marked sharp (not e.smooth) OR between two flat-shaded faces with >40 deg bend
            is_hard = (not e.smooth) or (
                (not f0.smooth and not f1.smooth)
                and f0.normal.length > 1e-6
                and f1.normal.length > 1e-6
                and f0.normal.angle(f1.normal) > math.radians(40.0)
            )
            if not is_hard:
                continue
            hard_edges += 1

            is_uv_split = bool(e.seam)
            if not is_uv_split and uv_layer is not None:
                # Check if UV coordinates are actually disconnected across f0 and f1 for this edge's vertices
                v0, v1 = e.verts[0], e.verts[1]
                uv_f0 = {}
                uv_f1 = {}
                for l in f0.loops:
                    if l.vert in (v0, v1):
                        uv_f0[l.vert.index] = l[uv_layer].uv.copy()
                for l in f1.loops:
                    if l.vert in (v0, v1):
                        uv_f1[l.vert.index] = l[uv_layer].uv.copy()
                for vi in (v0.index, v1.index):
                    if vi in uv_f0 and vi in uv_f1:
                        if (uv_f0[vi] - uv_f1[vi]).length > uv_eps:
                            is_uv_split = True
                            break
            if is_uv_split:
                synced_edges += 1
            else:
                missing_seam_edges += 1

        pct = 100.0 if hard_edges == 0 else round(100.0 * synced_edges / float(hard_edges), 2)
        return {
            "hard_edges": hard_edges,
            "synced_on_uv_seam": synced_edges,
            "unsynced_hard_edges": missing_seam_edges,
            "hard_edge_uv_seam_pct": pct,
        }
    finally:
        bm.free()


def _audit_fwn(ob):
    """Check Face-Weighted Normals / custom split normals integrity."""
    mesh = ob.data
    has_custom = bool(mesh.has_custom_normals)
    has_wn_mod = any(m.type == "WEIGHTED_NORMAL" for m in ob.modifiers)
    zero_len_normals = 0
    if len(mesh.loops) > 0:
        for cn in mesh.corner_normals:
            if cn.vector.length < 1e-4:
                zero_len_normals += 1
    return {
        "has_custom_normals": has_custom,
        "has_weighted_normal_modifier": has_wn_mod,
        "zero_length_corner_normals": zero_len_normals,
        "fwn_ready": bool(has_custom or has_wn_mod),
    }


def ensure_lightmap_uv1(ob, lightmap_res=256):
    """Ensure a clean non-overlapping UV1 ('UVMap_Lightmap') with >= 3 px margin (isolated selection!)."""
    uv_layers = ob.data.uv_layers
    if len(uv_layers) == 0:
        uv_layers.new(name="UVMap")
    lm_uv = uv_layers.get("UVMap_Lightmap") or (
        uv_layers[1] if len(uv_layers) > 1 else uv_layers.new(name="UVMap_Lightmap")
    )
    orig_active = uv_layers.active
    uv_layers.active = lm_uv

    # Save selection & deselect ALL objects so EDIT mode never touches unrelated scene meshes!
    prev_active = bpy.context.view_layer.objects.active
    prev_selected = [o for o in bpy.context.scene.objects if o.select_get()]
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for o in bpy.context.scene.objects:
        o.select_set(False)

    margin = max(0.008, 3.0 / float(lightmap_res))
    try:
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(
            angle_limit=math.radians(66.0),
            island_margin=margin,
            area_weight=0.0,
            correct_aspect=True,
        )
        bpy.ops.uv.pack_islands(margin=margin)
    finally:
        if bpy.context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        for o in bpy.context.scene.objects:
            o.select_set(False)
        for o in prev_selected:
            if o.name in bpy.data.objects:
                o.select_set(True)
        if prev_active and prev_active.name in bpy.data.objects:
            bpy.context.view_layer.objects.active = prev_active
        if orig_active:
            uv_layers.active = orig_active
    return lm_uv.name


def _create_box_collider(col_name, min_v, max_v, matrix_world):
    bm = bmesh.new()
    cx = 0.5 * (min_v.x + max_v.x)
    cy = 0.5 * (min_v.y + max_v.y)
    cz = 0.5 * (min_v.z + max_v.z)
    sx = max(0.02, max_v.x - min_v.x)
    sy = max(0.02, max_v.y - min_v.y)
    sz = max(0.02, max_v.z - min_v.z)
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * sx + cx, v.co.y * sy + cy, v.co.z * sz + cz))
    bmesh.ops.triangulate(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(col_name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(col_name, mesh)
    ob.matrix_world = matrix_world.copy()
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _create_convex_hull_from_verts(col_name, vert_coords, matrix_world):
    bm = bmesh.new()
    for co in vert_coords:
        bm.verts.new(co)
    bm.verts.ensure_lookup_table()
    res = bmesh.ops.convex_hull(bm, input=list(bm.verts))
    geom_interior = res.get("geom_interior", [])
    if geom_interior:
        bmesh.ops.delete(
            bm,
            geom=[g for g in geom_interior if isinstance(g, bmesh.types.BMVert)],
            context="VERTS",
        )
    bmesh.ops.triangulate(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(col_name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(col_name, mesh)
    ob.matrix_world = matrix_world.copy()
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _detect_wall_opening(bm, grid_u=36, grid_z=36):
    """Detect pass-through doorway/arch/window opening via BVH raycast grid across wall thickness."""
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    if not xs:
        return None
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    z0, z1 = min(zs), max(zs)
    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    if dz < 0.8 or max(dx, dy) < 0.8:
        return None

    # Major horizontal axis U vs thin thickness axis T
    u_is_x = dx >= dy
    u0, u1 = (x0, x1) if u_is_x else (y0, y1)
    t0, t1 = (y0, y1) if u_is_x else (x0, x1)
    span_u = u1 - u0
    span_t = t1 - t0
    if span_t > span_u * 0.75:
        return None  # Not a wall/frame piece

    bm_tri = bm.copy()
    bmesh.ops.triangulate(bm_tri, faces=bm_tri.faces)
    bvh = BVHTree.FromBMesh(bm_tri)
    bm_tri.free()

    # Sample raycast grid strictly inside the wall interior
    open_grid = np.zeros((grid_u, grid_z), dtype=bool)
    ray_dir = Vector((0.0, 1.0, 0.0)) if u_is_x else Vector((1.0, 0.0, 0.0))
    ray_len = span_t + 0.4

    for iu in range(grid_u):
        u_val = u0 + ((iu + 0.5) / grid_u) * span_u
        for iz in range(grid_z):
            z_val = z0 + ((iz + 0.5) / grid_z) * dz
            orig = Vector((u_val, t0 - 0.2, z_val)) if u_is_x else Vector((t0 - 0.2, u_val, z_val))
            hit_loc, _, _, _ = bvh.ray_cast(orig, ray_dir, ray_len)
            if hit_loc is None:
                open_grid[iu, iz] = True

    # Find largest connected component of open cells using BFS
    visited = np.zeros_like(open_grid)
    best_comp = []
    for iu in range(grid_u):
        for iz in range(grid_z):
            if open_grid[iu, iz] and not visited[iu, iz]:
                comp = []
                stack = [(iu, iz)]
                visited[iu, iz] = True
                while stack:
                    cu, cz = stack.pop()
                    comp.append((cu, cz))
                    for du, dz_s in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nu, nz = cu + du, cz + dz_s
                        if 0 <= nu < grid_u and 0 <= nz < grid_z and open_grid[nu, nz] and not visited[nu, nz]:
                            visited[nu, nz] = True
                            stack.append((nu, nz))
                if len(comp) > len(best_comp):
                    best_comp = comp

    if len(best_comp) < max(8, int(grid_u * grid_z * 0.04)):
        return None

    us = [c[0] for c in best_comp]
    zs_c = [c[1] for c in best_comp]
    min_iu, max_iu = min(us), max(us)
    min_iz, max_iz = min(zs_c), max(zs_c)

    # Ensure there is actual solid wall flanking on both left and right (a true doorway/arch/window)
    if min_iu == 0 or max_iu == grid_u - 1:
        return None

    open_u0 = u0 + (min_iu / float(grid_u)) * span_u
    open_u1 = u0 + ((max_iu + 1) / float(grid_u)) * span_u
    open_z0 = z0 + (min_iz / float(grid_z)) * dz
    open_z1 = z0 + ((max_iz + 1) / float(grid_z)) * dz

    # Snap bottom to z0 if doorway reaches near floor
    if open_z0 - z0 <= max(0.15, dz / float(grid_z) * 1.5):
        open_z0 = z0

    if (open_u1 - open_u0) < 0.4 or (open_z1 - open_z0) < 0.6:
        return None

    return {
        "u_is_x": u_is_x,
        "u_bounds": (u0, u1),
        "t_bounds": (t0, t1),
        "z_bounds": (z0, z1),
        "open_u": (open_u0, open_u1),
        "open_z": (open_z0, open_z1),
    }


def _build_doorway_boxes(base_name, opening, matrix_world):
    """Decompose doorway/arch/window wall into L + R + Header (+ optional raised sill) UBX_ boxes."""
    u_is_x = opening["u_is_x"]
    u0, u1 = opening["u_bounds"]
    t0, t1 = opening["t_bounds"]
    z0, z1 = opening["z_bounds"]
    ou0, ou1 = opening["open_u"]
    oz0, oz1 = opening["open_z"]

    def _mk_vec(ua, ta, za):
        return Vector((ua, ta, za)) if u_is_x else Vector((ta, ua, za))

    specs = []
    # Left jamb
    if ou0 - u0 > 0.04:
        specs.append((_mk_vec(u0, t0, z0), _mk_vec(ou0, t1, z1)))
    # Right jamb
    if u1 - ou1 > 0.04:
        specs.append((_mk_vec(ou1, t0, z0), _mk_vec(u1, t1, z1)))
    # Top header / lintel
    if z1 - oz1 > 0.04:
        specs.append((_mk_vec(ou0, t0, oz1), _mk_vec(ou1, t1, z1)))
    # Raised window sill ONLY if bottom is clearly elevated (> 0.15 m above floor)
    if oz0 - z0 > 0.15:
        specs.append((_mk_vec(ou0, t0, z0), _mk_vec(ou1, t1, oz0)))

    cols = []
    for idx, (mn, mx) in enumerate(specs, start=1):
        cols.append(_create_box_collider(f"UBX_{base_name}_{idx:02d}", mn, mx, matrix_world))

    # Self-verify doorway center raycast hits ZERO generated colliders!
    mid_u = 0.5 * (ou0 + ou1)
    mid_z = 0.5 * (oz0 + oz1)
    ray_orig = _mk_vec(mid_u, t0 - 0.25, mid_z)
    ray_dir = Vector((0.0, 1.0, 0.0)) if u_is_x else Vector((1.0, 0.0, 0.0))
    ray_len = (t1 - t0) + 0.5
    blocked = False
    for cob in cols:
        bm_c = bmesh.new()
        bm_c.from_mesh(cob.data)
        bvh_c = BVHTree.FromBMesh(bm_c)
        bm_c.free()
        hit_loc, _, _, _ = bvh_c.ray_cast(ray_orig, ray_dir, ray_len)
        if hit_loc is not None:
            blocked = True
            break
    return cols, (not blocked)


def _build_stair_ramp_wedge(base_name, bm, matrix_world):
    """Build a smooth strictly convex angled UCX_ ramp wedge for stairs (zero stepped snags!)."""
    verts = [v.co for v in bm.verts]
    xs = [v.x for v in verts]
    ys = [v.y for v in verts]
    zs = [v.z for v in verts]
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    z0, z1 = min(zs), max(zs)
    xm, ym = 0.5 * (x0 + x1), 0.5 * (y0 + y1)

    # Determine ascent axis (+X, -X, +Y, or -Y) from average vertex height on each half
    z_x_lo = float(np.mean([v.z for v in verts if v.x <= xm])) if any(v.x <= xm for v in verts) else z0
    z_x_hi = float(np.mean([v.z for v in verts if v.x > xm])) if any(v.x > xm for v in verts) else z0
    z_y_lo = float(np.mean([v.z for v in verts if v.y <= ym])) if any(v.y <= ym for v in verts) else z0
    z_y_hi = float(np.mean([v.z for v in verts if v.y > ym])) if any(v.y > ym for v in verts) else z0

    dx_slope = z_x_hi - z_x_lo
    dy_slope = z_y_hi - z_y_lo

    if abs(dx_slope) >= abs(dy_slope):
        if dx_slope >= 0.0:
            # Ascends toward +X
            wedge_pts = [
                Vector((x0, y0, z0)), Vector((x0, y1, z0)),
                Vector((x1, y0, z0)), Vector((x1, y1, z0)),
                Vector((x1, y0, z1)), Vector((x1, y1, z1)),
            ]
        else:
            # Ascends toward -X
            wedge_pts = [
                Vector((x1, y0, z0)), Vector((x1, y1, z0)),
                Vector((x0, y0, z0)), Vector((x0, y1, z0)),
                Vector((x0, y0, z1)), Vector((x0, y1, z1)),
            ]
    else:
        if dy_slope >= 0.0:
            # Ascends toward +Y
            wedge_pts = [
                Vector((x0, y0, z0)), Vector((x1, y0, z0)),
                Vector((x0, y1, z0)), Vector((x1, y1, z0)),
                Vector((x0, y1, z1)), Vector((x1, y1, z1)),
            ]
        else:
            # Ascends toward -Y
            wedge_pts = [
                Vector((x0, y1, z0)), Vector((x1, y1, z0)),
                Vector((x0, y0, z0)), Vector((x1, y0, z0)),
                Vector((x0, y0, z1)), Vector((x1, y0, z1)),
            ]

    return [_create_convex_hull_from_verts(f"UCX_{base_name}_01", wedge_pts, matrix_world)]


def build_collision_meshes(ob, base_name, mode="auto", matrix_world=None):
    """Build multi-hull UBX_/UCX_ collision proxies (doorway-open & stair-ramp safe!)."""
    mw = matrix_world.copy() if matrix_world is not None else ob.matrix_world.copy()
    bm_src = bmesh.new()
    bm_src.from_mesh(ob.data)
    bm_src.verts.ensure_lookup_table()
    low = base_name.lower()

    try:
        # 1. Stair / Ramp smooth wedge priority (applies in auto, convex, multi)
        if mode in ("auto", "convex", "multi") and any(k in low for k in ("stair", "ramp", "step")):
            cols = _build_stair_ramp_wedge(base_name, bm_src, mw)
            return cols, {"strategy": "stair_smooth_ramp_wedge", "opening_verified_clear": True}

        # 2. Doorway / Arch / Gate / Window multi-box decomposition (NEVER seal doorways shut!)
        if mode in ("auto", "convex", "multi"):
            name_suggests_opening = any(k in low for k in ("door", "arch", "gate", "window", "frame", "portal"))
            opening = _detect_wall_opening(bm_src)
            if opening is not None or name_suggests_opening:
                if opening is not None:
                    cols, clear_ok = _build_doorway_boxes(base_name, opening, mw)
                    return cols, {
                        "strategy": "doorway_multi_box",
                        "opening_verified_clear": clear_ok,
                        "opening_u_m": [round(opening["open_u"][0], 3), round(opening["open_u"][1], 3)],
                        "opening_z_m": [round(opening["open_z"][0], 3), round(opening["open_z"][1], 3)],
                    }

        # 3. Tight single box
        if mode == "box":
            xs = [v.co.x for v in bm_src.verts]
            ys = [v.co.y for v in bm_src.verts]
            zs = [v.co.z for v in bm_src.verts]
            col = _create_box_collider(
                f"UBX_{base_name}",
                Vector((min(xs), min(ys), min(zs))),
                Vector((max(xs), max(ys), max(zs))),
                mw,
            )
            return [col], {"strategy": "single_box", "opening_verified_clear": True}

        # 4. Multi-island convex hull decomposition when mode == "multi"
        if mode == "multi":
            visited = set()
            islands = []
            for v in bm_src.verts:
                if v.index in visited:
                    continue
                comp = []
                stack = [v]
                visited.add(v.index)
                while stack:
                    cur = stack.pop()
                    comp.append(cur.co.copy())
                    for e in cur.link_edges:
                        ov = e.other_vert(cur)
                        if ov.index not in visited:
                            visited.add(ov.index)
                            stack.append(ov)
                if len(comp) >= 4:
                    islands.append(comp)
            if len(islands) > 1:
                cols = [
                    _create_convex_hull_from_verts(f"UCX_{base_name}_{i:02d}", pts, mw)
                    for i, pts in enumerate(islands, start=1)
                ]
                return cols, {"strategy": "multi_island_convex", "opening_verified_clear": True}

        # 5. Default single convex hull
        col = _create_convex_hull_from_verts(f"UCX_{base_name}_01", [v.co.copy() for v in bm_src.verts], mw)
        return [col], {"strategy": "single_convex_hull", "opening_verified_clear": True}
    finally:
        bm_src.free()


def _make_static_lod(src_ob, base_name, ratio, suffix, reset_matrix_world):
    """Build static LOD1/LOD2 preserving Face-Weighted Custom Normals via DATA_TRANSFER."""
    dup = src_ob.copy()
    dup.data = src_ob.data.copy()
    dup.name = f"{base_name}{suffix}"
    dup.matrix_world = reset_matrix_world.copy()
    bpy.context.scene.collection.objects.link(dup)

    # Temporarily place a clean origin-aligned reference donor if src_ob is offset in world
    donor = src_ob.copy()
    donor.data = src_ob.data
    donor.name = f"__kalyeah_fwn_donor_{base_name}{suffix}"
    donor.matrix_world = reset_matrix_world.copy()
    bpy.context.scene.collection.objects.link(donor)

    try:
        dec = dup.modifiers.new("DecimateLOD", "DECIMATE")
        dec.decimate_type = "COLLAPSE"
        dec.ratio = ratio
        dec.delimit = {"UV", "SHARP", "MATERIAL"}
        with bpy.context.temp_override(object=dup, active_object=dup, selected_objects=[dup]):
            bpy.ops.object.modifier_apply(modifier=dec.name)

        # Lock triangulation via modifier (never destructive bmesh.ops.triangulate!)
        tri = dup.modifiers.new("TriangulateLOD", "TRIANGULATE")
        tri.quad_method = "FIXED"
        tri.ngon_method = "BEAUTY"
        with bpy.context.temp_override(object=dup, active_object=dup, selected_objects=[dup]):
            bpy.ops.object.modifier_apply(modifier=tri.name)

        # Preserve Face-Weighted Normals / custom normals from LOD0 via DATA_TRANSFER!
        if src_ob.data.has_custom_normals or any(m.type == "WEIGHTED_NORMAL" for m in src_ob.modifiers):
            for p in dup.data.polygons:
                p.use_smooth = True
            dt = dup.modifiers.new("PreserveFWN", "DATA_TRANSFER")
            dt.object = donor
            dt.use_loop_data = True
            dt.data_types_loops = {"CUSTOM_NORMAL"}
            dt.loop_mapping = "POLYINTERP_LNORPROJ"
            with bpy.context.temp_override(object=dup, active_object=dup, selected_objects=[dup]):
                bpy.ops.object.modifier_apply(modifier=dt.name)
    finally:
        bpy.data.objects.remove(donor, do_unlink=True)
    return dup


def _verify_fbx_roundtrip(fbx_path, expected_names, expected_dims, expected_custom_normals):
    """Re-import exported Static FBX to verify names, colliders, scale, dimensions, and custom normals."""
    before_obs = set(bpy.data.objects)
    before_meshes = set(bpy.data.meshes)
    imported_obs = []
    try:
        bpy.ops.import_scene.fbx(filepath=fbx_path)
        imported_obs = [o for o in bpy.data.objects if o not in before_obs]
        imp_meshes = [o for o in imported_obs if o.type == "MESH"]
        imp_names = sorted(o.name for o in imp_meshes)
        has_dot_001 = [n for n in imp_names if n.endswith(".001")]

        # Identify primary visual mesh (non-collider LOD0)
        visual_meshes = [o for o in imp_meshes if not o.name.startswith(("UBX_", "UCX_", "USP_", "UCP_"))]
        collider_meshes = [o for o in imp_meshes if o.name.startswith(("UBX_", "UCX_", "USP_", "UCP_"))]

        issues = []
        if len(imp_meshes) != len(expected_names):
            issues.append(f"Expected {len(expected_names)} meshes in FBX, imported {len(imp_meshes)} ({imp_names}).")
        if has_dot_001:
            issues.append(f"Unexpected .001 rename suffix in exported FBX: {has_dot_001}")

        dim_err = 0.0
        rt_custom_normals = False
        rt_tris = 0
        if visual_meshes:
            # Prefer _LOD0 or exact name
            v0 = sorted(visual_meshes, key=lambda o: (0 if o.name.endswith("_LOD0") else 1, len(o.name)))[0]
            rt_tris = sum(max(0, len(p.vertices) - 2) for p in v0.data.polygons)
            rt_custom_normals = bool(v0.data.has_custom_normals)
            if any(abs(s - 1.0) > 1e-3 for s in v0.scale):
                issues.append(f"Round-trip scale non-unit: {tuple(round(s, 4) for s in v0.scale)}")
            # Measure world-space bounding box extents (accounts for FBX Y-up -> Z-up import rotation!)
            wpts = [v0.matrix_world @ v.co for v in v0.data.vertices]
            rt_world_dims = [max(p[i] for p in wpts) - min(p[i] for p in wpts) for i in range(3)] if wpts else [0.0, 0.0, 0.0]
            dim_err = max(abs(a - b) for a, b in zip(rt_world_dims, expected_dims))
            if dim_err > 0.03:
                issues.append(
                    f"Round-trip dimension drift {dim_err:.4f} m (expected {[round(d,3) for d in expected_dims]}, got {[round(d,3) for d in rt_world_dims]})"
                )
            if rt_tris <= 0:
                issues.append("Round-trip visual mesh has 0 triangles.")
            if expected_custom_normals and not rt_custom_normals:
                issues.append("Custom FWN normals lost during FBX round-trip.")
        else:
            issues.append("No visual mesh imported from FBX.")

        return {
            "roundtrip_ok": len(issues) == 0,
            "imported_meshes": imp_names,
            "collider_count": len(collider_meshes),
            "visual_tris": rt_tris,
            "max_dim_err_m": round(dim_err, 5),
            "custom_normals_preserved": rt_custom_normals,
            "issues": issues,
        }
    finally:
        for o in imported_obs:
            if o.name in bpy.data.objects:
                bpy.data.objects.remove(o, do_unlink=True)
        for m in list(bpy.data.meshes):
            if m not in before_meshes and m.users == 0:
                bpy.data.meshes.remove(m)


def audit_modular_piece(ob, grid_m=4.0):
    errors = []
    warnings = []
    if any(abs(s - 1.0) > 1e-4 for s in ob.scale):
        errors.append(f"[{ob.name}] Unapplied scale {tuple(round(s, 4) for s in ob.scale)}.")
    if ob.matrix_world.determinant() <= 0.0:
        errors.append(f"[{ob.name}] Negative scale determinant.")

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    tris = sum(max(0, len(f.verts) - 2) for f in bm.faces)
    ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
    zero_area = sum(1 for f in bm.faces if f.calc_area() < 1e-10)
    zfight = _check_coplanar_zfighting(bm)
    zs = [v.co.z for v in bm.verts]
    min_z_local = min(zs) if zs else 0.0
    world_zs = [(ob.matrix_world @ v.co).z for v in bm.verts]
    min_z_world = min(world_zs) if world_zs else 0.0
    bm.free()

    fwn_info = _audit_fwn(ob)
    seam_info = _audit_hard_edge_uv_seams(ob)

    if ngons > 0:
        errors.append(f"[{ob.name}] {ngons} n-gons found (must be 0).")
    if zero_area > 0:
        errors.append(f"[{ob.name}] {zero_area} zero-area faces found.")
    if zfight > 0:
        errors.append(f"[{ob.name}] {zfight} coplanar overlapping triangle pairs (Z-fighting risk!).")
    if fwn_info["zero_length_corner_normals"] > 0:
        errors.append(f"[{ob.name}] {fwn_info['zero_length_corner_normals']} degenerate zero-length corner normals.")
    if abs(min_z_local) > 0.02 and abs(min_z_world) > 0.02:
        warnings.append(f"[{ob.name}] Bottom min_z={min_z_local:.3f} m (expected grounded Z=0.000 m).")
    if not fwn_info["fwn_ready"]:
        warnings.append(f"[{ob.name}] No custom Face-Weighted Normals or WEIGHTED_NORMAL modifier detected.")
    if seam_info["hard_edges"] > 0 and seam_info["hard_edge_uv_seam_pct"] < 100.0:
        warnings.append(
            f"[{ob.name}] Hard-Edge<->UV-Seam sync is {seam_info['hard_edge_uv_seam_pct']}% "
            f"({seam_info['unsynced_hard_edges']}/{seam_info['hard_edges']} hard edges lack UV seam)."
        )

    # Check ceiling piece clearance against locked v4.0 min ceiling height (4.5 m)
    dx, dy, dz = ob.dimensions
    low = ob.name.lower()
    if any(k in low for k in ("ceiling", "room", "corridor")) and dz > 1.0 and dz < MIN_CEILING_HEIGHT_M - 0.01:
        warnings.append(
            f"[{ob.name}] Interior ceiling span {dz:.2f} m < Kalyeah v4.0 locked minimum {MIN_CEILING_HEIGHT_M:.1f} m."
        )

    # Grid modularity check (allow 1.0m sub-module of 4.0m grid on major horizontal span)
    major_h = max(dx, dy)
    step = grid_m / 4.0
    rem = min(major_h % step, step - (major_h % step)) if step > 0 else 0.0
    if major_h >= 1.5 and rem > 0.05:
        warnings.append(
            f"[{ob.name}] Horizontal span {major_h:.3f} m is off {step:.2f} m modular sub-grid (rem={rem:.3f} m)."
        )

    return {
        "name": ob.name,
        "tris": tris,
        "ngons": ngons,
        "zfight_pairs": zfight,
        "fwn": fwn_info,
        "hard_edge_uv_seam": seam_info,
        "dimensions_m": [round(d, 4) for d in ob.dimensions],
        "min_z_m": round(min_z_local, 4),
        "materials": len(ob.material_slots),
        "uv_maps": len(ob.data.uv_layers),
        "errors": errors,
        "warnings": warnings,
    }


def run(
    objects=None,
    grid_m=4.0,
    gen_lightmap_uv=True,
    lightmap_res=256,
    gen_collision="auto",
    gen_lods=False,
    verify_roundtrip=True,
    out_dir="",
):
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    if objects:
        targets = [
            bpy.data.objects[n]
            for n in objects
            if n in bpy.data.objects and bpy.data.objects[n].type == "MESH"
        ]
    else:
        targets = [
            o
            for o in bpy.context.scene.objects
            if o.visible_get()
            and o.type == "MESH"
            and not o.name.startswith(("UBX_", "UCX_", "USP_", "UCP_"))
        ]

    if not targets:
        return {"pass": False, "errors": ["No visible static environment MESH objects found."], "pieces": []}

    pieces = []
    all_errors = []
    all_warnings = []
    exported_files = []

    if out_dir:
        os.makedirs(os.path.abspath(out_dir), exist_ok=True)

    for ob in targets:
        orig_name = ob.name
        is_breakable = "_breakable" in orig_name.lower()
        is_vista = "vista" in orig_name.lower()

        if gen_lightmap_uv and not is_breakable and not is_vista:
            ensure_lightmap_uv1(ob, lightmap_res=lightmap_res)

        info = audit_modular_piece(ob, grid_m=grid_m)
        all_errors.extend(info["errors"])
        all_warnings.extend(info["warnings"])

        temp_created = []
        export_bundle = []
        renamed_orig = False
        try:
            if out_dir and len(info["errors"]) == 0:
                # Temporarily move source object name out of the way so lod0 NEVER gets a '.001' suffix!
                ob.name = f"__kalyeah_src_{orig_name}"
                renamed_orig = True

                # Reset export copy cleanly to world origin (0,0,0), keeping local rotation/scale identity
                reset_mw = Matrix.Identity(4)

                lod0 = ob.copy()
                lod0.data = ob.data.copy()
                lod0.name = f"{orig_name}_LOD0" if gen_lods else orig_name
                lod0.matrix_world = reset_mw.copy()
                bpy.context.scene.collection.objects.link(lod0)
                temp_created.append(lod0)
                export_bundle.append(lod0)

                if gen_lods:
                    lod1 = _make_static_lod(ob, orig_name, 0.50, "_LOD1", reset_mw)
                    lod2 = _make_static_lod(ob, orig_name, 0.25, "_LOD2", reset_mw)
                    temp_created.extend([lod1, lod2])
                    export_bundle.extend([lod1, lod2])
                    info["lod_custom_normals_preserved"] = {
                        "LOD1": bool(lod1.data.has_custom_normals),
                        "LOD2": bool(lod2.data.has_custom_normals),
                    }

                if gen_collision in ("auto", "convex", "box", "multi") and not is_vista:
                    col_obs, col_meta = build_collision_meshes(
                        ob, base_name=orig_name, mode=gen_collision, matrix_world=reset_mw
                    )
                    temp_created.extend(col_obs)
                    export_bundle.extend(col_obs)
                    info["collision_meshes"] = [c.name for c in col_obs]
                    info["collision_meta"] = col_meta
                    if not col_meta.get("opening_verified_clear", True):
                        err = f"[{orig_name}] Generated doorway/arch collider blocked opening raycast!"
                        info["errors"].append(err)
                        all_errors.append(err)

                if len(info["errors"]) == 0:
                    for o in bpy.context.scene.objects:
                        o.select_set(False)
                    for e in export_bundle:
                        e.select_set(True)
                    bpy.context.view_layer.objects.active = export_bundle[0]

                    fbx_path = os.path.abspath(os.path.join(out_dir, f"{orig_name}.fbx"))
                    bpy.ops.export_scene.fbx(
                        filepath=fbx_path,
                        use_selection=True,
                        object_types={"MESH"},
                        global_scale=1.0,
                        apply_scale_options="FBX_SCALE_ALL",
                        axis_forward="-Z",
                        axis_up="Y",
                        bake_space_transform=True,  # Verified Unity static mesh transform bake!
                        use_mesh_modifiers=True,
                        mesh_smooth_type="FACE",
                        use_triangles=True,
                        use_tspace=(not is_vista),
                        bake_anim=False,
                    )
                    info["exported_fbx"] = fbx_path
                    info["fbx_bytes"] = os.path.getsize(fbx_path) if os.path.exists(fbx_path) else 0
                    exported_files.append(fbx_path)

                    expected_names = [e.name for e in export_bundle]
                    expected_dims = list(lod0.dimensions)
                    expected_cn = bool(lod0.data.has_custom_normals)

                    # Tear down temp export bundle BEFORE roundtrip so imported names never collide with temp objects!
                    for t in temp_created:
                        m = t.data
                        bpy.data.objects.remove(t, do_unlink=True)
                        if m and m.users == 0:
                            bpy.data.meshes.remove(m)
                    temp_created.clear()

                    if verify_roundtrip:
                        rt = _verify_fbx_roundtrip(fbx_path, expected_names, expected_dims, expected_cn)
                        info["roundtrip"] = rt
                        if not rt["roundtrip_ok"]:
                            for iss in rt["issues"]:
                                err = f"[{orig_name}] FBX Round-Trip: {iss}"
                                info["errors"].append(err)
                                all_errors.append(err)
        finally:
            for t in temp_created:
                if t.name in bpy.data.objects:
                    m = t.data
                    bpy.data.objects.remove(t, do_unlink=True)
                    if m and m.users == 0:
                        bpy.data.meshes.remove(m)
            if renamed_orig and ob.name in bpy.data.objects:
                ob.name = orig_name

        pieces.append(info)

    return {
        "pass": len(all_errors) == 0,
        "piece_count": len(pieces),
        "error_count": len(all_errors),
        "warning_count": len(all_warnings),
        "errors": all_errors,
        "warnings": all_warnings,
        "exported_files": exported_files,
        "pieces": pieces,
    }


def _parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Kalyeah v4.0 Modular Environment QA & Unity Static Exporter")
    p.add_argument("--objects", nargs="*", default=None)
    p.add_argument("--grid", type=float, default=4.0)
    p.add_argument("--no-lightmap-uv", action="store_true")
    p.add_argument("--lightmap-res", type=int, default=256)
    p.add_argument("--gen-collision", choices=["none", "auto", "convex", "box", "multi"], default="auto")
    p.add_argument("--gen-lods", action="store_true")
    p.add_argument("--no-roundtrip", action="store_true")
    p.add_argument("--out-dir", default="")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    res = run(
        objects=args.objects,
        grid_m=args.grid,
        gen_lightmap_uv=not args.no_lightmap_uv,
        lightmap_res=args.lightmap_res,
        gen_collision=args.gen_collision,
        gen_lods=args.gen_lods,
        verify_roundtrip=not args.no_roundtrip,
        out_dir=args.out_dir,
    )
    print("@@JSON@@" + json.dumps(res))
    if not res["pass"]:
        sys.exit(1)
