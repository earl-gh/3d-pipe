# `kalyeah-3d-pipeline` (`v4.0.0`) — Operator Manual & Skill Guide

> Executable AI + Technical-Art skill for **Kalyeah** (*VALORANT* stylized PBR × *Marvel Rivals* 3P acrobatic gameplay) targeting **Blender 5.2.2 LTS → Unity URP Flagship Mobile**.

For AI agent progressive-disclosure rules, always start at [`SKILL.md`](./SKILL.md). This README is the human & CI operator guide covering architecture, schemas, CLI recipes, Blender 5.2 guardrails, and QA gates.

---

## Skill Package Layout

```text
.agents/skills/kalyeah-3d-pipeline/
├── SKILL.md                               # Agent execution spine, 4 gates & progressive-disclosure router
├── README.md                              # Operator guide & copy-paste CLI cookbook (this file)
├── resources/
│   ├── kalyeah_spec.json                  # Canonical v4.0.0 machine-readable specification (32 blocks)
│   └── schemas/
│       ├── asset_contract.schema.json     # Draft 2020-12 schema for Phase 0 <asset>_contract.json
│       ├── archetype_template.schema.json # Canonical base_kid/agile/heavy template validation schema
│       └── bake_zones.schema.json         # Smooth-cage bake pairs, presets & _MAESMap schema
├── scripts/                               # 21 Blender 5.2.2 LTS Python scripts (zero pip deps)
├── references/                            # 17 technical-art, rigging, anim, shader, lighting & CI specs
└── examples/
    ├── hero_contract_example.json         # Phase 0 frozen contract example (Karding, base_kid)
    ├── hero_recipe_example.json           # Declarative 16-stage hero build recipe
    ├── weapon_recipe_example.json         # Hard-surface 3P weapon + mechanical rig recipe
    ├── anim_manifest_example.json         # Batch Mixamo/Cascadeur retarget + AE_* event manifest
    ├── arena_vista_recipe_example.json    # Ring-2 skyline & Ring-3 horizon vista recipe
    └── vfx_foliage_breakable_recipes.json # Ability VFX meshes, foliage wind & breakables recipes
```

Canonical archetype `.blend` templates live at the workspace root in `assets/templates/`:
- `assets/templates/kalyeah_base_kid.blend` (`1.50 m`, `12,780` tris, `66` deform bones, `16` morphs)
- `assets/templates/kalyeah_base_agile.blend` (`1.75 m`, `15,920` tris, `66` deform bones, `16` morphs)
- `assets/templates/kalyeah_base_heavy.blend` (`2.02 m`, `15,920` tris, `66` deform bones, `16` morphs)

---

## Mandatory 4-Gate Production Spine

```mermaid
flowchart LR
    P0["Phase 0 Grill<br/>Banks A-D<br/>Freeze Contract"] --> G15["Gate 1.5<br/>4-View 35deg Ortho<br/>Prep High-Poly"]
    G15 --> P1["Phase 1<br/>21-Script Execution<br/>3 QA Checkpoints"]
    P1 --> P2["Phase 2<br/>QA Gate + Visual-Diff<br/>Headless Unity CI"]
```

1. **Phase 0 — Principal Tech-Art Grill:** Run a 5-line Visual Forensics Audit on the concept, ask 10–20 surgical questions from Banks A–D ([`references/grill_interview_protocol.md`](./references/grill_interview_protocol.md)), and freeze `<asset>_contract.json` against [`resources/schemas/asset_contract.schema.json`](./resources/schemas/asset_contract.schema.json).
2. **Gate 1.5 — Concept-to-Ortho Accuracy Bridge:** De-distort splash art into a neutral `35°` A-pose 4-view orthographic turnaround ([`references/concept_to_3d_accuracy_bridge.md`](./references/concept_to_3d_accuracy_bridge.md)), then sculpt the high-poly by hand from the canonical template (no image-to-3D) and normalize imported sculpts via `scripts/kalyeah_prep_highpoly.py`.
3. **Phase 1 — Declarative Execution:** Run `scripts/kalyeah_hero_pipeline.py` (or individual track scripts) with automatic checkpoints at `after_wrap`, `after_bake_synth`, and `after_240f_rom`.
4. **Phase 2 — Closed-Loop QA & Unity CI:** Pass `kalyeah_qa_gate.py`, `kalyeah_visual_diff_qa.py` (`IoU >= 0.88`, `420 px` blur, Rec.709 value slope, CVD Ally-vs-Enemy contrast), `kalyeah_anim_qa.py`, and headless Unity `KalyeahCIValidator.cs`.

---

## Prerequisites & Blender 5.2.2 LTS Guardrails

