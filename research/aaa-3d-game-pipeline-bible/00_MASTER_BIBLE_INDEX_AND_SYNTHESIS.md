# The AAA & Veteran Indie 3D Game Asset Production Bible (Master Index & Executive Synthesis)

> **Scope & Corpus:** A **9-volume** peer-verified technical engineering bible (**8 core AAA & Indie research volumes — 849.7 KB / 6,203 lines — plus Vol. 09: the Kalyeah v4.0 AI-Executable Companion Playbook & `kalyeah-3d-pipeline` v4.0.0 suite**) documenting how top global AAA studios and tenured veteran indie teams build 3D game-ready assets end-to-end—from concept brief and greybox proxy through sculpting, retopology, UVs, MikkTSpace baking, PBR/NPR shading, rigging, skinning, gameplay animation, weapons, modular environments, foliage, destructibles, automated CI validation, outsource operations, 2025–2026 AI 3D realities, mobile/cross-platform TBDR scaling, and live Blender 5.2.2 LTS → Unity URP Mobile execution.
>
> **Epistemic Tagging Standard:** Every quantitative benchmark across all 9 volumes is tagged explicitly so documented facts never blur with general estimates:
> - **`[Doc]` (`[Documented Studio Spec]`)** — Verified from official GDC/SIGGRAPH/CEDEC talks, studio engineering blogs, or official engine/GPU vendor documentation.
> - **`[Observed]` (`[Observed Breakdown / Community Spec]`)** — Derived from third-party frame captures, artist breakdowns, or technical inspections where internal caps remain NDA.
> - **`[Range]` (`[Typical Industry Range]`)** — Production-verified operating benchmarks calibrated across camera distance, genre, target FPS, and hardware floor.

---

## 1. Complete Chapter Directory, Rapid Lookup & Role-Based Reading Tracks

### 1.1 Nine-Volume Verified Directory + Kalyeah v4.0 Executable Companion

| Vol. | Chapter & Link | Size | Core Technical Territory |
| :---: | :--- | :---: | :--- |
| **01** | [**Studio Case Studies: East Asia & Cross-Platform**](./01_studio_case_studies_tencent_riot_asia.md) | 86.1 KB<br>541 lines | Tencent (TiMi `Mythal` GDC 2023, GiiNEX, MotorNerve, Delta Force; LightSpeed UE5 Mobile ML; MoreFun UE 4.26 Vulkan RT), Game Science (*Black Myth: Wukong* 5M–50M scans $\to$ Nanite), Riot (*LoL*/*Wild Rift* dual models, *VALORANT* MAER & Gradient Lambert, *2XKO*), HoYoverse & Kuro (Face SDF, `_LightMap`, custom normals, 5–7 archetypes), Capcom (RE Engine/REX, 310-cam scans, `.mdf2`, Yuremono). |
| **02** | [**Studio Case Studies: Western AAA & Veteran Indies**](./02_studio_case_studies_western_aaa_and_indies.md) | 87.8 KB<br>592 lines | 9 Western AAA benchmarks (Blizzard *Overwatch* 30K/30MB spec, Naughty Dog zero-cut parity & systemic facial, Sony Santa Monica, Insomniac *Spider-Man*/ZivaRT, Epic *Fortnite*/MetaHuman, Valve *TF2*/*Dota 2*/*Alyx*, Guerrilla *Horizon*, CDPR *Cyberpunk* Garment Support/JALI, Larian *BG3*) + 10 high-craft Indie/AA teams (*Supergiant*, *Motion Twin*, *Iron Gate*, *Ghost Ship*, *Ember Lab*, *BlueTwelve*, *Sloclap*, *Sandfall*, *Keen*, *Slavic Magic*) + 4-Tier Budget Matrix. |
| **03** | [**Character Modeling, Retopo, UVs, Baking & Lookdev**](./03_character_retopo_uv_baking_texturing.md) | 109.6 KB<br>772 lines | 30°–45° A-pose proxy gates, MD flat-pattern UV-transfer retopo, Brian Tindall (*The Art of Moving Points*) facial & 3-loop/kite-diamond joint topology, synchronized MikkTSpace baking (`Hard-Edge = UV Seam`, `+1.0 U` mirroring, `Min Gutter >= 2× Padding`), Dual-Mesh vs. UE5 Single-Mesh Opaque Eye parallax, Marmoset Baker vs. Material `Flip Y`, PBR clamping, ORM `5:6:5` packing, Unity URP vs. HDRP split. |
| **04** | [**Game-Ready Rigging, Skinning & Deformations**](./04_rigging_skinning_and_deformations.md) | 117.0 KB<br>944 lines | Two-Rig Architecture (Control Rig $\to$ clean DEF skeleton), Maya `[S]*[RO]*[R]*[JO]*[IS]*[T]` & SSC trap, LRA & gimbal-safe rotation orders, LBS `r|cos(theta/2)|` collapse & quaternion Swing-Twist C++ math, UE5 `FRBFParams`, PSD, DQS (Kavan 2008), UE5 ML Deformer, 2/4/8 skin budgets (`MaxBonesPerVertex`), 240f Extreme ROM, Naughty Dog/MetaHuman RigLogic DNA (LOD0 669 morphs $\to$ LOD1–7 0 morphs), KawaiiPhysics/Chaos Cloth, Bone-LOD. |
| **05** | [**Gameplay Animation, Mocap & Engine Integration**](./05_animation_gameplay_and_engine_integration.md) | 100.6 KB<br>765 lines | Game-vs-film timing inversion, exact 60fps Startup/Active/Recovery/Cancel frames & hitstop budgets (*SF6* `8/12/15f`), 1P/3P dual rigs & 144Hz smear/TAA traps, Root Motion vs. Hybrid + Motion Warping, Sync Groups, Distance Matching, Inertialization & Dead Blending, Motion Matching (GASP), Local vs. post-additive Mesh-Space Additive math, Butterworth mocap cleanup, `0..N-1` vs. UE5 `N+1` loop seam + infinity tangents, ACL, URO & GPU VAT. |
| **06** | [**Non-Character Assets: Weapons, Envs, Foliage & More**](./06_non_character_assets_weapons_props_environments.md) | 114.1 KB<br>787 lines | 5-track non-character routing: 1P/3P FPS weapons (Magpul M-LOK `40 mm` pitch, camera-weighted TD), modular architecture (1-seg chamfer FWN + 3-Pillar Trim Sheets/HeightLerp/Decals), foliage overdraw warfare + dome normals + `ORS` packing + Pivot Painter 2.0 + Octahedral Impostors, LOD/Nanite/VSM/UV2 lightmaps, `UBX`/`USP`/`UCP`/`UCX` collision, vehicles, quadrupeds/feathers, Houdini/Chaos watertight pre-fracture (`inside`/`outside`). |
| **07** | [**Systematic Workflow, 60 Anti-Patterns & Speed Systems**](./07_antipatterns_double_work_and_speed_systems.md) | 144.0 KB<br>1,040 lines | Dependency-locked 5-Gate workflow (`1x -> 100x+`, $45k pauldron cost audit, parallel proxy drop-in), **60 numbered "DO NOT DO" entries (`AP-01`–`AP-60`)**, modular cosmetics (`SetLeaderPoseComponent` / `CopyPoseFromMesh` / UE5 Mutable, Faceform Wrap/ZWrap, Substance Anchor Points & `.spsm`/`.spmsk`, OpenUSD/OFPA), **24-Rule Validator (`VAL-01`–`VAL-24`)** + Python/Perforce `p4 typemap`/UE5 CI blueprint, 8-Part Outsource Spec Pack, 2025–2026 AI Cleanup Tax audit. |
| **08** | [**Mobile-Only & Cross-Platform LOD Architecture**](./08_mobile_only_and_crossplatform_lod_strategy.md) | 90.5 KB<br>762 lines | TBDR silicon physics (Apple 32×32 HSR, ARM Mali 16×16 Early-ZS/FPK/AFBC/TE, Adreno FlexRender/LRZ/UBWC), 2×2 pixel quad 75% waste math, thermal soak cliff, ASTC `4×4–12×12` & store caps (Google Play 200 MB AAB/PAD; Apple 4 GB bundle/500 MB `__TEXT`), ACL Samsung S8 benchmarks, Unity 6.3+ RSUV, **4-Strategy Cross-Platform Verdict** + cook-time `[ConsoleVariables]` & Unity postprocessor automation. |
| **09** | [**Kalyeah v4.0 AI-Executable Production Playbook**](./KALYEAH_BLENDER_UNITY_AGENT_PLAYBOOK.md) | `v4.0.0`<br>Executable | Locked *VALORANT* × *Marvel Rivals* Unity URP Flagship Mobile contract (`4.5 m` min ceiling, `<= 16` Ring 2+3 vista draw calls, `55–75` Generic deform bones / `62` canonical, `<= 12` springs, `128 px` Trim-Sheet V-bands, Flagship/SD/Lobby ASTC split), Phase 0 Grill → Gate 1.5 → 6-stage pipeline, **21 Blender 5.2.2 LTS scripts** & **11 SRP-Batcher URP shaders**. |
| **Skill** | [**Kalyeah 3D Pipeline Companion Suite (`kalyeah-3d-pipeline` v4.0.0)**](../../.agents/skills/kalyeah-3d-pipeline/SKILL.md) | 21 Scripts<br>17 Refs | Machine-readable [`kalyeah_spec.json`](../../.agents/skills/kalyeah-3d-pipeline/resources/kalyeah_spec.json) (`v4.0.0`), 3 JSON schemas (`asset_contract`, `archetype_template`, `bake_zones`), 3 canonical archetype `.blend` templates (`base_kid/agile/heavy`), 21 zero-pip Blender 5.2.2 LTS scripts, Closed-Loop NumPy Visual-Diff & CVD QA, and 17 operational technical-art & Unity URP runtime references. |

