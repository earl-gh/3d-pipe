# Chapter 1: AAA Studio Case Studies — Tencent Ecosystem, Game Science, Riot Games, HoYoverse, Kuro Games & Capcom

> **Document Purpose & Evidence Standard:** This chapter dissects how the world's highest-velocity live-service factories, competitive esports titans, stylized anime/NPR pioneers, and photogrammetry-first Japanese AAA houses actually engineer 3D game-ready assets—from concept gate to animated runtime mesh.
>
> To maintain strict engineering rigor, every quantitative spec and technical claim is tagged by provenance:
> - **`[Documented]`** — Directly disclosed in official GDC, SIGGRAPH, CEDEC, Unite, Capcom Open Conference, or Unreal Fest presentations, official engineering blogs, or verified studio hardware/spec publications.
> - **`[Observed Range]`** — Verified production range derived from senior artist breakdowns, engine/hardware constraints, and published asset analyses where exact internal studio handbooks remain confidential.

---

## 1. Tencent Studios Ecosystem & Game Science

### 1.1 Tencent Mega-Studios: TiMi Studio Group, LightSpeed Studios & MoreFun Studios

Tencent's internal flagship groups represent the global apex of **cross-platform industrial asset scaling**: shipping hyper-dense cosmetic catalogs, tactical weapon modularization, and 32v32–100-player battlegrounds simultaneously across budget Android chipsets, flagship mobile GPUs, PC, and consoles. Crucially, Tencent does not enforce a single monolithic engine—studios pick engines pragmatically based on target platform floor and team lineage `[Documented]`:

| Studio | Flagship Title(s) | Engine Stack `[Documented]` | Core Pipeline Specialty |
| :--- | :--- | :--- | :--- |
| **TiMi Studio Group** | *Honor of Kings* (MOBA), *Call of Duty: Mobile* | **Unity** (heavily customized) | Ultra-high-cadence hero/skin factory, differentiable-rendering LOD automation (**Mythal**), low-overhead mobile locomotion (**MotorNerve**) |
| **TiMi Studio Group (Team Jade)** | *Delta Force* (*Hawk Ops*), *Honor of Kings: World* | **UE4** (MP cross-platform) + **UE5** (*Black Hawk Down* campaign & *HoK: World*) | Dual-engine cross-platform asset scaling, large-scale terrain/biome streaming, AI-attributed frame diagnostics (**Metaperf**) |
| **LightSpeed Studios** | *PUBG Mobile*, *Undawn* | **Unreal Engine 4** (transitioning R&D to **UE5 Mobile**) | Massive player-concurrency mobile optimization, skeletal mesh merging, ML-assisted avatar/character generation |
| **MoreFun Studios** | *Arena Breakout* (Mobile) & *Arena Breakout: Infinite* (PC) | **Unreal Engine 4** (custom mobile RT + PC upscale) | Hardware-accelerated mobile ray tracing, hyper-modular firearm attachment assembly without draw-call collapse |

#### End-to-End Live-Service Asset & Skin Factory Pipeline

At Tencent's scale (*Honor of Kings* and *PUBG Mobile* ship dozens of high-tier cosmetic skins, modular outfits, and weapon blueprints per quarter), internal teams operate as **architecture, tech-art, shader, and QA gatekeepers**, while a vetted network of external outsource studios executes high-volume sculpting, retopology, baking, and base texturing.

```mermaid
flowchart LR
    G1["Gate 1: Concept & Tech Spec Sheet\n(Silhouette, Tier Budget, VFX Hooks)"] --> G2["Gate 2: Greybox / Base-Skeleton Blockout\n(Proportional Fit + Master Rig Test)"]
    G2 --> G3["Gate 3: High-Poly & Marvelous Sculpt\n(Internal Lead Overpaint Sign-Off)"]
    G3 --> G4["Gate 4: Low-Poly, UV & Bake\n(Automated DCC Validator + LOD0-LOD3)"]
    G4 --> G5["Gate 5: Lookdev & Shader Tuning\n(Device Tier Check: Low/Mid/High Mobile + PC)"]
    G5 --> G6["Gate 6: Rig Skinning, Secondary Dynamics & Anim\n(Weight Transfer + Cloth/Spring Cap + ROM Test)"]
    G6 --> G7["Gate 7: Engine Integration & Profiling\n(Mythal LOD Fit / Metaperf Stutter Audit)"]
```

**Strict Stage-by-Stage Handoff Rules:**
1. **Concept -> Tech Spec Packet (Gate 1):** Concept artists never hand off an isolated illustration. Every skin or operator brief ships with a **Tier Classification** (e.g., Standard / Epic / Legend / Mythic), defining exact triangle ceiling, bone extension cap, material slot count, texture resolution, and whether unique VFX/recall animations are budgeted. Outsource vendors receive a locked **Sample Reference Asset** (`.fbx`/`.ma`), texel density checker, and master skeleton file.
2. **Master-Skeleton Proxy Lock (Gate 2):** Before sculpting folds or armor filigree, the vendor blocks out major silhouette volumes directly over the studio's **Master Base Skeleton**. Tech Art verifies joint clearances (shoulder pauldrons, hip holsters, skirt hems) against existing locomotion animations so clipping is killed at 5% completion.
3. **High-Poly -> Low-Poly & Bake (Gates 3–4):** Sculpted assets pass an automated Python DCC validator prior to ingestion: frozen transforms, metric scale parity, hard-edge-to-UV-seam compliance, zero non-manifold geometry, and strict max skin-influence limits.
4. **Device-Tier Lookdev (Gate 5):** Materials are verified not in an offline Marmoset beauty render, but inside the target engine viewport under **three locked hardware lighting profiles** (Low-End Forward Mobile, Flagship Mobile PBR/RT, and PC High).
5. **Rigging & Secondary Dynamics (Gate 6):** Base body skin weights are transferred from the Master Base Mesh via automated skin-weight IO tools; only new hanging elements (capes, ribbons, tactical straps) receive custom leaf-bone chains capped by strict per-tier bone budgets.
6. **Engine Profiling & Regression Gate (Gate 7):** Assets enter automated stress-test arenas (e.g., 10-hero teamfight in *Honor of Kings* or 32v32 smoke/explosion combat in *Delta Force*) profiled for draw calls, vertex-shader skinning cost, memory footprint, and frame-time spikes.

#### Microscopic Production Details & Documented Engineering Systems

- **Hybrid Differentiable Rendering for Automated Mobile LODs — *Mythal* (`[Documented]` — GDC 2023):**
  In *"Differentiable Rendering for Scalable Asset Pipeline in 'Honor of Kings'"* (Fei Ling & Frei Zhang, TiMi L1 Studio / Tencent Technology, **GDC 2023** Machine Learning Summit), TiMi tackled the biggest bottleneck in mobile live-service games: traditional geometric decimation (quadric error metrics) ruins visual appearance on low-end LODs because it optimizes geometric distance rather than *rendered pixel fidelity*. TiMi engineered **Mythal**, an in-house hybrid differentiable renderer combining rasterization speed with ray-tracing accuracy, paired with a **differentiable material compiler** and signal-precision-preserving material fitting. Mythal compares high-detail reference renders against low-detail LOD renders, backpropagates **image-space rendering loss** directly back to asset parameters (vertex positions, normal/material attributes, and textures), and runs gradient-descent optimization alongside companion AI networks. In production on *Honor of Kings*, this pipeline automated:
  - Baked LODs of PBR shading and material fitting
  - Automatic skeleton generation & LOD skinning
  - Automated mesh simplification
  - Visibility baking (stripping interior/occluded faces that waste mobile fillrate and vertex transform cycles)
- **Mobile-to-PC Cross-Platform Scaling & Dual-Engine Pragmatism (`[Documented]`):**
  In *Delta Force*, TiMi's **Team Jade** deliberately split engine architecture rather than forcing mobile hardware to choke on bleeding-edge PC features: massive 32v32/48-player cross-platform multiplayer modes run on a heavily optimized **Unreal Engine 4** branch with unified scalable terrain/biome pipelines (presented at GDC by **Hang Jiao**, Engine Team Lead at Team Jade / TiMi Studio Group, in *"'Delta Force': Performant High-Quality Terrain and Biome Technology for PC and Mobile"*), while the standalone PC cinematic *Black Hawk Down* campaign leverages **Unreal Engine 5** (Nanite/Lumen). To police frame-time regressions across fragmented Android/iOS/PC hardware, Team Jade built **Metaperf**, a low-overhead diagnostic profiler using hybrid sampling and AI-driven attribution to isolate and classify micro-stutters frame-by-frame in live 32v32 combat.
- **High-Concurrency Mobile Shooters & Open-World Survival — *Call of Duty: Mobile*, *PUBG Mobile* & *Undawn* (`[Documented]` / `[Observed Range]`):**
  - *Call of Duty: Mobile* (TiMi Studio Group, **Unity**) and *PUBG Mobile* / *Undawn* (LightSpeed Studios, **Unreal Engine 4**) face simultaneous player-density and cosmetic-permutation pressure across 100-player battle royales and seamless survival biomes (*Undawn*).
  - To survive low-end Mali/Adreno budgets, characters and modular outfits rely on **aggressive distance-tiered LOD switching**, **skeletal mesh merging / texture atlasing** (collapsing separate helmet, vest, backpack, and clothing slots into minimal draw calls), **first-person weapon viewmodel vs. stripped third-person world-model partitioning**, and capping skinning influences to 2–4 bones per vertex so CPU/GPU skinning stays flat during multi-squad firefights.
- **Mobile Hardware Ray Tracing & Modular Firearms — *Arena Breakout* (`[Documented]` — GDC 2024):**
  MoreFun Studios' GDC 2024 talk *"Next Level of Mobile Graphics: Ray Tracing in 'Arena Breakout'"* (presented by **Junhong Wang**, Lead Mobile Programmer) detailed how the game—built on **Unreal Engine 4.26**—integrated mobile **Vulkan Ray Query**-based **reflections, ambient occlusion, and soft shadows**, tuned to run smoothly at 60 FPS on modern Android mobile GPUs (including MediaTek Dimensity and Qualcomm Snapdragon hardware) without thermal throttling. Because *Arena Breakout* features deep in-match modular gunsmithing (receivers, barrels, stocks, rails, optics, magazines), weapons cannot be naive unbatched hierarchies:
  - Every modular attachment authors strict **socket alignment** (unified Picatinny/rail zero points) and independent distance LOD chains.
  - At third-person and medium/far ranges, modular character outfits and weapon attachments rely on **skeletal mesh merging / texture atlasing** and aggressive attachment culling so draw calls do not explode quadratically with 20+ players on screen `[Observed Range]`.
- **Mobile vs. High-End PC/Console Asset Budgets (`[Observed Range]` aligned with TiMi/LightSpeed GDC constraints):**
  - **Mobile MOBA / Battle Royale In-Game Hero (`LOD0` -> `LOD2`):** ~8k–25k tris at LOD0 (dropping steeply to ~3k–6k at LOD1 and ~1k–2.5k at LOD2 in crowded fights); 1–2 draw calls / material slots in gameplay; 1K–2K packed PBR textures (ASTC 4x4/6x6 compression); 50–80 gameplay bones with **hard 2–4 bone influences per vertex** to keep Mali/Adreno vertex-shader skinning under budget; physics/spring bones disabled at LOD1+.
  - **Mobile Showcase / Lobby Model vs. High-End PC/Console Hero:** 35k–80k+ tris (showcase / PC LOD0), 2K–4K textures, multi-pass skin/eye/hair shaders, 120–200+ bones including facial joints and cloth chains; dynamic LOD shedding strips facial and finger joints at distance.