- **Blender:** `5.2.2 LTS` (`C:\Program Files\Blender Foundation\Blender 5.2\blender.exe`) invoked with `--background --factory-startup --python-exit-code 1`.
- **Dependencies:** **Zero external `pip` installs.** Every script uses only `bpy`, `bmesh`, `mathutils`, standard library, and Blender's built-in `numpy`.
- **Blender 5.2 API Rules Baked Into All 21 Scripts:**
  - **Slotted Action Channelbags:** Animation scripts exclusively write/read `action.layers[0].strips[0].channelbag(slot)` (never removed `action.fcurves`).
  - **Metallic-Safe Cycles Baking:** `kalyeah_bake_and_synth.py` temporarily routes Base Color through per-slot Emission shaders so `Metallic = 1.0` metals bake bright sRGB albedo (never black) without mutating source high-poly materials.
  - **Custom Split Normal Preservation:** `kalyeah_lod_generator.py`, `kalyeah_env_qa_and_export.py`, and `kalyeah_export_unity.py` preserve custom/FWN/dome normals across decimation and morph-safe triangulation via `TRIANGULATE(keep_custom_normals=True)` + `DATA_TRANSFER(CUSTOM_NORMAL)` and loop-cached custom normal restoration.
  - **Blender → Unity Axis & Right-Shoulder Convention:** Characters face `-Y` with `+Z` up, placing character **RIGHT** at **`-X`**. Skeletal FBX exports set `bake_space_transform = False` while Unity `KalyeahAssetPostprocessor.cs` sets `ModelImporter.bakeAxisConversion = true`.

---

## Copy-Paste CLI Cookbook

Set helper paths in PowerShell from the workspace root:
```powershell
$B = "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
$S = ".agents\skills\kalyeah-3d-pipeline\scripts"
$E = ".agents\skills\kalyeah-3d-pipeline\examples"
```

### Rebuild Canonical Archetype Templates
```powershell
& $B -b --factory-startup --python-exit-code 1 -P "$S\kalyeah_template_rig_builder.py" -- `
  --archetypes kid agile heavy --out-dir "assets\templates"
```

### Hero End-to-End Orchestrator (Dry-Run & Execution)
```powershell
# Inspect full 16-stage execution plan without mutating files
& $B -b --factory-startup --python-exit-code 1 -P "$S\kalyeah_hero_pipeline.py" -- `
  --contract "$E\hero_contract_example.json" --recipe "$E\hero_recipe_example.json" `
  --work-dir ".\build\karding" --dry-run --plan-out ".\build\karding\plan.json"
```

### Individual Hero & Lookdev Stages
```powershell
# Hand-made high-poly sculpt intake & landmark generation
& $B -b highpoly.blend --factory-startup --python-exit-code 1 -P "$S\kalyeah_prep_highpoly.py" -- `
  --archetype kid --save "01_prepped.blend" --landmarks-out "01_landmarks.json"

# Smooth-cage bake & VALORANT _MAESMap synthesis (2K)
& $B -b bake_scene.blend --factory-startup --python-exit-code 1 -P "$S\kalyeah_bake_and_synth.py" -- `
  --pairs "SM_Hero_Body:HP_Body" --res 2048 --samples 16 --out-dir "textures" --prefix "T_Karding_Body"

# 240-frame acrobatic ROM & BVH cloth poke-through audit
& $B -b rigged.blend --factory-startup --python-exit-code 1 -P "$S\kalyeah_rom_channelbags.py" -- `
  --save "rom_240f.blend" --telemetry-out "qa\rom_telemetry.json"

# LOD1/LOD2 generation + QA Gate + 2-SMR Unity FBX + 6-Cam Truth Sheet
& $B -b rigged.blend --factory-startup --python-exit-code 1 -P "$S\kalyeah_lod_generator.py" -- --save "hero_lods.blend"
& $B -b hero_lods.blend --factory-startup --python-exit-code 1 -P "$S\kalyeah_qa_gate.py" -- `
  --mode hero --contract "$E\hero_contract_example.json" --out-json "qa\qa_gate.json"
& $B -b hero_lods.blend --factory-startup --python-exit-code 1 -P "$S\kalyeah_export_unity.py" -- `
  --hero Karding --out-fbx "export\SK_Karding_LOD0.fbx" --sheet "qa\Karding_6cam.png"
```

### Closed-Loop Visual-Diff & CVD Gate
```powershell
& $B -b hero_lods.blend --factory-startup --python-exit-code 1 -P "$S\kalyeah_visual_diff_qa.py" -- `
  --contract "$E\hero_contract_example.json" --ref-ortho "refs\karding_front.png" `
  --out-dir "qa\vdiff" --out-json "qa\vdiff\report.json"
```

### Batch Animation Retargeting & Clip QA
```powershell
& $B -b hero_rig.blend --factory-startup --python-exit-code 1 -P "$S\kalyeah_anim_retarget.py" -- `
  --manifest "$E\anim_manifest_example.json" --events-out "export\anim_events.json"