### 1.2 Role-Based Reading Tracks

| Role | Priority Reading Order | Core Deliverable Mastered |
| :--- | :--- | :--- |
| **(a) Character Artist** | [**Ch. 3**](./03_character_retopo_uv_baking_texturing.md) $\to$ [**Ch. 7** (Sec 1, `AP-01..36`, Sec 3)](./07_antipatterns_double_work_and_speed_systems.md) $\to$ [**Ch. 1**](./01_studio_case_studies_tencent_riot_asia.md) & [**Ch. 2**](./02_studio_case_studies_western_aaa_and_indies.md) | Deformation loops, synchronized MikkTSpace bakes, calibrated PBR/NPR packing, and modular skins. |
| **(b) Rigging TD** | [**Ch. 4**](./04_rigging_skinning_and_deformations.md) $\to$ [**Ch. 3** (Sec 3)](./03_character_retopo_uv_baking_texturing.md) $\to$ [**Ch. 7** (`AP-37..42`, Sec 3.1, 4.2)](./07_antipatterns_double_work_and_speed_systems.md) $\to$ [**Ch. 8** (Sec 2.3)](./08_mobile_only_and_crossplatform_lod_strategy.md) | Two-Rig isolation, quaternion swing-twist, RBF/ML Deformer, Bone-LOD, and weight validators. |
| **(c) Gameplay Animator** | [**Ch. 5**](./05_animation_gameplay_and_engine_integration.md) $\to$ [**Ch. 4** (Sec 1, 7–8)](./04_rigging_skinning_and_deformations.md) $\to$ [**Ch. 7** (Sec 1.3, `AP-43..48`)](./07_antipatterns_double_work_and_speed_systems.md) | Proxy-first movesets, combat frame budgets, Motion Matching, loop math, ACL, and URO. |
| **(d) Environment / Weapons Artist** | [**Ch. 6**](./06_non_character_assets_weapons_props_environments.md) $\to$ [**Ch. 7** (`AP-49..54`, Sec 4.1–4.3)](./07_antipatterns_double_work_and_speed_systems.md) $\to$ [**Ch. 8** (Sec 2.2, 3.4D)](./08_mobile_only_and_crossplatform_lod_strategy.md) | 1-seg FWN + Trim Sheets, tight-cut foliage, camera-weighted 1P weapons, convex `UCX_`, Nanite fallbacks. |
| **(e) Mobile / Cross-Platform TA** | [**Ch. 8**](./08_mobile_only_and_crossplatform_lod_strategy.md) $\to$ [**Ch. 1** (Tencent/Riot/HoYo)](./01_studio_case_studies_tencent_riot_asia.md) $\to$ [**Ch. 7** (Sec 4.2–4.3)](./07_antipatterns_double_work_and_speed_systems.md) $\to$ [**Ch. 4** (Sec 8)](./04_rigging_skinning_and_deformations.md) | TBDR overdraw & quad defense, Strategy A/B/C/D selection, cook stripping & ASTC/BC automation. |
| **(f) Solo / Small Indie (1–10 Devs)** | [**Ch. 2** (Sec 2–3)](./02_studio_case_studies_western_aaa_and_indies.md) $\to$ [**Ch. 7** (Sec 1, 3–4)](./07_antipatterns_double_work_and_speed_systems.md) $\to$ [**Ch. 8** (Strategy C)](./08_mobile_only_and_crossplatform_lod_strategy.md) | Skip AAA cost multipliers, leverage stylization/libraries/trim sheets, archive high while shipping lean. |
| **(g) Producer / Art Director / OSM** | [**Ch. 7** (Sec 1, 3.3, 4.4–4.5, 5)](./07_antipatterns_double_work_and_speed_systems.md) $\to$ [**Ch. 1**](./01_studio_case_studies_tencent_riot_asia.md) & [**Ch. 2** (Matrices)](./02_studio_case_studies_western_aaa_and_indies.md) $\to$ [**Ch. 8** (Sec 3–4)](./08_mobile_only_and_crossplatform_lod_strategy.md) | Enforce hard stage gates, run parallel tracks, package outsource specs, and avoid AI cleanup traps. |
| **(h) Kalyeah Pipeline Engineer / AI Agent** | [**Vol. 09 (Playbook v4.0)**](./KALYEAH_BLENDER_UNITY_AGENT_PLAYBOOK.md) $\to$ [**`kalyeah-3d-pipeline` (`SKILL.md`)**](../../.agents/skills/kalyeah-3d-pipeline/SKILL.md) $\to$ [**`kalyeah_spec.json`**](../../.agents/skills/kalyeah-3d-pipeline/resources/kalyeah_spec.json) | Execute Phase 0 Grill → Gate 1.5 → 21 Blender 5.2 scripts → 11 Unity URP shaders → Visual-Diff & Unity CI. |

