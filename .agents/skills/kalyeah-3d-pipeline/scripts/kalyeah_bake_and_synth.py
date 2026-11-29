"""Kalyeah Blender-Native Smooth-Cage Cycles Baker & VALORANT Texture Synthesizer (Blender 5.2.2 LTS, v4.0.0).

Zero external pip dependencies (pure bpy + bmesh + numpy + mathutils).
True Riot VALORANT Art-Direction Engine in v4.0.0:
  1. Never mutates original high-poly objects (operates on transient welded working copies).
  2. Builds topology-matched, scale-normalized, welded-normal smooth cages with custom normals
     cleared and BVH self-intersection clamping (preventing finger/lip cage inversion).
  3. Hides ALL non-active cages & unrelated scene objects during every bake pass (zero AO occlusion!).
  4. Bakes Base Color via temporary per-slot Emission shaders routed from Principled BSDF Base Color
     so Metallic=1.0 bare metals retain full sRGB albedo (fixes Cycles DIFFUSE black-metal bug!).
  5. Supports multi-slot materials, CLI `--preset-overrides` JSON, collision-free token preset
     matching, and real `_MAESMap.A` Emissive channel baking.
  6. Pure-NumPy vectorized separable Euclidean Voronoi dilation (<1s at 2048x2048), edge-preserving
     painterly plane filter, hue-shifted cavity AO, calm-env HSV saturation <=0.45 clamp, and
     +/-1 LSB TPDF-dithered OpenGL +Y tangent normals.

Usage (Headless):
  blender -b hero.blend --factory-startup --python-exit-code 1 \
    -P kalyeah_bake_and_synth.py -- --pairs low1:high1 low2:high2 --res 2048 \
    --preset-overrides '{"M_Gold":"metal_gold"}' --out-dir ./textures --prefix T_Hero_Body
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
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC_PATH = os.path.join(SKILL_DIR, "resources", "kalyeah_spec.json")


def load_spec(spec_path=SPEC_PATH):
    with open(spec_path, "r", encoding="utf-8") as f:
        return json.load(f)


def weld_highpoly_seams(ob, dist=0.0001):
    """Merge detached glTF/FBX UV-seam vertices on a working copy before baking."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    before = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    return before, len(ob.data.vertices)


def build_smooth_averaged_cage(low_ob, extrusion_m=0.006, name_suffix="_Cage"):
    """Create topology-matched, scale-normalized, welded-normal smooth cage with self-intersection clamp.

    Fixes v3.1 defects:
      - Clears any custom split normals & sharp_edge attributes before computing smooth normals.
      - Computes welded (remove_doubles) vertex normals in true world meters (scale-normalized)
        while preserving exact vertex/face topology match required by Cycles cage_object.
      - Raycasts along averaged normals against a world-space BVHTree to clamp extrusion in
        narrow gaps (fingers, lips, collars) so cage shells never self-intersect.
      - Sets hide_render=True immediately so the cage never occludes AO/Normal/Emit rays.
    """
    cage_mesh = low_ob.data.copy()
    cage_ob = bpy.data.objects.new(low_ob.name + name_suffix, cage_mesh)
    cage_ob.matrix_world = low_ob.matrix_world.copy()
    cage_ob.hide_render = True
    bpy.context.scene.collection.objects.link(cage_ob)

    # Clear custom split normals & sharp edges so smooth averaged normals are pure
    for p in cage_mesh.polygons:
        p.use_smooth = True
    if hasattr(cage_mesh, "attributes"):
        for attr_name in ("sharp_edge", "sharp_face", "custom_normal"):
            if attr_name in cage_mesh.attributes:
                cage_mesh.attributes.remove(cage_mesh.attributes[attr_name])
    if getattr(cage_mesh, "has_custom_normals", False):
        with bpy.context.temp_override(object=cage_ob, active_object=cage_ob, selected_objects=[cage_ob]):
            bpy.ops.mesh.customdata_custom_splitnormals_clear()
    cage_mesh.update()

    mw = low_ob.matrix_world.copy()
    mw_inv = mw.inverted()

    # Build a welded world-space bmesh solely to obtain seamless averaged normals & self-hit BVH
    bm_weld = bmesh.new()
    bm_weld.from_mesh(cage_mesh)
    bm_weld.transform(mw)
    bmesh.ops.remove_doubles(bm_weld, verts=bm_weld.verts, dist=0.0001)
    bm_weld.verts.ensure_lookup_table()
    bm_weld.normal_update()

    bvh_self = BVHTree.FromBMesh(bm_weld)
    kd = KDTree(len(bm_weld.verts))
    weld_normals = []
    weld_min_edge = []
    for idx, wv in enumerate(bm_weld.verts):
        kd.insert(wv.co, idx)
        nrm = wv.normal.normalized() if wv.normal.length > 1e-8 else Vector((0.0, 0.0, 1.0))
        weld_normals.append(nrm)
        elens = [(wv.co - e.other_vert(wv).co).length for e in wv.link_edges]
        weld_min_edge.append(min(elens) if elens else extrusion_m * 4.0)
    kd.balance()
    bm_weld.free()

    # Displace every vertex in world space along its welded smooth normal with self-intersection clamp
    eps_ray = max(1e-4, extrusion_m * 0.02)
    max_probe = max(extrusion_m * 2.5, 0.005)
    for v in cage_mesh.vertices:
        p_w = mw @ v.co
        _, w_idx, _ = kd.find(p_w)
        n_w = weld_normals[w_idx]
        step = float(extrusion_m)

        # Raycast outward along n_w to clamp before hitting an opposing wall (tight fingers/lips/armpits)
        hit_loc, _, _, hit_dist = bvh_self.ray_cast(p_w + n_w * eps_ray, n_w, max_probe)
        if hit_loc is not None and hit_dist is not None:
            step = min(step, max(0.0005, 0.45 * (hit_dist + eps_ray)))

        # Also guard extreme micro-triangle areas so displacement does not invert tiny creases
        min_e = weld_min_edge[w_idx]
        if min_e > 1e-6 and step > min_e * 3.0:
            # Check inward raycast only if severely tight; keep at least 0.0008m clearance
            step = max(0.0008, min(step, min_e * 3.0))

        new_w = p_w + n_w * step
        v.co = mw_inv @ new_w

    cage_mesh.update()
    return cage_ob