- **ML Animation & Generative AI Tools — Where Tencent Actually Uses Them vs. Manual Polish (`[Documented]` — GDC 2024):**
  - **MotorNerve (TiMi Studio Group):** Hybrid runtime animation controller combining *Motion Matching*, *Learned Motion Matching*, and *Motion In-Betweening* to produce fluid locomotion transitions within strict mobile CPU/RAM budgets.
  - **LightSpeed Studios ML Character Pipeline (GDC 2024 — *"Innovation Unleashed: High-Performance UE5 Mobile Rendering and Next-Gen Character Creation Pipeline Powered by Machine Learning"*, Jing Gong, Bo Li, Xin Qiao, Quan Wen):** Multimodal ML pipeline generating rigged, animation-ready avatar bases in seconds from photos, sketches, or text prompts, paired with a custom mobile UE5 rendering path.
  - **GiiNEX Game AI Engine (Tencent AI Lab, GDC 2024):** Demonstrated generating a **25 sq km 3D city blockout in ~25 minutes** versus ~5 days manually, paired with **SmartGI** (mobile GI) and **NanoMesh** (adaptive seamless LOD).
  - **The Production Reality Line (Automation vs. Manual Polish):** Tencent deploys ML/procedural tooling aggressively for **LOD fitting (Mythal), background city/environment layout blocking (GiiNEX), UGC/avatar customization (LightSpeed), and locomotion blending (MotorNerve)**. Conversely, **monetized flagship hero skins, weapon silhouettes, hero facial lookdev, and combat keyframe timing remain heavily manual, senior-artist-owned craft**, because raw generative 3D meshes fail topology deformation, UV texel discipline, and brand art-direction gates.

#### Forbidden Anti-Patterns & Hard-Won Lessons
1. **Shipping Unmerged Modular Cosmetics on Mobile:** Attaching 8 separate skinned meshes (helmet, vest, backpack, gloves, pants, boots, weapon, optic) as separate draw calls per player multiplies draw calls by 8x across 30–100 players, instantly CPU-bottlenecking mobile drivers. *Rule:* Merge skinned parts into consolidated buffers/atlases per character or strictly cap active material sections.
2. **Exceeding 4 Skin Influences (or 2 on Low-Tier LODs):** Unpruned micro-weights (`0.003` from a stray spine bone) silently truncate on mobile GPU skinning pipelines, causing exploding vertices during sprint/prone animations.
3. **Optimizing LODs Purely by Geometric Error Instead of Silhouette & Pixel Loss:** Auto-decimation without silhouette weighting collapses finger tips, weapon sights, and helmet rims while leaving dense flat polygons on torsos—precisely why TiMi built Mythal.
4. **Skipping Device-Thermal & Frame-Pacing Validation:** An asset that renders at 60 FPS for 30 seconds on a cooled flagship phone can throttle to 28 FPS after 8 minutes due to excessive shader instructions, alpha overdraw (smoke/hair/foliage), or uncompressed texture bandwidth.

#### Concrete Double-Work Preventers & Speed Multipliers
- **Master Skeleton + Modular Attachment Contracts:** Standardized biped bone naming/orientations across hundreds of skins allow instant animation library reuse and automated weight transfer.
- **Differentiable Automated LOD Pipelines (Mythal):** Eliminates weeks of manual LOD1–LOD3 re-retopology and re-baking per cosmetic drop.
- **Automated Outsource Validation Gates:** DCC pre-submission Python validators reject bad UVs, wrong scale, missing padding, or broken naming *at the vendor's workstation* before files ever touch Perforce.
- **Continuous Automated Stutter Telemetry (Metaperf):** Catches expensive shaders or unstreamed textures immediately after check-in rather than during final certification crunch.

---

### 1.2 Game Science (*Black Myth: Wukong*) — High-Leverage UE5 AAA Production

Game Science demonstrated how a lean studio—starting with ~13–30 founders and scaling to roughly **140 internal employees** supported by hundreds of external outsourcing/co-dev collaborators `[Documented]`—shipped a sprawling, visually benchmarked AAA action RPG by aggressively matching **Unreal Engine 5's strengths** to their asset strategy rather than building redundant manual pipelines.

#### End-to-End Pipeline Stages & Handoff Rules

Game Science split its production into **two radically different tracks** to maximize output per internal headcount:

```mermaid
flowchart TB
    subgraph ENV["Track A: Environments & Cultural Heritage (Scan-First / Nanite)"]
        E1["On-Site Capture\n(Shanxi Temples, Dazu Rock Carvings:\nPhotogrammetry + Laser Scan)"] --> E2["Raw Dense Mesh Reconstruction\n(5M–50M Polygons + Delighting)"]
        E2 --> E3["Cleanup, Modular Slicing & Material Calibration\n(Skip Manual Low-Poly Retopo & Normal Bake!)"]
        E3 --> E4["UE5 Nanite Static Mesh Assembly\n+ Dynamic Lumen GI / Foliage Interaction"]
    end
    subgraph CHAR["Track B: Destined One, Yaoguai & Bosses (Sculpt-First / Skeletal)"]
        C1["Concept & Combat Archetype Brief\n(Silhouette, Weapon Reach, Phase Changes)"] --> C2["Gameplay Proxy & Combat Blockout\n(Hitbox, Staff/Boss Timing, Mocap Previs)"]
        C2 --> C3["High-Poly ZBrush / Marvelous Sculpt\n(Mythological Armor, Anatomy, Fabrics)"]
        C3 --> C4["Traditional Retopo, UVs & Baking\n(Skeletal Mesh — Non-Nanite in Early UE5)"]
        C4 --> C5["Hybrid Groom / Fur Cards + Rigging\n(Hair/Fur Binding + Cloth/Chaos Secondary)"]
        C5 --> C6["Mocap + Keyframe Combat Polish\n(Hitstop, Physical Fog/Foliage Coupling)"]
    end
```

1. **Mid-Production Engine Pivot (`[Documented]`):** Game Science pivoted mid-development from UE4 to **Unreal Engine 5** specifically because **Nanite** and **Lumen** eliminated the two most labor-intensive bottlenecks for a ~140-person AAA team: manual environment LOD/bake authoring and static lightmap UV2 authoring/baking across gigantic architectural levels.
2. **Cultural Heritage Scan-to-Nanite Handoff (`[Documented]`):** Scanning teams traveled across China—most famously to **Shanxi province** (e.g., Xiaoxitian / Little Western Paradise, Stork Tower, ancient wooden temples) and the **Dazu Rock Carvings**—capturing raw photogrammetry and laser scans ranging from **5–6 million polygons** up to **20–50 million faces** for dense temple reliefs. Instead of burning thousands of artist hours manually retopologizing statues and baking normal maps, Game Science ingested cleaned, delighted high-poly meshes directly into **UE5 Nanite**, letting virtualized micropolygon streaming handle screen-space LOD automatically.
3. **Character & Boss Skeletal Track (`[Documented]` / `[Observed Range]`):** Because *Black Myth: Wukong* was engineered on early UE5 (before Nanite Skeletal Meshes matured into a shipping runtime feature), the Destined One and 80+ bosses/Yaoguai followed a **disciplined traditional skeletal mesh pipeline**: sculpted high-poly -> clean deforming low-poly retopo -> MikkTSpace normal/roughness/SSS bakes -> skeletal rigging + cloth/fur attachments.

#### Microscopic Production Details
- **Fur & Hair — Hybrid Groom Strands vs. Cards (`[Documented]` / `[Observed Range]`):**
  Rendering a primate protagonist (and dozens of wolf, tiger, bear, and dragon bosses) required balancing cinematic density against fast 60 FPS combat readability. Game Science combined **UE5 strand-based Grooms** (Alembic hair curves bound to skeletal meshes with real-time dynamic response for hero close-ups and prominent manes) with **optimized fur/hair cards and aggressive distance LOD fallbacks** so GPU rasterization and physics didn't collapse during boss encounters.
- **Lumen + PC Path Tracing vs. Console Reality (`[Documented]` — Digital Foundry):**
  *Black Myth: Wukong* leveraged Lumen dynamic GI across shadowy scanned temple interiors and full hardware ray tracing on PC (including real-time ray-traced reflections and interactive **water caustics** when fighting in shallow pools). However, Digital Foundry's technical audit revealed critical production trade-offs:
  - On PS5, running heavy UE5 Lumen + Nanite + dense fur/particles required aggressive **FSR upscaling** (introducing temporal shimmering on fine alpha/foliage layers) and **Frame Generation in Performance Mode** (interpolating from a lower native framerate, adding noticeable input latency in timing-sensitive dodge combat).
  - In several zones, ultra-dense Nanite geometry contrasted against stretched or lower-resolution tiling textures where texel density hadn't kept pace with geometric density.
- **Combat Animation & World Reactivity (`[Documented]`):**
  Combat feel relies on tight melee responsiveness paired with **physical environmental coupling**: staff swings, dodges, and heavy boss impacts dynamically displace volumetric fog, kick up particles, and physically deform surrounding foliage and water surfaces, amplifying perceived weight beyond the character rig alone.

