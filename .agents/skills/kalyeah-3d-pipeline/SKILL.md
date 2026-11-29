---
name: kalyeah-3d-pipeline
description: >-
  End-to-end 100%-accuracy AI-executable 3D production pipeline (v4.0.0) for
  Kalyeah (VALORANT art direction x Marvel Rivals 3P acrobatic gameplay)
  targeting Unity URP Flagship Mobile using Blender 5.2.2 LTS. Enforces Phase 0
  Principal Tech-Art Grill (Banks A-D + asset_contract.schema.json), Gate 1.5
  Concept-to-Ortho Accuracy Bridge, canonical base_kid/agile/heavy templates,
  21 Blender 5.2 automation scripts, 11 Unity URP shaders, Closed-Loop
  Visual-Diff QA, and Headless Unity CI validation.
---

# Kalyeah 3D Asset Pipeline v4.0 (Zero-Assumption 100%-Accuracy Studio Runbook)

This skill enforces a **four-gate zero-guesswork architecture (`v4.0.0`)** for building **Wild Rift / VALORANT Mobile / Zenless Zone Zero** quality 3D assets (Heroes, Weapons, Gadgets, Non-Humanoid Constructs, Modular Arenas, Mobile Terrain, Foliage, Breakables, 3D VFX & Distant Vistas) for **Kalyeah** in **Blender 5.2.2 LTS → Unity URP Flagship Mobile**.

---

## MANDATORY EXECUTION SPINE: PHASE 0 → GATE 1.5 → PHASE 1 → PHASE 2

### Phase 0 — Principal Tech-Art Grill (HARD STOP GATE!)

Whenever the user provides a reference image, concept art, or request to build a 3D asset (hero, weapon, construct, prop, modular kit, or arena vista), **DO NOT** run `generate_3d`, write Blender modeling code, or touch any mesh until you complete Phase 0:

1. **Inspect the Reference First (`read_file`):** Write a concise 5-line **Visual Reference Forensics Audit** naming what IS clearly visible vs. what is hidden/ambiguous (unseen 3P back, right-shoulder aim-lane blockers, fused-gear overlap traps, rigid vs. soft finishes, hitbox overhang risks, team-ID/CVD conflicts).
2. **Grill the User With 10–20 Surgical Questions:** Load [`references/grill_interview_protocol.md`](./references/grill_interview_protocol.md) and select **10–20 non-basic technical questions** from the matching bank:
   - **Bank A — Hero Characters:** 14–20 questions (archetype/hitbox overhang, facial visemes, cloth colliders, skin-swap cut seams, combat shader states, audio surface tags, CVD team-ID).
   - **Bank B — 3P Weapons & Gadgets:** 10–14 questions (mechanical sub-rig, off-hand IK grip, camera parallax, audio/impact tags).
   - **Bank C — Modular Arenas, Breakables & Vistas:** 12–16 questions (traversal metrics, trim bands, multi-state breakables, TOD/fog, audio surface tags).
   - **Bank D — Non-Humanoid Constructs (Drones, Turrets, Mechs, Pets, Deployables):** 10–14 questions (budget tier, single-axis mechanical or quadruped rig, `--mode construct` gates).
   - Every question MUST control an actual geometry, topology, UV, `_MAESMap`, bone, physics, shader, or LOD decision, and include a crisp **`(Recommended)` Kalyeah default**.
3. **Freeze `<asset>_contract.json`:** Record every locked decision into `<asset_dir>/<asset>_contract.json`, validated against [`resources/schemas/asset_contract.schema.json`](./resources/schemas/asset_contract.schema.json) and merged with [`resources/kalyeah_spec.json`](./resources/kalyeah_spec.json). Confirm the 1-screen contract lock before continuing!
   *(Skip Phase 0 ONLY if the user supplies an already-frozen valid `*_contract.json` or asks purely for a standalone QA/export/code utility.)*

