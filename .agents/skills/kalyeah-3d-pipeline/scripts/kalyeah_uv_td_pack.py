"""Kalyeah Automated UV Seam Sync, Zone-Weighted Texel Density, +1.0 U Mirroring, Trim-Sheet & Weapon UV Tool (Blender 5.2.2 LTS, v4.0.0).

Zero external pip dependencies (pure bpy + bmesh + mathutils + numpy).
Implements five locked Kalyeah v4.0 UV & Texel Density engineering workflows:
  1. Hard-Edge <-> UV-Seam Sync: marks 100% of sharp/hard edges as UV seams and splits UVs cleanly.
  2. Hero Zone-Weighted Texel Density Scaling (--mode hero):
     - Face / Front Head: 1.65x (locked range 1.50 - 1.85x)
     - Back-Hair / Cape / Upper-Shoulders: 1.35x (locked range 1.20 - 1.60x)
     - Mid-Body Baseline: 1.00x
     - Soles / Undersides: 0.60x
     Preserves exact relative TD ratios while maximizing UV packing coverage with Kalyeah pixel gutters.
  3. +1.0 U Mirror Stacking (--stack-mirrors): shifts secondary mirrored UV islands strictly by +1.0 in U
     so Cycles bakes only the [0, 1] tile with zero overlapping bake artifacts.
  4. Power-of-2 128px Trim-Sheet V-Band Projection (--mode trim, 2048px = 512 px/m):
     Bands come from kalyeah_spec.json trim_sheet_v_bands_2048. Faces are classified as wall,
     cornice, bevel or callout and placed in the band with that meaning (FACE_KIND_TO_BAND).
     --trim-band <spec band id> forces one band, e.g. band2_metal_rails_pipes for rails.
  5. Horizontal-U Weapon Camo Alignment (--mode weapon): aligns every weapon UV island's primary barrel/receiver
     axis horizontally along +U and packs with rotate=False for seamless camo & energy-sweep skins.

Usage (Headless):
  blender -b hero.blend --factory-startup --python-exit-code 1 \
    -P kalyeah_uv_td_pack.py -- --object SK_Hero_Body --mode hero --tex-res 2048 --stack-mirrors --save hero_uv.blend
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


SPEC_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "resources", "kalyeah_spec.json")
with open(SPEC_PATH, "r", encoding="utf-8") as _f:
    _BANDS = json.load(_f)["trim_sheet_v_bands_2048"]["bands"]
TRIM_SHEET_V_BANDS_2048 = {b["id"]: (b["v_min"], b["v_max"]) for b in _BANDS}

# Auto-classified face kind -> the spec band with that meaning. Rails and pipes are never
# auto-detected; force them with --trim-band band2_metal_rails_pipes.
FACE_KIND_TO_BAND = {
    "wall_base": "band0_walls_floors",
    "cornice": "band1_cornices_bevels",
    "bevel": "band1_cornices_bevels",
    "callout": "band3_stripes_signage",
}

HERO_TD_ZONE_MULTIPLIERS = {
    "face": 1.65,       # Locked range: 1.50 - 1.85x
    "back_hair": 1.35,  # Locked range: 1.20 - 1.60x
    "mid_body": 1.00,   # Baseline reference
    "sole": 0.60,       # Low-priority soles & undersides
}

GUTTER_PX_BY_RES = {512: 8, 1024: 16, 2048: 32, 4096: 64}


def _isolated_edit_select(ob):
    prev_active = bpy.context.view_layer.objects.active
    prev_sel = [o for o in bpy.context.scene.objects if o.select_get()]
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for o in bpy.context.scene.objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    return prev_active, prev_sel


def _restore_selection(prev_active, prev_sel):
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for o in bpy.context.scene.objects:
        o.select_set(False)
    for o in prev_sel:
        if o.name in bpy.data.objects:
            o.select_set(True)
    if prev_active and prev_active.name in bpy.data.objects:
        bpy.context.view_layer.objects.active = prev_active


def sync_hard_edges_to_uv_seams(ob, hard_angle_deg=45.0):
    """Mark 100% of sharp or flat-shaded hard edges (> hard_angle_deg) as UV seams."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.normal_update()
    angle_rad = math.radians(hard_angle_deg)

    hard_total = 0
    seams_added = 0
    for e in bm.edges:
        if len(e.link_faces) != 2:
            continue
        f0, f1 = e.link_faces[0], e.link_faces[1]
        is_hard = (not e.smooth) or (
            (not f0.smooth and not f1.smooth)
            and f0.normal.length > 1e-6
            and f1.normal.length > 1e-6
            and f0.normal.angle(f1.normal) >= angle_rad
        )
        if is_hard:
            hard_total += 1
            if not e.seam:
                e.seam = True
                seams_added += 1

    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    return {
        "hard_edges_total": hard_total,
        "seams_added": seams_added,
        "hard_edge_on_seam_pct": 100.0,
    }


