# KALYEAH — AI-Executable 3D Production Playbook v4.0 (Blender 5.2.2 LTS → Unity URP Flagship Mobile)

> **Purpose:** The locked, zero-assumption `v4.0.0` production specification for **Kalyeah** (**VALORANT art direction × Marvel Rivals 3P acrobatic gameplay**) targeting **Unity URP Flagship Mobile (Android / iOS)** using **Blender 5.2.2 LTS** and the complete 21-script, 17-reference automation suite in [`.agents/skills/kalyeah-3d-pipeline/`](../../.agents/skills/kalyeah-3d-pipeline/SKILL.md).
>
> **v4.0.0 Truth Lock:** Unifies every production gate and runtime contract under machine-readable [`kalyeah_spec.json`](../../.agents/skills/kalyeah-3d-pipeline/resources/kalyeah_spec.json) (`4.0.0`): mandatory **Phase 0 Principal Tech-Art Grill (Banks A–D + `asset_contract.schema.json`)**, **Gate 1.5 Concept-to-Ortho Accuracy Bridge**, **3 canonical archetype `.blend` templates** (`base_kid` `1.50 m`, `base_agile` `1.75 m`, `base_heavy` `2.02 m`), **62-bone Generic Master Skeleton** (`55–75` deform bones, child twist bones, `<= 12` dynamic springs), **2-SMR pre-export merge**, **11 SRP-Batcher `half` URP shaders**, **4 GB vs. 6–8 GB 6v6 memory & ASTC tiers** (with dedicated `2K ASTC 4×4` Lobby textures released on match load), **exact `128 px` Trim-Sheet V-bands**, **`4.5 m` min ceilings**, **`<= 16` Ring 2+3 vista draw calls**, **Closed-Loop NumPy Visual-Diff & CVD QA**, and **Headless Unity CI**.

---

## 1. The Kalyeah v4.0 Core Contract (Locked — Zero Ambiguity)

| Contract Parameter | Locked Kalyeah v4.0.0 Specification | Why It Matters |
| :--- | :--- | :--- |
| **Target Engine & Pipeline** | **Unity (2022 LTS / Unity 6)** — **URP Forward+** (Flagship 6–8 GB) / **URP Forward** (Low/Mid 4 GB); **SRP Batcher ON**, **Dynamic Batching OFF**, `RequireDepthTexture = OFF`, `RequireOpaqueTexture = OFF` | Eliminates TBDR extra render-pass stalls, preserves SRP Batcher across all 11 shaders, and sustains 60–120 FPS under thermal soak. |
| **Target Visual Tier** | **Flagship Mobile High-Craft** (*Wild Rift*, *VALORANT Mobile*, *Zenless Zone Zero* fidelity — **never low-poly mobile slop!**) | Console-grade readability on 6-inch screens via crisp Asaro planes, calibrated `_MAESMap` PBR, custom `half` Gradient-Lambert/Fresnel shading, and 2K flagship atlases. |
| **Camera & Combat Lens** | **3rd-Person Over-the-Shoulder (*Marvel Rivals*)** (`2.45 m` behind right shoulder, `FOV 65°`, `>= 3.0 m` camera-to-muzzle parallax convergence, Bayer 4×4 proximity hero dither) | Player stares at the hero's **BACK** for 95% of gameplay; rigs survive `175°` aerial swings, `125°` squats, and `30 m/s` dashes with `<= 5.0%` aim-lane intrusion. |
| **Canonical Archetypes** | `assets/templates/kalyeah_base_kid.blend` (`1.50 m`), `kalyeah_base_agile.blend` (`1.75 m`), `kalyeah_base_heavy.blend` (`2.02 m`) | Eliminates scratch-retopo drift; guarantees verified Tindall facial loops, acrobatic 3-loop joints, hitbox parity, and instant shared-rig drop-in. |
| **Runtime Rig Architecture** | **Unity Generic Rig** (`35°` relaxed A-pose) on shared 62-bone Master Skeleton (`55–75` LOD0) with **child twist bones** *(Humanoid used ONLY offline for retargeting!)* | Native A-pose bind, **30%–50% cheaper mobile CPU skinning**, working `-0.50` / `+0.50` child twist bones, and Animation Rigging Foot/Hand/Aim IK. |
| **Skinned Mesh Draw Calls** | Author cleanly in 6–8 modular Blender meshes → **auto-merge at export into MAX 2 `SkinnedMeshRenderer`s** (`SK_Hero_Body` + `SK_Hero_GearHair`, `<= 2` opaque gameplay materials) | Cuts 6v6 character draw calls from `96` down to **`24`** while isolating facial BlendShapes exclusively onto `SK_Hero_Body` (`Blend Shape Normals = Import`). |
| **Units, Axes & Axis-Bake** | Blender `1 BU = 1 m`, Z-up, facing `-Y`, pivot `(0,0,0)` (Weapons grip-at-origin); Blender FBX `bake_space_transform = False` on Armatures (`True` on Static Env/Props); **Unity `ModelImporter.bakeAxisConversion = true`**; **OpenGL `+Y` normals** | Produces clean `[1,1,1]` scales, `0°` root rotations, intact custom normals, and zero Y-flip shading inversions in Unity Left-Handed Y-up `+Z` space. |
| **ASTC & Cross-Tier Strategy** | **Strategy A+** (ONE Flagship `LOD0` + Showcase Locker Rig): **Flagship Gameplay (6–8 GB):** `2K` Body / `1K–2K` GearHair (`ASTC 4×4` N, `ASTC 5×5` Base/`_MAESMap`, `HD_Gameplay`); **Low/Mid Gameplay (4 GB):** `1K ASTC 6×6` (`SD_Gameplay` Addressables); **Lobby Showcase:** dedicated **`2K ASTC 4×4`** (`Lobby_Showcase`), **released on match load!** | Zero double-modeling between Hero Select and Match while protecting 4 GB Android devices from the `900 MB–1.4 GB` OOM cliff during 6v6 matches. |

