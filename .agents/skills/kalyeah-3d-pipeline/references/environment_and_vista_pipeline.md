# Kalyeah Arena Environments, Modular Kits, Mobile Terrain & Distant Vistas (v4.0.0 — Blender 5.2.2 → Unity URP Mobile)

> **Purpose:** Complete AI-executable specification for building **VALORANT-readable × Marvel Rivals-vertical** competitive arenas, `4 m` modular architectural kits, exact `128 px` power-of-2 Master Trim Sheets, greybox traversal gyms, mobile ground meshes, stylized foliage, mesh decals, catenary splines, mobile destructible cover, and zero-overdraw distant vistas for **Kalyeah v4.0.0** on **Unity URP Flagship Mobile**.

---

## 1. The 3-Ring Distance Architecture (Massive Scale at `<= 16` Vista Draw Calls)

Never build an entire city or mountain range at playable detail. Split every Kalyeah arena into **three strictly budgeted spatial rings** enforcing a combined **Ring 2 + Ring 3 cap of `<= 16` draw calls** (`6–12` Ring 2 + `2–4` Ring 3):

```mermaid
flowchart LR
    R1["RING 1: Playable Arena (0 - 80 m)\n4m Modular Kits · 2-4 Master Trim Sheets\nConvex UBX/UCX Collision · UV1 Lightmaps (Static Only)\nLight Probes on Breakables · Calm 45-165 sRGB"]
    R2["RING 2: Mid-Ground Shells (80 - 300 m)\nLow-Poly Silhouettes (100-600 tris/block)\nZERO interior/back/bottom faces · ZERO collision\n1 Shared 1K-2K Facade Atlas · 6-12 Draw Calls"]
    R3["RING 3: Distant Vista & Horizon (300 m - 2 km)\nCurved Skyline/Mountain Strips + Skybox Dome\nUnlit Vertex-Color Atmospheric Perspective Haze\nZERO lights/shadows/lightmaps · 2-4 Draw Calls"]

    R1 --> R2 --> R3
```

| Metric | **Ring 1 (Playable `0–80 m`)** | **Ring 2 (Mid-Ground `80–300 m`)** | **Ring 3 (Vista Horizon `300 m–2 km`)** |
| :--- | :---: | :---: | :---: |
| **Scene Tri Budget** | `180k–350k` visible | `30k–80k` total | `5k–20k` total |
| **Draw Calls** | `80–180` (SRP Batcher + GPU Instancing) | **`6–12`** (1–2 shared atlases) | **`2–4`** (1 unlit vista atlas + skybox) |
| **Combined Vista Cap** | Playable budget (separate) | **Ring 2 + Ring 3 Combined `<= 16` Draw Calls** | **Ring 2 + Ring 3 Combined `<= 16` Draw Calls** |
| **Collision** | Strictly convex `UBX_`/`UCX_` (`0` ComplexAsSimple) | **NONE** (`0` colliders) | **NONE** (`0` colliders) |
| **Lighting & Shadows** | Baked `UV1` Lightmaps (static) + Light Probes (breakable) | Light Probes or Vertex-Color Unlit (`Cast/Receive Shadows OFF`) | **100% Unlit Atmospheric Fog Shader** (`Kalyeah_Vista_UnlitFog_URP`) |
| **Primary Shader** | `Kalyeah_Env_TrimSheet_URP` / `TriVertexBlend` / `Decal_Mesh` | `Kalyeah_Vista_UnlitFog_URP` / Lightmapped Facade | `Kalyeah_Vista_UnlitFog_URP` (horizon-locked fog) |
| **Textures & ASTC** | `2048²` Master Trim Sheets (`ASTC 5×5` Base/_MAES, `4×4` N); `1024²` Ground/Foliage/Decals | `1024²` Shared Facade/Cliff Atlas (`ASTC 6×6`) | `512²–1024²` Silhouette/Cloud Strip (`ASTC 6×6`/`8×8`) |

---

## 2. VALORANT × Marvel Rivals Competitive Map Readability Rules