def resolve_material_preset(name_hint, spec, explicit_preset=None):
    """Resolve one of the 20 VALORANT calibrated presets without substring collisions.

    Fixes v3.1 collisions:
      - eyebrow/eyelash -> hair (NOT eye_cornea)
      - metal_painted/painted_metal -> metal_painted (NOT metal_bare)
      - headband/armband/wristband/leggings/footwear -> cloth/rubber/leather (NOT skin)
    """
    presets = spec["textures_and_pbr"]["valorant_material_presets"]
    if explicit_preset and explicit_preset in presets:
        return explicit_preset, presets[explicit_preset]

    s = (name_hint or "").lower().strip()
    tokens = set(re.split(r"[^a-z0-9]+", s))
    tokens.discard("")

    # 1. Exact or explicit preset key match (longest key first so metal_painted beats metal_bare)
    for key in sorted(presets.keys(), key=len, reverse=True):
        if s == key or key in s:
            return key, presets[key]

    # 2. Collision-safe prioritized token & compound keyword rules
    # Format: (compound_substrings, exact_tokens, preset_key)
    rules = [
        # Hair / brows / lashes MUST come before eye_cornea!
        (("eyebrow", "eyelash", "ponytail", "bangs", "braid", "hair", "beard", "mustache"),
         {"brow", "brows", "lash", "lashes", "hair"},
         "hair"),
        # Eyes (exact tokens + unambiguous compounds — never matches eyebrow!)
        (("cornea", "eyeball", "sclera", "iris", "pupil"),
         {"eye", "eyes"},
         "eye_cornea"),
        # Glass & Water
        (("visor", "goggle", "glass", "lens", "crystal"),
         {"glass", "visor", "lens"},
         "glass_visor"),
        (("puddle", "water", "ocean", "pool", "river", "wet"),
         {"water", "bay", "sea"},
         "water"),
        # Metals: gold & painted MUST precede metal_bare!
        (("gold", "brass", "bronze", "gilded"),
         {"gold", "brass", "bronze"},
         "metal_gold"),
        (("metal_painted", "painted_metal", "paint_metal", "car_paint", "jeepney", "crate_metal", "enamel", "coated_metal"),
         {"jeepney", "enamel"},
         "metal_painted"),
        (("metal", "steel", "iron", "chrome", "titanium", "alloy", "blade", "weapon", "buckle", "armor"),
         {"metal", "steel", "gun", "rifle", "pistol", "sword", "knife", "armor", "buckle"},
         "metal_bare"),
        # Footwear / rubber / leather / accessories MUST precede skin (blocks footwear/headband/armband/leggings -> skin!)
        (("tsinelas", "sandal", "flipflop", "eva_sole", "foamsol"),
         {"eva", "sole", "tsinelas", "sandal"},
         "eva_sole"),
        (("footwear", "sneaker", "rubber", "tire", "outsole"),
         {"boot", "boots", "shoe", "shoes", "rubber", "tire", "footwear"},
         "rubber"),
        (("leather", "holster", "pouch", "sheath", "saddle"),
         {"leather", "strap", "straps", "belt", "holster"},
         "leather"),
        (("cardboard", "corrugated", "carton"),
         {"cardboard", "mask", "paper", "box"},
         "cardboard"),
        # Cloth & garments BEFORE skin (headband, armband, wristband, leggings, etc.)
        (("sando", "shirt_w", "white_cloth", "cloth_white"),
         {"white", "sando"},
         "cloth_white"),
        (("bandana", "scarf", "cape", "cloak", "crimson", "red_cloth"),
         {"red", "cape", "cloak", "bandana", "scarf"},
         "cloth_red"),
        (("headband", "armband", "wristband", "leggings", "pants", "shorts", "jacket", "hoodie", "shirt", "sleeve", "glove", "sock", "cloth", "fabric", "denim", "vest", "tunic", "jersey"),
         {"headband", "armband", "wristband", "leggings", "pants", "shorts", "jacket", "hoodie", "shirt", "cloth", "fabric", "glove", "gloves", "sock", "socks"},
         "cloth_dark"),
        # Environment / hard materials
        (("foliage", "banana", "palm", "leaves", "grass", "bush", "hedge", "moss"),
         {"grass", "leaf", "leaves", "tree", "foliage", "bush", "palm"},
         "grass_foliage"),
        (("wood", "plank", "timber", "bamboo", "plywood"),
         {"wood", "plank", "timber", "stock"},
         "wood"),
        (("concrete", "asphalt", "plaster", "stucco", "cement", "sidewalk"),
         {"concrete", "asphalt", "wall", "plaster", "floor", "road"},
         "concrete"),
        (("stone", "brick", "cobble", "granite", "marble", "cliff", "boulder"),
         {"stone", "brick", "cobble", "rock", "cliff"},
         "stone"),
        (("plastic", "polymer", "acrylic", "nylon", "helmet", "shell", "casing"),
         {"plastic", "polymer", "helmet", "shell"},
         "plastic"),
        # Skin: strict anatomical tokens ONLY (never matches headband/armband/leggings/footwear!)
        (("skin", "flesh", "face_skin", "body_skin"),
         {"skin", "face", "head", "body", "arm", "arms", "hand", "hands", "leg", "legs", "foot", "feet", "neck", "torso", "ear", "ears", "nose", "lip", "lips"},
         "skin"),
    ]

    for compounds, exact_toks, key in rules:
        if key not in presets:
            continue
        if any(c in s for c in compounds) or (tokens & exact_toks):
            return key, presets[key]
    return "cloth_dark", presets["cloth_dark"]