---

## 2. Complete 11-Shader Unity URP Mobile Suite (`half` / FP16, 100% SRP-Batcher Safe)

Every shader in Kalyeah `v4.0.0` compiles strictly in `half` (FP16) precision, enforces `isReadable = false`, bans `MaterialPropertyBlock` (using **Unity 6.3+ 32-bit `Renderer.SetShaderUserValue` RSUV bit-packing** or a pre-allocated **24-material Team Pool**), and writes custom `ShadowCaster` and `DepthOnly` passes sharing an identical `UnityPerMaterial` CBUFFER (**never** `UsePass "URP/Lit/..."`, which breaks SRP Batching!).

| # | URP Shader / Pass | Primary Role & Mobile TBDR Guarantees | Source Reference |
| :-: | :--- | :--- | :--- |
| **1** | `Kalyeah_StylizedHero_URP.shader` | **Hero Body & GearHair (3 samples):** `_BaseMap` (`[38, 235]` sRGB), OpenGL `+Y` `_BumpMap`, Linear `_MAESMap` (`R=AO`, `G=Smoothness=1-Rough`, `B=Metallic`, `A=UltGlow`), Gradient Lambert, `GlossyEnvironmentReflection` (prevents dark bare metals), AO-masked Fresnel rim, `_FORWARD_PLUS`, `MixFog`, RSUV, optional `Cull Off` on GearHair. | `unity_urp_integration.md` |
| **2** | `Kalyeah_Hero_Cloak_URP.shader` | **Invisibility / Stealth Swap:** Dedicated cloak shader with `ZWrite On` depth pre-pass preventing ugly internal TBDR limb overdraw. | `combat_gameplay_shaders_urp.md` |
| **3** | `Kalyeah_Hero_Dissolve_URP.shader` | **Death Dissolve Swap:** Isolates `clip()` / alpha-discard strictly onto dying heroes so living heroes stay 100% opaque (preserving Apple HSR, ARM Mali FPK & Adreno LRZ). | `combat_gameplay_shaders_urp.md` |
| **4** | `Kalyeah_Env_TrimSheet_URP.shader` | **Ring-1 Static Architecture:** Master Trim-Sheet shader with Gradient Lambert, `_MAESMap`, `LIGHTMAP_ON`, `SHADOWS_SHADOWMASK`, Box-Projected Reflection Probes & unified `MixFog`. | `unity_urp_integration.md` |
| **5** | `Kalyeah_Env_TriVertexBlend_URP.shader` | **Ring-1 Mobile Ground:** 3-surface `VC.R/G/B` vertex blend (`Dirt/Sand`, `Grass/Brick`, `Wet Puddle` `0.90` smoothness) with normal maps, Reflection Probes, `SHADOWS_SHADOWMASK`, GPU Instancing & `MixFog`. | `unity_urp_integration.md` |
| **6** | `Kalyeah_Foliage_WindCard_URP.shader` | **Tight-Cut Foliage Cards:** Vertex-color wind (`R=phase`, `G=flutter`, `B=sway`, `A=canopy AO`), wind-synced `ShadowCaster`/`DepthOnly`, `shadowCoord`, `VFACE` normal flip, `#pragma multi_compile_instancing` & `MixFog`. | `unity_urp_integration.md` |
| **7** | `Kalyeah_StylizedWater_URP.shader` | **Stylized Arena Water:** Depth-tinted stylized water with vertex-color shore foam, zero `_CameraDepthTexture` dependency & unified `MixFog`. | `unity_urp_integration.md` |
| **8** | `Kalyeah_Vista_UnlitFog_URP.shader` | **Ring-2 / Ring-3 Distant Vistas:** Zero-lighting unlit horizon shader reading vertex-color height (`VC.R`) & radial parallax fog (`VC.G`) synced to Ring-1 global fog. | `unity_urp_integration.md` |
| **9** | `Kalyeah_Decal_Mesh_URP.shader` | **Floating Mesh Decals:** `Offset -1, -1`, `ZWrite Off`, `CastShadows = OFF` — **explicitly bans URP DBuffer Decals** on mobile TBDR. | `unity_urp_integration.md` |
| **10** | `Kalyeah_SmearArc_Unlit_URP.shader` | **Melee Smear Arcs:** `40–80` tri curved UV-scrolling smear meshes parented to `socket_hand_R/L` with `COLOR` vertex fade/taper (0 motion-blur cost). | `unity_urp_integration.md` |
| **11** | `Kalyeah_VFX_Uber_URP.shader` | **Unified 3D Ability VFX:** SRP-Batcher uber shader for beams, energy shields/domes, polar-UV shockwave/AoE telegraphs, projectiles & `4×4`/`8×8` flipbooks (`<= 2–3×` 6v6 Ult overdraw; bans depth soft-particles on Low/Mid). | `vfx_ability_mesh_pipeline.md` |

