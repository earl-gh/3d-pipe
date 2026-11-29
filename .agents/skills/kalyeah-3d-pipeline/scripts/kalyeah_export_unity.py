"""Kalyeah 2-SMR Pre-Export Merger, Morph+Normal-Safe Unity FBX Exporter & 6-Cam QA (Blender 5.2.2 LTS, v4.0.0).

Zero external pip dependencies (pure bpy + bmesh + numpy + mathutils).
What v4.0.0 guarantees:
  1. Filters strictly to active LOD0 meshes (never merges _LOD1/_LOD2/_Cage/colliders), unifies
     UV layer names before join(), and strictly enforces <= 2 SkinnedMeshRenderers
     (SK_<Hero>_Body + SK_<Hero>_GearHair — zero Extra2/Extra3!).
  2. Preserves custom split normals on BOTH non-shape-key meshes (native TRIANGULATE modifier with
     keep_custom_normals=True) AND shape-key meshes (bmesh loop-index normal cache +
     normals_split_custom_set) while keeping every BlendShape intact.
  3. Selects EMPTY VFX sockets alongside merged SMRs and Armatures so socket_* empties export into FBX.
  4. Hardens round-trip FBX verification (fails if >2 SMRs, 0 morphs on hero LOD0, stray _end bones,
     non-unit armature scale, lost custom normals, or dimension mismatch) and purges all imported
     temporary orphan data-blocks cleanly.
  5. Renders the 6-Camera Visual Truth Sheet at native 420px mobile-preview height with isolated
     studio lighting (disables extra scene SUNs) and quantitative 3D + 2D right-shoulder aim-lane
     clearance telemetry.

Usage (Headless):
  blender -b hero.blend --factory-startup --python-exit-code 1 \
    -P kalyeah_export_unity.py -- --hero Karding --out-fbx ./export/SK_Karding.fbx --sheet ./renders/karding_6cam.png
"""

import argparse
import json
import math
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

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC_PATH = os.path.join(SKILL_DIR, "resources", "kalyeah_spec.json")

BODY_BUCKET_KEYWORDS = ("body", "skin", "face", "head", "eye", "mouth", "teeth", "tongue", "neck")


def load_spec(spec_path=SPEC_PATH):
    with open(spec_path, "r", encoding="utf-8") as f:
        return json.load(f)


def lock_triangulate_morph_safe(ob):
    """FIXED quad triangulation that preserves BOTH Shape Keys AND custom split normals (Blender 5.2.2 LTS)."""
    me = ob.data
    has_sk = bool(me.shape_keys and len(me.shape_keys.key_blocks) > 0)
    had_custom = bool(getattr(me, "has_custom_normals", False))

    if not has_sk:
        # Native TRIANGULATE modifier preserves custom split normals cleanly without bmesh wipe!
        arm_mods = [m for m in ob.modifiers if m.type == "ARMATURE"]
        tri = ob.modifiers.new("_KalyeahLockTriangulate", "TRIANGULATE")
        tri.quad_method = "FIXED"
        tri.ngon_method = "BEAUTY"
        tri.keep_custom_normals = True
        with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob]):
            if arm_mods:
                bpy.ops.object.modifier_move_to_index(modifier=tri.name, index=0)
            bpy.ops.object.modifier_apply(modifier=tri.name)
        me.update()
        return

    # Shape-key path: cache per-loop custom normals via bmesh int loop layer across bmesh.ops.triangulate!
    cached_nrms = [tuple(cn.vector) for cn in me.corner_normals] if had_custom else None

    bm = bmesh.new()
    bm.from_mesh(me)
    l_layer = None
    if cached_nrms is not None:
        l_layer = bm.loops.layers.int.new("_k_orig_loop")
        idx = 0
        for f in bm.faces:
            for l in f.loops:
                l[l_layer] = idx
                idx += 1

    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="FIXED", ngon_method="BEAUTY")

    new_nrms = None
    if l_layer is not None:
        new_nrms = [cached_nrms[l[l_layer]] for f in bm.faces for l in f.loops]
        bm.loops.layers.int.remove(l_layer)

    bm.to_mesh(me)
    bm.free()

    if new_nrms is not None:
        me.normals_split_custom_set(new_nrms)
    me.update()