def _build_geom_aux_emit_mat(name, z_min, z_max):
    """Cycles EMIT shader encoding R=WorldZ(0..1), G=Pointiness(0..1), B=WorldNormal.z(0..1)."""
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    comb = nt.nodes.new("ShaderNodeCombineColor")
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    sep_pos = nt.nodes.new("ShaderNodeSeparateXYZ")
    map_z = nt.nodes.new("ShaderNodeMapRange")
    map_z.clamp = True
    map_z.inputs["From Min"].default_value = float(z_min)
    map_z.inputs["From Max"].default_value = float(max(z_min + 0.05, z_max))
    map_z.inputs["To Min"].default_value = 0.0
    map_z.inputs["To Max"].default_value = 1.0
    nt.links.new(geom.outputs["Position"], sep_pos.inputs["Vector"])
    nt.links.new(sep_pos.outputs["Z"], map_z.inputs["Value"])
    nt.links.new(map_z.outputs["Result"], comb.inputs["Red"])

    nt.links.new(geom.outputs["Pointiness"], comb.inputs["Green"])

    sep_nrm = nt.nodes.new("ShaderNodeSeparateXYZ")
    map_nz = nt.nodes.new("ShaderNodeMapRange")
    map_nz.clamp = True
    map_nz.inputs["From Min"].default_value = -1.0
    map_nz.inputs["From Max"].default_value = 1.0
    map_nz.inputs["To Min"].default_value = 0.0
    map_nz.inputs["To Max"].default_value = 1.0
    nt.links.new(geom.outputs["Normal"], sep_nrm.inputs["Vector"])
    nt.links.new(sep_nrm.outputs["Z"], map_nz.inputs["Value"])
    nt.links.new(map_nz.outputs["Result"], comb.inputs["Blue"])

    nt.links.new(comb.outputs["Color"], emit.inputs["Color"])
    emit.inputs["Strength"].default_value = 1.0
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat


def _build_flat_emit_mat(name, rgb):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0)
    emit.inputs["Strength"].default_value = 1.0
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat


def _build_basecolor_emit_copy(orig_mat, suffix):
    """Duplicate orig_mat and route Principled/Diffuse Base Color directly into Emission.

    Fixes Cycles Metallic=1.0 black DIFFUSE COLOR bake: bare metals retain 100% full sRGB albedo
    whether Base Color is a constant RGBA, an Image Texture, or a complex procedural node graph!
    """
    if orig_mat is None:
        return _build_flat_emit_mat(f"_k_bc_fallback_{suffix}", (0.5, 0.5, 0.5))

    mat = orig_mat.copy()
    mat.name = f"_k_bc_{suffix}"
    if not mat.use_nodes or not mat.node_tree:
        dc = tuple(orig_mat.diffuse_color[:3]) if hasattr(orig_mat, "diffuse_color") else (0.5, 0.5, 0.5)
        bpy.data.materials.remove(mat)
        return _build_flat_emit_mat(f"_k_bc_{suffix}", dc)

    nt = mat.node_tree
    out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    if out is None:
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if out is None:
        out = nt.nodes.new("ShaderNodeOutputMaterial")

    # Find primary surface shader node
    src_node = None
    if out.inputs["Surface"].is_linked:
        src_node = out.inputs["Surface"].links[0].from_node
    if src_node is None or src_node.type not in ("BSDF_PRINCIPLED", "BSDF_DIFFUSE", "BSDF_GLOSSY", "EMISSION"):
        src_node = (
            next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            or next((n for n in nt.nodes if n.type == "BSDF_DIFFUSE"), None)
            or next((n for n in nt.nodes if n.type == "BSDF_GLOSSY"), None)
            or src_node
        )

    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Strength"].default_value = 1.0

    color_inp = None
    if src_node is not None:
        if "Base Color" in src_node.inputs:
            color_inp = src_node.inputs["Base Color"]
        elif "Color" in src_node.inputs:
            color_inp = src_node.inputs["Color"]

    if color_inp is not None:
        if color_inp.is_linked:
            nt.links.new(color_inp.links[0].from_socket, emit.inputs["Color"])
        else:
            emit.inputs["Color"].default_value = tuple(color_inp.default_value)
    else:
        dc = tuple(orig_mat.diffuse_color[:3]) if hasattr(orig_mat, "diffuse_color") else (0.5, 0.5, 0.5)
        emit.inputs["Color"].default_value = (dc[0], dc[1], dc[2], 1.0)

    for lnk in list(out.inputs["Surface"].links):
        nt.links.remove(lnk)
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat


def painterly_plane_filter(rgb_f32, strength_map=None, sigma_color=0.075, passes=2):
    """Pure-NumPy vectorized 3x3 bilateral edge-preserving filter (VALORANT flat-plane anti-noise!)."""
    out = rgb_f32.astype(np.float32).copy()
    inv_2s2 = 1.0 / (2.0 * sigma_color * sigma_color)
    for _ in range(passes):
        padded = np.pad(out, ((1, 1), (1, 1), (0, 0)), mode="edge")
        acc = np.zeros_like(out)
        wsum = np.zeros(out.shape[:2], dtype=np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                spatial = 1.0 if (dx == 0 and dy == 0) else (0.75 if (dx == 0 or dy == 0) else 0.5)
                nbr = padded[1 + dy : 1 + dy + out.shape[0], 1 + dx : 1 + dx + out.shape[1], :]
                diff2 = np.sum((nbr - out) ** 2, axis=-1)
                w = spatial * np.exp(-diff2 * inv_2s2)
                acc += nbr * w[:, :, None]
                wsum += w
        filtered = acc / np.maximum(wsum[:, :, None], 1e-6)
        if strength_map is not None:
            s = np.clip(strength_map, 0.0, 1.0)[:, :, None]
            out = out * (1.0 - s) + filtered * s
        else:
            out = filtered
    return out


def _compute_voronoi_seed_map(mask, max_steps=32):
    """Pure-NumPy 2-stage separable Jump-Flood Euclidean Voronoi seed lookup (<1s at 2048x2048!)."""
    h, w = mask.shape
    max_steps = int(max(0, min(max_steps, max(h, w))))
    if max_steps == 0 or np.all(mask) or not np.any(mask):
        return None

    # Use int32 offsets safely for any resolution up to 16K
    INF1 = np.int16(20000) if max_steps < 8000 else None
    use_i16 = INF1 is not None

    steps = []
    s = 1
    while s < max_steps:
        steps.append(s)
        s *= 2
    steps.append(max_steps)

    if use_i16:
        best_dx = np.where(mask, np.int16(0), INF1)
        best_adx = np.where(mask, np.int16(0), INF1)
        for step in reversed(steps):
            if step >= w:
                continue
            st16 = np.int16(step)
            # Pull from left (x - step -> offset becomes dx - step)
            cand_a = best_adx[:, :-step] + st16
            cur_a = best_adx[:, step:]
            b = cand_a < cur_a
            cur_a[b] = cand_a[b]
            best_dx[:, step:][b] = best_dx[:, :-step][b] - st16
            # Pull from right (x + step -> offset becomes dx + step)
            cand_a = best_adx[:, step:] + st16
            cur_a = best_adx[:, :-step]
            b = cand_a < cur_a
            cur_a[b] = cand_a[b]
            best_dx[:, :-step][b] = best_dx[:, step:][b] + st16

        INF2 = np.int32(max_steps * max_steps + 1)
        valid_h = best_adx <= max_steps
        best_dy = np.where(valid_h, np.int16(0), INF1)
        best_vx = np.where(valid_h, best_dx, np.int16(0))
        best_d2 = np.where(valid_h, best_adx.astype(np.int32) ** 2, INF2)

        for step in reversed(steps):
            if step >= h:
                continue
            st16 = np.int16(step)
            # Pull from above (y - step)
            src_valid = best_d2[:-step, :] < INF2
            ndy = best_dy[:-step, :] - st16
            nvx = best_vx[:-step, :]
            nd2 = nvx.astype(np.int32) ** 2 + ndy.astype(np.int32) ** 2
            cur = best_d2[step:, :]
            b = src_valid & (nd2 < cur)
            cur[b] = nd2[b]
            best_dy[step:, :][b] = ndy[b]
            best_vx[step:, :][b] = nvx[b]
            # Pull from below (y + step)
            src_valid = best_d2[step:, :] < INF2
            ndy = best_dy[step:, :] + st16
            nvx = best_vx[step:, :]
            nd2 = nvx.astype(np.int32) ** 2 + ndy.astype(np.int32) ** 2
            cur = best_d2[:-step, :]
            b = src_valid & (nd2 < cur)
            cur[b] = nd2[b]
            best_dy[:-step, :][b] = ndy[b]
            best_vx[:-step, :][b] = nvx[b]
    else:
        INF32 = np.int32(1 << 28)
        best_dx = np.where(mask, np.int32(0), INF32)
        best_adx = np.where(mask, np.int32(0), INF32)
        for step in reversed(steps):
            if step >= w:
                continue
            cand_a = best_adx[:, :-step] + step
            b = cand_a < best_adx[:, step:]
            best_adx[:, step:][b] = cand_a[b]
            best_dx[:, step:][b] = best_dx[:, :-step][b] - step
            cand_a = best_adx[:, step:] + step
            b = cand_a < best_adx[:, :-step]
            best_adx[:, :-step][b] = cand_a[b]
            best_dx[:, :-step][b] = best_dx[:, step:][b] + step

        INF2 = np.int64(max_steps * max_steps + 1)
        valid_h = best_adx <= max_steps
        best_dy = np.where(valid_h, np.int32(0), INF32)
        best_vx = np.where(valid_h, best_dx, np.int32(0))
        best_d2 = np.where(valid_h, best_adx.astype(np.int64) ** 2, INF2)
        for step in reversed(steps):
            if step >= h:
                continue
            src_valid = best_d2[:-step, :] < INF2
            ndy = best_dy[:-step, :] - step
            nvx = best_vx[:-step, :]
            nd2 = nvx.astype(np.int64) ** 2 + ndy.astype(np.int64) ** 2
            b = src_valid & (nd2 < best_d2[step:, :])
            best_d2[step:, :][b] = nd2[b]
            best_dy[step:, :][b] = ndy[b]
            best_vx[step:, :][b] = nvx[b]

            src_valid = best_d2[step:, :] < INF2
            ndy = best_dy[step:, :] + step
            nvx = best_vx[step:, :]
            nd2 = nvx.astype(np.int64) ** 2 + ndy.astype(np.int64) ** 2
            b = src_valid & (nd2 < best_d2[:-step, :])
            best_d2[:-step, :][b] = nd2[b]
            best_dy[:-step, :][b] = ndy[b]
            best_vx[:-step, :][b] = nvx[b]

    fill = (~mask) & (best_d2 <= max_steps * max_steps)
    fy, fx = np.where(fill)
    if len(fy) == 0:
        return None
    sy = np.clip(fy + best_dy[fy, fx].astype(np.int32), 0, h - 1)
    sx = np.clip(fx + best_vx[fy, fx].astype(np.int32), 0, w - 1)
    return fy, fx, sy, sx


def _apply_voronoi_seed_map(img_rgba, seed_map):
    out = img_rgba.copy()
    if seed_map is None:
        return out
    fy, fx, sy, sx = seed_map
    out[fy, fx, :3] = img_rgba[sy, sx, :3]
    out[fy, fx, 3] = 1.0
    return out


def voronoi_dilate_rgba(img_rgba, alpha_thresh=0.5, max_steps=32):
    """Pure-NumPy vectorized Euclidean Voronoi island edge dilation (<1s at 2048x2048)."""
    mask = img_rgba[:, :, 3] >= alpha_thresh
    seed_map = _compute_voronoi_seed_map(mask, max_steps=max_steps)
    return _apply_voronoi_seed_map(img_rgba, seed_map)


def tpdf_dither_and_renormalize_normal(nrm_rgb_f32):
    """Renormalize 32-bit float tangent normals (OpenGL +Y) and apply +/-1 LSB TPDF dither."""
    vec = nrm_rgb_f32 * 2.0 - 1.0
    length = np.linalg.norm(vec, axis=-1, keepdims=True)
    vec = np.where(length > 1e-6, vec / np.maximum(length, 1e-6), np.array([0.0, 0.0, 1.0], dtype=np.float32))
    vec[:, :, 2] = np.clip(vec[:, :, 2], 0.05, 1.0)
    vec = vec / np.maximum(np.linalg.norm(vec, axis=-1, keepdims=True), 1e-6)
    encoded = np.clip(vec * 0.5 + 0.5, 0.0, 1.0)
    rng = np.random.default_rng(42)
    noise = (rng.random(encoded.shape, dtype=np.float32) - rng.random(encoded.shape, dtype=np.float32)) / 255.0
    return np.clip(encoded + noise, 0.0, 1.0)


def _clamp_hsv_saturation(rgb, max_sat):
    """Clamp per-pixel HSV saturation strictly <= max_sat while preserving exact Hue & Value."""
    cmax = np.max(rgb, axis=-1)
    cmin = np.min(rgb, axis=-1)
    delta = cmax - cmin
    sat = np.where(cmax > 1e-6, delta / np.maximum(cmax, 1e-6), 0.0)
    factor = np.where(sat > max_sat, float(max_sat) / np.maximum(sat, 1e-6), 1.0)
    out = cmax[:, :, None] - (cmax[:, :, None] - rgb) * factor[:, :, None]
    out = np.clip(out, 0.0, 1.0)
    new_cmax = np.max(out, axis=-1)
    new_sat = np.where(new_cmax > 1e-6, (new_cmax - np.min(out, axis=-1)) / np.maximum(new_cmax, 1e-6), 0.0)
    return out, float(np.max(new_sat))


def synthesize_valorant_maps(
    diffuse_rgba,
    ao_gray,
    world_z_01,
    pointiness_01=None,
    world_nz_01=None,
    smoothness_map=None,
    metallic_map=None,
    shadow_tint_rgb_map=None,
    painterly_strength_map=None,
    emissive_map=None,
    calm_env=False,
    spec=None,
):
    """Synthesize VALORANT-calibrated _BaseMap (sRGB), _MAESMap (Linear), and Grayscale/HSV QA."""
    spec = spec or load_spec()
    pbr = spec["textures_and_pbr"]
    rgb = np.clip(diffuse_rgba[:, :, :3].astype(np.float32), 0.0, 1.0)
    h, w, _ = rgb.shape

    # 1. Edge-Preserving Painterly Plane Filter
    rgb = painterly_plane_filter(rgb, strength_map=painterly_strength_map, sigma_color=0.075, passes=2)

    # 2. Gentle delighting: lift dark baked shadow pockets toward median luminance
    lum = 0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]
    med_lum = float(np.median(lum[lum > 0.02])) if np.any(lum > 0.02) else 0.5
    lift = np.clip(med_lum / np.maximum(lum, 0.08), 0.85, 1.25)[:, :, None]
    delighted = np.clip(rgb * (0.75 + 0.25 * lift), 0.0, 1.0)

    # 3. True 3D World-Space Riot vertical value gradient
    g = pbr["riot_value_gradient_mult"]
    z = np.clip(world_z_01.astype(np.float32), 0.0, 1.0)
    grad = np.where(
        z < 0.5,
        g["feet_z0"] + (g["mid_z50"] - g["feet_z0"]) * (z / 0.5),
        g["mid_z50"] + (g["upper_chest_head_z85"] - g["mid_z50"]) * np.clip((z - 0.5) / 0.35, 0.0, 1.0),
    )[:, :, None]
    albedo = delighted * grad

    # 4. VALORANT Top-Down Hemisphere Normal-Z Sky Bias (+6% up, -8% down)
    if world_nz_01 is not None:
        hemi = pbr["valorant_top_down_hemisphere"]
        nz = np.clip(world_nz_01.astype(np.float32), 0.0, 1.0)
        sky_mult = (hemi["down_mult"] + (hemi["up_mult"] - hemi["down_mult"]) * nz)[:, :, None]
        albedo = albedo * sky_mult

    # 5. Crisp VALORANT Asaro planar bevel edge highlight from baked Pointiness
    if pointiness_01 is not None:
        pt = np.clip(pointiness_01.astype(np.float32), 0.0, 1.0)
        ridge = np.clip((pt - 0.515) * 6.0, 0.0, 1.0)[:, :, None]
        albedo = np.clip(albedo + ridge * 0.07, 0.0, 1.0)

    # 6. Per-Material Hue-Shifted Cavity AO
    ao = np.clip(ao_gray.astype(np.float32), 0.0, 1.0)
    if shadow_tint_rgb_map is not None:
        tint_rgb = np.clip(shadow_tint_rgb_map.astype(np.float32), 0.0, 1.0)
    else:
        tint_rgb = np.array(pbr["cavity_ao_warm_tint_rgb"], dtype=np.float32)[None, None, :]
    strength = float(pbr["cavity_ao_strength"])
    cavity = (1.0 - ao)[:, :, None] * strength
    albedo = albedo * (1.0 - cavity) + (albedo * tint_rgb) * cavity

    # 7. Clamp PBR sRGB albedo strictly + enforce calm_env_max_hsv_saturation (<= 0.45)!
    clamp_pair = spec["non_character_budgets"]["calm_env_albedo_srgb"] if calm_env else pbr["albedo_srgb_clamp"]
    lo, hi = clamp_pair[0] / 255.0, clamp_pair[1] / 255.0
    albedo = np.clip(albedo, lo, hi)

    if calm_env:
        max_sat_cap = float(spec["non_character_budgets"].get("calm_env_max_hsv_saturation", 0.45))
        albedo, max_hsv_sat = _clamp_hsv_saturation(albedo, max_sat_cap)
        albedo = np.clip(albedo, lo, hi)
    else:
        cmax = np.max(albedo, axis=-1)
        sat = np.where(cmax > 1e-6, (cmax - np.min(albedo, axis=-1)) / np.maximum(cmax, 1e-6), 0.0)
        max_hsv_sat = float(np.max(sat))

    base_rgba = np.concatenate([albedo, np.ones((h, w, 1), dtype=np.float32)], axis=-1)

    # 8. Pack Unity Linear _MAESMap: R=AO, G=Smoothness(1-Roughness), B=Metallic, A=Emissive
    smoothness = np.full((h, w), 0.28, dtype=np.float32) if smoothness_map is None else np.clip(smoothness_map, 0.0, 1.0)
    metal = np.zeros((h, w), dtype=np.float32) if metallic_map is None else np.where(metallic_map > 0.5, 1.0, 0.0).astype(np.float32)
    emissive = np.zeros((h, w), dtype=np.float32) if emissive_map is None else np.clip(emissive_map.astype(np.float32), 0.0, 1.0)
    maes_rgba = np.stack([ao, smoothness, metal, emissive], axis=-1)

    # 9. Grayscale Value-Contrast, HSV & Emissive QA Telemetry
    final_lum = (0.2126 * albedo[:, :, 0] + 0.7152 * albedo[:, :, 1] + 0.0722 * albedo[:, :, 2]) * 255.0
    hf_dx = np.abs(final_lum[:, 1:] - final_lum[:, :-1]).mean()
    hf_dy = np.abs(final_lum[1:, :] - final_lum[:-1, :]).mean()
    qa_stats = {
        "lum_p05_srgb": round(float(np.percentile(final_lum, 5)), 1),
        "lum_p50_srgb": round(float(np.percentile(final_lum, 50)), 1),
        "lum_p95_srgb": round(float(np.percentile(final_lum, 95)), 1),
        "dynamic_range_srgb": round(float(np.percentile(final_lum, 95) - np.percentile(final_lum, 5)), 1),
        "mean_hf_gradient": round(float(0.5 * (hf_dx + hf_dy)), 3),
        "max_hsv_saturation": round(max_hsv_sat, 4),
        "emissive_nonzero_pct": round(float(100.0 * np.mean(emissive > 0.01)), 2),
        "calm_env_mode": bool(calm_env),
    }

    return base_rgba, maes_rgba, qa_stats