> **Supporting Runtime Graphics Modules:** `Kalyeah_CombatStates_RendererFeature.cs` (quarter-res stencil+dilation Colorblind Ally/Enemy Outlines & Teammate/Recon X-Ray), `KalyeahShaderVariantStripper.cs` (`IPreprocessShaders`), Unity 6 `GraphicsStateCollection` PSO warmup, and optional `Kalyeah_Hero_ChromaTint_URP` RGBA Zone-Mask material instances (`10 KB` chromas without duplicating `2K` VRAM).

---

## 3. Kalyeah v4.0 Flagship Mobile Budgets, Arena Metrics & 6v6 Memory

### 3.1 Hero Characters (6v6 Sustained 60–120 FPS)

| Metric | **LOD0 (Flagship / Self-Hero / Locker)** | **LOD1 (Mid Android / Enemies 10–25 m)** | **LOD2 (Budget Android / Far >25 m)** |
| :--- | :---: | :---: | :---: |
| **Triangles** | **`18k–24k`** *(`14k–18k` `base_kid`)* | **`10k–13k`** (`~50%`) | **`5k–6.5k`** (`~25%`) |
| **Exported SMRs / Materials** | **`2` SMRs / `<= 2` Opaque Materials** (`SK_Hero_Body`, `SK_Hero_GearHair`) | **`2`** | **`1–2`** |
| **Gameplay ASTC** | **Flagship (6–8 GB):** `2K` Body / `1K–2K` Gear (`ASTC 4×4` N, `5×5` Base/`_MAESMap`)<br>**Low/Mid (4 GB):** `1K ASTC 6×6` (`SD_Gameplay` Addressables) | `1K` (`5×5` N / `6×6` Base+MAES) | `512²` (`6×6` N / `6×6–8×8` Base+MAES) |
| **Lobby Showcase ASTC** | Dedicated **`2K ASTC 4×4`** (`Lobby_Showcase`) — **released on match load!** | N/A | N/A |
| **Deform Bones & Weights** | **`55–75` bones** (canonical **`62`**), **`<= 4` weights** | **`<= 55` bones**, **`<= 4` weights** | **`<= 32` bones**, strict **`<= 2` weights** |
| **Dynamic Springs (`Magica Cloth 2`)** | **`<= 12` spring bones** *(+ `timeScale=0` hitstop freeze hook)* | **`<= 6` spring bones** | **`0` spring bones** |
| **Facial Rig** | Jaw + Eyes (+ optional Eyelid bones) + **16 L/R & viseme morphs** (`SK_Hero_Body` ONLY; progressive `Blink_Half → Blink_Full`) | Jaw + Eye bones (`0` morphs) | Static head (`0` morphs) |

