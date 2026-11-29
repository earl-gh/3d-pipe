"""Kalyeah Automated Pre-Export QA Gate (Blender 5.2.2 LTS, Python 3.13, v4.0.0).

Validates hero characters, weapons, modular props, and non-humanoid constructs against
resources/kalyeah_spec.json AND optional frozen Phase 0 <asset>_contract.json files.
Zero external pip dependencies (pure bpy + bmesh + numpy + re + json).

Usage (Headless):
  blender -b hero.blend --factory-startup --python-exit-code 1 \
    -P kalyeah_qa_gate.py -- --mode hero --compact-kid false --contract hero_contract.json --out-json qa_report.json
"""

import argparse
import json
import math
import os
import re
import sys
from collections import Counter

try:
    import bpy  # noqa: F401
except ImportError:
    raise SystemExit((__doc__ or "") + "\nThis script runs inside Blender 5.2.2 LTS. See Usage above.")
import bmesh
import bpy
import numpy as np
from mathutils import Vector

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC_PATH = os.path.join(SKILL_DIR, "resources", "kalyeah_spec.json")

DEFAULT_VAL01_REGEX = r"^(SK|SM|T|M|MI|A|PF|VFX|UBX|USP|UCP|UCX|WPN|ENV|PROP|CST|CON)_[A-Z][A-Za-z0-9_]+$"
ARMATURE_NAME_REGEX = r"^(Armature|Rig_[A-Za-z0-9_]+|SK_[A-Za-z0-9_]+|WPN_[A-Za-z0-9_]+|CST_[A-Za-z0-9_]+)$"


def load_spec(spec_path=SPEC_PATH):
    with open(spec_path, "r", encoding="utf-8") as f:
        return json.load(f)


def _rasterize_uv_grid(bm, uv_layer, grid_res=256):
    """Pure-NumPy UV coverage rasterizer in [0, 1] tile.

    Fixes v3.1 bug: NEVER wraps u=1.0 to 0.0 via '% 1.0'! Only shifts intentional +1.0 U
    mirror-tile faces ([0.995..2.005]) back into [0..1] per face.
    """
    grid = np.zeros((grid_res, grid_res), dtype=np.uint8)
    oob_faces = 0
    total_faces = 0
    for f in bm.faces:
        total_faces += 1
        uvs = [l[uv_layer].uv for l in f.loops]
        us = [p.x for p in uvs]
        vs = [p.y for p in uvs]
        umin, umax = min(us), max(us)
        vmin, vmax = min(vs), max(vs)

        is_mirror_tile = (0.995 <= umin and umax <= 2.005 and -0.005 <= vmin and vmax <= 1.005)
        is_primary_tile = (-0.005 <= umin and umax <= 1.005 and -0.005 <= vmin and vmax <= 1.005)
        if not (is_primary_tile or is_mirror_tile):
            oob_faces += 1

        u_shift = 1.0 if is_mirror_tile else 0.0
        for i in range(1, len(uvs) - 1):
            p0, p1, p2 = uvs[0], uvs[i], uvs[i + 1]
            u0 = min(1.0, max(0.0, p0.x - u_shift))
            v0 = min(1.0, max(0.0, p0.y))
            u1 = min(1.0, max(0.0, p1.x - u_shift))
            v1 = min(1.0, max(0.0, p1.y))
            u2 = min(1.0, max(0.0, p2.x - u_shift))
            v2 = min(1.0, max(0.0, p2.y))

            x0 = max(0, min(grid_res - 1, int(math.floor(min(u0, u1, u2) * grid_res))))
            x1 = max(0, min(grid_res - 1, int(math.ceil(max(u0, u1, u2) * grid_res))))
            y0 = max(0, min(grid_res - 1, int(math.floor(min(v0, v1, v2) * grid_res))))
            y1 = max(0, min(grid_res - 1, int(math.ceil(max(v0, v1, v2) * grid_res))))
            if x1 < x0 or y1 < y0:
                continue
            xs = (np.arange(x0, x1 + 1) + 0.5) / grid_res
            ys = (np.arange(y0, y1 + 1) + 0.5) / grid_res
            gx, gy = np.meshgrid(xs, ys)
            denom = (v1 - v2) * (u0 - u2) + (u2 - u1) * (v0 - v2)
            if abs(denom) < 1e-10:
                continue
            w0 = ((v1 - v2) * (gx - u2) + (u2 - u1) * (gy - v2)) / denom
            w1 = ((v2 - v0) * (gx - u2) + (u0 - u2) * (gy - v2)) / denom
            w2 = 1.0 - w0 - w1
            inside = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
            grid[y0 : y1 + 1, x0 : x1 + 1] |= inside.astype(np.uint8)
    return grid, oob_faces, total_faces


def _rasterize_uv_coverage(bm, uv_layer, grid_res=256):
    grid, oob_faces, total_faces = _rasterize_uv_grid(bm, uv_layer, grid_res=grid_res)
    cov_pct = 100.0 * float(grid.sum()) / float(grid_res * grid_res)
    return cov_pct, oob_faces, total_faces


def _uv_face_area(uvs):
    area = 0.0
    for i in range(1, len(uvs) - 1):
        a, b, c = uvs[0], uvs[i], uvs[i + 1]
        area += 0.5 * abs((b.x - a.x) * (c.y - a.y) - (c.x - a.x) * (b.y - a.y))
    return area