1. **The Calm Background Law (Kills 6v6 Visual Soup):**
   - Heroes occupy **`[38, 235]` sRGB** with crisp `180–235` upper-body focal values and high-contrast Team/Enemy Fresnel rims + CVD outlines.
   - Playable Ring-1 walls and floors **MUST stay calm and low-frequency**: clamp architectural albedo luminance to **`[45, 165]` sRGB** with **moderate saturation (`<= 0.45` HSV)** and large clean **"Areas of Rest"** across hero eye-line height (`Z = 0.8–2.2 m`) so enemy heads and silhouettes read in `< 50 ms`.
   - Place color-coded **Zone Callout Accents** (e.g., Manila Jeepney Gold, Intramuros Terracotta, Market Teal, BGC Cobalt) strictly on **trim bands, banners, overhead signs, and floor stripes** (`Z < 0.3 m` or `Z > 2.6 m`) — never as noisy wallpaper behind head-level sightlines.
2. **3P *Marvel Rivals* Verticality & Camera Clearances:**
   - **Minimum Corridor Width:** **`4.0 m`** (short flank alleys `>= 3.0 m`) so the `2.45 m` over-the-shoulder camera (`FOV 65°`) never clips walls during strafing.
   - **Minimum Interior Ceiling Height:** **`4.5 m`** (standard interiors **`4.5–6.0 m`** — never real-world `2.4 m`, which traps 3P vertical camera tilt and double-jumps).
   - **Aerial Hero Flight Airspace:** Open outdoor lanes stay clear up to **`12.0–20.0 m`** capped by smooth invisible blocker volumes (never jagged roof collision spikes).
   - **Dual Collision Channels:** Smooth player-capsule `UBX_` walls (flush across baseboards and moldings so sprinting/wall-running heroes never snag!) paired with clean weapon-trace hulls for open railings and archways.
3. **Static Lightmapped Architecture vs. Destructible Cover:**
   - **Static Permanent Architecture:** Author clean non-overlapping **`UV1` (`UVMap_Lightmap`)** (`margin >= 3 px` at `256` lightmap) and bake crisp GI in Unity Progressive GPU Lightmapper (`Kalyeah_Env_TrimSheet_URP.shader` with `LIGHTMAP_ON` + `SHADOWS_SHADOWMASK`).
   - **Breakable / Destructible Cover (`_Breakable`):** **NEVER bake static `UV1` lightmaps** (`Contribute GI = OFF` — baked lightmaps leave floating black shadow ghosts the instant cover breaks!). Light breakables strictly via **Unity Light Probes + subtle contact AO in `VC.R`**.

---

## 3. Level Greybox Traversal Metrics Gym (Locked v4.0.0 Gameplay Contract)

Every new Kalyeah arena MUST pass a Greybox Metrics Gym validation BEFORE modular art dressing starts. All vertical and horizontal metrics are calibrated simultaneously across Kalyeah's three canonical archetypes: **`base_kid` (`1.50 m`)**, **`base_agile` (`1.75 m`)**, and **`base_heavy` (`2.02 m`)**.