### 3.2 Canonical Archetypes, 3P Allocation & Aim-Lane Clearance
- **3 Canonical Archetype Proportions:** `base_kid` (`1.50 m`, `5.5–6.0` heads, `14k–18k` LOD0), `base_agile` (`1.75 m`, `7.0–7.5` heads, `18k–24k` LOD0), `base_heavy` (`2.02 m`, `7.5–8.0` heads, `18k–24k` LOD0) — each locked to Crit/Body hurtbox capsules and maximum hat/cape/pauldron silhouette overhang tolerances.
- **3P Back-First Budget:** Head + Face + Back Hair (`80–100%` H) = `35%–42%` tris (`1.5–1.85×` Face TD, `1.2–1.6×` Back-Hair TD, `60–75%` spherical dome normals, V-rectified UV strips). Upper Torso + Shoulders + Back Cape (`50–80%` H) = `28%–34%` tris.
- **Right-Shoulder Aim-Lane Clearance:** Keep `X = +0.18..+0.35 m`, `Z = 74%–94%` H clear (`<= 5.0%` quantitative reticle intrusion verified by `kalyeah_visual_diff_qa.py`).
- **Weapon vs. Hero Sockets:** Move `socket_weapon_muzzle` cleanly onto **Weapons** (`weapon_skeleton_contract`: `wpn_root/slide/mag/trigger/core` + `socket_muzzle`, `socket_grip_L`, `socket_shell_eject`, `socket_holster`, `socket_ads_eye`). Every Hero skeleton carries 6 universal body sockets (`socket_hand_R/L`, `socket_chest`, `socket_head`, `socket_back`, `socket_feet`).

### 3.3 Non-Character Assets, Arena Metrics & Exact `128 px` Trim-Sheet V-Bands
- **3P Weapons & Gadgets:** Weapons `3.5k–8k` tris (`1` mat, `1024²`, grip-at-origin `(0,0,0)`, off-hand `TwoBoneIKConstraint` to `socket_grip_L`); Throwables/Micro-Gadgets `800–2,500` tris (`512²`).
- **Non-Humanoid Constructs (`--mode construct`):** Micro deployables `1.5k–4k` tris (`512²`); Turrets/Drones/Pets `4k–10k` tris (`1024²`, single-axis `root→base→yaw→pitch→recoil→socket_muzzle` or quadruped rig); Mechs/Large Summons `18k–26k` tris (`2048²`).
- **Modular Arenas & Level Metrics:** `4.0 m` integer grid; `>= 4.0 m` corridors; **`>= 4.5 m` min ceiling height (`4.5–6.0 m` interiors)**; `2.4 × 3.2 m` doorways; mixed-height cover (`1.15 m` low / `1.60 m` mid / `2.25 m` full); `12–20 m` aerial airspace; calm Ring-1 albedo `[45, 165]` sRGB (HSV sat `<= 0.45`); multi-hull doorway-safe `UBX_`/`UCX_` + stair ramp wedges; watertight pre-fractured prefab-swap `_Breakable` cover with `NavMeshObstacle(Carve = true)` and `OccluderStatic = false`.
- **Distant Vistas (Ring 2 + Ring 3):** **`<= 16` combined draw calls** (`6–12` Ring-2 skyline shells + `2–4` Ring-3 concentric horizon strips), `0` colliders, `0` shadow casters, accurate `0.55–0.85` depth-parallax vertex haze synced to Ring-1 global fog.
- **2048 px Master Trim-Sheet Exact `128 px` V-Bands** *(zero ASTC/mip-level bleed)*:
  - **Band 0 (Walls/Floors):** `V = 0.0000–0.5000` (`0–1024 px`, `2.00 m` @ `512 px/m`)
  - **Band 1 (Cornices/Bevels):** `V = 0.5000–0.6875` (`1024–1408 px`, `0.75 m`)
  - **Band 2 (Metal/Rails/Pipes):** `V = 0.6875–0.8750` (`1408–1792 px`, `0.75 m`)
  - **Band 3 (Stripes/Signage):** `V = 0.8750–1.0000` (`1792–2048 px`, `0.50 m`)

