---
name: kalyeah-3d-pipeline
description: >-
  Kalyeah's 3D asset pipeline: Blender 5.2.2 LTS to Unity URP flagship mobile,
  VALORANT-style stylized PBR, third-person hero shooter. Use when building,
  fixing, rigging, texturing, QA-ing or exporting a Kalyeah hero, weapon,
  gadget, construct (drone, turret, mech, pet), arena kit, foliage, breakable,
  VFX mesh or vista; when turning concept art or an image-to-3D mesh into a
  game asset; or when asked for a Kalyeah budget, contract or spec value.
  Not for general Unity gameplay code or non-Kalyeah projects.
---

# Kalyeah 3D Pipeline (v4.1)

Turn a reference or request into a Unity-ready asset that passes every gate in this file. `resources/kalyeah_spec.json` holds every number; this file holds the order of work and where to look.

## Pick the path

- **Value lookup** ("what is the LOD1 bone cap?"): answer from `resources/kalyeah_spec.json`. No gates.
- **Utility run** (QA, export, one script): run the script. Skip Phase 0.
- **Frozen contract supplied**: validate it against `resources/schemas/asset_contract.schema.json`, then start at Gate 1.5.
- **New asset**: run every gate below, in order.

## Gates

Each gate has a type. Pre-flight blocks entry. Revision loops with a cap. Escalation asks the user. Abort stops and keeps state.

1. **Phase 0, contract (pre-flight).** Load `references/grill_interview_protocol.md`. Open each reference image first and write a 5-line audit: what is visible, what is hidden or ambiguous. Then ask only questions the image cannot answer and that change geometry, topology, UV, bones, shaders, physics or LOD. Each question carries a `(Recommended)` default, so the user can reply "all defaults except #3". Pick the bank by asset type: A heroes, B weapons and gadgets, C arenas and vistas, D constructs. Write the answers to `<asset_dir>/<asset>_contract.json` and validate it. No mesh work, Blender modeling code or image-to-3D run before this gate passes.
2. **Gate 1.5, ortho turnaround (pre-flight).** Load `references/concept_to_3d_accuracy_bridge.md`. Convert 3/4 splash art into a 4-view 35° A-pose ortho turnaround. For an image-to-3D mesh, run `scripts/kalyeah_prep_highpoly.py` first. The user signs off the proportions.
3. **Phase 1, build.** Drive `scripts/kalyeah_hero_pipeline.py` from the contract plus a recipe (`examples/`). Run `--dry-run` first; it needs no Blender. Checkpoints: `after_wrap`, `after_bake_synth`, `after_240f_rom`.
4. **Phase 2, QA (revision, cap 3).** `scripts/kalyeah_qa_gate.py --contract <asset>_contract.json` must return `"pass": true`. `scripts/kalyeah_visual_diff_qa.py` must pass `visual_qa_6cam.visual_diff_thresholds`. Open the 6-camera truth sheet and the diff PNG and look at them. Fix the root cause, then rerun. After 3 failed rounds, or when a round does not reduce the failure count, escalate: show the user the failing metric and the diff PNG.
5. **Unity CI (pre-flight for merge).** `KalyeahAssetPostprocessor.cs` import and headless `KalyeahCIValidator.cs` pass (`references/studio_ops_vcs_ci_handoff.md`).

**Abort** when Blender, Unity or an input file is missing. Say what is missing and mark the gates that need it `not run`.

## Never

- Loosen a threshold, budget or schema to make a gate pass. A gate that fails reports the failure.
- Overwrite `assets/templates/*.blend` by hand. Regenerate them with `scripts/kalyeah_template_rig_builder.py`, or confirm with the user first.
- Use an API in `kalyeah_spec.json` `dcc.forbidden_apis`. For example, use Action channelbags, never `action.fcurves`.
- Use `MaterialPropertyBlock`, `clip()` on living-hero shaders or URP DBuffer decals. They break the SRP Batcher or TBDR budget.
- Claim a gate passed that you did not run.

## Invariants (values in the spec)

- **Archetypes:** `base_kid`, `base_agile`, `base_heavy` templates. Heights, hurtboxes, overhang caps: `archetypes`.
- **Hero export:** at most 2 SkinnedMeshRenderers (`SK_Hero_Body`, `SK_Hero_GearHair`) and 2 gameplay materials. Facial BlendShapes live only on Body. Bone, spring and morph caps per LOD: `hero_budgets`, `lod_generation`.
- **Rig:** Unity Generic runtime rig, 35° A-pose bind, child twist bones. `socket_muzzle` belongs on the weapon. See `skeleton_contract`, `weapon_skeleton_contract`.
- **Textures:** `_MAESMap` packing, OpenGL +Y normals, ASTC tiers: `textures_and_pbr`, `urp_quality_tiers`.
- **Arenas:** 4 m grid, ceilings, vista draw-call cap, 128 px trim V-bands: `level_metrics`, `trim_sheet_v_bands_2048`.
- **FBX:** `fbx_export_unity_skeletal`. Armatures export with `bake_space_transform = False`; static props with `True`.

Full rule text: `references/engineering_invariants.md`.

## Where to look

Load only the file the task needs.