### Gate 1.5 — Concept-to-Ortho Accuracy Bridge (MANDATORY PRE-WRAP GATE!)

Before wrapping a canonical archetype template (`assets/templates/kalyeah_base_{kid,agile,heavy}.blend`):

1. Load [`references/concept_to_3d_accuracy_bridge.md`](./references/concept_to_3d_accuracy_bridge.md).
2. Convert any 3/4 perspective splash art or dynamic concept into a **4-view neutral `35°` A-pose bare-body + clothed orthographic turnaround** (focal-length/foreshortening de-distorted).
3. If salvaging an Image-to-3D high-poly mesh (`Meshy`/`Tripo`/`Hunyuan3D`), run **`scripts/kalyeah_prep_highpoly.py`** to auto-orient facing `-Y`, ground `Z = 0.0`, weld glTF doubles, rescale to canonical archetype height (`1.50 m` / `1.75 m` / `2.02 m`), verify separated lips/eyelids/fingers, and emit landmark anchors (`landmarks.json`).
4. Sign off orthographic proportions before starting Phase 1 wrapping!

### Phase 1 — Declarative Execution Across the 21-Script Suite

Drive Blender 5.2.2 LTS via declarative JSON (`<asset>_contract.json` + `<hero>_recipe.json`) using **`scripts/kalyeah_hero_pipeline.py`** (or individual track scripts below) with wired checkpoints at **`after_wrap`**, **`after_bake_synth`**, and **`after_240f_rom`**.

### Phase 2 — Closed-Loop Visual-Diff & Headless Unity CI Gate

1. **Geometry/Rig/Budget Gate:** `scripts/kalyeah_qa_gate.py --contract <asset>_contract.json` returns `"pass": true` (`error_count == 0`).
2. **Quantitative Visual-Diff QA:** `scripts/kalyeah_visual_diff_qa.py` confirms Silhouette IoU `>= 0.88`, Contour Chamfer `<= 2.5% H` / Hausdorff `<= 6.5% H`, 3D anthropometry within contract bounds, aim-lane reticle intrusion `<= 5.0%`, true `420 px` (+ 2 px blur) mobile legibility, Rec.709 vertical value slope (`feet < mid < chest/head`), pairwise zone grayscale separation `>= 15%`, and Brettel/Viénot Deuteranopia/Protanopia/Tritanopia Ally-vs-Enemy contrast pass.
3. **Unity Import & Headless CI Gate:** `KalyeahAssetPostprocessor.cs` converts `UBX_`/`USP_`/`UCX_` colliders, preserves `UVMap_Lightmap`, exposes required `Optimize Game Objects` transforms, enforces ASTC tiers, and passes headless `KalyeahCIValidator.cs` (`-batchmode -nographics -quit -executeMethod`).

---

## Progressive Disclosure Map (All 17 References + Schemas, Templates & Examples)

Load **ONLY** the specific reference(s) required for your active task:

| Resource | When to Load |
| :--- | :--- |
| [`resources/kalyeah_spec.json`](./resources/kalyeah_spec.json) | **Always before coding/exporting.** Single machine-readable `v4.0.0` truth lock (archetypes, landmarks, 62-bone skeleton, facial contract, CVD palettes, 20 material presets, ASTC tiers, URP tiers, lighting, level metrics, physics layers, 6v6 memory budgets, 128 px trim V-bands, audio surfaces). |
| [`resources/schemas/asset_contract.schema.json`](./resources/schemas/asset_contract.schema.json) | **Phase 0 & CI.** Formal JSON Schema (Draft 2020-12) validating `<asset>_contract.json`, paired with `archetype_template.schema.json` and `bake_zones.schema.json`. |
| [`references/grill_interview_protocol.md`](./references/grill_interview_protocol.md) | **Phase 0 (Every new asset).** Complete Banks A–D (Heroes, Weapons, Arenas/Vistas, Non-Humanoid Constructs), hitbox overhangs, CVD team-ID, audio surface tags, and contract freeze protocol. |
| [`references/concept_to_3d_accuracy_bridge.md`](./references/concept_to_3d_accuracy_bridge.md) | **Gate 1.5 (Pre-modeling/wrapping).** 3/4 splash → 4-view `35°` A-pose bare-body ortho turnaround, de-distortion, Image-to-3D salvage via `kalyeah_prep_highpoly.py`, and IoU/Hausdorff lock. |
| [`references/hero_archetypes_and_hitboxes.md`](./references/hero_archetypes_and_hitboxes.md) | **Hero proportion, rigging & hitbox tasks.** `base_kid` (`1.50 m`), `base_agile` (`1.75 m`), `base_heavy` (`2.02 m`), Crit/Body hurtbox capsules, overhang fairness caps, full 62-bone Generic DEF hierarchy + Blender rolls, and canonical landmark ID dictionary. |
| [`references/valorant_texture_art_direction.md`](./references/valorant_texture_art_direction.md) | **Every texturing / lookdev task.** The 7 *VALORANT* texture laws (Asaro planes, per-material hue-shifted shadows, 60-30-10 & `>= 15–25%` grayscale delta, `WorldNormal.z` sky bias) + the **17-Material Calibration Atlas** and 20 `kalyeah_spec.json` presets. |
| [`references/facial_and_eye_pipeline.md`](./references/facial_and_eye_pipeline.md) | **Faces, eyes, blinks & lip-sync.** 16 L/R blendshapes + 6–12 visemes, progressive `Blink_Half → Blink_Full` / eyelid-bone cornea-clip prevention, single-mesh opaque gameplay eye vs. Lobby cornea, exclusion masks, and `KalyeahFacialController.cs`. |
| [`references/hair_and_secondary_dynamics.md`](./references/hair_and_secondary_dynamics.md) | **Hair, capes & cloth simulation.** Sculpted ribbon vs. cutout card TBDR matrix, dome custom normals (`60–75%`), V-rectified UVs, `Magica Cloth 2` collider rig & presets, **`timeScale = 0` hitstop cloth-freeze hook**, and Burst `SpringBone` fallback. |
| [`references/modular_skins_and_cosmetics.md`](./references/modular_skins_and_cosmetics.md) | **Live-service skins & chromas.** Locked Neck/Wrist/Waist/Ankle cut-seam rings, Strip-and-Seal, Generic `SkinnedMeshRenderer.bones` rebinding, skin leaf chains, and 10 KB RGBA Zone-Mask Chroma-Tint material instances. |
| [`references/unity_generic_animation_runtime.md`](./references/unity_generic_animation_runtime.md) | **Unity runtime animation & IK.** Generic `Animation Rigging` Foot/Hand IK (`KalyeahGenericFootAndHandIK.cs`), Mesh-Space `MultiAimConstraint` Aim Offset, `KalyeahTurnInPlace.cs`, `OnAnimatorMove()` + Motion Warping, **Interrupt-Safe `StateMachineBehaviour.OnStateExit` Hitbox/Smear teardown**, LBS `175°` correctives, `acl-unity` tiering, and Ragdoll death physics. |
| [`references/weapons_and_animation_pipeline.md`](./references/weapons_and_animation_pipeline.md) | **3P Weapons, gadgets & acrobatic movesets.** `weapon_skeleton_contract` (`socket_muzzle` on weapon!), off-hand IK grip, 3P camera-to-muzzle parallax (`>= 3 m` clamp + Bayer 4×4 proximity dither), gadget budgets, expanded *Marvel Rivals* traversal moveset, and `AE_*` Animation Event JSON sidecar. |
| [`references/non_humanoid_constructs_pipeline.md`](./references/non_humanoid_constructs_pipeline.md) | **Drones, turrets, mechs, pets & deployables.** 3 budget tiers (`1.5k–4k`, `4k–10k`, `18k–26k`), single-axis mechanical rig (`root→base→yaw→pitch→recoil→socket_muzzle`), quadruped rigs, and `--mode construct` QA gates. |
| [`references/environment_and_vista_pipeline.md`](./references/environment_and_vista_pipeline.md) | **Arena maps, modular kits, foliage, breakables & vistas.** `4 m` grid, `4.5–6.0 m` ceilings, `<= 16` Ring 2+3 vista draw calls, exact `128 px` Trim-Sheet V-bands, Level Greybox Traversal Metrics Gym, foliage/TBDR mesh decals (no DBuffer), splines/cables, mobile prefab-swap destructibles, and Arena Visual Truth QA. |
| [`references/lighting_and_urp_render_pipeline.md`](./references/lighting_and_urp_render_pipeline.md) | **Unity URP rendering, lighting & lookdev.** `URP_Low/Mid/Flagship/Lobby` asset lock, Progressive GPU Lightmapper (`texels/m`, `Shadowmask`/`Subtractive`), Box-Projected Reflection Probes, `Z = 0..20 m` aerial Light Probes, Fixed Exposure, Skybox/Cloud Dome, unified Fog, `KalyeahLookdevRigBuilder.cs`, Lobby 3-point stage, and UI Portrait Baker. |
| [`references/unity_urp_integration.md`](./references/unity_urp_integration.md) | **Core Unity URP shaders, importer & 6v6 memory.** Hardened `KalyeahAssetPostprocessor.cs` (colliders, `Optimize Game Objects`, ASTC, auto-wiring), 8 core SRP-Batcher URP shaders (incl. `Kalyeah_Env_TrimSheet_URP` & `Kalyeah_Decal_Mesh_URP`), Umbra/Physics Layers/NavMesh, Batching Matrix, URO, **6v6 Memory Budget (4 GB vs. 6–8 GB)**, `KalyeahShaderVariantStripper.cs`, and Unity 6 `GraphicsStateCollection` PSO warmup. |
| [`references/combat_gameplay_shaders_urp.md`](./references/combat_gameplay_shaders_urp.md) | **Combat gameplay states & CVD outlines.** Quarter-res stencil+dilation `Kalyeah_CombatStates_RendererFeature.cs` (CVD Ally/Enemy outlines + X-Ray), `50–100 ms` Hit-Flash, `Kalyeah_Hero_Cloak_URP.shader` (`ZWrite On`), `Kalyeah_Hero_Dissolve_URP.shader` (keeps `clip()` out of living heroes), Overshields, and 32-bit RSUV / 24-material pool transport. |
| [`references/vfx_ability_mesh_pipeline.md`](./references/vfx_ability_mesh_pipeline.md) | **3D ability VFX meshes & particles.** Beams, energy shields/domes, polar-UV shockwave rings & AoE telegraphs, projectiles, VC (`R/G/B/A`) + UV2 flow-maps, flipbooks (`4×4`/`8×8`), `Kalyeah_VFX_Uber_URP.shader`, 6v6 Ult overdraw (`<= 2–3×`, ban depth soft-particles on Low/Mid), pooled shells/tracers, and ambient weather. |
| [`references/studio_ops_vcs_ci_handoff.md`](./references/studio_ops_vcs_ci_handoff.md) | **Studio ops, CI & profiling.** Canonical Unity folder tree, `VAL-01` regex, Prefab/Variant builder (`KalyeahHeroPrefabBuilder.cs`), Addressables SD/HD lifecycle (`< 200 MB` PAD/ODR), `.gitattributes`/`p4 typemap`, headless `KalyeahCIValidator.cs` + GitHub Actions, Audio Surface `PhysicsMaterial` Registry, Minimap Baker, TBDR Profiling SOP, and 3-Stage Handoffs. |
| [`references/studio_bible_routing.md`](./references/studio_bible_routing.md) | **Cross-map to the 9-Volume AAA & Kalyeah Bible.** Routes edge cases across all 17 v4.0 skill references, `KALYEAH_BLENDER_UNITY_AGENT_PLAYBOOK.md`, and `research/aaa-3d-game-pipeline-bible/00..08`. |
| [`examples/hero_recipe_example.json`](./examples/hero_recipe_example.json) | **Declarative JSON recipes & example contracts.** Paired with `hero_contract_example.json`, `weapon_recipe_example.json`, `anim_manifest_example.json`, `arena_vista_recipe_example.json`, and `vfx_foliage_breakable_recipes.json`. |