def _check_normal_images(mesh_objs, spec):
    issues = []
    checked = []
    min_std = spec["textures_and_pbr"]["normal_map_qa"]["min_std_dev"]
    min_b = spec["textures_and_pbr"]["normal_map_qa"]["min_blue_channel"]
    seen = set()
    for ob in mesh_objs:
        for slot in ob.material_slots:
            mat = slot.material
            if not mat or not mat.node_tree:
                continue
            for node in mat.node_tree.nodes:
                if node.type != "TEX_IMAGE" or not node.image:
                    continue
                img = node.image
                if img.name in seen:
                    continue
                lname = img.name.lower()
                is_nrm = any(k in lname for k in ("_bumpmap", "_normal", "_n.", "_n_"))
                is_lin = any(k in lname for k in ("_maes", "_orm", "_mask", "_rough", "_metal", "_ao"))
                if (is_nrm or is_lin) and img.colorspace_settings.name != "Non-Color":
                    issues.append(f"Image '{img.name}' must be Non-Color (found '{img.colorspace_settings.name}').")
                if is_nrm and img.size[0] > 0 and img.size[1] > 0:
                    seen.add(img.name)
                    px = np.empty(len(img.pixels), dtype=np.float32)
                    img.pixels.foreach_get(px)
                    px = px.reshape(-1, img.channels)
                    if px.shape[1] >= 3:
                        std_rg = float(np.std(px[:, :2]))
                        b_p01 = float(np.percentile(px[:, 2], 1.0))
                        checked.append({"image": img.name, "std_rg": round(std_rg, 4), "b_p01": round(b_p01, 4)})
                        if std_rg < min_std:
                            issues.append(f"Normal map '{img.name}' looks flat/blank (std_rg={std_rg:.4f} < {min_std}).")
                        if b_p01 < min_b:
                            issues.append(f"Normal map '{img.name}' has inverted/crushed Z pixels (b_p01={b_p01:.3f} < {min_b}).")
    return checked, issues


def _is_body_smr(ob, target_smr_hint="SK_Hero_Body"):
    n = ob.name.lower()
    hint = (target_smr_hint or "").lower()
    if hint and n == hint:
        return True
    return "body" in n or "head" in n or "skin" in n


def _check_blendshape_coverage(existing_keys, spec, contract=None):
    """Verify v4.0 16 L/R+viseme set OR contract list OR core_blendshapes (with L/R equivalence)."""
    existing = set(existing_keys)
    missing = []

    if contract and contract.get("hero_spec", {}).get("facial_rig", {}).get("blendshape_list"):
        req = list(contract["hero_spec"]["facial_rig"]["blendshape_list"])
        for k in req:
            if k not in existing and not (f"{k}_L" in existing and f"{k}_R" in existing):
                missing.append(k)
        return missing

    v4_16 = set(spec.get("facial_rig_contract", {}).get("shapes_16_lr_and_visemes", []))
    if v4_16 and v4_16.issubset(existing):
        return []

    # Check progressive blink requirement first + core_blendshapes (accepting exact OR L/R pair OR v4.0 equivalents)
    equivalents = {
        "Blink_Half": [("Blink_Half",), ("Blink_Half_L", "Blink_Half_R")],
        "Blink_Full": [("Blink_Full",), ("Blink_Full_L", "Blink_Full_R")],
        "Brow_Angry": [("Brow_Angry",), ("Brow_Angry_L", "Brow_Angry_R")],
        "Brow_Up": [("Brow_Up",), ("Brow_Up_L", "Brow_Up_R")],
        "Mouth_Smirk": [("Mouth_Smirk",), ("Mouth_Smirk_L", "Mouth_Smirk_R"), ("Mouth_Smile_L", "Mouth_Smile_R")],
        "Mouth_Open": [("Mouth_Open",), ("Viseme_AA",), ("Vis_AA",)],
        "Mouth_Shout": [("Mouth_Shout",), ("Viseme_AA", "Viseme_OO"), ("Vis_AA", "Vis_OO")],
        "Jaw_Drop": [("Jaw_Drop",), ("Jaw_Drop_Corrective",), ("Viseme_AA",), ("Vis_AA",)],
    }
    core_shapes = spec.get("skeleton_contract", {}).get("core_blendshapes", [])
    for k in core_shapes:
        opts = equivalents.get(k, [(k,), (f"{k}_L", f"{k}_R")])
        if not any(all(name in existing for name in opt) for opt in opts):
            missing.append(k)
    return missing


def _resolve_construct_tier(tier_arg, contract):
    raw = tier_arg or (contract or {}).get("construct_spec", {}).get("construct_tier", "") or "turret_or_pet"
    low = raw.lower()
    if "micro" in low or "deploy" in low:
        return "micro_deployable"
    if "mech" in low or "large" in low or "summon" in low:
        return "mech_or_large_summon"
    return "turret_or_pet"