def _unify_uv_layers(ob):
    """Rename active UV layers deterministically before join() so UVs never split or blank out."""
    uvs = ob.data.uv_layers
    if not uvs:
        return
    # Make sure primary active UV is index 0 named 'UVMap'
    active = uvs.active or uvs[0]
    active.name = "UVMap"
    for idx, uv in enumerate(uvs):
        if uv == active:
            continue
        if idx == 1 or "lightmap" in uv.name.lower():
            uv.name = "UVMap_Lightmap"
        else:
            uv.name = f"UVMap_{idx}"
    active.active = True
    active.active_render = True


def _is_body_bucket(ob):
    if ob.data.shape_keys and len(ob.data.shape_keys.key_blocks) > 1:
        return True
    name_l = ob.name.lower()
    mat_l = (ob.data.materials[0].name.lower() if ob.data.materials and ob.data.materials[0] else "")
    return any(k in name_l or k in mat_l for k in BODY_BUCKET_KEYWORDS)


def _prepare_clone(src, warnings):
    dup = src.copy()
    dup.data = src.data.copy()
    bpy.context.scene.collection.objects.link(dup)

    has_sk = bool(dup.data.shape_keys and len(dup.data.shape_keys.key_blocks) > 1)
    for mod in list(dup.modifiers):
        if mod.type == "ARMATURE":
            continue
        if not has_sk:
            with bpy.context.temp_override(object=dup, active_object=dup, selected_objects=[dup]):
                bpy.ops.object.modifier_apply(modifier=mod.name)
        else:
            # Bake custom normals from evaluated depsgraph if removing a normal modifier on a shape-key mesh
            if mod.type in ("WEIGHTED_NORMAL", "DATA_TRANSFER", "NORMAL_EDIT"):
                deps = bpy.context.evaluated_depsgraph_get()
                ev_ob = dup.evaluated_get(deps)
                ev_me = ev_ob.to_mesh()
                if len(ev_me.loops) == len(dup.data.loops):
                    baked_nrms = [tuple(cn.vector) for cn in ev_me.corner_normals]
                    dup.modifiers.remove(mod)
                    dup.data.normals_split_custom_set(baked_nrms)
                    ev_ob.to_mesh_clear()
                    continue
                ev_ob.to_mesh_clear()
            warnings.append(f"[{src.name}] Removed non-Armature modifier '{mod.name}' ({mod.type}) on shape-key mesh.")
            dup.modifiers.remove(mod)

    _unify_uv_layers(dup)
    lock_triangulate_morph_safe(dup)
    return dup


def _duplicate_and_merge_to_max_2_smrs(mesh_objs, hero_name, lod_suffix="_LOD0", smr_prefix="SK", warnings=None):
    """Duplicate authoring meshes and merge strictly into <= 2 SMRs (Body + GearHair)."""
    warnings = warnings if warnings is not None else []
    body_srcs = []
    gear_srcs = []
    for ob in mesh_objs:
        if _is_body_bucket(ob):
            body_srcs.append(ob)
        else:
            gear_srcs.append(ob)

    # If everything fell into GearHair (e.g. generic test cube or prop), keep as single Body SMR
    buckets = []
    if body_srcs:
        buckets.append(("Body", body_srcs))
    if gear_srcs:
        buckets.append(("GearHair" if body_srcs else "Body", gear_srcs))

    merged_objs = []
    for role_tag, src_list in buckets:
        clones = [_prepare_clone(src, warnings) for src in src_list]
        if len(clones) > 1:
            # Ensure shape-key holder is the active join target
            clones.sort(key=lambda o: 0 if (o.data.shape_keys and len(o.data.shape_keys.key_blocks) > 1) else 1)
            # If ANY clone has custom split normals, materialize corner normals on all clones before join()
            if any(getattr(c.data, "has_custom_normals", False) for c in clones):
                for c in clones:
                    if not getattr(c.data, "has_custom_normals", False):
                        c.data.normals_split_custom_set([tuple(cn.vector) for cn in c.data.corner_normals])
            active = clones[0]
            with bpy.context.temp_override(active_object=active, selected_objects=clones, selected_editable_objects=clones):
                bpy.ops.object.join()
            merged = active
        else:
            merged = clones[0]

        merged.name = f"{smr_prefix}_{hero_name}_{role_tag}{lod_suffix}"
        merged.data.name = merged.name + "_Mesh"
        merged_objs.append(merged)

    return merged_objs


