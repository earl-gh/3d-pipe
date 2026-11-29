"""Kalyeah Declarative End-to-End Hero Pipeline Orchestrator (Blender 5.2.2 LTS, v4.0.0).

Zero external pip dependencies (pure stdlib + optional bpy detection).
Reads <asset>_contract.json + <hero>_recipe.json + resources/kalyeah_spec.json and builds /
executes a deterministic, checkpointed hero production pipeline:
  Stage 0: Contract, Recipe & v4.0 Spec Cross-Validation (pure Python structural + budget gates)
  Stage 1: Gate 1.5 High-Poly Prep (kalyeah_prep_highpoly.py)
  Stage 2: Canonical Archetype RBF Wrap + Armature/Socket/Jacobian Morphs (kalyeah_wrap_template.py)
           --> Wired Checkpoint 1: `after_wrap` (JSON + Visual-Diff Silhouette/Anthropometry PNG)
  Stage 3: Modular Gear Rig + UV/TD Pack + Hair Dome Normals + Facial Blendshapes
           (kalyeah_modular_gear_rig.py -> kalyeah_uv_td_pack.py ->
            kalyeah_hair_normals_uv.py -> kalyeah_facial_blendshapes.py)
  Stage 4: Smooth-Cage Cycles Bake & VALORANT _MAESMap Synth (kalyeah_bake_and_synth.py per zone)
           --> Wired Checkpoint 2: `after_bake_synth` (JSON + 420px/Rec.709/60-30-10/CVD PNG)
  Stage 5: 240-Frame Acrobatic Channelbags ROM + Anim QA (kalyeah_rom_channelbags.py + kalyeah_anim_qa.py)
           --> Wired Checkpoint 3: `after_240f_rom` (JSON + Visual Integrity PNG)
  Stage 6: Protected LOD1/LOD2 & Mobile Bone-LOD (kalyeah_lod_generator.py)
  Stage 7: Final Automated QA Gate (kalyeah_qa_gate.py + final kalyeah_visual_diff_qa.py)
  Stage 8: 2-SMR Morph-Safe Unity Generic FBX Export & 6-Cam Sheet (kalyeah_export_unity.py)

Supports `--dry-run` plan verification mode (validates contract/recipe/scripts/checkpoints and
emits complete declarative command graph without launching heavy bakes).

Usage (Headless Blender OR standalone Python 3):
  blender --background --factory-startup --python-exit-code 1 \
    -P kalyeah_hero_pipeline.py -- \
    --contract examples/hero_contract_example.json \
    --recipe examples/hero_recipe_example.json \
    --work-dir ./build/karding --dry-run --plan-out ./build/karding/plan.json
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(SCRIPT_DIR)
SPEC_PATH = os.path.join(SKILL_DIR, "resources", "kalyeah_spec.json")
CONTRACT_SCHEMA_PATH = os.path.join(SKILL_DIR, "resources", "schemas", "asset_contract.schema.json")
DEFAULT_BLENDER_EXE = r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"

with open(SPEC_PATH, "r", encoding="utf-8") as _f:
    CANONICAL_ARCHETYPES = {
        name: {"height": a["canonical_height_m"], "range": tuple(a["height_range_m"]), "template": a["template_blend"]}
        for name, a in json.load(_f)["archetypes"].items()
    }

PIPELINE_STAGES = [
    "prep_highpoly",
    "wrap_template",
    "checkpoint_after_wrap",
    "modular_gear_rig",
    "uv_td_pack",
    "hair_normals_uv",
    "facial_blendshapes",
    "bake_and_synth",
    "checkpoint_after_bake_synth",
    "rom_240f",
    "anim_qa_rom",
    "checkpoint_after_240f_rom",
    "lod_generate",
    "qa_gate",
    "export_unity",
]


def _detect_blender_exe(explicit_exe=""):
    if explicit_exe:
        return explicit_exe
    try:
        import bpy  # type: ignore
        if getattr(bpy.app, "binary_path", ""):
            return bpy.app.binary_path
    except Exception:
        pass
    if os.path.exists(DEFAULT_BLENDER_EXE):
        return DEFAULT_BLENDER_EXE
    return "blender"


def _load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def validate_contract_and_recipe(contract, recipe, spec):
    """Pure-Python structural & locked-v4.0 truth-constant validator (zero pip jsonschema dep)."""
    errors = []
    warnings = []
    valid_presets = set(spec.get("textures_and_pbr", {}).get("valorant_material_presets", {}).keys())

    # 1. Version & category checks
    if contract.get("schema_version") != "4.0.0":
        errors.append(f"Contract schema_version '{contract.get('schema_version')}' != '4.0.0'.")
    if contract.get("contract_type") != "kalyeah_asset_contract":
        errors.append(f"Contract contract_type '{contract.get('contract_type')}' != 'kalyeah_asset_contract'.")
    cat = contract.get("asset_category")
    if cat not in ("hero", "weapon", "arena", "construct"):
        errors.append(f"Invalid asset_category '{cat}'.")

    asset_id = contract.get("asset_id", "")
    if not re.match(r"^[A-Z]{2,5}_[A-Za-z0-9]+(?:_[A-Za-z0-9]+)*$", asset_id):
        errors.append(f"Contract asset_id '{asset_id}' fails VAL-01 naming regex.")

    # 2. Grill & Gate 1.5 signoff
    gs = contract.get("grill_signoff", {})
    if gs.get("questions_answered", 0) < 10:
        errors.append("Phase 0 Grill requires >= 10 answered questions before execution.")
    if not gs.get("gate_1_5_ortho_approved", False):
        warnings.append("Gate 1.5 orthographic turnaround is not marked approved in contract.")

    # 3. Hero-specific locked v4.0 truth constants
    if cat == "hero":
        hs = contract.get("hero_spec", {})
        arch = hs.get("archetype")
        if arch not in CANONICAL_ARCHETYPES:
            errors.append(f"Unknown hero archetype '{arch}' (expected base_kid/base_agile/base_heavy).")
        else:
            info = CANONICAL_ARCHETYPES[arch]
            h_m = hs.get("anthropometry", {}).get("target_height_m", 0.0)
            lo, hi = info["range"]
            if not (lo <= h_m <= hi):
                errors.append(f"Hero target_height_m={h_m} outside {arch} canonical range [{lo}, {hi}].")
            if hs.get("archetype_template_blend") != info["template"]:
                errors.append(f"Contract template '{hs.get('archetype_template_blend')}' != canonical '{info['template']}'.")

        sk = hs.get("skeleton", {})
        if sk.get("runtime_rig_type") != "Generic":
            errors.append("Hero runtime_rig_type MUST be 'Generic'.")
        db = sk.get("deform_bone_count", 0)
        if not (55 <= db <= 75):
            errors.append(f"Hero deform_bone_count={db} outside locked v4.0 range [55, 75].")
        sp = sk.get("dynamic_spring_count", 0)
        if sp > 12:
            errors.append(f"Hero dynamic_spring_count={sp} exceeds LOD0 cap 12.")

        buds = contract.get("budgets", {})
        if buds.get("max_materials_gameplay", 99) > 2:
            errors.append(f"max_materials_gameplay={buds.get('max_materials_gameplay')} exceeds mobile cap 2.")
        if buds.get("max_skinned_mesh_renderers", 99) > 2:
            errors.append(f"max_skinned_mesh_renderers={buds.get('max_skinned_mesh_renderers')} exceeds mobile cap 2.")
        if buds.get("deform_bones_lod1_max", 99) > 55:
            errors.append("deform_bones_lod1_max exceeds 55.")
        if buds.get("deform_bones_lod2_max", 99) > 32:
            errors.append("deform_bones_lod2_max exceeds 32.")

        # Validate presets inside contract material slots & modular gear
        for ms in contract.get("materials_and_textures", {}).get("material_slots", []):
            for pr in ms.get("valorant_presets", []):
                if valid_presets and pr not in valid_presets:
                    errors.append(f"Unknown VALORANT preset '{pr}' in contract material_slot '{ms.get('material_name')}'.")
        for mg in hs.get("modular_gear", []):
            pr = mg.get("valorant_preset")
            if pr and valid_presets and pr not in valid_presets:
                errors.append(f"Unknown VALORANT preset '{pr}' on modular gear '{mg.get('name')}'.")

    # 4. Cross-check Recipe against Contract
    if recipe:
        if recipe.get("schema_version", recipe.get("version")) != "4.0.0":
            warnings.append(f"Recipe schema_version '{recipe.get('schema_version')}' != '4.0.0'.")
        if cat == "hero":
            c_name = contract.get("asset_name", "")
            r_name = recipe.get("hero_name", "")
            if c_name and r_name and c_name.lower() != r_name.lower():
                errors.append(f"Hero name mismatch: contract '{c_name}' vs recipe '{r_name}'.")
            c_arch = contract.get("hero_spec", {}).get("archetype")
            r_arch = recipe.get("archetype")
            if c_arch and r_arch and c_arch != r_arch:
                errors.append(f"Archetype mismatch: contract '{c_arch}' vs recipe '{r_arch}'.")
            for bz in recipe.get("bake_zones", []):
                for pair in bz.get("bake_pairs", []):
                    for slot_k, pr in pair.get("preset_overrides", {}).items():
                        if valid_presets and pr not in valid_presets:
                            errors.append(f"Unknown VALORANT preset '{pr}' in recipe bake_zones '{bz.get('bake_set_name')}' slot '{slot_k}'.")

    return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}


def _script_path(name):
    return os.path.join(SCRIPT_DIR, name)


def _blender_cmd(blender_exe, blend_file, script_name, extra_args):
    cmd = [blender_exe, "--background"]
    if blend_file:
        cmd.append(blend_file)
    cmd.extend(["--factory-startup", "--python-exit-code", "1", "-P", _script_path(script_name), "--"])
    cmd.extend([str(a) for a in extra_args])
    return cmd


def _missing_inputs(contract, recipe, recipe_path):
    """External files the run needs that a human provides: template, sculpt and ortho references."""
    hs = contract.get("hero_spec", {})
    hp = recipe.get("highpoly_prep", {})
    arch = recipe.get("archetype") or hs.get("archetype", "base_agile")
    wanted = [recipe.get("archetype_template") or hs.get("archetype_template_blend") or CANONICAL_ARCHETYPES[arch]["template"],
              hp.get("raw_source_mesh") or recipe.get("highpoly_bare_body_source", "")]
    wanted += [hp[k] for k in sorted(hp) if k.startswith("ortho_reference_")]
    ws_root = os.path.dirname(os.path.dirname(os.path.dirname(SKILL_DIR)))
    base = os.path.dirname(os.path.abspath(recipe_path))
    missing = []
    for rel in filter(None, wanted):
        cands = [rel] if os.path.isabs(rel) else [os.path.join(ws_root, rel), os.path.join(base, rel)]
        if not any(os.path.exists(c) for c in cands):
            missing.append(rel)
    return missing


def build_execution_plan(contract, recipe, contract_path, recipe_path, work_dir, blender_exe):
    """Construct declarative ordered stage plan + wired JSON/visual checkpoints."""
    hero_name = recipe.get("hero_name") or contract.get("asset_name", "KalyeahHero")
    hs = contract.get("hero_spec", {})
    arch = recipe.get("archetype") or hs.get("archetype", "base_agile")
    template_blend = recipe.get("archetype_template") or hs.get("archetype_template_blend", CANONICAL_ARCHETYPES[arch]["template"])
    target_h = float(recipe.get("target_height_m") or hs.get("anthropometry", {}).get("target_height_m", 1.75))

    work_abs = os.path.abspath(work_dir)
    stage_blends = {
        "prep": os.path.join(work_abs, f"01_{hero_name}_highpoly_prepped.blend"),
        "wrap": os.path.join(work_abs, f"02_{hero_name}_wrapped.blend"),
        "gear": os.path.join(work_abs, f"03_{hero_name}_gear_rigged.blend"),
        "uv": os.path.join(work_abs, f"04_{hero_name}_uv_packed.blend"),
        "hair": os.path.join(work_abs, f"05_{hero_name}_hair_normals.blend"),
        "face": os.path.join(work_abs, f"06_{hero_name}_facial_ready.blend"),
        "rom": os.path.join(work_abs, f"07_{hero_name}_rom_240f.blend"),
        "lod": os.path.join(work_abs, f"08_{hero_name}_lods.blend"),
    }
    qa_dir = os.path.join(work_abs, "qa")
    cp_dir = os.path.join(qa_dir, "checkpoints")
    tex_dir = os.path.join(work_abs, "textures")
    exp_dir = os.path.join(work_abs, "export")

    hp_cfg = recipe.get("highpoly_prep", {})
    raw_src = hp_cfg.get("raw_source_mesh") or recipe.get("highpoly_bare_body_source", "")
    landmarks_json = hp_cfg.get("landmarks_json") or recipe.get("landmarks_json") or os.path.join(work_abs, f"{hero_name}_landmarks.json")
    ref_ortho = (
        hp_cfg.get("ortho_reference_front_png")
        or contract.get("grill_signoff", {}).get("ortho_turnaround_paths", {}).get("front", "")
    )
    wrap_cfg = recipe.get("wrap_settings", {})
    body_obj_name = hs.get("facial_rig", {}).get("target_smr") or f"SK_{hero_name}_Body"

    plan = []

    # Stage 1: Gate 1.5 High-Poly Prep
    arch_short = arch.replace("base_", "") if arch.startswith("base_") else "agile"
    plan.append({
        "stage": "prep_highpoly",
        "script": "kalyeah_prep_highpoly.py",
        "checkpoint": None,
        "output_artifact": stage_blends["prep"],
        "command": _blender_cmd(blender_exe, raw_src, "kalyeah_prep_highpoly.py", [
            "--archetype", arch_short,
            "--target-height", target_h,
            "--output-name", f"HP_{hero_name}_Body",
            "--landmarks-out", landmarks_json,
            "--save", stage_blends["prep"],
        ]),
    })

    # Stage 2: Canonical Archetype RBF Wrap
    wrap_args = [
        "--template", body_obj_name,
        "--target", f"HP_{hero_name}_Body",
        "--landmarks", landmarks_json,
        "--iters", int(wrap_cfg.get("shrinkwrap_iters", 2)),
        "--smooth", float(wrap_cfg.get("taubin_lambda", wrap_cfg.get("smooth_factor", 0.35))),
        "--save", stage_blends["wrap"],
    ]
    excl_groups = wrap_cfg.get("exclusion_vertex_groups", [])
    if excl_groups:
        wrap_args.extend(["--exclude-groups"] + list(excl_groups))
    plan.append({
        "stage": "wrap_template",
        "script": "kalyeah_wrap_template.py",
        "checkpoint": None,
        "output_artifact": stage_blends["wrap"],
        "command": _blender_cmd(blender_exe, template_blend, "kalyeah_wrap_template.py", wrap_args),
    })

    # Wired Checkpoint 1: after_wrap
    cp1_dir = os.path.join(cp_dir, "after_wrap")
    cp1_json = os.path.join(cp1_dir, "checkpoint_after_wrap.json")
    cp1_args = ["--contract", os.path.abspath(contract_path), "--out-dir", cp1_dir, "--out-json", cp1_json]
    if ref_ortho:
        cp1_args.extend(["--ref-ortho", ref_ortho])
    plan.append({
        "stage": "checkpoint_after_wrap",
        "script": "kalyeah_visual_diff_qa.py",
        "checkpoint": "after_wrap",
        "output_artifact": cp1_json,
        "command": _blender_cmd(blender_exe, stage_blends["wrap"], "kalyeah_visual_diff_qa.py", cp1_args),
    })

    # Stage 3a: Modular Gear Rigging (Strip-and-Seal + Role Skinning + Sockets)
    plan.append({
        "stage": "modular_gear_rig",
        "script": "kalyeah_modular_gear_rig.py",
        "checkpoint": None,
        "output_artifact": stage_blends["gear"],
        "command": _blender_cmd(blender_exe, stage_blends["wrap"], "kalyeah_modular_gear_rig.py", [
            "--body", body_obj_name,
            "--recipe", os.path.abspath(recipe_path),
            "--create-sockets",
            "--save", stage_blends["gear"],
        ]),
    })

    # Stage 3b: UV & Texel Density Pack
    body_res = int(recipe.get("baking_and_textures", {}).get("body_res", 2048))
    plan.append({
        "stage": "uv_td_pack",
        "script": "kalyeah_uv_td_pack.py",
        "checkpoint": None,
        "output_artifact": stage_blends["uv"],
        "command": _blender_cmd(blender_exe, stage_blends["gear"], "kalyeah_uv_td_pack.py", [
            "--mode", "hero",
            "--tex-res", body_res,
            "--stack-mirrors",
            "--save", stage_blends["uv"],
        ]),
    })

    # Stage 3c: Hair Dome Normals & V-Rectification
    hair_gear = next((g for g in recipe.get("modular_gear", []) if "hair" in g.get("name", "").lower()), None)
    hair_args = ["--save", stage_blends["hair"]]
    if hair_gear:
        hair_args = ["--object", hair_gear["name"], "--dome-blend", float(hair_gear.get("dome_normal_mix", 0.65))] + hair_args
    plan.append({
        "stage": "hair_normals_uv",
        "script": "kalyeah_hair_normals_uv.py",
        "checkpoint": None,
        "output_artifact": stage_blends["hair"],
        "command": _blender_cmd(blender_exe, stage_blends["uv"], "kalyeah_hair_normals_uv.py", hair_args),
    })

    # Stage 3d: Facial Blendshapes L/R Split & Cornea Clearance QA
    face_json = os.path.join(qa_dir, f"{hero_name}_facial_qa.json")
    plan.append({
        "stage": "facial_blendshapes",
        "script": "kalyeah_facial_blendshapes.py",
        "checkpoint": None,
        "output_artifact": stage_blends["face"],
        "command": _blender_cmd(blender_exe, stage_blends["hair"], "kalyeah_facial_blendshapes.py", [
            "--target", body_obj_name,
            "--split-lr",
            "--check-blink",
            "--fix-cornea-clip",
            "--save", stage_blends["face"],
            "--out-json", face_json,
        ]),
    })

    # Stage 4: Smooth-Cage Cycles Bake & VALORANT _MAESMap Synthesis (per bake_zone)
    bake_zones = recipe.get("bake_zones", [])
    if not bake_zones:
        bake_zones = [{
            "bake_set_name": f"{hero_name}_Body",
            "resolution": recipe.get("baking_and_textures", {}).get("body_res", 2048),
            "cage_settings": {
                "extrusion_m": recipe.get("baking_and_textures", {}).get("extrusion_m", 0.006),
                "max_ray_dist_m": recipe.get("baking_and_textures", {}).get("max_ray_dist_m", 0.015),
            },
            "bake_pairs": [{"low_object": body_obj_name, "high_object": f"HP_{hero_name}_Body", "preset_overrides": {"*": "skin"}}],
        }]

    for z_idx, bz in enumerate(bake_zones):
        zname = bz.get("bake_set_name", f"{hero_name}_Zone{z_idx}")
        pairs_cli = [f"{p['low_object']}:{p['high_object']}" for p in bz.get("bake_pairs", [])]
        merged_overrides = {}
        for p in bz.get("bake_pairs", []):
            for slot_k, pr in p.get("preset_overrides", {}).items():
                key = p["low_object"] if slot_k == "*" else slot_k
                merged_overrides[key] = pr
        cs = bz.get("cage_settings", {})
        b_args = [
            "--pairs", *pairs_cli,
            "--res", int(bz.get("resolution", 2048)),
            "--extrusion", float(cs.get("extrusion_m", 0.006)),
            "--max-ray", float(cs.get("max_ray_dist_m", 0.015)),
            "--out-dir", tex_dir,
            "--prefix", f"T_{zname}",
            "--preset-overrides", json.dumps(merged_overrides),
        ]
        if bz.get("calm_env_mode", False):
            b_args.append("--calm-env")
        plan.append({
            "stage": "bake_and_synth" if z_idx == 0 else f"bake_and_synth_{z_idx}",
            "bake_set": zname,
            "script": "kalyeah_bake_and_synth.py",
            "checkpoint": None,
            "output_artifact": os.path.join(tex_dir, f"T_{zname}_BaseMap.png"),
            "command": _blender_cmd(blender_exe, stage_blends["face"], "kalyeah_bake_and_synth.py", b_args),
        })

    # Wired Checkpoint 2: after_bake_synth
    cp2_dir = os.path.join(cp_dir, "after_bake_synth")
    cp2_json = os.path.join(cp2_dir, "checkpoint_after_bake_synth.json")
    cp2_args = ["--contract", os.path.abspath(contract_path), "--out-dir", cp2_dir, "--out-json", cp2_json]
    if ref_ortho:
        cp2_args.extend(["--ref-ortho", ref_ortho])
    plan.append({
        "stage": "checkpoint_after_bake_synth",
        "script": "kalyeah_visual_diff_qa.py",
        "checkpoint": "after_bake_synth",
        "output_artifact": cp2_json,
        "command": _blender_cmd(blender_exe, stage_blends["face"], "kalyeah_visual_diff_qa.py", cp2_args),
    })

    # Stage 5a: 240-Frame Acrobatic Channelbags ROM Stress
    rom_telem = os.path.join(qa_dir, f"{hero_name}_rom_telemetry.json")
    plan.append({
        "stage": "rom_240f",
        "script": "kalyeah_rom_channelbags.py",
        "checkpoint": None,
        "output_artifact": stage_blends["rom"],
        "command": _blender_cmd(blender_exe, stage_blends["face"], "kalyeah_rom_channelbags.py", [
            "--action", f"Kalyeah_{hero_name}_ROM_240f",
            "--telemetry-out", rom_telem,
            "--save", stage_blends["rom"],
        ]),
    })

    # Stage 5b: Animation QA on ROM Action
    anim_qa_json = os.path.join(qa_dir, f"{hero_name}_rom_anim_qa.json")
    plan.append({
        "stage": "anim_qa_rom",
        "script": "kalyeah_anim_qa.py",
        "checkpoint": None,
        "output_artifact": anim_qa_json,
        "command": _blender_cmd(blender_exe, stage_blends["rom"], "kalyeah_anim_qa.py", [
            "--action", f"Kalyeah_{hero_name}_ROM_240f",
            "--loop",
            "--out-json", anim_qa_json,
        ]),
    })

    # Wired Checkpoint 3: after_240f_rom
    cp3_dir = os.path.join(cp_dir, "after_240f_rom")
    cp3_json = os.path.join(cp3_dir, "checkpoint_after_240f_rom.json")
    cp3_args = ["--contract", os.path.abspath(contract_path), "--out-dir", cp3_dir, "--out-json", cp3_json]
    if ref_ortho:
        cp3_args.extend(["--ref-ortho", ref_ortho])
    plan.append({
        "stage": "checkpoint_after_240f_rom",
        "script": "kalyeah_visual_diff_qa.py",
        "checkpoint": "after_240f_rom",
        "output_artifact": cp3_json,
        "command": _blender_cmd(blender_exe, stage_blends["rom"], "kalyeah_visual_diff_qa.py", cp3_args),
    })

    # Stage 6: Protected LOD1/LOD2 & Mobile Bone-LOD
    buds = contract.get("budgets", {})
    lod_args = ["--save", stage_blends["lod"]]
    if buds.get("lod1_tris_max"):
        lod_args.extend(["--lod1-max-tris", int(buds["lod1_tris_max"])])
    if buds.get("lod2_tris_max"):
        lod_args.extend(["--lod2-max-tris", int(buds["lod2_tris_max"])])
    plan.append({
        "stage": "lod_generate",
        "script": "kalyeah_lod_generator.py",
        "checkpoint": None,
        "output_artifact": stage_blends["lod"],
        "command": _blender_cmd(blender_exe, stage_blends["face"], "kalyeah_lod_generator.py", lod_args),
    })

    # Stage 7: Final Automated Pre-Export QA Gate
    qa_gate_json = os.path.join(qa_dir, f"{hero_name}_qa_gate.json")
    qa_args = [
        "--mode", "hero",
        "--contract", os.path.abspath(contract_path),
        "--out-json", qa_gate_json,
    ]
    if recipe.get("compact_kid_budget") or arch == "base_kid":
        qa_args.extend(["--compact-kid", "true"])
    plan.append({
        "stage": "qa_gate",
        "script": "kalyeah_qa_gate.py",
        "checkpoint": None,
        "output_artifact": qa_gate_json,
        "command": _blender_cmd(blender_exe, stage_blends["lod"], "kalyeah_qa_gate.py", qa_args),
    })

    # Stage 8: 2-SMR Morph-Safe Unity Generic FBX Export & 6-Cam Visual Sheet
    out_fbx = os.path.join(exp_dir, f"SK_{hero_name}.fbx")
    out_sheet = os.path.join(qa_dir, f"{hero_name}_6cam_qa.png")
    plan.append({
        "stage": "export_unity",
        "script": "kalyeah_export_unity.py",
        "checkpoint": None,
        "output_artifact": out_fbx,
        "command": _blender_cmd(blender_exe, stage_blends["lod"], "kalyeah_export_unity.py", [
            "--hero", hero_name,
            "--out-fbx", out_fbx,
            "--sheet", out_sheet,
        ]),
    })

    # Annotate script existence on disk for dry-run verification
    for step in plan:
        sp = _script_path(step["script"])
        step["script_path"] = sp
        step["script_exists"] = os.path.exists(sp)

    return plan


def _extract_json_from_stdout(stdout_text):
    for line in reversed(stdout_text.splitlines()):
        if "@@JSON@@" in line:
            try:
                return json.loads(line.split("@@JSON@@", 1)[1].strip())
            except Exception:
                pass
    # Fallback: parse trailing JSON object
    idx = stdout_text.rfind("{")
    if idx != -1:
        try:
            return json.loads(stdout_text[idx:])
        except Exception:
            pass
    return None


def run(
    contract_path="",
    recipe_path="",
    work_dir="./kalyeah_build",
    dry_run=False,
    plan_out="",
    from_stage="",
    to_stage="",
    continue_on_error=False,
    blender_exe="",
    spec_path=SPEC_PATH,
):
    spec = _load_json(spec_path)
    recipe = _load_json(recipe_path) if (recipe_path and os.path.exists(recipe_path)) else {}

    if not contract_path and recipe.get("contract_json"):
        cand = recipe["contract_json"]
        if not os.path.isabs(cand):
            # Resolve relative to workspace root or recipe directory
            ws_root = os.path.dirname(os.path.dirname(os.path.dirname(SKILL_DIR)))
            c1 = os.path.join(ws_root, cand)
            c2 = os.path.join(os.path.dirname(os.path.abspath(recipe_path)), cand)
            contract_path = c1 if os.path.exists(c1) else c2
        else:
            contract_path = cand

    if not contract_path or not os.path.exists(contract_path):
        return {"ok": False, "error": f"Contract JSON not found: '{contract_path}'."}

    contract = _load_json(contract_path)
    validation = validate_contract_and_recipe(contract, recipe, spec)

    exe = _detect_blender_exe(blender_exe)
    plan = build_execution_plan(
        contract=contract,
        recipe=recipe,
        contract_path=contract_path,
        recipe_path=recipe_path or contract_path,
        work_dir=work_dir,
        blender_exe=exe,
    )

    # Optional stage range slicing (--from-stage / --to-stage)
    stage_names = [s["stage"] for s in plan]
    start_i = stage_names.index(from_stage) if from_stage in stage_names else 0
    end_i = stage_names.index(to_stage) if to_stage in stage_names else len(plan) - 1
    active_plan = plan[start_i : end_i + 1]

    checkpoints_wired = [s["checkpoint"] for s in active_plan if s["checkpoint"]]
    missing_scripts = sorted({s["script"] for s in active_plan if not s["script_exists"]})
    missing_inputs = _missing_inputs(contract, recipe, recipe_path or contract_path)

    summary = {
        "schema_version": "4.0.0",
        "tool": "kalyeah_hero_pipeline",
        "mode": "dry_run" if dry_run else "execute",
        "hero_name": recipe.get("hero_name") or contract.get("asset_name"),
        "asset_id": contract.get("asset_id"),
        "contract_path": os.path.abspath(contract_path),
        "recipe_path": os.path.abspath(recipe_path) if recipe_path else "",
        "blender_exe": exe,
        "work_dir": os.path.abspath(work_dir),
        "validation": validation,
        "checkpoints_wired": checkpoints_wired,
        "missing_scripts": missing_scripts,
        "missing_inputs": missing_inputs,
        "stage_count": len(active_plan),
        "stages": active_plan,
        "ok": bool(validation["valid"]),
        "ready_to_run": bool(validation["valid"]) and not missing_scripts and not missing_inputs,
    }

    if dry_run:
        if plan_out:
            os.makedirs(os.path.dirname(os.path.abspath(plan_out)), exist_ok=True)
            with open(plan_out, "w", encoding="utf-8") as f:
                json.dump(summary, f, indent=2)
            summary["plan_out"] = os.path.abspath(plan_out)
        return summary

    if not validation["valid"]:
        summary["error"] = "Contract/Recipe validation failed; aborting pipeline execution."
        return summary

    if missing_scripts:
        summary["ok"] = False
        summary["error"] = f"Cannot execute: missing required scripts: {missing_scripts}"
        return summary

    if missing_inputs:
        summary["ok"] = False
        summary["error"] = f"Cannot execute: missing input files (hand-made sculpt, ortho refs or template): {missing_inputs}"
        return summary

    os.makedirs(os.path.abspath(work_dir), exist_ok=True)
    exec_results = []
    all_ok = True

    for step in active_plan:
        t0 = time.perf_counter()
        proc = subprocess.run(step["command"], capture_output=True, text=True)
        dt = round(time.perf_counter() - t0, 3)
        parsed = _extract_json_from_stdout(proc.stdout)
        step_ok = proc.returncode == 0
        if parsed is not None:
            if parsed.get("pass") is False or parsed.get("ok") is False:
                step_ok = False
        exec_results.append({
            "stage": step["stage"],
            "checkpoint": step["checkpoint"],
            "returncode": proc.returncode,
            "elapsed_sec": dt,
            "ok": step_ok,
            "output_artifact": step["output_artifact"],
            "parsed_report": parsed,
            "stderr_tail": proc.stderr[-800:] if not step_ok else "",
        })
        if not step_ok:
            all_ok = False
            if not continue_on_error:
                break

    summary["execution_results"] = exec_results
    summary["ok"] = bool(all_ok)

    manifest_path = plan_out or os.path.join(os.path.abspath(work_dir), f"{summary['hero_name']}_pipeline_manifest.json")
    os.makedirs(os.path.dirname(os.path.abspath(manifest_path)), exist_ok=True)
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    summary["manifest_out"] = os.path.abspath(manifest_path)
    return summary


def _parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser(description="Kalyeah v4.0 Declarative Hero Pipeline Orchestrator")
    p.add_argument("--contract", default="", help="Path to Phase 0 <asset>_contract.json")
    p.add_argument("--recipe", default="", help="Path to <hero>_recipe.json")
    p.add_argument("--work-dir", default="./kalyeah_build")
    p.add_argument("--dry-run", action="store_true", help="Validate contract/recipe & output declarative plan without running stages")
    p.add_argument("--plan-out", default="", help="Output JSON path for dry-run plan or execution manifest")
    p.add_argument("--from-stage", default="", help="Start execution from named stage")
    p.add_argument("--to-stage", default="", help="Stop execution after named stage")
    p.add_argument("--continue-on-error", action="store_true")
    p.add_argument("--blender-exe", default="")
    p.add_argument("--spec", default=SPEC_PATH)
    return p.parse_args(argv)


if __name__ == "__main__":
    args = _parse_cli()
    res = run(
        contract_path=args.contract,
        recipe_path=args.recipe,
        work_dir=args.work_dir,
        dry_run=args.dry_run,
        plan_out=args.plan_out,
        from_stage=args.from_stage,
        to_stage=args.to_stage,
        continue_on_error=args.continue_on_error,
        blender_exe=args.blender_exe,
        spec_path=args.spec,
    )
    print(json.dumps(res, indent=2))
    if not res.get("ok", False):
        sys.exit(1)