| Metric Category | Parameter | Locked Kalyeah Metric | Design & Collision Rule |
| :--- | :--- | :---: | :--- |
| **Core Architecture** | Logical Grid / Floor-to-Floor | **`4.0 m` grid** (`2.0 m` half-grid) | Align all walls, pillars, stairs, and upper decks strictly to `4.0 m` increments. |
| **Core Architecture** | Min Corridor / Alley Width | **`4.0 m`** (`3.0 m` short flank min) | Prevents 3P over-the-shoulder camera spring-arm collapse during side-strafing. |
| **Core Architecture** | Min Interior Ceiling / Doorway | **`4.5 m`** (`4.5–6.0 m` std) · Door **`2.4 × 3.2 m`** | Clears `base_heavy` (`2.02 m`), jump arcs, and upward 3P camera pitch. |
| **Vertical Mobility** | Standing Base Jump Apex | **`1.35–1.50 m`** (clears `1.20 m` step) | Lets all archetypes hop onto low crates/cover (`<= 1.15 m`) cleanly without mantle stutter. |
| **Vertical Mobility** | Double-Jump / Mobility Boost | **`3.20–4.00 m`** apex | Reaches `4.0 m` second-floor ledges cleanly; place high-ground decks at `4.0 m` and `8.0 m`. |
| **Horizontal Mobility** | Sprint-Jump / Dash Gap | Sprint `3.5–4.5 m` · Dash **`6.0–8.0 m`** | Size rooftop gaps at `4.0 m` (universal jump) or `6.5–7.5 m` (mobility-hero flank shortcut). |
| **Wall Traversal** | Wall-Jump Alley & Run Wall | Alley **`3.0–5.0 m`** · Smooth panel `>= 4.0 m` | Player-capsule `UBX_` MUST be flush across trim/pillars so wall-runs never catch on edges. |
| **Mantle & Vault** | Auto-Vault / Ledge-Mantle Band | Vault `0.80–1.25 m` · Mantle **`1.30–2.80 m`** | Keep ledge tops flat (`>= 0.60 m` landing depth) with clean `UBX_` upper edges. |
| **Stairs & Ramps** | `stepOffset` & Max Walkable Slope | `stepOffset = 0.40 m` · `slopeLimit = 42°` | Modular stairs (`SM_Kit_Stair_4x2`) use a **`26.6°` smooth `UCX_` wedge ramp** (never stepped boxes!). |
| **Crouch & Slide** | Universal Crouch / Slide Vent | **`1.60 m`** clear height (`>= 1.80 m` wide) | Accommodates crouched `base_kid` (`1.10 m`), `base_agile` (`1.25 m`), and `base_heavy` (`1.45 m`) cleanly. |
| **Mixed-Height Cover** | Low Crouch Cover (`base_kid` vs. `heavy`) | **`1.15 m`** height (`0.60 m` depth) | Hides all 3 archetypes when crouched; exposes head/shoulders standing. **BAN `1.35–1.48 m` cover** (creates unfair kid-only head-glitches!). |
| **Mixed-Height Cover** | Full Standing Sightline Blocker | **`>= 2.25 m`** height | Completely conceals `base_heavy` (`2.02 m`) + hat/collar overhang without peek leaks. |
| **Sightline Bands** | CQC / Mid / Sniper Lanes | CQC **`0–12 m`** · Mid **`15–32 m`** · Sniper **`35–55 m`** | Hard cap longest combat sightline at **`<= 60 m`** so enemy heads stay clickable on 6-inch mobile displays. |
| **World Bounds** | Kill-Z & Aerial Flight Blocker | Kill-Z **`-12.0 m`** · Flight Ceiling **`12.0–20.0 m`** | Use smooth bevelled invisible sky-ceiling planes and sloped out-of-bounds push volumes on outer Ring-1 roofs. |

---

## 4. Modular Kit Engineering & Exact `128 px` Power-of-2 Master Trim Sheet

### 4.1 The 12-Piece Core Modular Arena Kit

Author every kit piece on a **`4.0 m` logical grid** (`0.25 m` standard wall thickness) with **origin strictly at bottom-left-front `(0, 0, 0)`** (or bottom-center for freestanding pillars/props):

| Piece ID | Footprint (`W × D × H`) | Pivot | Purpose & Collision Rule |
| :--- | :---: | :---: | :--- |
| `SM_Kit_Wall_4x4` | `4.0 × 0.25 × 4.0 m` | Bottom-Left-Front | Primary wall (`1`-seg FWN chamfer, single flush `UBX_` box) |
| `SM_Kit_Wall_2x4` | `2.0 × 0.25 × 4.0 m` | Bottom-Left-Front | Narrow filler / corner jog (`UBX_`) |
| `SM_Kit_Wall_Door_4x4` | `4.0 × 0.25 × 4.0 m` | Bottom-Left-Front | `2.4 × 3.2 m` oversized 3P doorway (**3-box `UBX_` L + R + Header — NEVER single convex hull!**) |
| `SM_Kit_Wall_Arch_4x4` | `4.0 × 0.25 × 4.0 m` | Bottom-Left-Front | Sightline arch / window lane (multi-box `UBX_` preserving open pass-through) |
| `SM_Kit_Pillar_4m` | `0.5 × 0.5 × 4.0 m` | Bottom-Center | **Seam-hider** placed on `4 m` joints (kills light leaks & tiling repetition) |
| `SM_Kit_Floor_4x4` | `4.0 × 4.0 × 0.25 m` | Bottom-Left-Front | Modular floor/balcony slab (subdivided `4×4` for vertex-color wear/puddle blend) |
| `SM_Kit_Stair_4x2` | `4.0 × 4.0 × 2.0 m` | Bottom-Left-Front | `26.6°` smooth **`UCX_` wedge ramp** collider (zero foot-step jitter!) |
| `SM_Kit_Trim_Cornice_4m` | `4.0 × 0.35 × 0.4 m` | Bottom-Left-Front | Horizontal roof/floor cap (`+0.01 m` outward offset — zero Z-fighting!) |
| `SM_Kit_Cover_Low_2m` | `2.0 × 0.60 × 1.15 m` | Bottom-Center | Mixed-height fair low cover (static or `_Breakable` prefab-swap) |
| `SM_Kit_Balcony_Rail_4m` | `4.0 × 0.15 × 1.10 m` | Bottom-Left-Front | Open-sightline railing (`Env_PlayerBlock` `UBX_` + shoot-through gap; ignored by `CameraCollision`) |
| `SM_Kit_RoofCap_4x4` | `4.0 × 4.0 × 0.4 m` | Bottom-Left-Front | High-ground landing deck (`Z = 4.0 m` / `8.0 m`) with clean aerial-readable silhouette |
| `SM_Kit_Decal_Card` | Floating quad `+0.008 m` | Center | Mobile TBDR mesh decal (`Kalyeah_Decal_Mesh_URP.shader`, zero DBuffer cost) |