def run(
    objects=None,
    mode="hero",
    compact_kid=False,
    lod_level=0,
    construct_tier="",
    contract_path="",
    spec_path=SPEC_PATH,
    out_json="",
):
    spec = load_spec(spec_path)
    contract = None
    if contract_path:
        with open(contract_path, "r", encoding="utf-8") as f:
            contract = json.load(f)
        if not compact_kid and contract.get("hero_spec", {}).get("archetype") == "base_kid":
            compact_kid = True

    errors = []
    warnings = []

    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    if objects:
        targets = [bpy.data.objects[n] for n in objects if n in bpy.data.objects]
    else:
        targets = [
            o for o in bpy.context.scene.objects
            if o.visible_get()
            and o.type in {"MESH", "ARMATURE"}
            and not o.name.endswith("_Cage")
            and not o.name.startswith(("UBX_", "UCX_", "USP_", "UCP_"))
        ]

    mesh_objs = [o for o in targets if o.type == "MESH"]
    arm_objs = [o for o in targets if o.type == "ARMATURE"]

    if not mesh_objs:
        return {"pass": False, "error_count": 1, "warning_count": 0, "errors": ["No visible MESH objects found to audit."], "warnings": [], "metrics": {}}

    # VAL-01 Naming Regex
    val01_pattern = spec.get("naming_conventions", {}).get("val01_regex", DEFAULT_VAL01_REGEX)
    val01_re = re.compile(val01_pattern)
    arm_re = re.compile(ARMATURE_NAME_REGEX)
    dup_suffix_re = re.compile(r"\.\d{3}$")

    total_tris = 0
    total_ngons = 0
    total_zero_area = 0
    total_non_manifold = 0
    total_open_boundary = 0
    total_star_poles_val6_quad = 0
    total_hard_edges = 0
    total_hard_on_seam = 0
    all_mats = set()

    min_x = min_y = min_z = float("inf")
    max_x = max_y = max_z = float("-inf")
    z_band_tris = Counter()

    skin_over_limit = 0
    skin_unweighted = 0
    skin_non_norm = 0
    skin_micro_weights = 0
    shape_key_count = 0
    shape_keys_by_mesh = {}

    hero_cfg = spec["hero_budgets"]
    topo_cfg = spec["topology_and_uv"]
    skel_cfg = spec["skeleton_contract"]
    non_char = spec["non_character_budgets"]

    max_inf_allowed = hero_cfg["max_skin_influences_lod2"] if lod_level >= 2 else hero_cfg["max_skin_influences_lod0_lod1"]
    weight_tol = float(hero_cfg.get("weight_sum_tolerance", 0.0001))
    min_weight_prune = float(hero_cfg.get("min_skin_weight_prune", 0.01))

    # Collect deform bone names across ALL armatures
    all_deform_names = set()
    for a in arm_objs:
        for b in a.data.bones:
            if b.use_deform:
                all_deform_names.add(b.name)

    uv_coverages = {}
    uv_grids_by_mat = {}
    oob_total = 0

    for ob in mesh_objs:
        # Gate 0: VAL-01 Naming
        if dup_suffix_re.search(ob.name) or " " in ob.name or not val01_re.match(ob.name):
            errors.append(f"[{ob.name}] Fails VAL-01 naming regex '{val01_pattern}' (no spaces or .001 suffixes).")

        # Gate 3: Transforms & Scale
        sx, sy, sz = ob.scale
        if any(abs(s - 1.0) > 1e-4 for s in (sx, sy, sz)):
            errors.append(f"[{ob.name}] Unapplied scale {tuple(round(s, 4) for s in ob.scale)} != (1,1,1).")
        if ob.matrix_world.determinant() <= 0.0:
            errors.append(f"[{ob.name}] Negative scale determinant (inverted normals!).")
        rx, ry, rz = ob.rotation_euler
        if any(abs(r) > 1e-4 for r in (rx, ry, rz)):
            warnings.append(f"[{ob.name}] Non-zero object rotation {tuple(round(math.degrees(r), 2) for r in ob.rotation_euler)} deg.")

        # Gate 5: Materials
        used_mat_idx = {p.material_index for p in ob.data.polygons}
        for idx, slot in enumerate(ob.material_slots):
            if slot.material is None:
                errors.append(f"[{ob.name}] Empty material slot #{idx}.")
            else:
                mname = slot.material.name
                all_mats.add(mname)
                if dup_suffix_re.search(mname) or " " in mname or not val01_re.match(mname):
                    errors.append(f"[{ob.name}] Material '{mname}' fails VAL-01 naming regex.")
                if idx not in used_mat_idx:
                    warnings.append(f"[{ob.name}] Unused material slot #{idx} ('{mname}').")

        if ob.data.shape_keys and len(ob.data.shape_keys.key_blocks) > 1:
            sk_names = [kb.name for kb in ob.data.shape_keys.key_blocks[1:]]
            shape_key_count += len(sk_names)
            shape_keys_by_mesh[ob.name] = sk_names

        # Geometry audit via bmesh
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()

        face_count = len(bm.faces)
        quad_count = sum(1 for f in bm.faces if len(f.verts) == 4)
        ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
        zero_area = sum(1 for f in bm.faces if f.calc_area() < 1e-10)
        tris_ob = sum(max(0, len(f.verts) - 2) for f in bm.faces)
        total_tris += tris_ob
        total_ngons += ngons
        total_zero_area += zero_area

        # Non-manifold topology audit (wire edges, >2-face T-junctions, flipped-normal non-contiguous edges)
        for e in bm.edges:
            nf = len(e.link_faces)
            if nf == 0 or nf > 2 or (nf == 2 and not e.is_contiguous):
                total_non_manifold += 1
            elif nf == 1:
                total_open_boundary += 1

        if face_count > 0 and (quad_count / face_count) >= 0.70:
            star6 = sum(1 for v in bm.verts if len(v.link_edges) >= 6 and not v.is_boundary)
            total_star_poles_val6_quad += star6

        # Hard-Edge <-> UV-Seam Law
        uv_layer = bm.loops.layers.uv.active
        for e in bm.edges:
            if not e.smooth and len(e.link_faces) == 2:
                total_hard_edges += 1
                is_uv_split = e.seam
                if not is_uv_split and uv_layer is not None:
                    f0, f1 = e.link_faces[0], e.link_faces[1]
                    l0 = {l.vert: l[uv_layer].uv.copy() for l in f0.loops if l.vert in e.verts}
                    l1 = {l.vert: l[uv_layer].uv.copy() for l in f1.loops if l.vert in e.verts}
                    if any((l0[v] - l1[v]).length > 1e-4 for v in e.verts if v in l0 and v in l1):
                        is_uv_split = True
                if is_uv_split:
                    total_hard_on_seam += 1

        # UV Coverage (per object + combined per primary material atlas!)
        if uv_layer is not None:
            grid, oob, _ = _rasterize_uv_grid(bm, uv_layer, grid_res=256)
            cov_pct = 100.0 * float(grid.sum()) / float(256 * 256)
            oob_total += oob
            uv_coverages[ob.name] = {"coverage_pct": round(cov_pct, 2), "oob_faces": oob}
            mat_key = ob.data.materials[0].name if (ob.data.materials and ob.data.materials[0]) else ob.name
            if mat_key in uv_grids_by_mat:
                uv_grids_by_mat[mat_key] |= grid
            else:
                uv_grids_by_mat[mat_key] = grid.copy()
            if oob > 0:
                warnings.append(f"[{ob.name}] {oob} faces outside [0,1] (and not in +1.0 U mirror tile).")
        else:
            errors.append(f"[{ob.name}] Missing active UV map.")

        # World bounds
        mw = ob.matrix_world
        for v in bm.verts:
            p = mw @ v.co
            if p.x < min_x: min_x = p.x
            if p.x > max_x: max_x = p.x
            if p.y < min_y: min_y = p.y
            if p.y > max_y: max_y = p.y
            if p.z < min_z: min_z = p.z
            if p.z > max_z: max_z = p.z

        bm.free()

        # Skinning audit (whenever rigged!)
        is_skinned = bool(arm_objs) or any(vg.name in all_deform_names for vg in ob.vertex_groups)
        if is_skinned and (mode == "hero" or arm_objs):
            vg_is_def = {vg.index: (not all_deform_names or vg.name in all_deform_names) for vg in ob.vertex_groups}
            if any(vg_is_def.values()):
                for v in ob.data.vertices:
                    ws = [g.weight for g in v.groups if vg_is_def.get(g.group, False) and g.weight > 1e-6]
                    if len(ws) == 0:
                        skin_unweighted += 1
                    else:
                        if len(ws) > max_inf_allowed:
                            skin_over_limit += 1
                        if abs(sum(ws) - 1.0) > weight_tol:
                            skin_non_norm += 1
                        if any(w < min_weight_prune - 1e-6 for w in ws):
                            skin_micro_weights += 1

    # Second pass: vertical bands, Texel Density ratios, and 3D Aim-Lane clearance
    height_m = max(1e-5, max_z - min_z)
    cx = 0.5 * (min_x + max_x)

    td_accum = {
        "face_head": [0.0, 0.0],     # [uv_area, world_area]
        "back_shoulder": [0.0, 0.0],
        "midbody": [0.0, 0.0],
    }

    aim_cfg = spec.get("tps_camera_rig", {}).get("aim_lane_clear_zone_m") or hero_cfg.get("aim_lane_clearance_m", {})
    aim_x0, aim_x1 = aim_cfg.get("x_range", [0.18, 0.35])
    aim_z0_r, aim_z1_r = aim_cfg.get("z_ratio", aim_cfg.get("z_range_ratio_of_height", [0.74, 0.94]))
    aim_max_intr_pct = float(
        (contract or {}).get("qa_gates", {}).get("aim_lane_intrusion_max_pct", aim_cfg.get("max_intrusion_pct", 2.0))
    )
    aim_z0 = min_z + aim_z0_r * height_m
    aim_z1 = min_z + aim_z1_r * height_m
    aim_upper_z0 = min_z + max(0.84, aim_z0_r) * height_m
    total_verts_all = 0
    aim_box_verts = 0
    aim_upper_verts = 0

    for ob in mesh_objs:
        mw = ob.matrix_world
        mw_nrm = mw.to_3x3()
        uv_act = ob.data.uv_layers.active
        for v in ob.data.vertices:
            total_verts_all += 1
            p = mw @ v.co
            # In Blender (-Y forward, +Z up), character RIGHT shoulder is -X (F x U = (-1,0,0))
            dx = cx - p.x
            if aim_x0 <= dx <= aim_x1 and aim_z0 <= p.z <= aim_z1:
                aim_box_verts += 1
                if p.z >= aim_upper_z0:
                    aim_upper_verts += 1

        for p in ob.data.polygons:
            cz = (mw @ p.center).z
            rel = (cz - min_z) / height_m
            band = "head_80_100" if rel >= 0.80 else ("upper_50_80" if rel >= 0.50 else "lower_0_50")
            z_band_tris[band] += max(0, len(p.vertices) - 2)

            if uv_act is not None and p.area > 1e-10:
                uvs = [uv_act.data[li].uv for li in p.loop_indices]
                ua = _uv_face_area(uvs)
                wa = p.area
                wn = (mw_nrm @ p.normal).normalized()
                if rel >= 0.80:
                    td_accum["face_head"][0] += ua
                    td_accum["face_head"][1] += wa
                if 0.68 <= rel <= 0.92 and wn.y > 0.2:
                    td_accum["back_shoulder"][0] += ua
                    td_accum["back_shoulder"][1] += wa
                elif 0.30 <= rel < 0.78:
                    td_accum["midbody"][0] += ua
                    td_accum["midbody"][1] += wa

    def _td(key):
        ua, wa = td_accum[key]
        return math.sqrt(ua / wa) if (wa > 1e-8 and ua > 1e-10) else 0.0

    mid_td = _td("midbody")
    face_td_ratio = (_td("face_head") / mid_td) if mid_td > 1e-8 else 0.0
    back_td_ratio = (_td("back_shoulder") / mid_td) if mid_td > 1e-8 else 0.0

    # Gate 1: Zero N-Gons, Zero-Area, Zero Non-Manifold
    if total_ngons > topo_cfg["max_ngons"]:
        errors.append(f"N-gons detected: {total_ngons} (must be 0).")
    if total_zero_area > topo_cfg["max_zero_area_faces"]:
        errors.append(f"Zero-area degenerate faces: {total_zero_area} (must be 0).")
    if total_non_manifold > 0:
        errors.append(f"Non-manifold edges detected: {total_non_manifold} (must be 0).")

    # Gate 2: Star poles (quad-authored meshes)
    if total_star_poles_val6_quad > 0:
        warnings.append(f"{total_star_poles_val6_quad} interior Val>=6 star poles found on quad-dominant meshes (verify none on face/joints).")

    # Gate 3b: Ground Z=0 vs Weapon Grip-at-Origin (0,0,0)
    if mode == "weapon":
        # Weapons anchor primary grip at (0,0,0) facing -Y (exempt from ground Z=0 rule!)
        origin_near_bounds = (min_x <= 0.35 and max_x >= -0.35 and min_y <= 0.60 and max_y >= -1.20 and min_z <= 0.25 and max_z >= -0.35)
        if not origin_near_bounds:
            warnings.append(f"Weapon bounds X[{min_x:.3f},{max_x:.3f}] Y[{min_y:.3f},{max_y:.3f}] Z[{min_z:.3f},{max_z:.3f}] appear far from grip origin (0,0,0).")
    else:
        allow_float = bool((contract or {}).get("construct_spec", {}).get("allow_floating", False))
        if not allow_float and abs(min_z - spec["dcc"]["ground_z"]) > 0.015:
            errors.append(f"Mesh lowest Z={min_z:.4f} m (must rest on ground Z=0.000 m +/-0.015 m).")

    # Gate 4 & 5: Mode-Specific Poly, Material, SMR, & Socket Budgets
    contract_budgets = (contract or {}).get("budgets", {})
    lod_scale = 1.0 if lod_level == 0 else (0.50 if lod_level == 1 else 0.25)

    if mode == "hero":
        if lod_level == 0:
            cap_max = int(
                contract_budgets.get("lod0_tris_max")
                or (hero_cfg["lod0_flagship_tris_compact_kid"][1] if compact_kid else hero_cfg["lod0_flagship_tris_standard"][1])
            )
        elif lod_level == 1:
            cap_max = int(contract_budgets.get("lod1_tris_max") or hero_cfg["lod1_mid_tris"][1])
        else:
            cap_max = int(contract_budgets.get("lod2_tris_max") or hero_cfg["lod2_far_budget_tris"][1])
        if total_tris > cap_max:
            errors.append(f"Hero LOD{lod_level} triangle count {total_tris:,} exceeds cap {cap_max:,}.")

        max_smr = int(contract_budgets.get("max_skinned_mesh_renderers", hero_cfg.get("max_skinned_mesh_renderers_exported", 2)))
        if len(mesh_objs) > max_smr:
            errors.append(f"Hero exports {len(mesh_objs)} SMRs (hard max {max_smr}: Body + GearHair).")

        max_mats_hard = int(hero_cfg.get("max_materials_with_vfx_slot", 3))
        max_mats_target = int(contract_budgets.get("max_materials_gameplay", hero_cfg.get("max_materials_gameplay", 2)))
        if len(all_mats) > max_mats_hard:
            errors.append(f"Hero uses {len(all_mats)} materials (hard max {max_mats_hard}, target <={max_mats_target}).")
        elif len(all_mats) > max_mats_target:
            warnings.append(f"Hero uses {len(all_mats)} materials (target <={max_mats_target} for 6v6 mobile draw calls).")

        # Contract anthropometry height check
        if contract and contract.get("hero_spec", {}).get("anthropometry"):
            anth = contract["hero_spec"]["anthropometry"]
            tgt_h = float(anth["target_height_m"])
            tol_h = float(anth.get("height_tolerance_m", 0.03))
            if abs(height_m - tgt_h) > tol_h:
                errors.append(f"Hero height {height_m:.3f}m outside contract target {tgt_h:.3f}m +/-{tol_h:.3f}m.")

    elif mode == "weapon":
        base_cap = int(contract_budgets.get("lod0_tris_max") or non_char["hero_weapon_3p_tris"][1])
        cap_max = int(round(base_cap * lod_scale))
        if total_tris > cap_max:
            errors.append(f"Weapon LOD{lod_level} triangle count {total_tris:,} exceeds cap {cap_max:,}.")
        max_mats_w = int(contract_budgets.get("max_materials_gameplay", 2))
        if len(all_mats) > max(2, max_mats_w):
            errors.append(f"Weapon uses {len(all_mats)} materials (max 2).")
        elif len(all_mats) > 1:
            warnings.append(f"Weapon uses {len(all_mats)} materials (target 1 opaque atlas).")

    elif mode == "prop":
        base_cap = int(contract_budgets.get("lod0_tris_max") or non_char["hero_prop_tris"][1])
        cap_max = int(round(base_cap * lod_scale))
        if total_tris > cap_max:
            errors.append(f"Prop LOD{lod_level} triangle count {total_tris:,} exceeds cap {cap_max:,}.")
        if len(all_mats) > 2:
            errors.append(f"Prop uses {len(all_mats)} materials (max 2).")
        elif len(all_mats) > 1:
            warnings.append(f"Prop uses {len(all_mats)} materials (target 1).")

    elif mode == "construct":
        tier_key = _resolve_construct_tier(construct_tier, contract)
        c_cfg = spec.get("construct_budgets", {}).get(tier_key, {"tris_lod0": [4000, 10000], "max_materials": 1, "max_bones": 24})
        base_cap = int(contract_budgets.get("lod0_tris_max") or c_cfg["tris_lod0"][1])
        cap_max = int(round(base_cap * lod_scale))
        if total_tris > cap_max:
            errors.append(f"Construct ({tier_key}) LOD{lod_level} tris {total_tris:,} exceeds cap {cap_max:,}.")
        c_max_mats = int(contract_budgets.get("max_materials_gameplay") or c_cfg.get("max_materials", 2))
        if len(all_mats) > c_max_mats:
            errors.append(f"Construct ({tier_key}) uses {len(all_mats)} materials (cap {c_max_mats}).")

    # Gate 7: Hard-Edge <-> UV-Seam
    hard_pct = 100.0 if total_hard_edges == 0 else (100.0 * total_hard_on_seam / total_hard_edges)
    if total_hard_edges > 0 and hard_pct < topo_cfg["hard_edge_on_uv_seam_required_pct"] - 0.1:
        errors.append(f"Hard-Edge <-> UV-Seam compliance {hard_pct:.1f}% ({total_hard_on_seam}/{total_hard_edges}) — must be 100%.")

    # Gate 8: Combined UV Atlas Coverage >= min_uv_coverage_pct
    min_uv_cov = float(contract_budgets.get("min_uv_coverage_pct", topo_cfg.get("min_uv_coverage_pct", 72.0)))
    mat_uv_cov = {}
    for mkey, grid in uv_grids_by_mat.items():
        pct = 100.0 * float(grid.sum()) / float(256 * 256)
        mat_uv_cov[mkey] = round(pct, 2)
        if pct < min_uv_cov:
            errors.append(f"Material atlas '{mkey}' UV coverage {pct:.1f}% is below minimum {min_uv_cov:.1f}%.")

    # Gate 9: Hero LOD0 Vertical Tri Share, TD Ratios & Aim-Lane Clearance
    head_pct = (100.0 * z_band_tris["head_80_100"] / total_tris) if total_tris > 0 else 0.0
    upper_pct = (100.0 * z_band_tris["upper_50_80"] / total_tris) if total_tris > 0 else 0.0
    aim_box_pct = (100.0 * aim_box_verts / total_verts_all) if total_verts_all > 0 else 0.0
    aim_upper_pct = (100.0 * aim_upper_verts / total_verts_all) if total_verts_all > 0 else 0.0

    if mode == "hero" and lod_level == 0:
        h_lo, h_hi = hero_cfg.get("head_hair_tri_share_pct", [35.0, 42.0])
        u_lo, u_hi = hero_cfg.get("upper_torso_back_cape_tri_share_pct", [28.0, 34.0])
        if not (h_lo <= head_pct <= h_hi):
            errors.append(f"Hero LOD0 head/upper-20% tri share {head_pct:.1f}% outside spec [{h_lo:.1f}%, {h_hi:.1f}%].")
        if not (u_lo <= upper_pct <= u_hi):
            errors.append(f"Hero LOD0 upper-torso (50-80% H) tri share {upper_pct:.1f}% outside spec [{u_lo:.1f}%, {u_hi:.1f}%].")

        ftd_lo, ftd_hi = topo_cfg.get("face_to_midbody_td_ratio", [1.5, 1.85])
        btd_lo, btd_hi = topo_cfg.get("back_hair_shoulder_to_midbody_td_ratio", [1.2, 1.6])
        if mid_td > 1e-8:
            if face_td_ratio < ftd_lo - 0.05 or face_td_ratio > ftd_hi + 0.15:
                errors.append(f"Face-to-midbody TD ratio {face_td_ratio:.2f}x outside spec [{ftd_lo:.2f}x, {ftd_hi:.2f}x].")
            if back_td_ratio > 0.0 and (back_td_ratio < btd_lo - 0.05 or back_td_ratio > btd_hi + 0.15):
                errors.append(f"Back-hair/shoulder-to-midbody TD ratio {back_td_ratio:.2f}x outside spec [{btd_lo:.2f}x, {btd_hi:.2f}x].")

        if aim_upper_pct > aim_max_intr_pct:
            errors.append(
                f"Right-shoulder aim-lane upper sightline intrusion {aim_upper_pct:.2f}% ({aim_upper_verts} verts) exceeds cap {aim_max_intr_pct:.2f}%."
            )

    # Gate 10: Normal & Linear Texture Checks
    nrm_stats, tex_issues = _check_normal_images(mesh_objs, spec)
    errors.extend(tex_issues)

    # Gate 11 & 12: ALL Armatures, Bones, Twist Parenting, Springs, Sockets, BlendShapes & Skinning
    bone_count_def = 0
    spring_bone_count = 0
    missing_core_bones = []
    missing_sockets = []
    leaf_end_bones = []
    twist_parent_errors = []
    missing_blendshapes = []

    spring_prefixes = tuple(skel_cfg.get("dynamic_leaf_prefixes", ("def_cape_", "def_hair_", "def_cloth_", "def_strap_")))
    scene_empties = {o.name for o in bpy.context.scene.objects if o.type == "EMPTY"}
    for e_name in scene_empties:
        if e_name.startswith("socket_") and (dup_suffix_re.search(e_name) or " " in e_name):
            errors.append(f"Socket empty '{e_name}' has invalid duplicate/space suffix.")

    if mode == "hero" and len(arm_objs) > 1:
        errors.append(f"Hero has {len(arm_objs)} armatures ({[a.name for a in arm_objs]}); must have exactly 1 unified Generic Armature.")

    all_arm_bone_names = set()
    for arm in arm_objs:
        if dup_suffix_re.search(arm.name) or not arm_re.match(arm.name):
            warnings.append(f"Armature '{arm.name}' name does not match standard pattern ('Armature' or 'Rig_<Name>').")
        if any(abs(s - 1.0) > 1e-4 for s in arm.scale):
            errors.append(f"Armature '{arm.name}' has unapplied scale {tuple(round(s, 4) for s in arm.scale)}.")
        roots = [b.name for b in arm.data.bones if b.parent is None]
        expected_root = "wpn_root" if mode == "weapon" else "root"
        if len(roots) != 1 or roots[0].lower() != expected_root:
            warnings.append(f"Armature '{arm.name}' root bones={roots} (expected single '{expected_root}').")
        ends = [b.name for b in arm.data.bones if b.name.endswith("_end")]
        if ends:
            leaf_end_bones.extend(ends)
            errors.append(f"Armature '{arm.name}' has {len(ends)} stray '_end' leaf bones: {ends[:5]}.")

        def_bones = [b for b in arm.data.bones if b.use_deform]
        all_arm_bone_names.update(b.name for b in arm.data.bones)
        bone_count_def += len(def_bones)
        spring_bone_count += sum(
            1 for b in def_bones
            if any(b.name.lower().startswith(p) for p in spring_prefixes) or b.name.lower().startswith("spring_")
        )

        # Verify child twist bone parenting law on heroes
        if mode == "hero":
            twist_spec = skel_cfg.get("twist_bones_spec", {})
            for tb_name, tb_info in twist_spec.items():
                tb = arm.data.bones.get(tb_name)
                if tb is not None:
                    req_parent = tb_info.get("parent")
                    if tb.parent is None or tb.parent.name != req_parent:
                        msg = f"Twist bone '{tb_name}' parent is '{tb.parent.name if tb.parent else None}' (MUST be child of '{req_parent}')."
                        twist_parent_errors.append(msg)
                        errors.append(msg)

    if mode == "hero" and arm_objs:
        min_b0 = max(55, int(hero_cfg.get("min_deform_bones_lod0", 55)))
        max_b = (
            int(hero_cfg.get("max_deform_bones_lod0", 75))
            if lod_level == 0
            else (int(hero_cfg.get("max_deform_bones_lod1", 55)) if lod_level == 1 else int(hero_cfg.get("max_deform_bones_lod2", 32)))
        )
        if lod_level == 0 and bone_count_def < min_b0:
            errors.append(f"Hero LOD0 deform bone count {bone_count_def} is below minimum {min_b0}.")
        if bone_count_def > max_b:
            errors.append(f"Hero LOD{lod_level} deform bone count {bone_count_def} exceeds cap {max_b}.")

        max_spr = (
            int(contract_budgets.get("dynamic_spring_bones_lod0_max", hero_cfg.get("max_dynamic_spring_bones_lod0", 12)))
            if lod_level == 0
            else (int(hero_cfg.get("max_dynamic_spring_bones_lod1", 6)) if lod_level == 1 else int(hero_cfg.get("max_dynamic_spring_bones_lod2", 0)))
        )
        if spring_bone_count > max_spr:
            errors.append(f"Hero LOD{lod_level} dynamic spring bone count {spring_bone_count} exceeds cap {max_spr}.")

        if lod_level == 0:
            for req_b in skel_cfg.get("core_deform_bones", []):
                if req_b not in all_deform_names:
                    missing_core_bones.append(req_b)
            if missing_core_bones:
                errors.append(f"Missing core_deform_bones (or use_deform=False): {missing_core_bones[:10]}.")

        req_sockets = (
            contract.get("hero_spec", {}).get("skeleton", {}).get("mandatory_sockets")
            if contract and contract.get("hero_spec", {}).get("skeleton", {}).get("mandatory_sockets")
            else skel_cfg.get("mandatory_vfx_sockets", [])
        )
        for sock in req_sockets:
            if sock not in all_arm_bone_names and sock not in scene_empties:
                missing_sockets.append(sock)
        if missing_sockets:
            errors.append(f"Missing mandatory Hero VFX sockets: {missing_sockets}.")

    elif mode == "weapon":
        req_w_socks = (
            contract.get("weapon_spec", {}).get("sockets")
            if contract and contract.get("weapon_spec", {}).get("sockets")
            else (["socket_muzzle"] if arm_objs else [])
        )
        for sock in req_w_socks:
            alt_ok = (sock == "socket_muzzle" and ("socket_weapon_muzzle" in all_arm_bone_names or "socket_weapon_muzzle" in scene_empties))
            if sock not in all_arm_bone_names and sock not in scene_empties and not alt_ok:
                missing_sockets.append(sock)
        if missing_sockets:
            errors.append(f"Missing required Weapon sockets: {missing_sockets}.")

    elif mode == "construct":
        tier_key = _resolve_construct_tier(construct_tier, contract)
        c_cfg = spec.get("construct_budgets", {}).get(tier_key, {})
        c_max_b = int(c_cfg.get("max_bones", 24))
        if arm_objs and bone_count_def > c_max_b:
            errors.append(f"Construct ({tier_key}) deform bone count {bone_count_def} exceeds cap {c_max_b}.")
        req_c_socks = (contract or {}).get("construct_spec", {}).get("sockets", [])
        for sock in req_c_socks:
            if sock not in all_arm_bone_names and sock not in scene_empties:
                missing_sockets.append(sock)
        if missing_sockets:
            errors.append(f"Missing required Construct sockets: {missing_sockets}.")

    # Skinning weight errors
    if skin_over_limit > 0:
        errors.append(f"{skin_over_limit} vertices exceed max {max_inf_allowed} bone influences.")
    if skin_unweighted > 0:
        errors.append(f"{skin_unweighted} vertices have 0 deform bone weights.")
    if skin_non_norm > 0:
        errors.append(f"{skin_non_norm} vertices have non-normalized skin weight sum != 1.0 (+/-{weight_tol}).")
    if skin_micro_weights > 0:
        errors.append(f"{skin_micro_weights} vertices carry unpruned micro-weights < {min_weight_prune}.")

    # BlendShape target SMR & core shape key checks (Hero mode)
    if mode == "hero":
        target_smr_hint = (
            (contract or {}).get("hero_spec", {}).get("facial_rig", {}).get("target_smr")
            or skel_cfg.get("blendshapes_target_smr", "SK_Hero_Body")
        )
        if lod_level == 0:
            body_keys = []
            for ob in mesh_objs:
                keys = shape_keys_by_mesh.get(ob.name, [])
                if _is_body_smr(ob, target_smr_hint):
                    body_keys.extend(keys)
                elif keys:
                    errors.append(f"Non-body SMR '{ob.name}' carries {len(keys)} BlendShapes (BlendShapes MUST live exclusively on Body SMR!).")
            missing_blendshapes = _check_blendshape_coverage(body_keys, spec, contract=contract)
            if missing_blendshapes:
                errors.append(f"Body SMR missing required core/L-R BlendShapes: {missing_blendshapes}.")
        else:
            if shape_key_count > 0:
                errors.append(f"Hero LOD{lod_level} retains {shape_key_count} BlendShapes (must be 0 on LOD1/LOD2!).")

    metrics = {
        "version": "4.0.0",
        "mode": mode,
        "lod_level": lod_level,
        "contract_checked": contract_path or None,
        "mesh_objects": [o.name for o in mesh_objs],
        "smr_count": len(mesh_objs),
        "armatures": [a.name for a in arm_objs],
        "total_tris": total_tris,
        "total_ngons": total_ngons,
        "total_zero_area_faces": total_zero_area,
        "non_manifold_edges": total_non_manifold,
        "open_boundary_edges": total_open_boundary,
        "quad_star_poles_val6_plus": total_star_poles_val6_quad,
        "height_m": round(height_m, 4),
        "min_z_m": round(min_z, 4),
        "head_80_100_tris_pct": round(head_pct, 2),
        "upper_50_80_tris_pct": round(upper_pct, 2),
        "face_to_midbody_td_ratio": round(face_td_ratio, 3),
        "back_hair_shoulder_to_midbody_td_ratio": round(back_td_ratio, 3),
        "aim_lane_3d_box_verts": aim_box_verts,
        "aim_lane_3d_box_pct": round(aim_box_pct, 3),
        "aim_lane_upper_sightline_verts": aim_upper_verts,
        "aim_lane_upper_sightline_pct": round(aim_upper_pct, 3),
        "unique_materials": sorted(all_mats),
        "material_count": len(all_mats),
        "hard_edges": total_hard_edges,
        "hard_edge_on_uv_seam_pct": round(hard_pct, 2),
        "uv_coverages_per_mesh": uv_coverages,
        "uv_coverages_per_material": mat_uv_cov,
        "normal_maps_checked": nrm_stats,
        "deform_bones": bone_count_def,
        "dynamic_spring_bones": spring_bone_count,
        "missing_core_bones": missing_core_bones,
        "twist_parent_errors": twist_parent_errors,
        "shape_keys": shape_key_count,
        "missing_blendshapes": missing_blendshapes,
        "skin_over_limit_verts": skin_over_limit,
        "skin_unweighted_verts": skin_unweighted,
        "skin_non_normalized_verts": skin_non_norm,
        "skin_micro_weight_verts": skin_micro_weights,
        "missing_sockets": missing_sockets,
    }

    report = {
        "pass": len(errors) == 0,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
        "metrics": metrics,
    }

    if out_json:
        os.makedirs(os.path.dirname(os.path.abspath(out_json)), exist_ok=True)
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)

    return report


def _parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Kalyeah v4.0 Pre-Export QA Gate")
    p.add_argument("--objects", nargs="*", default=None)
    p.add_argument("--mode", choices=["hero", "weapon", "prop", "construct"], default="hero")
    p.add_argument("--compact-kid", type=lambda s: s.lower() == "true", default=False)
    p.add_argument("--lod", type=int, default=0)
    p.add_argument("--construct-tier", default="")
    p.add_argument("--contract", default="")
    p.add_argument("--out-json", default="")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    res = run(
        objects=args.objects,
        mode=args.mode,
        compact_kid=args.compact_kid,
        lod_level=args.lod,
        construct_tier=args.construct_tier,
        contract_path=args.contract,
        out_json=args.out_json,
    )
    print("@@JSON@@" + json.dumps(res))
    if not res["pass"]:
        sys.exit(1)