### 3.4 6v6 Mobile Match Memory Ceilings (Itemized in `kalyeah_spec.json`)
- **4 GB Low/Mid Tier (`URP_Forward`, `SD_Gameplay`):** **`<= 950 MB`** total app footprint against the `900 MB–1.4 GB` OS OOM cliff (`streamingMipmapsMemoryBudget = 256 MB`, 12 heroes = `84 MB` textures + `48 MB` meshes/anims).
- **6–8 GB Flagship Tier (`URP_ForwardPlus`, `HD_Gameplay`):** **`<= 1,650 MB`** total app footprint (`streamingMipmapsMemoryBudget = 512 MB`, 12 heroes = `292 MB` textures + `64 MB` meshes/anims).
- **Lobby Release Law:** `Lobby_Showcase` (`2K ASTC 4×4`) Addressables group is **strictly unloaded before match assets stream in**.

---

## 4. The End-to-End v4.0 AI-Executable Pipeline (Blender 5.2.2 LTS → Unity CI)

1. **Phase 0 — Principal Tech-Art Grill (Hard Stop):** Inspect the reference (`read_file`), run 10–20 surgical questions from **Banks A–D** (`grill_interview_protocol.md`), and freeze `<asset>_contract.json` validated against `resources/schemas/asset_contract.schema.json`.
2. **Gate 1.5 — Concept-to-Ortho Accuracy Bridge (`concept_to_3d_accuracy_bridge.md`):** Convert any 3/4 perspective splash art into a de-distorted **4-view neutral `35°` A-pose bare-body + clothed ortho turnaround**. Sculpt the high-poly by hand from the canonical template (Kalyeah uses no image-to-3D). Run `kalyeah_prep_highpoly.py` on any imported sculpt to auto-orient `-Y`, ground `Z = 0`, weld doubles, scale to archetype height (`1.50/1.75/2.02 m`), and emit landmark anchors.
3. **Stage 1–2 — Canonical Template Wrap & Modular Authoring:** Run `kalyeah_wrap_template.py` against `assets/templates/kalyeah_base_{kid,agile,heavy}.blend` (warping mesh, Armature edit-bones, VFX sockets, and Jacobian shape keys with mouth-bag/eyeball/finger BVH exclusion masks and volume-preserving Taubin smoothing). Build modular gear (`kalyeah_modular_gear_rig.py` Strip-and-Seal + zero-bleed `def_cape_*` skinning), pack zone-weighted UVs (`kalyeah_uv_td_pack.py`), apply hair dome normals (`kalyeah_hair_normals_uv.py`), and verify progressive facial morphs (`kalyeah_facial_blendshapes.py`).
4. **Stage 3 — Metallic-Safe Smooth-Cage Cycles Bake + NumPy Synth (`kalyeah_bake_and_synth.py`):** Assert `100%` Hard-Edge ↔ UV-Seam; bake Base Color via temporary Emission bypass so **`Metallic = 1.0` bare metals retain non-black sRGB albedo**; hide all non-active cages during AO/Normal/Emissive passes; enforce `bk.margin = pad_px` + vectorized NumPy Voronoi dilation (`< 1 s` @ 2K); bake real `_MAESMap.A` Emissive, `<= 0.45` calm-env saturation, and `±1 LSB` TPDF OpenGL `+Y` normals.
5. **Stage 4 — Generic Retargeting, 240f Acrobatic ROM & Clip QA:** Retarget Mixamo/Cascadeur clips via `kalyeah_anim_retarget.py` (T→`35°` A-pose delta, vertical-bob-safe `in_place`, child/sibling swing-twist math, 30 fingers, `--manifest` batch mode, `--events-out` `AE_*` sidecar), run `kalyeah_rom_channelbags.py` (Action Channelbags + BVH cloth poke-through telemetry), and validate with `kalyeah_anim_qa.py`.
6. **Stage 5–6 — Custom-Normal LODs, QA Gate, 2-SMR Export, Closed-Loop Visual-Diff & Unity CI:**
   - Generate `_LOD1` (`<= 55` bones, `<= 6` springs) and `_LOD2` (`<= 32` bones, `0` springs, `<= 2` weights) via `kalyeah_lod_generator.py` preserving custom normals via `DATA_TRANSFER(CUSTOM_NORMAL)`.
   - Pass `kalyeah_qa_gate.py --contract <asset>_contract.json` (`error_count == 0`, `VAL-01` regex).
   - Export via `kalyeah_export_unity.py` (strict `<= 2` SMRs, unified UVs, `EMPTY` sockets, hardened FBX round-trip check, 6-Camera Visual Truth Sheet).
   - Pass **`kalyeah_visual_diff_qa.py`** (Silhouette IoU `>= 0.88`, Contour Chamfer `<= 2.5% H` / Hausdorff `<= 6.5% H`, 3D anthropometry, aim-lane intrusion `<= 5.0%`, true `420 px` + 2 px blur mobile preview, Rec.709 vertical value slope, `>= 15%` zone grayscale delta, Brettel/Viénot Deuteranopia/Protanopia/Tritanopia CVD Ally-vs-Enemy contrast gate).
   - Import into Unity via hardened `KalyeahAssetPostprocessor.cs` (`UBX_`/`USP_`/`UCX_` collider conversion, preserved `UVMap_Lightmap`, exposed `Optimize Game Objects` transforms, ASTC tiers, auto material wiring) and pass headless **`KalyeahCIValidator.cs`** (`-batchmode -nographics -quit -executeMethod`).