def _combined_world_bbox(mesh_objs):
    pts = [ob.matrix_world @ Vector(c) for ob in mesh_objs for c in ob.bound_box]
    if not pts:
        return (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), [0.0, 0.0, 0.0]
    xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
    bmin = (min(xs), min(ys), min(zs))
    bmax = (max(xs), max(ys), max(zs))
    dims = [bmax[0] - bmin[0], bmax[1] - bmin[1], bmax[2] - bmin[2]]
    return bmin, bmax, dims


def _roundtrip_verify_fbx(
    fbx_path,
    max_smrs=2,
    expected_dims=None,
    expected_morphs=0,
    require_morphs=False,
    expected_custom_normals=False,
    expected_sockets=None,
):
    """Import FBX into an isolated temporary scene, enforce strict Unity checks, and purge all temp orphans."""
    orig_scene = bpy.context.scene
    tmp_scene = bpy.data.scenes.new("_kalyeah_fbx_verify")

    # Snapshot existing data-block pointers so we purge ONLY newly created import orphans!
    before_objs = set(bpy.data.objects)
    before_meshes = set(bpy.data.meshes)
    before_arms = set(bpy.data.armatures)
    before_mats = set(bpy.data.materials)
    before_actions = set(bpy.data.actions)
    before_images = set(bpy.data.images)

    bpy.context.window.scene = tmp_scene
    try:
        bpy.ops.import_scene.fbx(filepath=fbx_path)
        meshes = [o for o in tmp_scene.objects if o.type == "MESH"]
        arms = [o for o in tmp_scene.objects if o.type == "ARMATURE"]
        empties = [o for o in tmp_scene.objects if o.type == "EMPTY"]

        tris = sum(sum(max(0, len(p.vertices) - 2) for p in m.data.polygons) for m in meshes)
        leaf_ends = [b.name for a in arms for b in a.data.bones if b.name.endswith("_end")]
        arm_scales = {a.name: [round(s, 4) for s in a.scale] for a in arms}
        shape_keys = sum(max(0, len(m.data.shape_keys.key_blocks) - 1) for m in meshes if m.data.shape_keys)
        has_cn = any(bool(getattr(m.data, "has_custom_normals", False)) for m in meshes)
        dims = {m.name: [round(d, 4) for d in m.dimensions] for m in meshes}
        _, _, combined_dims = _combined_world_bbox(meshes)
        # Strip Blender's transient .001 duplicate-name suffix created when round-tripping in the same session
        imported_sockets = sorted(
            re.sub(r"\.\d{3}$", "", e.name) for e in empties if e.name.startswith("socket_")
        )

        failures = []
        if not os.path.exists(fbx_path) or os.path.getsize(fbx_path) == 0:
            failures.append("Exported FBX file is missing or 0 bytes.")
        if len(meshes) == 0:
            failures.append("Imported 0 meshes from FBX.")
        if len(meshes) > max_smrs:
            failures.append(f"Imported SMR count {len(meshes)} exceeds strict max {max_smrs}.")
        if leaf_ends:
            failures.append(f"Found {len(leaf_ends)} stray '_end' leaf bones.")
        for aname, sc in arm_scales.items():
            if any(abs(s - 1.0) >= 0.01 for s in sc):
                failures.append(f"Armature '{aname}' scale {sc} != (1, 1, 1).")
        if require_morphs and shape_keys == 0:
            failures.append("Hero LOD0 exported with 0 BlendShapes/Shape Keys.")
        elif expected_morphs > 0 and shape_keys < expected_morphs:
            failures.append(f"Shape keys lost during FBX export ({shape_keys} imported < {expected_morphs} expected).")
        if expected_custom_normals and not has_cn:
            failures.append("Custom split normals were lost during FBX round-trip.")
        if expected_dims is not None and len(meshes) > 0:
            # Verify combined bounding box matches pre-export dimensions within max(2.5cm, 3%)
            for axis_i, axis_lbl in enumerate(("X", "Y", "Z")):
                exp_v = float(expected_dims[axis_i])
                imp_v = float(combined_dims[axis_i])
                tol = max(0.025, 0.03 * exp_v)
                if abs(imp_v - exp_v) > tol:
                    failures.append(f"Dimension mismatch on {axis_lbl}: imported {imp_v:.3f}m vs expected {exp_v:.3f}m.")
        if expected_sockets:
            missing_sock = [s for s in expected_sockets if s not in imported_sockets]
            if missing_sock:
                failures.append(f"VFX sockets missing in FBX round-trip: {missing_sock}.")

        return {
            "fbx_exists": os.path.exists(fbx_path),
            "fbx_bytes": os.path.getsize(fbx_path) if os.path.exists(fbx_path) else 0,
            "imported_meshes": [m.name for m in meshes],
            "imported_smr_count": len(meshes),
            "imported_tris": tris,
            "imported_shape_keys": shape_keys,
            "imported_has_custom_normals": has_cn,
            "imported_sockets": imported_sockets,
            "armature_scales": arm_scales,
            "stray_leaf_end_bones": leaf_ends,
            "mesh_dimensions": dims,
            "combined_dimensions_m": [round(d, 4) for d in combined_dims],
            "roundtrip_failures": failures,
            "roundtrip_ok": len(failures) == 0,
        }
    finally:
        bpy.context.window.scene = orig_scene
        for o in list(bpy.data.objects):
            if o not in before_objs:
                bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.scenes.remove(tmp_scene)
        for me in list(bpy.data.meshes):
            if me not in before_meshes and me.users == 0:
                bpy.data.meshes.remove(me)
        for ar in list(bpy.data.armatures):
            if ar not in before_arms and ar.users == 0:
                bpy.data.armatures.remove(ar)
        for ma in list(bpy.data.materials):
            if ma not in before_mats and ma.users == 0:
                bpy.data.materials.remove(ma)
        for ac in list(bpy.data.actions):
            if ac not in before_actions and ac.users == 0:
                bpy.data.actions.remove(ac)
        for im in list(bpy.data.images):
            if im not in before_images and im.users == 0:
                bpy.data.images.remove(im)