#### Forbidden Anti-Patterns & Hard-Won Lessons
1. **Assuming Nanite Fixes Texel Density:** Dropping a 20M-poly Nanite statue onto a surface with low-res stretched textures creates an immediate visual disconnect (explicitly flagged in Digital Foundry's analysis). High geometric frequency still requires calibrated micro-detail tiling/blending shaders.
2. **Stacking Uncapped Fur Grooms + Heavy Alpha Particles in Boss Arenas:** Dense strand-based fur combined with volumetric fog and translucent spell VFX creates severe GPU overdraw spikes on mid-range GPUs and consoles; fur LOD transitions must switch from strands to cards/shells aggressively as camera distance or screen coverage drops.
3. **Relying on Frame Generation to Hit 60 FPS in Precision Action Combat:** Interpolating 30fps -> 60fps via frame generation preserves smooth visuals on screenshots/trailers but injects input latency and HUD/motion artifacts during tight dodge-roll parry windows.
4. **Trying to Build 100% Bespoke Environments with a ~140-Person Team:** Without photogrammetry + Nanite + strategic outsourcing of secondary monsters/props, a team of 140 could never have shipped six distinct biome chapters at AAA density.

#### Double-Work Preventers & Force Multipliers
- **Scan-Direct-to-Nanite Bypass:** Completely deleted the manual low-poly retopo, cage baking, and LOD0–LOD4 authoring loop for thousands of intricate cultural statues, temple eaves, and rock formations.
- **Dynamic Lumen Bypass:** Eliminated lightmap UV2 unwrapping, padding debugging, and overnight lightmass farm bakes across massive multi-hour chapters.
- **Modular Outsource Co-Dev:** Internal leads owned combat feel, hero protagonist, key boss designs, lighting mood, and UE5 tech art, while vetted external vendors produced high-volume Yaoguai variants and environmental dressing against strict material/lighting calibration standards.

---

## 2. Riot Games (*League of Legends*, *Wild Rift*, *VALORANT*, *2XKO*)

Riot Games operates four radically different visual pipelines—top-down hand-painted MOBA (*LoL*), dual-model mobile PBR MOBA (*Wild Rift*), 128-tick tactical FPS (*VALORANT*), and stylized 2.5D tag fighter (*2XKO*)—united by one ruthless non-negotiable engineering law: **Gameplay Readability and Frame-Rate Accessibility Always Override Photorealistic Fidelity.**

### 2.1 *League of Legends* & *League of Legends: Wild Rift*

#### End-to-End Champion & Skin Production Pipeline (`[Documented]` — Jeremy Lee GDC Talk & Riot Dev Blogs)

In *"Creating 'League of Legends' Champions: Our Production Framework Revealed"* (Jeremy Lee, GDC), Riot revealed how champion teams eliminate costly late-stage rework by validating gameplay kits *before* committing to final 3D modeling or skin production:

```mermaid
flowchart LR
    S1["1. Ideation & Concept\n(Core Fantasy, Silhouette Hooks,\n3/4 Camera Sketch)"] --> S2["2. Gameplay Greybox / Proxy\n(Primitive Mesh + Proxy Rig in Engine;\nKit, Hitbox & Reach Locked)"]
    S2 --> S3["3. High-Poly Sculpt & AO Bake\n(Chunky Stylized Forms;\nZero Micro-Noise)"]
    S3 --> S4["4. Low-Poly Retopo & UV Pack\n(Single 2K Sheet Target;\nMirrored Symmetry Reuse)"]
    S4 --> S5["5. Hand-Painted Texturing\n(Baked AO Base -> Value Gradient\n-> Localized Focal Detail)"]
    S5 --> S6["6. Master Rigging (.skl/.skn)\n(Skin-Compatible Skeleton +\nSecondary Cloth/Hair Chains)"]
    S6 --> S7["7. Camera-Adjusted Anim & VFX\n(3/4 Exaggerated Poses +\nReadability Audit on Rift)"]
    S7 -. "Skin Factory Reuse" .-> SK["Live-Service Skins\n(Reuse Base .skl & Core Animations;\nSwap Mesh/Textures/VFX Only)"]
```

**Exact Stage Handoff Rules:**
- **Proxy Gate Lock:** Designers iterate abilities, attack ranges, and collision radii using rough greybox geometry and proxy rigs inside Summoner's Rift. High-poly sculpting does **not** begin until gameplay mechanics, weapon silhouette, and locomotion footprint stabilize—preventing complete asset scraps when an ability changes.
- **In-Game Camera Validation Gate:** Every concept, sculpt, and painted texture is evaluated at **exact Summoner's Rift orthographic/3/4 top-down camera distance**, never solely zoomed into a Maya beauty viewport.
- **Skin-Compatibility Handoff:** Base champion skeletons (`.skl`) and skinned mesh slots (`.skn`) are structured with clean joint hierarchies and predictable attachment sockets so future Skins teams (often separate pods or outsource partners like Envar Studio) can build Epic/Legendary skins directly atop the base rig without re-authoring 40+ locomotion and ability clips.

#### Microscopic Production Details — *League of Legends* Character Art Discipline (`[Documented]`)

Riot's *League of Legends* character art discipline—documented across the **2014 Summoner's Rift Visual Update** dev blogs (*"Defining the Rift's Visual Style"*), Riot's official Portfolio Guidelines and publicly released *League of Legends VFX Style Guide* PDF, Riot-hosted Polycount Art Contests, and **Katia (Yekaterina) Bourykina**'s Gnomon School breakdown of **Ahri's *League of Legends* ASU (Art & Sustainability Update)** (modernization, modeling for animation, UV efficiency, and greyscale-to-gradient texturing)—is widely summarized in the industry around the **"So Much Detail" / "Areas of Focus vs. Areas of Rest"** philosophy *(provenance note: unlike the public LoL VFX Style Guide PDF and Summoner's Rift dev blogs, Riot has not published a standalone public Character Art Style Guide PDF formally titled "So Much Detail")*. Its core technical rules enforce four strict visual pillars:

1. **"Areas of Focus vs. Areas of Rest" (Detail Budgeting):**
   - Never distribute high-frequency detail evenly across a character. Intricate runes, metal trim, stitching, and high contrast are tightly clustered on **Areas of Focus** (the face, upper chest/shoulders, and primary weapon/silhouetted identifier like Senna's cannon or Diana's crescent blade).
   - Lower armor, trousers, capes, and secondary surfaces act as **Areas of Rest** (broad smooth gradients, compressed value ranges) so eyes lock onto gameplay telegraphs instantaneously during 5v5 teamfights.
2. **The Top-Down Value Gradient ("Dark Feet -> Bright Head/Weapon"):**
   - Because the camera looks down onto Summoner's Rift, textures are painted with an intentional **vertical value ramp**: boots and lower legs are darkened and lowered in contrast to ground the champion cleanly against terrain and ground-targeted spell telegraphs, brightening progressively up to the highest-value, highest-contrast focal zone at the **chest, head, and weapon**.
   - Assets must pass a **strict grayscale readability check** before hue is ever evaluated.
3. **Hue Shifting & Localized Saturation Budgets:**
   - Pure high saturation is strictly rationed for magic cores, glowing eyes, and active gameplay states. Leather, cloth, and metal use mid-to-low saturation tinted with ambient cool shadows and warm directional top-light—preventing champions from becoming unreadable "rainbow noise" against the muted Rift environment.
4. **Camera-Angle Silhouette & Proportion Exaggeration:**
   - Human proportions are deliberately cheated for the 3/4 overhead view: heads, hands, pauldrons, weapons, and hair masses are scaled **10%–35% larger** `[Observed Range]` than anatomically realistic proportions, and silhouettes must read cleanly as solid black cutouts against the map.
5. **Single-Sheet Hand-Painted Texture Economy (`[Documented]` — Riot Polycount Specs):**
   - PC *League of Legends* relies primarily on **hand-painted diffuse textures** (typically a **single 2048×2048 diffuse sheet** for modern champions/skins, historically 512–1024 on legacy models) built atop a soft baked Ambient Occlusion pass, using unlit or lightweight custom stylized shaders rather than heavy multi-map photoreal PBR.
   - **Aggressive UV Mirroring & Priority Weighting:** Symmetrical boots, bracers, and pauldrons stack/mirror UVs to donate maximum texel density to the head, hair, upper torso, and weapon.

#### The *Wild Rift* Dual-Asset Split Architecture (`[Documented]` — Unity Engine)

When Riot rebuilt *League of Legends* from scratch for mobile in **Unity** (*League of Legends: Wild Rift*), they solved the classic mobile paradox—*players demand gorgeous close-up skin previews to buy cosmetics, yet matches must hold 60–120 FPS with 10 champions and VFX onscreen*—by engineering **two completely separate 3D character models per champion/skin**:

| Dimension | *Wild Rift* Display / Showcase Model (Menus, Draft, Skin Preview) | *Wild Rift* In-Game Gameplay Model (Active 5v5 Match) |
| :--- | :--- | :--- |
| **Rendering Context** | Single hero rendered close-up with bespoke studio lighting | 10 champions + minions + jungle + VFX + map simultaneously |
| **Polygon Budget** `[Observed Range]` | High-density (~25k–55k+ tris) with modeled trim, hair clumps, and clean facial loops | Heavily optimized (~5k–15k tris) with silhouette-first low-poly geometry |
| **Texture & Shader Pipeline** `[Documented]` | **Hand-Painted + Mobile PBR Hybrid** (Albedo, Normal, Metallic/Roughness, stylized rim light, higher-res multi-map/UDIM-grade layouts; Substance Painter Position-Map vertical gradients) | Compressed mobile textures, micro-details baked into simplified maps/diffuse, stripped shader instruction count |
| **Facial & Secondary Rig** `[Documented]` | Complex facial blendshapes/joints + animated showcase entrance choreography | Minimal/baked facial expression, strict bone cap, simplified secondary motion |
| **Artistic Proportion Cheat** | Closer to heroic cinematic proportions for close-up camera appeal | Exaggerated top-down proportions matching isometric readability |

#### Forbidden Anti-Patterns & Double-Work Preventers (*LoL* & *Wild Rift*)
- **Forbidden Anti-Patterns:**
  - *Photorealistic noise / photo-sourced textures:* High-frequency leather grain or noisy metal scratches shimmer into muddy gray mush when zoomed out to MOBA camera height.
  - *Breaking a Champion's Core Silhouette in a Skin:* If a skin alters a champion's silhouette, weapon hold, or gait so heavily that a player mistakes Lux for Morgana during a 200ms teamfight, competitive clarity fails—Riot enforces strict **Silhouette & Idle-Posture Parity** across all skins.
  - *Using Showcase Models in Gameplay:* Attempting to auto-LOD a showcase model straight into mobile gameplay leaves wasteful facial topology, unnecessary material slots, and wrong camera proportions.
- **Double-Work Preventers:**
  - **Shared Base Champion Skeletons (`.skl`)** across dozens of skins (only Ultimate/Legendary tiers earn full new animation suites).
  - **Procedural Substance Painter Value-Gradient Templates** (using baked Position Maps to enforce the dark-feet-to-bright-head value ramp automatically across outsource and in-house artists).
  - **Proxy-First Champion Prototyping** locking gameplay hitboxes and attack timings months before final art polish.

---

### 2.2 *VALORANT* — Competitive 128-Tick Tactical Asset Engineering

Built in **Unreal Engine 4** and architected from day one around **128-tick servers** and global hardware inclusivity—targeting **30 FPS on decade-old Intel HD 4000 integrated graphics** while scaling cleanly to **144+ FPS** on mid-range CPUs `[Documented]`—*VALORANT* treats every polygon, shader instruction, and albedo value as a competitive integrity variable.

#### End-to-End Agent & Weapon Skin Pipeline

```mermaid
flowchart LR
    V1["1. Readability & Silhouette Concept\n(Grayscale Contrast vs. Map Wall Palette)"] --> V2["2. Uniform Hitbox & Master Rig Fit\n(100% Identical Capsule/Head/Body Hitboxes)"]
    V2 --> V3["3. Clean High-Poly -> Low-Poly\n(Broad Geometric Planes, Minimal Micro-Noise)"]
    V3 --> V4["4. Albedo + Normal + MAER Packing\n(Strict Albedo Value Clamping;\nPacked 4-Channel Mask)"]
    V4 --> V5["5. Competitive Shader Calibration\n(Friend/Foe Fresnel + Clamped Depth Brightening)"]
    V5 --> V6["6. 1P vs. 3P Weapon/VFX Partition\n(Rich 1P Shaders/Reloads;\nStripped Clean 3P Silhouettes)"]
```

#### Microscopic Production Details (`[Documented]` — Riot Tech Blog: *"VALORANT Shaders and Gameplay Clarity"* by Brandon "mochi" Wang)