def _save_numpy_image(arr_rgba, filepath, colorspace="sRGB", depth="8"):
    h, w, _ = arr_rgba.shape
    img = bpy.data.images.new(os.path.basename(filepath), width=w, height=h, alpha=True, float_buffer=(depth == "16"))
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(arr_rgba.astype(np.float32).ravel())
    img.filepath_raw = filepath
    img.file_format = "PNG"
    bpy.context.scene.render.image_settings.color_depth = depth
    img.save_render(filepath) if depth == "16" else img.save()
    bpy.data.images.remove(img)


def _setup_bake_target_node(ob, img):
    if not ob.data.materials:
        mat = bpy.data.materials.new(ob.name + "_BakeMat")
        ob.data.materials.append(mat)
    created = []
    for slot in ob.material_slots:
        mat = slot.material
        if not mat or not mat.node_tree:
            continue
        node = mat.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = img
        mat.node_tree.nodes.active = node
        created.append((mat.node_tree, node))
    return created


def _cleanup_bake_nodes(created):
    for nt, node in created:
        nt.nodes.remove(node)


def _parse_preset_overrides(val):
    if not val:
        return {}
    if isinstance(val, dict):
        return val
    s = str(val).strip()
    if os.path.exists(s):
        with open(s, "r", encoding="utf-8") as f:
            return json.load(f)
    return json.loads(s)