### 4.2 Master `2048²` Trim Sheet — Exact `128 px` Power-of-2 V-Band Layout (Zero ASTC / Mip Bleed)

Previous non-power-of-2 V splits (`0.55 / 0.70 / 0.85`) landed on fractional pixels (`1126.4 / 1433.6 px`), causing horizontal ASTC block contamination and mip-level color bleeding across distant roofs and walls. **Kalyeah v4.0.0 locks all 4 Trim Sheet V-bands to exact `128 px` power-of-2 multiples** (`512 px/m` across `4 m` horizontal tile width), keeping every seam on exact integer pixels all the way down to **Mip 7 (`16 × 16 px`)**:

| Trim Band | Exact UV `V` Range | Height (`2048 px`) | `128 px` Units | Pixel Rows (`Y`) | Mip 7 Row (`16 px`) | Assigned Surface Content & Calm Rule |
| :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Band 1** | **`0.0000 – 0.5000`** | **`1024 px`** | `8 × 128` | `0 – 1024` | `0 – 8` | **Walls & Floors:** Optional `128 px` sub-split (`0.0000–0.1875` `384 px` Base Plinth + `0.1875–0.5000` `640 px` Calm Mid-Wall/Floor Area of Rest clamped `[45, 165]` sRGB). |
| **Band 2** | **`0.5000 – 0.6875`** | **`384 px`** | `3 × 128` | `1024 – 1408` | `8 – 11` | **Cornices & Bevels:** Roof moldings, window/door frame trims, and universal **45° Bevel Normal Strips** (soft concrete bevel + crisp metal bevel). |
| **Band 3** | **`0.6875 – 0.8750`** | **`384 px`** | `3 × 128` | `1408 – 1792` | `11 – 14` | **Metal, Rails & Pipes:** Structural steel channels, vent louvers, balcony railing profiles, spline cable/pipe wraps, and recessed bolts/rivets. |
| **Band 4** | **`0.8750 – 1.0000`** | **`256 px`** | `2 × 128` | `1792 – 2048` | `14 – 16` | **Stripes & Signage:** Painted Zone Callout accent stripes, hazard chevrons, directional lane arrows, and trim banners (`Z < 0.3 m` or `Z > 2.6 m`). |

> [!TIP]
> **ASTC `5×5` / `6×6` Safety Margin:** Keep UV island top/bottom edges inset by **`4 px` (`0.0020 V`)** inside each `128 px` band boundary when authoring Band 2–4 strips so non-power-of-2 ASTC `5×5` blocks never average pixels across adjacent materials at Mip 0–2!

### 4.3 Blender 5.2 Trim-Slab Baking, FWN & 45° Miter UV Workflow

