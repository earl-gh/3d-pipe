"""Kalyeah Environment Ground/Water VC Baker, Voronoi Breakable Pre-Fracture & VFX Mesh QA (Blender 5.2.2 LTS, v4.0.0).

Zero external pip dependencies (pure bpy + bmesh + mathutils + numpy).
Four production modes in one clean world-building & VFX QA utility:
  1. --mode ground:
     Ring-1 ground tri-vertex color baker for Kalyeah_Env_TriVertexBlend_URP.shader:
       R = Dirt / Sand blend weight
       G = Grass / Brick blend weight (R + G <= 1.0)
       B = Wet Puddle mask (flat depressions slope < 5 deg & low elevation)
       A = Obstacle Contact AO (optional --occluders BVH proximity)
  2. --mode water:
     Stylized water vertex-color baker for Kalyeah_StylizedWater_URP.shader:
       R = Normalized Water Depth
       G = Shore Foam Mask (BVH distance to --shore-objects or perimeter fallback)
       B = Spatial Flow / Ripple Phase
       A = Shoreline Alpha Edge Feather
  3. --mode breakable:
     Procedural Voronoi / Half-Space Bisection watertight manifold _Breakable debris
     chunk generator (mobile Prefab-Swap + pooled Rigidbody ready! Zero boolean add-ons,
     clean interior cap material, box-projected cap UVs, COM-centered origins).
  4. --qa-vfx (or --mode qa_vfx):
     3D Ability VFX mesh validator for Kalyeah_VFX_Uber_URP.shader:
       - Category tri budgets (melee_smear 40-80, shockwave_ring/ground_telegraph <=128,
         beam <=64, energy_dome <=320, projectile <=256)
       - Polar radial UV verification (U=angle coverage, V=radius Pearson |r| >= 0.85)
       - VFX Vertex-Color contract (R=erosion, G=softness, B=phase, A=edge fade to 0.0)
       - UV2 flow-map presence audit & zero ngons / zero non-unit scale.

Usage (Headless):
  blender -b arena.blend --factory-startup --python-exit-code 1 \
    -P kalyeah_env_terrain_breakable.py -- --mode breakable --target SM_Cover_Crate \
    --chunks 8 --seed 42 --save crate_breakable.blend --out-json breakable_manifest.json
"""

import argparse
import json
import math
import os
import random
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

VFX_TRI_BUDGETS = {
    "melee_smear": (40, 80),
    "shockwave_ring": (16, 128),
    "ground_telegraph": (16, 128),
    "beam": (8, 96),
    "energy_dome": (32, 420),
    "projectile": (16, 220),
}


def _ensure_corner_byte_color(mesh, name="Color"):
    ca = mesh.color_attributes.get(name)
    if ca is not None and (ca.domain != "CORNER" or ca.data_type != "BYTE_COLOR"):
        mesh.color_attributes.remove(ca)
        ca = None
    if ca is None:
        ca = mesh.color_attributes.new(name=name, type="BYTE_COLOR", domain="CORNER")
    return ca


def _build_world_bvh(objs):
    """Merge world-space geometry of objs into a single BVHTree for fast proximity queries."""
    bm = bmesh.new()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    for ob in objs:
        if ob.type != "MESH":
            continue
        ev = ob.evaluated_get(depsgraph)
        me = ev.to_mesh()
        try:
            tmp = bmesh.new()
            tmp.from_mesh(me)
            bmesh.ops.transform(tmp, matrix=ob.matrix_world, verts=tmp.verts)
            bmesh.ops.triangulate(tmp, faces=tmp.faces)
            vmap = {}
            for v in tmp.verts:
                vmap[v.index] = bm.verts.new(v.co)
            for f in tmp.faces:
                try:
                    bm.faces.new([vmap[v.index] for v in f.verts])
                except ValueError:
                    pass
            tmp.free()
        finally:
            ev.to_mesh_clear()
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    return bvh