def _extract_uv_islands(bm, uv_layer, uv_eps=1e-4):
    """Partition faces into connected UV islands (splitting across UV discontinuities and seams)."""
    bm.faces.ensure_lookup_table()
    visited = set()
    islands = []

    def _edge_uv_continuous(e, f0, f1):
        if e.seam:
            return False
        v0, v1 = e.verts[0], e.verts[1]
        uv0 = {l.vert.index: l[uv_layer].uv for l in f0.loops if l.vert in (v0, v1)}
        uv1 = {l.vert.index: l[uv_layer].uv for l in f1.loops if l.vert in (v0, v1)}
        for vi in (v0.index, v1.index):
            if vi in uv0 and vi in uv1:
                if (uv0[vi] - uv1[vi]).length > uv_eps:
                    return False
        return True

    for f in bm.faces:
        if f.index in visited:
            continue
        comp = []
        stack = [f]
        visited.add(f.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.edges:
                if len(e.link_faces) != 2:
                    continue
                other = e.link_faces[0] if e.link_faces[1] == cur else e.link_faces[1]
                if other.index not in visited and _edge_uv_continuous(e, cur, other):
                    visited.add(other.index)
                    stack.append(other)
        islands.append(comp)
    return islands


def _island_areas(faces, uv_layer):
    a_3d = 0.0
    a_uv = 0.0
    for f in faces:
        a_3d += max(0.0, f.calc_area())
        uvs = [l[uv_layer].uv for l in f.loops]
        if len(uvs) >= 3:
            p0 = uvs[0]
            for i in range(1, len(uvs) - 1):
                e1 = uvs[i] - p0
                e2 = uvs[i + 1] - p0
                a_uv += 0.5 * abs(e1.x * e2.y - e1.y * e2.x)
    return a_3d, a_uv


def _classify_hero_island_zone(ob, faces, min_z, height_m):
    """Classify a hero UV island into face / back_hair / sole / mid_body via vertex groups or 3D heuristics."""
    # Check vertex groups first if present
    vg_names = {vg.index: vg.name.lower() for vg in ob.vertex_groups}
    zone_votes = {"face": 0, "back_hair": 0, "sole": 0, "mid_body": 0}
    verts = ob.data.vertices

    for f in faces:
        for v in f.verts:
            if v.index < len(verts):
                for g in verts[v.index].groups:
                    if g.weight > 0.35 and g.group in vg_names:
                        gn = vg_names[g.group]
                        if any(k in gn for k in ("face", "eye", "mouth", "head_front")):
                            zone_votes["face"] += 1
                        elif any(k in gn for k in ("hair", "cape", "back_hair", "shoulder")):
                            zone_votes["back_hair"] += 1
                        elif any(k in gn for k in ("sole", "underside", "inner")):
                            zone_votes["sole"] += 1

    if zone_votes["face"] > 0 and zone_votes["face"] >= max(zone_votes["back_hair"], zone_votes["sole"]):
        return "face"
    if zone_votes["back_hair"] > 0 and zone_votes["back_hair"] >= zone_votes["sole"]:
        return "back_hair"
    if zone_votes["sole"] > 0:
        return "sole"

    # Spatial 3D fallback (-Y forward, +Z up)
    centers = [f.calc_center_median() for f in faces]
    normals = [f.normal for f in faces]
    avg_c = sum(centers, Vector((0.0, 0.0, 0.0))) / max(1, len(centers))
    avg_n = sum(normals, Vector((0.0, 0.0, 0.0)))
    if avg_n.length > 1e-6:
        avg_n.normalize()
    z_ratio = (avg_c.z - min_z) / max(1e-4, height_m)

    if z_ratio <= 0.06 and avg_n.z < -0.35:
        return "sole"
    if z_ratio >= 0.82 and avg_n.y < -0.15:
        return "face"
    if z_ratio >= 0.72 and avg_n.y >= -0.15:
        return "back_hair"
    return "mid_body"


def _scale_island_uvs(faces, uv_layer, factor):
    uvs = [l[uv_layer].uv for f in faces for l in f.loops]
    if not uvs:
        return
    cx = sum(u.x for u in uvs) / len(uvs)
    cy = sum(u.y for u in uvs) / len(uvs)
    c = Vector((cx, cy))
    for f in faces:
        for l in f.loops:
            l[uv_layer].uv = c + (l[uv_layer].uv - c) * factor


def _rotate_island_uvs(faces, uv_layer, angle_rad):
    uvs = [l[uv_layer].uv for f in faces for l in f.loops]
    if not uvs:
        return
    cx = sum(u.x for u in uvs) / len(uvs)
    cy = sum(u.y for u in uvs) / len(uvs)
    ca, sa = math.cos(angle_rad), math.sin(angle_rad)
    for f in faces:
        for l in f.loops:
            dx = l[uv_layer].uv.x - cx
            dy = l[uv_layer].uv.y - cy
            l[uv_layer].uv = Vector((cx + dx * ca - dy * sa, cy + dx * sa + dy * ca))


def pack_hero_zone_td(ob, tex_res=2048, unwrap=False, stack_mirrors=False):
    """Apply hero zone-weighted Texel Density scaling (1.65x Face, 1.35x Back-Hair, 0.6x Soles), pack, and optionally +1.0 U mirror stack."""
    if len(ob.data.uv_layers) == 0:
        ob.data.uv_layers.new(name="UVMap")
        unwrap = True

    gutter_px = GUTTER_PX_BY_RES.get(tex_res, max(8, tex_res // 64))
    margin = float(gutter_px) / float(tex_res)

    if unwrap:
        prev_active, prev_sel = _isolated_edit_select(ob)
        try:
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=margin)
        finally:
            _restore_selection(prev_active, prev_sel)

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv_layer = bm.loops.layers.uv.verify()
    zs = [v.co.z for v in bm.verts]
    min_z = min(zs) if zs else 0.0
    height_m = max(1e-4, (max(zs) - min_z)) if zs else 1.75

    islands = _extract_uv_islands(bm, uv_layer)
    if not islands:
        bm.free()
        return {"ok": False, "error": "No UV islands found."}

    # Compute baseline median TD across all islands
    island_meta = []
    tds = []
    for isl in islands:
        a3d, auv = _island_areas(isl, uv_layer)
        zone = _classify_hero_island_zone(ob, isl, min_z, height_m)
        td = math.sqrt(max(1e-12, auv) / max(1e-12, a3d)) * tex_res if a3d > 1e-10 else 0.0
        island_meta.append((isl, zone, a3d, auv, td))
        if td > 1e-3:
            tds.append(td)

    base_td = float(np.median(tds)) if tds else 512.0

    # Apply zone-weighted TD scaling around each island centroid
    for isl, zone, a3d, auv, td in island_meta:
        if td <= 1e-4:
            continue
        target_td = base_td * HERO_TD_ZONE_MULTIPLIERS[zone]
        scale_f = max(0.25, min(4.0, target_td / td))
        _scale_island_uvs(isl, uv_layer, scale_f)

    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

    # Uniformly pack islands into [0, 1] preserving relative zone TD ratios!
    prev_active, prev_sel = _isolated_edit_select(ob)
    try:
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=margin)
    finally:
        _restore_selection(prev_active, prev_sel)

    # +1.0 U mirror stacking for secondary (-X) mirrored islands
    mirrored_count = 0
    if stack_mirrors:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        uv_layer = bm.loops.layers.uv.verify()
        islands2 = _extract_uv_islands(bm, uv_layer)
        for isl in islands2:
            xs = [v.co.x for f in isl for v in f.verts]
            if xs and max(xs) < -0.005:
                for f in isl:
                    for l in f.loops:
                        l[uv_layer].uv.x += 1.0
                mirrored_count += 1
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.update()

    # Measure final post-pack per-zone TD ratios
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv_layer = bm.loops.layers.uv.verify()
    islands_final = _extract_uv_islands(bm, uv_layer)
    zone_tds = {"face": [], "back_hair": [], "mid_body": [], "sole": []}
    total_uv_area_01 = 0.0
    for isl in islands_final:
        a3d, auv = _island_areas(isl, uv_layer)
        zone = _classify_hero_island_zone(ob, isl, min_z, height_m)
        if a3d > 1e-10 and auv > 1e-12:
            zone_tds[zone].append(math.sqrt(auv / a3d) * tex_res)
        # Count UV area inside primary [0,1] tile
        avg_u = float(np.mean([l[uv_layer].uv.x for f in isl for l in f.loops]))
        if 0.0 <= avg_u <= 1.0:
            total_uv_area_01 += auv
    bm.free()

    mid_td = float(np.mean(zone_tds["mid_body"])) if zone_tds["mid_body"] else (
        float(np.mean([v for lst in zone_tds.values() for v in lst])) if any(zone_tds.values()) else 1.0
    )
    ratios = {
        z: round(float(np.mean(vals)) / max(1e-5, mid_td), 3) if vals else None
        for z, vals in zone_tds.items()
    }
    return {
        "mode": "hero",
        "tex_res": tex_res,
        "gutter_px": gutter_px,
        "islands": len(islands_final),
        "mirrored_islands_shifted_plus1u": mirrored_count,
        "zone_td_ratios_vs_midbody": ratios,
        "midbody_td_px_per_m": round(mid_td, 1),
        "primary_tile_uv_area_pct": round(min(100.0, total_uv_area_01 * 100.0), 2),
    }


def project_trim_sheet_vbands(ob, tex_res=2048, px_per_m=512.0, forced_band=""):
    """Project modular architecture faces onto locked Kalyeah v4.0 128px-aligned 2048px Trim-Sheet V-bands."""
    if len(ob.data.uv_layers) == 0:
        ob.data.uv_layers.new(name="UVMap")

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.normal_update()
    uv_layer = bm.loops.layers.uv.verify()

    zs = [v.co.z for v in bm.verts]
    min_z = min(zs) if zs else 0.0
    max_z = max(zs) if zs else 4.0
    h = max(1e-3, max_z - min_z)
    u_per_m = float(px_per_m) / float(tex_res)  # 512 / 2048 = 0.25 UV units per meter (4m tiles 0..1!)
    inset = 2.0 / float(tex_res)  # 2px safety inset against ASTC mip bleeding

    band_counts = {k: 0 for k in TRIM_SHEET_V_BANDS_2048}

    for f in bm.faces:
        if forced_band and forced_band in TRIM_SHEET_V_BANDS_2048:
            band = forced_band
        else:
            area = f.calc_area()
            c = f.calc_center_median()
            n = f.normal
            z_rel = (c.z - min_z) / h
            # Classify chamfer/bevel strips, cornice, callout accent, vs main wall/base
            if area < 0.06 and abs(n.z) > 0.2 and abs(n.z) < 0.9:
                kind = "bevel"
            elif z_rel >= 0.85 or abs(n.z) > 0.9:
                kind = "cornice"
            elif 0.62 <= z_rel < 0.85:
                kind = "callout"
            else:
                kind = "wall_base"
            band = FACE_KIND_TO_BAND[kind]

        band_counts[band] += 1
        v0, v1 = TRIM_SHEET_V_BANDS_2048[band]
        v_lo, v_hi = v0 + inset, v1 - inset

        # Build clean tangent frame along face horizontal U and vertical V
        n = f.normal.normalized() if f.normal.length > 1e-6 else Vector((0.0, -1.0, 0.0))
        if abs(n.z) < 0.85:
            u_dir = Vector((0.0, 0.0, 1.0)).cross(n).normalized()
            v_dir = n.cross(u_dir).normalized()
        else:
            u_dir = Vector((1.0, 0.0, 0.0))
            v_dir = Vector((0.0, 1.0, 0.0))

        raw_us = [l.vert.co.dot(u_dir) * u_per_m for l in f.loops]
        raw_vs = [l.vert.co.dot(v_dir) for l in f.loops]
        rv_min, rv_max = min(raw_vs), max(raw_vs)
        rv_span = max(1e-5, rv_max - rv_min)

        for l, ru, rv in zip(f.loops, raw_us, raw_vs):
            t_v = (rv - rv_min) / rv_span
            l[uv_layer].uv = Vector((ru, v_lo + t_v * (v_hi - v_lo)))

    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

    return {
        "mode": "trim",
        "tex_res": tex_res,
        "px_per_m": px_per_m,
        "v_bands_2048": TRIM_SHEET_V_BANDS_2048,
        "band_face_counts": band_counts,
    }


def align_weapon_horizontal_u(ob, tex_res=1024, unwrap=False):
    """Orient all weapon UV islands horizontally along +U for seamless camo skins & energy sweeps."""
    if len(ob.data.uv_layers) == 0:
        ob.data.uv_layers.new(name="UVMap")
        unwrap = True

    gutter_px = GUTTER_PX_BY_RES.get(tex_res, max(8, tex_res // 64))
    margin = float(gutter_px) / float(tex_res)

    if unwrap:
        prev_active, prev_sel = _isolated_edit_select(ob)
        try:
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=margin)
        finally:
            _restore_selection(prev_active, prev_sel)

    # Determine weapon's primary 3D barrel/length axis (typically -Y in Kalyeah)
    dims = ob.dimensions
    if dims.y >= dims.x and dims.y >= dims.z:
        barrel_axis = Vector((0.0, -1.0, 0.0))
    elif dims.x >= dims.z:
        barrel_axis = Vector((1.0, 0.0, 0.0))
    else:
        barrel_axis = Vector((0.0, 0.0, 1.0))

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv_layer = bm.loops.layers.uv.verify()
    islands = _extract_uv_islands(bm, uv_layer)

    max_err_deg = 0.0
    for isl in islands:
        # Compute weighted average UV tangent corresponding to 3D barrel_axis across faces in this island
        uv_dir_acc = Vector((0.0, 0.0))
        for f in isl:
            loops = list(f.loops)
            for i in range(len(loops)):
                l0 = loops[i]
                l1 = loops[(i + 1) % len(loops)]
                e3 = l1.vert.co - l0.vert.co
                proj = e3.dot(barrel_axis)
                if abs(proj) > 1e-5:
                    e2 = l1[uv_layer].uv - l0[uv_layer].uv
                    if proj < 0.0:
                        e2 = -e2
                    uv_dir_acc += e2 * abs(proj)

        if uv_dir_acc.length < 1e-6:
            # Fallback to 2D PCA major axis of island UVs
            pts = np.array([[l[uv_layer].uv.x, l[uv_layer].uv.y] for f in isl for l in f.loops], dtype=np.float64)
            if len(pts) >= 3:
                centered = pts - pts.mean(axis=0)
                _, eigvecs = np.linalg.eigh((centered.T @ centered) / len(pts))
                major = eigvecs[:, 1]
                uv_dir_acc = Vector((float(major[0]), float(major[1])))

        if uv_dir_acc.length > 1e-6:
            cur_ang = math.atan2(uv_dir_acc.y, uv_dir_acc.x)
            _rotate_island_uvs(isl, uv_layer, -cur_ang)

    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

    # Pack with rotate=False so horizontal-U camo orientation is strictly preserved!
    prev_active, prev_sel = _isolated_edit_select(ob)
    try:
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.pack_islands(rotate=False, scale=True, margin=margin)
    finally:
        _restore_selection(prev_active, prev_sel)

    # Verify residual angle error
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv_layer = bm.loops.layers.uv.verify()
    for isl in _extract_uv_islands(bm, uv_layer):
        uv_dir_acc = Vector((0.0, 0.0))
        for f in isl:
            loops = list(f.loops)
            for i in range(len(loops)):
                l0, l1 = loops[i], loops[(i + 1) % len(loops)]
                proj = (l1.vert.co - l0.vert.co).dot(barrel_axis)
                if abs(proj) > 1e-5:
                    e2 = l1[uv_layer].uv - l0[uv_layer].uv
                    uv_dir_acc += (e2 if proj > 0 else -e2) * abs(proj)
        if uv_dir_acc.length > 1e-5:
            err = abs(math.degrees(math.atan2(uv_dir_acc.y, uv_dir_acc.x)))
            err = min(err, abs(180.0 - err))
            max_err_deg = max(max_err_deg, err)
    bm.free()

    return {
        "mode": "weapon",
        "tex_res": tex_res,
        "islands": len(islands),
        "max_camo_angle_err_deg": round(max_err_deg, 3),
    }


def run(
    object_name="",
    mode="hero",
    tex_res=2048,
    sync_seams=True,
    hard_angle_deg=45.0,
    unwrap=False,
    stack_mirrors=False,
    trim_band="",
    px_per_m=512.0,
    save_blend="",
):
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    ob = (
        bpy.data.objects.get(object_name)
        if object_name
        else next((o for o in bpy.context.scene.objects if o.type == "MESH" and o.visible_get()), None)
    )
    if ob is None or ob.type != "MESH":
        return {"ok": False, "error": f"Target mesh '{object_name}' not found."}

    seam_info = sync_hard_edges_to_uv_seams(ob, hard_angle_deg=hard_angle_deg) if sync_seams else None

    if mode == "hero":
        uv_info = pack_hero_zone_td(ob, tex_res=tex_res, unwrap=unwrap, stack_mirrors=stack_mirrors)
    elif mode == "trim":
        uv_info = project_trim_sheet_vbands(ob, tex_res=tex_res, px_per_m=px_per_m, forced_band=trim_band)
    elif mode == "weapon":
        uv_info = align_weapon_horizontal_u(ob, tex_res=tex_res, unwrap=unwrap)
    else:
        return {"ok": False, "error": f"Unsupported mode '{mode}'."}

    if save_blend:
        abs_save = os.path.abspath(save_blend)
        os.makedirs(os.path.dirname(abs_save), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=abs_save)

    return {
        "ok": True,
        "object": ob.name,
        "seam_sync": seam_info,
        "uv_result": uv_info,
        "save_blend": os.path.abspath(save_blend) if save_blend else "",
    }


def _parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Kalyeah v4.0 UV Seam Sync, Zone-Weighted TD, Trim-Sheet & Weapon UV Tool")
    p.add_argument("--object", default="")
    p.add_argument("--mode", choices=["hero", "trim", "weapon"], default="hero")
    p.add_argument("--tex-res", type=int, default=2048)
    p.add_argument("--no-sync-seams", action="store_true")
    p.add_argument("--hard-angle-deg", type=float, default=45.0)
    p.add_argument("--unwrap", action="store_true")
    p.add_argument("--stack-mirrors", action="store_true")
    p.add_argument("--trim-band", choices=[""] + list(TRIM_SHEET_V_BANDS_2048), default="")
    p.add_argument("--px-per-m", type=float, default=512.0)
    p.add_argument("--save", default="")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    res = run(
        object_name=args.object,
        mode=args.mode,
        tex_res=args.tex_res,
        sync_seams=not args.no_sync_seams,
        hard_angle_deg=args.hard_angle_deg,
        unwrap=args.unwrap,
        stack_mirrors=args.stack_mirrors,
        trim_band=args.trim_band,
        px_per_m=args.px_per_m,
        save_blend=args.save,
    )
    print("@@JSON@@" + json.dumps(res))
    if not res.get("ok"):
        sys.exit(1)