& $B -b hero_clip.blend --factory-startup --python-exit-code 1 -P "$S\kalyeah_anim_qa.py" -- `
  --events-json "export\anim_events.json" --out-json "qa\anim_qa.json"
```

### Weapons, Foliage, Terrain, Breakables, Modular Arenas & Vistas
```powershell
# Weapon FWN + mechanical skeleton + procedural melee smear/shockwave/beam
& $B -b weapon.blend --factory-startup --python-exit-code 1 -P "$S\kalyeah_hardsurface_weapon_prep.py" -- `
  --save "weapon_ready.blend" --build-vfx

# Foliage card alpha audit, canopy dome normals & wind VC bake
& $B -b tree.blend --factory-startup --python-exit-code 1 -P "$S\kalyeah_foliage_prep.py" -- --save "tree_ready.blend"

# Arena modular kit QA, UV1 Lightmap, doorway-safe UBX/UCX & FBX export
& $B -b arena.blend --factory-startup --python-exit-code 1 -P "$S\kalyeah_env_qa_and_export.py" -- --out-dir "export\arena"

# Distant Ring-2/Ring-3 Vista generator (<= 16 draw calls)
& $B -b --factory-startup --python-exit-code 1 -P "$S\kalyeah_vista_builder.py" -- `
  --recipe "$E\arena_vista_recipe_example.json" --save "arena_vista.blend"
```

---

## Complete 21-Script Index

| Track | Scripts |
| :--- | :--- |
| **A. Hero, Lookdev & Weapons (1–9)** | `kalyeah_template_rig_builder.py` · `kalyeah_prep_highpoly.py` · `kalyeah_wrap_template.py` · `kalyeah_modular_gear_rig.py` · `kalyeah_uv_td_pack.py` · `kalyeah_hair_normals_uv.py` · `kalyeah_facial_blendshapes.py` · `kalyeah_bake_and_synth.py` · `kalyeah_hardsurface_weapon_prep.py` |
| **B. Anim, LODs, QA & Orchestrator (10–16, 21)** | `kalyeah_anim_retarget.py` · `kalyeah_rom_channelbags.py` · `kalyeah_anim_qa.py` · `kalyeah_lod_generator.py` · `kalyeah_qa_gate.py` · `kalyeah_visual_diff_qa.py` · `kalyeah_export_unity.py` · `kalyeah_hero_pipeline.py` |
| **C. Arenas, Foliage, Breakables & Vistas (17–20)** | `kalyeah_env_qa_and_export.py` · `kalyeah_vista_builder.py` · `kalyeah_foliage_prep.py` · `kalyeah_env_terrain_breakable.py` |

---

## Complete 17-Reference Knowledge Base (`references/`)