1. **Moby Francke's Grayscale Readability Hierarchy (`[Documented]`):**
   Influenced by Art Director **Moby Francke** (bringing *Team Fortress 2*'s value-separation doctrine from Valve), *VALORANT* environments and agents pass mandatory **grayscale value-separation audits** before color is finalized. Architectural walls use clean, low-frequency, value-clamped surfaces—specifically avoiding dark black corners or noisy rubble—so agents' mid-to-high-contrast silhouettes pop instantaneously at any angle.
2. **Streamlined Texture Packing — `MAER` Maps (`[Documented]`):**
   To minimize VRAM bandwidth and texture fetches on integrated GPUs like Intel HD 4000, character and weapon shaders pack four material properties into a single **MAER** texture alongside **Albedo (Base Color)** and **Normal**:
   ```text
   VALORANT Character / Weapon Material Texture Stack (Documented: Riot Tech Blog)
   ├── BaseColor (Albedo)  -> Hand-painted / stylized clean color, strictly value-clamped
   ├── Normal              -> Tangent-space baked micro-planes & clean bevels
   └── MAER (RGBA Packed)  -> Single texture lookup saving VRAM & sampler bandwidth:
       ├── R = Metallic          (Binary/clean metal vs dielectric separation)
       ├── G = Ambient Occlusion (Art-directed crevice depth — never muddy black)
       ├── B = Emissive          (Self-lit tactical accents / glowing cores)
       └── A = Roughness         (Controls stylized specular sharpness)
   ```
3. **Gradient Lambert Shading & Panoramic Specular Hotspots (`[Documented]`):**
   Standard physical lighting creates overly dark, harsh shadows that let agents vanish into map recesses, while multiple dynamic lights tank frame rates on low-end GPUs. In *"VALORANT Shaders and Gameplay Clarity,"* Brandon "mochi" Wang detailed Riot's proprietary **Gradient Lambert** model—an extension of Valve's Half Lambert that remaps the single-light Lambertian dot product to $[0, 1]$ and samples an artist-authored **gradient texture**. This gives artists direct, independent control over **highlight, mid-tone, and core shadow** brightness without expensive multi-light runtime passes. For glossy surfaces, *VALORANT* replaces heavy dynamic reflection probes with lightweight **panoramic reflections paired with artist-painted HDR hotspots**.
4. **Friend-or-Foe Fresnel Highlights (`[Documented]`):**
   Rather than relying solely on diffuse albedo contrast (which fails in dark shadows or chaotic ability smoke), *VALORANT* injects a custom **Fresnel edge-lighting pass** onto grazing angles of character models:
   - **Enemy Fresnel:** Distinct **red** rim highlight (also configurable for colorblind accessibility—yellow/purple—via team highlight color).
   - **Ally Fresnel:** Neutral, soft **blue** rim highlight.
   - **Overhead Spotlight Modulation:** To keep characters looking grounded instead of neon-outlined cartoons, the shader weights the Fresnel toward **up-facing grazing normals** and concentrates intensity on the **upper torso and head**, naturally guiding crosshair placement toward head-level!
5. **Depth-Based Visibility Modulation (`[Documented]`):**
   Fine texture details dissolve into sub-pixel noise across long tactical sightlines (e.g., Haven C-Long or Ascent A-Main). *VALORANT*'s character shader dynamically reads camera depth: as distance increases, the shader **subtly brightens the agent** and **expands/strengthens the enemy Fresnel rim**, strictly **clamped** at maximum bounds so visibility stays fair without breaking visual cohesion.
6. **1st-Person vs. 3rd-Person Weapon Skin Partitioning (`[Documented]`):**
   Riot's weapon artists and engineers collaborate on bespoke shaders for premium skin lines (e.g., *Spline*, *Prism*, *Nebula*—leveraging custom refractive/parallax/emissive shaders rather than bloated geometry). Critically:
   - **First-Person Viewmodel (`1P`):** Front-loads high triangle density, custom reload animations, reactive audio, and elaborate kill-finisher VFX visible to the wielder/spectators.
   - **Third-Person World Model (`3P`):** Aggressively stripped of expensive geometry, heavy particle loops, and distracting silhouette extensions so **opponents see clean, consistent weapon reads with zero frame drops or pay-to-lose visual giveaways**.
7. **CPU-Bound 144+ FPS Engineering Discipline (`[Documented]`):**
   Because tactical shooters at high refresh rates become **CPU-bound** long before GPU-bound, *VALORANT* minimizes draw calls, uses heavily **baked static lighting** on maps (zero heavy real-time GI overhead), and restricts dynamic skeletal/cloth simulation bones so mid-range CPUs (e.g., Intel i5-9400F tier) sustain locked 144+ FPS on 128-tick servers.

#### Forbidden Anti-Patterns & Double-Work Preventers (*VALORANT*)
- **Forbidden Anti-Patterns:**
  - *Non-Uniform Agent Hitboxes or Silhouette Bloat:* Large capes, oversized helmets, or asymmetrical shoulder armor that visually exceed the universal agent hitbox violate competitive fairness ("I shot their shoulder and it didn't register!").
  - *Dark, Unclamped Environment Albedos or High-Frequency Wall Clutter:* Creates "camo corners" where dark-clad agents (e.g., Omen, Viper) become invisible.
  - *Shipping Unprofiled Skin VFX in 3rd-Person:* Any cosmetic shader or particle that dips 1% low FPS on min-spec hardware or leaks player position through smoke fails Riot's competitive QA gate.
- **Double-Work Preventers:**
  - **Universal Master Humanoid Rig & Standardized Hitbox Capsule:** Every agent shares core tactical locomotion, weapon-hold sockets, and identical gameplay hitbox metrics, letting all weapon animations and skins plug into every new agent instantly.
  - **Parameterized Skin Master Shaders:** Engineers build reusable shader templates (parallax galaxy, refractive crystal, reactive emissive) so weapon artists author new skin tiers via texture/parameter swaps instead of bespoke per-gun HLSL.

---

### 2.3 *2XKO* (Formerly *Project L*) — Stylized 2.5D Fighter Pipeline in Unreal Engine

Translating *League of Legends* champions into a high-speed 2v2 tag fighting game in **Unreal Engine** `[Documented]` required Riot to abandon standard PBR altogether and adopt a fighting-game **2D-in-3D illustration pipeline**. In the Gnomon School livestream ***"Stylized 3D Character Art with Riot Games' Katia Bourykina and Blair Armitage,"*** **Blair Armitage** specifically broke down adapting Ahri into ***2XKO*** (*Project L*)—covering cel-shaded lookdev, custom vertex normals, paint maps, and UV optimization—contrasted directly against **Katia (Yekaterina) Bourykina**'s work leading Ahri's ***League of Legends* ASU** `[Documented]`.

#### End-to-End Fighter Asset Pipeline & Handoff Rules

```mermaid
flowchart LR
    F1["1. Champion Adaptation Concept\n(2D Comic Shape Language + Silhouette Key Poses)"] --> F2["2. Combat Blockout & Frame-Data Proxy\n(Startup / Active / Recovery Hitbox Lock)"]
    F2 --> F3["3. Stylized Low/Mid-Poly Modeling\n(Clean Planar Topology Engineered for Shading Bands)"]
    F3 --> F4["4. Custom Vertex Normal Editing\n(Proxy Normal Transfer + Split-Normal Cleanup)"]
    F4 --> F5["5. Stylized Paint Maps & Toon Shader\n(Clamped Lighting Bands, Gradient/AO Masks, Outlines)"]
    F5 --> F6["6. Fighter Rig + Smear/Deform Cheats\n(Breakable Limbs, Camera-Facing Cheats, VFX Sync)"]
    F6 --> F7["7. Hand-Keyed Stepped/Snappy Anim\n(60fps Input Logic + Stylized Key Pose Timing)"]
```

#### Microscopic Production Details (`[Documented]` & `[Observed Range]` Fighting-Game NPR Standard)

1. **Custom Edited & Transferred Vertex Normals (`[Documented]`):**
   Standard auto-smoothed 3D normals wrap lighting smoothly around cheeks, muscles, and cylinders—instantly screaming "plastic 3D model." In *2XKO*'s stylized pipeline (building on the foundational fighting-game NPR principles established by Arc System Works' *Guilty Gear Xrd*/*Strive* GDC talks), artists **manually edit or transfer vertex normals** from clean simplified proxy geometry (spheres/planes) onto character faces and limbs. This forces shadows to break along crisp, hand-drawn comic planes and guarantees uniform outward extrusion along hard-surface seams.
2. **Inverted-Hull Outlines & Variable Ink Line Control:**
   To keep four simultaneous fighters (2v2 tag + assists + massive spell VFX) legible against vibrant stages, character meshes combine **camera-distance-scaled inverted-hull outlines** (extruded along custom smoothed normals to avoid gaps at UV/hard-edge splits) with painted/vertex-weighted line-width modulation and selective screen-space/stencil edge refinements.
3. **Clamped Toon Shading & Stylized Paint Maps (`[Documented]`):**
   Instead of letting real-time stage lighting muddle fighter contrast, custom Unreal Engine materials clamp diffuse lighting into crisp stylized bands, augmented by artist-authored **gradient and occlusion paint maps** that manually lock shadow placements regardless of where a character jumps or crosses up on stage.
4. **Stepped / Snappy Keyframe Animation & Geometric Smear Cheats (`[Documented]` / `[Observed Range]`):**
   - Pure smooth 60fps spline interpolation makes comic-styled fighters look weightless and rubbery. Modern stylized fighters separate **60fps gameplay simulation/input logic** from **snappy, exaggerated hand-keyed pose transitions** (incorporating stepped holds/limited-animation beats on impact and anticipation without sacrificing frame-accurate startup/active/recovery readability).
   - Standard post-process motion blur turns fast punches and dashes into muddy smears. Instead, animators and tech artists deploy **geometric smear frames, stretched limb deformers, and silhouette-breaking squash-and-stretch cheats** authored directly into attack frames.

#### Forbidden Anti-Patterns & Double-Work Preventers (*2XKO*)
- **Forbidden Anti-Patterns:**
  - *Leaving Default Auto-Calculated Normals on Anime/Comic Faces:* Produces harsh triangular "cereal-box" nose and cheek shadows whenever a character turns away from the stage key light.
  - *Enabling Default Unreal TAA Motion Blur on Fast Attacks:* Destroys silhouette readability on 3–6 frame jabs and turns stepped impact poses into ghosted mush.
  - *Mirroring Asymmetric Fighter Meshes Without Flipping Light/Silhouette Logic:* In 2D-plane fighters, characters constantly switch P1 (left) and P2 (right) sides—rigs and shaders must evaluate camera-facing cheats cleanly on both facings so a character's back doesn't awkwardly turn to the camera mid-combo.
- **Double-Work Preventers:**
  - **Shared Fighter Shader & Normal-Transfer DCC Tooling:** Automated proxy-normal transfer scripts and master Unreal toon materials ensure every champion and future skin automatically inherits consistent ink thickness, lighting band thresholds, and stage-contrast isolation.
  - **Frame-Data Proxy Prototyping Before Final Character Polish:** Attack startup, hitbox reach, and tag-assist timing lock on proxy rigs so sculpts and custom normal edits aren't shattered by gameplay balance reworks.

---

## 3. HoYoverse & Kuro Games — Industrialized Anime NPR Pipelines

Modern Chinese anime action-RPG studios transformed 3D Non-Photorealistic Rendering (NPR) from an indie niche into a global cross-platform powerhouse shipping on smartphones, PCs, and PlayStation 5 every 6 weeks. Unlike photoreal pipelines that rely on physically accurate light bounce, anime NPR pipelines are **art-directed optical illusions** where shaders, vertex attributes, custom normals, and SDF textures override standard 3D math so characters read like high-budget 2D cel animation from every camera angle.

### 3.1 HoYoverse (*Genshin Impact*, *Honkai: Star Rail*, *Zenless Zone Zero*)

Built on heavily customized **Unity** pipelines `[Documented]`—and publicly contextualized by miHoYo's **Unite Shanghai / Unite Tokyo (2017–2018)** technical talks (*Honkai Impact 3rd* toon rendering) and **GDC 2021 Advanced Graphics Summit** session *"'Genshin Impact': Crafting an Anime Style Open World"* by Co-Founder/CEO/Producer **Haoyu "Hugh" Cai** `[Documented]`—HoYoverse's character pipeline is one of the most dissected NPR architectures in the industry.

#### End-to-End Live-Service Character Pipeline (6-Week Patch Cadence)

```mermaid
flowchart LR
    H1["1. Archetype & Concept Lock\n(Select Base Body Template OR\nZZZ Bespoke Proportion Spec)"] --> H2["2. Base Mesh Fit & Proxy Rig\n(Verify Traversal/Weapon Fit on\nShared Archetype Skeleton)"]
    H2 --> H3["3. Clean Anime Retopo & UV Authoring\n(Zero Sculpt Noise; Exact Edge Loops\nfor Clean Cel Shadow Boundaries)"]
    H3 --> H4["4. Custom Normal & Vertex-Color Pass\n(Edited Face Normals + Smoothed Outline\nNormals + VC Alpha Outline Width)"]
    H4 --> H5["5. Multi-Channel Map Authoring\n(Diffuse + _LightMap RGBA +\nFace SDF + 2D Shadow Ramp)"]
    H5 --> H6["6. Rigging, Facial & Spring Physics\n(Base Transfer + Hair/Coat Spring Bones;\nZZZ Hybrid Joint/Morph/Swap Face)"]
    H6 --> H7["7. Unity NPR Lookdev & Stress QA\n(Day/Night Ramp Swap, Mobile Thermal,\nMulti-Angle Silhouette Check)"]
```

**Strict Stage-by-Stage Handoff Rules:**
1. **Archetype Selection Before Modeling (Gate 1):** In *Genshin Impact* and *Honkai: Star Rail*, character art begins by locking the character onto a standardized base template—locking exact height, limb ratios, eye-line height, and weapon socket clearances before costume design is finalized.
2. **Topology-As-Shading Handoff (Gate 3):** Unlike PBR pipelines where messy triangles can hide under a baked 4K normal map, anime cel shaders evaluate vertex normals directly. Retopology must deliver razor-clean, artifact-free surface flow around faces, bangs, knees, and pleats—any pinched pole immediately creates an ugly jagged cel-shadow spike.
3. **Vertex-Attribute Bake Gate (Gate 4):** Before export to Unity, DCC scripts bake **smoothed outline normals** into auxiliary vertex streams (`Vertex Color RGB` or `Tangent`), paint **Vertex Color Alpha** for outline thickness tapering, and validate custom edited facial normals so the shader receives clean data streams that survive GPU skinning.
4. **Day/Night Ramp Validation (Gate 7):** Characters are verified across full time-of-day lighting curves (bright noon, golden dusk, deep night) using HoYoverse's multi-row Shadow Ramp lookup textures so shadows shift gracefully into cool lavenders/blues at night instead of muddy gray.

#### Microscopic Production Details — HoYoverse NPR Shader & Mesh Architecture

1. **Custom Edited Facial Normals + SDF (Signed Distance Field) Face Shadow Maps (`[Documented]` / `[Observed Range]`):**
   Evaluating standard $N \cdot L$ on a realistic 3D anime nose and cheek produces hideous, jagged triangle shadows ("cereal-box face") whenever the sun rotates. HoYoverse eliminates this via two synergistic techniques:
   - **Custom Edited Face Normals:** Vertex normals across cheeks, nose, and forehead are transferred/blended from a simplified smooth ellipsoid/sphere so specular and rim responses stay clean and flat like 2D cel art.
   - **SDF Face Shadow Map Lookup:** Instead of trusting mesh normals for facial shadows, the face uses a dedicated grayscale **Signed Distance Field (SDF)** texture encoding artist-drawn shadow shapes across every horizontal light angle (0° front-lit -> 90° half-shadowed -> 180° backlit). At runtime, the shader projects the directional light onto the head bone's local horizontal plane:
   ```text
   HoYoverse Head-Local SDF Face Shadow Evaluation (Conceptual Shader Math)
   Conventions:
     - LightDir points FROM surface TOWARD light source.
     - SDF texture encoding: 1.0 = pixels lit FIRST (bright front-facing core),
                             0.0 = pixels lit LAST / shadowed FIRST (deep side cheek).
   -------------------------------------------------------------------------
   1. Project LightDir onto head's XZ plane -> LightDirXZ (normalized)
   2. Compute Right-vs-Left side sign:  side = dot(HeadRight, LightDirXZ)
      -> If light is on the right, flip SDF texture U coordinate (1.0 - uv.x)
   3. Compute Forward alignment:        frontDot = dot(HeadForward, LightDirXZ)
      -> Remap [-1, 1] into threshold range [0, 1]:  threshold = 1.0 - (frontDot * 0.5 + 0.5)
         (frontDot = +1 [front-lit] -> threshold = 0.0;
          frontDot =  0 [90° side]  -> threshold = 0.5 [half-shadow isoline];
          frontDot = -1 [back-lit]  -> threshold = 1.0)
   4. Sample SDF map at (flipped_u, uv.y) -> sdfValue
   5. Boundary-Safe Evaluation (prevents smoothstep(-s, +s, 0.0) == 0.5 mid-shadow
      on 0.0-encoded pixels when front-lit, or 1.0-encoded pixels when back-lit):
      -> Remap threshold across [-softness, 1.0 + softness] (or bias threshold by
         ±epsilon / clamp strictly at frontDot == ±1.0)
      -> LitFactor = smoothstep(threshold - softness, threshold + softness, sdfValue)
         (Outputs 1.0 = FULLY LIT, 0.0 = FULLY SHADOWED)
      Result: Crisp, artist-authored 2D anime cheek/nose shadow that slides smoothly
              around the face at ANY 360-degree sun or cutscene light angle!
   ```

2. **Multi-Channel `_LightMap` RGBA Packing & 2D Shadow Ramps (`[Observed Range]` — Verified Unity Asset & Shader Analyses):**
   Rather than using standard PBR Roughness/Metallic maps, HoYoverse packs non-standard cel-shading control masks into a single `_LightMap` texture per character mesh (with minor variations between body, hair, and weapon shaders across game versions):

   | `_LightMap` Channel | Primary Function | Exact Production Values & Behavior |
   | :--- | :--- | :--- |
   | **Red (`R`)** | **Metallic / Specular Reflection Intensity** | `0` (Black) = Matte cloth/skin; `255` (White) = High-reflectivity metal, latex, crystal, polished gems |
   | **Green (`G`)** | **Shadow AO & Shadow Ramp Threshold** | `0.0` (Black) = Permanent hard shadow (under chin/collar crevices); `~0.5` (Mid-gray, 128) = Standard dynamic $N \cdot L$ shadow response; `1.0` (White) = Always lit, ignores shadow (eyes, bright trim) |
   | **Blue (`B`)** | **Specular Sharpness / Highlight Mask** | Controls highlight tightness/intensity for metallic/gloss regions (`0` = no shine, `255` = tight pinpoint highlight); also used in some passes for outline depth/index control |
   | **Alpha (`A`)** | **Material / Ramp ID Mask** | Discrete grayscale bands map pixels to specific **rows of a 2D Shadow Ramp Texture** (e.g., Row 1 = Skin warm soft ramp, Row 2 = Silk soft ramp, Row 3 = Metal sharp cool ramp, Row 4 = Matte cloth), often split into upper/lower halves for **Day vs. Night** palettes! |

3. **Inverted-Hull Outlines: Smoothed Normals, Vertex Color Alpha & Clip-Space Z-Offset (`[Documented]` — Unite Talks & Verified Shader Analyses):**
   Extruding a back-face-culled duplicate mesh along standard split mesh normals splits open ugly gaps at every UV seam and hard armor edge. HoYoverse's outline pass solves every single failure mode simultaneously:
   - **Smoothed Outline Normals Stored in Auxiliary Vertex Data:** A DCC script averages vertex normals across coincident hard-edge vertices and bakes those smoothed direction vectors into the mesh's **Vertex Color RGB** or **custom Tangent (`TANGENT`)** stream. Storing them in tangent space ensures the outline direction rotates accurately during skeletal skinning!
   - **Per-Vertex Line Width (`Vertex Color Alpha`):** Artists paint **Vertex Color Alpha** from `0.0` to `1.0` to modulate ink thickness—thinning or completely erasing outlines around eyelids, lips, nostrils, and tight inner folds (`0.0`) while keeping bold silhouette lines around boots, coats, and hair tips (`0.7–1.0`).
   - **Camera-Distance Scaling & Clip-Space Z-Offset (Depth Bias):** The vertex shader scales extrusion width with camera distance (clamped so outlines neither vanish far away nor turn into thick black blobs close up) and applies a small **Z-offset / depth bias** pushing the hull slightly behind/away from depth-buffer precision cliffs to eliminate Z-fighting flicker.

4. **Tangent-Space Anisotropic Hair Highlights (`[Documented]` — miHoYo Unite Talks):**
   Standard Blinn-Phong highlights produce ugly round plastic blobs on anime hair. HoYoverse calculates multi-layered specular bands using **hair-strand UV tangent vectors**, creating crisp, jagged "angel-ring" double specular strips (one sharp high-frequency band + one softer low-frequency band) that flow strictly along straightened vertical hair UV strips.

5. **Standardized Body Archetypes vs. *Zenless Zone Zero*'s Bespoke Evolution (`[Documented]`):**
   HoYoverse's live-service acceleration strategy evolved dramatically across its three flagship titles:
   - ***Genshin Impact* (Strict 5-Body-Type System):** Every playable character fits exactly one of **five shared master skeletons**: `Tall Female` (e.g., Raiden Shogun, Lisa), `Tall Male` (e.g., Zhongli, Diluc), `Medium/Teen Female` (e.g., Hu Tao, Ayaka), `Medium/Teen Male` (e.g., Bennett, Xiao), and `Child Female` (e.g., Klee, Nahida). All characters within an archetype inherit universal idle stances, running, sprinting (e.g., the universal "airplane-arms" child sprint), climbing, gliding, and swimming libraries—slashing per-character animation production time drastically.
   - ***Honkai: Star Rail* (Expanded ~6–7 Templates):** Retains shared template discipline (`Kid`, `Girl/Maid`, `Lady/Miss`, `Boy/Lad`, `Tall Male`, etc.) to sustain rapid dual-5-star patch cadences while adding subtle proportional variety tailored for turn-based close-ups.
   - ***Zenless Zone Zero (ZZZ)* (Deliberate Break Toward Bespoke "Sakuga" Rigs):** Under Game Director **Zhenyu Li**, *ZZZ* intentionally broke away from strict height templates to deliver 2D cartoon-inspired hyper-expressiveness:
     - **Bespoke Skeletons & Extreme Proportions:** Supports radically distinct non-humanoid and stylized builds—from towering anthropomorphic bear **Ben Bigger** to petite **Koleda** or **Qingyi**—with custom combat rigs and individualized idle/walk/attack animations rather than universal traversal reuse.
     - **"Sakuga" Squash-and-Stretch & Bone-Breaking Cheats:** Animators aggressively scale, stretch, and break bone proportions on anticipation, impact, and comic reaction frames (closer to *Looney Tunes* / Trigger anime / *Overwatch* than grounded mocap).
     - **Ultra-Expressive Hybrid Facial Rigs:** Combines multi-bone facial arcs + sculpted morph targets + **snapped expression/mouth/eye-highlight UV or mesh swaps** so comic shock, chibi squints, and bold anime mouth shapes snap cleanly on single frames without rubbery uncanny-valley morph interpolation.
     - **Dense Spring/Jiggle Secondary Chains:** Heavily tuned dynamic bone chains on coats, tails, ribbons, and accessories react instantaneously to sudden squash-and-stretch velocity spikes.

#### Forbidden Anti-Patterns & Double-Work Preventers (HoYoverse)
- **Forbidden Anti-Patterns:**
  - *Curved or Bent Hair UVs:* Because anisotropic hair highlights evaluate tangent direction along UV space, curved hair UV shells immediately break the horizontal "angel-ring" highlight into distorted diagonals. *Rule:* Every hair clump UV shell must be straightened vertically (`V` along strand length).
  - *Baking Standard Hard Normals Without Smoothed Outline Normals:* Causes inverted-hull black lines to tear open into white gaps at every armor bevel and UV seam.
  - *Allowing Default Realistic Lighting Across Faces:* Leaving $N \cdot L$ unassisted on an anime nose bridge creates unflattering gray triangles that destroy the 2D character appeal in dialogues and gacha showcases.
  - *Over-Saturating Base Diffuse Shadows Without Ramp Shifting:* Multiplying diffuse albedo by pure gray/black creates "dirty/muddy" anime skin; all shadows must shift hue warmer/richer via calibrated Ramp LUTs.
- **Double-Work Preventers:**
  - **The 5–7 Master Archetype Skeleton & Traversal Library (*Genshin*/*HSR*):** Eliminates re-animating climbing, gliding, swimming, sitting, and sprint loops for 80+ playable heroes—100% of animation budget goes into unique combat combos and Burst cutscenes.
  - **Single-Uber-Shader + Ramp-ID Packing:** Packing skin, metal, silk, and leather ramp lookups into `_LightMap.A` lets an entire richly accessorized character render in **2–4 material draw calls** (`Face`, `Hair`, `Body/Dress`, `Transparency/FX`) instead of 15 separate shaders.
  - **Automated DCC Normal-Smoothing & SDF Generation Scripts:** Automates baking smoothed outline tangents and generating/previewing face SDF maps inside Maya/Blender prior to Unity export.