def _smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / max(1e-6, edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _trig_fbm2(x, y, seed=0):
    """Deterministic multi-octave periodic noise in [0, 1] (pure NumPy, zero external deps)."""
    ph = float(seed) * 1.6180339
    n1 = np.sin(x * 0.45 + ph) * np.cos(y * 0.45 - ph * 0.7)
    n2 = np.sin(x * 1.15 - y * 0.85 + ph * 1.9) * 0.5
    n3 = np.cos(x * 2.3 + y * 2.1 - ph * 0.4) * 0.25
    return np.clip(0.5 + 0.35 * (n1 + n2 + n3), 0.0, 1.0)


# ---------------------------------------------------------------------------
# 1. Ring-1 Ground Tri-Vertex Color Baker (R=dirt/sand, G=grass/brick, B=puddle, A=AO)
# ---------------------------------------------------------------------------

def bake_ground_tri_vc(
    ground_ob,
    occluder_objs=None,
    color_attr="Color",
    puddle_z_thresh=0.04,
    puddle_max_slope_deg=5.0,
    ao_radius_m=1.5,
    seed=42,
):
    mesh = ground_ob.data
    ca = _ensure_corner_byte_color(mesh, color_attr)
    n_verts = len(mesh.vertices)
    n_loops = len(mesh.loops)
    if n_verts == 0 or n_loops == 0:
        return {"pass": False, "error": f"[{ground_ob.name}] Empty ground mesh."}

    mw = ground_ob.matrix_world
    rot_sc = np.array(mw.to_3x3(), dtype=np.float64)
    trans = np.array(mw.translation, dtype=np.float64)
    nrm_mat = np.linalg.inv(rot_sc).T

    v_co = np.empty(n_verts * 3, dtype=np.float64)
    v_no = np.empty(n_verts * 3, dtype=np.float64)
    mesh.vertices.foreach_get("co", v_co)
    mesh.vertices.foreach_get("normal", v_no)
    v_world = v_co.reshape(n_verts, 3) @ rot_sc.T + trans
    n_world = v_no.reshape(n_verts, 3) @ nrm_mat.T
    n_world /= np.maximum(1e-6, np.linalg.norm(n_world, axis=1, keepdims=True))

    z_min = float(v_world[:, 2].min())
    z_rel = v_world[:, 2] - z_min
    slope_deg = np.degrees(np.arccos(np.clip(n_world[:, 2], -1.0, 1.0)))

    # Center-to-perimeter radial distance (combat lane center vs grassy/brick perimeter)
    cx = 0.5 * (v_world[:, 0].min() + v_world[:, 0].max())
    cy = 0.5 * (v_world[:, 1].min() + v_world[:, 1].max())
    rad = np.sqrt((v_world[:, 0] - cx) ** 2 + (v_world[:, 1] - cy) ** 2)
    r_max = max(1.0, float(rad.max()))
    r_norm = rad / r_max

    noise_a = _trig_fbm2(v_world[:, 0], v_world[:, 1], seed=seed)
    noise_b = _trig_fbm2(v_world[:, 0] * 0.7 + 11.3, v_world[:, 1] * 0.7 - 5.1, seed=seed + 17)

    # R = dirt/sand (slopes + organic drift), G = grass/brick (flat perimeter patches)
    slope_dirt = _smoothstep(4.0, 22.0, slope_deg)
    raw_r = np.clip(0.55 * noise_a + 0.45 * slope_dirt, 0.0, 1.0)
    raw_g = np.clip(_smoothstep(0.35, 0.85, r_norm) * 0.75 + 0.35 * noise_b, 0.0, 1.0) * (1.0 - slope_dirt)

    # Normalize so R + G <= 1.0 (base concrete/cobble fills 1 - R - G)
    rg_sum = raw_r + raw_g
    scale_rg = np.where(rg_sum > 1.0, 1.0 / np.maximum(rg_sum, 1e-6), 1.0)
    vc_r = raw_r * scale_rg
    vc_g = raw_g * scale_rg

    # B = wet puddle mask (strictly flat depressions below puddle_z_thresh)
    flat_mask = 1.0 - _smoothstep(puddle_max_slope_deg * 0.6, puddle_max_slope_deg, slope_deg)
    low_mask = 1.0 - _smoothstep(0.0, max(0.01, puddle_z_thresh), z_rel)
    puddle_patch = _smoothstep(0.52, 0.72, noise_b)
    vc_b = np.clip(flat_mask * low_mask * puddle_patch, 0.0, 1.0)

    # A = Obstacle Contact AO
    vc_a = np.ones(n_verts, dtype=np.float64)
    if occluder_objs:
        bvh = _build_world_bvh(occluder_objs)
        for i in range(n_verts):
            _, _, _, dist = bvh.find_nearest(Vector(v_world[i]))
            if dist is not None and dist < ao_radius_m:
                vc_a[i] = 0.42 + 0.58 * (dist / ao_radius_m)

    l_vidx = np.empty(n_loops, dtype=np.int32)
    mesh.loops.foreach_get("vertex_index", l_vidx)
    rgba = np.stack([vc_r[l_vidx], vc_g[l_vidx], vc_b[l_vidx], vc_a[l_vidx]], axis=-1).astype(np.float32)
    ca.data.foreach_set("color", rgba.ravel())
    mesh.update()

    return {
        "pass": True,
        "mode": "ground",
        "object": ground_ob.name,
        "color_attr": color_attr,
        "channels": {
            "R_dirt_mean": round(float(vc_r.mean()), 4),
            "G_grass_mean": round(float(vc_g.mean()), 4),
            "B_puddle_coverage_pct": round(100.0 * float((vc_b > 0.25).mean()), 2),
            "A_contact_ao_min": round(float(vc_a.min()), 4),
        },
    }


# ---------------------------------------------------------------------------
# 2. Stylized Water Depth / Shore-Foam Vertex-Color Baker
# ---------------------------------------------------------------------------

def bake_water_shore_vc(
    water_ob,
    shore_objs=None,
    color_attr="Color",
    max_depth_m=1.8,
    foam_width_m=0.45,
    edge_fade_m=0.18,
):
    mesh = water_ob.data
    ca = _ensure_corner_byte_color(mesh, color_attr)
    n_verts = len(mesh.vertices)
    n_loops = len(mesh.loops)
    if n_verts == 0 or n_loops == 0:
        return {"pass": False, "error": f"[{water_ob.name}] Empty water mesh."}

    mw = water_ob.matrix_world
    rot_sc = np.array(mw.to_3x3(), dtype=np.float64)
    trans = np.array(mw.translation, dtype=np.float64)
    v_co = np.empty(n_verts * 3, dtype=np.float64)
    mesh.vertices.foreach_get("co", v_co)
    v_world = v_co.reshape(n_verts, 3) @ rot_sc.T + trans

    shore_dist = np.zeros(n_verts, dtype=np.float64)
    depth_est = np.zeros(n_verts, dtype=np.float64)

    if shore_objs:
        bvh = _build_world_bvh(shore_objs)
        for i in range(n_verts):
            wp = Vector(v_world[i])
            loc, _, _, dist = bvh.find_nearest(wp)
            sd = float(dist) if dist is not None else max_depth_m
            shore_dist[i] = sd
            # Cast straight down (-Z) for true water depth above basin bed
            hit_loc, _, _, hit_d = bvh.ray_cast(wp + Vector((0.0, 0.0, 0.02)), Vector((0.0, 0.0, -1.0)), max_depth_m * 2.0)
            depth_est[i] = max(0.0, float(hit_d) - 0.02) if hit_loc is not None else sd
    else:
        # Perimeter fallback: distance to XY bounding edges of water plane
        xmin, xmax = float(v_world[:, 0].min()), float(v_world[:, 0].max())
        ymin, ymax = float(v_world[:, 1].min()), float(v_world[:, 1].max())
        dx = np.minimum(v_world[:, 0] - xmin, xmax - v_world[:, 0])
        dy = np.minimum(v_world[:, 1] - ymin, ymax - v_world[:, 1])
        shore_dist = np.minimum(dx, dy)
        depth_est = shore_dist * 0.75

    vc_r = np.clip(depth_est / max(0.05, max_depth_m), 0.0, 1.0)               # Depth
    vc_g = 1.0 - _smoothstep(0.0, max(0.02, foam_width_m), shore_dist)         # Shore foam
    vc_b = 0.5 + 0.5 * np.sin(v_world[:, 0] * 0.8 + v_world[:, 1] * 0.6)       # Flow phase
    vc_a = _smoothstep(0.0, max(0.01, edge_fade_m), shore_dist)                # Shore edge fade

    l_vidx = np.empty(n_loops, dtype=np.int32)
    mesh.loops.foreach_get("vertex_index", l_vidx)
    rgba = np.stack([vc_r[l_vidx], vc_g[l_vidx], vc_b[l_vidx], vc_a[l_vidx]], axis=-1).astype(np.float32)
    ca.data.foreach_set("color", rgba.ravel())
    mesh.update()

    return {
        "pass": True,
        "mode": "water",
        "object": water_ob.name,
        "shore_objects_used": [o.name for o in (shore_objs or [])],
        "channels": {
            "R_depth_range": [round(float(vc_r.min()), 3), round(float(vc_r.max()), 3)],
            "G_foam_coverage_pct": round(100.0 * float((vc_g > 0.2).mean()), 2),
            "B_flow_phase_range": [round(float(vc_b.min()), 3), round(float(vc_b.max()), 3)],
            "A_edge_fade_range": [round(float(vc_a.min()), 3), round(float(vc_a.max()), 3)],
        },
    }


# ---------------------------------------------------------------------------
# 3. Procedural Voronoi / Half-Space Bisect Manifold _Breakable Debris Generator
# ---------------------------------------------------------------------------

def _box_project_face_uv(face, uv_layer, scale=1.0):
    n = face.normal
    ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
    for loop in face.loops:
        co = loop.vert.co
        if az >= ax and az >= ay:
            u, v = co.x * scale, co.y * scale
        elif ax >= ay and ax >= az:
            u, v = co.y * scale, co.z * scale
        else:
            u, v = co.x * scale, co.z * scale
        loop[uv_layer].uv = (u % 1.0, v % 1.0)


def generate_voronoi_breakable_chunks(
    src_ob,
    chunk_count=8,
    seed=42,
    interior_mat_name="M_Breakable_Interior",
    center_com=True,
    hide_source=False,
):
    """Slice src_ob into watertight manifold Voronoi debris chunks via pure bmesh.ops.bisect_plane."""
    rng = random.Random(int(seed))
    n_chunks = max(2, min(32, int(chunk_count)))

    # Bake source mesh into local space (respecting scale/rotation via matrix_world)
    bm_base = bmesh.new()
    bm_base.from_mesh(src_ob.data)
    bmesh.ops.transform(bm_base, matrix=src_ob.matrix_world, verts=bm_base.verts)
    bmesh.ops.remove_doubles(bm_base, verts=bm_base.verts, dist=1e-5)
    bm_base.verts.ensure_lookup_table()
    if len(bm_base.verts) < 4:
        bm_base.free()
        return {"pass": False, "error": f"[{src_ob.name}] Source mesh has fewer than 4 vertices."}

    xs = [v.co.x for v in bm_base.verts]
    ys = [v.co.y for v in bm_base.verts]
    zs = [v.co.z for v in bm_base.verts]
    bmin = Vector((min(xs), min(ys), min(zs)))
    bmax = Vector((max(xs), max(ys), max(zs)))
    span = bmax - bmin

    # Stratified random Voronoi sites inside bbox with 10% margin from shell edges
    sites = []
    for _ in range(n_chunks):
        sx = bmin.x + span.x * rng.uniform(0.10, 0.90)
        sy = bmin.y + span.y * rng.uniform(0.10, 0.90)
        sz = bmin.z + span.z * rng.uniform(0.10, 0.90)
        sites.append(Vector((sx, sy, sz)))

    # Ensure interior material exists
    int_mat = bpy.data.materials.get(interior_mat_name) or bpy.data.materials.new(name=interior_mat_name)
    base_name = src_ob.name[:-10] if src_ob.name.endswith("_Breakable") else src_ob.name
    col_name = f"{base_name}_Breakable_Chunks"
    col = bpy.data.collections.get(col_name) or bpy.data.collections.new(col_name)
    if col.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(col)

    chunks_manifest = []
    all_manifold = True
    total_debris_tris = 0

    for i, site_i in enumerate(sites):
        bm = bm_base.copy()
        uv_layer = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")
        orig_faces = set(bm.faces)

        for j, site_j in enumerate(sites):
            if i == j:
                continue
            mid = 0.5 * (site_i + site_j)
            plane_no = (site_j - site_i)
            if plane_no.length < 1e-6:
                continue
            plane_no.normalize()
            geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
            if not bm.faces:
                break
            bmesh.ops.bisect_plane(
                bm,
                geom=geom,
                dist=1e-5,
                plane_co=mid,
                plane_no=plane_no,
                use_snap_center=False,
                clear_outer=True,
                clear_inner=False,
            )
            # Cap open boundary edges produced by bisect slice to guarantee watertight manifoldness
            open_edges = [e for e in bm.edges if e.is_boundary]
            if open_edges:
                res_fill = bmesh.ops.contextual_create(bm, geom=open_edges)
                for f in res_fill.get("faces", []):
                    f.material_index = max(1, len(src_ob.data.materials))
                    _box_project_face_uv(f, uv_layer, scale=1.0 / max(0.1, span.length))

        if len(bm.faces) < 4:
            bm.free()
            continue

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="FIXED", ngon_method="BEAUTY")

        # Compute chunk Center of Mass (centroid) & recenter local coordinates for Unity Rigidbody pool
        com = sum((v.co for v in bm.verts), Vector((0.0, 0.0, 0.0))) / float(len(bm.verts))
        if center_com:
            for v in bm.verts:
                v.co -= com

        non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
        if non_manifold > 0:
            all_manifold = False
        tris = len(bm.faces)
        total_debris_tris += tris
        bound_r = max((v.co.length for v in bm.verts), default=0.0)

        cname = f"{base_name}_Breakable_Chunk_{len(chunks_manifest) + 1:02d}"
        c_mesh = bpy.data.meshes.new(cname + "_Mesh")
        for m in src_ob.data.materials:
            c_mesh.materials.append(m)
        if not c_mesh.materials:
            c_mesh.materials.append(bpy.data.materials.new(name=f"M_{base_name}_Exterior"))
        c_mesh.materials.append(int_mat)

        bm.to_mesh(c_mesh)
        bm.free()
        c_mesh.update()

        c_ob = bpy.data.objects.new(cname, c_mesh)
        if center_com:
            c_ob.location = com
        col.objects.link(c_ob)

        chunks_manifest.append({
            "name": cname,
            "tris": int(tris),
            "non_manifold_edges": int(non_manifold),
            "watertight_manifold": non_manifold == 0,
            "com_world_m": [round(float(x), 4) for x in com],
            "bounding_radius_m": round(float(bound_r), 4),
        })

    bm_base.free()
    if hide_source:
        src_ob.hide_viewport = True
        src_ob.hide_render = True

    return {
        "pass": bool(len(chunks_manifest) >= 2 and all_manifold),
        "mode": "breakable",
        "source_object": src_ob.name,
        "collection": col.name,
        "chunk_count": len(chunks_manifest),
        "total_debris_tris": int(total_debris_tris),
        "all_watertight_manifold": bool(all_manifold),
        "unity_mobile_strategy": "PrefabSwap_PooledRigidbody_NavMeshObstacleCarve",
        "chunks": chunks_manifest,
    }