### 1.3 Rapid Technical Troubleshooting Lookup

| Urgent Production Question | Exact Location in Bible |
| :--- | :--- |
| *"Why are dark lines appearing along hard edges or mirrored UV seams?"* | [**Ch. 3** (Sec 4–5)](./03_character_retopo_uv_baking_texturing.md) & [**Ch. 7** (`AP-20`, `AP-25`, `AP-27`, `AP-29`)](./07_antipatterns_double_work_and_speed_systems.md) |
| *"Why does my wood/leather look wet and plastic in Unreal or Unity?"* | [**Ch. 3** (Sec 6)](./03_character_retopo_uv_baking_texturing.md), [**Ch. 7** (`AP-33`, `VAL-21`)](./07_antipatterns_double_work_and_speed_systems.md) & [**Ch. 8** (Sec 5)](./08_mobile_only_and_crossplatform_lod_strategy.md) |
| *"How do we stop wrist/forearm candy-wrapper collapse without DQS bloat?"* | [**Ch. 4** (Sec 3 — Quaternion Swing-Twist C++)](./04_rigging_skinning_and_deformations.md) |
| *"Why does our walk/run cycle hitch every loop or tangle feet in blendspaces?"* | [**Ch. 5** (Sec 3.1, Sec 5.2)](./05_animation_gameplay_and_engine_integration.md) & [**Ch. 7** (`AP-44`, `AP-47`)](./07_antipatterns_double_work_and_speed_systems.md) |
| *"Why is our UE5 forest tanking FPS under Nanite and Virtual Shadow Maps?"* | [**Ch. 6** (Sec 3–4)](./06_non_character_assets_weapons_props_environments.md) & [**Ch. 7** (`AP-50`, `AP-51`)](./07_antipatterns_double_work_and_speed_systems.md) |
| *"Should we build High-LOD PC first and auto-decimate for mobile?"* | [**Ch. 8** (Executive Summary & Sec 3–4)](./08_mobile_only_and_crossplatform_lod_strategy.md) |
| *"How do we block broken `.fbx`/`.uasset` files before they hit Perforce `main`?"* | [**Ch. 7** (Sec 4.2 — 24-Rule Validator, `p4 typemap` & CI Gate)](./07_antipatterns_double_work_and_speed_systems.md) |
| *"Where do 2025–2026 AI 3D tools save time vs. trigger massive double work?"* | [**Ch. 7** (Sec 4.5 — Cleanup Tax 27.75h vs. 14.0h Audit)](./07_antipatterns_double_work_and_speed_systems.md) |
| *"How do we run Kalyeah's live Blender 5.2 → Unity URP Mobile pipeline end-to-end?"* | [**Vol. 09 (Playbook v4.0)**](./KALYEAH_BLENDER_UNITY_AGENT_PLAYBOOK.md) & [**`kalyeah-3d-pipeline` v4.0 (`SKILL.md`)**](../../.agents/skills/kalyeah-3d-pipeline/SKILL.md) |

---

## 2. End-to-End Unified Pipeline Architecture

This master flowchart links every specialist discipline (`Ch. 3`–`Ch. 8`) across frozen Stage Gates, parallel production tracks, automated validation, and multi-platform cooking:

```mermaid
flowchart TD
    S0["0. Concept & Tech Brief [Ch. 1, 2, 7]\n(Orthos, cm Scale, Skeleton Archetype, Budget Tier)"]
    G1{{"GATE 1-2: Proxy & Silhouette Lock [1x -> 5x]\n(In-Engine Camera FOV, Hitboxes, Grid Pivots, Core Skeleton)"}}

    subgraph PAR ["PARALLEL PRODUCTION TRACKS — Cuts Calendar Time 40%-60% [Ch. 7]"]
        direction LR
        TA["Art Source Track [Ch. 3, 6]\nHigh-Poly Sculpt (A-Pose) +\nTrim Sheets / Master Shaders"]
        TB["Gameplay & Anim Track [Ch. 5]\nMoveset Blocking, State Machine,\nHitboxes & Level Scripting on Proxy"]
        TC["Rigging & Tech Track [Ch. 4, 7]\nMaster DEF Skeleton, Control Rig,\nRBF/ML Templates & Validators"]
    end

    G3{{"GATE 3-4: Topology, UV & Bake Lock [15x -> 40x]\n(3-Loop Joints, Locked Tris, Hard-Edge=UV-Seam, MikkTSpace)"}}

    subgraph POST ["POST-LOCK EXECUTION & INTEGRATION"]
        direction LR
        TD["Lookdev & Non-Destructive Tex [Ch. 3, 7]\nSubstance Anchors, Clamped PBR/NPR,\nEngine Calibration Map (3 Lighting Rigs)"]
        TE["Skinning, ROM & Dynamics [Ch. 4]\n2/4/8 Weights, Swing-Twist, 240-300f ROM,\nKawaiiPhysics / Chaos Cloth / Weapon IK"]
    end

    G5{{"GATE 5: Lookdev + ROM + Validator Lock [60x -> 100x+]\n(0 P0 Errors: DCC Pyblish -> UE5 DataValidation -> Perforce binary+l)"}}

    AN["Final Anim Polish & Runtime Scaling [Ch. 5]\nDrop-In Proxy Swap, Loop Seam Math, ACL Compression,\nSync Groups, Motion Matching, URO & GPU VAT"]

    subgraph PLAT ["PLATFORM COOK & SCALING FORK [Ch. 8]"]
        direction LR
        PC["PC / Console Target\nLOD0 / Nanite + Lumen,\n2K-4K BC5/BC7, Full Cloth/Face"]
        MOB["Mobile TBDR Target (Strategy A / B / C / D)\nMinLOD Strip [ConsoleVariables], Bone-LOD + Bake Pose,\n<=4->2 Weights, 512-1K ASTC, Tight Foliage (<20% Alpha)"]
    end

    S0 --> G1
    G1 --> PAR
    TA --> G3
    TC -. "Rig Guide & Rules" .-> G3
    G3 --> POST
    TD --> G5
    TE --> G5
    TB -. "Drop-In Mesh/Rig Swap" .-> AN
    G5 --> AN
    AN --> PLAT
```

---

## 3. Master Cross-Studio, Cross-Platform & Cross-Engine Reference Wall

### 3.1 Master Cross-Tier Production Budget Matrix (Synthesized from Ch. 1, 2, 4, 5, 6 & 8)