def _compute_3d_aim_lane_clearance(mesh_objs, spec):
    """Quantitative 3D right-shoulder aim-lane clearance audit against kalyeah_spec.json."""
    bmin, bmax, dims = _combined_world_bbox(mesh_objs)
    cx = 0.5 * (bmin[0] + bmax[0])
    zmin, h_m = bmin[2], max(0.1, dims[2])

    aim_cfg = spec.get("tps_camera_rig", {}).get("aim_lane_clear_zone_m") or spec.get("hero_budgets", {}).get("aim_lane_clearance_m", {})
    x_lo, x_hi = aim_cfg.get("x_range", [0.18, 0.35])
    z_lo_r, z_hi_r = aim_cfg.get("z_ratio", aim_cfg.get("z_range_ratio_of_height", [0.74, 0.94]))
    max_intr_pct = float(aim_cfg.get("max_intrusion_pct", 2.0))
    z_lo = zmin + z_lo_r * h_m
    z_hi = zmin + z_hi_r * h_m
    # Upper sightline core above shoulder cap (84%-94% H)
    z_upper_lo = zmin + max(0.84, z_lo_r) * h_m

    total_verts = 0
    in_box = 0
    in_upper_sightline = 0
    for ob in mesh_objs:
        mw = ob.matrix_world
        for v in ob.data.vertices:
            total_verts += 1
            p = mw @ v.co
            # In Blender (-Y forward, +Z up), character RIGHT shoulder is -X (F x U = (-1,0,0))
            dx = cx - p.x
            if x_lo <= dx <= x_hi and z_lo <= p.z <= z_hi:
                in_box += 1
                if p.z >= z_upper_lo:
                    in_upper_sightline += 1

    intr_pct = (100.0 * in_box / total_verts) if total_verts > 0 else 0.0
    upper_pct = (100.0 * in_upper_sightline / total_verts) if total_verts > 0 else 0.0
    return {
        "x_range_m": [x_lo, x_hi],
        "z_range_m": [round(z_lo, 4), round(z_hi, 4)],
        "intruding_verts": in_box,
        "upper_sightline_verts": in_upper_sightline,
        "intrusion_3d_pct": round(intr_pct, 3),
        "upper_sightline_3d_pct": round(upper_pct, 3),
        "max_intrusion_pct_limit": max_intr_pct,
        "clear_3d": (upper_pct <= max_intr_pct),
    }


