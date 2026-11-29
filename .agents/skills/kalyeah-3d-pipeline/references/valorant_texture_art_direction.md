# VALORANT Texture Art Direction & 17-Material Calibration Atlas (Kalyeah Unity URP Mobile)

> **Purpose:** The definitive artistic and technical texture-authoring specification for **Kalyeah**—ensuring every hero, weapon, prop, ground slab, tree, and skyline looks **unmistakably Riot *VALORANT*** (graphic, razor-readable, painterly-yet-tactical) instead of generic muddy photoreal or shiny plastic mobile PBR.
>
> Machine-readable presets for all 17 material categories (20 calibrated presets) live in [`resources/kalyeah_spec.json`](../resources/kalyeah_spec.json) (`valorant_material_presets`) and are consumed automatically by [`scripts/kalyeah_bake_and_synth.py`](../scripts/kalyeah_bake_and_synth.py).

---

## 1. The 7 Core Laws of *VALORANT* Texture Art Direction

1. **The "Areas of Rest" & Anti-Photo-Noise Law (60%–70% Calm Planes):**
   - **BAN high-frequency photoreal surface noise** (fabric linen micro-weaves, skin pores, bumpy cowhide leather grain, Substance grunge splatter, noisy asphalt grit). At 6-inch mobile screen density, micro-noise aliases into shimmering static and destroys silhouette clarity in 6v6 *Marvel Rivals* fights.
   - Keep **60%–70%** of every surface as clean, broad, directional **chisel/gouache painterly planes**, concentrating sharp graphic detail strictly on structural seams, collars, weapon receivers, faces, and primary silhouettes.
2. **Per-Material Hue-Shifted Shadows (NEVER Shade Toward Grey or Pure Black!):**
   - Shading straight down in luminance produces dead, muddy CG plastic. Every material shifts **hue** as it enters shadow or ambient occlusion crevices (e.g., white cotton shifts **cool slate-lavender**, skin shifts **warm coral-red** mimicking SSS, red cloth shifts **deep plum-crimson**, foliage shifts **cool teal-emerald**).
3. **60-30-10 Graphic Color & `>= 15–25%` Grayscale Value Separation:**
   - **60%** calm low-saturation neutral base (`0.05–0.25` HSV sat) · **30%** structural secondary (`0.30–0.55`) · **10%** high-chroma focal accent (`0.65–0.90`, reserved strictly for head/collar/hands/weapon/ability tells).
   - Adjacent material layers (hair vs. face vs. mask vs. shirt vs. cape) MUST maintain **`>= 15%–25%` luminance separation in pure grayscale** so every hero reads cleanly in `< 50 ms` on a phone screen.
4. **Dual Baked Light Anchors (`World-Z` Vertical + `WorldNormal.z` Top-Down Hemisphere):**
   - **Riot Vertical Gradient (`World-Z`):** Dark grounded footwear/lower legs (`0.78×`) → clean mid-body (`1.00×`) → bright focal chest/shoulders/head (`1.08×`).
   - **Top-Down Sky Bias (`WorldNormal.z`):** Gently lifts upward-facing planes (`+6%` when `N.z → +1`) and grounds downward-facing undersides (`-8%` when `N.z → -1`), giving brow ridges, clavicles, shoulder pads, and architectural ledges sculpted readability even under lightweight mobile lighting.
5. **Broad Graphic Smoothness Blocking (Zero Spotted Grunge in `_MAESMap.G`):**
   - Keep Unity `_MAESMap.G` (`Smoothness = 1.0 - Roughness`, Linear `sRGB = OFF`) clean, intentional, and blocky per material—using smooth gradients only for subtle anatomical highlights (nose tip, lower lip, brow ridge) or deliberate wet puddles (`VC.B`).
6. **Crisp 4–6 px Stylized Bevel Highlights & Tight Contact Lines:**
   - Hard edges and structural folds receive a **clean `4–6 px` lighter warm/cool edge highlight** (driven by baked Pointiness/Curvature) paired with tight, dark, hue-shifted contact lines inside grooves—never blurry rust washes or fuzzy black AO halos.
7. **Strict Hero vs. Environment Luminance Separation (Gameplay Clarity Wall):**
   - **Playable Ring-1 Arena Walls & Floors:** Clamped strictly inside **`[45, 165]` sRGB** (`HSV sat <= 0.45`).
   - **Playable Heroes & Weapons:** Expanded dynamic range **`[38, 235]` sRGB** with high-contrast focal accents (`180–235`) + View-Space Fresnel Rim so characters NEVER camouflage into arena backgrounds!

---

## 2. Character Feature Painting Rules (Faces, Eyes & Hair)