---

## Locked Kalyeah v4.0 Engineering Invariants (Never Violate)

1. **Canonical Archetypes & Strategy A+ Budgets (`v4.0.0`):**
   - **3 Canonical Templates:** `assets/templates/kalyeah_base_kid.blend` (`1.50 m`, `14k–18k` LOD0), `kalyeah_base_agile.blend` (`1.75 m`, `18k–24k` LOD0), `kalyeah_base_heavy.blend` (`2.02 m`, `18k–24k` LOD0).
   - **2-SMR Pre-Export Merge:** Author 6–8 clean modular parts in Blender, then auto-merge into **MAX 2 `SkinnedMeshRenderer`s (`SK_Hero_Body` + `SK_Hero_GearHair`)** (`<= 2` opaque gameplay materials) so 6v6 costs only `24` hero draw calls. Facial BlendShapes stay exclusively on `SK_Hero_Body` (`Blend Shape Normals = Import`).
   - **Deform Bones & Dynamic Springs:** LOD0 **`55–75`** deform bones (canonical **`62`**: 32 core + 30 fingers; +4 optional eyelids = `66`) and **`<= 12`** dynamic spring bones (`<= 4` weights); LOD1 **`<= 55`** deform bones and **`<= 6`** springs (`0` morphs); LOD2 **`<= 32`** deform bones, **`0`** springs, **`0`** morphs, strict **`<= 2`** weights.
   - **Unity Generic Runtime Rig + Child Twist Bones:** Bind in **`35°` relaxed A-pose** with **child twist bones** (`upper_arm_twist_L/R` `-0.50`, `lower_arm_twist_L/R` `+0.50`, `upper_leg_twist_L/R` `-0.50`). Run **Generic Rig** in Unity (Humanoid ONLY offline for retargeting). Move `socket_weapon_muzzle` onto Weapons (`weapon_skeleton_contract`: `socket_muzzle`), keeping 6 universal hero body sockets (`socket_hand_R/L`, `socket_chest`, `socket_head`, `socket_back`, `socket_feet`).
