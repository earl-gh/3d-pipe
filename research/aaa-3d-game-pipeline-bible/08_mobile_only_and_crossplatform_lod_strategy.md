# Chapter 8: Mobile-Only 3D Asset Production & The Definitive "High-LOD-Downscale vs. Mobile-First" Cross-Platform Architecture Analysis

> **Chapter Scope & Engineering Mandate**: This chapter establishes the complete hardware-grounded ruleset for building 3D game-ready assets specifically for **Mobile-only games** (iOS / Android) and delivers the definitive architectural verdict on **cross-platform 3D production**: when building High-LOD first and downscaling for mobile works cleanly, when naive downscaling triggers catastrophic double work, why naive mobile-first upscaling also fails, and the **four proven AAA architectures** used by Riot Games, Tencent TiMi/Lightspeed, HoYoverse, and Epic Games to ship once and scale cleanly from 3 GB budget Android phones to 4K PCs and consoles.
>
> **Evidence & Citation Discipline**: Throughout this chapter, documented silicon architectures (ARM Mali, Qualcomm Adreno, Apple Silicon), official engine documentation (Unreal Engine 5, Unity), and verified developer talks/benchmarks are explicitly cited. Operational asset budgets (triangle counts, bone counts, draw-call targets) are clearly marked as **industry production ranges**, because studios rarely publish hard immutable caps and exact budgets shift by camera distance, genre, target frame rate (30 / 60 / 120 FPS), and minimum-spec floor.

---

## Executive Summary: The 10,000/10 Strategic Verdict

Every technical art director launching a mobile or cross-platform 3D game confronts the same multimillion-dollar pipeline question:

> *"Should we build our 3D assets in High-LOD (PC/Console quality) first and optimize/downscale them for mobile so we don't have to redo them when scaling up — or build Mobile-First and upscale later?"*

The surgical, production-proven answer is **neither naive extreme**:

1. **Naive "Build PC Hero LOD0 → Auto-Decimate to Mobile" FAILS CATASTROPHICALLY for Characters.** You cannot run an automated decimator over a 75,000-triangle, 6-material, 180-bone, 8-influence PC character and expect a shippable 12,000-triangle, 1-material, 55-bone mobile character. Auto-decimation destroys concentric joint/facial deformation loops, leaves material draw calls 6× over budget, breaks tangent-space normal shading across collapsed seams, strands orphaned bone weights, and leaves micro-beveled 32-inch monitor silhouettes shimmering into unreadable noise on a 6-inch screen. The result is **100% double work**: manual re-retopology, manual re-UV/atlasing, re-baking, and re-skinning.
2. **Naive "Build Mobile-Only → Upscale Later" ALSO FAILS.** You cannot subdivide a triangulated 8,000-triangle mobile gameplay mesh with baked 512 px / 1024 px ASTC textures and magically extract a crisp 4K PC hero. Subdivision turns sharp hard-surface silhouettes into blobby clay, bilinear/AI texture upscaling hallucinates plastic noise instead of material definition, and fused mobile rigs (no fingers, minimal facial joints) require complete re-rigging and re-animation.
3. **The Proven AAA Law — "Author High at the Source Layer, Constrain for Mobile at the Game-Mesh Layer":**
   - **Always author at high fidelity in non-destructive source formats**: High-Poly Sculpt (`.ztl`/`.blend`), 2K–4K procedural master texturing (Substance 3D Painter `.spp` / Designer `.sbs`), and a canonical **Hierarchical Core Skeleton**. These scale downward automatically with zero rework.
   - **Static Environments & Hard-Surface Props** *do* cleanly follow a **Mid/High-LOD → Automated Downscaling** pipeline (using shared Trim Sheets/Atlases, UV-seam-locked Simplygon/InstaLOD reduction, HLODs, and properly authored Nanite Fallback Meshes).
   - **Skeletal Characters & Hero Weapons** must commit from Day 1 to one of three structured architectures depending on genre, camera distance, and target platforms:
     - **Strategy A — "Goldilocks Master LOD0" + Shared Atlas** (*Fortnite*, *Genshin Impact*, *Honkai: Star Rail*, *Wuthering Waves*): One unified stylized Master LOD0 engineered with mobile material slots (1–2 core atlases, up to 3–4 for specialized anime face/body/hair splits), ≤4 skin weights, and hierarchical Bone-LOD from Day 1.
     - **Strategy B — Dual-Mesh Single-Source Split** (*Riot Wild Rift*, *Tencent Honor of Kings*, *Call of Duty: Mobile*, *Delta Force*): One shared High-Poly sculpt + Master Textures + Core Skeleton cleanly bifurcated into a **Showcase/PC Hero Mesh** and a bespoke, camera-tuned **Mobile Gameplay Mesh**.
     - **Strategy C — "Archive High, Ship Lean"** (Future-Proof Mobile-Only Indie/AA): Keep high-poly sculpts, 4K `.spp` sources, and a deformation-clean Master LOD0 in version control while shipping hand-tuned LOD1 + 512/1K ASTC on mobile today—unlocking an effortless PC/Console port tomorrow.

---

## 1. Mobile GPU Hardware Physics: Why Desktop Art Rules Break Phones

Desktop 3D artists are trained on **Immediate-Mode Rendering (IMR)** GPUs (NVIDIA GeForce/RTX, AMD Radeon) powered by 250 W–450 W thermal envelopes, active fans, and 256–1,000+ GB/s of dedicated GDDR6/GDDR6X VRAM. Smartphones run inside a sealed glass-and-aluminum slab cooled only by passive skin dissipation, sharing 64–100+ GB/s of LPDDR5/LPDDR5X memory across CPU, GPU, NPU, modem, and display.

Importing desktop art assumptions directly onto mobile silicon does not merely drop frame rate by 15%—it triggers architectural cliffs (tile-memory spills, Early-Z collapse, 75% quad waste, and 3-minute thermal throttling) that make a game unplayable.

### 1.1 Tile-Based Rendering Architectures: Apple Silicon vs. ARM Mali vs. Qualcomm Adreno

Because moving a single byte to and from external LPDDR DRAM consumes orders of magnitude more energy than arithmetic on-chip, all three dominant mobile GPU families abandon pure desktop Immediate-Mode Rendering in favor of **Tile-Based Rendering (TBR / TBDR)** architectures:

| Architectural Property | Desktop Discrete GPU (NVIDIA / AMD) | Apple Silicon GPU (A-Series / M-Series) | ARM Mali / Immortalis (MediaTek / Exynos) | Qualcomm Adreno (Snapdragon) |
| :--- | :--- | :--- | :--- | :--- |
| **Rendering Paradigm** | Immediate-Mode Rendering (IMR) | **Tile-Based Deferred Rendering (TBDR)** (PowerVR architectural lineage) | **Tile-Based Rendering (TBR)** | **FlexRender™** (Dynamic hybrid: TBR Binning or Direct IMR per pass) |
| **Screen Tile Footprint** | Full framebuffer (cached via L2) | **32 × 32 px** on-chip tile / Imageblock (varies by generation) | **16 × 16 px** on-chip tile memory | Variable hardware bin size dynamically computed from render-target format & GMEM |
| **Hardware Visibility / Overdraw Defense** | Early-Z + Hi-Z (benefits heavily from front-to-back opaque draw or Z-Prepass) | **Hardware Hidden Surface Removal (HSR)**: resolves opaque pixel visibility *before* fragment shading executes | **Early-ZS + Forward Pixel Kill (FPK)**: terminates in-flight opaque fragment warps when a closer opaque fragment arrives | **LRZ (Low-Resolution Z)** coarse binning depth rejection + Early-Z |
| **Bandwidth Compression Tech** | Delta Color Compression (DCC) | Lossless framebuffer compression + memoryless tile attachments | **AFBC** (Arm Frame Buffer Compression) + **Transaction Elimination (TE)** (CRC skips DRAM writeback of unchanged tiles) | **UBWC** (Universal Bandwidth Compression across GPU/CPU/Display) |
| **Shader Half-Precision (`FP16`/`half`)** | Useful, often secondary to FP32 | High throughput native FP16 | Up to **2× ALU throughput** & halved register pressure with `mediump`/`half` | Up to **2× ALU throughput** & reduced register pressure with `half` |
| **Power / Thermal Ceiling** | 250 W–450 W active cooling | ~8–12 W peak SoC; **~3–5 W sustained** passive | ~8–12 W peak SoC; **~3–5 W sustained** passive | ~8–12 W peak SoC; **~3–5 W sustained** passive |

*Sources: ARM Mali GPU Best Practices Developer Guide (`developer.arm.com`), Qualcomm Adreno GPU Optimization Guidelines (`developer.qualcomm.com`), Apple Metal TBDR Architecture documentation.*

#### How TBDR Executes a Frame (Two-Phase Geometry → Fragment Split)
1. **Phase 1 — Geometry & Binning Pass**: All vertex shaders run first, transforming vertices into screen space and writing primitive lists into per-tile bin buffers in memory. **Art Consequence**: Every unnecessary vertex, unmerged static draw call, or redundant Depth Pre-Pass bloats binning memory bandwidth *before a single pixel is shaded*.
2. **Phase 2 — On-Chip Tile Shading Pass**: Each GPU core pulls one tile (e.g., 16×16 or 32×32 pixels) into ultra-fast on-chip SRAM (Tile Memory / GMEM), evaluates visibility, shades all primitives intersecting that tile, blends translucency locally on-chip, and writes only the final resolved color tile out to LPDDR DRAM (skipping depth/stencil writeback entirely when configured as memoryless attachments, and skipping unchanged color tiles via ARM Transaction Elimination).

#### Why `alpha-test` (`clip()` / `discard`) and Overdraw Destroy Mobile GPUs
On opaque geometry, Apple's HSR practically eliminates opaque overdraw, ARM's Early-ZS + FPK kills hidden fragments before/during execution, and Adreno's LRZ rejects entire occluded pixel blocks before full fragment shading begins.

The moment a material uses **Alpha-Testing** (`clip()` in HLSL, `discard` in GLSL, or "Masked" blend mode in Unreal Engine — commonly abused for hair cards, tattered capes, chain-link fences, and unclipped foliage quads):

```mermaid
flowchart LR
    A["Vertex Binning Pass (Per-Tile Primitive Lists)"] --> B{"Material Blend Mode"}
    B -->|"Opaque (Depth Known Pre-Shader)"| C["Hardware Early-ZS / HSR / LRZ"]
    C -->|"Occluded Pixel"| D["Killed Before Fragment Shader (Zero ALU / Texture Cost)"]
    C -->|"Visible Pixel"| E["Run Fragment Shader Once -> Write On-Chip Tile"]
    B -->|"Masked / Alpha-Test (clip or discard)"| F["Depth Unknown Until Texture Sampled!"]
    F --> G["Early-ZS / HSR / LRZ Disabled or Degraded (Late-ZS Forced)"]
    G --> H["Fragment Shader Runs Even on Pixels That Get Discarded or Occluded"]
    H --> I["Texture Bandwidth Spike + Overdraw Explosion -> Thermal Throttling"]
    B -->|"Translucent / Alpha-Blend (Depth Write Off)"| J["Must Shade Every Stacked Layer Back-to-Front"]
    J --> I
```

- **Apple Silicon TBDR**: `discard` prevents the hardware HSR unit from guaranteeing opaque coverage during visibility resolution; fragments behind the masked card cannot be trivially culled until the masked fragment runs its shader to determine whether it survived or was discarded.
- **ARM Mali**: ARM's official developer documentation explicitly warns that `discard`, **Alpha-to-Coverage**, and fragment-shader depth modification (`gl_FragDepth`) disable or degrade Early-ZS and **Forward Pixel Kill (FPK)** because depth/coverage is no longer determinable prior to fragment execution.
- **Qualcomm Adreno**: `discard`, alpha-blending, and mid-pass depth-state flips disable **LRZ (Low-Resolution Z)** rejection, forcing expensive full-resolution fragment shading on layers that should have been culled cheaply.

**Mandatory Mobile Render-Order & Material Discipline**:
1. **Render strictly in three passes**:
   - **Pass 1 — Opaque (Front-to-Back)**: Populates depth cleanly so Early-ZS / FPK / LRZ operate at maximum efficiency.
   - **Pass 2 — Alpha-Tested / Masked (Front-to-Back)**: Only after opaque depth is written, so anything behind solid walls/characters is already rejected by Early-Z *before* the masked shader runs. Keep masked shaders ultra-cheap: sample the alpha mask and execute `clip()`/`discard` as early as possible (though note modern mobile drivers still pay Late-ZS penalties).
   - **Pass 3 — Alpha-Blended / Translucent (Back-to-Front)**: Strictly budget overlapping VFX particles, hair layers, and UI overlays. Keep full-screen translucent overdraw below **2×–3×** maximum (1× ideal on low-end).