| # | File | Scope |
| :-: | :--- | :--- |
| 01 | [`grill_interview_protocol.md`](./references/grill_interview_protocol.md) | Phase 0 Tech-Art Grill Banks A–D (Heroes, Weapons, Arenas, Constructs) & contract lock |
| 02 | [`concept_to_3d_accuracy_bridge.md`](./references/concept_to_3d_accuracy_bridge.md) | Gate 1.5 4-view `35°` A-pose orthos, de-distortion, hand-sculpt intake (no image-to-3D) & IoU lock |
| 03 | [`hero_archetypes_and_hitboxes.md`](./references/hero_archetypes_and_hitboxes.md) | `base_kid/agile/heavy` (`1.50/1.75/2.02 m`), Crit/Body capsules, 62-bone hierarchy & landmarks |
| 04 | [`valorant_texture_art_direction.md`](./references/valorant_texture_art_direction.md) | 7 *VALORANT* texture laws, Asaro planes, hue-shifted shadows, 17-material atlas & 20 presets |
| 05 | [`facial_and_eye_pipeline.md`](./references/facial_and_eye_pipeline.md) | 16 L/R + viseme morphs, cornea-safe progressive blinks, opaque gameplay vs. Lobby eyes & C# driver |
| 06 | [`hair_and_secondary_dynamics.md`](./references/hair_and_secondary_dynamics.md) | Ribbon vs. card TBDR matrix, dome normals, `Magica Cloth 2` colliders, hitstop freeze & Burst fallback |
| 07 | [`modular_skins_and_cosmetics.md`](./references/modular_skins_and_cosmetics.md) | Neck/Wrist/Waist/Ankle cut-seam rings, Strip-and-Seal, SMR bone rebinding & 10 KB RGBA Chroma-Tint |
| 08 | [`unity_generic_animation_runtime.md`](./references/unity_generic_animation_runtime.md) | Generic `Animation Rigging` IK, Mesh-Space Aim Offset, Motion Warping, interrupt-safe teardown & Ragdoll |
| 09 | [`weapons_and_animation_pipeline.md`](./references/weapons_and_animation_pipeline.md) | `weapon_skeleton_contract` (`socket_muzzle`), off-hand IK, `>=3 m` parallax, Bayer dither & `AE_*` sidecar |
| 10 | [`non_humanoid_constructs_pipeline.md`](./references/non_humanoid_constructs_pipeline.md) | 3 construct tiers (`1.5k–26k`), single-axis mechanical & quadruped rigs, `--mode construct` QA |
| 11 | [`environment_and_vista_pipeline.md`](./references/environment_and_vista_pipeline.md) | `4 m` grid, `>=4.5 m` ceilings, `<=16` vista draws, `128 px` Trim V-bands, Metrics Gym, decals & breakables |
| 12 | [`lighting_and_urp_render_pipeline.md`](./references/lighting_and_urp_render_pipeline.md) | `URP_Low/Mid/Flagship/Lobby` lock, GPU Lightmapper, Box Probes, `0–20 m` aerial probes, Lookdev & Portrait Baker |
| 13 | [`unity_urp_integration.md`](./references/unity_urp_integration.md) | `KalyeahAssetPostprocessor.cs`, 8 core SRP-Batcher URP shaders, Umbra/Physics/NavMesh, URO, 6v6 Memory & PSO |
| 14 | [`combat_gameplay_shaders_urp.md`](./references/combat_gameplay_shaders_urp.md) | Quarter-res CVD outlines & X-Ray (`RenderGraph` + 2022 LTS), Hit-Flash, Cloak, Dissolve & RSUV/pool transport |
| 15 | [`vfx_ability_mesh_pipeline.md`](./references/vfx_ability_mesh_pipeline.md) | 3D ability meshes, polar AoE telegraphs, VC/UV2 flow, flipbooks, `Kalyeah_VFX_Uber_URP` & pooled ballistics |
| 16 | [`studio_ops_vcs_ci_handoff.md`](./references/studio_ops_vcs_ci_handoff.md) | `Assets/Art/...` tree, `VAL-01` regex, Prefab Variants, Addressables PAD/ODR, `KalyeahCIValidator.cs` & Profiling SOP |
| 17 | [`studio_bible_routing.md`](./references/studio_bible_routing.md) | Cross-map between all 17 skill references, the `v4.0` Playbook & the 9-Volume AAA Research Bible |

---

## Locked `v4.0` Quick-Reference Invariants

- **Hero Geometry:** `<= 2` SMRs (`Body` + `GearHair`), `<= 2` opaque gameplay materials, `55–75` LOD0 deform bones (`62` canonical, LOD1 `<= 55`, LOD2 `<= 32`), `<= 12` LOD0 springs (`<= 6` LOD1, `0` LOD2).
- **Textures & Memory:** OpenGL `+Y` normal, linear `_MAESMap` (`R=AO, G=Smoothness, B=Metallic, A=Emissive`), Flagship `ASTC 4×4/5×5` (`1,650 MiB` 6v6), SD `ASTC 6×6` (`950 MiB` 6v6), Lobby `2K ASTC 4×4` released on match load.
- **Arenas & Vistas:** `>= 4.5 m` min ceiling (`4.5–6.0 m` interiors), `<= 16` Ring 2+3 vista draw calls (`6–12` R2 + `2–4` R3), exact `128 px` Trim-Sheet V-bands (`0.0000–0.5000–0.6875–0.8750–1.0000`), calm `[45, 165]` sRGB albedo.
- **Zero-Regression QA Thresholds:** Silhouette IoU `>= 0.88`, Contour Chamfer `<= 2.5% H`, Hausdorff `<= 6.5% H`, Aim-Lane Reticle Intrusion `<= 5.0%`, Pairwise Zone Grayscale Delta `>= 15%`, CVD Ally-vs-Enemy DeltaE `>= 25.0`.

---

## Skill Family

`SKILL.md` in this folder is the router. It picks one of 13 callable area skills in the sibling folders `../kalyeah-<area>/`, and gives the order of work per asset type. Area skills hold the steps, commands and gates for one area. They read the shared spec, schemas, scripts and references from this folder. Kalyeah uses no image-to-3D generation.

## Maintaining the Skill

- `SKILL.md` loads on every use, so it holds only the order of work, the routing table and the hard rules. Its byte budget is enforced.
- Every number lives in `resources/kalyeah_spec.json`. Prose points at the spec key instead of copying the value.
- Full invariant text: [`references/engineering_invariants.md`](./references/engineering_invariants.md). Full script descriptions: [`references/script_catalog.md`](./references/script_catalog.md).
- Run `python3 tools/lint_skill.py` from the repo root before committing. CI runs it plus the orchestrator dry run on every push.
- Behavior tasks for before/after comparisons: [`evals/kalyeah-3d-pipeline/tasks.json`](../../../evals/kalyeah-3d-pipeline/tasks.json).