2. **ASTC, Memory Tiers & Rendering Discipline:**
   - **Gameplay ASTC:** Flagship (`6–8 GB`, URP Forward+): `2K` Body / `1K–2K` GearHair (`ASTC 4×4` Normal, `ASTC 5×5` Base/`_MAESMap`, `HD_Gameplay`); Low/Mid (`4 GB`, URP Forward): `1K ASTC 6×6` via Addressables `SD_Gameplay` (`streamingMipmapsMemoryBudget` `256 MB` / `512 MB`).
   - **Lobby ASTC:** Dedicated **`2K ASTC 4×4`** Lobby Showcase texture set (`Lobby_Showcase`) **explicitly released on match load**!
   - **SRP Batcher & TBDR Hygiene:** OpenGL **`+Y`** normals; `_MAESMap` (`sRGB = OFF`, `R = AO`, `G = Smoothness = 1 - Roughness`, `B = Metallic`, `A = Emissive/UltGlow`); ZERO `MaterialPropertyBlock`; use Unity 6.3+ 32-bit RSUV or pre-allocated 24-material pool; `isReadable = false`; `RequireDepthTexture = OFF`; `clip()` banned on living hero shader (dedicated `Kalyeah_Hero_Dissolve_URP` swap); URP DBuffer Decals banned (use `Kalyeah_Decal_Mesh_URP`).