2. **Beware Desktop-Style Depth Pre-Passes on Mobile**: Desktop engines often run a full Depth Pre-Pass to eliminate fragment overdraw on complex PBR shaders. On mobile TBDR, an unnecessary full-scene Depth Pre-Pass **doubles vertex transformation and tile-binning bandwidth** while duplicating work Apple HSR / Mali FPK / Adreno LRZ already handle for opaque meshes. Only deploy selective depth pre-passes when profiling confirms extreme fragment-shader cost dominates vertex/binning cost.
3. **Alpha-to-Coverage (A2C) Nuance**: On MSAA-enabled mobile pipelines (especially Apple Metal / Adreno where smooth foliage/hair edges matter), Alpha-to-Coverage converts alpha into MSAA sample coverage masks without divergent shader branching—yielding softer edges than hard `clip()`. However, per ARM Mali guidance, A2C still modifies pixel coverage post-fragment and interferes with Early-ZS/FPK on Mali; never treat A2C as a "free" license to pile 12 transparent hair/leaf cards over the screen. **The universal win across all three mobile GPU vendors is geometric tight-cutting** (Section 2.2).
4. **Enforce `half` (`FP16` / `mediump`) Precision**: Use `float` (`FP32` / `highp`) strictly for world-space positions, depth, and UV coordinates on large atlases/tiling textures (to avoid jitter/stepping); enforce `half` (`FP16` / `mediump`) for normals, colors, view/light vectors, and lighting math to unlock up to 2× ALU throughput and halve register pressure on Mali and Adreno.

---

### 1.2 Sub-Pixel & Micro-Triangle Quad Overshading (The 75% GPU Waste Trap)

Desktop artists often assume *"my flagship phone GPU can push millions of triangles, so shipping a 60k-triangle character is fine."* That assumption ignores **2×2 Pixel Quad Rasterization**, documented extensively in the **ARM Mali GPU Best Practices Developer Guide**.

GPUs do **not** shade single pixels in isolation. To compute screen-space texture derivatives (`ddx`/`ddy`) required for mipmap selection and anisotropic filtering, hardware rasterizers always dispatch fragment shaders in **2×2 pixel blocks called quads** (4 fragment lanes locked together).

#### The Math of Micro-Triangle Destruction on a 6-Inch Screen
Consider a 65,000-triangle PC character rendered at a normal third-person gameplay distance on a mobile phone (occupying ~200 × 400 pixels = 80,000 pixels, of which ~35,000 pixels are actual character silhouette):
- Half the triangles are back-face culled → **~32,500 front-facing triangles** compete for **35,000 screen pixels**.
- Average triangle screen area = **~1.07 pixels per triangle!**
- Even when a triangle covers only **1 pixel** inside a 2×2 quad, the GPU **must still execute all 4 fragment shader lanes**—the other 3 lanes run as **helper invocations** whose shaded outputs are immediately thrown away!
- **Result**: **75% of fragment ALU power, texture fetches, and battery energy are burned on invisible helper pixels.** Simultaneously, the TBDR binning pass chokes on sorting tens of thousands of sub-pixel triangles into tile lists.

| Triangle Screen Coverage | Active Covered Pixels per 2×2 Quad | Wasted Helper Invocations | GPU Fragment Efficiency | Mobile Verdict |
| :--- | :--- | :--- | :--- | :--- |
| **≥ 16 pixels (≥ 4×4 px)** | ~3.2–4.0 pixels average (interior quads 100% full) | < 20% | **80%–95%+** | **Optimal Mobile Target** (Clean silhouette + normal map carries micro-detail) |
| **4–8 pixels** | ~2.0–2.5 pixels average | 38%–50% | **50%–62%** | **Borderline** (Acceptable only on hero face/weapons close-up) |
| **1–2 pixels (Micro-Triangles)** | ~1.0 pixel average | **75%** | **≤ 25%** | **Catastrophic Quad Overshading** (Vertex binning + helper-lane melt) |
| **Long Thin Slivers (e.g., 0.5 px × 40 px bevel strip)** | 1–2 pixels across 20+ consecutive quads | **65%–75%+** | **≤ 35%** | **Silent Killer** (Even low-poly meshes choke if full of thin strips/pinwheels!) |

**Hard Art Rules Derived from Quad Physics**:
- **Ban dense geometry bevels on gameplay LODs**: Replace 3-segment physical chamfer strips (which collapse into sub-pixel slivers at 5 meters) with single clean bevels or baked tangent-space normal maps.
- **Aim for equilateral-ish triangulation**: Avoid long, needle-thin triangles and dense circular "pinwheel" triangle fans (such as 32-sided cylinder caps meeting at a single central vertex).
- **Aggressive Distance LODs**: Every time screen footprint halves, triangle count should drop aggressively (typically 50% per LOD step) to maintain ≥ 16 px average triangle area.
- **Why Desktop Nanite Does Not Rescue Traditional Mobile Rasterizers**: Desktop Unreal Engine 5 Nanite solves micro-triangles by bypassing hardware rasterizers with a **compute-shader software rasterizer** for small clusters. Standard mobile GPUs rely on hardware rasterization (and Nanite is disabled or restricted to experimental/flagship tiers on mobile), meaning raw high-poly PC meshes hit the full 75% quad-overshading wall.

---

### 1.3 Bandwidth, Memory, App Store Caps & The Thermal Cliff

#### The Thermal Wall (Why Minute-0 Benchmarks Are Lies)
Unlike consoles or PCs that run indefinitely at steady clocks, a passively cooled smartphone obeys hard thermodynamics:
- **Minute 0–2 (Cold Burst)**: A flagship mobile SoC can pull **8 W–12 W total package power** (~4 W–7 W GPU alone), effortlessly running heavy PC-like art at 60 FPS.
- **Minute 2–5 (Thermal Saturation)**: Chassis skin temperature climbs toward **40°C–45°C**; OS thermal governors throttle GPU/CPU clocks down to a **sustained envelope of ~3 W–5 W total SoC power**.
- **Minute 5–15 (Sustained Reality)**: Effective GPU throughput drops to **40%–70% of peak burst performance** (varying by vapor-chamber cooling). Assets budgeted against cold-boot frame times cause severe frame pacing stutters, dropped inputs, screen dimming, and app uninstalls after 10 minutes of real gameplay.
- **Studio Rule**: All mobile asset budgets must pass **15-minute Thermal Soak Tests** (profiling steady-state FPS, GPU busy %, and memory bandwidth *after* the device reaches thermal equilibrium—never cold).

#### Memory Bandwidth & RAM Ceilings
- **Bandwidth Chasm**: Even flagship phones running dual-channel **LPDDR5 / LPDDR5X** top out around **64–100+ GB/s** total system bandwidth *shared* across CPU, GPU, display scanout, and background OS tasks (vs. 256–1,000+ GB/s dedicated GDDR6/6X on PC/Console). Mid-range and low-end Android phones frequently sit at **25–45 GB/s**.
- **RAM OOM Cliff**: On a **3 GB–4 GB Android phone** or **4 GB iOS device**, the OS reserves 1.5–2.2 GB, leaving your entire game (engine binaries, audio, UI, shaders, meshes, animations, texture pool) roughly **900 MB–1.6 GB** of safe resident memory before iOS Jetsam or Android `lmkd` silently kills the process!

#### Store Download & DLC Architecture Caps
3D texture bloat directly kills user acquisition (UA) conversion and store compliance:
- **Google Play (Android)**: Enforces a **200 MB** maximum compressed download size for the base module of an **Android App Bundle (AAB)**. Everything above 200 MB must be partitioned via **Play Asset Delivery (PAD)** (install-time, fast-follow, or on-demand packs, replacing legacy OBB files) or custom CDN patching.
- **Apple App Store (iOS)**: Enforces a standard **4 GB** total uncompressed app bundle cap (alongside a **500 MB** `__TEXT` executable segment limit and the **200 MB** compressed cellular download warning prompt in App Store Connect), supplemented by **On-Demand Resources (ODR)** (which iOS can automatically purge under low storage) or in-app CDN asset downloads.
- **Production Consequence**: Shipping bloated uncompressed textures or leaving desktop `LOD0` geometry inside mobile cooked packages destroys both install conversion and device storage.

#### ASTC vs. ETC2 Compression & Normal-Map Survival Rules
**ASTC (Adaptive Scalable Texture Compression)** — co-developed by ARM and AMD — is the universal modern mobile standard (supported across iOS A8+ and modern Android OpenGL ES 3.2 / Vulkan devices), replacing **ETC2** (which remains relevant only as a fallback for legacy Android OpenGL ES 3.0 devices). Every ASTC block encodes a fixed **128 bits** across a configurable pixel footprint, giving technical artists surgical control over quality vs. bandwidth:

| Format & Block Size | Bits Per Pixel (bpp) | Compression vs. 32-bit RGBA | 1024×1024 Texture Footprint (incl. Mipmaps ~1.33×) | 2048×2048 Texture Footprint (incl. Mipmaps ~1.33×) | Production Mobile Assignment |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Uncompressed RGBA8** | 32.00 bpp | 1:1 | ~5.33 MB | ~21.33 MB | **BANNED** for standard textures (use only for tiny LUTs / uncompressed VATs) |
| **ASTC 4×4** | **8.00 bpp** | 4:1 | ~1.33 MB | ~5.33 MB | **Hero Normal Maps**, Close-Up UI/Icons, Hero Face Albedo, SDF Face Shadow Maps |
| **ASTC 5×5** | **5.12 bpp** | 6.25:1 | ~0.85 MB | ~3.41 MB | **Sweet Spot for Hero Normal Maps & Hero Albedo** (huge bandwidth save over 4×4 with minimal visual loss) |
| **ASTC 6×6** | **3.56 bpp** | 9:1 | ~0.59 MB | ~2.37 MB | **Default Standard**: Character Albedo/ORM, Weapons, Mid-Range Env Albedo & Normal Maps |
| **ASTC 8×8** | **2.00 bpp** | 16:1 | ~0.33 MB | ~1.33 MB | **Distant Env Albedo, Baked Lightmaps, Masks, Roughness/AO**, Low-End Android Tier |
| **ASTC 10×10 / 12×12** | **1.28 / 0.89 bpp** | 25:1 / 36:1 | ~0.21 / 0.15 MB | ~0.85 / 0.59 MB | Skyboxes, low-frequency terrain splat masks, distant background cards (never normals!) |
| **ETC2 RGB (4×4)** | **4.00 bpp** | 8:1 | ~0.67 MB | ~2.67 MB | Legacy Android fallback (opaque maps only; inferior quality-per-bit vs. ASTC 6×6) |
| **ETC2 RGBA8 (4×4)** | **8.00 bpp** | 4:1 | ~1.33 MB | ~5.33 MB | Legacy Android fallback for alpha/two-channel normal packing |

**Normal-Map Survival Rules on Mobile (How to Stop Blocky Specular Artifacts)**:
1. **Always Use Two-Channel Normal Encoding + Shader Z-Reconstruction**: Storing tangent-space normals as standard 3-channel RGB (`X, Y, Z`) wastes compression bits on the redundant Z axis and induces severe **cross-channel correlation artifacts** (blocky, faceted highlights across smooth curved armor and skin). Instead, strip Z and encode only **X and Y** in two uncorrelated channels (typically swizzled into **R+A** or **RG** in ASTC Normal Mode — Unity and Unreal handle this automatically when Texture Type / Compression Settings = `Normalmap`), then reconstruct Z in the fragment shader:
   ```hlsl
   // Two-channel ASTC normal decoding (example: X in R, Y in A; adjust swizzle to engine convention)
   half2 normalXY = SAMPLE_TEXTURE2D(_NormalMap, sampler_NormalMap, uv).ra * 2.0h - 1.0h;
   half  normalZ  = sqrt(max(0.0h, 1.0h - dot(normalXY, normalXY)));
   half3 normalTS = half3(normalXY, normalZ);
   ```
2. **Never Drop Hero Normal Maps Below ASTC 6×6**: At `ASTC 8×8`, smooth specular gradients on rounded shoulders, helmets, and faces fracture into visible 8×8 compression tiles. Use **ASTC 4×4 or 5×5** for hero character/FPS weapon normals and **ASTC 6×6** for environment normals.
3. **Lock Tangent-Space Green-Channel Polarity Across the Studio**: Enforce one canonical normal convention at export/import — **DirectX (`Y-`, green down)** for Unreal Engine, **OpenGL (`Y+`, green up)** for Unity — and validate via CI so cross-engine or outsourced assets never ship with inverted lighting.
4. **Never Pack Unrelated High-Contrast Masks Into Channels Sharing ASTC RGB Endpoints**: Because ASTC 6×6/8×8 compresses RGB channels together, packing a sharp binary Metallic mask into `R` alongside a smooth soft Ambient Occlusion gradient in `G` causes **channel crosstalk** (the sharp metal edge bleeds ghosting artifacts into the AO). Use cleaner block sizes (`4×4`/`5×5`) for packed PBR masks (`ORM`/`MRA`) or separate high-contrast binary masks into the independent **Alpha channel** (`RGBA` dual-plane ASTC encoding).