def _render_panel(scene, cam_ob, pos, target, fov_deg, w, h, tmp_png, transparent=False):
    prev_trans = scene.render.film_transparent
    scene.render.film_transparent = bool(transparent)
    try:
        cam_ob.location = Vector(pos)
        direction = Vector(target) - cam_ob.location
        cam_ob.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        cam_ob.data.lens_unit = "FOV"
        cam_ob.data.angle = math.radians(fov_deg)
        scene.render.resolution_x = w
        scene.render.resolution_y = h
        scene.render.filepath = tmp_png
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(tmp_png)
        arr = np.empty(len(im.pixels), dtype=np.float32)
        im.pixels.foreach_get(arr)
        arr = arr.reshape(h, w, 4)
        bpy.data.images.remove(im)
        return arr
    finally:
        scene.render.film_transparent = prev_trans


def _composite_over_studio_bg(rgba, bg_rgb=(0.20, 0.22, 0.26)):
    a = np.clip(rgba[:, :, 3:4], 0.0, 1.0)
    bg = np.array(bg_rgb, dtype=np.float32)[None, None, :]
    rgb = rgba[:, :, :3] * a + bg * (1.0 - a)
    return np.concatenate([rgb, np.ones((rgba.shape[0], rgba.shape[1], 1), dtype=np.float32)], axis=-1)


