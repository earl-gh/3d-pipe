# Kalyeah — AAA & Flagship Mobile 3D Production Pipeline (`v4.0.0`)

> **A skill family that guides AI coding agents through a 3D asset pipeline** combining ***VALORANT* stylized PBR art direction** with ***Marvel Rivals* third-person acrobatic gameplay**, engineered end-to-end for **Blender 5.2.2 LTS → Unity URP Flagship Mobile (60 FPS TBDR)**.

[![Pipeline Version](https://img.shields.io/badge/Pipeline-v4.0.0-0071e3?style=flat-square)](#locked-v40-production-budgets--invariants)
[![Blender](https://img.shields.io/badge/Blender-5.2.2%20LTS-e87d0d?style=flat-square)](#complete-21-script-blender-52-automation-suite)
[![Unity URP](https://img.shields.io/badge/Unity-URP%20Flagship%20Mobile-1d1d1f?style=flat-square)](#unity-urp-flagship-mobile-shaders--runtime-architecture)
[![Scripts](https://img.shields.io/badge/Blender%20Scripts-21%20(Zero%20Pip%20Deps)-2ea44f?style=flat-square)](#complete-21-script-blender-52-automation-suite)
[![References](https://img.shields.io/badge/Reference%20Specs-17%20Docs%20%2B%209%20AAA%20Vols-6e5494?style=flat-square)](#documentation--reference-library-17-skill-refs--9-aaa-volumes)
[![Templates](https://img.shields.io/badge/Archetype%20Templates-3%20Canonical%20.blend-0071e3?style=flat-square)](#canonical-archetype-templates)

---

## What's Inside This Workspace

This repository houses the complete **Kalyeah v4.0.0** executable 3D pipeline skill, canonical Blender 5.2.2 LTS archetype base-mesh templates, 21 zero-dependency Blender Python automation scripts, formal JSON contracts & schemas, a 17-document Unity URP & technical-art reference suite, and the peer-verified 9-volume AAA 3D Game Pipeline Bible.

```text
3d-pipe/
├── README.md                                  # You are here — master pipeline overview & quick start
├── assets/
│   └── templates/                             # 3 canonical Blender 5.2.2 LTS hero base meshes (QA-verified)
│       ├── kalyeah_base_kid.blend             # Small / Compact (1.50 m · 12,780 tris · 66 deform bones · 16 morphs)
│       ├── kalyeah_base_agile.blend           # Medium / Agile  (1.75 m · 15,920 tris · 66 deform bones · 16 morphs)
│       └── kalyeah_base_heavy.blend           # Large / Heavy   (2.02 m · 15,920 tris · 66 deform bones · 16 morphs)
├── AGENTS.md                                  # Entry point for any AI coding agent (CLAUDE.md imports it)
├── tools/                                     # lint_skill.py, validate_contract.py (no Blender needed)
├── evals/kalyeah-3d-pipeline/                 # Behavior tasks for before/after skill comparisons
├── .agents/skills/kalyeah-<area>/             # 13 callable area skills (contract, hero, weapons, environment, ...)
├── .agents/skills/kalyeah-3d-pipeline/        # Router skill + shared spec, schemas, scripts, references
│   ├── README.md                              # Dedicated skill operator manual & CLI cookbook
│   ├── SKILL.md                               # Progressive-disclosure execution spine & invariants
│   ├── resources/
│   │   ├── kalyeah_spec.json                  # Single machine-readable v4.0.0 truth lock (32 spec blocks)
│   │   └── schemas/                           # Draft 2020-12 JSON Schemas (contract, archetype, bake zones)
│   ├── scripts/                               # 21 headless Blender 5.2.2 LTS scripts (pure bpy/bmesh/numpy)
│   ├── references/                            # 17 deep technical-art, Unity URP, shader, anim & CI specs
│   └── examples/                              # 6 declarative JSON contracts, recipes & animation manifests
└── research/aaa-3d-game-pipeline-bible/       # 9-volume AAA research Bible (00..08) + Kalyeah v4.0 Playbook
```

---

## How Agents Use This Repo

The skills guide a default AI coding agent onto the right path. The agent reads `AGENTS.md`, then the router `.agents/skills/kalyeah-3d-pipeline/SKILL.md`. The router sends it to one of 13 area skills (`kalyeah-contract`, `kalyeah-concept-to-ortho`, `kalyeah-hero`, `kalyeah-face-hair`, `kalyeah-texturing`, `kalyeah-animation`, `kalyeah-weapons`, `kalyeah-constructs`, `kalyeah-environment`, `kalyeah-vfx`, `kalyeah-skins`, `kalyeah-unity`, `kalyeah-qa-export`) in the order the asset type needs.

**No image-to-3D generation is used anywhere.** Every mesh is modeled or sculpted by hand from the canonical templates, guided by approved orthographic turnarounds.

---

## End-to-End 4-Gate Execution Architecture

Every hero, weapon, construct, foliage set, breakable prop, and modular arena moves through four deterministic gates—eliminating art drift, silent rigging failures, and mobile TBDR overdraw regressions.

```mermaid
flowchart TD
    A["Phase 0: Principal Tech-Art Grill<br/>Banks A-D (10-20 Surgical Questions)<br/>Freeze &lt;asset&gt;_contract.json"] --> B["Gate 1.5: Concept-to-3D Accuracy Bridge<br/>4-View 35deg A-Pose Orthos + De-Distortion<br/>kalyeah_prep_highpoly.py Salvage &amp; Landmarks"]
    B --> C["Phase 1: Declarative Blender 5.2.2 LTS Execution<br/>kalyeah_hero_pipeline.py (21-Script Suite)<br/>Checkpoints: after_wrap -> after_bake_synth -> after_240f_rom"]
    C --> D["Phase 2A: Geometry, Rig &amp; FBX QA Gate<br/>kalyeah_qa_gate.py + kalyeah_anim_qa.py<br/>2-SMR Merge, Custom Normals, VAL-01 Regex"]
    D --> E["Phase 2B: Closed-Loop Visual-Diff &amp; CVD QA<br/>kalyeah_visual_diff_qa.py<br/>IoU >= 0.88 | 420px Blur | Rec.709 | Brettel/Vienot CVD"]
    E --> F["Phase 2C: Unity URP Import &amp; Headless CI<br/>KalyeahAssetPostprocessor.cs + KalyeahCIValidator.cs<br/>ASTC Tiers, SRP Batcher, 60 FPS TBDR Sign-Off"]
```

---

## Quick Start (Headless Blender 5.2.2 LTS CLI)

All 21 automation scripts require **zero `pip` packages** (pure `bpy`, `bmesh`, and Blender's bundled `numpy`).

```powershell
$BLENDER = "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
$SCRIPTS = ".agents\skills\kalyeah-3d-pipeline\scripts"
$SKILL   = ".agents\skills\kalyeah-3d-pipeline"
```

### 1. Validate the Full 16-Stage Declarative Hero Plan (`--dry-run`)
```powershell
& $BLENDER --background --factory-startup --python-exit-code 1 `
  -P "$SCRIPTS\kalyeah_hero_pipeline.py" -- `
  --contract "$SKILL\examples\hero_contract_example.json" `
  --recipe   "$SKILL\examples\hero_recipe_example.json" `
  --work-dir ".\build\karding" --dry-run --plan-out ".\build\karding\plan.json"
```

### 2. Run the Automated QA Gate on Canonical Archetype Templates
```powershell
# Compact Kid (1.50 m)
& $BLENDER -b "assets\templates\kalyeah_base_kid.blend" --factory-startup --python-exit-code 1 `
  -P "$SCRIPTS\kalyeah_qa_gate.py" -- --mode hero --compact-kid true

# Medium Agile (1.75 m) & Large Heavy (2.02 m)
& $BLENDER -b "assets\templates\kalyeah_base_agile.blend" --factory-startup --python-exit-code 1 `
  -P "$SCRIPTS\kalyeah_qa_gate.py" -- --mode hero --compact-kid false
& $BLENDER -b "assets\templates\kalyeah_base_heavy.blend" --factory-startup --python-exit-code 1 `
  -P "$SCRIPTS\kalyeah_qa_gate.py" -- --mode hero --compact-kid false
```

### 3. Generate Custom-Normal-Safe LOD1/LOD2 & Export 2-SMR Unity FBX + 6-Cam Sheet
```powershell
& $BLENDER -b hero_lod0.blend --factory-startup --python-exit-code 1 `
  -P "$SCRIPTS\kalyeah_lod_generator.py" -- --save hero_with_lods.blend

& $BLENDER -b hero_with_lods.blend --factory-startup --python-exit-code 1 `
  -P "$SCRIPTS\kalyeah_export_unity.py" -- `
  --hero Karding --out-fbx "export\SK_Karding_LOD0.fbx" --sheet "qa\Karding_6cam_420px.png"
```

### 4. Run Closed-Loop Quantitative Visual-Diff & CVD Colorblind QA
```powershell
& $BLENDER -b hero_with_lods.blend --factory-startup --python-exit-code 1 `
  -P "$SCRIPTS\kalyeah_visual_diff_qa.py" -- `
  --contract "$SKILL\examples\hero_contract_example.json" `
  --ref-ortho "refs\hero_ortho_front.png" `
  --out-dir "qa\visual_diff" --out-json "qa\visual_diff\report.json"
```

### 5. Build Ring-2/Ring-3 Distant Vistas & Export Modular Arena Kits
```powershell
& $BLENDER -b --factory-startup --python-exit-code 1 `
  -P "$SCRIPTS\kalyeah_vista_builder.py" -- `
  --recipe "$SKILL\examples\arena_vista_recipe_example.json" --save "arena_vista.blend"

& $BLENDER -b arena_kit.blend --factory-startup --python-exit-code 1 `
  -P "$SCRIPTS\kalyeah_env_qa_and_export.py" -- --out-dir "export\arena"
```

---

## What Is Verified

`tools/blender_smoke.py` runs on Blender 5.2.2 (`pip install bpy==5.2.2`) in CI on every push. It covers these steps on the three templates:

- `qa_gate` on kid, agile and heavy
- `template_rig_builder`
- `scene_snapshot`
- `prep_highpoly`
- `uv_td_pack` in hero and trim modes
- `lod_generator`
- `facial_blendshapes`
- `rom_channelbags`
- `anim_qa`
- `export_unity` with its FBX round trip and 6-camera sheet
- `vista_builder`
- `hardsurface_weapon_prep --build-vfx`
- `env_qa_and_export`

**Not yet exercised:**
- `wrap_template`, `modular_gear_rig`, `hair_normals_uv`, `bake_and_synth`, `anim_retarget`, `foliage_prep` and `env_terrain_breakable`. They need a hand-made sculpt, gear, hair or source clips the repo does not have.
- `visual_diff_qa` runs, but its 2D aim-lane check fails on the bind A-pose of every template. That is an open design question.
- The Unity C# and shaders exist only as code in `references/` and have never been compiled.
- The behavior evals in `evals/` have not been run.

---

## Canonical Archetype Templates

Generated by [`kalyeah_template_rig_builder.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_template_rig_builder.py). `kalyeah_qa_gate.py` passes all three at 0 errors / 0 warnings on Blender 5.2.2, rerun in CI by `tools/blender_smoke.py`. They are proportion and rig proxies: blocky limbs, a hip seam and a rough face. Production heroes are sculpted over them by hand.

| Archetype Template | Height | LOD0 Budget (Template Tris) | Deform Bones | BlendShapes | UV Coverage | Face / Back-Hair TD | Sockets & Masks |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| [`kalyeah_base_kid.blend`](assets/templates/kalyeah_base_kid.blend) | **1.50 m** | 14k–18k (`12,780`) | `66` (62+4 lids) | `16` L/R + visemes | `80.44%` | `1.66×` / `1.30×` | 7 sockets, 5 `excl_*` |
| [`kalyeah_base_agile.blend`](assets/templates/kalyeah_base_agile.blend) | **1.75 m** | 18k–24k (`15,920`) | `66` (62+4 lids) | `16` L/R + visemes | `80.80%` | `1.57×` / `1.28×` | 7 sockets, 5 `excl_*` |
| [`kalyeah_base_heavy.blend`](assets/templates/kalyeah_base_heavy.blend) | **2.02 m** | 18k–24k (`15,920`) | `66` (62+4 lids) | `16` L/R + visemes | `81.05%` | `1.52×` / `1.24×` | 7 sockets, 5 `excl_*` |

---

## Locked `v4.0` Production Budgets & Invariants

All numbers below are enforced programmatically by [`kalyeah_spec.json`](.agents/skills/kalyeah-3d-pipeline/resources/kalyeah_spec.json) (`v4.0.0`):

| Domain | Hard Locked Specification (`v4.0.0`) |
| :--- | :--- |
| **Hero SMRs & Materials** | Max **2 `SkinnedMeshRenderer`s** (`SK_<Hero>_Body` + `SK_<Hero>_GearHair`), `<= 2` opaque gameplay materials (`24` hero draws in 6v6). BlendShapes reside **exclusively** on `Body`. |
| **Deform Bones & Springs** | **LOD0:** `55–75` deform bones (`62` canonical + optional 4 eyelids) & `<= 12` springs (`<= 4` weights). **LOD1:** `<= 55` bones, `<= 6` springs, `0` morphs. **LOD2:** `<= 32` bones, `0` springs, `<= 2` weights. |
| **Rig & Axis Contract** | `35°` A-pose; **Unity Generic Runtime Rig** (Humanoid only offline for retargeting); **child twist bones** (`upper_arm_twist` `-0.50`, `lower_arm_twist` `+0.50`, `upper_leg_twist` `-0.50`); `socket_muzzle` lives on the **Weapon** (`weapon_skeleton_contract`). Blender FBX `bake_space_transform = False` (rigs) + Unity `ModelImporter.bakeAxisConversion = true`. |
| **Texture Packing & ASTC** | OpenGL **`+Y`** Normal + linear **`_MAESMap`** (`R=AO`, `G=Smoothness`, `B=Metallic`, `A=Emissive`). **Flagship (6–8 GB):** `2K` Body / `1K–2K` Gear (`ASTC 4×4` Normal, `ASTC 5×5` Base/MAES). **SD (4 GB):** `1K ASTC 6×6`. **Lobby Showcase:** Dedicated **`2K ASTC 4×4`** (`release_on_match_load = true`). |
| **6v6 Match Memory Ceiling** | **4 GB Low/Mid (`SD_Gameplay`):** `950 MiB` total (`256 MB` streaming mipmap budget). **6–8 GB Flagship (`HD_Gameplay`):** `1,650 MiB` total (`512 MB` streaming budget). |
| **Arena Metrics & Vistas** | `4.0 m` modular grid, `>= 4.0 m` corridors, **`>= 4.5 m` min ceiling** (`4.5–6.0 m` interiors), `12–20 m` aerial airspace, calm `[45, 165]` sRGB albedo (`sat <= 0.45`). **Vista Ring 2+3 cap:** **`<= 16` combined draw calls** (`6–12` R2 + `2–4` R3). |
| **2048² Trim-Sheet V-Bands** | Exact **`128 px` power-of-2 multiples** (`512 px/m`): `0.0000–0.5000` Walls/Floors (`1024 px`), `0.5000–0.6875` Cornices/Bevels (`384 px`), `0.6875–0.8750` Metal/Rails/Pipes (`384 px`), `0.8750–1.0000` Stripes/Signage (`256 px`). |
| **SRP Batcher & TBDR Rules** | Zero `MaterialPropertyBlock` (32-bit RSUV or 24-material pool); `RequireDepthTexture = OFF`; no `clip()` on living heroes (use `Kalyeah_Hero_Dissolve_URP`); no URP DBuffer Decals (use `Kalyeah_Decal_Mesh_URP`); `isReadable = false`. |

---

## Complete 21-Script Blender 5.2 Automation Suite

All scripts live in [`.agents/skills/kalyeah-3d-pipeline/scripts/`](.agents/skills/kalyeah-3d-pipeline/scripts/) and target **Blender 5.2.2 LTS** (slotted Action channelbags; no removed APIs, enforced by `tools/kalyeah_code_lint.py`). See [What Is Verified](#what-is-verified) for which ones CI runs.

### Track A — Archetype Templates, Prep, Wrapping, Modular Gear, Lookdev & Weapons
| # | Script | Responsibility |
| :-: | :--- | :--- |
| 01 | [`kalyeah_template_rig_builder.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_template_rig_builder.py) | Generates canonical `kalyeah_base_{kid,agile,heavy}.blend` (`1.50/1.75/2.02 m`, 66 bones, 16 morphs, 7 sockets, 5 `excl_*`). |
| 02 | [`kalyeah_prep_highpoly.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_prep_highpoly.py) | Gate 1.5 sculpt intake (hand-made sculpts only, no image-to-3D): welds doubles, orients `-Y`/`+Z`, grounds `Z = 0`, scales to archetype height, emits 3D landmarks. |
| 03 | [`kalyeah_wrap_template.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_wrap_template.py) | Biharmonic RBF warp (warps Armature edit-bones + sockets + Jacobian shape keys), `excl_*`-protected BVH Shrinkwrap, Taubin smooth. |
| 04 | [`kalyeah_modular_gear_rig.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_modular_gear_rig.py) | BVH Strip-and-Seal hidden body faces, role-based skinning (`rigid_single_bone`, `leaf_chain_only` `0.0` bleed, `foot_toe_split`), VFX sockets. |
| 05 | [`kalyeah_uv_td_pack.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_uv_td_pack.py) | 100% Hard-Edge↔UV-Seam sync, zone-weighted TD (`1.5–1.85×` Face, `1.2–1.6×` Back-Hair), `+1.0 U` mirror stack, `128 px` Trim V-bands. |
| 06 | [`kalyeah_hair_normals_uv.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_hair_normals_uv.py) | Spherical dome `DATA_TRANSFER` custom normals (`60–75%`), vertical ribbon UV rectification, root-to-tip `FLOAT_COLOR` VC gradient. |
| 07 | [`kalyeah_facial_blendshapes.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_facial_blendshapes.py) | Per-vertex 1-ring Jacobian morph transfer, C1 smoothstep L/R splitting, progressive `Blink_Half → Blink_Full` cornea-clearance fix. |
| 08 | [`kalyeah_bake_and_synth.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_bake_and_synth.py) | Metallic-safe Emission albedo bake, isolated smooth-cage Cycles bake, multi-slot presets, real `_MAESMap.A` Emissive, `<1 s` NumPy Voronoi dilation. |
| 09 | [`kalyeah_hardsurface_weapon_prep.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_hardsurface_weapon_prep.py) | 1-seg bevel + FWN, paired exploded/unexploded bake layout, weapon mechanical rig (`wpn_root..core` + `socket_muzzle`), procedural VFX meshes. |

### Track B — Animation, ROM, LODs, QA, Visual-Diff, Export & Orchestration
| # | Script | Responsibility |
| :-: | :--- | :--- |
| 10 | [`kalyeah_anim_retarget.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_anim_retarget.py) | Channelbags Mixamo/Cascadeur retargeter: T→`35°` A-pose delta, bob-safe `in_place`, swing-twist math, 30 fingers, `--manifest` + `AE_*` sidecar. |
| 11 | [`kalyeah_rom_channelbags.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_rom_channelbags.py) | Gimbal-free quaternion 240-frame acrobatic ROM & facial stress animation + BVH cloth poke-through & edge-stretch telemetry. |
| 12 | [`kalyeah_anim_qa.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_anim_qa.py) | Headless Channelbags clip validator: `>150°` rotation spikes, quat sign flips, loop seam continuity, non-unit scale, root drift, `AE_*` schema. |
| 13 | [`kalyeah_lod_generator.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_lod_generator.py) | Custom-normal-preserving (`TRIANGULATE` + `DATA_TRANSFER`) `_LOD1` (`<=55` bones, `<=6` springs) & `_LOD2` (`<=32` bones, `0` springs, `<=2` weights). |
| 14 | [`kalyeah_qa_gate.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_qa_gate.py) | Full spec + `--contract` QA gate for `--mode hero/weapon/prop/construct`, UV coverage, aim-lane clearance, twist parenting & `VAL-01` regex. |
| 15 | [`kalyeah_visual_diff_qa.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_visual_diff_qa.py) | Pure-NumPy Silhouette IoU (`>=0.88`), Chamfer/Hausdorff Red/Cyan diff, 3D anthropometry, 3P aim-lane, `420 px` + 2 px blur, Rec.709 & Brettel/Viénot CVD. |
| 16 | [`kalyeah_export_unity.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_export_unity.py) | Custom-normal-safe triangulation, strict `<=2` SMR merge (`Body` + `GearHair`), `EMPTY` sockets, hardened FBX round-trip & 6-Cam Truth Sheet. |
| 21 | [`kalyeah_hero_pipeline.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_hero_pipeline.py) | Declarative 16-stage master orchestrator reading `<asset>_contract.json` + `<hero>_recipe.json` with 3 wired QA checkpoints & `--dry-run`. |

### Track C — Modular Arena Kits, Foliage, Terrain, Breakables & Distant Vistas
| # | Script | Responsibility |
| :-: | :--- | :--- |
| 17 | [`kalyeah_env_qa_and_export.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_env_qa_and_export.py) | `4 m` grid & `>=4.5 m` ceiling audit, FWN + Z-fighting detector, `UV1` Lightmap pack, doorway-safe `UBX_`/`UCX_` + stair wedges, FWN LODs & FBX export. |
| 18 | [`kalyeah_vista_builder.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_vista_builder.py) | Ring-2 non-overlapping skyline shells (`6–12` draws) & Ring-3 mountain/horizon strips (`2–4` draws, `<=16` cap) with radial depth-fog vertex weights. |
| 19 | [`kalyeah_foliage_prep.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_foliage_prep.py) | Tight leaf-card alpha coverage check (`<20%` dead alpha), canopy dome custom normals, and vertex-color wind baker (`R/G/B/A`). |
| 20 | [`kalyeah_env_terrain_breakable.py`](.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_env_terrain_breakable.py) | Tri-vertex ground (`R/G/B` puddle) & water shore-foam VC bakers, Voronoi manifold `_Breakable` chunks, and `--qa-vfx` polar-UV validator. |

---

## Unity URP Flagship Mobile Shaders & Runtime Architecture

Every shader is 100% **SRP-Batcher compatible** via shared `HLSLINCLUDE` `CBUFFER_START(UnityPerMaterial)` blocks with synchronized custom `ShadowCaster` / `DepthOnly` passes and mobile `half` precision:

- **Core Surface Shaders (`unity_urp_integration.md`):** `Kalyeah_StylizedHero_URP.shader`, `Kalyeah_Env_TrimSheet_URP.shader`, `Kalyeah_Env_TriVertexBlend_URP.shader`, `Kalyeah_Vista_UnlitFog_URP.shader`, `Kalyeah_Foliage_WindCard_URP.shader`, `Kalyeah_Decal_Mesh_URP.shader`, `Kalyeah_SmearArc_Unlit_URP.shader`, `Kalyeah_StylizedWater_URP.shader`.
- **Combat, Lighting & Ability VFX Shaders:** `Kalyeah_Hero_Cloak_URP.shader` (`ZWrite On` pre-pass), `Kalyeah_Hero_Dissolve_URP.shader` (dedicated swap preserving HSR/FPK/LRZ), `Kalyeah_VFX_Uber_URP.shader`, plus `Kalyeah_Hero_OutlineHull_URP.shader`, `Kalyeah_Hero_XRay_URP.shader`, `Kalyeah_Hero_StatusOverlay_URP.shader`, and `Kalyeah_Skybox_Gradient_URP.shader`.
- **Drop-In Unity C# Systems:** `KalyeahAssetPostprocessor.cs`, `KalyeahCIValidator.cs` (headless GitHub Actions CI), `KalyeahHeroPrefabBuilder.cs`, `KalyeahLookdevRigBuilder.cs`, `KalyeahMinimapBaker.cs`, `KalyeahShaderVariantStripper.cs`, `Kalyeah_CombatStates_RendererFeature.cs` (RenderGraph + 2022 LTS), `KalyeahHeroCombatStateDriver.cs` (32-bit RSUV / 24-mat pool), `KalyeahFacialController.cs`, `KalyeahClothHitstopBridge.cs`, `KalyeahBurstSpringBone.cs`, `KalyeahModularSkinBinder.cs`, `KalyeahGenericFootAndHandIK.cs`, `KalyeahTurnInPlace.cs`, `KalyeahRootMotionWarp.cs`, `KalyeahAnimEventContract.cs`, `KalyeahDistanceThrottledAnimator.cs`, `KalyeahMechanicalTurretAim.cs`, and `KalyeahBallisticVFXPool.cs`.

---

## Documentation & Reference Library (17 Skill Refs + 9 AAA Volumes)

### Kalyeah v4.0 Operational Skill References (`.agents/skills/kalyeah-3d-pipeline/references/`)
| Domain | Reference Document |
| :--- | :--- |
| **Phase 0 & Gate 1.5** | [`grill_interview_protocol.md`](.agents/skills/kalyeah-3d-pipeline/references/grill_interview_protocol.md) · [`concept_to_3d_accuracy_bridge.md`](.agents/skills/kalyeah-3d-pipeline/references/concept_to_3d_accuracy_bridge.md) |
| **Characters, Faces & Skins** | [`hero_archetypes_and_hitboxes.md`](.agents/skills/kalyeah-3d-pipeline/references/hero_archetypes_and_hitboxes.md) · [`facial_and_eye_pipeline.md`](.agents/skills/kalyeah-3d-pipeline/references/facial_and_eye_pipeline.md) · [`hair_and_secondary_dynamics.md`](.agents/skills/kalyeah-3d-pipeline/references/hair_and_secondary_dynamics.md) · [`modular_skins_and_cosmetics.md`](.agents/skills/kalyeah-3d-pipeline/references/modular_skins_and_cosmetics.md) |
| **Art Direction & Weapons** | [`valorant_texture_art_direction.md`](.agents/skills/kalyeah-3d-pipeline/references/valorant_texture_art_direction.md) · [`weapons_and_animation_pipeline.md`](.agents/skills/kalyeah-3d-pipeline/references/weapons_and_animation_pipeline.md) · [`unity_generic_animation_runtime.md`](.agents/skills/kalyeah-3d-pipeline/references/unity_generic_animation_runtime.md) · [`non_humanoid_constructs_pipeline.md`](.agents/skills/kalyeah-3d-pipeline/references/non_humanoid_constructs_pipeline.md) |
| **Environments & Unity URP** | [`environment_and_vista_pipeline.md`](.agents/skills/kalyeah-3d-pipeline/references/environment_and_vista_pipeline.md) · [`unity_urp_integration.md`](.agents/skills/kalyeah-3d-pipeline/references/unity_urp_integration.md) · [`lighting_and_urp_render_pipeline.md`](.agents/skills/kalyeah-3d-pipeline/references/lighting_and_urp_render_pipeline.md) · [`combat_gameplay_shaders_urp.md`](.agents/skills/kalyeah-3d-pipeline/references/combat_gameplay_shaders_urp.md) · [`vfx_ability_mesh_pipeline.md`](.agents/skills/kalyeah-3d-pipeline/references/vfx_ability_mesh_pipeline.md) |
| **Studio Ops, CI & Routing** | [`studio_ops_vcs_ci_handoff.md`](.agents/skills/kalyeah-3d-pipeline/references/studio_ops_vcs_ci_handoff.md) · [`studio_bible_routing.md`](.agents/skills/kalyeah-3d-pipeline/references/studio_bible_routing.md) |

### 9-Volume Peer-Verified AAA 3D Game Pipeline Bible (`research/aaa-3d-game-pipeline-bible/`)
- **[`00_MASTER_BIBLE_INDEX_AND_SYNTHESIS.md`](research/aaa-3d-game-pipeline-bible/00_MASTER_BIBLE_INDEX_AND_SYNTHESIS.md)** — Executive 4-tier budget matrix, cross-engine parity sheet & 20 cardinal laws.
- **[`KALYEAH_BLENDER_UNITY_AGENT_PLAYBOOK.md`](research/aaa-3d-game-pipeline-bible/KALYEAH_BLENDER_UNITY_AGENT_PLAYBOOK.md)** — Master `v4.0.0` Kalyeah execution companion linking all 21 scripts, 11 shaders & 17 references.
- **Volumes 01–08:** [East Asia Studios](research/aaa-3d-game-pipeline-bible/01_studio_case_studies_tencent_riot_asia.md) · [Western AAA & Indies](research/aaa-3d-game-pipeline-bible/02_studio_case_studies_western_aaa_and_indies.md) · [Character Retopo/UV/Lookdev](research/aaa-3d-game-pipeline-bible/03_character_retopo_uv_baking_texturing.md) · [Rigging & Skinning](research/aaa-3d-game-pipeline-bible/04_rigging_skinning_and_deformations.md) · [Gameplay Animation](research/aaa-3d-game-pipeline-bible/05_animation_gameplay_and_engine_integration.md) · [Weapons, Arenas & Foliage](research/aaa-3d-game-pipeline-bible/06_non_character_assets_weapons_props_environments.md) · [Stage Gates & 60 Anti-Patterns](research/aaa-3d-game-pipeline-bible/07_antipatterns_double_work_and_speed_systems.md) · [Mobile TBDR & LOD Strategy](research/aaa-3d-game-pipeline-bible/08_mobile_only_and_crossplatform_lod_strategy.md).

---

## Definition of Done (Every Shipped Asset)

1. **Frozen Contract & Gate 1.5:** `<asset>_contract.json` passes `asset_contract.schema.json`; 4-view `35°` A-pose orthos signed off before wrapping.
2. **Headless Blender QA Green:** `kalyeah_qa_gate.py` (or `kalyeah_env_qa_and_export.py`) returns `"pass": true` with `error_count == 0`, custom normals preserved across LODs/FBX, and `<= 2` SMRs on FBX round-trip.
3. **Closed-Loop Visual-Diff & CVD Proof:** `kalyeah_visual_diff_qa.py` passes Silhouette IoU (`>= 0.88`), aim-lane clearance (`<= 5.0%`), `420 px` phone readability, Rec.709 vertical value ramp, and Deuteranopia/Protanopia/Tritanopia Ally-vs-Enemy contrast.
4. **Headless Unity CI Green:** Asset adheres to `VAL-01` regex, canonical `Assets/Art/...` taxonomy, ASTC/6v6 memory tiers, and exits `0` in `KalyeahCIValidator.cs`.