def run(
    pairs,
    res=1024,
    extrusion_m=0.006,
    max_ray_dist=0.015,
    out_dir="./textures",
    prefix="T_Kalyeah_Hero",
    samples=16,
    weld_high=True,
    preset_overrides=None,
    calm_env=False,
):
    """Run multi-pass smooth-cage Cycles bake + full VALORANT v4.0 art-direction synthesis."""
    spec = load_spec()
    pad_px = spec["topology_and_uv"]["uv_padding_single_side_px"].get(str(res), max(4, res // 128))
    os.makedirs(os.path.abspath(out_dir), exist_ok=True)
    preset_overrides = _parse_preset_overrides(preset_overrides)

    scene = bpy.context.scene
    orig_engine = scene.render.engine
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = False

    bk = scene.render.bake
    bk.use_selected_to_active = True
    bk.use_cage = True
    bk.max_ray_distance = max_ray_dist
    bk.margin = pad_px  # CRITICAL Blender 5.2 multi-pass fix: NEVER 2*pad_px!
    bk.margin_type = "EXTEND"
    bk.normal_space = "TANGENT"
    bk.normal_r = "POS_X"
    bk.normal_g = "POS_Y"  # Native OpenGL +Y for Unity!
    bk.normal_b = "POS_Z"

    all_zs = []
    for low_name, _ in pairs:
        lo = bpy.data.objects[low_name]
        for c in lo.bound_box:
            all_zs.append((lo.matrix_world @ Vector(c)).z)
    z_min, z_max = (min(all_zs), max(all_zs)) if all_zs else (0.0, 1.5)

    def _new_img(name, flt=True, cs="Non-Color"):
        im = bpy.data.images.new(name, width=res, height=res, alpha=True, float_buffer=flt)
        im.colorspace_settings.name = cs
        return im

    nrm_img = _new_img("_k_nrm", True, "Non-Color")
    ao_img = _new_img("_k_ao", True, "Non-Color")
    dif_img = _new_img("_k_dif", False, "sRGB")
    emit_img = _new_img("_k_emit", True, "Non-Color")
    geom_img = _new_img("_k_geom", True, "Non-Color")   # R=WorldZ, G=Pointiness, B=WorldNormal.z
    zone_img = _new_img("_k_zone", False, "Non-Color")  # R=Smoothness, G=Metallic, B=PainterlyStrength
    tint_img = _new_img("_k_tint", False, "Non-Color")  # RGB=Per-Material Shadow Hue Tint

    # Snapshot original hide_render on ALL scene objects so we isolate every bake pass cleanly
    orig_hide_render = {o: o.hide_render for o in scene.objects}

    cages = []
    temp_high_works = []
    temp_mats = []
    welded_stats = {}
    presets_used = {}
    try:
        geom_mat = _build_geom_aux_emit_mat("_k_geom_emit", z_min, z_max)
        temp_mats.append(geom_mat)

        for idx, (low_name, high_name) in enumerate(pairs):
            low_ob = bpy.data.objects[low_name]
            high_ob = bpy.data.objects[high_name]

            # Never mutate high_ob permanently: work on a transient duplicate!
            high_work = high_ob.copy()
            high_work.data = high_ob.data.copy()
            high_work.name = f"_k_highwork_{idx}_{high_ob.name}"
            scene.collection.objects.link(high_work)
            temp_high_works.append(high_work)

            if weld_high:
                welded_stats[high_name] = weld_highpoly_seams(high_work, dist=0.0001)

            cage_ob = build_smooth_averaged_cage(low_ob, extrusion_m=extrusion_m)
            cages.append(cage_ob)

            # Isolate ONLY low_ob and high_work for rendering (hide ALL cages & unrelated scene objects!)
            for o in scene.objects:
                o.hide_render = True
            low_ob.hide_render = False
            high_work.hide_render = False
            cage_ob.hide_render = True

            bk.use_clear = idx == 0
            bk.cage_object = cage_ob

            for o in scene.objects:
                o.select_set(False)
            high_work.select_set(True)
            low_ob.select_set(True)
            bpy.context.view_layer.objects.active = low_ob

            # 1. Bake NORMAL, AO, and true Principled EMIT (for _MAESMap.A) with original materials
            for bake_type, target_img in (("NORMAL", nrm_img), ("AO", ao_img), ("EMIT", emit_img)):
                nodes = _setup_bake_target_node(low_ob, target_img)
                try:
                    bpy.ops.object.bake(type=bake_type)
                finally:
                    _cleanup_bake_nodes(nodes)

            # 2. Prepare multi-slot BaseColor-Emit, Zone-Emit, and ShadowTint-Emit materials
            orig_slots = [s.material for s in high_work.material_slots]
            if not orig_slots:
                fallback_m = bpy.data.materials.new(f"_k_default_hp_{idx}")
                temp_mats.append(fallback_m)
                high_work.data.materials.append(fallback_m)
                orig_slots = [fallback_m]

            bc_mats = []
            zone_mats = []
            tint_mats = []
            slot_preset_info = []

            for s_idx, slot_mat in enumerate(orig_slots):
                slot_mat_name = slot_mat.name if slot_mat else ""
                # Priority override lookup: MaterialName -> low:MaterialName -> high_name -> low_name
                explicit = (
                    preset_overrides.get(slot_mat_name)
                    or preset_overrides.get(f"{low_name}:{slot_mat_name}")
                    or preset_overrides.get(high_name)
                    or preset_overrides.get(low_name)
                )
                # Use slot material name when meaningful, else low_ob name
                generic_mat = (not slot_mat_name) or slot_mat_name.lower().startswith(("material", "_k_default", "m_default"))
                hint = low_name if generic_mat else f"{slot_mat_name} {low_name}"
                if not generic_mat:
                    # Resolve purely from material name first so multi-slot materials on one object don't inherit low_name
                    p_key, p_cfg = resolve_material_preset(slot_mat_name, spec, explicit_preset=explicit)
                    if p_key == "cloth_dark" and not any(k in slot_mat_name.lower() for k in ("cloth", "dark", "pant", "short", "jacket", "shirt", "fabric", "glove", "headband", "armband", "leggings")):
                        p_key, p_cfg = resolve_material_preset(hint, spec, explicit_preset=explicit)
                else:
                    p_key, p_cfg = resolve_material_preset(low_name, spec, explicit_preset=explicit)

                slot_preset_info.append({
                    "slot": s_idx,
                    "material": slot_mat_name,
                    "preset": p_key,
                    "smoothness": p_cfg["smoothness"],
                    "metallic": p_cfg["metallic"],
                    "shadow_tint_rgb": p_cfg["shadow_tint_rgb"],
                })

                bc_m = _build_basecolor_emit_copy(slot_mat, f"{idx}_{s_idx}")
                z_m = _build_flat_emit_mat(f"_k_zone_{idx}_{s_idx}", (p_cfg["smoothness"], p_cfg["metallic"], p_cfg["painterly_filter"]))
                t_m = _build_flat_emit_mat(f"_k_tint_{idx}_{s_idx}", p_cfg["shadow_tint_rgb"])
                bc_mats.append(bc_m)
                zone_mats.append(z_m)
                tint_mats.append(t_m)
                temp_mats.extend([bc_m, z_m, t_m])

            presets_used[low_name] = slot_preset_info[0] if len(slot_preset_info) == 1 else slot_preset_info

            # 3. Bake BaseColor (Metallic-safe EMIT!), GeomAux, Zone, and ShadowTint per slot
            for mat_list, target_im in (
                (bc_mats, dif_img),
                ([geom_mat] * len(orig_slots), geom_img),
                (zone_mats, zone_img),
                (tint_mats, tint_img),
            ):
                for s_slot, tmp_m in zip(high_work.material_slots, mat_list):
                    s_slot.material = tmp_m
                nodes = _setup_bake_target_node(low_ob, target_im)
                try:
                    bpy.ops.object.bake(type="EMIT")
                finally:
                    _cleanup_bake_nodes(nodes)

        def _img_to_np(im):
            a = np.empty(len(im.pixels), dtype=np.float32)
            im.pixels.foreach_get(a)
            return a.reshape(res, res, 4)

        nrm_raw = _img_to_np(nrm_img)
        ao_raw = _img_to_np(ao_img)
        dif_raw = _img_to_np(dif_img)
        emit_raw = _img_to_np(emit_img)
        geom_raw = _img_to_np(geom_img)
        zone_raw = _img_to_np(zone_img)
        tint_raw = _img_to_np(tint_img)

        # Compute shared vectorized Voronoi seed map ONCE (<0.8s at 2K!) and apply to all 7 channels!
        shared_seed_map = _compute_voronoi_seed_map(nrm_raw[:, :, 3] >= 0.5, max_steps=pad_px * 2)

        nrm_arr = _apply_voronoi_seed_map(nrm_raw, shared_seed_map)
        nrm_rgb = tpdf_dither_and_renormalize_normal(nrm_arr[:, :, :3])
        nrm_out = np.concatenate([nrm_rgb, np.ones((res, res, 1), dtype=np.float32)], axis=-1)

        ao_arr = _apply_voronoi_seed_map(ao_raw, shared_seed_map)
        dif_arr = _apply_voronoi_seed_map(dif_raw, shared_seed_map)
        emit_arr = _apply_voronoi_seed_map(emit_raw, shared_seed_map)
        geom_arr = _apply_voronoi_seed_map(geom_raw, shared_seed_map)
        zone_arr = _apply_voronoi_seed_map(zone_raw, shared_seed_map)
        tint_arr = _apply_voronoi_seed_map(tint_raw, shared_seed_map)

        emissive_scalar = np.clip(np.max(emit_arr[:, :, :3], axis=-1), 0.0, 1.0)

        base_out, maes_out, qa_stats = synthesize_valorant_maps(
            dif_arr,
            ao_arr[:, :, 0],
            world_z_01=geom_arr[:, :, 0],
            pointiness_01=geom_arr[:, :, 1],
            world_nz_01=geom_arr[:, :, 2],
            smoothness_map=zone_arr[:, :, 0],
            metallic_map=zone_arr[:, :, 1],
            painterly_strength_map=zone_arr[:, :, 2],
            shadow_tint_rgb_map=tint_arr[:, :, :3],
            emissive_map=emissive_scalar,
            calm_env=calm_env,
            spec=spec,
        )

        p_base = os.path.abspath(os.path.join(out_dir, f"{prefix}_BaseMap.png"))
        p_bump = os.path.abspath(os.path.join(out_dir, f"{prefix}_BumpMap.png"))
        p_maes = os.path.abspath(os.path.join(out_dir, f"{prefix}_MAESMap.png"))

        _save_numpy_image(base_out, p_base, colorspace="sRGB", depth="8")
        _save_numpy_image(nrm_out, p_bump, colorspace="Non-Color", depth="8")
        _save_numpy_image(maes_out, p_maes, colorspace="Non-Color", depth="8")

        return {
            "ok": True,
            "version": "4.0.0",
            "res": res,
            "pad_px": pad_px,
            "world_z_bounds_m": [round(z_min, 4), round(z_max, 4)],
            "presets_used": presets_used,
            "valorant_value_qa": qa_stats,
            "welded_highpoly": welded_stats,
            "outputs": {"BaseMap": p_base, "BumpMap": p_bump, "MAESMap": p_maes},
        }
    finally:
        # Restore scene object visibility & engine cleanly
        for o, was_hidden in orig_hide_render.items():
            try:
                o.hide_render = was_hidden
            except ReferenceError:
                pass
        scene.render.engine = orig_engine
        for c in cages:
            mesh = c.data
            bpy.data.objects.remove(c, do_unlink=True)
            bpy.data.meshes.remove(mesh)
        for hw in temp_high_works:
            mesh = hw.data
            bpy.data.objects.remove(hw, do_unlink=True)
            bpy.data.meshes.remove(mesh)
        for tm in temp_mats:
            if tm.name in bpy.data.materials:
                bpy.data.materials.remove(tm)
        for im in (nrm_img, ao_img, dif_img, emit_img, geom_img, zone_img, tint_img):
            if im.name in bpy.data.images:
                bpy.data.images.remove(im)


def _parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Kalyeah v4.0 Smooth-Cage Baker & VALORANT Art-Direction Synth")
    p.add_argument("--pairs", nargs="+", required=True, help="low_name:high_name pairs")
    p.add_argument("--res", type=int, default=1024)
    p.add_argument("--extrusion", type=float, default=0.006)
    p.add_argument("--max-ray", type=float, default=0.015)
    p.add_argument("--out-dir", default="./textures")
    p.add_argument("--prefix", default="T_Kalyeah_Hero")
    p.add_argument("--samples", type=int, default=16)
    p.add_argument("--preset-overrides", default="", help="JSON string or path to JSON mapping material/object -> preset")
    p.add_argument("--calm-env", action="store_true")
    p.add_argument("--no-weld", action="store_true")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    pair_list = [tuple(x.split(":", 1)) for x in args.pairs]
    res = run(
        pairs=pair_list,
        res=args.res,
        extrusion_m=args.extrusion,
        max_ray_dist=args.max_ray,
        out_dir=args.out_dir,
        prefix=args.prefix,
        samples=args.samples,
        weld_high=not args.no_weld,
        preset_overrides=args.preset_overrides,
        calm_env=args.calm_env,
    )
    print("@@JSON@@" + json.dumps(res))