---

### 3.2 Kuro Games (*Wuthering Waves*) — Custom Deferred UE4 Anime NPR

While HoYoverse pioneered Unity-based forward/custom NPR pipelines, **Kuro Games** engineered *Wuthering Waves* on a **heavily customized Unreal Engine 4** build utilizing **Deferred Rendering** `[Documented]`—a bold architectural decision chosen to support rich open-world day/night atmospheres, dynamic environmental reflections, and dramatic dark-fantasy action combat while maintaining crisp anime characters.

#### End-to-End Character & Combat Asset Pipeline

```mermaid
flowchart LR
    K1["1. Concept & Action Silhouette\n(High-Contrast Dark-Fantasy Anime +\nWeapon/Parry Arcs)"] --> K2["2. Combat Proxy & Mobility Test\n(Aerial Dash, Grapple, Parry Timing\nin UE4 Sandbox)"]
    K2 --> K3["3. High-Detail Anime Modeling & UVs\n(Clean Facial Topology + Custom Normals\n+ Shell-Fur / Cape Layers)"]
    K3 --> K4["4. SDF Face Map & Master Material\n(Custom UE4 Source Shading Model\nHLSL/USF + Variable Outlines)"]
    K4 --> K5["5. Rigging: Facial Morphs + Aux Bones\n(Shape Keys + Squash/Stretch Combat\nAux Bones + UE Spring/Physics Constraints)"]
    K5 --> K6["6. High-Speed Action Anim & Cinematics\n(Snappy Dodge/Parry Hitstop +\nUltimate Camera-Cheated Rigging)"]
```