| Metric / Budget Axis | Mobile Competitive<br>*(Low / Mid / Flagship — Wild Rift, HoK, CoD:M)* | Stylized AA / Live-Service<br>*(VALORANT, Fortnite, Overwatch, Genshin/HSR/ZZZ)* | Photoreal AAA PC/Console<br>*(TLOU2, U4, GoW, Capcom RE/DMC5, Black Myth, Horizon)* | Lean Senior Indie (1–10 Devs)<br>*(Valheim, DRG, Hades, Stray, Manor Lords)* |
| :--- | :--- | :--- | :--- | :--- |
| **Hero Character Tris (LOD0 Gameplay)** | **Low:** 4k–8k / **Mid:** 10k–18k / **Flagship:** 18k–35k `[Range]` *(Wild Rift Match: 5k–15k vs. Showcase: 25k–55k+)* | **15k–35k** (*VALORANT*, *Genshin*/*HSR*) `[Range]`; **~30k** (*Overwatch* `[Doc]`); **30k–65k+** (*Fortnite* / *ZZZ* / *WuWa*) `[Range]` | **~72k** (*GoW* Kratos `[Observed]`); **~90k** (*U4* Drake `[Doc]`); **60k–150k+** (*RE4*/*DMC5*/*Cyberpunk*/*Wukong* `[Range]`; *TLOU2* head ~20k `[Doc]`) | **1.5k–6k** low-poly (*Valheim*, *DRG*) `[Range]`; **15k–35k** stylized UE5 hero (*Stray*/*Kena* class) `[Range]` |
| **NPC / Mob / Boss Tris (LOD0)** | **800–2k** (Low) / **2k–4.5k** (Mid) / **3.5k–8k** (Flagship) `[Range]` | **5k–15k** bots/NPCs `[Range]` | **15k–45k** humanoids; **550k** apex boss (*Horizon* Thunderjaw `[Doc]`) | **500–4k** mob enemies (shared rig + tint variants) `[Range]` |
| **Weapons (1P Viewmodel / 3P World)** | **1P:** 3k–6k (Low) to 12k–22k (Flagship); **3P:** 400–4k `[Range]` | **1P:** 10k–25k (*VALORANT* `[Range]`); **~15k** (*Overwatch*, 7.5k dual `[Doc]`); **3P:** 3.5k–10k | **1P:** 30k–55k+ (up to 70k+ modular); **3P:** 3.5k–10k `[Range]` | **1P/Hero:** 3k–15k; **3P:** 500–3k (trim sheets/kitbash) `[Range]` |
| **Active Bones & Facial Rig** | **25–45** (Low) / **45–65** (Mid) / **60–95** (Flagship); **0–25** facial joints/morphs (no 100+ FACS) `[Range]` | **70–120+** bones; stylized hybrid face + smear/"noodle" chains; **5–7** shared archetypes (*Genshin*/*HSR* `[Doc]`) | **150–450+** bones (*TLOU1* 236 total / 98 face `[Doc]`; *U4*/*TLOU2* 300–350+ face joints `[Doc]`; MetaHuman LOD0 713j/669m $\to$ LOD1–7 0 morphs `[Doc]`) | **35–75** bones (1 master rig; jaw/eye joints, ARKit 52, or 2D face swap) `[Range]` |
| **Max Skin Influences / Vertex** | **Strict 2** (Low) / **4 LOD0 $\to$ 2 LOD1–2** (Mid/Flagship; never 8!) `[Range]` | **4** standard (up to 4–8 hero face/shoulders on PC/Console) `[Range]` | **4–8** (4 body standard; 8 hero faces, shoulders, ML Deformer seams) `[Range]` | **4** standard (2–4 low-poly flat-shaded) `[Range]` |
| **Material Slots / Hero & Scene Draw Calls** | **1** (Low) / **1–2** (Mid) / **2–3** (Flagship, max 4 NPR); **Scene:** ≤80–150 (Low) / 150–350 (Mid) / 350–650 (Flagship) `[Range]` | **1–3** slots (*VALORANT*/*Fortnite* `[Range]`; *Genshin* 2–4 NPR slots) | **5–12+** slots (SSS skin, cornea/eye, hair cards/strands, layered cloth, metal/cyberware) `[Range]` | **1–3** slots (consolidated master shader + tint masks) `[Range]` |
| **Textures, Packing & Memory Caps** | **512–1K** (2K Flagship/Lobby); **ASTC `4×4`–`8×8`**; linear masks `sRGB=OFF`; 0 UDIMs `[Range]` | **1K–2K** (`BC1`/`BC5`/`BC7`); *Overwatch* **<30 MB** hero+weapon+VFX hard cap `[Doc]`; *VALORANT* **MAER** `[Doc]`; *Genshin* **`_LightMap` + SDF + Ramp** `[Doc]` | **2K–4K** multi-mat or **2–6 UDIMs** (`BC5` Normal, `BC7` Hero/Masks, micro-detail normals & wrinkle maps) `[Range]` | **256²–512²** retro (*Valheim*) or **1× 2K** hero + **2K Trim Sheets** (0 unique textures in *DRG* `[Range]`) |
| **Animation Compression & Runtime Scaling** | **ACL** (`~2×` RAM, `~2.3×` faster Samsung S8 `[Doc]`), **URO**, Bone-LOD + `Bake Pose`, **VAT** (`RGBA16F`/`RGBA8` uncompressed) | **ACL** (`30%–46%+` smaller vs. legacy UE, `10×–20×` vs. raw `[Doc]`), URO, Sync Groups, Inertialization | **ACL** + Tier-0 `SafeVirtualVertexDistance` (`100 cm` sockets/IK `[Doc]`), Motion Matching / ZivaRT / ML Deformer, URO | **ACL** default (UE 5.3+) / Unity keyframe compression + shared archetype retargeting |
| **Target FPS, Lighting & Shader Model** | **30–120 FPS** thermal envelope; Baked Lightmaps + SH Probes + Blob/Planar or 1–2 CSM; `FP16`/`half` math; TBDR HSR/FPK/LRZ | **60–240+ FPS**; Stylized PBR or Custom NPR (*VALORANT* Gradient Lambert + Fresnel `[Doc]`, *Fortnite* 60fps Nanite+Lumen `[Doc]`) | **30–60 FPS**; Photoreal PBR, SSS, Strand Hair/Cards, Lumen/RT GI, UE5 Nanite scanned env (5M–50M raw `[Doc]`) | **60+ FPS**; Stylization, 3D-to-2D sprite baking (*Hades*/*Dead Cells*), or scoped UE5 Nanite/Lumen/MetaHuman |

### 3.2 Cross-Engine Technical Parity Cheat Sheet (Synthesized from Ch. 3, 4, 6, 7 & 8)

| Ecosystem | Coordinate & Unit Contract | Normal Map Green Channel | Standard PBR Channel Packing (`sRGB = OFF`) | Key Export / Import Trap to Guard |
| :--- | :--- | :--- | :--- | :--- |
| **Unreal Engine 5 (PC/Console)** | Left-Handed **Z-Up**, `1 unit = 1 cm` | **DirectX (`Y-`)**, `BC5` | **`ORM`** (`R=AO, G=Roughness` [6-bit BC1], `B=Metallic`) / Foliage **`ORS`** | `NumberOfKeys = N+1` cyclic loops; `FFbxImporter` strips Blender `Armature` container only if named `Armature`. |
| **Unity URP Lit** | Left-Handed **Y-Up**, `1 unit = 1 m` | **OpenGL (`Y+`)**, `BC5`/Normal | **`Metallic Map`** (`R=Metallic, A=Smoothness`) + separate **Occlusion (`G=AO`)** (`Smoothness = 1 - Roughness`) | Explicitly enforce `TextureImporterType.NormalMap` on `_n` and `sRGBTexture = false` on linear masks in `AssetPostprocessor`. |
| **Unity HDRP Lit** | Left-Handed **Y-Up**, `1 unit = 1 m` | **OpenGL (`Y+`)**, `BC5`/Normal | **`MaskMap`** (`R=Metallic, G=AO, B=Detail Mask, A=Smoothness`) (`Smoothness = 1 - Roughness`) | Never drop UE5 Roughness into HDRP `A` without `1 - x` inversion; enforce `sRGBTexture = false`. |
| **Mobile (iOS / Android TBDR)** | Engine-native (UE `cm` / Unity `m`) | Engine-native (`Y-` UE / `Y+` Unity) | **`ASTC 4×4`** (hero/normals) / **`ASTC 5×5–8×8`** (albedo/masks); linear `sRGB=OFF` | Put `StripMinLodDataDuringCooking=1` under `[ConsoleVariables]`; keep VAT textures **uncompressed** (`RGBA16F`/`RGBA8`). |
| **Maya / Blender (DCC Authoring)** | Maya: RH **Y-Up `cm`**; Blender: RH **Z-Up `m`** | Author/Preview **OpenGL (`Y+`)** *(Marmoset Baker & Material both default `Y+`; toggle `Flip Y` for UE)* | Export explicitly triangulated **MikkTSpace** mesh identical to baker | Blender $\to$ UE5: uncheck **`Add Leaf Bones`**, check `Only Deform Bones`, lock `0.01` scene scale or `Apply Scalings: FBX All`. |

---

## 4. Executive Verdict: Mobile-Only vs. "Build High-LOD First & Optimize Down"

Directly synthesizing [**Chapter 8**](./08_mobile_only_and_crossplatform_lod_strategy.md), the industry's most expensive cross-platform pipeline debate resolves into one clear engineering rule:

> **The Proven AAA Law:** **Author High at the Source Layer, Constrain for Mobile at the Game-Mesh Layer.**
> - **What ALWAYS Scales Down Cleanly (4 Master Source Layers):** (1) **High-Poly Sculpt / CAD Master** (`.ztl`/`.blend`), (2) **2K–4K Non-Destructive Procedural Textures** (`.spp`/`.sbs`), (3) **Canonical Core Skeleton & Core Anim Clips** (with secondary bones isolated as strippable child sub-trees), and (4) **Static Environments & Hard-Surface Props** on shared Trim Sheets.
> - **What FAILS Catastrophically Under Naive Extremes:** Both *"build 80k/8-mat PC hero $\to$ auto-decimate to mobile"* and *"build destructive 8k/512px mobile hero $\to$ subdivide/upscale to PC"* force **80%–100% double work**.

### 4.1 The 6 Hidden Double-Work Traps of Naive PC-LOD0 $\to$ Auto-Decimate to Mobile
1. **Deformation Destruction:** Slashing an 80k photoreal mesh 8×–10× to 10k collapses 3-loop joints and concentric eye/mouth loops into pinching fans (Simplygon/InstaLOD preserve 2× steps cleanly, *not* 8×–10× drops).
2. **Material Slot & Draw-Call Explosion:** Decimation cannot merge 6–10 PC material slots/UDIMs into mobile's strict **1–2 slot** ceiling—leaving draw calls 4×–8× over budget until manually re-UV'd and re-baked.
3. **Shader & Feature Parity Collapse:** Stripping 8-bone skinning, multi-scatter SSS, Chaos Cloth, and dense alpha hair cards leaves PC hero art looking flat, rigid, and broken on mobile TBDR silicon.
4. **6-Inch Silhouette & Shimmer Failure:** Realistic 1–2 mm desktop bevels and fine micro-noise shimmer into static on a 6-inch screen and trigger **75% fragment lane waste** from `<4×4 px` micro-triangles across 2×2 pixel quads.
5. **Rig Overkill & Orphaned Weights:** Non-hierarchical 180+ bone PC rigs cannot cleanly strip secondary chains without weight/pose drift.
6. **UV Seam Ripping & MikkTSpace Collapse:** Aggressive edge collapse shifts low-poly interpolated vertex normals so the LOD0 normal map stops canceling shading gradients.

### 4.2 Why Naive Mobile-Only $\to$ Upscale Later Also Fails
- **Triangulated 8k Low-Poly $\to$ Subdivide:** Melts sharp bevels into clay blobs, breaks MikkTSpace tangent sync, and cannot invent missing fingers or separated armor layers.
- **Flattened 512/1K ASTC Textures $\to$ Upscale:** Magnifies block artifacts into plastic smudges without procedural `.spp`/`.sbs` material masks.
- **35-Bone Mitten Rig $\to$ Close-Up PC:** Forces full re-rigging, re-skinning, and re-animation for fingers, faces, and close-up weapon inspects.

### 4.3 The 4 Proven AAA Cross-Platform Strategies (Quick-Select Matrix)

| Strategy | Verified Studio Exemplars | Core Engineering Mechanics | Double-Work Risk | When to Choose |
| :--- | :--- | :--- | :---: | :--- |
| **Strategy A: Goldilocks Master LOD0 + Shared Atlas** | *Fortnite* (Epic), *Genshin Impact* / *HSR* / *ZZZ* (HoYoverse), *Wuthering Waves* (Kuro) | **ONE** stylized 15k–35k (up to ~45k single-hero anime ARPG) Master LOD0 engineered from Day 1 with 1–2 core atlases (3–4 NPR max), ≤4 weights, Bone-LOD, and stylized/NPR shader parity; mobile cooks via `MinLOD` stripping + `ASTC` + URO. | **Near-Zero (<5%)** | Simultaneous **Stylized Cross-Platform** titles sharing one third-person camera across PC, Console & Mobile. |
| **Strategy B: Dual-Mesh Single-Source Split** | *LoL: Wild Rift* (Riot), *Honor of Kings*, *CoD: Mobile*, *Delta Force* (Tencent TiMi) | Share High-Poly sculpt + Master Textures + Core Skeleton; intentionally author **two game meshes**: (1) 35k–80k Showcase/PC Hero + (2) bespoke 1-mat 5k–15k camera-exaggerated Mobile Gameplay mesh. | **Low & Planned** (+2–4d planned; saves 15d salvage) | Extreme camera/fidelity gaps (close-up skin shop / Gunsmith / PC FPS **and** 60–120 FPS mobile MOBA/battlefield). |
| **Strategy C: Archive High, Ship Lean** | Future-Proof Mobile-Only Indie / AA (3–30 devs) | Archive High-Poly + 2K–4K `.spp`/`.sbs` + clean 15k–25k Master LOD0 (1–2 mats, ≤4 weights); ship hand-cleaned 6k–10k **LOD1** via `MinLOD=1` + `StripMinLodDataDuringCooking=1` on mobile today; flip `MinLOD=0` + `BC7` for effortless PC port tomorrow. | **Low** (+10% upfront; saves 80% on port) | **Mobile-Only launch today** with realistic chance of a PC/Console/Switch port later. |
| **Strategy D: Static Env/Prop Auto-Downscale + Nanite Fallback** | Universal across AAA & Indie environments/props | Author Mid-Poly LOD0 on **2–4 Master Trim Sheets** $\to$ seam-locked Simplygon/InstaLOD LOD1–3 + HLOD + Impostors. **Mandatory Overrides:** hand-cut mobile foliage (<20% empty alpha) & explicitly tune UE5 **Nanite Fallback Relative Error** (or custom mobile fallback). | **Near-Zero (<5%)** | **All static environments, architecture, rocks, and rigid hard-surface props.** |

---

## 5. The 20 Unbreakable Cardinal Laws of AAA & Indie 3D Production

1. **Freeze Silhouette, Metrics & Hitboxes on a Gate 2 In-Engine Proxy Before High-Poly Sculpting:** Post-Gate 5 proportion edits cost **60×–100×+** (`$200` at Gate 1 vs. `$32k–$45k` post-Gate 5). $\to$ [**Ch. 1**](./01_studio_case_studies_tencent_riot_asia.md), [**Ch. 2**](./02_studio_case_studies_western_aaa_and_indies.md), [**Ch. 7**](./07_antipatterns_double_work_and_speed_systems.md)
2. **Parallelize Gameplay/Animation on Proxy Rigs While Art Sculpts:** Freeze the Gate 2 Skeleton/Socket/Grid API so animators and engineers run live 60 FPS workflows and drop-in swap final meshes cleanly, cutting calendar time **40%–60%**. $\to$ [**Ch. 5**](./05_animation_gameplay_and_engine_integration.md), [**Ch. 7**](./07_antipatterns_double_work_and_speed_systems.md)
3. **Sculpt & Bind in Anatomical 30°–45° A-Pose With Open Lips, Open Eyes & Spread Fingers:** Never bind in extreme 90° T-pose with shrugged clavicles or sealed mouths/clenched fists. $\to$ [**Ch. 3**](./03_character_retopo_uv_baking_texturing.md), [**Ch. 4**](./04_rigging_skinning_and_deformations.md), [**Ch. 7** (`AP-14`, `AP-16`)](./07_antipatterns_double_work_and_speed_systems.md)
4. **Never Auto-Retopo Deforming Faces or Joints:** Enforce Brian Tindall (*The Art of Moving Points*) concentric eye/mouth/nasolabial loops and 3-loop / kite-diamond limb joints (or wrap verified base meshes via **Faceform Wrap / ZWrap**). $\to$ [**Ch. 3**](./03_character_retopo_uv_baking_texturing.md), [**Ch. 7** (`AP-19`, `AP-23`)](./07_antipatterns_double_work_and_speed_systems.md)
5. **Lock Explicit Triangulation & Synchronized MikkTSpace Before Baking:** Export the exact same triangulated mesh to both baker and engine, locking Green Channel polarity (**DirectX `Y-`** for UE5/3ds Max; **OpenGL `Y+`** for Unity/Blender/Maya/Godot). $\to$ [**Ch. 3**](./03_character_retopo_uv_baking_texturing.md), [**Ch. 7** (`AP-20`, `AP-29`)](./07_antipatterns_double_work_and_speed_systems.md)
6. **Obey the Hard-Edge = UV-Seam Law & `Minimum Gutter >= 2 × Padding`:** Every smoothing split MUST be a UV seam; offset mirrored UV shells by `+1.0 U` on intact meshes before baking; pad total inter-island gutters (`16 px` min / `32 px` ideal @ 2K; `32 px` min / `64 px` ideal @ 4K) with infinite dilation. $\to$ [**Ch. 3**](./03_character_retopo_uv_baking_texturing.md), [**Ch. 6**](./06_non_character_assets_weapons_props_environments.md), [**Ch. 7** (`AP-25..28`)](./07_antipatterns_double_work_and_speed_systems.md)
7. **Clamp PBR Albedo (`30–50` to `235–243 sRGB`), Keep Metals Binary (`0`/`1`), & Never `sRGB` Linear Maps:** Put Roughness in Green (`ORM`/`ORS`) to exploit BC1 `5:6:5` 6-bit precision; enforce `BC5` on Normals, `sRGB=OFF` on all linear masks/normals/VATs, and invert `Smoothness = 1 - Roughness` for Unity URP/HDRP. $\to$ [**Ch. 3**](./03_character_retopo_uv_baking_texturing.md), [**Ch. 6**](./06_non_character_assets_weapons_props_environments.md), [**Ch. 7** (`AP-31..36`)](./07_antipatterns_double_work_and_speed_systems.md)
8. **Enforce Two-Rig Isolation & Clean Root/Pelvis Separation:** Never export Maya/Blender control rigs, constraints, or Blender's `Add Leaf Bones` (`_end`); separate floor-level `root` (ground displacement/yaw) from `pelvis` (bob/tilt). $\to$ [**Ch. 4**](./04_rigging_skinning_and_deformations.md), [**Ch. 7** (`AP-41`, `AP-42`)](./07_antipatterns_double_work_and_speed_systems.md)
9. **Defeat Candy-Wrapper Collapse With Quaternion Swing-Twist & Verified Extreme ROM:** Use quaternion swing-twist bones (avoiding Euler 180° flips), prune/cap weights (`<=4` standard / `<=8` hero; `2` on mobile LOD1–2) with `sum == 1.0`, and run a 240–300 frame in-engine ROM calisthenics pass before handoff. $\to$ [**Ch. 4**](./04_rigging_skinning_and_deformations.md), [**Ch. 7** (`AP-38..40`)](./07_antipatterns_double_work_and_speed_systems.md)
10. **Standardize Master Skeletons & Additive Leaf Chains for Live-Service Reuse:** Share ONE frozen core skeleton per archetype (attaching capes/hair strictly as leaf chains) and assemble modular skins via UE5 **Mutable** / `FSkeletalMeshMerge` / `SetLeaderPoseComponent` / `CopyPoseFromMesh` according to draw-call vs. physics tradeoffs. $\to$ [**Ch. 4**](./04_rigging_skinning_and_deformations.md), [**Ch. 7** (Sec 3.1)](./07_antipatterns_double_work_and_speed_systems.md)
11. **Design Game Animation for Frame-Accurate Feel, Not Film Anticipation:** Lock 60fps startup/active/recovery/cancel windows, hitstop budgets, Sync Markers/Sync Groups on blendspaces, 2–4f zero-velocity contact plateaus for 144Hz+ monitors, and dedicated 1P viewmodel rigs. $\to$ [**Ch. 2**](./02_studio_case_studies_western_aaa_and_indies.md), [**Ch. 5**](./05_animation_gameplay_and_engine_integration.md), [**Ch. 7** (`AP-47`, `AP-48`)](./07_antipatterns_double_work_and_speed_systems.md)
12. **Eliminate Loop Stutters & Raw Curve Bloat:** Match `Pre/Post-Infinity -> Cycle` tangent slopes ($v(0^+) = v(N^-)$), respect discrete `0..N-1` vs. UE5 `NumberOfFrames=N`/`NumberOfKeys=N+1` loop math, compress universally with **ACL** (`SafeVirtualVertexDistance` on weapon/IK sockets), and throttle crowds via URO + Bone-LOD + GPU VAT. $\to$ [**Ch. 5**](./05_animation_gameplay_and_engine_integration.md), [**Ch. 7** (`AP-44`, `AP-45`)](./07_antipatterns_double_work_and_speed_systems.md)
13. **Never Unique-Bake Giant Modular Environments:** Build 70%–85% of architecture with 1-segment Face-Weighted Normals + **3-Pillar Texturing** (Master Trim Sheets + HeightLerp Tileables + Floating Mesh Decals) on strict integer grids. $\to$ [**Ch. 6**](./06_non_character_assets_weapons_props_environments.md), [**Ch. 7** (`AP-09`, `AP-49`)](./07_antipatterns_double_work_and_speed_systems.md)
14. **Spend Cheap Vertices to Kill Expensive Foliage Overdraw:** Tightly silhouette-cut alpha leaf cards (`<15%–20%` dead alpha), transfer dome canopy normals, disable WPO at distance to protect UE5 VSM page caches, and never blindly enable Nanite on dense masked grass. $\to$ [**Ch. 6**](./06_non_character_assets_weapons_props_environments.md), [**Ch. 7** (`AP-50`, `AP-51`)](./07_antipatterns_double_work_and_speed_systems.md), [**Ch. 8**](./08_mobile_only_and_crossplatform_lod_strategy.md)
15. **Author Clean Multi-Channel Collision (`UBX`/`USP`/`UCP`/Convex `UCX_`):** Ban `Use Complex Collision As Simple` on heavy world meshes and decompose concave doorways into separate strictly convex `UCX_` hulls. $\to$ [**Ch. 6**](./06_non_character_assets_weapons_props_environments.md), [**Ch. 7** (`AP-53`, `VAL-19`)](./07_antipatterns_double_work_and_speed_systems.md)
16. **Respect Mobile TBDR Hardware Physics & Sustained Thermal Envelopes:** Render strictly Opaque $\to$ Masked $\to$ Translucent, keep triangle screen area `>= 16 px` (`>= 4×4 px`) to prevent 75% quad helper waste, enforce `half`/`FP16` shader math, and profile after a 15-minute thermal soak—never Minute-0 cold bursts. $\to$ [**Ch. 8**](./08_mobile_only_and_crossplatform_lod_strategy.md)
17. **Keep Authoring Stacks 100% Non-Destructive:** Use Substance Painter **Anchor Points** + `.spsm` Smart Materials, procedural **mGear** rig guides, **Houdini HDAs/PDG + SAT (`pysbs`)**, and **OpenUSD / UE5 OFPA** layers so upstream changes propagate automatically without file-lock wars. $\to$ [**Ch. 7** (Sec 3.2, 4.3)](./07_antipatterns_double_work_and_speed_systems.md)
18. **Replace Human "Eyeball QA" With 3-Layer Automated Validation & Perforce Locking:** Enforce the 24-Rule Validator in DCC (`Pyblish`/Python) $\to$ Engine (`UEditorValidatorBase` / Unity `AssetPostprocessor`) $\to$ Headless CI (`-run=DataValidation`), plus Perforce `binary+l` / `binary+wS2` typemaps and `ArtSource/` vs. `Game/Content/` depot separation. $\to$ [**Ch. 7** (Sec 4.2, `AP-57..60`)](./07_antipatterns_double_work_and_speed_systems.md)
19. **Review Lookdev Exclusively Inside the Target Engine Calibration Map:** Ban offline Marmoset/ZBrush beauty renders for Gate 5 sign-off; judge every asset under 3 standardized lighting rigs beside a Golden Benchmark Asset and Macbeth ColorChecker. $\to$ [**Ch. 7** (Sec 3.3, `AP-59`)](./07_antipatterns_double_work_and_speed_systems.md)
20. **Deploy 2025–2026 Gen-AI Only Where Cleanup Tax Is Positive ROI:** Use AI for pre-Gate 1 concept ideation, throwaway Gate 2 greybox proxies, base tiling motifs, rough mocap blocking, pipeline scripting, and UE5 ML Deformer—**never** drop raw AI 3D meshes into hero deforming characters, weapons, or modular grids (`~27.75h` cleanup tax vs. `~14.0h` Studio Base Mesh + Faceform ZWrap pipeline). $\to$ [**Ch. 7** (Sec 4.5)](./07_antipatterns_double_work_and_speed_systems.md)

---

## 6. Master Stage-Gate & Pre-Export Quick-Reference Wall Sheet

### 6.1 Stage-Gate Freeze Contract
| Gate | Cost Mult. | Must Be Frozen Before Passing | Mandatory Sign-Off |
| :--- | :---: | :--- | :--- |
| **Gate 1 (Brief)** | **`1×`** | Front/Side/Back orthos, cm height, skeleton archetype, modular split lines, hard tri/tex budgets | Art Dir + Design + Lead TA |
| **Gate 2 (Proxy)** | **`3×–5×`** | In-engine gameplay camera silhouette, hitbox/capsule, modular grid/pivots, frozen core joint pivots & sockets | Art Dir + Design + Eng + Rigging |
| **Gate 3 (High-Poly)** | **`10×–15×`** | Primary/secondary forms, neutral A-pose, open lips/eyes/fingers, TD-calibrated bevel widths, `_high` naming | Art Dir + Char/Env Lead + TA |
| **Gate 4 (Low/UV/Bake)** | **`25×–40×`** | Deformation loops, locked explicit tris, Hard-Edge=UV-Seam, mip gutters, clean MikkTSpace bake, material IDs | Lead Artist + Rigging TD + DCC Validator |
| **Gate 5 (Lookdev/ROM)** | **`60×–100×+`** | Engine Calibration Map lookdev (3 rigs), 240–300f ROM pass, `<=4/8` normalized weights, LOD0–3 & `UBX`/`UCX` | Art Dir + Rigging + Perf QA + Engine Validator |

### 6.2 Universal 12-Point Automated Pre-Export & CI Gate Checklist
1. `[ ]` **Naming & Path (`VAL-01..02`):** Matches studio regex (`SM_`/`SK_`/`T_`/`M_`/`MI_`/`A_`), zero spaces, no `.001`, Windows path `<180` chars.
2. `[ ]` **Transforms & Pivot (`VAL-03..04`):** `Scale == (1,1,1)` (det `> 0`, zero `-1.0` mirror), `Rot == (0,0,0)`, pivot at `(0,0,0)` or modular grid corner.
3. `[ ]` **Mesh Hygiene (`VAL-05..08`):** Within tier LOD0–3 tri caps (~50% drop/step), zero N-gons, explicitly triangulated, zero non-manifold/zero-area faces.
4. `[ ]` **UV & Baking Parity (`VAL-09..14`):** `UV0` inside `[0,1]` (`+1.0 U` mirrors only), `UV1` non-overlapping lightmap if static baked, Hard-Edge=UV-Seam `100%`, proper total gutter padding, TD within `±15%`.
5. `[ ]` **Materials (`VAL-15`):** Within slot cap (Mobile `1–2`, Stylized `1–3`, Hero `<=6–12`), zero unused slots, zero `lambert1`/`Material.001`.
6. `[ ]` **Skeleton & Weights (`VAL-16..18`):** Single floor `root` at `(0,0,0)`, zero Blender `_end` leaf bones, zero control curves, `<=4` (`2` mobile LOD1–2) or `<=8` influences, `abs(sum - 1.0) < 1e-4`, zero unskinned verts.
7. `[ ]` **Collision (`VAL-19`):** Prefixed `UBX_`/`USP_`/`UCP_`/`UCX_` matching render mesh name; every `UCX_` strictly convex; zero unwhitelisted `ComplexAsSimple`.
8. `[ ]` **Textures (`VAL-20..22`):** Power-of-two (`<=4:1` aspect), mipmaps ON, `_N` = `BC5` + `sRGB=OFF` (`Y-` UE / `Y+` Unity), linear masks/VATs = `sRGB=OFF`, mobile `ASTC 4×4–8×8`.
9. `[ ]` **Animation (`VAL-23`):** Locked 30/60fps, zero `NaN` keys, uniform scale on core chains, engine-matched loop seam + infinity tangents, **ACL** preset assigned.
10. `[ ]` **Mobile Cook Overrides (Ch. 8):** `r.StaticMesh.StripMinLodDataDuringCooking=1` & `r.SkeletalMesh.StripMinLodDataDuringCooking=1` placed under **`[ConsoleVariables]`** (never `RendererSettings`); `Bones to Remove` + optional `Bake Pose` + `sg.ShadowQuality` aligned.
11. `[ ]` **Perforce & References (`VAL-24`):** `binary+l` on `.uasset`/`.umap`/`.fbx`/`.spp`/`.zpr`, `binary+wS2` on `_BuiltData`, `ArtSource/` split from `Game/Content/`, `Fix Up Redirectors` clean, zero circular hard refs.
12. `[ ]` **Headless CI Gate:** `UnrealEditor-Cmd.exe <Project>.uproject -run=DataValidation -unattended -nop4 -nosplash -NullRHI` exits `0` before submit/merge.

---

## 7. Peer-Review Verification Provenance Summary

Every volume (`01`–`08`) passed an independent, 5-gate technical peer review and live web fact-checking sweep (verifying real GDC/SIGGRAPH talks, C++/engine APIs, hardware specs, and cross-chapter numeric consistency):

| Review Track & Scope | Verified Chapters | Key Technical Corrections Locked During Peer Audit |
| :--- | :---: | :--- |
| **Art, Studios, Characters & Non-Character QA** *(Peer Audit Pass 1)* | [**01**](./01_studio_case_studies_tencent_riot_asia.md), [**02**](./02_studio_case_studies_western_aaa_and_indies.md), [**03**](./03_character_retopo_uv_baking_texturing.md), [**06**](./06_non_character_assets_weapons_props_environments.md) | • **Ch. 01:** TiMi `Mythal` GDC **2023** metadata; Blair Armitage (*2XKO* Ahri) vs. Katia Bourykina (*LoL* ASU); *Arena Breakout* UE 4.26 Vulkan Ray Query; Capcom `RE:Dox` accurately under **REX**.<br>• **Ch. 02:** *Hades 1* Switch 60Hz/60 FPS hardware cap; Kratos ~6-layer shell hair + `[Observed]` 72K tagging; *Dota 2* Source 1 vs. Source 2 mask split; BC1 `5:6:5` Green-Roughness parity.<br>• **Ch. 03:** Brian Tindall's ***The Art of Moving Points***; Dual-Mesh vs. UE5 Single-Mesh Opaque Eye parallax; Unity HDRP `MaskMap` vs. URP Lit + Smoothness inversion; `Min Gutter >= 2× Padding` mip survival math; Marmoset Baker vs. Material `Flip Y`.<br>• **Ch. 06:** Magpul M-LOK `40 mm` pitch (`32 mm` slot + `8 mm` bridge, `20 mm` half-slot); foliage `ORS` packing; Houdini `inside`/`outside` fracture groups; Bungie *Destiny 2* GDC 2018 integration. |
| **Rigging, Animation, Ops & Mobile QA** *(Peer Audit Pass 2)* | [**04**](./04_rigging_skinning_and_deformations.md), [**05**](./05_animation_gameplay_and_engine_integration.md), [**07**](./07_antipatterns_double_work_and_speed_systems.md), [**08**](./08_mobile_only_and_crossplatform_lod_strategy.md) | • **Ch. 04:** MetaHuman LOD 1–7 **0 morphs** (all 669 LOD0-only); real UE5 `r.ForceLOD` / `MaxBonesPerVertex` / `FRBFParams`; PSD $w=0$ $3×3$ rule; Neural Morph CPU (`<100 µs`) vs. GPU (`<50 µs`).<br>• **Ch. 05:** Real UE5 `FAnimNotifyEvent` controls (`TriggerWeightThreshold`, `FOnMontageBlendingOutStarted`); post-additive parent $R_{\text{parent, out, mesh}}^{-1}$ Mesh-Space Additive math; ACL `SafeVirtualVertexDistance` triggers; *SF6* `8/12/15f` hitstop; exact Gibson/Lowe GDC 2016 titles.<br>• **Ch. 07:** `.spsm`/`.spmsk` Substance extensions; **Scott Shepherd** (Bungie GDC 2014); **Etienne Carrier** (GDC 2018); ACL `10×–20×` raw ratio parity; **Faceform Wrap / ZWrap**; total gutter clarity; multi-engine `VAL-21`.<br>• **Ch. 08:** `StripMinLodDataDuringCooking=1` under **`[ConsoleVariables]`**; Unity `NormalMap` & `sRGBTexture=false` postprocessing; `Bones to Remove` vs. optional `Bake Pose`; `Max Bones Influence`; Apple 4 GB bundle / 500 MB `__TEXT` / 200 MB prompt; `sg.ShadowQuality` precedence. |
| **Kalyeah v4.0 Executable Companion** *(Adversarial Gap Audit & Truth-Lock Pass)* | [**09 (Playbook)**](./KALYEAH_BLENDER_UNITY_AGENT_PLAYBOOK.md), [**`kalyeah-3d-pipeline` v4.0**](../../.agents/skills/kalyeah-3d-pipeline/SKILL.md) | • Reconciled all 6 cross-doc conflicts under `v4.0.0`: min ceiling **`4.5 m`**, Vista Ring 2+3 **`<= 16`** draw calls, deform bones **`55–75`** (`62` canonical; LOD1 `<= 55`, LOD2 `<= 32`), dynamic springs **`<= 12`/`<= 6`/`0`**, exact **`128 px`** Trim-Sheet V-bands, and dedicated Lobby **`2K ASTC 4×4`** (released on match load) vs. Gameplay Flagship/SD tiers.<br>• Shipped 3 canonical `.blend` templates (`base_kid/agile/heavy`), 21 Blender 5.2.2 LTS scripts, 11 SRP-Batcher URP shaders, 17 operational references, Closed-Loop NumPy Visual-Diff & CVD QA, and Headless Unity CI (`KalyeahCIValidator.cs`). |