| Task | Load |
| :--- | :--- |
| Any coding or export | `resources/kalyeah_spec.json` |
| Contract fields | `resources/schemas/asset_contract.schema.json` (+ `archetype_template`, `bake_zones`) |
| Phase 0 questions | `references/grill_interview_protocol.md` |
| Concept to ortho, image-to-3D salvage | `references/concept_to_3d_accuracy_bridge.md` |
| Proportions, hitboxes, 62-bone skeleton | `references/hero_archetypes_and_hitboxes.md` |
| Texturing, lookdev, material presets | `references/valorant_texture_art_direction.md` |
| Faces, eyes, blinks, visemes | `references/facial_and_eye_pipeline.md` |
| Hair, capes, cloth sim | `references/hair_and_secondary_dynamics.md` |
| Skins, chromas, cut-seam rings | `references/modular_skins_and_cosmetics.md` |
| Unity runtime IK, aim offset, hitbox teardown | `references/unity_generic_animation_runtime.md` |
| Weapons, gadgets, movesets, anim events | `references/weapons_and_animation_pipeline.md` |
| Drones, turrets, mechs, pets | `references/non_humanoid_constructs_pipeline.md` |
| Arenas, kits, foliage, breakables, vistas | `references/environment_and_vista_pipeline.md` |
| URP tiers, lightmaps, probes, lobby lighting | `references/lighting_and_urp_render_pipeline.md` |
| Importer, core shaders, memory, PSO warmup | `references/unity_urp_integration.md` |
| Combat states, CVD outlines, dissolve | `references/combat_gameplay_shaders_urp.md` |
| Ability VFX meshes, particles, overdraw | `references/vfx_ability_mesh_pipeline.md` |
| Folder tree, naming, CI, Addressables, handoff | `references/studio_ops_vcs_ci_handoff.md` |
| Edge cases across the AAA research bible | `references/studio_bible_routing.md` |
| Full invariant text | `references/engineering_invariants.md` |
| Choosing between scripts | `references/script_catalog.md` |
| Example contract and recipes | `examples/` |

## Scripts

All need Blender 5.2.2 LTS except where noted. Each module docstring has its `Usage`. Run headless:

```sh
blender -b in.blend --factory-startup --python-exit-code 1 -P scripts/<script>.py -- <args>
```

| Script | Does |
| :--- | :--- |
| `kalyeah_template_rig_builder.py` | Builds the three archetype template `.blend` files |
| `kalyeah_prep_highpoly.py` | Gate 1.5: orients, grounds, welds and rescales an image-to-3D mesh; emits landmarks |
| `kalyeah_wrap_template.py` | Landmark RBF wrap of a template onto the sculpt, with rig, sockets and shape keys |
| `kalyeah_modular_gear_rig.py` | Strip-and-seal hidden faces; role-based gear skinning; VFX sockets |
| `kalyeah_uv_td_pack.py` | Seam sync, zone texel density, mirror stacking, trim V-band projection |
| `kalyeah_hair_normals_uv.py` | Hair dome normals, ribbon UVs, root-to-tip vertex color |
| `kalyeah_facial_blendshapes.py` | Facial morph transfer, L/R split, blink clearance check |
| `kalyeah_bake_and_synth.py` | Cage bakes and `_MAESMap` synthesis |
| `kalyeah_hardsurface_weapon_prep.py` | Weapon bevel/FWN, bake layout, weapon skeleton, VFX meshes |
| `kalyeah_anim_retarget.py` | Mixamo/Cascadeur retarget to the Kalyeah rig; `AE_*` event sidecar |
| `kalyeah_rom_channelbags.py` | 240-frame ROM stress test with poke-through telemetry |
| `kalyeah_anim_qa.py` | Clip QA: gimbal spikes, loop seams, scale keys, root drift |
| `kalyeah_lod_generator.py` | LOD1/LOD2 with preserved normals and bone/spring caps |
| `kalyeah_qa_gate.py` | Spec and contract QA; `--mode hero\|weapon\|prop\|construct` |
| `kalyeah_visual_diff_qa.py` | Silhouette, contour, aim-lane, mobile legibility and CVD QA |
| `kalyeah_export_unity.py` | 2-SMR merge, FBX export, round-trip check, 6-camera sheet |
| `kalyeah_hero_pipeline.py` | Orchestrator; `--dry-run` runs in plain Python 3 |
| `kalyeah_env_qa_and_export.py` | Arena kit QA, colliders, lightmap UVs, static LODs, export |
| `kalyeah_vista_builder.py` | Ring 2 and Ring 3 vista shells |
| `kalyeah_foliage_prep.py` | Leaf-card alpha audit, canopy normals, wind vertex colors |
| `kalyeah_env_terrain_breakable.py` | Terrain and shore vertex colors, pre-fractured breakables, VFX QA |

## Done means

Report each gate as `pass`, `fail` or `not run`, with the command and its key output:

1. Contract validates and Gate 1.5 was signed off.
2. QA gate `"pass": true`, `error_count == 0`. FBX round-trip shows armature scale `[1,1,1]`, no stray leaf bones, custom normals kept, at most 2 SMRs.
3. Visual-diff passes, and you opened the truth sheet and diff PNG.
4. Unity CI green.

End with one or two lines: what you did not check, and any risk the user must know.

## Maintaining this skill

Run `python3 tools/lint_skill.py` from the repo root after any edit. It checks links, routing, script docstrings, forbidden APIs, schemas and numbers copied from the spec. Put a new number in the spec, not in prose. Behavior tasks live in `evals/kalyeah-3d-pipeline/tasks.json`.