---

## 5. Complete v4.0 Companion Executable Inventory (21 Scripts, 17 References, 3 Templates & 3 Schemas)

### 5.1 Core Manifest, Templates, Schemas & Recipes
- **Agent Skill Router:** [`.agents/skills/kalyeah-3d-pipeline/SKILL.md`](../../.agents/skills/kalyeah-3d-pipeline/SKILL.md)
- **Machine-Readable Contract (`v4.0.0`):** [`resources/kalyeah_spec.json`](../../.agents/skills/kalyeah-3d-pipeline/resources/kalyeah_spec.json)
- **JSON Schemas:** [`asset_contract.schema.json`](../../.agents/skills/kalyeah-3d-pipeline/resources/schemas/asset_contract.schema.json) · [`archetype_template.schema.json`](../../.agents/skills/kalyeah-3d-pipeline/resources/schemas/archetype_template.schema.json) · [`bake_zones.schema.json`](../../.agents/skills/kalyeah-3d-pipeline/resources/schemas/bake_zones.schema.json)
- **Canonical Archetype Templates:** `assets/templates/kalyeah_base_kid.blend` (`1.50 m`) · `assets/templates/kalyeah_base_agile.blend` (`1.75 m`) · `assets/templates/kalyeah_base_heavy.blend` (`2.02 m`)
- **Declarative JSON Examples:** [`hero_recipe_example.json`](../../.agents/skills/kalyeah-3d-pipeline/examples/hero_recipe_example.json) · [`hero_contract_example.json`](../../.agents/skills/kalyeah-3d-pipeline/examples/hero_contract_example.json) · [`weapon_recipe_example.json`](../../.agents/skills/kalyeah-3d-pipeline/examples/weapon_recipe_example.json) · [`anim_manifest_example.json`](../../.agents/skills/kalyeah-3d-pipeline/examples/anim_manifest_example.json) · [`arena_vista_recipe_example.json`](../../.agents/skills/kalyeah-3d-pipeline/examples/arena_vista_recipe_example.json) · [`vfx_foliage_breakable_recipes.json`](../../.agents/skills/kalyeah-3d-pipeline/examples/vfx_foliage_breakable_recipes.json)