def render_6cam_visual_sheet(mesh_objs, out_png, spec=None, panel_h=None):
    """Render 3x2 Kalyeah Visual Truth Sheet at native 420px mobile height with isolated lighting & aim-lane QA."""
    spec = spec or load_spec()
    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    mobile_h = int(panel_h if panel_h is not None else spec.get("visual_qa_6cam", {}).get("mobile_preview_height_px", 420))
    panel_h = mobile_h
    panel_w = int(round(panel_h * 4.0 / 3.0))

    scene = bpy.context.scene
    orig_engine = scene.render.engine
    orig_cam = scene.camera
    orig_res = (scene.render.resolution_x, scene.render.resolution_y)
    # Disable all pre-existing scene lights so we get clean isolated studio lighting (zero stacked SUNs!)
    orig_light_hide = {o: o.hide_render for o in scene.objects if o.type == "LIGHT"}
    for lo in orig_light_hide:
        lo.hide_render = True

    scene.render.engine = "BLENDER_EEVEE"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"

    bmin, bmax, dims = _combined_world_bbox(mesh_objs)
    cx, cy = 0.5 * (bmin[0] + bmax[0]), 0.5 * (bmin[1] + bmax[1])
    zmin, h_m = bmin[2], max(0.2, dims[2])
    center = (cx, cy, zmin + 0.52 * h_m)
    head_c = (cx, cy, zmin + 0.86 * h_m)
    back_c = (cx, cy, zmin + 0.68 * h_m)

    cam_data = bpy.data.cameras.new("_kalyeah_qa_cam")
    cam_ob = bpy.data.objects.new("_kalyeah_qa_cam", cam_data)
    scene.collection.objects.link(cam_ob)
    scene.camera = cam_ob

    light_data = bpy.data.lights.new("_kalyeah_qa_key", type="SUN")
    light_data.energy = 3.0
    light_ob = bpy.data.objects.new("_kalyeah_qa_key", light_data)
    light_ob.rotation_euler = (math.radians(45), 0.0, math.radians(-35))
    scene.collection.objects.link(light_ob)

    fill_data = bpy.data.lights.new("_kalyeah_qa_fill", type="SUN")
    fill_data.energy = 1.4
    fill_ob = bpy.data.objects.new("_kalyeah_qa_fill", fill_data)
    fill_ob.rotation_euler = (math.radians(55), 0.0, math.radians(145))
    scene.collection.objects.link(fill_ob)

    aim_qa = _compute_3d_aim_lane_clearance(mesh_objs, spec)

    tmp_png = out_png + ".panel.png"
    try:
        # 1. Front Hero View (native 420px mobile height over clean studio backdrop)
        p1 = _composite_over_studio_bg(
            _render_panel(scene, cam_ob, (cx, cy - h_m * 2.45, center[2]), center, 38.0, panel_w, panel_h, tmp_png, transparent=True)
        )
        # 2. True 420px Mobile-Scale Marvel Rivals 3P Over-Right-Shoulder Rear Camera (Blender -X = right!)
        ox, oy, oz = spec["visual_qa_6cam"]["tps_camera_offset_m"]
        tps_cam_pos = (cx - abs(ox), cy + oy, back_c[2] + oz)
        tps_aim_target = (cx - abs(ox), cy - 15.0, back_c[2] + oz)
        p2_alpha = _render_panel(
            scene,
            cam_ob,
            tps_cam_pos,
            tps_aim_target,
            spec["visual_qa_6cam"]["tps_camera_fov_deg"],
            panel_w,
            panel_h,
            tmp_png,
            transparent=True,
        )
        # Quantitative 2D reticle aim-lane occlusion test inside central 8% box around crosshair!
        cy_px, cx_px = panel_h // 2, panel_w // 2
        half_box = max(8, int(round(panel_h * 0.04)))
        reticle_alpha = p2_alpha[cy_px - half_box : cy_px + half_box, cx_px - half_box : cx_px + half_box, 3]
        reticle_occ_pct = float(100.0 * np.mean(reticle_alpha > 0.5))
        max_intr = float(aim_qa.get("max_intrusion_pct_limit", 2.0))
        aim_qa["reticle_2d_occlusion_pct"] = round(reticle_occ_pct, 2)
        aim_qa["clear_2d_reticle"] = reticle_occ_pct <= max(max_intr, 5.0)
        aim_qa["aim_lane_clear"] = bool(aim_qa["clear_3d"] and aim_qa["clear_2d_reticle"])

        p2 = _composite_over_studio_bg(p2_alpha)

        # 3. Grayscale Luminance Map of Front Hero (Riot vertical value ramp)
        lum = (0.2126 * p1[:, :, 0] + 0.7152 * p1[:, :, 1] + 0.0722 * p1[:, :, 2])[:, :, None]
        p3 = np.concatenate([lum, lum, lum, np.ones((panel_h, panel_w, 1), dtype=np.float32)], axis=-1)
        # 4. Face & Eye Catchlight Macro
        p4 = _composite_over_studio_bg(
            _render_panel(scene, cam_ob, (cx, cy - h_m * 0.72, head_c[2]), head_c, 32.0, panel_w, panel_h, tmp_png, transparent=True)
        )
        # 5. Over-the-Shoulder Crosshair Aim-Lane Overlay (green if clear, red if intruded!)
        p5 = p2.copy()
        ret_col = [0.0, 1.0, 0.75] if aim_qa["aim_lane_clear"] else [1.0, 0.2, 0.2]
        p5[cy_px - 1 : cy_px + 2, cx_px - 20 : cx_px + 21, :3] = ret_col
        p5[cy_px - 20 : cy_px + 21, cx_px - 1 : cx_px + 2, :3] = ret_col
        # Draw reticle QA box boundary
        p5[cy_px - half_box, cx_px - half_box : cx_px + half_box, :3] = ret_col
        p5[cy_px + half_box, cx_px - half_box : cx_px + half_box, :3] = ret_col
        p5[cy_px - half_box : cy_px + half_box, cx_px - half_box, :3] = ret_col
        p5[cy_px - half_box : cy_px + half_box, cx_px + half_box, :3] = ret_col
        # 6. Rear 3/4 Back-Hair & Cape Silhouette Macro
        p6 = _composite_over_studio_bg(
            _render_panel(scene, cam_ob, (cx - h_m * 0.95, cy + h_m * 1.45, back_c[2] + 0.12), back_c, 38.0, panel_w, panel_h, tmp_png, transparent=True)
        )

        for pnl in (p1, p2, p3, p4, p5, p6):
            pnl[:2, :, :3] = [0.75, 0.80, 0.88]
            pnl[-2:, :, :3] = [0.75, 0.80, 0.88]
            pnl[:, :2, :3] = [0.75, 0.80, 0.88]
            pnl[:, -2:, :3] = [0.75, 0.80, 0.88]

        top_row = np.concatenate([p1, p2, p3], axis=1)
        bot_row = np.concatenate([p4, p5, p6], axis=1)
        sheet = np.concatenate([bot_row, top_row], axis=0)

        sh, sw, _ = sheet.shape
        out_im = bpy.data.images.new("_kalyeah_6cam_sheet", width=sw, height=sh, alpha=True)
        out_im.pixels.foreach_set(sheet.astype(np.float32).ravel())
        out_im.filepath_raw = os.path.abspath(out_png)
        out_im.file_format = "PNG"
        out_im.save()
        bpy.data.images.remove(out_im)

        return {
            "sheet_png": os.path.abspath(out_png),
            "sheet_resolution": [sw, sh],
            "mobile_preview_height_px": panel_h,
            "aim_lane_qa": aim_qa,
        }
    finally:
        if os.path.exists(tmp_png):
            os.remove(tmp_png)
        for lo, was_hidden in orig_light_hide.items():
            try:
                lo.hide_render = was_hidden
            except ReferenceError:
                pass
        scene.camera = orig_cam
        scene.render.engine = orig_engine
        scene.render.resolution_x, scene.render.resolution_y = orig_res
        bpy.data.objects.remove(cam_ob, do_unlink=True)
        bpy.data.cameras.remove(cam_data)
        bpy.data.objects.remove(light_ob, do_unlink=True)
        bpy.data.lights.remove(light_data)
        bpy.data.objects.remove(fill_ob, do_unlink=True)
        bpy.data.lights.remove(fill_data)


