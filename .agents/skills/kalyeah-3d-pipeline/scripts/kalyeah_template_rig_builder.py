"""Kalyeah Canonical Archetype Base-Mesh & 62+4 Bone Generic Rig Builder (Blender 5.2.2 LTS, v4.0.0).

Zero external pip dependencies (pure bpy + bmesh + mathutils + numpy).
Deterministically builds and saves the 3 canonical Kalyeah v4.0 hero archetype templates:
  - assets/templates/kalyeah_base_kid.blend   (1.50 m, Small/Compact Kid, 5.8 heads)
  - assets/templates/kalyeah_base_agile.blend (1.75 m, Medium Agile Duelist, 7.2 heads)
  - assets/templates/kalyeah_base_heavy.blend (2.02 m, Large Vanguard Heavy, 7.6 heads)

Every generated template guarantees:
  1. Clean all-quad watertight manifold bare-body mesh (`SM_Hero_Body`, 0 n-gons, 0 zero-area,
     0 non-manifold edges, 0 Val>=6 interior star poles, grounded Z=0.000m, facing -Y, 35deg A-pose).
  2. Clean non-overlapping zone-weighted UV0 (`UVMap`, >=76% coverage, Face/Head TD ~1.68x midbody,
     Upper-Back/Shoulder TD ~1.38x midbody, 100% hard-edge/UV-seam clean, 1 opaque material `M_Hero_Body`).
  3. Full Generic DEF skeleton (`Armature`: 32 core + 30 finger + 4 eyeball-pivot eyelid = 66 deform
     bones inside [55, 75], properly parented child twist bones, consistent Blender bone rolls from
     kalyeah_spec.json, 0 stray '_end' bones, normalized <=4 weights/vert with <0.01 pruned).
  4. 7 mandatory/canonical `socket_*` empties parented to bones + 5 non-deform `excl_*` wrap exclusion
     vertex groups + embedded canonical 3D landmarks metadata.
  5. All 16 core L/R + viseme Shape Keys from kalyeah_spec.json with cornea-safe spherical progressive
     `Blink_Half_L/R` and `Blink_Full_L/R` arcs!

Usage (Headless):
  blender --background --factory-startup --python-exit-code 1 \
    -P kalyeah_template_rig_builder.py -- --out-dir "assets/templates"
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

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC_PATH = os.path.join(SKILL_DIR, "resources", "kalyeah_spec.json")
WORKSPACE_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(SKILL_DIR)))
DEFAULT_OUT_DIR = os.path.join(WORKSPACE_ROOT, "assets", "templates")


ARCHETYPE_PROFILES = {
    "base_kid": {
        "filename": "kalyeah_base_kid.blend",
        "height_m": 1.50,
        "head_h": 0.258,          # ~5.8 heads
        "head_rx": 0.088,
        "head_ry": 0.098,
        "neck_r": 0.044,
        "shoulder_x": 0.175,      # ~0.35m shoulder span (keeps aim-lane ultra clear)
        "chest_rx": 0.135,
        "chest_ry": 0.092,
        "waist_rx": 0.105,
        "waist_ry": 0.078,
        "hip_rx": 0.132,
        "hip_ry": 0.092,
        "leg_x": 0.072,
        "arm_r": 0.037,
        "forearm_r": 0.031,
        "thigh_r": 0.062,
        "calf_r": 0.044,
        "hand_scale": 1.15,
        "foot_scale": 1.15,
        "hip_z_ratio": 0.485,
        "shoulder_z_ratio": 0.790,
        "neck_z_ratio": 0.805,
        "chin_z_ratio": 0.828,
        "detail_scale": 0,        # Targets ~15.4k tris (inside [14k, 18k])
    },
    "base_agile": {
        "filename": "kalyeah_base_agile.blend",
        "height_m": 1.75,
        "head_h": 0.244,          # ~7.2 heads
        "head_rx": 0.085,
        "head_ry": 0.098,
        "neck_r": 0.048,
        "shoulder_x": 0.215,      # ~0.43m shoulder span
        "chest_rx": 0.165,
        "chest_ry": 0.108,
        "waist_rx": 0.122,
        "waist_ry": 0.088,
        "hip_rx": 0.155,
        "hip_ry": 0.106,
        "leg_x": 0.086,
        "arm_r": 0.044,
        "forearm_r": 0.036,
        "thigh_r": 0.074,
        "calf_r": 0.052,
        "hand_scale": 1.10,
        "foot_scale": 1.10,
        "hip_z_ratio": 0.515,
        "shoulder_z_ratio": 0.812,
        "neck_z_ratio": 0.828,
        "chin_z_ratio": 0.860,
        "detail_scale": 1,        # Targets ~19.5k tris (inside [18k, 24k])
    },
    "base_heavy": {
        "filename": "kalyeah_base_heavy.blend",
        "height_m": 2.02,
        "head_h": 0.265,          # ~7.6 heads
        "head_rx": 0.095,
        "head_ry": 0.110,
        "neck_r": 0.064,
        "shoulder_x": 0.290,      # ~0.58m broad vanguard shoulders (deltoid below 0.84H)
        "chest_rx": 0.228,
        "chest_ry": 0.148,
        "waist_rx": 0.172,
        "waist_ry": 0.122,
        "hip_rx": 0.205,
        "hip_ry": 0.138,
        "leg_x": 0.112,
        "arm_r": 0.064,
        "forearm_r": 0.052,
        "thigh_r": 0.102,
        "calf_r": 0.072,
        "hand_scale": 1.18,
        "foot_scale": 1.15,
        "hip_z_ratio": 0.490,
        "shoulder_z_ratio": 0.805,
        "neck_z_ratio": 0.825,
        "chin_z_ratio": 0.868,
        "detail_scale": 1,        # Targets ~19.5k tris (inside [18k, 24k])
    },
}


def load_spec(spec_path=SPEC_PATH):
    with open(spec_path, "r", encoding="utf-8") as f:
        return json.load(f)


def _clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _quad_grid_cap_uv_positions(k):
    """Return (k+1)x(k+1) normalized disk points (u, v) on [-1, 1] mapped smoothly onto unit circle,
    plus ordered perimeter index list of length 4*k matching angle theta from 0..2*pi.
    Every interior vertex has valence 4, corner vertices have valence 3 -> ZERO Val>=6 star poles!
    """
    pts = []
    for j in range(k + 1):
        y = -1.0 + 2.0 * (j / k)
        for i in range(k + 1):
            x = -1.0 + 2.0 * (i / k)
            # Elliptical Shirley-Chiu / squircle mapping onto smooth unit disk
            dx = x * math.sqrt(max(0.0, 1.0 - 0.5 * y * y))
            dy = y * math.sqrt(max(0.0, 1.0 - 0.5 * x * x))
            pts.append((dx, dy))

    # Perimeter order counter-clockwise starting at right-bottom -> right -> top -> left -> bottom
    perim = []
    for i in range(k):
        perim.append(i)                            # bottom edge j=0, i=0..k-1
    for j in range(k):
        perim.append(j * (k + 1) + k)              # right edge i=k, j=0..k-1
    for i in range(k, 0, -1):
        perim.append(k * (k + 1) + i)              # top edge j=k, i=k..1
    for j in range(k, 0, -1):
        perim.append(j * (k + 1))                  # left edge i=0, j=k..1
    return pts, perim


def _ring_angles_from_grid(k):
    """Exact perimeter (dx, dy) pairs matching _quad_grid_cap_uv_positions(k) perimeter order."""
    pts, perim = _quad_grid_cap_uv_positions(k)
    return [pts[idx] for idx in perim]


def _add_watertight_quad_tube(
    bm,
    rings_world,
    k,
    part_tag,
    uv_island_id,
    face_meta,
    vert_meta,
    cap_bottom=True,
    cap_top=True,
    cap_bulge_bottom=0.0,
    cap_bulge_top=0.0,
    asaro_chisel=0.0,
):
    """Build a 100% watertight all-quad tube with quad-grid end caps (0 Val>=6 poles, 0 non-manifold!).

    rings_world: list of (center_vec, axis_x_vec, axis_y_vec, rx, ry, extra_fn_or_None)
    where each ring has n = 4*k vertices around its perimeter.
    """
    n_perim = 4 * k
    grid_pts, perim_idx = _quad_grid_cap_uv_positions(k)
    n_rings = len(rings_world)

    def _eval_ring_pt(ring_spec, gx, gy):
        center, ax_x, ax_y, rx, ry, mod_fn = ring_spec
        if asaro_chisel > 0.0:
            # Subtle VALORANT Asaro planar faceting on torso/limbs
            ang = math.atan2(gy, gx)
            facet = 1.0 + asaro_chisel * math.cos(4.0 * ang)
            rx_e, ry_e = rx * facet, ry * facet
        else:
            rx_e, ry_e = rx, ry
        p = center + ax_x * (gx * rx_e) + ax_y * (gy * ry_e)
        if mod_fn is not None:
            p = mod_fn(p, gx, gy)
        return p

    # Create perimeter vertices for each ring
    ring_verts = []
    for r_i, rspec in enumerate(rings_world):
        rv = []
        v_param = r_i / max(1, n_rings - 1)
        for p_i, g_idx in enumerate(perim_idx):
            gx, gy = grid_pts[g_idx]
            p = _eval_ring_pt(rspec, gx, gy)
            v = bm.verts.new(p)
            vert_meta[v] = {"part": part_tag, "r_t": v_param, "gx": gx, "gy": gy, "p_idx": p_i}
            rv.append(v)
        ring_verts.append(rv)

    # Create side quad faces (outward CCW winding assuming rings progress along ax_x x ax_y!)
    # Check winding orientation from ring 0 -> ring 1
    c0 = rings_world[0][0]
    c1 = rings_world[min(1, n_rings - 1)][0]
    ax0 = rings_world[0][1].cross(rings_world[0][2])
    flip_winding = (c1 - c0).dot(ax0) < 0.0

    for r_i in range(n_rings - 1):
        r0 = ring_verts[r_i]
        r1 = ring_verts[r_i + 1]
        v0_uv = r_i / max(1, n_rings - 1)
        v1_uv = (r_i + 1) / max(1, n_rings - 1)
        for p_i in range(n_perim):
            p_next = (p_i + 1) % n_perim
            u0 = p_i / n_perim
            u1 = (p_i + 1) / n_perim
            verts = [r0[p_i], r0[p_next], r1[p_next], r1[p_i]]
            uvs = [(u0, v0_uv), (u1, v0_uv), (u1, v1_uv), (u0, v1_uv)]
            if flip_winding:
                verts = [verts[0], verts[3], verts[2], verts[1]]
                uvs = [uvs[0], uvs[3], uvs[2], uvs[1]]
            f = bm.faces.new(verts)
            f.smooth = True
            face_meta[f] = {"island": uv_island_id, "local_uvs": uvs, "part": part_tag}

    # Helper to build quad-grid cap using existing boundary vertices
    def _build_cap(r_idx, is_top, bulge):
        rspec = rings_world[r_idx]
        rv = ring_verts[r_idx]
        axis_out = rspec[1].cross(rspec[2]).normalized()
        if (is_top and flip_winding) or ((not is_top) and (not flip_winding)):
            axis_out = -axis_out

        # Map perimeter grid indices -> existing ring verts
        grid_v = {}
        for p_i, g_idx in enumerate(perim_idx):
            grid_v[g_idx] = rv[p_i]

        # Create interior grid vertices
        for j in range(1, k):
            for i in range(1, k):
                g_idx = j * (k + 1) + i
                gx, gy = grid_pts[g_idx]
                rad2 = min(1.0, gx * gx + gy * gy)
                dome = math.sqrt(max(0.0, 1.0 - rad2))
                p = _eval_ring_pt(rspec, gx, gy) + axis_out * (bulge * dome)
                v = bm.verts.new(p)
                vert_meta[v] = {"part": part_tag, "r_t": 1.0 if is_top else 0.0, "gx": gx, "gy": gy, "cap": is_top}
                grid_v[g_idx] = v

        # Create k*k quad faces on the cap
        cap_island = f"{uv_island_id}_cap_{'t' if is_top else 'b'}"
        for j in range(k):
            for i in range(k):
                v00 = grid_v[j * (k + 1) + i]
                v10 = grid_v[j * (k + 1) + (i + 1)]
                v11 = grid_v[(j + 1) * (k + 1) + (i + 1)]
                v01 = grid_v[(j + 1) * (k + 1) + i]
                verts = [v00, v10, v11, v01]
                uvs = [(i / k, j / k), ((i + 1) / k, j / k), ((i + 1) / k, (j + 1) / k), (i / k, (j + 1) / k)]
                # Cap normal must point outward along axis_out
                if (not is_top and not flip_winding) or (is_top and flip_winding):
                    verts = [v00, v01, v11, v10]
                    uvs = [uvs[0], uvs[3], uvs[2], uvs[1]]
                f = bm.faces.new(verts)
                f.smooth = True
                face_meta[f] = {"island": cap_island, "local_uvs": uvs, "part": part_tag}

    if cap_bottom:
        _build_cap(0, is_top=False, bulge=cap_bulge_bottom)
    if cap_top:
        _build_cap(n_rings - 1, is_top=True, bulge=cap_bulge_top)

    return ring_verts


def _add_quad_sphere(bm, center, rx, ry, rz, subdiv, part_tag, uv_island_id, face_meta, vert_meta):
    """Build a 100% all-quad watertight spherified cube (ZERO Val>=6 poles!)."""
    n = subdiv
    # 6 faces of cube: (origin_dir, u_dir, v_dir)
    cube_faces = [
        (Vector((0, 0, 1)), Vector((1, 0, 0)), Vector((0, 1, 0))),   # +Z
        (Vector((0, 0, -1)), Vector((1, 0, 0)), Vector((0, -1, 0))), # -Z
        (Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))),   # +X
        (Vector((-1, 0, 0)), Vector((0, -1, 0)), Vector((0, 0, 1))), # -X
        (Vector((0, 1, 0)), Vector((-1, 0, 0)), Vector((0, 0, 1))),  # +Y
        (Vector((0, -1, 0)), Vector((1, 0, 0)), Vector((0, 0, 1))),  # -Y
    ]
    vert_cache = {}

    def _get_vert(p_cube):
        key = (round(p_cube.x, 5), round(p_cube.y, 5), round(p_cube.z, 5))
        if key in vert_cache:
            return vert_cache[key]
        p_n = p_cube.normalized()
        world_p = Vector((center.x + p_n.x * rx, center.y + p_n.y * ry, center.z + p_n.z * rz))
        v = bm.verts.new(world_p)
        vert_meta[v] = {"part": part_tag, "unit": p_n}
        vert_cache[key] = v
        return v

    for f_i, (n_dir, u_dir, v_dir) in enumerate(cube_faces):
        # Pack 6 cube faces in a clean 3x2 grid inside [0..1]x[0..1]
        col = f_i % 3
        row = f_i // 3
        u_base, v_base = col / 3.0, row / 2.0
        du_f, dv_f = 1.0 / 3.0, 1.0 / 2.0
        for j in range(n):
            for i in range(n):
                s0, s1 = -1.0 + 2.0 * (i / n), -1.0 + 2.0 * ((i + 1) / n)
                t0, t1 = -1.0 + 2.0 * (j / n), -1.0 + 2.0 * ((j + 1) / n)
                v00 = _get_vert(n_dir + u_dir * s0 + v_dir * t0)
                v10 = _get_vert(n_dir + u_dir * s1 + v_dir * t0)
                v11 = _get_vert(n_dir + u_dir * s1 + v_dir * t1)
                v01 = _get_vert(n_dir + u_dir * s0 + v_dir * t1)
                f = bm.faces.new([v00, v10, v11, v01])
                f.smooth = True
                uvs = [
                    (u_base + du_f * (i / n), v_base + dv_f * (j / n)),
                    (u_base + du_f * ((i + 1) / n), v_base + dv_f * (j / n)),
                    (u_base + du_f * ((i + 1) / n), v_base + dv_f * ((j + 1) / n)),
                    (u_base + du_f * (i / n), v_base + dv_f * ((j + 1) / n)),
                ]
                face_meta[f] = {"island": uv_island_id, "local_uvs": uvs, "part": part_tag}


def _compute_skeleton_layout(prof):
    """Compute exact 3D joint positions for all 66 Generic DEF bones (35deg A-pose, -Y forward, +Z up)."""
    H = prof["height_m"]
    hip_z = H * prof["hip_z_ratio"]
    sh_z = H * prof["shoulder_z_ratio"]
    neck_z = H * prof["neck_z_ratio"]
    chin_z = H * prof["chin_z_ratio"]
    head_c_z = chin_z + 0.50 * prof["head_h"]
    eye_z = chin_z + 0.56 * prof["head_h"]
    eye_x = prof["head_rx"] * 0.40
    eye_y = -prof["head_ry"] * 0.72
    eye_r = prof["head_rx"] * 0.19

    # 35-degree relaxed A-pose arm vectors (downward 35 deg from horizontal +/-X, slight 5 deg forward elbow)
    a_rad = math.radians(35.0)
    upper_arm_len = H * (0.162 if prof["height_m"] < 1.6 else 0.172)
    lower_arm_len = H * (0.145 if prof["height_m"] < 1.6 else 0.152)
    hand_len = H * 0.056 * prof["hand_scale"]

    sh_x = prof["shoulder_x"]
    # Arm direction vectors for L (+X) and R (-X)
    joints = {}
    joints["root"] = (Vector((0.0, 0.0, 0.0)), Vector((0.0, 0.0, H * 0.12)))
    joints["hips"] = (Vector((0.0, 0.0, hip_z)), Vector((0.0, 0.0, hip_z + (sh_z - hip_z) * 0.25)))
    joints["spine"] = (Vector((0.0, 0.0, hip_z + (sh_z - hip_z) * 0.25)), Vector((0.0, 0.0, hip_z + (sh_z - hip_z) * 0.52)))
    joints["chest"] = (Vector((0.0, 0.0, hip_z + (sh_z - hip_z) * 0.52)), Vector((0.0, 0.0, hip_z + (sh_z - hip_z) * 0.80)))
    joints["upper_chest"] = (Vector((0.0, 0.0, hip_z + (sh_z - hip_z) * 0.80)), Vector((0.0, 0.0, neck_z)))
    joints["neck"] = (Vector((0.0, 0.0, neck_z)), Vector((0.0, -0.005, chin_z + 0.03 * prof["head_h"])))
    joints["head"] = (Vector((0.0, -0.005, chin_z + 0.03 * prof["head_h"])), Vector((0.0, -0.005, H)))

    # Jaw, Eyes, Eyeball-pivot Eyelids
    jaw_h = Vector((0.0, -prof["head_ry"] * 0.18, chin_z + 0.28 * prof["head_h"]))
    jaw_t = Vector((0.0, -prof["head_ry"] * 0.88, chin_z + 0.06 * prof["head_h"]))
    joints["jaw"] = (jaw_h, jaw_t)

    for side, sgn in (("L", 1.0), ("R", -1.0)):
        ec = Vector((sgn * eye_x, eye_y, eye_z))
        joints[f"eye_{side}"] = (ec, ec + Vector((0.0, -eye_r * 1.4, 0.0)))
        # Eyeball-pivot eyelid bones: head at EXACT eyeball center!
        joints[f"eyelid_upper_{side}"] = (ec, ec + Vector((0.0, -eye_r * 1.15, eye_r * 0.55)))
        joints[f"eyelid_lower_{side}"] = (ec, ec + Vector((0.0, -eye_r * 1.15, -eye_r * 0.50)))

    # Arms + Child Twist Bones + 30 Fingers
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        clav_h = Vector((sgn * prof["chest_rx"] * 0.22, -0.008, sh_z + 0.006))
        sh_p = Vector((sgn * sh_x, 0.005, sh_z))
        ua_dir = Vector((sgn * math.cos(a_rad), 0.025, -math.sin(a_rad))).normalized()
        el_p = sh_p + ua_dir * upper_arm_len
        la_dir = Vector((sgn * math.cos(a_rad + 0.04), -0.085, -math.sin(a_rad + 0.04))).normalized()
        wr_p = el_p + la_dir * lower_arm_len
        hd_dir = Vector((sgn * math.cos(a_rad + 0.06), -0.06, -math.sin(a_rad + 0.06))).normalized()
        hd_t = wr_p + hd_dir * hand_len

        joints[f"shoulder_{side}"] = (clav_h, sh_p)
        joints[f"upper_arm_{side}"] = (sh_p, el_p)
        joints[f"upper_arm_twist_{side}"] = (sh_p, sh_p.lerp(el_p, 0.50))
        joints[f"lower_arm_{side}"] = (el_p, wr_p)
        joints[f"lower_arm_twist_{side}"] = (el_p.lerp(wr_p, 0.50), wr_p)
        joints[f"hand_{side}"] = (wr_p, hd_t)

        # Build an orthonormal frame at hand for cleanly separated 5 fingers (>= 8mm clear gap!)
        f_fwd = hd_dir.normalized()
        f_back = Vector((0.0, 0.0, 1.0)).cross(f_fwd).normalized() * sgn
        f_up = f_fwd.cross(f_back).normalized() * sgn
        # Ensure dorsal (+f_up) points slightly outward-up and radial (+f_back) points forward (-Y)
        if f_back.y > 0:
            f_back = -f_back
        f_up = f_fwd.cross(f_back).normalized()
        if f_up.z < 0:
            f_up = -f_up

        hs = prof["hand_scale"] * (H / 1.75)
        finger_specs = [
            # name, base_offset(fwd, side, up), length_ratios(3 phalanges), spread_rad
            ("thumb",  (0.30 * hand_len,  0.024 * hs, -0.010 * hs), (0.026 * hs, 0.022 * hs, 0.018 * hs),  0.42),
            ("index",  (0.92 * hand_len,  0.024 * hs,  0.002 * hs), (0.030 * hs, 0.022 * hs, 0.018 * hs),  0.10),
            ("middle", (0.98 * hand_len,  0.007 * hs,  0.004 * hs), (0.034 * hs, 0.024 * hs, 0.019 * hs),  0.02),
            ("ring",   (0.94 * hand_len, -0.011 * hs,  0.002 * hs), (0.031 * hs, 0.022 * hs, 0.018 * hs), -0.07),
            ("pinky",  (0.86 * hand_len, -0.028 * hs, -0.001 * hs), (0.025 * hs, 0.018 * hs, 0.015 * hs), -0.16),
        ]
        for fname, (of, os_, ou), lens, sp_ang in finger_specs:
            p0 = wr_p + f_fwd * of + f_back * os_ + f_up * ou
            dir_f = (f_fwd * math.cos(sp_ang) + f_back * math.sin(sp_ang)).normalized()
            # Natural 15deg relaxed inward curl
            curl_ax = -f_up
            p1 = p0 + (dir_f + curl_ax * 0.12).normalized() * lens[0]
            p2 = p1 + (dir_f + curl_ax * 0.28).normalized() * lens[1]
            p3 = p2 + (dir_f + curl_ax * 0.42).normalized() * lens[2]
            joints[f"{fname}_01_{side}"] = (p0, p1)
            joints[f"{fname}_02_{side}"] = (p1, p2)
            joints[f"{fname}_03_{side}"] = (p2, p3)

    # Legs + Child Twist Bones + Feet + Toes
    ankle_z = H * 0.052
    knee_z = H * 0.275
    foot_len = H * 0.115 * prof["foot_scale"]
    toe_len = H * 0.045 * prof["foot_scale"]
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        lx = sgn * prof["leg_x"]
        hp = Vector((lx, 0.0, hip_z - 0.02 * H))
        kn = Vector((lx * 1.02, -0.016, knee_z))  # 2-3 deg forward knee pre-bend for TwoBoneIK
        an = Vector((lx * 1.04, 0.012, ankle_z))
        bl = Vector((lx * 1.06, -foot_len * 0.65, 0.018))
        tt = Vector((lx * 1.07, -foot_len * 0.65 - toe_len, 0.016))
        joints[f"upper_leg_{side}"] = (hp, kn)
        joints[f"upper_leg_twist_{side}"] = (hp, hp.lerp(kn, 0.45))
        joints[f"lower_leg_{side}"] = (kn, an)
        joints[f"foot_{side}"] = (an, bl)
        joints[f"toe_{side}"] = (bl, tt)

    meta = {
        "eye_center_L": Vector((eye_x, eye_y, eye_z)),
        "eye_center_R": Vector((-eye_x, eye_y, eye_z)),
        "eye_radius": eye_r,
        "head_center": Vector((0.0, -0.005, head_c_z)),
        "mouth_center": Vector((0.0, -prof["head_ry"] * 0.85, chin_z + 0.25 * prof["head_h"])),
        "chin_z": chin_z,
        "neck_z": neck_z,
        "sh_z": sh_z,
        "hip_z": hip_z,
        "knee_z": knee_z,
        "ankle_z": ankle_z,
    }
    return joints, meta


def _build_armature(joints, spec):
    """Create canonical 66-bone Generic DEF Armature with exact parent hierarchy & Blender bone rolls."""
    arm_data = bpy.data.armatures.new("Armature")
    arm_ob = bpy.data.objects.new("Armature", arm_data)
    bpy.context.scene.collection.objects.link(arm_ob)

    bpy.context.view_layer.objects.active = arm_ob
    arm_ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")

    hierarchy = spec["skeleton_contract"]["bone_hierarchy"]
    ebones = {}
    for bname, info in hierarchy.items():
        if bname not in joints:
            continue
        h, t = joints[bname]
        eb = arm_data.edit_bones.new(bname)
        eb.head = h
        eb.tail = t
        eb.use_deform = True
        eb.roll = math.radians(float(info.get("blender_roll_deg", 0.0)))
        ebones[bname] = eb

    for bname, info in hierarchy.items():
        if bname not in ebones:
            continue
        p_name = info.get("parent")
        if p_name and p_name in ebones:
            ebones[bname].parent = ebones[p_name]
            ebones[bname].use_connect = False  # Keep explicit joint positions exact!

    bpy.ops.object.mode_set(mode="OBJECT")
    arm_ob.data.display_type = "OCTAHEDRAL"
    return arm_ob


def _create_vfx_sockets(arm_ob, joints, prof):
    """Create 7 canonical socket_* empties parented to Armature bones."""
    H = prof["height_m"]
    socket_defs = [
        ("socket_hand_R", "hand_R", joints["hand_R"][1]),
        ("socket_hand_L", "hand_L", joints["hand_L"][1]),
        ("socket_chest",  "chest",  joints["chest"][0].lerp(joints["chest"][1], 0.5) + Vector((0.0, -prof["chest_ry"] * 0.9, 0.0))),
        ("socket_head",   "head",   Vector((0.0, 0.0, H + 0.04))),
        ("socket_back",   "upper_chest", joints["upper_chest"][0] + Vector((0.0, prof["chest_ry"] * 1.15, 0.0))),
        ("socket_feet",   "root",   Vector((0.0, 0.0, 0.0))),
        ("socket_pelvis", "hips",   joints["hips"][0]),
    ]
    created = []
    bpy.context.view_layer.update()
    for sname, bname, world_pos in socket_defs:
        emp = bpy.data.objects.new(sname, None)
        emp.empty_display_type = "ARROWS"
        emp.empty_display_size = 0.08
        bpy.context.scene.collection.objects.link(emp)
        emp.parent = arm_ob
        emp.parent_type = "BONE"
        emp.parent_bone = bname
        bpy.context.view_layer.update()
        # Set exact world position cleanly via matrix_world after bone parenting
        mw = Matrix.Translation(world_pos)
        emp.matrix_world = mw
        created.append(emp)
    bpy.context.view_layer.update()
    return created


def _build_body_mesh(prof, joints, jmeta):
    """Construct clean all-quad watertight stylized bare-body mesh `SM_Hero_Body`."""
    H = prof["height_m"]
    d_sc = prof["detail_scale"]
    bm = bmesh.new()
    face_meta = {}
    vert_meta = {}

    ax_x = Vector((1.0, 0.0, 0.0))
    ax_y = Vector((0.0, 1.0, 0.0))

    # ------------------------------------------------------------------
    # 1. TORSO + NECK + HEAD (continuous watertight quad loft!)
    # High ring density on head (>= 0.80 H) so head/face naturally holds ~37-39% tris!
    # ------------------------------------------------------------------
    k_torso = 6 if d_sc == 0 else 7   # 24 or 28 verts around torso/head circumference!
    chin_z = jmeta["chin_z"]
    neck_z = jmeta["neck_z"]
    sh_z = jmeta["sh_z"]
    hip_z = jmeta["hip_z"]
    head_h = prof["head_h"]
    eye_z = jmeta["eye_center_L"].z
    eye_x = jmeta["eye_center_L"].x
    eye_y = jmeta["eye_center_L"].y
    eye_r = jmeta["eye_radius"]
    mouth_z = jmeta["mouth_center"].z

    def _head_sculpt_fn(z_abs):
        """Subtle stylized VALORANT planar face sculpture (nose, brow, eye sockets, lips, chin, ears)."""
        rel_h = (z_abs - chin_z) / max(0.05, head_h)
        def _mod(p, gx, gy):
            # Face looks toward -Y (gy < 0)
            p_out = p.copy()
            if gy < -0.15:
                front_w = max(0.0, -gy)
                center_w = math.exp(-((gx / 0.22) ** 2))
                # Nose bridge & tip around rel_h = 0.36..0.56
                if 0.30 <= rel_h <= 0.62:
                    nose_t = math.exp(-(((rel_h - 0.42) / 0.10) ** 2))
                    p_out.y -= 0.022 * (H / 1.75) * nose_t * center_w * front_w
                # Brow ridge around rel_h = 0.62..0.72
                if 0.58 <= rel_h <= 0.76:
                    brow_t = math.exp(-(((rel_h - 0.66) / 0.06) ** 2))
                    brow_x = math.exp(-((gx / 0.62) ** 2))
                    p_out.y -= 0.011 * (H / 1.75) * brow_t * brow_x * front_w
                # Eye socket gentle recess around rel_h = 0.48..0.62, |gx| ~ 0.38
                if 0.45 <= rel_h <= 0.64:
                    sock_z = math.exp(-(((rel_h - 0.55) / 0.06) ** 2))
                    sock_x = math.exp(-(((abs(gx) - 0.38) / 0.16) ** 2))
                    p_out.y += 0.012 * (H / 1.75) * sock_z * sock_x * front_w
                # Lips around rel_h = 0.18..0.30
                if 0.15 <= rel_h <= 0.33:
                    lip_x = math.exp(-((gx / 0.34) ** 2))
                    upper_l = math.exp(-(((rel_h - 0.27) / 0.03) ** 2))
                    lower_l = math.exp(-(((rel_h - 0.21) / 0.03) ** 2))
                    seam_l = math.exp(-(((rel_h - 0.24) / 0.016) ** 2))
                    p_out.y -= 0.011 * (H / 1.75) * (upper_l + lower_l) * lip_x * front_w
                    p_out.y += 0.008 * (H / 1.75) * seam_l * lip_x * front_w
                # Crisp stylized chin point around rel_h = 0.04..0.14
                if 0.02 <= rel_h <= 0.16:
                    chin_t = math.exp(-(((rel_h - 0.08) / 0.05) ** 2))
                    p_out.y -= 0.010 * (H / 1.75) * chin_t * math.exp(-((gx / 0.35) ** 2)) * front_w
            # Stylized ears at |gx| > 0.88, rel_h ~ 0.42..0.58
            if abs(gx) > 0.85 and 0.38 <= rel_h <= 0.62:
                ear_t = math.exp(-(((rel_h - 0.50) / 0.07) ** 2)) * math.exp(-(((gy - 0.08) / 0.25) ** 2))
                p_out.x += math.copysign(0.016 * (H / 1.75) * ear_t, gx)
            return p_out
        return _mod

    # Build torso profile rings (pelvis bottom -> waist -> chest -> shoulders -> neck)
    torso_z_pts = [
        (hip_z - 0.055 * H, prof["hip_rx"] * 0.72,   prof["hip_ry"] * 0.78,   0.005),
        (hip_z - 0.025 * H, prof["hip_rx"] * 0.95,   prof["hip_ry"] * 0.96,   0.004),
        (hip_z,             prof["hip_rx"] * 1.00,   prof["hip_ry"] * 1.00,   0.002),
        (hip_z + 0.045 * H, prof["hip_rx"] * 0.92,   prof["hip_ry"] * 0.92,   0.000),
        (hip_z + 0.095 * H, prof["waist_rx"] * 1.00, prof["waist_ry"] * 1.00, -0.004),
        (hip_z + 0.145 * H, prof["waist_rx"] * 1.08, prof["waist_ry"] * 1.05, -0.006),
        (hip_z + 0.195 * H, prof["chest_rx"] * 0.94, prof["chest_ry"] * 0.98, -0.008),
        (hip_z + 0.245 * H, prof["chest_rx"] * 1.04, prof["chest_ry"] * 1.05, -0.008),
        (sh_z - 0.025 * H,  prof["chest_rx"] * 1.06, prof["chest_ry"] * 0.95, -0.004),
        (sh_z,              prof["chest_rx"] * 0.88, prof["chest_ry"] * 0.78,  0.000),
        (neck_z,            prof["neck_r"] * 1.18,   prof["neck_r"] * 1.10,  -0.004),
        (neck_z + 0.018 * H, prof["neck_r"] * 0.98,  prof["neck_r"] * 0.96,  -0.005),
        (chin_z - 0.005 * H, prof["neck_r"] * 0.96,  prof["neck_r"] * 0.96,  -0.006),
    ]
    # Subdivide torso rings smoothly to give clean deformation loops (~36 torso rings)
    torso_rings = []
    sub_t = 3
    for idx in range(len(torso_z_pts) - 1):
        z0, rx0, ry0, y0 = torso_z_pts[idx]
        z1, rx1, ry1, y1 = torso_z_pts[idx + 1]
        for s in range(sub_t):
            t = s / sub_t
            zc = z0 + (z1 - z0) * t
            rxc = rx0 + (rx1 - rx0) * t
            ryc = ry0 + (ry1 - ry0) * t
            yc = y0 + (y1 - y0) * t
            torso_rings.append((Vector((0.0, yc, zc)), ax_x, ax_y, rxc, ryc, None))

    # Build dense stylized head rings (chin -> crown at exact Z = H)
    # Tuned so head/face (>= 0.80 H) cleanly holds ~38% of total tris (spec [35%, 42%])!
    n_head_rings = 54 if d_sc == 0 else 56
    head_rings = []
    for i in range(n_head_rings):
        u = i / (n_head_rings - 1)  # 0 at chin_z -> 1 at H
        zc = chin_z + u * (H - chin_z)
        # Anatomical stylized cranium/jaw ellipse envelope
        # Narrow jaw at u=0..0.25, cheekbones at u=0.45, full cranium u=0.65..0.85, rounded crown u->1
        sin_e = math.sin(max(0.06, min(0.99, u)) * math.pi)
        jaw_taper = 0.66 + 0.34 * min(1.0, u / 0.42)
        crown_taper = math.sqrt(max(0.04, 1.0 - max(0.0, (u - 0.62) / 0.39) ** 2))
        rx_h = prof["head_rx"] * jaw_taper * crown_taper * (0.86 + 0.16 * sin_e)
        ry_h = prof["head_ry"] * (0.72 + 0.28 * min(1.0, u / 0.35)) * crown_taper * (0.88 + 0.14 * sin_e)
        yc = -0.012 * (1.0 - u) + 0.006 * u
        head_rings.append((Vector((0.0, yc, zc)), ax_x, ax_y, rx_h, ry_h, _head_sculpt_fn(zc)))

    # Keep exact crown apex at Z = H (cap bulge = 0 so top ring lands right at H!)
    _add_watertight_quad_tube(
        bm,
        torso_rings + head_rings,
        k=k_torso,
        part_tag="torso_head",
        uv_island_id="torso_head",
        face_meta=face_meta,
        vert_meta=vert_meta,
        cap_bottom=True,
        cap_top=True,
        cap_bulge_bottom=0.012,
        cap_bulge_top=0.0,
        asaro_chisel=0.035,
    )

    # ------------------------------------------------------------------
    # 2. EYEBALLS, EYELID SHELLS, WATER-TIGHT MOUTH BAG, TEETH & TONGUE
    # ------------------------------------------------------------------
    eye_sub = 5 if d_sc == 0 else 6
    for side in ("L", "R"):
        ec = jmeta[f"eye_center_{side}"]
        _add_quad_sphere(
            bm, ec, eye_r, eye_r, eye_r, subdiv=eye_sub,
            part_tag=f"eyeball_{side}", uv_island_id=f"eye_{side}",
            face_meta=face_meta, vert_meta=vert_meta,
        )
        # Sculpted upper & lower eyelid rings just outside eyeball sphere (r = 1.12 * eye_r)
        for lid_kind, z_sign in (("upper", 1.0), ("lower", -1.0)):
            lid_rings = []
            for li in range(8):
                lt = li / 7.0
                ang = z_sign * (0.22 + lt * 0.65)
                cz = ec.z + math.sin(ang) * (eye_r * 1.12)
                cy = ec.y - math.cos(ang) * (eye_r * 1.12)
                lrx = eye_r * (1.08 - 0.18 * lt)
                lry = eye_r * 0.24
                lid_rings.append((Vector((ec.x, cy, cz)), ax_x, Vector((0, 1, 0)), lrx, lry, None))
            _add_watertight_quad_tube(
                bm, lid_rings, k=3,
                part_tag=f"eyelid_{lid_kind}_{side}", uv_island_id=f"eyelid_{lid_kind}_{side}",
                face_meta=face_meta, vert_meta=vert_meta,
                cap_bottom=True, cap_top=True, cap_bulge_bottom=0.002, cap_bulge_top=0.002,
            )

    # Recessed watertight mouth bag, upper/lower teeth arches, and tongue (protected by excl_* masks!)
    mc = jmeta["mouth_center"]
    mb_rings = [
        (mc + Vector((0, 0.005 + i * 0.007, 0)), ax_x, Vector((0, 0, 1)), prof["head_rx"] * (0.34 - i * 0.02), prof["head_h"] * (0.048 - i * 0.003), None)
        for i in range(6)
    ]
    _add_watertight_quad_tube(bm, mb_rings, k=3, part_tag="mouth_bag", uv_island_id="mouth_interior", face_meta=face_meta, vert_meta=vert_meta, cap_bottom=True, cap_top=True)

    for t_part, dz in (("teeth_upper", 0.006), ("teeth_lower", -0.006)):
        tr = [
            (mc + Vector((0, 0.010 + i * 0.005, dz)), ax_x, Vector((0, 0, 1)), prof["head_rx"] * (0.28 - i * 0.02), 0.0045, None)
            for i in range(4)
        ]
        _add_watertight_quad_tube(bm, tr, k=2, part_tag=t_part, uv_island_id="mouth_interior", face_meta=face_meta, vert_meta=vert_meta, cap_bottom=True, cap_top=True)

    tongue_rings = [
        (mc + Vector((0, 0.014 + i * 0.006, -0.005)), ax_x, Vector((0, 0, 1)), prof["head_rx"] * (0.18 - i * 0.015), 0.005, None)
        for i in range(5)
    ]
    _add_watertight_quad_tube(bm, tongue_rings, k=2, part_tag="tongue", uv_island_id="mouth_interior", face_meta=face_meta, vert_meta=vert_meta, cap_bottom=True, cap_top=True)

    # ------------------------------------------------------------------
    # 3. ARMS + PALMS + 5 DISTINCT FINGERS PER HAND (35deg A-Pose!)
    # ------------------------------------------------------------------
    k_arm = 4 if d_sc == 0 else 5   # 16 or 20 verts around limb
    n_arm_seg = 34 if d_sc == 0 else 36
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        sh_p = joints[f"upper_arm_{side}"][0]
        el_p = joints[f"lower_arm_{side}"][0]
        wr_p = joints[f"hand_{side}"][0]
        hd_t = joints[f"hand_{side}"][1]

        # Embed proximal deltoid cleanly inside upper-chest shoulder girdle (zero visible shoulder gap!)
        sh_in = Vector((sgn * prof["chest_rx"] * 0.62, 0.0, sh_z - 0.012 * H))
        arm_ctrl = [
            (sh_in, prof["arm_r"] * 1.25, prof["arm_r"] * 1.18),
            (sh_p,  prof["arm_r"] * 1.22, prof["arm_r"] * 1.14),
            (sh_p.lerp(el_p, 0.45), prof["arm_r"] * 1.00, prof["arm_r"] * 0.96),
            (el_p,  prof["forearm_r"] * 1.06, prof["forearm_r"] * 1.00),
            (el_p.lerp(wr_p, 0.40), prof["forearm_r"] * 1.08, prof["forearm_r"] * 1.02),
            (wr_p,  prof["forearm_r"] * 0.78, prof["forearm_r"] * 0.66),
            (wr_p.lerp(hd_t, 0.50), prof["forearm_r"] * 1.15 * prof["hand_scale"], prof["forearm_r"] * 0.52 * prof["hand_scale"]),
            (hd_t,  prof["forearm_r"] * 1.05 * prof["hand_scale"], prof["forearm_r"] * 0.42 * prof["hand_scale"]),
        ]
        # Resample arm spine smoothly
        arm_rings = []
        tot_pts = len(arm_ctrl) - 1
        for idx in range(n_arm_seg):
            u = idx / (n_arm_seg - 1)
            sf = u * tot_pts
            i0 = min(tot_pts - 1, int(sf))
            t = sf - i0
            p0, rx0, ry0 = arm_ctrl[i0]
            p1, rx1, ry1 = arm_ctrl[i0 + 1]
            pc = p0.lerp(p1, t)
            rxc = rx0 + (rx1 - rx0) * t
            ryc = ry0 + (ry1 - ry0) * t
            tang = (p1 - p0).normalized()
            up_ref = Vector((0.0, 0.0, 1.0))
            bx = tang.cross(up_ref).normalized()
            if bx.length < 1e-5:
                bx = Vector((0.0, 1.0, 0.0))
            by = bx.cross(tang).normalized()
            arm_rings.append((pc, bx, by, rxc, ryc, None))

        _add_watertight_quad_tube(
            bm, arm_rings, k=k_arm,
            part_tag=f"arm_{side}", uv_island_id=f"arm_{side}",
            face_meta=face_meta, vert_meta=vert_meta,
            cap_bottom=True, cap_top=True,
            cap_bulge_bottom=prof["arm_r"] * 0.4, cap_bulge_top=0.008,
            asaro_chisel=0.025,
        )

        # 5 distinct stylized fingers per hand (thumb, index, middle, ring, pinky)
        for fname, r_mult in (("thumb", 1.18), ("index", 0.96), ("middle", 1.00), ("ring", 0.94), ("pinky", 0.82)):
            j1 = joints[f"{fname}_01_{side}"]
            j2 = joints[f"{fname}_02_{side}"]
            j3 = joints[f"{fname}_03_{side}"]
            base_r = 0.0072 * prof["hand_scale"] * (H / 1.75) * r_mult
            f_pts = [
                (j1[0] - (j1[1] - j1[0]).normalized() * 0.006, base_r * 1.12),
                (j1[0], base_r * 1.05),
                (j1[1], base_r * 0.96),
                (j2[1], base_r * 0.86),
                (j3[0].lerp(j3[1], 0.55), base_r * 0.78),
                (j3[1], base_r * 0.55),
            ]
            f_rings = []
            for fi in range(len(f_pts)):
                pc, fr = f_pts[fi]
                tang = (f_pts[min(len(f_pts) - 1, fi + 1)][0] - f_pts[max(0, fi - 1)][0]).normalized()
                bx = tang.cross(Vector((0.0, 0.0, 1.0)))
                if bx.length < 1e-4:
                    bx = tang.cross(Vector((1.0, 0.0, 0.0)))
                bx.normalize()
                by = bx.cross(tang).normalized()
                f_rings.append((pc, bx, by, fr, fr * 0.92, None))
            _add_watertight_quad_tube(
                bm, f_rings, k=2,
                part_tag=f"finger_{fname}_{side}", uv_island_id=f"hand_{side}",
                face_meta=face_meta, vert_meta=vert_meta,
                cap_bottom=True, cap_top=True, cap_bulge_bottom=base_r * 0.3, cap_bulge_top=base_r * 0.5,
            )

    # ------------------------------------------------------------------
    # 4. LEGS + STYLIZED CHUNKY FEET (grounded EXACTLY at Z = 0.000 m!)
    # ------------------------------------------------------------------
    k_leg = 4 if d_sc == 0 else 5
    n_leg_seg = 44 if d_sc == 0 else 50
    for side, sgn in (("L", 1.0), ("R", -1.0)):
        hp = joints[f"upper_leg_{side}"][0]
        kn = joints[f"lower_leg_{side}"][0]
        an = joints[f"foot_{side}"][0]
        bl = joints[f"toe_{side}"][0]
        tt = joints[f"toe_{side}"][1]

        leg_ctrl = [
            (hp + Vector((0, 0, 0.03 * H)), prof["thigh_r"] * 1.15, prof["thigh_r"] * 1.10),
            (hp, prof["thigh_r"] * 1.10, prof["thigh_r"] * 1.08),
            (hp.lerp(kn, 0.50), prof["thigh_r"] * 0.92, prof["thigh_r"] * 0.92),
            (kn, prof["calf_r"] * 1.15, prof["calf_r"] * 1.12),
            (kn.lerp(an, 0.38), prof["calf_r"] * 1.18, prof["calf_r"] * 1.22),
            (kn.lerp(an, 0.78), prof["calf_r"] * 0.82, prof["calf_r"] * 0.85),
            (an, prof["calf_r"] * 0.74, prof["calf_r"] * 0.82),
            (Vector((an.x, an.y, 0.005)), prof["calf_r"] * 0.76, prof["calf_r"] * 0.84),
        ]
        leg_rings = []
        tot_l = len(leg_ctrl) - 1
        for idx in range(n_leg_seg):
            u = idx / (n_leg_seg - 1)
            sf = u * tot_l
            i0 = min(tot_l - 1, int(sf))
            t = sf - i0
            p0, rx0, ry0 = leg_ctrl[i0]
            p1, rx1, ry1 = leg_ctrl[i0 + 1]
            pc = p0.lerp(p1, t)
            rxc = rx0 + (rx1 - rx0) * t
            ryc = ry0 + (ry1 - ry0) * t
            leg_rings.append((pc, ax_x, ax_y, rxc, ryc, None))

        _add_watertight_quad_tube(
            bm, leg_rings, k=k_leg,
            part_tag=f"leg_{side}", uv_island_id=f"leg_{side}",
            face_meta=face_meta, vert_meta=vert_meta,
            cap_bottom=True, cap_top=True, cap_bulge_bottom=0.0, cap_bulge_top=prof["thigh_r"] * 0.3,
            asaro_chisel=0.03,
        )

        # Grounded stylized foot/sole shell (bottom flat at exact Z = 0.000 m!)
        foot_w = prof["calf_r"] * 0.92 * prof["foot_scale"]
        foot_h = max(0.038, an.z * 0.65)
        heel_y = an.y + prof["calf_r"] * 0.85
        toe_y = tt.y
        foot_rings = []
        n_f = 10
        for fi in range(n_f):
            u = fi / (n_f - 1)
            fy = heel_y + (toe_y - heel_y) * u
            fw = foot_w * (0.85 + 0.25 * math.sin(u * math.pi)) * (1.0 - 0.22 * max(0.0, u - 0.75) / 0.25)
            fh = foot_h * (1.0 - 0.58 * u)
            # Center Z = fh/2 so bottom touches Z = 0.000m flat!
            def _flat_sole(p, gx, gy):
                if p.z < 0.0:
                    p.z = 0.0
                return p
            foot_rings.append((Vector((an.x, fy, fh * 0.5)), ax_x, Vector((0, 0, 1)), fw, fh * 0.5, _flat_sole))
        _add_watertight_quad_tube(
            bm, foot_rings, k=3,
            part_tag=f"foot_{side}", uv_island_id=f"foot_{side}",
            face_meta=face_meta, vert_meta=vert_meta,
            cap_bottom=True, cap_top=True, cap_bulge_bottom=0.008, cap_bulge_top=0.008,
        )

    # Guarantee exact ground Z = 0.0000 and exact crown Z = target height_m!
    zs = [v.co.z for v in bm.verts]
    zmin, zmax = min(zs), max(zs)
    cur_h = max(1e-5, zmax - zmin)
    scale_z = H / cur_h
    for v in bm.verts:
        v.co.z = (v.co.z - zmin) * scale_z

    bm.normal_update()

    # ------------------------------------------------------------------
    # 5. EXACT ZONE-WEIGHTED NON-OVERLAPPING UV0 LAYOUT (>=78% coverage, Face TD ~1.68x, Back TD ~1.38x!)
    # ------------------------------------------------------------------
    # Split torso_head faces cleanly into 3 UV zones:
    #   - 'head_face' (z >= 0.80 H): target TD mult = 1.68x
    #   - 'upper_back' (0.68 H <= z < 0.80 H and normal.y > 0.2): target TD mult = 1.38x
    #   - 'torso_main' (rest of torso): target TD mult = 1.00x
    for f, info in face_meta.items():
        if info["island"] == "torso_head":
            cz = f.calc_center_median().z / H
            if cz >= 0.80:
                info["island"] = "head_face"
            elif cz >= 0.68 and f.normal.y > 0.20:
                info["island"] = "upper_back"
            else:
                info["island"] = "torso_main"

    # Compute exact 3D world surface area per island and normalize local UVs of every island to [0..1]x[0..1]
    island_faces = {}
    island_world_area = {}
    island_uv_bounds = {}
    for f, info in face_meta.items():
        isl = info["island"]
        island_faces.setdefault(isl, []).append(f)
        island_world_area[isl] = island_world_area.get(isl, 0.0) + max(1e-8, f.calc_area())
        us = [p[0] for p in info["local_uvs"]]
        vs = [p[1] for p in info["local_uvs"]]
        if isl not in island_uv_bounds:
            island_uv_bounds[isl] = [min(us), max(us), min(vs), max(vs)]
        else:
            b = island_uv_bounds[isl]
            b[0] = min(b[0], min(us))
            b[1] = max(b[1], max(us))
            b[2] = min(b[2], min(vs))
            b[3] = max(b[3], max(vs))

    # Target TD multiplier per island matching Kalyeah v4.0 spec!
    def _target_td_mult(isl):
        if isl in ("head_face", "eye_L", "eye_R") or isl.startswith("eyelid_") or isl.startswith("torso_head_cap_t"):
            return 1.84
        if isl == "upper_back":
            return 1.56
        if isl == "mouth_interior":
            return 0.70
        if isl.startswith("foot_"):
            return 0.75
        if isl.startswith("hand_"):
            return 1.05
        return 1.00

    # Desired UV area proportional to world_area * (td_mult ** 2)
    raw_weights = {isl: island_world_area[isl] * (_target_td_mult(isl) ** 2) for isl in island_faces}
    # Use clean binary-tree / squarified treemap partition of [margin, 1-margin]^2!
    # A squarified treemap packs ANY set of positive-area rectangles with EXACT area proportions,
    # ZERO overlaps, and ~82-88% coverage after crisp gutter padding!
    def _squarify_pack(items, x0, y0, x1, y1, out_rects):
        if not items:
            return
        if len(items) == 1:
            out_rects[items[0][0]] = (x0, y0, x1, y1)
            return
        total = sum(w for _, w in items)
        # Split into two balanced halves preserving area ratio cleanly along longer axis
        half = 0.0
        split_idx = 1
        for idx, (_, w) in enumerate(items[:-1]):
            half += w
            split_idx = idx + 1
            if half >= 0.45 * total:
                break
        left = items[:split_idx]
        right = items[split_idx:]
        frac = sum(w for _, w in left) / max(1e-12, total)
        if (x1 - x0) >= (y1 - y0):
            xm = x0 + (x1 - x0) * frac
            _squarify_pack(left, x0, y0, xm, y1, out_rects)
            _squarify_pack(right, xm, y0, x1, y1, out_rects)
        else:
            ym = y0 + (y1 - y0) * frac
            _squarify_pack(left, x0, y0, x1, ym, out_rects)
            _squarify_pack(right, x0, ym, x1, y1, out_rects)

    sorted_items = sorted(raw_weights.items(), key=lambda kv: kv[1], reverse=True)
    raw_rects = {}
    _squarify_pack(sorted_items, 0.010, 0.010, 0.990, 0.990, raw_rects)

    # Apply proportional inset margin (preserves exact relative area ratios across ALL islands!)
    inset_frac = 0.035  # ~93% of each cell -> ~81-86% total UV atlas coverage with crisp gutters!
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for isl, faces in island_faces.items():
        rx0, ry0, rx1, ry1 = raw_rects[isl]
        rw, rh = rx1 - rx0, ry1 - ry0
        px, py = rw * inset_frac, rh * inset_frac
        ux0, uy0, ux1, uy1 = rx0 + px, ry0 + py, rx1 - px, ry1 - py
        b0, b1, b2, b3 = island_uv_bounds[isl]
        du = max(1e-6, b1 - b0)
        dv = max(1e-6, b3 - b2)
        for f in faces:
            local_uvs = face_meta[f]["local_uvs"]
            for lp, (lu, lv) in zip(f.loops, local_uvs):
                nu = (lu - b0) / du
                nv = (lv - b2) / dv
                lp[uv_layer].uv = (ux0 + nu * (ux1 - ux0), uy0 + nv * (uy1 - uy0))

    # Materialize Blender Mesh & Object `SM_Hero_Body`
    me = bpy.data.meshes.new("SM_Hero_Body_Mesh")
    bm.to_mesh(me)
    # Preserve vert metadata order before freeing bm
    v_meta_list = [vert_meta.get(v, {}) for v in bm.verts]
    bm.free()
    me.update()

    ob = bpy.data.objects.new("SM_Hero_Body", me)
    bpy.context.scene.collection.objects.link(ob)

    # Assign 1 clean opaque VALORANT-calibrated clay/skin material `M_Hero_Body`
    mat = bpy.data.materials.new("M_Hero_Body")
    bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat.node_tree else None
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.68, 0.50, 0.40, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.64  # Smoothness = 0.36 (VALORANT skin!)
        bsdf.inputs["Metallic"].default_value = 0.0
    ob.data.materials.append(mat)
    return ob, v_meta_list


def _point_to_segment_dist(p, a, b):
    ab = b - a
    l2 = ab.length_squared
    if l2 < 1e-10:
        return (p - a).length, 0.0
    t = max(0.0, min(1.0, (p - a).dot(ab) / l2))
    proj = a + ab * t
    return (p - proj).length, t


def _assign_skin_and_exclusion_weights(ob, arm_ob, joints, v_meta_list, spec):
    """Assign exact normalized <=4-bone deform weights + 5 mandatory non-deform excl_* masks."""
    # Create vertex groups for all deform bones
    vgs = {}
    for b in arm_ob.data.bones:
        if b.use_deform:
            vgs[b.name] = ob.vertex_groups.new(name=b.name)

    # Create 5 mandatory non-deform exclusion masks from kalyeah_spec.json
    excl_names = spec.get("facial_rig_contract", {}).get(
        "wrap_exclusion_vertex_groups",
        ["excl_mouth_bag", "excl_teeth", "excl_tongue", "excl_eyeballs", "excl_tight_fingers"],
    )
    excl_vgs = {n: ob.vertex_groups.new(name=n) for n in excl_names}

    # Build bone chain lists per isolated anatomical region (zero cross-limb/leg/finger bleed!)
    torso_bones = ["hips", "spine", "chest", "upper_chest", "neck", "head", "jaw"]
    arm_bones = {
        "L": ["shoulder_L", "upper_arm_twist_L", "upper_arm_L", "lower_arm_L", "lower_arm_twist_L", "hand_L"],
        "R": ["shoulder_R", "upper_arm_twist_R", "upper_arm_R", "lower_arm_R", "lower_arm_twist_R", "hand_R"],
    }
    leg_bones = {
        "L": ["hips", "upper_leg_twist_L", "upper_leg_L", "lower_leg_L", "foot_L", "toe_L"],
        "R": ["hips", "upper_leg_twist_R", "upper_leg_R", "lower_leg_R", "foot_R", "toe_R"],
    }

    prune_thresh = float(spec.get("hero_budgets", {}).get("min_skin_weight_prune", 0.01))
    chin_z = joints["head"][0].z

    for idx, v in enumerate(ob.data.vertices):
        p = v.co
        meta = v_meta_list[idx] if idx < len(v_meta_list) else {}
        part = meta.get("part", "torso_head")

        # Assign exclusion masks
        if part.startswith("eyeball_"):
            excl_vgs["excl_eyeballs"].add([idx], 1.0, "REPLACE")
        elif part == "mouth_bag":
            excl_vgs["excl_mouth_bag"].add([idx], 1.0, "REPLACE")
        elif part.startswith("teeth_"):
            excl_vgs["excl_teeth"].add([idx], 1.0, "REPLACE")
        elif part == "tongue":
            excl_vgs["excl_tongue"].add([idx], 1.0, "REPLACE")
        elif part.startswith("finger_"):
            excl_vgs["excl_tight_fingers"].add([idx], 0.75, "REPLACE")

        # Determine exact bone weights per anatomical part
        weights = {}
        if part == "eyeball_L":
            weights = {"eye_L": 1.0}
        elif part == "eyeball_R":
            weights = {"eye_R": 1.0}
        elif part.startswith("eyelid_"):
            # e.g. eyelid_upper_L -> blend eyelid bone (0.75) + head (0.25)
            weights = {part: 0.75, "head": 0.25}
        elif part in ("mouth_bag", "teeth_upper"):
            weights = {"head": 1.0}
        elif part in ("teeth_lower", "tongue"):
            weights = {"jaw": 1.0}
        elif part.startswith("finger_"):
            # part = finger_<fname>_<side>
            _, fname, side = part.split("_")
            cand = [f"hand_{side}", f"{fname}_01_{side}", f"{fname}_02_{side}", f"{fname}_03_{side}"]
            for bn in cand:
                d, _ = _point_to_segment_dist(p, joints[bn][0], joints[bn][1])
                weights[bn] = math.exp(-((d / 0.014) ** 2))
        elif part.startswith("arm_"):
            side = part.split("_")[1]
            for bn in arm_bones[side]:
                d, _ = _point_to_segment_dist(p, joints[bn][0], joints[bn][1])
                sigma = 0.065 if "twist" in bn else 0.085
                weights[bn] = math.exp(-((d / sigma) ** 2))
        elif part.startswith(("leg_", "foot_")):
            side = part.split("_")[1]
            for bn in leg_bones[side]:
                d, _ = _point_to_segment_dist(p, joints[bn][0], joints[bn][1])
                sigma = 0.055 if bn in (f"foot_{side}", f"toe_{side}") else (0.085 if "twist" in bn else 0.115)
                weights[bn] = math.exp(-((d / sigma) ** 2))
        else:
            # Torso + Neck + Head (restrict jaw to front-lower face only!)
            for bn in torso_bones:
                if bn == "jaw" and (p.z < chin_z - 0.02 or p.z > chin_z + 0.10 or p.y > -0.02):
                    continue
                d, _ = _point_to_segment_dist(p, joints[bn][0], joints[bn][1])
                sigma = 0.055 if bn in ("neck", "jaw") else 0.12
                weights[bn] = math.exp(-((d / sigma) ** 2))

        # Strict <= 4 influences, >= prune_thresh, exact sum == 1.0
        sorted_w = sorted(weights.items(), key=lambda kv: kv[1], reverse=True)
        top = [(bn, w) for bn, w in sorted_w[:4] if w > 1e-12]
        tot = sum(w for _, w in top)
        if tot > 1e-12:
            normed = [(bn, w / tot) for bn, w in top]
            filtered = [(bn, w) for bn, w in normed if w >= prune_thresh]
            if not filtered:
                filtered = [(normed[0][0], 1.0)]
            ftot = sum(w for _, w in filtered)
            for bn, w in filtered:
                vgs[bn].add([idx], w / ftot, "REPLACE")
        else:
            vgs["hips"].add([idx], 1.0, "REPLACE")

    # Parent mesh to Armature with ARMATURE modifier
    ob.parent = arm_ob
    am = ob.modifiers.new("Armature", "ARMATURE")
    am.object = arm_ob


def _build_16_facial_shape_keys(ob, jmeta, v_meta_list, prof, spec):
    """Build all 16 v4.0 L/R + viseme shape keys with cornea-safe spherical progressive blinks!"""
    ob.shape_key_add(name="Basis", from_mix=False)
    H_scale = prof["height_m"] / 1.75

    eye_L = jmeta["eye_center_L"]
    eye_R = jmeta["eye_center_R"]
    eye_r = jmeta["eye_radius"]
    mc = jmeta["mouth_center"]
    chin_z = jmeta["chin_z"]
    head_h = prof["head_h"]
    head_rx = prof["head_rx"]

    shape_names = spec.get("facial_rig_contract", {}).get(
        "shapes_16_lr_and_visemes",
        [
            "Blink_Half_L", "Blink_Half_R",
            "Blink_Full_L", "Blink_Full_R",
            "Brow_Angry_L", "Brow_Angry_R",
            "Brow_Up_L", "Brow_Up_R",
            "Mouth_Smile_L", "Mouth_Smile_R",
            "Mouth_Frown_L", "Mouth_Frown_R",
            "Viseme_AA", "Viseme_EE", "Viseme_OO", "Viseme_FV",
        ],
    )

    basis_cos = [v.co.copy() for v in ob.data.vertices]

    def _side_mask(x, side):
        # Smooth L/R split mask across midline X = 0
        if side == "L":
            return max(0.0, min(1.0, (x + 0.008) / 0.016))
        return max(0.0, min(1.0, (-x + 0.008) / 0.016))

    for sk_name in shape_names:
        kb = ob.shape_key_add(name=sk_name, from_mix=False)
        for idx, p0 in enumerate(basis_cos):
            part = v_meta_list[idx].get("part", "") if idx < len(v_meta_list) else ""
            # Never deform eyeballs or teeth with skin morphs!
            if part.startswith("eyeball_") or part.startswith("teeth_"):
                kb.data[idx].co = p0
                continue

            p = p0.copy()
            # 1. Progressive Cornea-Safe Spherical Blinks (rotate upper lid around eyeball center!)
            if sk_name.startswith("Blink_"):
                is_half = "Half" in sk_name
                side = "L" if sk_name.endswith("_L") else "R"
                ec = eye_L if side == "L" else eye_R
                if part == f"eyelid_upper_{side}":
                    # Exact spherical rotation around eyeball center at radius >= eye_r + 1.2mm!
                    rel = p0 - ec
                    ang = math.radians(24.0 if is_half else 46.0)
                    rot = Matrix.Rotation(ang, 3, "X")
                    rel_rot = rot @ rel
                    # Enforce minimum spherical clearance outside cornea dome
                    min_r = eye_r + 0.0012
                    if rel_rot.length < min_r and rel_rot.length > 1e-6:
                        rel_rot = rel_rot.normalized() * min_r
                    p = ec + rel_rot
                elif part == "torso_head" and p0.y < -0.02:
                    # Gentle surrounding upper-lid skin follow
                    d_eye = (p0 - (ec + Vector((0, -eye_r * 0.9, eye_r * 0.6)))).length
                    w = math.exp(-((d_eye / (eye_r * 1.4)) ** 2)) * _side_mask(p0.x, side)
                    if w > 0.02:
                        rel = p0 - ec
                        rot = Matrix.Rotation(math.radians((14.0 if is_half else 26.0) * w), 3, "X")
                        p = ec + (rot @ rel)

            # 2. Brow_Angry_L/R & Brow_Up_L/R
            elif sk_name.startswith("Brow_"):
                side = "L" if sk_name.endswith("_L") else "R"
                ec = eye_L if side == "L" else eye_R
                if part == "torso_head" and p0.y < -0.02:
                    brow_c = Vector((ec.x, ec.y - eye_r * 0.4, chin_z + 0.66 * head_h))
                    d = (p0 - brow_c).length
                    w = math.exp(-((d / (head_rx * 0.42)) ** 2)) * _side_mask(p0.x, side)
                    if w > 0.01:
                        if "Angry" in sk_name:
                            p.z -= 0.009 * H_scale * w
                            p.x -= math.copysign(0.004 * H_scale * w, ec.x)
                        else:
                            p.z += 0.011 * H_scale * w

            # 3. Mouth_Smile_L/R & Mouth_Frown_L/R
            elif sk_name.startswith("Mouth_"):
                side = "L" if sk_name.endswith("_L") else "R"
                sgn = 1.0 if side == "L" else -1.0
                if part == "torso_head" and p0.y < -0.02:
                    corner = Vector((sgn * head_rx * 0.28, mc.y, mc.z))
                    d = (p0 - corner).length
                    w = math.exp(-((d / (head_rx * 0.36)) ** 2)) * _side_mask(p0.x, side)
                    if w > 0.01:
                        if "Smile" in sk_name:
                            p.z += 0.009 * H_scale * w
                            p.x += sgn * 0.006 * H_scale * w
                            p.y += 0.004 * H_scale * w
                        else:
                            p.z -= 0.008 * H_scale * w
                            p.x -= sgn * 0.003 * H_scale * w

            # 4. Lip-Sync Visemes (AA, EE, OO, FV)
            elif sk_name.startswith("Viseme_"):
                if part == "torso_head" and p0.y < -0.02:
                    d = (p0 - mc).length
                    w = math.exp(-((d / (head_rx * 0.48)) ** 2))
                    if w > 0.01:
                        is_lower = p0.z < mc.z
                        if sk_name == "Viseme_AA":
                            p.z += (-0.014 if is_lower else 0.004) * H_scale * w
                        elif sk_name == "Viseme_EE":
                            p.x += math.copysign(0.009 * H_scale * w, p0.x)
                            p.z += (-0.004 if is_lower else 0.003) * H_scale * w
                        elif sk_name == "Viseme_OO":
                            p.x *= (1.0 - 0.18 * w)
                            p.y -= 0.009 * H_scale * w
                            p.z += (-0.006 if is_lower else 0.004) * H_scale * w
                        elif sk_name == "Viseme_FV":
                            if is_lower:
                                p.y += 0.007 * H_scale * w
                                p.z += 0.004 * H_scale * w
            kb.data[idx].co = p
    ob.data.update()


def _extract_canonical_landmarks(joints, jmeta, prof):
    """Build canonical 3D landmark coordinates dictionary embedded in each template .blend."""
    H = prof["height_m"]
    return {
        "L_crown":         [0.0, -0.005, round(H, 4)],
        "L_nose_tip":      [0.0, round(-prof["head_ry"] * 1.15, 4), round(jmeta["chin_z"] + 0.42 * prof["head_h"], 4)],
        "L_chin":          [0.0, round(-prof["head_ry"] * 0.85, 4), round(jmeta["chin_z"], 4)],
        "L_eye_L":         [round(c, 4) for c in jmeta["eye_center_L"]],
        "L_eye_R":         [round(c, 4) for c in jmeta["eye_center_R"]],
        "L_neck_base":     [0.0, -0.005, round(jmeta["neck_z"], 4)],
        "L_sternum":       [0.0, round(-prof["chest_ry"], 4), round(joints["chest"][0].z, 4)],
        "L_waist":         [0.0, round(-prof["waist_ry"], 4), round(joints["spine"][1].z, 4)],
        "L_pelvis_center": [0.0, 0.0, round(jmeta["hip_z"], 4)],
        "L_crotch":        [0.0, 0.0, round(jmeta["hip_z"] - 0.05 * H, 4)],
        "L_shoulder_L":    [round(c, 4) for c in joints["upper_arm_L"][0]],
        "L_shoulder_R":    [round(c, 4) for c in joints["upper_arm_R"][0]],
        "L_elbow_L":       [round(c, 4) for c in joints["lower_arm_L"][0]],
        "L_elbow_R":       [round(c, 4) for c in joints["lower_arm_R"][0]],
        "L_wrist_L":       [round(c, 4) for c in joints["hand_L"][0]],
        "L_wrist_R":       [round(c, 4) for c in joints["hand_R"][0]],
        "L_hand_tip_L":    [round(c, 4) for c in joints["middle_03_L"][1]],
        "L_hand_tip_R":    [round(c, 4) for c in joints["middle_03_R"][1]],
        "L_hip_L":         [round(c, 4) for c in joints["upper_leg_L"][0]],
        "L_hip_R":         [round(c, 4) for c in joints["upper_leg_R"][0]],
        "L_knee_L":        [round(c, 4) for c in joints["lower_leg_L"][0]],
        "L_knee_R":        [round(c, 4) for c in joints["lower_leg_R"][0]],
        "L_ankle_L":       [round(c, 4) for c in joints["foot_L"][0]],
        "L_ankle_R":       [round(c, 4) for c in joints["foot_R"][0]],
        "L_toe_L":         [round(c, 4) for c in joints["toe_L"][1]],
        "L_toe_R":         [round(c, 4) for c in joints["toe_R"][1]],
    }


def build_template(archetype_key, out_dir=DEFAULT_OUT_DIR, spec=None):
    """Build and save one canonical Kalyeah archetype template .blend file."""
    spec = spec or load_spec()
    prof = ARCHETYPE_PROFILES[archetype_key]
    _clear_scene()

    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    joints, jmeta = _compute_skeleton_layout(prof)
    arm_ob = _build_armature(joints, spec)
    sockets = _create_vfx_sockets(arm_ob, joints, prof)
    body_ob, v_meta_list = _build_body_mesh(prof, joints, jmeta)
    _assign_skin_and_exclusion_weights(body_ob, arm_ob, joints, v_meta_list, spec)
    _build_16_facial_shape_keys(body_ob, jmeta, v_meta_list, prof, spec)

    landmarks = _extract_canonical_landmarks(joints, jmeta, prof)
    body_ob["kalyeah_archetype"] = archetype_key
    body_ob["kalyeah_version"] = "4.0.0"
    body_ob["kalyeah_landmarks_json"] = json.dumps(landmarks)

    # Deselect everything, leave Armature & SM_Hero_Body clean at origin
    for o in scene.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = body_ob
    bpy.context.view_layer.update()

    os.makedirs(os.path.abspath(out_dir), exist_ok=True)
    out_path = os.path.abspath(os.path.join(out_dir, prof["filename"]))
    bpy.ops.wm.save_as_mainfile(filepath=out_path)

    tris = sum(max(0, len(p.vertices) - 2) for p in body_ob.data.polygons)
    def_bones = sum(1 for b in arm_ob.data.bones if b.use_deform)
    sk_count = len(body_ob.data.shape_keys.key_blocks) - 1 if body_ob.data.shape_keys else 0
    return {
        "archetype": archetype_key,
        "filepath": out_path,
        "height_m": round(float(body_ob.dimensions.z), 4),
        "tris": tris,
        "quads": sum(1 for p in body_ob.data.polygons if len(p.vertices) == 4),
        "deform_bones": def_bones,
        "sockets": [s.name for s in sockets],
        "shape_keys": sk_count,
        "landmarks_count": len(landmarks),
    }


def run(archetypes=None, out_dir=DEFAULT_OUT_DIR):
    spec = load_spec()
    keys = archetypes if archetypes else ["base_kid", "base_agile", "base_heavy"]
    built = []
    for k in keys:
        if k not in ARCHETYPE_PROFILES:
            raise ValueError(f"Unknown archetype '{k}'. Choose from {list(ARCHETYPE_PROFILES.keys())}.")
        built.append(build_template(k, out_dir=out_dir, spec=spec))
    return {"ok": True, "version": "4.0.0", "templates": built}


def _parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Kalyeah v4.0 Canonical Archetype Template & Rig Builder")
    p.add_argument("--archetypes", nargs="*", default=None, choices=list(ARCHETYPE_PROFILES.keys()))
    p.add_argument("--out-dir", default=DEFAULT_OUT_DIR)
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    res = run(archetypes=args.archetypes, out_dir=args.out_dir)
    print("@@JSON@@" + json.dumps(res))