3. **Arena Metrics, Vistas & 128 px Trim Bands:**
   - **Calm Playable Arena (Ring 1):** Albedo `[45, 165]` sRGB, HSV saturation `<= 0.45`, `4.0 m` grid, `>= 4.0 m` corridors, **`>= 4.5 m` min ceiling height (`4.5–6.0 m` interiors)**, `12–20 m` aerial airspace.
   - **Vista Ring 2+3 Cap:** **`<= 16` combined draw calls** (`6–12` Ring 2 + `2–4` Ring 3), `0` colliders, `0` shadow casters, unified global fog.
   - **Trim-Sheet 2048 px V-Bands (Exact `128 px` Multiples):** `0.0000–0.5000` (Walls/Floors, `1024 px`), `0.5000–0.6875` (Cornices/Bevels, `384 px`), `0.6875–0.8750` (Metal/Rails/Pipes, `384 px`), `0.8750–1.0000` (Stripes/Signage, `256 px`).
4. **Blender 5.2.2 LTS Guards:**
   - Action **Channelbags** ONLY (never `action.fcurves`); smooth welded cage baking with `bk.margin = pad_px` + NumPy Voronoi dilation + temporary Emission bypass so `Metallic = 1.0` bakes non-black albedo; custom normals preserved across LODs/triangulation via `TRIANGULATE` + `DATA_TRANSFER(CUSTOM_NORMAL)`; Blender FBX `bake_space_transform = False` on Armatures (`True` on Static Env/Props), Unity `ModelImporter.bakeAxisConversion = true`.

---

## Complete 21-Script Executable Suite (`scripts/` — Zero Pip Deps, Blender 5.2.2 LTS Verified)

Run any script live via MCP (`import <mod>; mod.run(...)`) or headless CLI:
```powershell
& "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b in.blend --factory-startup --python-exit-code 1 -P ".agents\skills\kalyeah-3d-pipeline\scripts\<script>.py" -- <args>
```

### Track A — Archetype Templates, Prep, Wrapping, Modular Gear, Lookdev & Weapons (Scripts 1–9)
1. **[`scripts/kalyeah_template_rig_builder.py`](./scripts/kalyeah_template_rig_builder.py)** — Reproducible builder generating canonical `assets/templates/kalyeah_base_{kid,agile,heavy}.blend` (`1.50/1.75/2.02 m`, 62-bone Generic DEF skeleton + eyelids, sockets, 16 L/R + viseme morphs).
2. **[`scripts/kalyeah_prep_highpoly.py`](./scripts/kalyeah_prep_highpoly.py)** — Gate 1.5 Image-to-3D salvage & prep: auto-orient `-Y`, ground `Z = 0`, weld doubles, normalize to archetype height, emit symmetry + landmark anchor JSON.
3. **[`scripts/kalyeah_wrap_template.py`](./scripts/kalyeah_wrap_template.py)** — Shape-key-safe Biharmonic RBF Landmark Warp (warping Armature edit-bones + sockets + Jacobian shape keys) + exclusion-masked BVH Shrinkwrap + volume-preserving Taubin smooth + zero-bleed weight transfer.
4. **[`scripts/kalyeah_modular_gear_rig.py`](./scripts/kalyeah_modular_gear_rig.py)** — Strip-and-Seal hidden body faces, role-based skinning (`rigid_single_bone`, `leaf_chain_only` with `0.0` leg bleed, `foot_toe_split`, `deform_transfer`), and VFX `socket_*` empty parenting.
5. **[`scripts/kalyeah_uv_td_pack.py`](./scripts/kalyeah_uv_td_pack.py)** — Hard-Edge ↔ UV-Seam sync, zone-weighted TD (`1.5–1.85×` Face, `1.2–1.6×` Back-Hair), `+1.0 U` mirror stacking, exact `128 px` Trim-Sheet V-band projection, and horizontal-U weapon camo alignment.
6. **[`scripts/kalyeah_hair_normals_uv.py`](./scripts/kalyeah_hair_normals_uv.py)** — Stylized *VALORANT* hair processor: spherical dome `DATA_TRANSFER` custom normals (`60–75%`), vertical ribbon UV rectification, and root-to-tip vertex-color gradient.
7. **[`scripts/kalyeah_facial_blendshapes.py`](./scripts/kalyeah_facial_blendshapes.py)** — Jacobian-aware facial morph transfer, symmetric-to-L/R vertex-mask splitting, and progressive `Blink_Half → Blink_Full` eyeball/cornea clearance checker.
8. **[`scripts/kalyeah_bake_and_synth.py`](./scripts/kalyeah_bake_and_synth.py)** — Metallic-safe Emission albedo bake, isolated smooth-cage Cycles baking, multi-slot `--preset-overrides`, real `_MAESMap.A` Emissive, `<= 0.45` env saturation enforcement, NumPy Voronoi dilation (`< 1 s` @ 2K), and TPDF OpenGL `+Y` normals.
9. **[`scripts/kalyeah_hardsurface_weapon_prep.py`](./scripts/kalyeah_hardsurface_weapon_prep.py)** — 1-seg bevel + FWN, exploded high/low bake layout, weapon mechanical skeleton (`wpn_root/slide/mag/trigger/core` + `socket_muzzle/grip_L/...`), and `--build-vfx` procedural smear/shockwave/beam builder.