| Feature | Exact *VALORANT* Painting & Shading Rules | Fatal Anti-Pattern to Avoid |
| :--- | :--- | :--- |
| **Stylized Skin** | Broad Asaro planes on cheekbones, jaw, and nose bridge; **warm coral/peach-red shadow shift** under brow, nose, eyelids, chin, ears, and knuckles (painted SSS); subtle cool-ivory lift on forehead/cheek highlight; base `Smoothness = 0.36` gently lifted to `0.48` on nose tip, lower lip & brow ridge. | Photoreal skin pores, muddy grey-brown nose shadows, shiny oily `0.70+` plastic skin, or un-delighted Meshy dark eye sockets. |
| **Real-Time Eyes** | Never paint flat `#FFFFFF` sclera—keep sclera `200–225 sRGB` with a soft cool-blue/violet **upper-eyelid cast shadow gradient** across the top 25%; crisp dark limbal ring around iris; **dark top iris → bright glowing lower-iris bounce crescent**; crisp stylized white specular catchlight; cornea `Smoothness = 0.94`. | Radioactive flat `#FFFFFF` eyeballs, lifeless single-color iris circles, or blurry low-res UV eyes. |
| **Stylized Hair** | Vertically rectified ribbon UVs; **root-to-tip gradient** (`0.75×` darker roots → `1.00×` mid → `1.12×` crisp lifted tips); **2–3 broad graphic clump splits per ribbon**; deep indigo/plum shadow tint; `Smoothness = 0.40–0.46`; `DataTransfer` spherical dome custom normals (`60–75%`). | Noisy 1 px photoreal hair strands that shimmer on mobile MSAA or faceted un-smoothed hair triangles. |

---

## 3. Complete 17-Material *VALORANT* Calibration Atlas (Basic & Hero Surfaces)

Every preset below uses **Unity URP `_MAESMap` (`R=AO`, `G=Smoothness = 1.0 - Roughness`, `B=Metallic`, `A=Emissive`)** with **OpenGL `+Y` Normals**:

| # | Material | Albedo sRGB Range | Shadow / AO Hue Shift (RGB Mult) | `_MAESMap.G` Smoothness | `_MAESMap.B` Metallic | Graphic Texture & Normal Craft Rules |
| :---: | :--- | :---: | :--- | :---: | :---: | :--- |
| **1** | **Stylized Skin** | `110–228` | Warm coral-red `(0.48, 0.20, 0.16)` | `0.34–0.40` *(nose/lip `0.48`)* | `0.0` | Broad Asaro planes, soft painted blush/SSS in crevices, zero skin-pore noise. |
| **2** | **Stylized Hair** | `38–215` | Deep indigo-plum `(0.20, 0.18, 0.34)` | `0.38–0.46` | `0.0` | Root `0.75×` → Tip `1.12×`, 2–3 broad graphic strand splits, dome custom normals. |
| **3** | **Eye Cornea / Iris** | `200–225` sclera | Cool slate-violet `(0.42, 0.44, 0.62)` | **`0.92–0.96`** | `0.0` | Upper-lid sclera shadow, dark limbal ring, glowing lower-iris crescent. |
| **4** | **White / Light Cloth** *(Cotton, Sando)* | `175–232` | **Cool slate-blue `(0.46, 0.52, 0.68)`** | `0.10–0.18` | `0.0` | Bold sculptural fold planes; **ZERO linen micro-weave**; never shade white toward dirty grey! |
| **5** | **Dark / Colored Cloth** *(Shorts, Capes)* | `42–195` | Dark: petrol-navy `(0.16, 0.22, 0.32)`<br>Red: plum-crimson `(0.36, 0.10, 0.18)` | `0.12–0.20` | `0.0` | Crisp geometric fold bevels, clean graphic stripes/emblems, calm 65% rest areas. |
| **6** | **Leather & Tactical Straps** | `48–155` | Warm aubergine `(0.28, 0.14, 0.18)` | `0.28–0.42` | `0.0` | Smooth satin sheen, clean lighter bevel edges + crisp stitch indentations (zero cowhide pore noise!). |
| **7** | **Cardboard / Paper / Dry Plaster** | `120–215` | Warm ochre-umber `(0.42, 0.26, 0.18)` | **`0.06–0.14`** | `0.0` | Ultra-matte flat graphic planes, warm lighter `4–6 px` cut edges, subtle corrugated flute on rim ONLY. |
| **8** | **Rubber / EVA Foam / Tires** | `42–190` *(tires `42–65`)* | Cool charcoal-blue `(0.20, 0.24, 0.32)` | `0.22–0.28` (EVA)<br>`0.40–0.50` (smooth rubber) | `0.0` | Never pure `#000` black! Crisp chamfered tread blocks; clear specular contrast vs. matte cloth. |
| **9** | **Plastic / Polymer / Shells** | `48–225` | Cool neutral-slate `(0.28, 0.32, 0.40)` | `0.42–0.52` (tactical matte)<br>`0.58–0.68` (gloss shell) | `0.0` | Clean smooth specular rolloff, crisp lighter `4–6 px` bevel highlight, clean geometric mold seams. |
| **10** | **Bare Metal** *(Steel, Brass, Gold)* | **`115–232`** *(never `<90`!)* | Steel: cool blue `(0.26, 0.34, 0.48)`<br>Gold/Brass: rich amber `(0.48, 0.26, 0.10)` | **`0.68–0.86`** | **`1.0`** *(strict!)* | Broad directional brushed-plane streaks, crisp bright beveled rims, high reflection contrast. |
| **11** | **Painted Metal** *(Crates, Jeepneys, Guns)* | `55–220` | Shift hue +15° cooler in shadow | `0.50–0.68` (paint)<br>`0.78–0.84` (chipped rim) | **`0.0`** (paint)<br>**`1.0`** (chips) | **Strict binary metal mask** (`0` paint / `1` clean graphic corner chips — NEVER muddy `0.5` metallic!). |
| **12** | **Stylized Wood** *(Planks, Stocks, Crates)* | `68–170` | Warm burnt-sienna `(0.34, 0.18, 0.12)` | `0.16–0.30` (raw)<br>`0.42–0.54` (varnished) | `0.0` | **3–5 broad flowing graphic grain bands per plank** + crisp beveled plank gaps + dark nail dots; ban noisy photo grain! |
| **13** | **Concrete & Asphalt** *(Ring-1 Calm!)* | **`52–158`** *(calm wall!)* | Cool violet-grey `(0.30, 0.32, 0.40)` | `0.08–0.22` (dry)<br>**`0.88–0.92`** (`VC.B` puddle) | `0.0` | Broad quiet trowel/slab tonal zones, subtle `0.80×` ground damp skirt, crisp corner cracks only—zero gritty TV static! |
| **14** | **Stone / Brick / Cobblestone** | **`58–162`** *(calm env!)* | Cool indigo-slate `(0.26, 0.28, 0.38)` | `0.12–0.28` | `0.0` | Clustered chamfered stone blocks using `3–4` calm stepped tonal values; recessed dark mortar lines. |
| **15** | **Grass & Tropical Foliage** | Turf: `65–135`<br>Leaves: `70–175` | **Cool teal-emerald `(0.14, 0.34, 0.30)`** | `0.16–0.30` | `0.0` | Warm yellow-green sun tips → cool teal base; bold graphic midrib + 3–4 broad vein planes; `<20%` dead alpha on cards; calm ground turf so heroes pop! |
| **16** | **Stylized Water** *(Puddles, Bay, Pools)* | Shallow: `(45,165,175)`<br>Deep: `(22,72,118)` | Deep Prussian blue `(0.10, 0.24, 0.42)` | **`0.90–0.96`** | `0.0` | Depth-ramp turquoise → cerulean, **crisp stylized white shore-foam band**, low-frequency dual scrolling normal ripples (`0.15–0.25` intensity), Skybox Cubemap Fresnel reflection (no expensive mobile planar reflection!). |
| **17** | **Glass, Visors & Energy Glow** | Visor: `40–95`<br>Energy: high-chroma | Deep saturated tint | **`0.92–0.98`** | `0.0` *(or `0.15` visor)* | Crisp graphic diagonal reflection highlight; energy/emissives in `_MAESMap.A` shift toward pale white-hot core so mobile bloom stays sharp. |

---

## 4. Quick Anti-Pattern Checklist (Instant *VALORANT* Fail Triggers)

- `[ ]` **NO Photoreal Noise:** If zooming out to `420 px` phone height makes concrete, fabric, wood, or grass shimmer or turn speckled → apply stronger edge-preserving painterly plane filtering!
- `[ ]` **NO Black/Grey AO:** Never multiply raw greyscale AO onto skin, white shirts, or foliage — always tint cavity AO toward the material's hue-shifted shadow color!
- `[ ]` **NO Blurry Metallic Gradients:** `_MAESMap.B` must stay strictly `0.0` or `1.0` (only `1 px` anti-aliased edge on paint chips).
- `[ ]` **NO Loud Environment Walls:** If a Ring-1 background wall exceeds `165 sRGB` luminance or `0.45` saturation at hero eye level (`Z = 0.8–2.2 m`), pull it back immediately so heroes own the visual hierarchy!
- `[ ]` **NO Flat `#FFFFFF` Eyes or `#000000` Tires/Hair:** Respect the `[38, 235]` sRGB hero floor/ceiling so lighting and Fresnel rims always have headroom.