#### Microscopic Production Details (`[Documented]` / `[Observed Range]` UE4 Source & Asset Analyses)

1. **Custom Source-Level UE4 Deferred Shading Models (`[Documented]`):**
   Out-of-the-box Unreal Engine's Deferred Renderer encodes G-Buffers strictly for physically based PBR (`BaseColor`, `Metallic`, `Specular`, `Roughness`, `Normal`), making clean multi-band anime cel shading notoriously difficult without fighting temporal anti-aliasing and tone mapping. Kuro Games bypassed post-process hacks by injecting **custom shading models directly into UE4's C++/HLSL (`.usf`) shader source**—routing character skin, hair, and stylized materials through dedicated toon light evaluation while retaining UE4's deferred environment lighting and dynamic shadows.
2. **SDF Face Shading & Custom Vertex Normals (`[Documented]` / `[Observed Range]`):**
   Just like HoYoverse, *Wuthering Waves* drives dynamic facial shadows via **SDF face shadow textures** sampled against head-relative light direction, paired with edited vertex normals across face and hair planes to keep shadows sleek during high-speed camera orbits and dramatic Resonance Liberation (Ultimate) close-ups.
3. **Depth-Stencil "Eyes Visible Through Hair" Pass (`[Observed Range]` — Technical Asset Breakdowns):**
   Classic 2D anime constantly draws eyebrows, eyelashes, and parts of the eye *semi-visibly through front hair bangs*. Kuro Games solves this via a **custom depth-stencil / masking rendering pass** that renders eye/brow layers over occluding bang geometry with controlled alpha blending—preserving emotional readability in side profiles and dramatic action cutscenes without forcing hair bangs to float awkwardly away from the forehead.
4. **Shell-Textured Fur & Depth-Sorted Translucent Capes (`[Observed Range]`):**
   To avoid Unreal's notorious deferred translucency sorting glitches on flowing coats, spectral ribbons, and fur trims, *Wuthering Waves* uses **custom depth-sorting passes** for semi-transparent fabrics and **shell-based layered fur meshes** for plush trim/creature elements.
5. **Morph-Target Facial Rigs + Auxiliary Combat Squash/Stretch Bones (`[Documented]` / `[Observed Range]`):**
   - Faces leverage extensive **shape keys / morph targets** driven through UE Animation Blueprints to capture asymmetric, hand-drawn anime micro-expressions in dialogue cutscenes.
   - Body skeletons embed dedicated **auxiliary deformation bones** enabling animators to stretch limbs, tilt torsos, and cheat proportions dynamically during Resonance Liberation cinematics and high-speed aerial combos, backed by tuned **Unreal physics constraints and custom spring bones** to prevent coat/hair clipping during instant dashes and parries.

#### Forbidden Anti-Patterns & Double-Work Preventers (Kuro Games)
- **Forbidden Anti-Patterns:**
  - *Trying to Fake High-Craft Anime Shading via Post-Process-Only Cel Filters in UE4:* Post-process Sobel outlines and luminance quantization ruin skyboxes, VFX bloom, and hair alpha transparency; source-level shading models and per-vertex variable inverted-hull outlines are mandatory for AAA anime quality in Unreal.
  - *Unconstrained Spring/Cloth Physics During High-Velocity Teleports & Air Dashes:* Sudden root-location teleports cause spring bones to explode or invert through the torso unless velocity-clamping and teleport-reset notifies are wired into every dash/swap animation.
- **Double-Work Preventers:**
  - **Master Anime Shader Library (Custom UE4 Shading Models):** Character artists instantiate parameterized Master Materials rather than rebuilding shader graphs per resonator, automatically inheriting SDF face shadows, depth-stencil bang transparency, and variable outline scaling.
  - **Modular Animation Blueprint & Combat State Framework:** Shared dodge, grapple, wall-run, and swap-cancel state machines accelerate new resonator kit rollout while focusing bespoke animation effort on signature combo strings and Ultimates.

---

## 4. Capcom (RE Engine & REX — *Resident Evil*, *DMC5*, *Street Fighter 6*, *Monster Hunter*)

Capcom represents the gold standard of **photogrammetry-anchored, proprietary-engine Japanese AAA production**. Since debuting the **RE Engine** with *Resident Evil 7: Biohazard* (2017) and expanding it across *Resident Evil 2/3/4 Remakes*, *Devil May Cry 5*, *Street Fighter 6*, *Monster Hunter Rise*, and *Monster Hunter Wilds*, Capcom has unified live-action physical capture facilities directly with in-house runtime engineering `[Documented]`.

### End-to-End Photogrammetry, 4D Scan & Performance-Capture Pipeline

```mermaid
flowchart LR
    C1["1. Casting & Physical Fabrication\n(Live Actors + Real Tailored Costumes\n& Props Built Physically)"] --> C2["2. Capcom Creative Studio (Osaka)\n(~310-Camera 360° 3D Scan Rig +\n3Lateral 4D Facial Capture)"]
    C2 --> C3["3. Scan Cleanup, Marvelous & Lookdev\n(Delighting, Retopo to Clean Topology,\nGarment Pattern Hybrid + SSS Maps)"]
    C3 --> C4["4. Rigging, Strand Hair & Yuremono\n(Facial FACS/4D Rig + Strand Hair +\nShared-Collision Cloth Physics)"]
    C4 --> C5["5. Full Performance Capture + RE Preview\n(11x15x5m Stage, 150+ Mocap Cameras;\nLive Real-Time RE Engine Previs!)"]
    C5 --> C6["6. RE Engine / REX Optimization\n(LODs, Pose-Driven Muscle/Vein Maps,\nFrame-Distributed CPU Processing)"]
```

**Strict Stage-by-Stage Handoff Rules:**
1. **Physical-First Casting & Costume Fabrication Gate (`[Documented]`):** For photoreal flagships (*Resident Evil*, *Devil May Cry 5*), Capcom treats character pre-production like live-action film production: casting real face/body models and commissioning real physical costumes (e.g., leather coats tailored in London for *DMC5*) so genuine fabric weave, leather creases, and stitching are captured physically rather than hand-sculpted from scratch.
2. **Simultaneous 360° Capture Gate (`[Documented]`):** At **Capcom Creative Studio (Osaka)**, actors and props step into one of the world's largest **~310-camera 360-degree photogrammetry rigs** (expanding on the >100-DSLR rig debuted at **CEDEC 2016** where >50% of *Resident Evil 7*'s environment/asset modeling relied on scanning). Simultaneous shutter firing captures micro-pore albedo and surface geometry in a single flash, eliminating subject motion drift.
3. **Real-Time Mocap Preview Gate — *RE Preview* (`[Documented]` — Capcom Open Conference RE:2023):** Inside Capcom's Osaka motion capture stages (spanning **11m × 15m × 5m** with **150+ high-resolution cameras**), multi-actor stunt and facial performance capture streams directly into **RE Preview**, letting directors inspect real-time lighting, facial blending, and framing inside the RE Engine *on set*—killing post-shoot reshoot cycles.
4. **Artistic Override Gate (`[Documented]` — CEDEC 2016):** Capcom explicitly enforces a hard boundary on photogrammetry: scanning handles realistic base anatomy, weathered props, and fabrics, while traditional artists manually author **hair grooms, stylized/fantastical creatures (monsters/demons), clean deforming topology, and gameplay readability tweaks**.

### Microscopic Production Details (`[Documented]` — CEDEC 2016 & Capcom Open Conference Professional RE:2023)

1. **4D Facial Scanning & Subsurface Scattering (*Devil May Cry 5* / *Resident Evil* — `[Documented]`):**
   Partnering with facial-capture pioneers **3Lateral** (now Epic Games) for *Devil May Cry 5* and scaling internal capture across *RE2/3/4*, Capcom captured dynamic 4D facial motion sequences (tracking real-time pore stretching, micro-wrinkle compression, and asymmetric lip/eye arcs) paired with RE Engine's high-fidelity **Subsurface Scattering (SSS)** skin shaders—producing convincing cinema-to-gameplay continuity at 60 FPS.
2. **Garment Scanning + Marvelous Designer + *"Yuremono"* Shared Collision Physics (`[Documented]` — RE:2023):**
   Physical garment scans capture extraordinary surface realism, while **Marvelous Designer** pattern drafting generates clean dynamic cloth topology and rest folds for animated outfits (particularly vital for modular costumes in *Street Fighter 6*). At runtime, loose cloth, skirts, belts, hair, and accessories are governed by Capcom's constraint-based physics framework called **"Yuremono"**.
   - **The RE:2023 Breakthrough:** Previously, independent cloth/hair/accessory chains ran duplicate, isolated collision checks that caused skirts, belts, and bulky limbs to interpenetrate or waste CPU cycles. At **Capcom Open Conference Professional RE:2023**, Capcom revealed a **Unified Shared Collision System** for Yuremono objects—eliminating duplicate collision evaluation and dramatically reducing cloth clipping on extreme silhouettes like E. Honda and Zangief.
3. **Strand-Based Hair Anti-Aliasing & Multi-Scattering (`[Documented]` — RE:2023):**
   Demonstrated across *Resident Evil 4* (Leon/Ashley) and *Street Fighter 6*, Capcom's RE Engine **Strand Hair** pipeline renders individual physical hair strands with custom **anti-aliasing and multi-scattering light simulation**—preventing the harsh metallic aliasing and flat dark shadows that plague legacy alpha-card hair while maintaining real-time console frame rates.