---

## 2. Dedicated Mobile-Only 3D Asset Pipeline (Characters, Weapons, Environments, Foliage, Rigging & Animation)

When a studio builds a **Mobile-Only 3D game** (or the dedicated mobile gameplay target of a cross-platform title), every department—Concept, Modeling, UV/Texturing, Rigging, Animation, and Environment Art—operates under radically tighter structural budgets than PC/Console production.

### 2.1 Production Mobile Budgets Matrix (Low-End vs. Mid-Range vs. Flagship)

> *Note: The numbers below represent **verified industry production ranges** calibrated for 30–60 FPS sustained thermal gameplay. Always adjust per genre: top-down MOBAs (10 heroes + 30 minions on screen) sit at the lower end per hero; single-hero Third-Person Action RPGs sit at the upper end; 120 FPS competitive shooters slash visible scene budgets by 30%–40%.*

| Asset / Pipeline Metric | Low-End Mobile Tier (3–4 GB Android, Mali-G52 / Adreno 610, 30 FPS) | Mid-Range Mobile Tier (6–8 GB Android / Older iPhone, 60 FPS) | Flagship Mobile Tier (iPhone 15–17 Pro / Snapdragon 8 Gen 3–Elite / Dimensity 9400, 60–120 FPS) | Lobby / Character-Select Showcase (Single Hero Close-Up) |
| :--- | :--- | :--- | :--- | :--- |
| **Hero Character (Gameplay LOD0)** | **4,000 – 8,000 tris** | **10,000 – 18,000 tris** | **18,000 – 35,000 tris** (up to 45k in single-hero anime ARPGs) | **30,000 – 65,000 tris** |
| **Hero Character (LOD1 / LOD2)** | 2,000 – 4,000 / 800 – 1,500 tris | 5,000 – 9,000 / 2,000 – 3,500 tris | 9,000 – 16,000 / 3,500 – 6,000 tris | N/A (Single display camera) |
| **NPC / Mob / Minion** | **800 – 2,000 tris** | **2,000 – 4,500 tris** | **3,500 – 8,000 tris** | N/A |
| **FPS Viewmodel Weapon (1P)** | **3,000 – 6,000 tris** | **6,000 – 12,000 tris** | **12,000 – 22,000 tris** | **20,000 – 35,000 tris** (Gunsmith inspect) |
| **World / 3P Weapon** | **400 – 1,000 tris** | **1,000 – 2,500 tris** | **2,000 – 4,000 tris** | Shared w/ hero or 1P inspect |
| **Total Visible Scene Triangles / Frame** | **100k – 250k tris** | **300k – 700k tris** | **700k – 1.5M tris** | 100k – 250k tris (isolated stage) |
| **Draw Calls / SetPass Calls / Frame** | **≤ 80 – 150** | **150 – 350** | **350 – 650** (Vulkan/Metal w/ SRP Batcher or UE Instancing) | ≤ 60 – 120 |
| **Material Slots per Character** | **Strict 1** (single combined atlas) | **1 – 2** (e.g., Body+Gear + Head/Hair) | **2 – 3** (max 4 in NPR anime splits: Face, Hair, Body, Dress/Weapon) | 3 – 6 (adds eye cornea, separate hair/cloth shaders) |
| **Active Skeleton Bones (Gameplay)** | **25 – 45 bones** (zero fingers/face) | **45 – 65 bones** (mitten/3-finger + minimal secondary) | **60 – 95 bones** (fingers + capped spring chains) | **90 – 160 bones** (full fingers, facial rig, dynamic cloth/hair) |
| **Max Skin Influences per Vertex** | **Strict 2** (Unity `TwoBones` / UE LOD clamp) | **4 on LOD0 → 2 on LOD1/LOD2** | **4 on LOD0 → 2 on LOD1/LOD2** (never 8!) | **4** (rarely 8 on cinematic faces) |
| **Character Texture Resolution** | **512 × 512 px** (ASTC 6×6 / 8×8) | **1024 × 1024 px** (ASTC 5×5 / 6×6) | **1024 – 2048 px** (ASTC 4×4 / 5×5 / 6×6) | **2048 × 2048 px** (ASTC 4×4 / 5×5) |
| **Texture Maps per Character Shader** | **1–2 maps** (Diffuse w/ baked lighting + optional packed mask) | **3 maps** (Albedo, 2-ch Normal, Packed ORM/MRA) | **3–4 maps** (Albedo, 2-ch Normal, ORM/ILM, Ramp/Emissive) | 4–5 maps (adds detail masks, specular/SSS LUTs) |
| **Lighting & Shadows** | Fully Baked Lightmaps + Vertex/SH Probes + **Blob Shadows** | Baked Lightmaps + Light Probes + **1 Hero Modulated/Planar Shadow** | Baked Lightmaps + Probes + **1–2 CSM Cascades (512–1024 px)** for dynamic actors | Custom 3-point key/rim rig + soft planar/PCF shadow |

---

### 2.2 Mobile Visual Craft: "6-Inch Screen Engineering"

Great mobile 3D art does **not** look like shrunken PC art—it looks *better* than shrunken PC art on a phone because it is engineered specifically for a 6-inch viewport held 30 cm from the player's eyes under varying daylight glare.

#### 1. Silhouette Exaggeration & Camera-Angle Readability
Following principles pioneered by Riot Games (*League of Legends* / *Wild Rift* Character Art Style Guide) and Tencent TiMi (*Honor of Kings*):
- **Exaggerated Proportions**: On a small screen—especially in isometric/top-down MOBAs or third-person combat—realistic human proportions collapse into indistinguishable sticks. Senior mobile character teams intentionally scale up **heads (1.15×–1.3×), hands/gauntlets (1.2×–1.4×), shoulder silhouettes, and weapons (1.25×–1.5×)** so pose intent and combat telegraphs read within 100 milliseconds.
- **Top-to-Bottom Value & Saturation Gradients**: Ground characters against noisy terrain by anchoring **darker, desaturated values at the feet/lower legs** and ramping cleanly toward **higher luminance, stronger contrast, and focal saturation at the chest, shoulders, face, and weapon**.
- **Environment Restraint**: Keep environment ground textures lower in contrast and saturation than characters (value-clamped mid-tones) so hero silhouettes pop effortlessly without needing expensive post-process outlines everywhere.

#### 2. Anti-Shimmer Macro-Detail Discipline
Mobile games rarely afford heavy desktop Temporal Anti-Aliasing (TAA) or 4K native rendering (due to memory bandwidth and ghosting/blur on fast camera pans). Therefore:
- **Chunky, Oversized Bevels & Straps**: Author armor bevels, belt buckles, trim seams, and cloth hems **3×–5× bolder** than realistic desktop proportions. A 1 mm realistic chamfer disappears into sub-pixel shimmering on a 6-inch screen; a bold 5–8 mm stylized bevel catches clean, stable specular highlights even at 720p internal render resolution.
- **Ban High-Frequency Micro-Noise**: Fine woven cloth micro-normals, dense chainmail, thin grates, and razor-thin pinstripes create catastrophic **specular aliasing and moiré shimmer** as the camera moves, forcing expensive anisotropic filtering or blurry mipmaps. Paint broad, readable material value planes and rely on macro normal slopes instead.