### Track B — Animation, ROM, LODs, QA, Visual-Diff, Export & Orchestration (Scripts 10–16 & 21)
10. **[`scripts/kalyeah_anim_retarget.py`](./scripts/kalyeah_anim_retarget.py)** — Channelbags Mixamo/Cascadeur retargeter with T→`35°` A-pose delta, vertical-bob-safe `in_place`, child/sibling swing-twist math (`upper/lower_arm`, `upper_leg`), 30 fingers, quaternion continuity, `--manifest` batch mode, and `--events-out` `AE_*` JSON sidecar.
11. **[`scripts/kalyeah_rom_channelbags.py`](./scripts/kalyeah_rom_channelbags.py)** — Channelbags 240-frame acrobatic ROM stress test (all core blendshapes + twist/limb/jaw/eye/finger poses) + BVH cloth poke-through & edge-stretch telemetry JSON.
12. **[`scripts/kalyeah_anim_qa.py`](./scripts/kalyeah_anim_qa.py)** — Headless clip validator auditing `> 150°` gimbal spikes, loop pose/velocity seam continuity, non-unit scale keys, root-motion drift, and `AE_*` sidecar schema.
13. **[`scripts/kalyeah_lod_generator.py`](./scripts/kalyeah_lod_generator.py)** — Custom-normal-preserving (`DATA_TRANSFER`) `_LOD1` (`<= 55` bones, `<= 6` springs, `0` morphs) & `_LOD2` (`<= 32` bones, `0` springs, `<= 2` weights) generator with verified decimated tri caps.
14. **[`scripts/kalyeah_qa_gate.py`](./scripts/kalyeah_qa_gate.py)** — Comprehensive `kalyeah_spec.json` + `--contract` QA gate supporting `--mode hero`, `--mode weapon` (grip-at-origin), `--mode prop`, and `--mode construct` + `VAL-01` naming regex.
15. **[`scripts/kalyeah_visual_diff_qa.py`](./scripts/kalyeah_visual_diff_qa.py)** — Closed-loop NumPy quantitative QA: Silhouette IoU (`>= 0.88`), Contour Hausdorff diff PNG, 3D anthropometry, aim-lane intrusion, true `420 px` + 2 px blur composite, Rec.709 vertical slope, 60-30-10 & `>= 15%` grayscale delta, and Brettel/Viénot CVD contrast gate.
16. **[`scripts/kalyeah_export_unity.py`](./scripts/kalyeah_export_unity.py)** — Custom-normal-safe triangulation, strict 2-SMR merge (`SK_<Hero>_Body_LOD0` + `SK_<Hero>_GearHair_LOD0`) with unified UVs & `EMPTY` sockets, hardened FBX round-trip check, and 6-Camera Visual Truth Sheet.
21. **[`scripts/kalyeah_hero_pipeline.py`](./scripts/kalyeah_hero_pipeline.py)** — Declarative master orchestrator reading `<asset>_contract.json` + `<hero>_recipe.json` and chaining prep → wrap → gear/UV/hair → bake → ROM → LOD → QA → export with wired checkpoints (`after_wrap`, `after_bake_synth`, `after_240f_rom`) and `--dry-run`.