4. ***Street Fighter 6* — Stylized Muscular Deformation, Hitstop & World Tour Avatar Modularity (`[Documented]` / `[Observed Range]`):**
   - **Pose- & Tension-Driven Layered Muscle/Vein Maps:** Fighting games demand explosive anatomical feedback—bulging biceps, flexing traps, popping veins, and belly jiggle on fighters like Ryu, Marisa, Zangief, and E. Honda—at locked 60 FPS. Rather than paying the prohibitive CPU/GPU cost of full finite-element soft-body muscle simulation per fighter, Capcom combined real bodybuilder reference capture with **layered animated normal and tension/vein texture maps** dynamically blended by pose and animation curves during attacks and Super Arts.
   - **Hitstop Engineering:** Precise per-attack hitstop (hit-freeze) frames are orchestrated directly in the RE Engine alongside synchronized camera micro-shake, audio transients, and paint-splatter VFX to maximize perceived strike weight without compromising strict competitive frame data.
   - **World Tour Avatar Procedural Rigging & Modular Clothing:** Allowing players to warp avatar limb lengths, torso girth, height, and posture while equipping dozens of mix-and-match apparel pieces *and* executing any Master's fighting moveset breaks static skeletons instantly. Capcom engineered **procedural skeleton scaling** where joint transforms, bone lengths, collision shells, muscle triggers, and skin-weight transfers dynamically adapt to custom avatar sliders while preserving playable moveset retargeting and hitbox integrity.