### 5.2 Complete 21-Script Blender 5.2.2 LTS Automation Suite (`scripts/`)
1. [`kalyeah_template_rig_builder.py`](../../.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_template_rig_builder.py) — Canonical `base_{kid,agile,heavy}.blend` 62-bone Generic DEF + 16-morph template generator
2. [`kalyeah_prep_highpoly.py`](../../.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_prep_highpoly.py) — Gate 1.5 sculpt intake: orient `-Y`, ground `Z=0`, weld, scale-normalize & landmark anchor emitter
3. [`kalyeah_wrap_template.py`](../../.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_wrap_template.py) — Biharmonic RBF mesh/armature/socket warp + Jacobian morphs + exclusion BVH + Taubin smooth
4. [`kalyeah_modular_gear_rig.py`](../../.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_modular_gear_rig.py) — Strip-and-Seal, role-based skinning (`0.0` leg→cape bleed) & VFX `socket_*` parenting
5. [`kalyeah_uv_td_pack.py`](../../.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_uv_td_pack.py) — Hard-Edge↔UV-Seam sync, zone-weighted TD, `+1.0 U` mirror stack, `128 px` trim bands & weapon camo U
6. [`kalyeah_hair_normals_uv.py`](../../.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_hair_normals_uv.py) — Spherical dome `DATA_TRANSFER` custom normals (`60–75%`), V-rectified strips & root-to-tip VC
7. [`kalyeah_facial_blendshapes.py`](../../.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_facial_blendshapes.py) — Jacobian morph transfer, L/R splitting & progressive `Blink_Half → Blink_Full` cornea-clearance check
8. [`kalyeah_bake_and_synth.py`](../../.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_bake_and_synth.py) — Metallic-safe Emission albedo bake, isolated smooth cage, multi-slot `--preset-overrides`, NumPy Voronoi & `_MAESMap` synth
9. [`kalyeah_hardsurface_weapon_prep.py`](../../.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_hardsurface_weapon_prep.py) — 1-seg FWN, exploded bake toggle, weapon skeleton (`socket_muzzle/grip_L`) & `--build-vfx` smear/ring/beam builder
10. [`kalyeah_anim_retarget.py`](../../.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_anim_retarget.py) — Channelbags retargeter (T→`35°` A-pose delta, bob-safe `in_place`, swing-twist, 30 fingers, `--manifest`, `AE_*` sidecar)
11. [`kalyeah_rom_channelbags.py`](../../.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_rom_channelbags.py) — Channelbags 240-frame acrobatic ROM generator + BVH cloth poke-through & stretch telemetry
12. [`kalyeah_anim_qa.py`](../../.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_anim_qa.py) — Headless animation clip QA (`> 150°` gimbal jumps, loop seams, scale drift, `AE_*` sidecar)
13. [`kalyeah_lod_generator.py`](../../.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_lod_generator.py) — Custom-normal-preserving `_LOD1` (`<= 55` bones, `<= 6` springs) & `_LOD2` (`<= 32` bones, `0` springs, `<= 2` weights)
14. [`kalyeah_qa_gate.py`](../../.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_qa_gate.py) — Full `kalyeah_spec.json` + `--contract` QA gate (`hero`, `weapon`, `prop`, `construct` + `VAL-01` regex)
15. [`kalyeah_visual_diff_qa.py`](../../.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_visual_diff_qa.py) — Closed-loop NumPy Silhouette IoU (`>= 0.88`), Hausdorff diff, `420 px` blur, Rec.709 value slope & Brettel/Viénot CVD QA
16. [`kalyeah_export_unity.py`](../../.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_export_unity.py) — Custom-normal-safe triangulation, strict 2-SMR merge, hardened FBX round-trip & 6-Camera Visual Truth Sheet
17. [`kalyeah_env_qa_and_export.py`](../../.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_env_qa_and_export.py) — `4 m` grid / `4.5 m` ceiling QA, O(N) Z-fighting, `UV1` Lightmap, doorway-safe `UBX_`/`UCX_`, FWN static LODs & FBX round-trip
18. [`kalyeah_vista_builder.py`](../../.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_vista_builder.py) — Declarative Ring-2 non-overlapping skyline (`6–12` draws) & Ring-3 radial depth-parallax (`2–4` draws, `<= 16` combined)
19. [`kalyeah_foliage_prep.py`](../../.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_foliage_prep.py) — Leaf-card alpha coverage (`< 20%` dead alpha), canopy dome normals & vertex-color wind baker
20. [`kalyeah_env_terrain_breakable.py`](../../.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_env_terrain_breakable.py) — Ground tri-vertex & water VC bakers, manifold `_Breakable` pre-fracture debris & `--qa-vfx` polar-UV validator
21. [`kalyeah_hero_pipeline.py`](../../.agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_hero_pipeline.py) — Declarative master hero orchestrator chaining prep → export with wired checkpoints & `--dry-run`