#### 3. Single-Atlas Character UVs & Non-Uniform Texel Priority
Every extra material slot on a character adds **at least one extra draw call per character per pass** (base pass + shadow pass + outline pass = 3× multiplier!). On a 10-character mobile teamfight, moving from **1 material slot to 4 material slots** explodes character draw calls from **30 to 120**.
- **Single-Atlas Layout**: Pack Head, Torso, Limbs, Armor, and Hair (when opaque) onto **one single 1024×1024 or 2048×2048 atlas** (or at most 2 slots: `Body+Gear` + `Face/Hair` when facial expressions or translucent hair/eyes require a distinct shader).
- **Non-Uniform Texel Priority**: Never use flat equalized texel density on mobile characters! Allocate **1.5×–2.0× texel density** to the Face, Chest, Shoulders, and Weapon focal zones; compress boots, inner thighs, underarms, and belt interiors to **0.5×–0.75×**.
- **Smart UV Mirroring**: Overlap symmetrical arms, legs, boots, and gauntlets to double effective resolution on a 1024 px sheet (offsetting mirrored shells by `+1.0` in U during Substance/Marmoset baking so bake rays don't collide). Keep faces/asymmetrical emblems unmirrored if directional lighting or tattoos exist.
- **Generous Mip-Bleed UV Padding**: Because mobile builds aggressively drop mips and compress into 6×6 or 8×8 ASTC blocks, thin 2 px UV gutters cause immediate dark seam bleeding at LOD1/LOD2. Enforce **minimum 8–12 px padding at 1024 px** (16–24 px at 2048 px) and align UV island borders roughly straight along pixel axes where practical.

#### 4. Mobile Weapons, Environments, Lighting & Tight-Cut Foliage
- **Weapons (1P vs. 3P Split)**:
  - **1P Viewmodels** (FPS like *CoD Mobile*, *Delta Force*): Delete back-facing / occluded geometry the camera never sees (right side of receiver if never inspected, interior magazine wells); allocate 60% of the triangle and UV budget to the **iron sights, optic rail, receiver top, and reload-visible chamber**. Keep to **1–2 materials** (Opaque body + separate translucent optic glass).
  - **3P World Weapons**: Strictly **1 material**, often packed into the character's main atlas or a shared weapon-prop atlas, dropping to 400–1,500 tris.
- **Environments & Modular Trim Sheets**:
  - Build 70%–85% of architecture from **modular kits sharing 2–4 master Trim Sheets and Tileable Materials** rather than uniquely baked props—cutting RAM footprint by 60%+ and unlocking Unity **SRP Batcher / Static Batching** or Unreal **Hardware Instancing / Auto-Instancing**.
  - Bake **Static Lightmaps (directional or non-directional)** for environments, sample **Light Probes / Volumetric Lightmaps (SH)** for dynamic characters, and use **pre-baked box-projected Reflection Probes** instead of Screen-Space Reflections (SSR) or real-time cubemaps.
  - Replace expensive multi-cascade dynamic shadows on low/mid tiers with **Blob Shadows** (projected decal/quad under feet) or **Planar / Single-Hero Modulated Shadows**.
- **Foliage: The Golden Mobile Rule — "Spend Vertices to Kill Overdraw"**:
  - Desktop artists often stick leaf clusters on cheap 2-triangle square quads with 60% empty transparent alpha space. On a mobile TBDR GPU, **every single empty transparent pixel inside that quad still executes the fragment shader and defeats Early-Z/HSR/LRZ!**
  - **Mobile Best Practice**: Cut foliage cards tightly around the opaque leaf silhouette (**6–12 triangles per card instead of 2 triangles**), trimming empty alpha area down below **15%–20%**. Adding 500 extra vertices to a tree is nearly free compared to eliminating 60% transparent overdraw across half the screen!
  - Transition dense trees rapidly into **cross-card / octahedral impostor billboards** at medium distance and batch all trees/grass via GPU Instancing.

---

### 2.3 Mobile Rigging, Secondary Motion & Animation Hygiene

On mobile, character animation is frequently the **#1 CPU Game-Thread bottleneck**—not the GPU!

1. **Strict Bone & Influence Discipline**:
   - Gameplay mobile skeletons cap at **30–75 active joints** (low-end ~30–45; mid/flagship ~50–75). Merge metacarpals/toes; use simplified 2-bone "mitten" hands (thumb + fused fingers) on low-end/isometric games where individual fingers occupy <2 pixels.
   - **Skin Influences**: Enforce **≤4 bones per vertex on LOD0** and **≤2 bones per vertex on LOD1/LOD2** (using Unity `QualitySettings.skinWeights = SkinWeights.TwoBones` for low-end profiles, or UE5 per-LOD **`Max Bones Influence`** — C++ `FSkeletalMeshOptimizationSettings::MaxBonesPerVertex`, Python `max_bones_per_vertex`). Never enable 8-bone / Unlimited Bone Influences on mobile gameplay LODs—it balloons vertex buffer bandwidth and skinning ALU instructions.
2. **Compact Facial Rigs (No 100+ FACS / RBF in Gameplay)**:
   - Skip desktop 100+ FACS blendshape stacks, dual-quaternion corrective drivers, and Pose-Space Deformer (RBF) solvers in mobile gameplay (morph targets blow up vertex buffer memory and bandwidth!).
   - Use either **12–25 compact facial joints** (jaw, brows, eyelids, mouth corners—zero extra vertex buffers!) or **12–25 lightweight stylized blendshapes** (commonly used in anime ARPGs like HoYoverse titles for snappy 2D-like expressions), reserving richer rigs strictly for Lobby / Cutscene display models.
3. **Hierarchical Bone-LOD Stripping (Designed From Day 1)**:
   - Structure your rig into clean, detachable sub-trees:
     - **Tier 0 (Core — ~28 bones)**: Root, Pelvis, Spine(2–3), Neck, Head, Clavicles, Arms, Legs, Weapon Sockets. *Never stripped.*
     - **Tier 1 (Articulation — ~20–30 bones)**: Twist bones, individual Fingers, Toes. *Stripped at LOD1 (~8–12 m).*
     - **Tier 2 (Secondary / Face — ~15–35 bones)**: Facial joints, Hair/Cape/Ribbon spring bones. *Stripped at LOD1/LOD2 (~10–18 m) or disabled entirely on Low-End Device Profiles.*
   - In Unreal Engine, configure **`Bones to Remove`** per LOD, which *automatically* strips the listed bones and re-weights their vertices onto the nearest surviving ancestor bone; optionally pair it with **`Bake Pose`** to freeze removed bones' vertices into a chosen Animation/Pose posture (e.g., a natural relaxed or closed fist instead of splayed A-pose fingers) *before* stripping and re-weighting so hands and faces do not lock awkwardly in bind pose.
4. **Secondary Motion (KawaiiPhysics / Spring Bones vs. Chaos Cloth)**:
   - **Ban real-time Chaos Cloth / Apex Cloth / per-vertex soft-body simulation** on mobile gameplay characters (massive CPU simulation + vertex buffer upload stalls).
   - Use lightweight bone-chain spring solvers (such as **KawaiiPhysics** in UE5 or Magica Cloth / Dynamic Bone alternatives in Unity), capped strictly to **3–6 chains × 3–5 bones per hero** with simple sphere/capsule colliders only.
   - Gate spring solvers behind **AnimBP LOD thresholds** and **Device Profiles**: completely bypass spring simulation on LOD2+ and on Low-End Android tiers (falling back to baked idle/run animation on those bones).
5. **Animation Compression — ACL (Animation Compression Library)**:
   - Uncompressed or legacy-compressed animation banks rapidly eat 100–300 MB of precious mobile RAM.
   - **ACL** (created by Nicholas Frechette at Epic Games and integrated as **Unreal Engine's default animation compression codec since UE 5.3**) delivers massive, verified mobile wins: in *Fortnite* production benchmarks, ACL achieved roughly a **2× smaller memory footprint** and **~2.3× faster decompression on mobile (Samsung Galaxy S8 benchmark)** compared to legacy UE4 automatic codecs, routinely slashing overall animation memory by **30%–45%+** across platforms while improving pose fidelity.
6. **Update Rate Optimization (URO) & Crowd Vertex Animation Textures (VAT)**:
   - **URO (Unreal) / Distance-Throttled Animator Ticking (Unity)**: Never evaluate full skeletal state machines at 60 Hz for characters 30 meters away. Drop animation evaluation to every **2nd, 3rd, or 4th frame** (30 Hz → 20 Hz → 15 Hz) with cheap linear pose interpolation between updates—cutting animation CPU thread time by **40%–65%** in multi-character combat (battle royales, MOBAs, action games).
   - **VAT (Vertex Animation Textures) / UE5 `AnimToTexture` for Mobs & Crowds**:
     - For 50–500+ simultaneous background mobs, minions, or stadium crowds, baking animations into 2D textures shifts animation off the CPU onto instanced GPU vertex shaders—eliminating CPU skinning and draw-call walls.
     - **Critical Mobile Bandwidth Warning**: Because VAT textures encode exact spatial coordinates/matrices rather than colors, **lossy ASTC/ETC2 compression destroys the mesh** (causing vertex tearing and jitter). VAT textures MUST stay **uncompressed** (`RGBA16F` or quantized `RGBA8`), which stresses mobile LPDDR memory bandwidth if misused!
     - **Mobile VAT Rules**: (a) Prefer **Bone-Lookup Mode** (encoding bone transforms instead of every vertex position) for humanoids to shrink texture dimensions drastically; (b) cap crowd mesh complexity strictly under **500–1,000 vertices**; (c) bake at **15–20 FPS** and interpolate frames in the vertex shader; (d) pack multiple idle/walk clips into a single shared VAT atlas and vary crowd appearance via GPU Instancing `Per-Instance Custom Data`.

---

## 3. THE STRATEGIC VERDICT: "Build High-LOD First & Optimize Down for Mobile" vs. "Mobile-First & Upscale" vs. "AAA Cross-Platform Hybrid"

This section settles the single most expensive architectural debate in cross-platform 3D production. Studios burn millions of dollars and 6–12 months of art production every year because they conflate **Source Fidelity** (high-poly sculpts & procedural textures) with **Game-Mesh Architecture** (topology, UV atlasing, material slots, rig hierarchy, and shader parity).

```mermaid
flowchart TB
    subgraph S1["LAYER 1: MASTER SOURCE ASSETS (ALWAYS AUTHOR HIGH)"]
        HP["High-Poly Sculpt (.ztl / .blend / CAD)"]
        ST["4K Non-Destructive Master Textures (.spp / .sbs)"]
        SK["Canonical Core Skeleton + Retargetable Anim Clips"]
    end

    subgraph S2["LAYER 2: THE BIFURCATION POINT (WHERE DOUBLE WORK IS PREVENTED OR TRIGGERED)"]
        BAD1["NAIVE TRAP A: Build 80k / 6-Mat / 180-Bone PC Mesh -> Auto-Decimate to Mobile"]
        BAD2["NAIVE TRAP B: Build 8k Mobile Mesh + Flat 512px Textures -> Subdivide/Upscale to PC"]
        GOODA["STRATEGY A: Goldilocks Master LOD0 (Fortnite / Genshin / HSR / WuWa)"]
        GOODB["STRATEGY B: Dual-Mesh Single-Source Split (Wild Rift / HoK / CoDM / Delta Force)"]
        GOODC["STRATEGY C: Archive High, Ship Lean (Future-Proof Mobile Indie/AA)"]
        GOODD["STRATEGY D: Static Env & Prop Auto-Downscale + Nanite Fallback"]
    end

    HP --> BAD1
    ST --> BAD1
    SK --> BAD1
    BAD1 -->|"Fails: Broken Skinning, 6x Draw Calls, Seam Rips"| FAIL["100% RE-RETOPO, RE-UV, RE-BAKE, RE-SKIN"]
    BAD2 -->|"Fails: Blobby Subdiv, Blurry Upscale, Missing Rig"| FAIL

    HP --> GOODA & GOODB & GOODC & GOODD
    ST --> GOODA & GOODB & GOODC & GOODD
    SK --> GOODA & GOODB & GOODC
```

---

### 3.1 What ACTUALLY Scales Down Cleanly (The Master Source Principle)

When leaders say *"build high and scale down"*, **four specific asset layers** genuinely obey that rule with near-zero double work because they are non-destructive source representations rather than fixed runtime GPU layouts:

1. **High-Poly Sculpt / CAD Master (`.ztl` / `.blend` / Marvelous Designer Source)**:
   - Authoring one canonical high-poly sculpt costs the exact same time whether you bake onto a 10,000-triangle mobile mesh, a 30,000-triangle cross-platform mesh, or an 80,000-triangle showcase/PC mesh.
   - **Rule**: Keep subtools cleanly separated by material ID / color ID and preserve clean silhouette sub-layers (e.g., toggleable micro-straps or high-frequency stitching layers that can be muted when baking mobile normal maps).
2. **Non-Destructive Procedural Master Texturing (2K–4K `.spp` / `.sbs` Source)**:
   - Authoring textures procedurally at **2K–4K** in Substance 3D Painter / Designer (using masks, generators, anchor points, and smart materials rather than destructive flattened bitmap painting) scales downward **automatically and losslessly**.
   - One master `.spp` exports 4K/2K `BC7` for PC/Console, 1K `ASTC 5×5 / 6×6` for Mid/Flagship Mobile, and 512 px `ASTC 6×6 / 8×8` for Low-End Android—or exports once at 2K/4K into Unreal/Unity and lets cook-time platform mip clamping (`Max Texture Size` / `LOD Bias`) handle every tier automatically.
3. **Canonical Core Skeleton & Animation Clips**:
   - Locomotion, combat timing, hit-frames, root motion, and core spine/limb animation clips authored on a unified **Tier-0 Core Skeleton** scale cleanly across PC, Console, and Mobile (compressed tightly with **ACL** at cook time).
   - Provided secondary bones (fingers, face, cape/hair dynamics) sit strictly as clean child sub-trees under core bones, removing them for mobile LODs requires zero re-animation.
4. **Static Environments & Hard-Surface Props (Mid-Poly LOD0 → Automated LOD1–3)**:
   - Rigid props (crates, vehicles, architectural facades, rocks, modular columns) have **no skeletal deformation loops**, share **Trim Sheets / Tileable Atlases**, and use **1–2 materials** naturally. Running UV-seam-locked decimation (Simplygon / InstaLOD / UE5 Mesh Reduction) down from a clean Mid-Poly LOD0 to LOD1/LOD2/LOD3 works cleanly at massive production scale.

---

### 3.2 Where Naive "Build PC LOD0 → Auto-Decimate to Mobile" FAILS CATASTROPHICALLY (The 6 Hidden Double-Work Traps)

This is where dozens of AA and AAA cross-platform productions bleed budgets dry. Building a **PC/Console-first hero character** (60k–120k tris, 6–8 materials, 180+ bones, 8-bone skinning, Chaos Cloth, multi-layer hair cards) and attempting to "just run Simplygon/InstaLOD/UE Reduction to generate mobile LODs" triggers **six compounding failure modes**:

#### Trap 1: Deformation Destruction (Topology & Skinning Collapse)
- **What Happens**: A deforming character requires hand-placed concentric edge loops around eyes, mouth, nasolabial folds, shoulders, elbows, wrists, hips, and knees (classic 3-loop bending articulation). Aggressive automatic decimation from 80,000 tris down to 10,000 tris (an **87.5% triangle slash**) collapses evenly curved joint loops into irregular, asymmetric triangulated fans.
- **Runtime Symptom**: Elbows collapse flat like crushed paper straws, shoulders pinch into jagged spikes ("candy-wrapper collapse"), knees crease through armor plates, and facial blendshapes tear open gaps at the eyelids and lips.
- **Even With Simplygon / InstaLOD Skinning Preservation**: Middleware like Simplygon (*Skinning & Blend Shape Preservation*) and InstaLOD (*Adaptive Skeletal Optimization*) significantly outperform raw Quadric Error Metric (QEM) decimators by weighting deformation zones higher—and work very well for a **2× reduction (e.g., 30k → 15k → 7k)**. However, they **cannot rescue an 8×–10× reduction** from a dense PC photoreal mesh down to an 8k low-end mobile silhouette without manual re-retopology and re-skinning!
- **Hidden Cost**: 5–12 artist-days of manual re-retopology, weight transfer cleanup, and blendshape repair *per character*.

#### Trap 2: Material Slot & Draw-Call Explosion (Decimation Cannot Merge UVs!)
- **What Happens**: A PC hero routinely uses **6–10 separate material slots** (Head Skin SSS, Eyes/Cornea/Tearline, Hair Strands/Cards, Metallic Armor, Cloth/Tunic, Leather/Belts, Fur/Feathers, Decals/Emissives), often laid out across multiple UDIMs or dedicated 2K texture sets.
- **The Fatal Flaw**: Reducing that mesh from 80,000 triangles to 10,000 triangles **still leaves all 8 material slots intact!** Every draw call per character remains 4×–8× over mobile budget—destroying CPU submission budgets in multi-character combat.
- **Forced Double Work**: To hit mobile's **1–2 material slot ceiling**, artists must manually unpack all 8 texture sets, re-layout a unified Single-Atlas UV map, re-assign material IDs, and re-bake/re-export every texture map (or run complex Simplygon/InstaLOD Material Merging/Atlas Casting—which frequently degrades anisotropic normal quality and breaks shared shader masks unless planned from Day 1).

#### Trap 3: Shader & Feature Parity Mismatch
- **What Happens**: PC hero art direction leans on GPU features that stall or do not exist on mobile TBDR GPUs:
  - **8-bone / Unlimited Bone Influences** (crushes mobile vertex bandwidth)
  - **Multi-scatter Subsurface Scattering (SSS)** & Dual-Lobe Eye Refraction
  - **Dense Multi-Layer Alpha-Blended/Masked Hair Cards or Groom Strands** (triggers catastrophic TBDR overdraw + Early-Z breakage)
  - **Real-Time Chaos Cloth / Per-Vertex Fabric Simulation** (melts mobile CPUs)
  - **Parallax Occlusion Mapping (POM) / Tessellation / World-Position Displacement**
- **Runtime Symptom**: Simply stripping those shader branches for mobile makes the PC asset look **dead, flat, and plasticky** (hair looks like a blocky cardboard helmet; skin looks like dry clay; rigid un-simulated capes clip straight through legs). Artists end up re-authoring textures and geometry hacks to fake the missing lighting cues on mobile anyway.

#### Trap 4: Small-Screen Silhouette & Proportion Failure
- **What Happens**: An artist sculpting on a **32-inch 4K monitor** builds realistic thin leather straps, subtle 2 mm armor bevels, fine cloth wrinkles, and grounded realistic proportions.
- **Runtime Symptom on a 6-Inch Phone**: Fine straps break into 1-pixel dotted lines; thin metallic edges shimmer violently on camera motion; low-contrast realistic color palettes merge into muddy grey blobs against the background; distant abilities/weapons become unreadable during hectic touchscreen play.
- **Forced Double Work**: Art direction realizes post-alpha that the game "looks noisy and unreadable on phones" and must redesign silhouettes and repaint albedo contrast specifically for mobile.

#### Trap 5: Bone & Rig Overkill (Orphaned Weights & Pose Drift)
- **What Happens**: A PC character rig ships with 150–250+ joints (60+ facial joints, 20+ corrective/RBF helper joints, multi-chain cape/coat joints, finger phalanges, twist chains).
- **The Fatal Flaw**: If riggers did not author skinning strictly as a **hierarchical parent-fallback tree** (where every Tier-2 child bone sits cleanly under a Tier-0 core bone with non-destructive weight inheritance), stripping bones for mobile leaves vertices weighted to deleted or mismatched parents—causing sagging shoulders, twisted wrists, and broken weapon alignment.

#### Trap 6: Auto-LOD UV Seam Ripping & Tangent-Space Normal Collapse
- **What Happens**: Tangent-space normal maps are baked specifically against the **exact interpolated vertex normals** of the `LOD0` low-poly mesh (MikkTSpace tangent basis).
- **The Fatal Flaw**: When an automated decimator collapses edges on `LOD0` to produce a mobile `LOD2`:
  1. Unprotected UV seams crack or pull texture pixels across island borders (creating ugly black/bright stripes across faces and armor seams) unless **UV Seam Locking** / **Modular Seam Protection** (Simplygon / InstaLOD) is explicitly configured.
  2. Even when UV seams stay intact, removing half the support loops drastically changes the mesh's interpolated vertex normals—meaning the original `LOD0` normal map **no longer cancels out the mesh's shading gradients**, producing dark pillowy shading gradients and warped specular reflections across hard surfaces!

---

### 3.3 Why Naive "Build Mobile-Only → Upscale Later" ALSO Fails

Swinging to the opposite extreme—building *only* a lean 8,000-triangle mobile gameplay mesh with baked 512 px / 1024 px textures and hoping to "upscale it for PC/Console later"—is equally fatal:

| Asset Layer | What Happens When You Try to "Upscale" a Destructive Mobile Asset | Why It Forces a Full Rebuild |
| :--- | :--- | :--- |
| **Triangulated 8k Low-Poly Mesh** | Applying Catmull-Clark subdivision or remeshing smooths hard edges into melted blobs and destroys UV/normal-map tangent sync. | You cannot invent silhouette bevels, separated armor layers, or finger geometry that was never modeled. |
| **Baked 512 px / 1024 px Flattened Textures** | Bilinear or AI upscaling magnifies ASTC block noise and smears low-frequency painted strokes into synthetic plastic smudges. | Micro-roughness, crisp stitching, decals, and clean PBR material masks require high-res source data (`.spp`/`.sbs`), not pixel guessing. |
| **35-Bone Mitten-Hand Mobile Rig** | Zero finger joints, zero facial joints, 2-bone max vertex weights, baked-out cloth/hair. | Close-up PC cutscenes, emotes, and weapon inspects look stiff and archaic; adding fingers/face requires complete re-rigging, re-skinning, and re-animation. |
| **Over-Exaggerated Mobile Proportions** | Ultra-chunky isometric MOBA silhouettes designed for a 20 m top-down phone camera look cartoonishly distorted in a 2 m 4K third-person PC close-up. | Requires proportional re-sculpting if the PC camera moves closer to the hero. |

> **The Crucial Exception**: A mobile-first studio *can* scale cleanly to PC/Console **if and only if** it adopts **Strategy C ("Archive High, Ship Lean")**—retaining the high-poly sculpt, 4K procedural Substance source, and clean Master LOD0/Core Rig in source control from Day 1!

---

### 3.4 The 4 Proven AAA Cross-Platform Architectures (With Real Studio Case Studies)

Top global studios solve the double-work paradox by rejecting naive decimation and naive upscaling in favor of **four battle-tested production architectures**, chosen explicitly by game genre, art style, and camera distance.

---

#### Strategy A: The "Goldilocks Master LOD0" + Shared Atlas Architecture
**Exemplars**: Epic Games (*Fortnite*), HoYoverse (*Genshin Impact*, *Honkai: Star Rail*, *Zenless Zone Zero*), Kuro Games (*Wuthering Waves*).

**How It Works**:
Instead of building an extravagant 100k/8-material PC mesh and hacking it down, the studio engineers **ONE unified, stylized "Goldilocks" Master LOD0** that looks razor-sharp at 4K on PC/PS5 *and* obeys mobile structural physics from Day 1:

1. **Master Source Layer**: One stylized High-Poly sculpt (bold bevels, clean silhouettes that read equally well at 4K desktop and 6" mobile) + **4K non-destructive Substance source** (or stylized NPR ramp/ILM lightmaps).
2. **Unified Goldilocks Master LOD0**:
   - **Geometry**: Clean, deformation-optimized **15,000–35,000 triangles** (up to ~40k–55k on flagship single-hero anime ARPGs like *Genshin Impact* / *Honkai: Star Rail* / *ZZZ* where hair cards and layered outfits carry the entire silhouette—note these figures reflect community/datamined model analyses across modern HoYoverse titles, as HoYoverse does not publish official hard triangle caps; official technical talks such as CEO Haoyu Cai's GDC 2021 presentation emphasize stylized NPR shading, custom normals, and cross-platform scalability).
   - **Strict Material Slot Cap From Day 1**: Designed for **1–2 core atlased materials** (*Fortnite* cosmetic skins / general stylized cross-platform) or **3–4 disciplined NPR slots** (Face, Hair, Body, Dress/Accessories in HoYoverse/Kuro titles) with **single Skinned Mesh Renderer** hygiene to minimize CPU draw-call submission overhead.
   - **Strict Skinning & Rigging Parity**: **≤4 skin influences per vertex** natively on LOD0; hierarchical Bone-LOD skeleton separating Core → Fingers/Twist → Face/Hair/Cloth springs.
   - **Shader Parity by Design**: Stylized PBR or NPR Cel-Shading (custom vertex normals on faces, gradient ramp shadows, packed RGBA lightmap/ILM masks) replaces expensive photorealistic multi-scatter SSS and heavy ray-traced hair strands—so **mobile and PC maintain 95% identical art direction** even when mobile strips heavy post-processing!
3. **Zero-Double-Work Platform Cooking**:
   - **PC / PS5 / Xbox**: Ships `LOD0` + 2K/4K `BC7` textures + full spring/cloth physics + full-rate animation + volumetric/GI lighting.
   - **Flagship Mobile**: Ships `LOD0` (or clean seam-locked `LOD1` at 50%–65% tris) + 1K `ASTC 5×5 / 6×6` + capped spring bones + URO.
   - **Mid / Low-End Mobile**: Forces **`MinLOD = 1` or `2`** (physically stripping `LOD0` from the mobile build via `r.SkeletalMesh.StripMinLodDataDuringCooking=1`) + 512 px `ASTC 6×6 / 8×8` + Bone-LOD stripping fingers/face/secondary physics + 2-bone skin weight clamping + aggressive URO.
   - **Verified Case Study Details**:
     - **Epic Games (*Fortnite*)**: As documented in Epic's GDC talks (*Optimizing UE4 for Fortnite* and *Bringing Fortnite to Mobile with Vulkan and OpenGL ES*), *Fortnite* scales one unified cosmetic asset library across PC, Console, Switch, and Mobile using **Per-Platform `DeviceProfiles`**, **Skeletal Mesh LODs + Bone Reduction**, **Update Rate Optimization (URO)** for 100-player lobbies, **ACL animation compression** (~2× smaller memory, ~2.3× faster mobile decompression on Samsung S8), and **HLOD merged destructible proxies** driven by vertex-color culling.
     - **HoYoverse (*Genshin Impact* / *Honkai: Star Rail* / *Zenless Zone Zero*)**: Ships identical playable character catalogs simultaneously on iOS, Android, PC, and PlayStation by standardizing **shared body archetypes**, authoring **stylized NPR shaders** (custom face vertex normals, baked/ramp shadows, anisotropic anime hair highlights, strict overdraw auditing on combat VFX/outlines), minimizing Skinned Mesh Renderers/material slots per hero, and scaling texture compression, LOD bias, and shadow/post-process tiers cleanly across devices.

**Verdict**: **Zero double work.** Best possible ROI for **Stylized Cross-Platform** titles sharing a consistent third-person camera across PC, Console, and Mobile.

---

#### Strategy B: Dual-Mesh Single-Source Split (Showcase/PC vs. Mobile Gameplay)
**Exemplars**: Riot Games (*League of Legends: Wild Rift*), Tencent TiMi Studio Group (*Honor of Kings*, *Call of Duty: Mobile*, Team Jade's *Delta Force*).

**How It Works**:
When a game requires **extreme close-up fidelity** (a full-screen 3D skin-shop turntable, Gunsmith weapon inspection, or PC photorealistic tactical shooter) **AND** hyper-efficient **60–120 FPS mobile arena gameplay** (10 champions + 30 minions + heavy ability VFX in a top-down MOBA, or 48–64 player mobile warfare), **no single mesh silhouette is mathematically optimal for both cameras.**

Instead of forcing naive decimation (which fails Trap 1–4), Riot and Tencent share the **expensive upstream work** (Concept + High-Poly Sculpt + Master Substance Textures + Core Animation Skeleton) and **intentionally bifurcate at the game-mesh layer**:

1. **Shared Upstream Single Source (Zero Duplication of Creative Direction)**:
   - One approved Concept Turnaround & Art Bible.
   - One master **High-Poly Sculpt** (`.ztl`) & master **Substance Painter material setup**.
   - One canonical **Core Locomotion Skeleton** & gameplay animation set (with extended facial/finger rig layers additive on top).
2. **Branch 1 — Display / Showcase / PC Hero Mesh**:
   - Higher polygon count (industry range: **35,000–80,000 tris**), richer stylized PBR or photoreal material slots (3–6 slots including specular eyes, crisp normal maps, dynamic lobby lighting), full finger/facial rig for champion-select intros, skin showcase turntables, or PC client close-ups.
3. **Branch 2 — Bespoke Mobile Gameplay Mesh**:
   - Hand-retopologized or heavily artist-cleaned **Mobile Gameplay Mesh** (industry range: **5,000–15,000 tris** for MOBAs / competitive mobile shooters), **strict 1-material single atlas**, exaggerated camera-angle silhouette (chunkier weapons/hands/shoulders tuned for top-down isometric or fast touchscreen readability), simplified bone set (30–60 bones), baked secondary highlights/AO into diffuse where shaders simplify.
   - **Verified Case Study Details**:
     - **Riot Games (*League of Legends: Wild Rift*)**: As discussed in Riot's early *Wild Rift* developer diaries and widely documented in technical art comparisons (note: Riot does not publicly disclose exact polygon or bone caps), Riot rebuilt *Wild Rift* champions from scratch rather than porting legacy 2009 PC assets, implementing a clean architectural split between **high-detail Menu / Collection Display Models** (high polygon counts, enhanced stylized PBR, dramatic showcase lighting) and **optimized In-Game Gameplay Models** (drastically lower polygon counts, tighter textures, top-down silhouette clarity tuned for 60–120 FPS teamfights).
     - **Tencent TiMi / Team Jade (*Delta Force*, *Honor of Kings*, *Call of Duty: Mobile*)**: *Honor of Kings* and *Call of Duty: Mobile* combine aggressive **single-mesh merging & texture atlasing** for customizable skins (preventing 10+ draw calls on multi-piece loadouts) with dedicated high-detail lobby/gunsmith models vs. lean match-ready gameplay meshes. For cross-platform *Delta Force* (PC, Console, iOS, Android via Unreal Engine, with cross-progression and input-separated matchmaking), Team Jade leverages unified master assets feeding automated cross-platform **LOD/HLOD scaling, texture/ASTC cooking, shader tiering, and Nanite-to-mobile fallback pipelines** (presented across GDC and Unreal Fest sessions).

**Why Intentional Bifurcation Beats Naive Downscaling**:
Yes, building a clean 8k Mobile Gameplay Mesh alongside a 50k Showcase/PC Mesh adds ~2–4 planned artist-days per hero—**but because it is planned from Day 1 off the same High-Poly sculpt and Master Textures, it eliminates 10–15 unplanned days of fighting broken auto-decimation, exploding draw calls, and unreadable silhouettes!**

---

#### Strategy C: Future-Proof Mobile-Only Indie/AA Pipeline ("Archive High, Ship Lean")
**Target**: Small-to-mid studios (3–30 developers) launching **Mobile-Only today** on a tight budget, who may port to **Steam/PC/Switch/Console in 12–24 months** if the game succeeds.

Many mobile indies tragically destroy their future PC port by painting directly on 512 px flattened Photoshop files and modeling destructively at 6k tris with no high-poly source. Instead, adopt these **5 Zero-Waste Future-Proofing Rules** (adding <10% upfront effort while saving 80% of a future PC remaster):

1. **Always Archive High-Poly & Cage Sources**: Commit every clean ZBrush/Blender high-poly sculpt + baking cage into Git LFS / Perforce (never throw away source sculpts after baking!).
2. **Author Textures Non-Destructively at 2K–4K**: Work in Substance Painter/Designer at **2048×2048 or 4096×4096** `.spp`/`.sbs` with clean layer stacks. Set platform cook overrides to **512/1024 px ASTC** for mobile today—on PC launch day, flip the Platform Override to **2K/4K BC7** in 10 minutes!
3. **Author ONE Clean 15k–25k Deformation-Safe Master LOD0 + Hand-Cleaned 6k–10k Mobile LOD1**:
   - Build LOD0 cleanly (quad-flow loops at joints/face, strict **1–2 material atlas**, **≤4 bone weights**).
   - Hand-optimize (or seam-locked Simplygon/InstaLOD + manual joint cleanup) **LOD1 (6k–10k tris)** on the **exact same UV atlas and skeleton**.
   - **Today (Mobile Launch)**: Set Mobile `MinLOD = 1` (with `StripMinLodDataDuringCooking=1`) so mobile phones ship ONLY the lean 6k–10k mesh (zero bloat!).
   - **Tomorrow (PC/Console Port)**: Set PC `MinLOD = 0`—your entire character roster instantly jumps to crisp 15k–25k geometry + 2K/4K textures with **zero re-rigging, zero re-UVing, and zero re-animation!**
4. **Build the Modular Core + Finger/Face Rig Once**: Include basic finger & compact facial bones as cleanly isolated Tier-1/Tier-2 child branches in the Master Rig; strip them at cook time via UE5 `Bones to Remove` (or Unity rig mask) for low/mid mobile today, and enable them automatically on PC/Flagship tomorrow.
5. **Keep Shader Graphs Modular**: Author clean PBR/Stylized Master Materials with static platform switches (mobile = baked lightmap + 1 specular lobe + `half` math; PC = enables detail normals, full dynamic shadows, SSR/SSAO, and subtle rim/SSS).

---

#### Strategy D: Static Environment & Prop Downscaling Pipeline (Including Nanite-to-Mobile Fallback)
**Target**: Architecture, props, terrain rocks, vehicles, hard-surface kits across **all** games.

Unlike deforming characters, **Static Environments & Hard-Surface Props ARE the domain where "Build Mid/High-LOD First → Optimize Down Automatically" works brilliantly**—provided you respect three rigid laws:

1. **Trim Sheets & Shared Tileable Materials First**: Never uniquely texture 200 buildings in a mobile or cross-platform city. Build modular kits mapped onto 2–4 master Trim Sheets (2K–4K source → 1K/2K ASTC on mobile) so automatic LOD reduction never runs into material-slot explosion.
2. **Automated Seam-Locked LOD Chains + HLOD + Impostors**:
   - Author clean Mid-Poly LOD0 (matching PC/high-tier silhouette).
   - Auto-generate **LOD1 (50%), LOD2 (25%), LOD3 (10–12%)** via **Simplygon**, **InstaLOD**, or **UE5 Mesh Reduction** with **UV Seam Locking + Hard-Edge Protection** enabled.
   - Generate **HLOD (Hierarchical LOD)** merged proxy clusters for city blocks/outposts to collapse hundreds of distant draw calls into 1–5 draw calls on mobile.
   - Replace distant props/trees with **Octahedral Impostors / Billboards**.
3. **The Two Fatal Exceptions You MUST Override Manually**:
   - **Exception 1 — Foliage**: Do *not* auto-decimate desktop high-density leaf cards into ragged overdraw-heavy triangles. Author **tightly silhouette-cut mobile foliage cards** (6–12 tris per cluster, <20% empty alpha area) and switch quickly to instanced cross-card/impostor LODs.
   - **Exception 2 — UE5 Nanite-to-Mobile Fallback**: If PC/Console uses **Unreal Engine 5 Nanite** (million-triangle source meshes with no manual LOD chain), mobile platforms falling back off Nanite render the Static Mesh's auto-generated **Nanite Fallback Mesh**. Leaving default Fallback settings dumps bloated, poorly triangulated meshes onto mobile GPUs!
     - **Fix**: Explicitly tune **`Fallback Relative Error`** (or **`Fallback Triangle Percent`**) on every Nanite asset, audit the resulting fallback wireframe for micro-triangles/UV cracks, and for hero architectural pieces or complex silhouettes, supply a clean **custom Mobile LOD / Fallback override** and enforce `r.StaticMesh.StripMinLodDataDuringCooking=1` on non-Nanite mobile cooks.

---

## 4. Architecture Selection Flowchart & Comparative Decision Matrix

Use the deterministic decision tree below to route every asset category in your studio to the exact architecture that eliminates double work.

### 4.1 Deterministic Pipeline Selection Flowchart

```mermaid
flowchart TD
    START["New 3D Asset / Project Pipeline Decision"] --> Q1{"Asset Category?"}

    Q1 -->|"Static Environment, Prop, Vehicle, Architecture"| D["STRATEGY D: Mid/High-LOD -> Seam-Locked Auto-LOD + Trim Sheets + HLOD"]
    D --> D_SUB{"Foliage or UE5 Nanite?"}
    D_SUB -->|"Foliage"| D_FOL["Override: Hand-Cut Tight Foliage Cards (<20% Empty Alpha) + Impostors"]
    D_SUB -->|"UE5 Nanite PC -> Mobile"| D_NAN["Override: Tune Fallback Relative Error / Custom Mobile Fallback Mesh"]
    D_SUB -->|"Standard Static Prop"| D_OK["Ship Automated LOD0-3 + Per-Platform MinLOD Stripping"]

    Q1 -->|"Skeletal Character, Creature, or Hero Weapon"| Q2{"Target Platforms?"}

    Q2 -->|"Mobile-Only Today (Possible PC/Console Port Later)"| C["STRATEGY C: Archive High, Ship Lean (4K .spp + 18k-25k Master LOD0 + Hand-Cleaned 6k-10k Mobile LOD1)"]
    Q2 -->|"Simultaneous Cross-Platform (Mobile + PC/Console)"| Q3{"Camera Gap & Art Style?"}

    Q3 -->|"Stylized Art + Consistent TPS Camera (e.g., Fortnite, Genshin, HSR, WuWa)"| A["STRATEGY A: Goldilocks Master LOD0 (15k-35k tris, 1-2/4 Atlas Mats, <=4 Weights, Bone-LOD)"]
    Q3 -->|"Extreme Camera Split: Close-Up Showcase/PC vs. Top-Down MOBA or 60-120fps Photoreal Shooter"| Q4{"Team Size & Budget?"}

    Q4 -->|"AA / AAA Team (Dedicated Tech Art + Outsource)"| B["STRATEGY B: Dual-Mesh Single-Source Split (Shared High-Poly + Master Tex + Core Rig -> Showcase/PC Mesh + Bespoke Mobile Mesh)"]
    Q4 -->|"Small Indie Team (<15 Devs)"| A_FALLBACK["Pivot to STRATEGY A (Stylize Art Direction + Unified Goldilocks LOD0 to Avoid Dual-Mesh Overhead)"]
```

---

### 4.2 Side-by-Side Architecture Comparison Matrix

| Evaluation Axis | Naive PC LOD0 → Auto-Decimate *(AVOID)* | Naive Mobile-Only → Upscale *(AVOID)* | Strategy A: Goldilocks Master LOD0 | Strategy B: Dual-Mesh Single-Source Split | Strategy C: Archive High, Ship Lean | Strategy D: Static Env & Prop Downscale |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Double-Work Risk** | **Extreme (80%–100% rework)** | **Extreme (90%–100% rebuild on port)** | **Near-Zero (<5%)** | **Low & Planned (+15%–25% mesh time; 0% unplanned rework)** | **Low (+10% upfront archiving; saves 80% on PC port)** | **Near-Zero (<5% w/ Foliage/Nanite rules)** |
| **Mobile Performance Ceiling** | **Fails** (Draw-call explosion, quad waste, broken Early-Z) | **High** (Built strictly for phones) | **High** (1–4 mats, Bone-LOD, ASTC, URO) | **Maximum** (Bespoke 1-mat 5k–15k arena mesh) | **Maximum** (Ships hand-cleaned LOD1 only via MinLOD strip) | **High** (Trim sheets, HLOD, instancing) |
| **PC / Console Visual Ceiling** | High (PC only) | **Fails** (Blobby geo, blurry maps, stiff rig) | **Very High** (Stylized 4K shines on PC/PS5) | **Maximum** (Dedicated 40k–80k photoreal/showcase hero) | **High** (Unlocks 18k–25k LOD0 + 2K/4K BC7 on PC) | **Maximum** (Full LOD0/Nanite + 2K/4K) |
| **Artist-Days per Hero Character** | 25–45 days *(incl. painful mobile salvage)* | 10–15 days *(+25 days full rebuild on port)* | **15–22 days** (1 mesh, 1 UV, 1 rig) | **20–30 days** (1 sculpt/tex + 2 planned game meshes) | **14–20 days** (1 sculpt/tex + LOD0 + hand-cleaned LOD1) | N/A (Props: 0.5–4 days; Modular kits: 5–15 days) |
| **Rig & Animation Maintenance** | Severe (weight drift, broken faces) | Broken on port (no fingers/face) | **Single Skeleton + Bone-LOD** | **Single Core Skeleton** + additive Showcase face/finger layer | **Single Master Skeleton** + cook-time Bone-LOD strip | Static / minimal simple pivot animation |
| **Shader Parity Effort** | Severe (SSS/Hair/Cloth break mobile) | Low until PC port | **Unified Stylized PBR / NPR** w/ platform switch | Separate Showcase shader + ultra-lean Mobile gameplay shader | Modular Master Material w/ static quality switch | Shared Trim / Master Material w/ mobile branch |
| **Ideal Game Genre** | None | Throwaway hyper-casual prototypes | Cross-plat Battle Royale, Anime/Stylized ARPG, Open-World Co-op | Competitive MOBAs, Tactical Shooters, Skin-Monetized Flagships | Indie/AA Mobile-First RPGs, Roguelikes, Shooters eyeing Steam | All genres (Architecture, Props, Biomes, Hard-Surface) |
| **Real Studio Exemplars** | *(Countless cancelled/delayed mobile ports)* | *(Legacy mobile ports requiring total remasters)* | *Fortnite*, *Genshin Impact*, *Honkai: Star Rail*, *Wuthering Waves* | *Wild Rift*, *Honor of Kings*, *Call of Duty: Mobile*, *Delta Force* | Modern AA/Indie cross-progression studios | Universal AAA standard (Unreal/Unity pipelines) |
| **Primary Failure Mode if Misexecuted** | Everything breaks simultaneously | Destructive 512 px art kills PC launch | Letting artists exceed 2–4 mats or add photoreal SSS/hair | Letting Display & Gameplay silhouettes diverge too far | Forgetting to archive `.spp`/`.ztl` or breaking UV parity on LOD1 | Auto-decimating foliage cards or ignoring Nanite Fallback meshes |

---

## 5. Mobile & Cross-Platform "DO NOT DO" Anti-Pattern Checklist + Cook-Time Automation Blueprint

### 5.1 The 14 Cardinal Mobile & Cross-Platform "DO NOT DO" Anti-Patterns

| # | "DO NOT DO" Anti-Pattern | Hardware / Pipeline Consequence | Production-Proven Fix |
| :--- | :--- | :--- | :--- |
| **1** | **Profiling performance on a cold flagship phone for 30 seconds** | Misses the 2–5 min thermal cliff where SoC drops from 10 W to 3–5 W sustained (40%–70% perf loss). | Enforce **15-minute Thermal Soak Tests** on your actual minimum-spec target Android + mid-tier iOS hardware. |
| **2** | **Shipping 6+ material slots on a mobile gameplay character** | Multiplies CPU draw calls ×6 across base, shadow, and outline passes; saturates main thread. | Enforce **1–2 material slots** (max 3–4 in single-hero NPR games) via Single-Atlas UV packing from Day 1. |
| **3** | **Using `clip()`/`discard` alpha-test on large overlapping foliage/hair quads** | Disables Early-ZS / Apple HSR / Mali FPK / Adreno LRZ; explodes fragment overdraw and battery heat. | Tightly silhouette-cut foliage cards (<20% empty alpha), sort Opaque → Masked → Translucent, and minimize layered hair cards. |
| **4** | **Leaving desktop 3-segment bevels & micro-triangles on gameplay LODs** | Sub-4×4 px triangles waste **75% of 2×2 pixel quad fragment lanes** as helper invocations and bloat TBDR binning. | Bake micro-bevels into 2-channel normal maps; keep gameplay triangulation equilateral-ish with aggressive LODs. |
| **5** | **Setting UE5 `MinLOD = 1` without enabling `StripMinLodDataDuringCooking=1`** | Mobile phones never render LOD0, yet **LOD0 vertex data is still packaged into the APK/IPA**, wasting hundreds of MB of download & RAM! | Always set `r.StaticMesh.StripMinLodDataDuringCooking=1` and `r.SkeletalMesh.StripMinLodDataDuringCooking=1` in config. |
| **6** | **Compressing normal maps as 3-channel RGB or ASTC 8×8** | Cross-channel RGB correlation + coarse 8×8 blocks turn smooth curved armor/skin into blocky faceted noise. | Use **2-channel Normal compression (RG/RA + Z-reconstruction)** at **ASTC 4×4 or 5×5** (hero) / **6×6** (env). |
| **7** | **Enabling 8-bone / Unlimited Bone Influences on mobile skeletal LODs** | Doubles vertex attribute bandwidth and skinning shader cost on Mali/Adreno. | Strictly cap **≤4 weights on LOD0** and **≤2 weights on LOD1/LOD2** (`TwoBones` in Unity / UE5 per-LOD **`Max Bones Influence`**, C++ `FSkeletalMeshOptimizationSettings::MaxBonesPerVertex`). |
| **8** | **Running Chaos Cloth, 100+ FACS morph targets, or un-LOD'd KawaiiPhysics in gameplay** | Crushes mobile CPU game/worker threads and bloats morph-target vertex buffers. | Ban Chaos Cloth on mobile; cap KawaiiPhysics chains & disable via AnimBP LOD; use 12–25 compact joints/blendshapes. |
| **9** | **Running full 60 Hz animation evaluation on distant NPCs/players** | Wastes 40%–65% of CPU animation time on characters covering 20 pixels. | Enable **URO (Update Rate Optimization)** in UE5 or distance-stepped Animator ticking in Unity. |
| **10** | **Compressing Vertex Animation Textures (VAT) with ASTC/ETC2** | Lossy block compression corrupts encoded XYZ coordinates, causing violent crowd mesh jitter and tearing. | Keep VATs strictly **uncompressed** (`RGBA16F` or quantized `RGBA8`), use Bone-Lookup mode, bake at 15–20 FPS, and cap crowd meshes <1,000 verts. |
| **11** | **Using desktop full-scene Depth Pre-Pass blindly on TBDR GPUs** | Doubles vertex shader and tile-binning bandwidth while duplicating what Apple HSR / Mali FPK / Adreno LRZ already handle. | Keep default TBDR opaque front-to-back ordering; profile before enabling any selective pre-pass. |
| **12** | **Leaving default `float` (`FP32`) math throughout mobile fragment shaders** | Halves ALU throughput and doubles register pressure on Mali & Adreno GPUs. | Default mobile fragment lighting/color math to **`half` (`FP16`/`mediump`)**; reserve `float` (`highp`) for positions, depth, and atlas UVs. |
| **13** | **Packing sharp binary masks next to smooth gradients in RGB ASTC 6×6/8×8** | ASTC RGB block sharing bleeds hard metallic/emissive edges into smooth AO/roughness channels. | Use ASTC 4×4/5×5 for packed ORM maps or isolate sharp high-contrast masks into the independent Alpha plane. |
| **14** | **Using UE5 Nanite on PC while ignoring the mobile Fallback Mesh** | Mobile cooks inherit unoptimized auto-generated fallback geometry full of sliver triangles and blown budgets. | Explicitly tune `Fallback Relative Error` / `Fallback Triangle Percent` or assign custom Mobile Fallback LODs on every Nanite asset. |

---

### 5.2 Unreal Engine 5 Cook-Time & Runtime Automation Blueprint

Zero-double-work cross-platform pipelines rely on **automated cook-time stripping and device profiling**—never manual duplicate folders (`Char_PC` vs. `Char_Mobile`) unless deliberately executing Strategy B.

#### A. Mandatory Cook-Time Stripping (`Config/DefaultEngine.ini`)
Ensure high-end PC `LOD0` geometry is physically omitted from mobile `.pak`/`.utoc` builds whenever `MinLOD >= 1` is configured for iOS/Android:

```ini
[ConsoleVariables]
; MUST be under [ConsoleVariables] (not [/Script/Engine.RendererSettings], which the cooker ignores!)
; Physically strip unused high-detail LODs below Per-Platform MinLOD during cooking
r.StaticMesh.StripMinLodDataDuringCooking=1
r.SkeletalMesh.StripMinLodDataDuringCooking=1

; Enable ACL (Animation Compression Library) - default in UE 5.3+
; Verify all AnimSequences use ACL compression codec (DefaultBoneCompressionSettings)
```

#### B. Tiered Mobile Device Profiles (`Config/DefaultDeviceProfiles.ini`)
Map device tiers cleanly to mesh LOD bias, texture mip limits, animation URO, and shader caps:

```ini
[Android_Low DeviceProfile]
DeviceType=Android
BaseProfileName=Android
+CVars=r.SkeletalMeshLODBias=2
+CVars=r.StaticMeshLODDistanceScale=1.75
+CVars=r.MipMapLODBias=1
+CVars=r.MaxAnisotropy=2
; Note: Raw r.ShadowQuality CVars can be overridden at runtime by Scalability Groups (sg.ShadowQuality / DefaultScalability.ini) — align DeviceProfile shadow tiers with sg.ShadowQuality!
+CVars=sg.ShadowQuality=0
+CVars=r.ShadowQuality=0
+CVars=r.Shadow.CSM.MaxMobileCascades=0
+CVars=a.URO.Enable=1
+CVars=a.URO.ForceAnimRate=2
+CVars=r.MobileContentScaleFactor=0.75

[Android_Mid DeviceProfile]
DeviceType=Android
BaseProfileName=Android
+CVars=r.SkeletalMeshLODBias=1
+CVars=r.StaticMeshLODDistanceScale=1.25
+CVars=r.MipMapLODBias=0
+CVars=r.MaxAnisotropy=4
; Align with DefaultScalability.ini so Scalability Group updates do not overwrite raw r.ShadowQuality
+CVars=sg.ShadowQuality=2
+CVars=r.ShadowQuality=2
+CVars=a.URO.Enable=1
+CVars=r.MobileContentScaleFactor=0.85

[Android_High DeviceProfile]
DeviceType=Android
BaseProfileName=Android
+CVars=r.SkeletalMeshLODBias=0
+CVars=r.StaticMeshLODDistanceScale=1.0
+CVars=r.MipMapLODBias=0
+CVars=r.MaxAnisotropy=8
+CVars=a.URO.Enable=1

[iOS_High DeviceProfile]
DeviceType=IOS
BaseProfileName=IOS
+CVars=r.SkeletalMeshLODBias=0
+CVars=r.MipMapLODBias=0
+CVars=a.URO.Enable=1
```

#### C. Skeletal Mesh, Bone-LOD, Physics & Texture Group Rules (Per-Asset & Project-Wide)
1. **Per-Platform `Minimum LOD` (`LODSettings` Asset)**: Assign a shared `USkeletalMeshLODSettings` Data Asset across all characters so technical artists control the entire roster from one file:
   - `Default / Windows / PS5 / Xbox`: `MinLOD = 0`
   - `iOS / Android (High/Mid)`: `MinLOD = 1` (if Strategy C or high-poly Strategy A) or `MinLOD = 0` (if Strategy A Goldilocks LOD0 fits flagship)
   - `Android_Low`: `MinLOD = 2` (or `r.SkeletalMeshLODBias=2` via Device Profile)
2. **Per-LOD Bone Stripping & Weight Clamping**:
   - **LOD0**: All active gameplay bones; **`Max Bones Influence = 4`** (C++ `FSkeletalMeshOptimizationSettings::MaxBonesPerVertex` / Python `max_bones_per_vertex`).
   - **LOD1**: Add Fingers + Twist + Facial micro-joints to **`Bones to Remove`** (which *automatically* re-weights removed bones onto their nearest surviving ancestor), and optionally assign **`Bake Pose`** to freeze removed vertices into a natural posture (e.g., relaxed/closed fist rather than splayed A-pose fingers) *before* stripping and re-weighting; clamp **`Max Bones Influence = 4`** (or `2` on background NPCs).
   - **LOD2**: Strip remaining secondary/cloth/hair dynamic joints; clamp **`Max Bones Influence = 2`**.
3. **AnimBP Physics LOD Cutoff (`KawaiiPhysics` / `AnimDynamics`)**: Set **`LOD Threshold = 0`** (or `1` on flagship) on every `KawaiiPhysics` node inside the Animation Blueprint so secondary bone simulation automatically skips evaluation at LOD1/LOD2 and on low-end mobile profiles with zero blueprint branching overhead.
4. **Texture Group ASTC Mapping (`TextureLODSettings`)**:
   - `TEXTUREGROUP_CharacterNormalMap` / `UI`: `ASTC_4x4` or `ASTC_5x5`, `MaxLODSize = 1024` (Mobile) / `2048` (PC).
   - `TEXTUREGROUP_Character`: `ASTC_5x5` or `ASTC_6x6`, `MaxLODSize = 1024` (Mobile) / `2048` (PC).
   - `TEXTUREGROUP_World` / `WorldNormalMap`: `ASTC_6x6` (Normal) / `ASTC_8x8` (Albedo/ORM/Lightmap), `MaxLODSize = 1024` (Mobile) / `2048` (PC).
   - Always enable **Streaming Pool budgets** sized explicitly per RAM tier (e.g., `r.Streaming.PoolSize=300` on 4 GB Android vs. `1000+` on flagship vs. `3000+` on PC).

---

### 5.3 Unity (URP / Unity 6) Cook-Time & Runtime Automation Blueprint

In Unity (used heavily by *Wild Rift*, *Honor of Kings*, *Call of Duty: Mobile*, and *Genshin Impact* via custom-extended forks), cook-time parity is enforced through **`AssetPostprocessor`**, **Quality Tier Presets**, **SRP Batcher**, and **Addressables**.

#### A. Automated `AssetPostprocessor` for Zero-Manual-Error Mobile Texture Cooking
Enforce platform overrides deterministically on import so artists work exclusively on 2K–4K source PNG/TGA/PSD textures without ever manually touching per-platform dropdowns:

```csharp
#if UNITY_EDITOR
using UnityEditor;
using UnityEngine;

public class CrossPlatformTexturePostprocessor : AssetPostprocessor
{
    void OnPreprocessTexture()
    {
        var importer = (TextureImporter)assetImporter;
        string path = assetPath.ToLowerInvariant();

        bool isNormal   = importer.textureType == TextureImporterType.NormalMap || path.Contains("_n.");
        bool isHero     = path.Contains("/characters/") || path.Contains("/weapons/");
        bool isMaskORM  = path.Contains("_orm.") || path.Contains("_mra.") || path.Contains("_ilm.");
        bool isVAT      = path.Contains("/vat/");

        // Enforce 2-channel Normal Map import type on newly imported _n textures
        if (isNormal)
        {
            importer.textureType = TextureImporterType.NormalMap;
        }

        // Enforce Linear color space (disable sRGB) on ORM/MRA/ILM data masks
        if (isMaskORM)
        {
            importer.sRGBTexture = false;
        }

        // Never compress Vertex Animation Textures (lossy ASTC destroys spatial coordinates)
        if (isVAT)
        {
            importer.sRGBTexture = false;
            importer.mipmapEnabled = false;
            importer.filterMode = FilterMode.Point;
            importer.textureCompression = TextureImporterCompression.Uncompressed;
            return;
        }

        importer.mipmapEnabled = true;
        importer.streamingMipmaps = true; // Enable Mipmap Streaming for tight mobile RAM

        // PC / Console Standalone Override (High-Fidelity BC7 / BC5)
        var pcSettings = new TextureImporterPlatformSettings
        {
            name = "Standalone",
            overridden = true,
            maxTextureSize = isHero ? 4096 : 2048,
            format = isNormal ? TextureImporterFormat.BC5 : TextureImporterFormat.BC7,
            compressionQuality = 50
        };
        importer.SetPlatformTextureSettings(pcSettings);

        // Android Override (ASTC 5x5 Hero Normals & Linear Masks, 6x6 Hero Albedo / Env Normals, 8x8 Env Albedo)
        var androidSettings = new TextureImporterPlatformSettings
        {
            name = "Android",
            overridden = true,
            maxTextureSize = isHero ? 1024 : 512,
            format = isNormal
                ? (isHero ? TextureImporterFormat.ASTC_5x5 : TextureImporterFormat.ASTC_6x6)
                : (isMaskORM ? TextureImporterFormat.ASTC_5x5
                             : (isHero ? TextureImporterFormat.ASTC_6x6 : TextureImporterFormat.ASTC_8x8)),
            compressionQuality = 50
        };
        importer.SetPlatformTextureSettings(androidSettings);

        // iOS Override (ASTC Universal — 2048 Hero / 1024 Env; preserve 5x5 on packed linear masks)
        var iosSettings = new TextureImporterPlatformSettings
        {
            name = "iPhone",
            overridden = true,
            maxTextureSize = isHero ? 2048 : 1024,
            format = isNormal
                ? (isHero ? TextureImporterFormat.ASTC_4x4 : TextureImporterFormat.ASTC_6x6)
                : (isMaskORM ? TextureImporterFormat.ASTC_5x5
                             : (isHero ? TextureImporterFormat.ASTC_5x5 : TextureImporterFormat.ASTC_6x6)),
            compressionQuality = 50
        };
        importer.SetPlatformTextureSettings(iosSettings);
    }
}
#endif
```

#### B. Unity Runtime Quality Tiers, Skin Weights, LODs & Addressables Delivery
1. **Skin Weights per Quality Tier (`QualitySettings.skinWeights`)**:
   - **Low / Mid Android Preset**: `QualitySettings.skinWeights = SkinWeights.TwoBones;` (halves per-vertex skinning cost globally).
   - **Flagship Mobile & PC Preset**: `QualitySettings.skinWeights = SkinWeights.FourBones;`.
2. **Global Mipmap Limit (`QualitySettings.globalTextureMipmapLimit`)**:
   - Replaces legacy `masterTextureLimit` (Unity 2022.2+ / Unity 6). Set `0` (Full) on Flagship/PC, `1` (Half Res) on 4 GB Mid-Range, `2` (Quarter Res) on 3 GB Low-End Android—and exempt critical UI/Font atlases via `ignoreMipmapLimit = true`.
3. **Mesh `LODGroup` + Platform LOD Clamp**:
   - Set **`QualitySettings.maximumLODLevel = 1`** on Low-End Android (skips `LOD0` entirely; combine with Addressables variant stripping so `LOD0` meshes aren't even downloaded on low-tier phones!) and scale **`QualitySettings.lodBias`** (`0.6` Low / `0.85` Mid / `1.0` Flagship / `1.5` PC).
4. **Draw-Call Batching Hygiene (URP — SRP Batcher vs. GPU Instancing Trap)**:
   - Make all mobile shaders **SRP Batcher compatible** (pack all per-material properties into a `UnityPerMaterial` `CBUFFER`).
   - **Critical URP Trap**: Attaching a **`MaterialPropertyBlock` BREAKS the SRP Batcher** (kicking that renderer off the persistent `UnityPerMaterial` CBUFFER fast path). Choose the right mechanism per use case:
     - *Unique/Skinned Heroes & Props (SRP Batcher path)*: Use **pre-allocated Material Variant assets** sharing one shader (SRP Batcher keeps material switches ultra-cheap on CPU), or on **Unity 6.3+**, pass a 32-bit `uint` via **Renderer Shader User Value (`SetShaderUserValue` / `unity_RendererUserValue`)** without breaking SRP batching. Never call `renderer.material` at runtime (which silently clones materials and leaks VRAM!).
     - *Identical Static/VAT Crowds & Foliage (GPU Instancing path)*: SRP Batcher and GPU Instancing are mutually exclusive paths—configure instanced shaders with `UNITY_INSTANCING_BUFFER_START` + `Material.enableInstancing = true` and push per-instance tint/frame data via `MaterialPropertyBlock`.
5. **Addressables + Play Asset Delivery (PAD) / iOS On-Demand Resources (ODR)**:
   - Keep the initial Google Play base AAB **strictly under 200 MB** (core engine, login/tutorial, minimal SD assets).
   - Split downloadable asset bundles into **SD Pack (512 px ASTC + Mobile LODs)** vs. **HD Pack (1K–2K ASTC + High LODs + Lobby Display Assets)** delivered via **Google Play Asset Delivery** / **Apple ODR** or CDN so budget 32 GB/64 GB phones never waste storage on flagship assets.

---

### 5.4 Automated Pre-Commit / CI Asset Validation Gate

Never rely on human willpower to keep PC bloat out of a mobile/cross-platform repository. Enforce these automated checks inside Unreal's **Data Validation (`UEditorValidatorBase`)** or Unity's **`AssetPostprocessor` / CI Build Validator** before any `.fbx`/`.uasset` merges to `main`:

| Validation Rule | Automated Check Criterion | Fail Action |
| :--- | :--- | :--- |
| **Material Slot Ceiling** | Mobile Gameplay Character `MaterialSlots.Count <= 2` (or `<= 4` if NPR anime spec) | **Hard Reject** |
| **Max Skin Influences** | `LOD0 <= 4` influences/vert; `LOD1+ <= 2` influences/vert | **Hard Reject** |
| **Skeleton Bone Ceiling** | Active gameplay bones on Mobile LOD `<= 75` (Low LOD `<= 45`) | **Hard Reject** |
| **Triangle Budget & Micro-Tri Audit** | Per-LOD triangle count within tier table + flag any asset whose average triangle area at gameplay camera distance `< 12 px` | **Warn / Hard Reject** |
| **Texture Dimensions & Compression** | Strict Power-of-Two (except UI atlases), `StreamingMipmaps = true`, Normal maps set to `Normalmap` (2-channel ASTC, never `8x8` for hero) | **Hard Reject** |
| **Alpha-Test / Masked Audit** | Any material using `Masked`/`clip()`/`discard` flags a Tech Art review; foliage cards audited for empty alpha `< 20%` | **Tech Art Gate** |
| **MinLOD Strip Verification** | CI verifies `StripMinLodDataDuringCooking=1` on UE5 mobile cooks and checks cooked `.pak`/AAB size delta (`< 200 MB` base AAB) | **CI Build Failure** |
| **Source Archive Parity (Strategy C)** | Every game-ready hero mesh checks for a linked High-Poly sculpt + 2K–4K `.spp` source path in metadata | **Warn / Gate** |

---

## 6. Primary References & Verified Technical Sources

All hardware mechanics, compression specifications, engine flags, and studio case study citations in this chapter are grounded in primary vendor documentation, conference talks, and verified engineering benchmarks:

1. **ARM Mali GPU Architecture & Artist Best Practices**
   - *Arm Mali GPU Best Practices Developer Guide* (`developer.arm.com`) — Tile-Based Rendering (16×16 tiles), Early-ZS & Forward Pixel Kill (FPK), `discard`/alpha-to-coverage/depth-write hazards, 2×2 Pixel Quad rasterization & micro-triangle helper invocations, Transaction Elimination (TE), Arm Frame Buffer Compression (AFBC), and ASTC block-size guidelines.
   - *ASTC (Adaptive Scalable Texture Compression) Specification* (Khronos Group / ARM & AMD) — 128-bit block architecture and exact bpp ratios (`4×4 = 8.00 bpp` through `12×12 = 0.89 bpp`).
2. **Qualcomm Adreno & Apple Silicon Mobile GPU Guides**
   - *Qualcomm Adreno GPU Optimization Guidelines* (`developer.qualcomm.com`) — FlexRender™ (hybrid binning vs. direct rendering), Low-Resolution Z (LRZ) rejection & `discard`/depth-state hazards, Universal Bandwidth Compression (UBWC), `half` (FP16) ALU throughput, and mobile thermal throttling envelopes (~8–12 W peak vs. ~3–5 W sustained passive SoC budgets, LPDDR5/5X bandwidth).
   - *Apple Metal Best Practices & TBDR Architecture* (`developer.apple.com`) — Tile-Based Deferred Rendering, hardware Hidden Surface Removal (HSR), 32×32 on-chip tiles/Imageblocks, and App Store Connect bundle caps (4 GB uncompressed app bundle, 500 MB `__TEXT` executable limit, 200 MB cellular download prompt) & On-Demand Resources (ODR).
3. **Google Play Mobile Distribution Standards**
   - *Android Developers — Play Asset Delivery (PAD) & Android App Bundle (AAB)* (`developer.android.com`) — 200 MB compressed base AAB limit and install-time / fast-follow / on-demand asset packs replacing legacy OBB expansion files.
4. **Epic Games (*Fortnite*) & Unreal Engine 5 Documentation**
   - *Optimizing UE4 for Fortnite* (GDC) & *Bringing Fortnite to Mobile with Vulkan and OpenGL ES* (Khronos / Epic Games) — Device Profiles, Per-Platform scalability, Skeletal Mesh LODs & Bone Reduction, Update Rate Optimization (URO), HLOD destructible proxy merging, and PSO pre-compilation.
   - *Unreal Engine 5 Official Documentation* (`dev.epicgames.com`) — Skeletal Mesh LODs (`Bones to Remove`, `Bake Pose`, `Max Bones Influence` / `FSkeletalMeshOptimizationSettings::MaxBonesPerVertex`), Per-Platform `MinLOD`, `[ConsoleVariables]` `r.StaticMesh.StripMinLodDataDuringCooking`, `r.SkeletalMesh.StripMinLodDataDuringCooking`, `r.SkeletalMeshLODBias`, Nanite Fallback Mesh (`Fallback Relative Error` / `Fallback Triangle Percent`), and `AnimToTexture` (VAT Bone-Lookup vs. Vertex Mode, 8-bit vs. 16-bit precision trade-offs).
   - *Animation Compression Library (ACL)* — Nicholas Frechette (Epic Games; integrated as UE default codec starting in UE 5.3), *Fortnite* mobile benchmarks (~2× smaller memory footprint, ~2.3× faster decompression on Samsung S8 vs. legacy UE4 automatic codecs, 30%–45%+ memory savings).
5. **Unity Mobile Optimization Documentation**
   - *Optimize Your Mobile Game Performance* (Official Unity E-Book, Unity Accelerate Solutions) — SRP Batcher, Texture Atlasing, ASTC/ETC2 platform overrides, `LODGroup`, `QualitySettings.skinWeights` (`TwoBones` / `FourBones`), `QualitySettings.globalTextureMipmapLimit`, and Addressables / Cloud Content Delivery.
6. **AAA Cross-Platform & Mobile Studio Case Studies**
   - **Riot Games (*League of Legends: Wild Rift*)** — Riot developer diaries & technical art analyses documenting ground-up champion rebuilds for mobile, stylized PBR, top-down silhouette readability, and separate Menu/Collection Display Models vs. optimized In-Game Gameplay Models.
   - **HoYoverse (*Genshin Impact*, *Honkai: Star Rail*, *Zenless Zone Zero*)** — Haoyu Cai GDC 2021 *Genshin Impact* technical presentation and NPR/cel-shading engineering deep dives covering stylized anime shaders, custom vertex normals, ramp/lightmap masks, single-skinned-mesh/draw-call hygiene, overdraw control, and simultaneous Mobile/PC/PlayStation scalability.
   - **Tencent TiMi Studio Group / Team Jade (*Delta Force*, *Honor of Kings*, *Call of Duty: Mobile*)** — GDC & Unreal Fest cross-platform optimization presentations on unified PC/Console/Mobile asset downscaling, HLOD clustering, Nanite-to-mobile fallback workflows, single-mesh merging, and aggressive skin atlasing.
7. **Automated LOD Middleware**
   - **Simplygon** (`simplygon.com`) — Skinning & Blend Shape Preservation, Bone Reduction, UV Seam Locking, Modular Seams, and Material Merging/Atlas Casting.
   - **InstaLOD** (`instalod.io`) — Adaptive Skeletal Mesh Optimization, Rig Optimization (`Leaf Bone Weld Distance`, `Max Influences Per Vertex`), UV boundary protection, and JSON pipeline automation.