5. **RE Engine Core Asset, Memory & Rendering Optimization Architecture (`[Documented]` — CAPCOM Open Conference RE:2023 & CEDEC / `[Observed Range]`):**
   Beyond capture and animation, Capcom's RE Engine hits 60 FPS photorealism across radically disparate platforms (Nintendo Switch to PS5/PC) through five disciplined engine-level asset systems:
   - **Bindless Rendering & Standardized `.mdf2` Material Templates (`[Documented]`):** Legacy GPU pipelines bottlenecked shaders around 32 bound texture slots. Modern RE Engine iterations transitioned heavily to **bindless rendering**, letting unified PBR/SSS shaders index vast texture arrays dynamically to slash CPU draw-call overhead, while standardizing material properties across teams via structured **`.mdf2` (Material Definition File)** templates.
   - **Automated RGBA Channel Packing & Mask-Threshold Multi-Layering (`[Documented]`):** Roughness, metallic, ambient occlusion, and material masks are aggressively channel-packed via standardized **automated engine conversion macros**. For complex weathered environments and hero props, RE Engine evaluates multi-layer texturing using **mask threshold values** rather than expensive multi-pass per-pixel alpha blending.
   - **Gen 8 -> Gen 9 Mesh LOD Chains & Smart Ray-Tracing BVH LODs (`[Documented]`):** On 8th-gen titles (*RE7*, *RE2 Remake*), lower scene budgets frequently allowed single-mesh (`LOD0`) configurations. Scaling into 9th-gen titles (*RE Village*, *RE4 Remake*, *Dragon's Dogma 2*, *MH Wilds*), Capcom integrated automated multi-tier mesh LODs—and critically revealed at **RE:2023** that whereas titles up to *RE Village* built Ray Tracing acceleration structures (BVH) primarily from `LOD0` geometry, newer RE Engine titles deploy **smart mesh LOD selection specifically inside BVH ray-tracing pipelines** to curb VRAM and ray-traversal bottlenecks.
   - **Asynchronous Texture Streaming & Inter-Asset Dependency Management (`[Documented]`):** To eradicate synchronous streaming hitches encountered on earlier releases, Capcom pairs compressed streaming textures with asynchronous resource loaders and strict inter-asset dependency management so geometry and mip chains stream predictably without frame stalls.
   - **Cross-Title Lighting/Shadow Scaling & *Monster Hunter* Frame-Distributed CPU Scheduling (`[Documented]` / `[Observed Range]`):**
     - *Closed-Space Photoreal Titles (*RE2/4*, *DMC5*, *SF6*):* Balance selective Screen-Space Reflections (SSR), tightly culled dynamic shadows, baked GI probes, and optional hardware RT reflections to lock 60 FPS with high-density characters.
     - *Downscaling to Switch (*Monster Hunter Rise*):* Aggressive mesh LOD cascades, simplified monster/environment geometry, and baked static lighting.
     - *Upscaling to Seamless Open-World Herds (*Monster Hunter Wilds*):* Running interacting multi-monster packs (e.g., Doshaguma herds) pushed RE Engine's CPU thread budget to its limit; Capcom countered this with aggressive herd LOD streaming and **Frame-Distributed Processing** (detailed in post-launch optimization updates)—staggering skeletal mesh updates, companion (Palico/Seikret) collision checks, and UI/HUD calculations across multiple frames to flatten CPU frametime spikes.

### Forbidden Anti-Patterns & Hard-Won Lessons (Capcom)
1. **Expecting Raw Photogrammetry Scans to Be Game-Ready:** Raw 310-camera scans contain baked ambient shadows, noisy micro-holes, unriggable triangle soup, and broken hair silhouettes. Skipping manual delighting, clean facial retopology, and hand-authored hair/eyes produces lifeless "wax museum" characters.
2. **Running Unshared, Per-Asset Cloth Collision Capsules:** Caused severe duplicate CPU cost and garment-on-garment clipping across complex layered costumes—solved only by engineering the RE:2023 **Yuremono Shared Collision System**.
3. **Treating an Indoor Corridor Engine as Automatically Open-World Ready:** *Monster Hunter Wilds* proved that an engine architected for tight atmospheric spaces (*RE7*/*DMC5*) hits brutal CPU bottlenecks when dozens of full-skeleton monsters, AI states, and cloth rigs update synchronously every frame—necessitating frame-distributed skeletal/collision scheduling and the next-generation **REX (RE neXt)** engine architecture.

### Concrete Double-Work Preventers & Speed Multipliers (Capcom)
- **End-to-End Physical-to-Engine Capture Factory (Osaka Creative Studio):** Scanning real tailored clothing and 310-camera actors cuts weeks of manual ZBrush cloth-fold and skin-pore sculpting down to clean retopo/delighting passes.
- **RE Preview On-Set Visualization:** Eliminates blind mocap shoots and costly animation retakes by validating lighting, framing, and facial blends live in-engine during actor capture.
- **REX (RE neXt) Standardized Architecture & *RE:Dox* (`[Documented]` — RE:2023):** Explicitly engineered to standardize asset schemas (backed by Capcom's open-source C#/.NET token-based structured JSON data and schema-migration framework, **`RE:Dox`**), scale massive multi-title asset counts, and streamline integration with **overseas outsourcing partners** across PS5, Xbox Series X|S, and PC without bespoke per-game pipeline rewrites.

---

## 5. Cross-Studio Comparative Synthesis Matrix

The table below synthesizes documented engineering disclosures (`[Documented]`) alongside verified production ranges (`[Observed Range]`) across all six studio archetypes analyzed in this chapter.

| Axis | Tencent Mega-Studios (TiMi / LightSpeed / MoreFun) | Game Science (*Black Myth: Wukong*) | Riot Games (*LoL* / *Wild Rift*) | Riot Games (*VALORANT* / *2XKO*) | HoYoverse (*Genshin* / *HSR* / *ZZZ*) & Kuro (*WuWa*) | Capcom (RE Engine / REX) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Core Engine(s)** `[Documented]` | **Unity** (*HoK*, *CoD:M*), **UE4** (*PUBGM*, *Undawn*, *Arena Breakout*, *Delta Force* MP), **UE5** (*Delta Force* Campaign, *HoK: World*) | **Unreal Engine 5** (pivoted mid-dev from UE4) | **Proprietary C++ Engine** (*LoL* PC); **Unity** (*Wild Rift*) | **Unreal Engine 4** (*VALORANT*); **Unreal Engine** (*2XKO*) | **Unity** customized (*Genshin*, *HSR*, *ZZZ*); **UE4** heavily customized deferred (*WuWa*) | **RE Engine** -> transitioning to **REX (RE neXt)** |
| **Hero Tri Budget (LOD0)** | `[Observed Range]` Mobile Match: **8k–25k** (LOD1: 3k–6k); PC/Showcase: **35k–80k+** | `[Documented]` Scanned Env: **5M–50M raw -> Nanite**; `[Observed Range]` Skeletal Heroes/Bosses: **80k–200k+** | `[Observed Range]` *LoL* PC: **6k–18k**; *Wild Rift* Match: **5k–15k** vs. Showcase: **25k–55k+** | `[Observed Range]` *VALORANT* Agents: **15k–35k** (1P Guns: 10k–25k); *2XKO* Fighters: **30k–60k+** | `[Observed Range]` *Genshin*/*HSR*: **15k–35k**; *ZZZ*/*WuWa*: **30k–65k+** (clean cel-shading topology) | `[Observed Range]` *RE4*/*DMC5*/*SF6* Hero: **60k–150k+**; *MH Rise* Switch: **15k–35k** |
| **Bone Budget & Rigging Model** | `[Observed Range]` Mobile Match: **50–80 bones** (2–4 max influences/vert); PC/Hero: **120–200+**; **MotorNerve** ML locomotion | `[Observed Range]` **120–250+ bones** (skeletal heroes/bosses + Chaos cloth + Groom bindings) | `[Documented]` Shared **`.skl`/`.skn`** base rig per champion (`[Observed Range]` ~40–90 bones); *Wild Rift* Showcase adds full facial rig | `[Documented]` *VALORANT*: **100% uniform hitbox/master rig**; *2XKO*: breakable/smear fighter rigs | `[Documented]` *Genshin* **5 base skeletons**, *HSR* **6–7**, *ZZZ* **bespoke + hybrid joint/morph/mesh-swap**; *WuWa* morphs + aux combat bones | `[Documented]` **4D/3Lateral facial rigs**, **Yuremono** shared-collision cloth/hair, *SF6* **procedural avatar scaling** |
| **Textures, Packing & Material Slots** | `[Observed Range]` Mobile: **1–2 slots**, 1K–2K ASTC PBR (merged skinned atlases); PC: 2K–4K | `[Observed Range]` 2K–4K PBR + micro-detail tiling + SSS; high VRAM footprint | `[Documented]` *LoL*: **Single 2K diffuse sheet** (mirrored UVs, AO base); *Wild Rift*: Mobile PBR showcase vs. compressed match | `[Documented]` *VALORANT*: Albedo + Normal + **MAER** (Metallic/AO/Emissive/Roughness); *2XKO*: Paint/gradient/AO maps | `[Documented]` Diffuse + **Face SDF** + **2D Ramp**; `[Observed Range]` **`_LightMap` RGBA** (Spec/AO/Gloss/RampID, ~2–4 slots) | `[Documented]` 310-cam photogrammetry Albedo/Normal/SSS + *SF6* **pose-driven animated muscle/vein maps** |
| **Target FPS & Hardware Floor** `[Documented]` | **60–120 FPS**; budget Android/iOS GPUs (Mali/Adreno) scaling up to PC/Console & mobile hardware RT (*Arena Breakout*) | **30–60 FPS**; PS5 / mid-to-high PC (FSR/DLSS upscaling + optional PC Full Ray Tracing) | **60–144+ FPS** (*LoL* ultra-low PC floor); **60–120 FPS** mobile (*Wild Rift*) | *VALORANT*: **128-tick**, **Intel HD 4000 (30 FPS)** floor -> **144+ FPS** CPU-bound; *2XKO*: locked **60 FPS** fighter | **30–60 FPS** cross-platform (Mobile -> PC -> PS5); strict mobile thermal ceiling | **60 FPS** target across *RE*, *DMC5*, *SF6* (PS5/Xbox/PC); **30 FPS** Switch floor (*MH Rise*) |
| **Shader Model & Signature Tech** | `[Documented]` Scalable Mobile PBR + **Mythal** differentiable LOD fitting (GDC 2023) + **UE 4.26 Vulkan Ray Query** mobile RT (*Arena Breakout*) + **SmartGI/NanoMesh** | `[Documented]` **UE5 Nanite** (scanned heritage env) + **Lumen GI** + hybrid **UE5 Groom/Cards** + interactive fog/foliage | `[Documented]` *LoL*: Hand-painted top-down **value gradient** ("Areas of Focus vs. Rest"); *Wild Rift*: **Dual Display/Match models** + mobile PBR | `[Documented]` *VALORANT*: **Gradient Lambert** + **Friend/Foe Fresnel** (up-facing upper-body) + **clamped depth brightening**; *2XKO*: **Custom normals + stepped/smear 2.5D** | `[Documented]` **Face SDF** + VC outline width + anisotropic hair + *WuWa* **UE4 Deferred custom HLSL**; `[Observed Range]` smoothed normals in VC/Tangents + eyes-through-bangs stencil | `[Documented]` **Photogrammetry + 4D scans** + **bindless `.mdf2` PBR/SSS** + **RT BVH LODs** + **Strand Hair** + **Yuremono shared collisions** + **frame-distributed CPU** |
| **Outsource Ratio** `[Observed Range]` | **Very High (50%–75%+)** on skins/props/env; internal teams own tech-art, shaders, QA & hero pillars | **High (50%–65%)** co-dev/outsource backing ~140 internal core staff `[Documented]` | **Moderate–High (30%–50%)** on skins & splashes (e.g., Envar Studio); internal owns new champions & rigs | **Low–Moderate (15%–35%)** for core competitive agents/maps; targeted outsourcing for weapon skins | **Low–Moderate (20%–35%)**; heavy in-house character/animation ownership for cohesive anime identity | **Moderate–High (35%–55%)** on environments/props/costumes; **REX** explicitly built for overseas outsource scaling `[Documented]` |
| **Proprietary vs. Off-the-Shelf Tools** `[Documented]` | **Prop:** Mythal, MotorNerve, Metaperf, GiiNEX, SmartGI; **OTS:** Maya, ZBrush, Substance, UE4/5, Unity | **Prop:** Custom UE5 scan/combat tooling; **OTS:** UE5, ZBrush, Marvelous, Maya/Houdini Groom, photogrammetry | **Prop:** LoL engine/rig tools (`.skl`/`.skn`), custom shaders; **OTS:** Maya, ZBrush, Substance Painter, Photoshop, Unity (*WR*) | **Prop:** Riot custom UE shaders & skin frameworks; **OTS:** UE4/5, Maya, ZBrush, Substance, normal-transfer DCC scripts | **Prop:** Custom Unity/UE4 NPR shaders, SDF/normal-smoothing DCC exporters; **OTS:** Maya, Blender, ZBrush, Substance | **Prop:** RE Engine / REX, RE Preview, Yuremono, Osaka 310-cam scan rig; **OTS:** Marvelous Designer, Maya, ZBrush, 3Lateral |
| **Biggest Double-Work Preventer** | **Master Skeletons + Automated Mythal LODs + DCC Vendor Validators** | **Photogrammetry -> Direct UE5 Nanite + Dynamic Lumen** (zero env retopo/lightmaps) | **Proxy-First Gameplay Lock + `.skl` Skin Reuse** (*WR*: clean split prevents forcing 1 mesh to serve 2 cameras) | **Uniform Agent Hitbox/Rig + Parameterized Weapon Skin Shaders + Grayscale Gate** | **5–7 Standardized Body Archetypes** (*Genshin*/*HSR*) + **Single Uber-Shader Ramp Packing** | **310-Cam Physical Scanning + RE Preview Live On-Set Capture + REX Schema** |
| **Signature Anti-Pattern Avoided** | Unmerged modular mobile draw-call explosion & naive geometric LOD decimation | Assuming Nanite eliminates texel density discipline or uncapped fur/alpha boss spikes | Evenly noisy "So Much Detail" textures & breaking champion silhouette in skins | "Camo" dark wall corners, non-uniform hitboxes, & distracting 3P weapon VFX | Unedited anime face normals ("cereal-box shadows"), curved hair UVs, & split hard-edge outlines | Shipping un-delighted raw scans, duplicate cloth collisions, & un-distributed open-world herd CPU ticks |

---

### The 5 Universal Laws Distilled Across Asian & Cross-Platform AAA Pipelines

1. **Separate Display Fidelity from Gameplay Runtime When Hardware Forces a Trade-Off:** Riot (*Wild Rift* showcase vs. match models, *VALORANT* 1P vs. 3P skins) and Tencent (*Delta Force* UE5 campaign vs. UE4 cross-platform multiplayer) refuse to let a single compromise mesh make both experiences mediocre.
2. **Never Sculpt Final Detail Before Proxy & Silhouette Validation:** Every elite studio—Riot (greybox champion kits & grayscale map checks), Tencent (master-skeleton blockouts), HoYoverse (archetype proportion locks), and Game Science (combat timing proxies)—freezes silhouette, camera-distance readability, and hitboxes at 5% completion.
3. **Pack Data Ruthlessly Into Channels & Vertex Attributes:** Whether it is *VALORANT*'s **MAER** map, HoYoverse's **`_LightMap` RGBA + 2D Ramp + Vertex Color Alpha/Smoothed Tangents**, or Capcom's **pose-driven animated muscle/vein maps**, AAA performance comes from encoding multiple artistic signals into single texture fetches and cheap vertex streams.
4. **Engineer Automation for Repetitive Bottlenecks, Keep Hero Craft Human:** TiMi's **Mythal** automates LOD fitting, Tencent's **GiiNEX** automates city blockouts, Capcom's **310-camera rig** automates realistic base geometry, and Game Science's **Nanite/Lumen** automates environment LODs and lightmaps—freeing senior artists to obsess over faces, silhouettes, shader lookdev, and combat feel.
5. **Standardize Skeletons & Validation Gates to Multiply Live-Service Output:** Shared master skeletons (`LoL .skl`, *VALORANT* universal hitbox rig, *Genshin*'s 5 archetypes, Tencent's skin factory contracts) paired with automated pre-commit DCC validators turn 10x content scaling from a chaotic crunch nightmare into a predictable assembly line.

---

### Verified Primary Sources & Technical References Registry

1. **Fei Ling & Frei Zhang (TiMi L1 Studio / Tencent Technology), GDC 2023 Machine Learning Summit:** *"Differentiable Rendering for Scalable Asset Pipeline in 'Honor of Kings'"* — hybrid differentiable renderer **Mythal**, differentiable material compiler, signal-precision material fitting, image-space loss backpropagation, automated PBR LODs, skeleton generation/skinning, simplification, and visibility baking (GDC Vault).
2. **Tencent AI Lab & TiMi Studio Group, GDC 2024 Showcases:** **GiiNEX** Game AI Engine (25 sq km 3D city generation in ~25 min vs. 5 days), **SmartGI**, **NanoMesh**, and **MotorNerve** (Motion Matching + Learned Motion Matching + Motion In-Betweening) (Tencent / Level Infinite GDC 2024 disclosures).
3. **Hang Jiao (Engine Team Lead, Team Jade / TiMi Studio Group), GDC:** *"'Delta Force': Performant High-Quality Terrain and Biome Technology for PC and Mobile"* & **Metaperf** hybrid-sampling AI-attributed stutter diagnostic architecture (GDC Vault / GDConf).
4. **Jing Gong, Bo Li, Xin Qiao & Quan Wen (LightSpeed Studios), GDC 2024:** *"Innovation Unleashed: High-Performance UE5 Mobile Rendering and Next-Gen Character Creation Pipeline Powered by Machine Learning"* (GDC Vault).
5. **Junhong Wang (Lead Mobile Programmer, MoreFun Studios / Tencent Games), GDC 2024:** *"Next Level of Mobile Graphics: Ray Tracing in 'Arena Breakout'"* — **UE 4.26** mobile **Vulkan Ray Query** reflections, ambient occlusion, and soft shadows on MediaTek Dimensity / Qualcomm Snapdragon GPUs (GDC Vault / Tencent Games).
6. **Game Science (*Black Myth: Wukong*) Technical Coverage & Digital Foundry Audits:** Mid-dev UE4 -> UE5 pivot, Shanxi & Dazu Rock Carvings cultural photogrammetry (5M–50M poly raw scans -> Nanite), ~140 internal team + external co-dev scaling, Lumen / PC path tracing / water caustics, and PS5 FSR / Frame Generation performance audits.
7. **Jeremy Lee (Riot Games), GDC:** *"Creating 'League of Legends' Champions: Our Production Framework Revealed"* — proxy-first champion pipeline and stage gates (GDC Vault).
8. **Riot Games Official Dev Blogs & Art Guides:** *"Defining the Rift's Visual Style"* (2014 Summoner's Rift Visual Update), publicly released *League of Legends VFX Style Guide* PDF, Riot Games Portfolio Guidelines ("Areas of Detail vs. Areas of Rest", silhouette/value/saturation hierarchy), Riot Engineering Tech Blog (*"Better Living Through Materials"*), and Polycount Riot Art Contest technical specifications.
9. **Brandon "mochi" Wang (Riot Games Technology Blog):** *"VALORANT Shaders and Gameplay Clarity"* — **MAER** texture packing, **Gradient Lambert** single-light ramp shading, panoramic HDR specular hotspots, up-facing upper-body **Friend-or-Foe Fresnel**, and clamped **depth-based visibility modulation**; supplemented by Riot official *VALORANT* 128-tick / Intel HD 4000–144 FPS hardware specs and *Spline*/*Prism*/*Nebula* skin dev blogs.
10. **The Gnomon School Livestream — *"Stylized 3D Character Art with Riot Games' Katia Bourykina and Blair Armitage"*:** **Katia (Yekaterina) Bourykina** detailing Ahri's ***League of Legends* ASU (Art & Sustainability Update)** (modernization, animation topology, UV mapping, greyscale-to-gradient texturing) contrasted directly against **Blair Armitage**'s adaptation of Ahri for ***2XKO*** (*Project L*) (cel-shaded lookdev, custom vertex normals, paint maps, UV optimization).
11. **Haoyu "Hugh" Cai (miHoYo / HoYoverse), GDC 2021 Advanced Graphics Summit:** *"'Genshin Impact': Crafting an Anime Style Open World"* (GDC Vault) & **miHoYo Unite Shanghai / Unite Tokyo (2017–2018)** cartoon rendering sessions (anisotropic tangent hair highlights, vertex-color outline width, SDF NPR techniques).
12. **Kuro Games (*Wuthering Waves*) Engine & Technical Art Analyses:** Custom source-level UE4 Deferred shading models, SDF face rendering, depth-stencil eyes-through-hair masking, shell fur, and morph/auxiliary-bone combat rigs.
13. **Capcom Technical Disclosures — CEDEC 2016, Capcom Creative Studio (Osaka), & Capcom Open Conference Professional RE:2023:** *RE7* photogrammetry (>50% scanned assets), Osaka ~310-camera 360° scan rig & 11m×15m×5m 150+-camera mocap studio, *DMC5* 3Lateral 4D capture & physical tailored costume scanning, **bindless rendering & `.mdf2` templates**, automated RGBA channel-packing macros & threshold multi-layering, **Gen-9 mesh LODs & Ray-Tracing BVH LODs**, **Yuremono** unified shared-collision physics, **Strand-Based Hair** multi-scattering, **RE Preview**, **REX (RE neXt)** outsourcing architecture, and *Monster Hunter Wilds* frame-distributed CPU optimization updates.