def _filter_active_lod_meshes(scene_objs, lod_suffix="_LOD0"):
    """Select only visible active LOD meshes (excluding _LOD1/_LOD2/_Cage/colliders when exporting LOD0)."""
    want_suffix = lod_suffix.upper()
    out = []
    for o in scene_objs:
        if o.type != "MESH" or not o.visible_get():
            continue
        up = o.name.upper()
        if up.endswith("_CAGE") or up.startswith(("UBX_", "UCX_", "USP_", "UCP_")):
            continue
        if want_suffix in ("", "_LOD0"):
            if up.endswith(("_LOD1", "_LOD2", "_LOD3")):
                continue
        else:
            if not up.endswith(want_suffix):
                continue
        out.append(o)
    return out


def run(
    hero_name="Hero",
    objects=None,
    out_fbx="./export/SK_Hero.fbx",
    sheet_png="",
    export_anims=False,
    lod_suffix="_LOD0",
    smr_prefix="",
    require_hero_morphs=True,
):
    spec = load_spec()
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    if not smr_prefix:
        exp_names = spec.get("hero_budgets", {}).get("export_smr_names", ["SK_Hero_Body", "SK_Hero_GearHair"])
        smr_prefix = exp_names[0].split("_")[0] if exp_names else "SK"

    if objects:
        src_meshes = [bpy.data.objects[n] for n in objects if n in bpy.data.objects and bpy.data.objects[n].type == "MESH"]
    else:
        src_meshes = _filter_active_lod_meshes(bpy.context.scene.objects, lod_suffix=lod_suffix)
    arm_objs = [o for o in bpy.context.scene.objects if o.visible_get() and o.type == "ARMATURE"]
    socket_empties = [
        o for o in bpy.context.scene.objects
        if o.type == "EMPTY" and (o.name.startswith("socket_") or (o.parent in arm_objs))
    ]

    if not src_meshes:
        return {"ok": False, "error": "No visible active-LOD MESH objects to export."}

    warnings = []
    os.makedirs(os.path.dirname(os.path.abspath(out_fbx)), exist_ok=True)
    merged = _duplicate_and_merge_to_max_2_smrs(
        src_meshes, hero_name, lod_suffix=lod_suffix, smr_prefix=smr_prefix, warnings=warnings
    )

    try:
        for o in bpy.context.scene.objects:
            o.select_set(False)
        for m in merged:
            m.select_set(True)
        for a in arm_objs:
            a.select_set(True)
        for s in socket_empties:
            s.select_set(True)
        bpy.context.view_layer.objects.active = arm_objs[0] if arm_objs else merged[0]

        kw = dict(spec["fbx_export_unity_skeletal"])
        kw["object_types"] = set(kw["object_types"])
        kw["bake_anim"] = bool(export_anims)
        if not arm_objs:
            kw["bake_space_transform"] = True  # Static Unity prop/env only!
            kw["use_mesh_modifiers"] = True

        _, _, exp_dims = _combined_world_bbox(merged)
        exp_morphs = sum(max(0, len(m.data.shape_keys.key_blocks) - 1) for m in merged if m.data.shape_keys)
        exp_has_cn = any(bool(getattr(m.data, "has_custom_normals", False)) for m in merged)
        max_smrs = int(spec.get("hero_budgets", {}).get("max_skinned_mesh_renderers_exported", 2))
        is_hero_lod0 = bool(arm_objs) and (lod_suffix.upper() in ("", "_LOD0"))

        bpy.ops.export_scene.fbx(filepath=os.path.abspath(out_fbx), **kw)
        rt = _roundtrip_verify_fbx(
            os.path.abspath(out_fbx),
            max_smrs=max_smrs,
            expected_dims=exp_dims,
            expected_morphs=exp_morphs,
            require_morphs=(is_hero_lod0 and bool(require_hero_morphs)),
            expected_custom_normals=exp_has_cn,
            expected_sockets=[s.name for s in socket_empties if s.name.startswith("socket_")],
        )
        sheet_info = render_6cam_visual_sheet(merged, sheet_png, spec=spec) if sheet_png else None
        aim_qa = sheet_info["aim_lane_qa"] if sheet_info else _compute_3d_aim_lane_clearance(merged, spec)

        return {
            "ok": bool(rt["roundtrip_ok"]),
            "version": "4.0.0",
            "exported_fbx": os.path.abspath(out_fbx),
            "merged_smrs": [m.name for m in merged],
            "exported_sockets": [s.name for s in socket_empties],
            "warnings": warnings,
            "roundtrip": rt,
            "aim_lane_qa": aim_qa,
            "visual_qa_sheet": sheet_info["sheet_png"] if sheet_info else "",
            "visual_qa_sheet_meta": sheet_info,
        }
    finally:
        for m in merged:
            mesh = m.data
            bpy.data.objects.remove(m, do_unlink=True)
            bpy.data.meshes.remove(mesh)


def _parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Kalyeah v4.0 2-SMR Unity FBX Exporter & 6-Cam QA")
    p.add_argument("--hero", default="Hero")
    p.add_argument("--objects", nargs="*", default=None)
    p.add_argument("--out-fbx", required=True)
    p.add_argument("--sheet", default="")
    p.add_argument("--export-anims", action="store_true")
    p.add_argument("--lod-suffix", default="_LOD0")
    p.add_argument("--smr-prefix", default="")
    p.add_argument("--no-require-morphs", action="store_true")
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    res = run(
        hero_name=args.hero,
        objects=args.objects,
        out_fbx=args.out_fbx,
        sheet_png=args.sheet,
        export_anims=args.export_anims,
        lod_suffix=args.lod_suffix,
        smr_prefix=args.smr_prefix,
        require_hero_morphs=not args.no_require_morphs,
    )
    print("@@JSON@@" + json.dumps(res))
    if not res.get("ok"):
        sys.exit(1)
