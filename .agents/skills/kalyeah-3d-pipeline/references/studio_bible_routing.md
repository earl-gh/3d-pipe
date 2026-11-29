# Kalyeah v4.0 Reference Library & 9-Volume AAA Studio Bible Routing

Use this master routing map to jump directly to the single file that answers your active engineering question—without loading unnecessary context.

---

## 1. Kalyeah v4.0 Operational Skill Library (All 17 References + Playbook)

All skill reference paths are relative to `.agents/skills/kalyeah-3d-pipeline/references/`. Start here for **Kalyeah-locked `v4.0.0` contracts, Blender 5.2.2 LTS scripts, and Unity URP Mobile code**.

| # | Domain / Engineering Need | Exact Reference File |
| :-: | :--- | :--- |
| **0** | **Kalyeah v4.0 Master Executive Playbook** (end-to-end 6-stage summary, 21 scripts, 11 URP shaders, locked budgets) | [`research/aaa-3d-game-pipeline-bible/KALYEAH_BLENDER_UNITY_AGENT_PLAYBOOK.md`](../../../../research/aaa-3d-game-pipeline-bible/KALYEAH_BLENDER_UNITY_AGENT_PLAYBOOK.md) |
| **1** | **Phase 0 Principal Tech-Art Grill** (Banks A–D: Heroes, Weapons, Arenas/Vistas, Constructs + `asset_contract.schema.json`) | [`grill_interview_protocol.md`](./grill_interview_protocol.md) |
| **2** | **Gate 1.5 Concept-to-3D Accuracy Bridge** (3/4 splash → 4-view `35°` A-pose orthos, sculpt intake (no image-to-3D), IoU/Hausdorff lock) | [`concept_to_3d_accuracy_bridge.md`](./concept_to_3d_accuracy_bridge.md) |
| **3** | **Hero Archetypes, Hitboxes & 62-Bone Skeleton** (`base_kid/agile/heavy`, Crit/Body capsules, overhang caps, landmarks, rolls) | [`hero_archetypes_and_hitboxes.md`](./hero_archetypes_and_hitboxes.md) |
| **4** | ***VALORANT* Texture Art Direction** (7 laws, Asaro planes, hue-shifted shadows, 17-Material Atlas & 20 presets) | [`valorant_texture_art_direction.md`](./valorant_texture_art_direction.md) |
| **5** | **Facial Rig, Visemes & Stylized Eyes** (16 L/R + viseme morphs, progressive blink / eyelid bones, opaque gameplay vs. Lobby eye, `KalyeahFacialController.cs`) | [`facial_and_eye_pipeline.md`](./facial_and_eye_pipeline.md) |
| **6** | **Hair & Secondary Dynamics** (ribbon vs. card TBDR matrix, dome normals, `Magica Cloth 2` colliders, `timeScale=0` hitstop hook, Burst `SpringBone`) | [`hair_and_secondary_dynamics.md`](./hair_and_secondary_dynamics.md) |
| **7** | **Modular Skins & Cosmetics** (Neck/Wrist/Waist/Ankle cut-seam rings, Strip-and-Seal, Generic SMR bone rebinding, RGBA Chroma-Tint shader) | [`modular_skins_and_cosmetics.md`](./modular_skins_and_cosmetics.md) |
| **8** | **Unity Generic Runtime Animation** (`Animation Rigging` Foot/Hand IK, Mesh-Space Aim Offset, Turn-in-Place, Motion Warping, Interrupt-Safe `StateMachineBehaviour` teardown, `acl-unity`, Ragdoll) | [`unity_generic_animation_runtime.md`](./unity_generic_animation_runtime.md) |
| **9** | **3P Weapons, Gadgets & Acrobatic Movesets** (`weapon_skeleton_contract` with `socket_muzzle`, off-hand IK, `>=3 m` parallax + Bayer 4×4 dither, *Marvel Rivals* moveset, `AE_*` sidecar) | [`weapons_and_animation_pipeline.md`](./weapons_and_animation_pipeline.md) |
| **10** | **Non-Humanoid Constructs** (Drones, Turrets, Mechs, Pets, Deployables — 3 tiers, single-axis mechanical & quadruped rigs, `--mode construct`) | [`non_humanoid_constructs_pipeline.md`](./non_humanoid_constructs_pipeline.md) |
| **11** | **Arenas, Metrics Gym, Trim Sheets, Foliage, Breakables & Vistas** (`4.5 m` ceiling, `<=16` vista draws, `128 px` V-bands, traversal gym, TBDR decals, prefab-swap destructibles, Arena QA) | [`environment_and_vista_pipeline.md`](./environment_and_vista_pipeline.md) |
| **12** | **Unity URP Asset Lock, Lighting & Lookdev** (`URP_Low/Mid/Flagship/Lobby`, Progressive GPU Lightmapper, Box-Projected Probes, `0–20 m` aerial probes, Fixed Exposure, Skybox/Fog, `KalyeahLookdevRigBuilder.cs`, Portrait Baker) | [`lighting_and_urp_render_pipeline.md`](./lighting_and_urp_render_pipeline.md) |
| **13** | **Core Unity URP Integration, Shaders & 6v6 Memory** (`KalyeahAssetPostprocessor.cs`, 8 core SRP-Batcher URP shaders, Umbra/Physics Layers/NavMesh, Batching Matrix, URO, 4 GB vs. 6–8 GB 6v6 Memory, `KalyeahShaderVariantStripper.cs`, PSO warmup) | [`unity_urp_integration.md`](./unity_urp_integration.md) |
| **14** | **Combat Gameplay Shaders & CVD Outlines** (`Kalyeah_CombatStates_RendererFeature.cs`, CVD Ally/Enemy outlines & X-Ray, Hit-Flash, `Kalyeah_Hero_Cloak_URP`, `Kalyeah_Hero_Dissolve_URP`, RSUV / 24-material pool) | [`combat_gameplay_shaders_urp.md`](./combat_gameplay_shaders_urp.md) |
| **15** | **3D Ability VFX Mesh Pipeline** (Beams, shields/domes, polar-UV rings/telegraphs, projectiles, VC/UV2 flow-maps, flipbooks, `Kalyeah_VFX_Uber_URP`, 6v6 overdraw caps, pooled shells/weather) | [`vfx_ability_mesh_pipeline.md`](./vfx_ability_mesh_pipeline.md) |
| **16** | **Studio Ops, VCS, Headless Unity CI & Handoffs** (Canonical repo tree, `VAL-01` regex, `KalyeahHeroPrefabBuilder.cs`, Addressables SD/HD & PAD/ODR, `.gitattributes`/`p4 typemap`, `KalyeahCIValidator.cs` + GitHub Actions, Audio Surface Registry, Minimap Baker, Profiling SOP) | [`studio_ops_vcs_ci_handoff.md`](./studio_ops_vcs_ci_handoff.md) |
| **17** | **Master Bible & Reference Routing (This File)** (Cross-map between all 17 v4.0 skill references and the 9-volume AAA Research Bible) | [`studio_bible_routing.md`](./studio_bible_routing.md) |