### 5.3 Complete 17-Reference Technical Library (`references/`)
- **Gates, Art & Characters:** [`grill_interview_protocol.md`](../../.agents/skills/kalyeah-3d-pipeline/references/grill_interview_protocol.md) · [`concept_to_3d_accuracy_bridge.md`](../../.agents/skills/kalyeah-3d-pipeline/references/concept_to_3d_accuracy_bridge.md) · [`hero_archetypes_and_hitboxes.md`](../../.agents/skills/kalyeah-3d-pipeline/references/hero_archetypes_and_hitboxes.md) · [`valorant_texture_art_direction.md`](../../.agents/skills/kalyeah-3d-pipeline/references/valorant_texture_art_direction.md) · [`facial_and_eye_pipeline.md`](../../.agents/skills/kalyeah-3d-pipeline/references/facial_and_eye_pipeline.md) · [`hair_and_secondary_dynamics.md`](../../.agents/skills/kalyeah-3d-pipeline/references/hair_and_secondary_dynamics.md) · [`modular_skins_and_cosmetics.md`](../../.agents/skills/kalyeah-3d-pipeline/references/modular_skins_and_cosmetics.md)
- **Rigging, Weapons, Animation & Constructs:** [`unity_generic_animation_runtime.md`](../../.agents/skills/kalyeah-3d-pipeline/references/unity_generic_animation_runtime.md) · [`weapons_and_animation_pipeline.md`](../../.agents/skills/kalyeah-3d-pipeline/references/weapons_and_animation_pipeline.md) · [`non_humanoid_constructs_pipeline.md`](../../.agents/skills/kalyeah-3d-pipeline/references/non_humanoid_constructs_pipeline.md)
- **Arenas, Unity URP Graphics, VFX & Studio Ops:** [`environment_and_vista_pipeline.md`](../../.agents/skills/kalyeah-3d-pipeline/references/environment_and_vista_pipeline.md) · [`lighting_and_urp_render_pipeline.md`](../../.agents/skills/kalyeah-3d-pipeline/references/lighting_and_urp_render_pipeline.md) · [`unity_urp_integration.md`](../../.agents/skills/kalyeah-3d-pipeline/references/unity_urp_integration.md) · [`combat_gameplay_shaders_urp.md`](../../.agents/skills/kalyeah-3d-pipeline/references/combat_gameplay_shaders_urp.md) · [`vfx_ability_mesh_pipeline.md`](../../.agents/skills/kalyeah-3d-pipeline/references/vfx_ability_mesh_pipeline.md) · [`studio_ops_vcs_ci_handoff.md`](../../.agents/skills/kalyeah-3d-pipeline/references/studio_ops_vcs_ci_handoff.md) · [`studio_bible_routing.md`](../../.agents/skills/kalyeah-3d-pipeline/references/studio_bible_routing.md)