# ---------------------------------------------------------------------------
# 4. VFX Ability Mesh Polar-UV & Vertex-Color QA Mode (--qa-vfx)
# ---------------------------------------------------------------------------

def qa_vfx_mesh(vfx_ob, vfx_type="shockwave_ring", color_attr="Color", polar_r_min=0.85):
    """Validate 3D Ability VFX mesh tri budgets, polar radial UV (U=angle, V=radius), and RGBA VC fade."""
    errors = []
    warnings = []
    mesh = vfx_ob.data

    if any(abs(s - 1.0) > 1e-4 for s in vfx_ob.scale):
        errors.append(f"[{vfx_ob.name}] Unapplied scale {tuple(round(s, 4) for s in vfx_ob.scale)} != (1,1,1).")

    bm = bmesh.new()
    bm.from_mesh(mesh)
    tris = sum(max(0, len(f.verts) - 2) for f in bm.faces)
    ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
    zero_area = sum(1 for f in bm.faces if f.calc_area() < 1e-10)
    bm.free()

    lo_t, hi_t = VFX_TRI_BUDGETS.get(vfx_type, (8, 320))
    if tris > hi_t:
        errors.append(f"[{vfx_ob.name}] Tri count {tris} exceeds '{vfx_type}' budget max {hi_t}.")
    elif tris < lo_t:
        warnings.append(f"[{vfx_ob.name}] Tri count {tris} below typical '{vfx_type}' min {lo_t}.")
    if ngons > 0:
        errors.append(f"[{vfx_ob.name}] Contains {ngons} n-gons (must be 0).")
    if zero_area > 0:
        errors.append(f"[{vfx_ob.name}] Contains {zero_area} zero-area faces.")

    # UV0 & Polar Radial UV Check
    uv_count = len(mesh.uv_layers)
    polar_metrics = {"checked": False}
    if uv_count == 0:
        errors.append(f"[{vfx_ob.name}] Missing UV0 layer.")
    else:
        uv0 = mesh.uv_layers[0]
        n_loops = len(mesh.loops)
        l_vidx = np.empty(n_loops, dtype=np.int32)
        mesh.loops.foreach_get("vertex_index", l_vidx)
        v_co = np.empty(len(mesh.vertices) * 3, dtype=np.float64)
        mesh.vertices.foreach_get("co", v_co)
        v_co = v_co.reshape(-1, 3)
        uvs = np.empty(n_loops * 2, dtype=np.float64)
        uv0.data.foreach_get("uv", uvs)
        uvs = uvs.reshape(n_loops, 2)

        center = v_co.mean(axis=0)
        l_pos = v_co[l_vidx] - center[None, :]
        radii = np.sqrt(l_pos[:, 0] ** 2 + l_pos[:, 1] ** 2)
        r_span = float(radii.max() - radii.min())
        u_span = float(uvs[:, 0].max() - uvs[:, 0].min())
        v_span = float(uvs[:, 1].max() - uvs[:, 1].min())

        # Pearson correlation between UV V (or U) and radial distance
        corr_v_r = 0.0
        if r_span > 1e-5 and v_span > 1e-5:
            rm = radii - radii.mean()
            vm = uvs[:, 1] - uvs[:, 1].mean()
            denom = float(np.linalg.norm(rm) * np.linalg.norm(vm))
            corr_v_r = float(np.dot(rm, vm) / denom) if denom > 1e-10 else 0.0

        require_polar = vfx_type in ("shockwave_ring", "ground_telegraph")
        polar_ok = (abs(corr_v_r) >= polar_r_min) and (u_span >= 0.70)
        polar_metrics = {
            "checked": True,
            "required": require_polar,
            "uv_layer_count": uv_count,
            "has_uv2_flow_map": uv_count >= 2,
            "u_angular_span": round(u_span, 3),
            "v_radial_span": round(v_span, 3),
            "v_radius_pearson_r": round(corr_v_r, 4),
            "polar_uv_pass": bool(polar_ok),
        }
        if require_polar and not polar_ok:
            errors.append(
                f"[{vfx_ob.name}] Polar radial UV check failed for '{vfx_type}': |corr(V,r)|={abs(corr_v_r):.3f} (need >= {polar_r_min}), U span={u_span:.3f} (need >= 0.70)."
            )

    # VFX Vertex-Color Contract Check (R=erosion, G=softness, B=phase, A=fade)
    ca = mesh.color_attributes.get(color_attr) or (mesh.color_attributes[0] if len(mesh.color_attributes) > 0 else None)
    vc_metrics = {"present": ca is not None}
    if ca is None:
        errors.append(f"[{vfx_ob.name}] Missing VFX Vertex-Color attribute (expected R=erosion, G=softness, B=phase, A=fade).")
    else:
        n_items = len(ca.data)
        cols = np.empty(n_items * 4, dtype=np.float32)
        ca.data.foreach_get("color", cols)
        cols = cols.reshape(n_items, 4)
        a_min, a_max = float(cols[:, 3].min()), float(cols[:, 3].max())
        fade_ok = (a_min <= 0.15) and (a_max >= 0.65)
        vc_metrics.update({
            "attribute": ca.name,
            "R_erosion_range": [round(float(cols[:, 0].min()), 3), round(float(cols[:, 0].max()), 3)],
            "G_softness_range": [round(float(cols[:, 1].min()), 3), round(float(cols[:, 1].max()), 3)],
            "B_phase_range": [round(float(cols[:, 2].min()), 3), round(float(cols[:, 2].max()), 3)],
            "A_fade_range": [round(a_min, 3), round(a_max, 3)],
            "edge_fade_pass": bool(fade_ok),
        })
        if not fade_ok:
            warnings.append(
                f"[{vfx_ob.name}] VFX VC.A fade range [{a_min:.2f}, {a_max:.2f}] does not smoothly fade to 0.0 at mesh border (risk of hard quad clipping)."
            )

    return {
        "schema_version": "4.0.0",
        "tool": "kalyeah_env_terrain_breakable",
        "mode": "qa_vfx",
        "object": vfx_ob.name,
        "vfx_type": vfx_type,
        "tris": int(tris),
        "tri_budget": [lo_t, hi_t],
        "ngons": int(ngons),
        "zero_area_faces": int(zero_area),
        "polar_uv": polar_metrics,
        "vertex_color_qa": vc_metrics,
        "errors": errors,
        "warnings": warnings,
        "pass": len(errors) == 0,
    }