1. **Seamless High-Poly Trim-Slab Baking:**
   - Sculpt/model all 4 bands across a `4.0 × 4.0 m` horizontal slab (`X: [-2, +2]`, `Y: [0, 4]` matching exact `V` bands: `0.0–2.0 m`, `2.0–2.75 m`, `2.75–3.50 m`, `3.50–4.0 m`).
   - Add an `Array` modifier (`Count = 3`, `Constant Offset X = 4.0 m`, shifted `-4.0 m`) so Cycles Ambient Occlusion and normal rays sample seamless left/right tiling with zero edge darkening.
   - Bake `2048²` OpenGL `+Y` Normal, AO, Pointiness, and Material-ID maps onto a flat `4 × 4 m` quad via [`scripts/kalyeah_bake_and_synth.py`](../scripts/kalyeah_bake_and_synth.py) (`--calm-env` enforcing `[45, 165]` sRGB and `<= 0.45` HSV saturation on Band 1!).
2. **Face-Weighted Normals (FWN) for Crisp Bevels Without Unique Bakes:**
   - Apply a **`1`-segment Bevel** (`0.015–0.030 m` width, `Profile = 0.5`) to structural architectural edges, mark interior hard edges where needed, and add a Blender 5.2 **`WeightedNormal`** modifier (`Weighting Mode = FACE_AREA`, `Keep Sharp = ON`, `Face Influence = ON`).
   - FWN tilts vertex normals squarely onto large planar wall faces so flat surfaces never show ugly shading pillows while beveled corners catch crisp *VALORANT* highlights at zero extra texture cost.
   - Preserve FWN onto `_LOD1`/`_LOD2` via `DATA_TRANSFER` (`CUSTOM_NORMAL` from `LOD0`) in [`scripts/kalyeah_env_qa_and_export.py`](../scripts/kalyeah_env_qa_and_export.py).
3. **45° Mitered UV Corners for Frames & Cornices:**
   - On rectangular doorways, window frames, and roof cornices, connect corner bevels with **45° diagonal miter edges**.
   - Unwrap each frame edge cleanly as a horizontal trapezoid inside **Band 2 (`V: 0.5000–0.6875`)** with its `45°` miter ends touching cleanly—turning 90° architectural profiles smoothly with zero texture shear or corner seam pops!
   - Use [`scripts/kalyeah_uv_td_pack.py`](../scripts/kalyeah_uv_td_pack.py) (`--mode trim`; force a band with `--trim-band band2_metal_rails_pipes` and the other `trim_sheet_v_bands_2048` ids) to snap modular faces automatically onto the `128 px` grid at locked `512 px/m` texel density.

---

## 5. Mobile Arena Ground, Stylized Foliage, TBDR Decals & Urban Splines

### 5.1 Mobile Arena Ground (Never Use Default Unity Terrain on Mobile!)

Default Unity `Terrain` evaluates 4–8 splat textures + normal blends over huge triangles, choking mobile TBDR bandwidth. Author playable ground as **subdivided `4 m` mesh tiles or sculpted low-poly terrain meshes** (`1–2 m` vertex spacing) baked via [`scripts/kalyeah_env_terrain_breakable.py`](../scripts/kalyeah_env_terrain_breakable.py) and shaded by `Kalyeah_Env_TriVertexBlend_URP.shader`:
- **`VC.R`:** Material B height-lerp blend (dirt / sand / calm painted turf creeping over concrete, sharpened via `_BaseMap.A` height).
- **`VC.G`:** Material C blend (cracked asphalt / cobblestone / tile).
- **`VC.B`:** **Wetness / Puddle Mask** (darkens albedo `0.65×`, lifts Smoothness to `0.90`, samples Box-Projected Reflection Probe at zero extra texture fetches).
- **`VC.A`:** Baked ground Contact AO (`0.70–1.00`).

### 5.2 Blender 5.2 Stylized Foliage & Grass Workflow (`kalyeah_foliage_prep.py`)