### Track C — Modular Arena Kits, Foliage, Terrain/Breakables & Distant Vistas (Scripts 17–20)
17. **[`scripts/kalyeah_env_qa_and_export.py`](./scripts/kalyeah_env_qa_and_export.py)** — `4 m` grid audit, `>= 4.5 m` ceiling check, FWN + Hard-Edge↔UV-Seam checks, O(N) Z-fighting detector, `UV1` Lightmap pack (skips `_Breakable`), multi-hull doorway-safe `UBX_`/`UCX_` + stair ramp wedges, static LODs with FWN transfer, and Unity FBX round-trip export.
18. **[`scripts/kalyeah_vista_builder.py`](./scripts/kalyeah_vista_builder.py)** — Declarative Ring-2 non-overlapping skyline shells (`6–12` draw calls) & Ring-3 concentric mountain/horizon strips (`2–4` draw calls, `<= 16` combined) with accurate `0.55–0.85` radial depth-parallax vertex fog.
19. **[`scripts/kalyeah_foliage_prep.py`](./scripts/kalyeah_foliage_prep.py)** — Tight leaf-card alpha audit (`< 20%` dead alpha), canopy dome custom normal transfer, and vertex-color wind baker (`R = phase`, `G = flutter`, `B = sway`, `A = canopy AO`).
20. **[`scripts/kalyeah_env_terrain_breakable.py`](./scripts/kalyeah_env_terrain_breakable.py)** — Ground tri-vertex color (`R/G/B` puddle) & stylized water shore-foam VC bakers, manifold `_Breakable` pre-fracture debris generator (mobile prefab-swap), and `--qa-vfx` polar-UV / VC validator.

---

## Mandatory Definition of Done (Phase 0 → Gate 1.5 → Automated QA → Visual & CI Proof)

1. **Contract & Gate 1.5 Verified:** `<asset>_contract.json` validates against `asset_contract.schema.json`, and 4-view `35°` A-pose ortho proportions passed Gate 1.5.
2. **Automated Blender QA Green:** `kalyeah_qa_gate.py --contract <asset>_contract.json` (or `kalyeah_env_qa_and_export.py`) returns `"pass": true` with `error_count == 0`, and FBX round-trip confirms `armature_scales == [1,1,1]`, `stray_leaf_end_bones == []`, custom normals preserved, and `imported_smr_count <= 2`.
3. **Closed-Loop Visual-Diff & CVD Proof Inspected (`read_file`):** `kalyeah_visual_diff_qa.py` passes Silhouette IoU (`>= 0.88`), aim-lane clearance (`<= 5.0%`), `420 px` phone-scale readability, Rec.709 vertical slope, and CVD Ally-vs-Enemy contrast, AND the rendered 6-Camera Truth Sheet + Diff PNG are visually inspected.
4. **Unity CI Green:** Asset adheres to `VAL-01` regex, canonical Unity directory layout, ASTC/Memory tier budgets, and passes headless `KalyeahCIValidator.cs`.