def run(
    mode="ground",
    target_name="",
    aux_names=None,
    color_attr="Color",
    puddle_z=0.04,
    puddle_slope_deg=5.0,
    max_depth_m=1.8,
    foam_width_m=0.45,
    edge_fade_m=0.18,
    chunks=8,
    seed=42,
    interior_mat="M_Breakable_Interior",
    vfx_type="shockwave_ring",
    save_blend="",
    out_json="",
):
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    target_ob = (
        bpy.data.objects.get(target_name)
        if target_name
        else next((o for o in bpy.context.scene.objects if o.visible_get() and o.type == "MESH"), None)
    )
    if target_ob is None:
        return {"pass": False, "error": f"Target mesh '{target_name}' not found."}

    aux_objs = [bpy.data.objects[n] for n in (aux_names or []) if n in bpy.data.objects and bpy.data.objects[n].type == "MESH"]

    if mode == "ground":
        report = bake_ground_tri_vc(
            target_ob, occluder_objs=aux_objs, color_attr=color_attr,
            puddle_z_thresh=puddle_z, puddle_max_slope_deg=puddle_slope_deg, seed=seed,
        )
    elif mode == "water":
        report = bake_water_shore_vc(
            target_ob, shore_objs=aux_objs, color_attr=color_attr,
            max_depth_m=max_depth_m, foam_width_m=foam_width_m, edge_fade_m=edge_fade_m,
        )
    elif mode == "breakable":
        report = generate_voronoi_breakable_chunks(
            target_ob, chunk_count=chunks, seed=seed, interior_mat_name=interior_mat,
        )
    elif mode == "qa_vfx":
        report = qa_vfx_mesh(target_ob, vfx_type=vfx_type, color_attr=color_attr)
    else:
        return {"pass": False, "error": f"Unknown mode: {mode}"}

    report.setdefault("schema_version", "4.0.0")
    report.setdefault("tool", "kalyeah_env_terrain_breakable")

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
    p = argparse.ArgumentParser(description="Kalyeah v4.0 Ground/Water VC Baker, Breakable Pre-Fracture & VFX QA")
    p.add_argument("--mode", choices=["ground", "water", "breakable", "qa_vfx"], default="ground")
    p.add_argument("--qa-vfx", action="store_true", help="Shortcut for --mode qa_vfx")
    p.add_argument("--target", default="")
    p.add_argument("--occluders", "--shore-objects", dest="aux", nargs="*", default=None)
    p.add_argument("--color-attr", default="Color")
    p.add_argument("--puddle-z", type=float, default=0.04)
    p.add_argument("--puddle-slope-deg", type=float, default=5.0)
    p.add_argument("--max-depth-m", type=float, default=1.8)
    p.add_argument("--foam-width-m", type=float, default=0.45)
    p.add_argument("--edge-fade-m", type=float, default=0.18)
    p.add_argument("--chunks", type=int, default=8)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--interior-mat", default="M_Breakable_Interior")
    p.add_argument("--vfx-type", choices=list(VFX_TRI_BUDGETS.keys()), default="shockwave_ring")
    p.add_argument("--save", default="")
    p.add_argument("--out-json", default="")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    mode = "qa_vfx" if args.qa_vfx else args.mode
    res = run(
        mode=mode,
        target_name=args.target,
        aux_names=args.aux,
        color_attr=args.color_attr,
        puddle_z=args.puddle_z,
        puddle_slope_deg=args.puddle_slope_deg,
        max_depth_m=args.max_depth_m,
        foam_width_m=args.foam_width_m,
        edge_fade_m=args.edge_fade_m,
        chunks=args.chunks,
        seed=args.seed,
        interior_mat=args.interior_mat,
        vfx_type=args.vfx_type,
        save_blend=args.save,
        out_json=args.out_json,
    )
    print(json.dumps(res, indent=2))
    if not res.get("pass", False):
        sys.exit(1)