| Foliage Element | Construction & Budget Rule | Shading, Normals & Wind Contract |
| :--- | :--- | :--- |
| **Trees & Tropical Palms** | `1,500–4,500` tris `LOD0` (`1` Bark material + `1` `1024²` Cutout Leaf Atlas `ASTC 5×5`, `mipMapsPreserveCoverage = true`); **strictly `< 20%` dead transparent alpha** per leaf card! `LOD2` collapses to `8–16` tri cross-card impostor. | Transfer **Canopy Dome Custom Normals** from a smooth bounding dome (`DATA_TRANSFER` `CUSTOM_NORMAL`) via `kalyeah_foliage_prep.py` so clusters shade as bold painterly *VALORANT* volumes rather than flat razor-thin cards. |
| **Wind Vertex-Color Channels** | Baked directly on leaf cards and branches by `kalyeah_foliage_prep.py` (`Kalyeah_Foliage_WindCard_URP.shader`, `VFACE` flip + `multi_compile_instancing`). | `VC.R` = Per-branch phase offset (`0..1`, kills robotic sync) · `VC.G` = Tip flutter (`0` stem → `1` tip) · `VC.B` = Trunk/frond global bend · `VC.A` = Inner-canopy AO (`0.45–1.0`). |
| **Combat-Lane Turf vs. Perimeter Grass** | **Combat Lanes (`0–25 m` main fights):** ZERO alpha grass cards! Use calm vertex-blended painted turf (`65–135 sRGB`) so enemy feet ground cleanly with `0` overdraw.<br>**Non-Combat Planters / Borders:** Low GPU-instanced grass tufts (`8–16` tris/clump, `Cast Shadows = OFF`, culled at `<= 25 m`). | Never place waist-high foliage blades inside combat sightlines or across hero head height (`Z = 0.8–2.2 m`). |

### 5.3 Mobile TBDR Mesh Decals (Hard Ban on URP DBuffer Decals)

> [!CAUTION]
> **BAN URP DBuffer Decals on Mobile TBDR!** DBuffer Decals force an extra depth pre-pass and full-screen GBuffer Load/Store memory traffic (`3–6 ms` GPU hit on ARM Mali, Qualcomm Adreno, and Apple Silicon TBDR tiles).

Author all wall grime, leaks, floor cracks, bullet scorches, callout stencils, drain grates, and street posters as **floating quad mesh decals**:
- Offset cleanly **`+0.008 m`** above the host surface (strictly `> 0.002 m` Z-fight threshold).
- Pack into **1 shared `1024²` Arena Decal Atlas** (`ASTC 5×5`, single material across the entire arena).
- Shade with **`Kalyeah_Decal_Mesh_URP.shader`** (`Offset -1, -1`, `ZWrite Off`, `Cast Shadows = OFF`, `Blend SrcAlpha OneMinusSrcAlpha`, SRP-Batcher safe, zero `_CameraDepthTexture` reads).

### 5.4 Splines, Catenary Cables, Pipes & Urban Dressing (Blender 5.2 Geometry Nodes)

- **Overhead Power Lines & Catenary Cables:** Generate with a Blender 5.2 Geometry Nodes parabolic sag curve (`3–4` sided extruded profile, `5–7` lengthwise segments, `<= 40` tris/span), auto-mapped straight into **Trim Band 3 (`V: 0.6875–0.8750`)**. Bake **`VC.G` = `4 * t * (1 - t)`** (`0.0` pinned at wall anchors, `1.0` peak sway at mid-span) for subtle wind motion.
- **Zero-Collision Urban Dressing Law:** Overhead cables (`Z >= 4.5 m`), wall conduits, AC units, junction boxes, and rooftop vents map onto Trim Bands 2–4 and MUST carry **zero** player or camera collision (thin obstacles belong on `VisualOnly` or never block `CameraCollision`).

---

## 6. Blender 5.2 → Unity Mobile Destructible Cover Workflow

Do **not** use runtime Voronoi mesh slicing or heavy desktop chaos-physics solvers on mobile. Kalyeah uses a deterministic **Manifold Pre-Fracture + Prefab-Swap + Pooled Debris + `NavMeshObstacle` Carve** pipeline:

1. **Watertight Pre-Fracture in Blender 5.2 (`kalyeah_env_terrain_breakable.py`):**
   - Author the intact cover (`SM_Cover_Kiosk_Breakable`, `<= 800` tris) and run `kalyeah_env_terrain_breakable.py --mode breakable --target SM_Cover_Kiosk_Breakable --chunks 8` to generate **`6–12` watertight manifold chunks** (`SM_Cover_Kiosk_Chunk_01..08`, total fractured tris `<= 2.5×` intact budget).
   - Assign Material Slot `0` = exterior Master Trim Sheet and Material Slot `1` = fractured interior concrete/wood strip (mapped to Trim Band 1/3 — **zero extra textures!**).