> **Machine-Readable Truth Lock & Schemas:** Always read [`resources/kalyeah_spec.json`](../resources/kalyeah_spec.json) (`v4.0.0`) and [`resources/schemas/asset_contract.schema.json`](../resources/schemas/asset_contract.schema.json) before executing scripts or editing contracts.

---

## 2. Deep 9-Volume AAA & Kalyeah Pipeline Bible Cross-Map

Load these deep-dive research volumes ONLY when investigating foundational AAA studio case studies, mathematical proofs, or cross-engine theory beyond the Kalyeah v4.0 operational docs. All paths are relative to workspace root `research/aaa-3d-game-pipeline-bible/`.

| Vol. | Deep Technical Territory | Exact Bible File | Paired Kalyeah v4.0 Skill References |
| :---: | :--- | :--- | :--- |
| **00** | Executive 4-tier budget matrix, cross-engine parity, 20 cardinal laws, Master Stage Gates | `research/aaa-3d-game-pipeline-bible/00_MASTER_BIBLE_INDEX_AND_SYNTHESIS.md` | `SKILL.md`, `kalyeah_spec.json` |
| **01** | Tencent (TiMi/LightSpeed/MoreFun), Riot (*LoL*/*Wild Rift*/*VALORANT*/*2XKO*), HoYoverse, Capcom | `research/aaa-3d-game-pipeline-bible/01_studio_case_studies_tencent_riot_asia.md` | `valorant_texture_art_direction.md`, `hero_archetypes_and_hitboxes.md` |
| **02** | Western AAA (*Overwatch*, *TLOU*, *GoW*, *Fortnite*, *Valve*, *Cyberpunk*, *BG3*) & Veteran Indies | `research/aaa-3d-game-pipeline-bible/02_studio_case_studies_western_aaa_and_indies.md` | `concept_to_3d_accuracy_bridge.md`, `modular_skins_and_cosmetics.md` |
| **03** | Tindall facial/joint loops, poles, eye/hair architecture, MikkTSpace baking, PBR clamping | `research/aaa-3d-game-pipeline-bible/03_character_retopo_uv_baking_texturing.md` | `facial_and_eye_pipeline.md`, `hair_and_secondary_dynamics.md`, `valorant_texture_art_direction.md` |
| **04** | Two-Rig architecture, quaternion Swing-Twist C++, RBF/PSD/DQS, skinning, facial tiers, Bone-LOD | `research/aaa-3d-game-pipeline-bible/04_rigging_skinning_and_deformations.md` | `hero_archetypes_and_hitboxes.md`, `facial_and_eye_pipeline.md`, `hair_and_secondary_dynamics.md` |
| **05** | Combat startup/active/recovery/hitstop, 144Hz smears, locomotion, Motion Matching, ACL, URO/VAT | `research/aaa-3d-game-pipeline-bible/05_animation_gameplay_and_engine_integration.md` | `unity_generic_animation_runtime.md`, `weapons_and_animation_pipeline.md` |
| **06** | Weapons, modular arenas, trim sheets, weighted normals, foliage overdraw, collisions, constructs | `research/aaa-3d-game-pipeline-bible/06_non_character_assets_weapons_props_environments.md` | `environment_and_vista_pipeline.md`, `non_humanoid_constructs_pipeline.md`, `vfx_ability_mesh_pipeline.md` |
| **07** | 5 Stage Gates, 60 Anti-Patterns (`AP-01..60`), 24-Rule Validator (`VAL-01..24`), VCS/CI, AI Cleanup Tax | `research/aaa-3d-game-pipeline-bible/07_antipatterns_double_work_and_speed_systems.md` | `studio_ops_vcs_ci_handoff.md`, `grill_interview_protocol.md`, `modular_skins_and_cosmetics.md` |
| **08** | Mobile TBDR GPU physics (Mali/Adreno/Apple HSR), ASTC math, Strategy A/B/C/D cross-platform scaling | `research/aaa-3d-game-pipeline-bible/08_mobile_only_and_crossplatform_lod_strategy.md` | `unity_urp_integration.md`, `lighting_and_urp_render_pipeline.md`, `combat_gameplay_shaders_urp.md` |
| **09** | **Kalyeah v4.0 Executable Companion Playbook** (Blender 5.2.2 LTS → Unity URP Mobile, 21 scripts, 11 shaders) | `research/aaa-3d-game-pipeline-bible/KALYEAH_BLENDER_UNITY_AGENT_PLAYBOOK.md` | `SKILL.md` + all 17 v4.0 references |
| **CS** | Local Karding & Riot Reyna/Neon live Blender 5.2.2 forensic measurements | `case_studies/reports/03_case_study_forensics.md` & `04_verification_and_blueprint.md` | `hero_archetypes_and_hitboxes.md` |