2. **Lightmap Ban (Prevent Floating Shadow Ghosts):**
   - Set `Contribute GI = OFF` on every `_Breakable` intact mesh and chunk; strip `UV1` lightmap generation in `KalyeahAssetPostprocessor.cs`. Light strictly via **Unity Light Probes** + vertex-color base contact AO (`VC.R`).
3. **Health State & Prefab Swap:**
   - **Intact (`100%–51% HP`):** Single static-looking mesh (`PF_Cover_Intact`), `1` `BoxCollider` (`Env_Breakable`), `1` draw call.
   - **Damaged (`50%–1% HP`):** Activate pre-parented crack mesh decal (`Kalyeah_Decal_Mesh_URP`) or darkened tint tell so players read remaining cover HP in `< 100 ms`.
   - **Destroyed (`0% HP`):** Disable intact renderer/collider, spawn `1` burst dust/splinter VFX, and activate `6–12` pre-pooled debris chunks at exact matching world transform.
4. **Pooled Rigidbody Debris (`0` GC Allocation):**
   - Pre-allocate a scene pool of **`12–24` fractured chunks** (`Layer = Debris` — collides **ONLY** with `Env_Static`; ignores Players, Projectiles, and `CameraCollision`).
   - Apply deterministic radial outward impulse (`3–6 m/s`), let physics run for **`1.5–2.0 s`**, then set `isKinematic = true`, scale-sink cleanly into the floor over `0.4 s`, and return chunks to the pool.
5. **Dynamic AI Pathing (`NavMeshObstacle`):**
   - Place a **`NavMeshObstacle`** component (`Shape = Box`, **`Carving = true`**, `Move Threshold = 0.2 m`, `Time To Stationary = 0.25 s`) on `PF_Cover_Intact`. When the cover shatters and disables, Unity automatically un-carves the walkable lane so bots, drones, and pathing pets immediately route through the opening!

---

## 7. Building Distant Vistas & Skylines (`<= 16` Combined Draw Calls)

Drive [`scripts/kalyeah_vista_builder.py`](../scripts/kalyeah_vista_builder.py) from a declarative JSON recipe ([`examples/arena_vista_recipe_example.json`](../examples/arena_vista_recipe_example.json)):

1. **Ring-2 Mid-Ground Silhouette Shells (`80–300 m`, `6–12` Draw Calls):**
   - Clean extruded city blocks, cliffs, bridges, towers, and cranes (`100–600` tris/block) with **bottom & unseen rear faces deleted** and spacing checks guaranteeing zero intersecting boxes.
   - Separate roof vs. facade UV islands mapped to **1 shared `1024²` Vista Facade Atlas** (`ASTC 6×6`, emissive window bands packed in Alpha).
   - Bake **Vertex Color Fog Weights**: `VC.R` = height (`0..1` vertical atmospheric clearing), `VC.G` = normalized radial distance (`0..1` horizon haze blend).
2. **Ring-3 Distant Horizon Ridges & Skyline Strips (`300 m–2 km`, `2–4` Draw Calls):**
   - `2–3` concentric layered silhouette ribbons (e.g., near ridge `350 m`, mid mountain/skyline `750 m`, far peaks `1,400 m`) with **distinct normalized `haze_weight` (`0.55` inner → `0.85` outer)** so flying and jumping *Marvel Rivals* heroes perceive crisp depth parallax.
   - Shade with **`Kalyeah_Vista_UnlitFog_URP.shader`**, locked directly to Unity's global Skybox Horizon Color so zero hard horizon seam is ever visible.
   - **Hard Vista Laws:** `Cast Shadows = OFF`, `Receive Shadows = OFF`, `Contribute GI = OFF`, `Colliders = NONE`, `isReadable = FALSE`.

---

## 8. Arena Visual Truth QA Harness (Mandatory Pre-Ship Map Audit)

Before marking any playable arena ready for Unity integration or lighting lock, capture the **4-Point Arena Visual Truth Suite**:

| QA Check | Camera Setup & Reference | Quantitative Pass Gate |
| :--- | :--- | :--- |
| **1. Grayscale Readability (`15 m` & `40 m`)** | Place Golden Benchmark Hero (`base_agile`, `[38, 235]` sRGB) at CQC (`15 m`) and Long-Lane (`40 m`) sightlines; render Rec.709 grayscale + HSV saturation heat map. | Ring-1 backdrop strictly inside **`[45, 165]` sRGB** (`HSV sat <= 0.45`); hero silhouette maintains **`>= 20%`** luminance delta against every eye-line wall (`Z = 0.8–2.2 m`). |
| **2. `420 px` Phone Anti-Shimmer Audit** | Downscale `15 m` & `30 m` combat-lane renders (+ 1 s horizontal strafe clip) to **`420 px` height** with 2 px blur. | Zero moiré shimmering on trim bevels, floor tiles, railings, or foliage; Zone Callout accents identify A/Mid/B in `< 1 s`. |
| **3. `15 m` Aerial Roof & Vista Seam Sweep** | Elevate camera to **`Z = 15.0 m`** (flying hero apex) and sweep 360° across Ring 1 → Ring 2 → Ring 3 → Skybox. | Zero missing roof caps or open back-faces on Ring 1/2; zero horizon cutoff seam between Ring-3 `Kalyeah_Vista_UnlitFog_URP` and Skybox; Ring 2+3 draw calls **`<= 16`**. |
| **4. Traversal & Collision Audit** | Inspect `UBX_`/`UCX_` overlays in Blender & Unity (`NavMesh` baked). | Zero doorways/arches sealed shut; stairs use smooth `26.6°` `UCX_` wedges; `min_ceiling >= 4.5 m`; zero `_Breakable` objects marked `Contribute GI = ON`. |

---

## 9. Automated Blender 5.2.2 LTS Execution Commands

```powershell
$B = "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"

# 1. Snap modular kit faces onto exact 128 px power-of-2 Trim-Sheet V-bands (512 px/m):
& $B -b arena_kit.blend --factory-startup --python-exit-code 1 `
  -P ".agents\skills\kalyeah-3d-pipeline\scripts\kalyeah_uv_td_pack.py" -- `
  --object SM_Kit_Wall_4m --mode trim --px-per-m 512 --save ./work/arena_kit_uv.blend

# 2. Validate 4m grid, FWN, Z-fighting, UV1, UBX/UCX, static LOD0-2 & export Unity FBX:
& $B -b ./work/arena_kit_uv.blend --factory-startup --python-exit-code 1 `
  -P ".agents\skills\kalyeah-3d-pipeline\scripts\kalyeah_env_qa_and_export.py" -- `
  --grid 4.0 --gen-collision convex --gen-lods --out-dir ./export/env

# 3. Prep stylized foliage (canopy dome custom normals, wind VC, <20% dead alpha QA):
& $B -b foliage_palms.blend --factory-startup --python-exit-code 1 `
  -P ".agents\skills\kalyeah-3d-pipeline\scripts\kalyeah_foliage_prep.py" -- `
  --canopy SM_Palm_Canopy --trunk SM_Palm_Trunk --alpha-image ./T_LeafCard_BaseMap.png `
  --save ./work/foliage_prepped.blend --out-json ./qa/foliage_qa.json

# 4. Bake ground tri-vertex puddles & manifold pre-fractured _Breakable debris chunks:
& $B -b arena_cover.blend --factory-startup --python-exit-code 1 `
  -P ".agents\skills\kalyeah-3d-pipeline\scripts\kalyeah_env_terrain_breakable.py" -- `
  --mode breakable --target SM_Cover_Crate_Breakable --chunks 8 --seed 42 `
  --save ./export/env/breakables/crate_breakable.blend --out-json ./export/env/breakables/crate_manifest.json

# 5. Generate Ring-2 Mid-Ground (6-12 DC) + Ring-3 Parallax Vista (2-4 DC; <=16 total):
& $B -b --factory-startup --python-exit-code 1 `
  -P ".agents\skills\kalyeah-3d-pipeline\scripts\kalyeah_vista_builder.py" -- `
  --recipe ".agents\skills\kalyeah-3d-pipeline\examples\arena_vista_recipe_example.json" `
  --out-fbx ./export/env/SM_Arena_Vista.fbx --save ./export/env/arena_vista.blend
```
