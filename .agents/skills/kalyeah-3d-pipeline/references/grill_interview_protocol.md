# Phase 0 — Mandatory Principal Tech-Art Grill Protocol (v4.0.0 — Banks A–D, 10–20 Precision Questions)

> **Iron Law of 100% Accuracy:** **NEVER** use image-to-3D generation (Kalyeah models every asset by hand from its templates). **NEVER** write Blender modeling scripts or push a single vertex after receiving a reference image until **Phase 0** (`<asset>_contract.json` validated against [`resources/schemas/asset_contract.schema.json`](../resources/schemas/asset_contract.schema.json)) AND **Gate 1.5** (approved 4-view neutral `35°` A-pose orthographic turnaround in [`concept_to_3d_accuracy_bridge.md`](./concept_to_3d_accuracy_bridge.md)) are complete!
>
> A 2D reference image hides 50% of the 3D asset (the unseen 3P back, depth thickness, interior layers under masks/clothes, hitbox overhang fairness, deformation extremes, skin-swap cut-seams, audio surface tags, CVD team conflicts, and mobile LOD compromises). Guessing those silently causes **10×–100× double work**.

---

## How to Run Phase 0 Properly (3 Strict Steps)

### Step 0.1 — Visual Reference Forensics FIRST (Zero Dumb Questions)
Open every attached reference image with your file-read tool BEFORE asking anything. Output a crisp **5-line Reference Pre-Audit** stating:
1. **What IS clearly visible** (primary silhouette, outfit/module layers, color palette, visible props/weapons, facial/material cues).
2. **What is AMBIGUOUS or HIDDEN** (unseen 3P back/side/underside, fused-gear overlap traps, right-shoulder aim-lane blockers, hitbox overhang risks, CVD team-palette clashes, uncertain rigid-vs-soft finishes).

**ANTI-BASIC-QUESTION RULE:**
- **NEVER** ask questions the image already answers (e.g., *"What color is the shirt?"*, *"Is this for Unity?"*, *"Should it have clean UVs?"*).
- **EVERY question MUST directly control a concrete geometry, topology, UV, `_MAESMap`, bone, hitbox, physics, shader, audio, or export field in `asset_contract.schema.json`** — and MUST include a concise **`(Recommended)` Kalyeah v4.0.0 default** so the user can reply fast (e.g., *"All defaults except #3, #7, #14"*).
- **Question Count:** Ask **10–20 surgical questions** (`14–20` for Bank A Heroes, `10–14` for Bank B Weapons/Props, `12–16` for Bank C Arenas/Vistas, `10–14` for Bank D Non-Humanoid Constructs).

---

## Question Bank A — Hero / Animated Character Grill (Pick 14–20 Surgical Questions)

### Domain 1: Archetype Scale, Hitbox Fairness & Unseen 3P Geometry
1. **Canonical Archetype & Grounding (`Z = 0.000 m`):** Lock archetype template — **`base_kid`** (`1.50 m`, `1.45–1.55 m`, `5.5–6.0` heads, `kalyeah_base_kid.blend`), **`base_agile`** (`1.75 m`, `1.72–1.78 m`, `7.0–7.5` heads, `kalyeah_base_agile.blend`), or **`base_heavy`** (`2.02 m`, `1.95–2.10 m`, `7.5–8.0` heads, `kalyeah_base_heavy.blend`) — plus footwear sole thickness.
2. **Hitbox / Hurtbox & Overhang Fairness Limit:** Confirm standard `CharacterController` & Crit/Body capsule bounds (body hurtbox `base_kid` `R=0.28 m`, `base_agile` `R=0.32 m`, `base_heavy` `R=0.44 m`; source of truth: `kalyeah_spec.json` `archetypes.*.body_hurtbox_capsule`) and strict max silhouette overhang for hats, collars, pauldrons, or capes (`<= 12%` torso width / `<= 0.12 m` above crown) so non-hittable cosmetics never mislead enemy aim!
3. **Unseen Back & Underside Design (*Marvel Rivals* 95% Camera):** Specify unseen rear details visible at `2.45 m`: back-hair parting/layering, collar/hood closures, cape/coat hem curve, back weapon holster, and inner garment lining.
4. **Right-Shoulder Aim-Lane Clearance:** `[Flag any collar/cape/pauldron/hair crossing X = +0.18..+0.35 m, Z = 74–94% H]`. Taper/flatten the right side (`<= 5%` reticle intrusion), shift bulk asymmetrically to the left shoulder, or preserve full bulk with a documented 3P camera offset?
5. **2D Perspective Quirks vs. 3D Canonical Form & Top 3 Likeness Anchors:** Separate intentional hero DNA from 2D foreshortening artifacts (for Gate 1.5 de-distortion), and lock the **3 non-negotiable likeness anchors** that must hit `100%` fidelity (e.g., brow slant, silhouette collar, signature emblem).

### Domain 2: Modularity, Bare-Body Strip & Skin-Swap Cut-Seam Rings
6. **Permanent Skin-Swap Cut-Seam Rings & Chroma Strategy:** Which components snap onto locked modular cut-seam rings (**Neck, Wrist, Waist, Ankle** — exact vertex count, shared seam weights, locked boundary split normals) for future skins vs. welding permanently into `SK_Hero_Body`? Will recolors use **RGBA Zone-Mask Chroma Tint** (`10 KB` material instance) or dedicated texture sets?
7. **Under-Gear Anatomy (Strip & Seal vs. Removable Gear):** Under `[mask / helmet / goggles / coat / boots / sandals]`, will that gear ever toggle off or lift in skins/animations (requiring clean sculpted face/ears/toes underneath), OR can occluded faces be **Strip & Seal** deleted cleanly with 1–2 tucked rim loops?
8. **Bare-Body-First Source Strategy:** Confirm wrapping the canonical bare-body template (`assets/templates/kalyeah_base_{kid,agile,heavy}.blend`) first and authoring `[mask/cape/hair/footwear]` cleanly as separate quad meshes so zero gear fuses into skin.

### Domain 3: Stylized Dialect, Hair, Facial Visemes & Lobby Close-Up Tier
9. **VALORANT Sculpting Dialect & Hair Construction:** Where on the planar sharpness spectrum does the hero sit (sharp *VALORANT* Asaro bevels vs. softer curves)? Confirm hair method: layered beveled planar ribbons with **spherical dome custom normals (`60–75%`)** + vertically rectified UVs (Recommended) vs. tight cutout cards (`< 20%` dead alpha).
10. **Facial Rig, Visemes & Eye Architecture (Lobby vs. Gameplay 2-Material Cap):** Confirm **`16` L/R asymmetric + lip-sync viseme BlendShapes** exclusively on `SK_Hero_Body` with **eyeball-pivot eyelid bones OR progressive `Blink_Half → Blink_Full`** (banning linear cornea-clipping blinks!). Confirm **opaque single-mesh stylized eye UV/shader** inside the `<= 2` gameplay material cap vs. dedicated **`Hero_<ID>_Lobby`** (`2K ASTC 4×4`) dual-shell glossy cornea close-up tier.

### Domain 4: Acrobatic ROM, Cloth Envelopes, Rigid Attachments & Ragdoll
11. **Signature Acrobatic Extreme Poses (`240f` ROM Stress Test):** Beyond standard `175°` overhead swing, `125°` squat, and `180°` forearm twist, name hero-specific extremes (wall-climb, spinning kick, wings, dive C-curve, two-handed weapon grip) to bake into `kalyeah_rom_channelbags.py`.
12. **`Magica Cloth 2` Collider Envelopes, Crouch Clearance & Ragdoll Policy:** Specify which parts receive live `Magica Cloth 2` chains (**strictly `<= 12` dynamic bones LOD0, `<= 6` LOD1, `0` LOD2**, `0.0%` thigh bleed), confirm collider capsule rig (parent bones + inner-thigh saddle bridge + arm-swing & crouch floor clearance + `timeScale=0` hitstop cloth-freeze hook), and confirm standard `8–11` capsule death ragdoll (`Magica` disabled & frozen after `2.0 s`).
13. **Strict Rigid Single-Bone Attachments (Anti-Rubber Law):** List every hard part (`mask`, `buckles`, `armor plates`, `eyeballs`, `glasses`, `holsters`) weighted strictly `1.0` to a single bone so it never bends like rubber.

### Domain 5: `_MAESMap`, Ability Sockets, Combat Shaders, CVD & Audio Tags
14. **Zone-by-Zone `_MAESMap` Surface Finishes (`Smoothness = 1 - Roughness` & Metallic):** Lock exact finishes aligned with `kalyeah_spec.json`: skin `0.34–0.40` *(nose/lip `0.48`)*, matte cloth/cardboard `0.09–0.18`, stylized hair `0.38–0.46`, EVA/rubber `0.22–0.48`, leather `0.28–0.42`, plastic `0.42–0.68`, bare metal `0.68–0.86` (`Metallic=1.0`), painted metal `0.50–0.68` (`Metallic=0.0`), eye cornea `0.92–0.96`.
15. **Asymmetry vs. `+1.0 U` Bilateral Mirror Stacking:** List asymmetric badges, stripes, or scars that stay unique vs. symmetric limbs/gloves/footwear stacked at `+1.0 U` to fund Face (`1.5–1.85×` TD) and Back-Hair/Shoulders (`1.2–1.6×` TD).
16. **Team-ID & Colorblind (CVD) Palette Conflict Check:** Flag any primary red/orange/blue/green outfit colors that could clash with Enemy/Ally outlines or Fresnel rims under **Deuteranopia, Protanopia, or Tritanopia** (`colorblind_team_palettes`). Confirm luminance separation (`>= 15–25%` grayscale) and outline anchor trim.
17. **Hero Ability Sockets & Combat Shader States:** Confirm the 7 hero VFX sockets (`socket_hand_R/L`, `socket_chest`, `socket_head`, `socket_back`, `socket_feet` — note `socket_weapon_muzzle` lives on the Weapon!), `_MAESMap.A` ult-glow mask zones, melee smear arcs (`40–80` tris), and required combat state swaps (**Cloak `ZWrite On` depth pre-pass**, **Death Dissolve swap** keeping `clip()` out of living hero shader, **Overshield/Status overlay**, **Hit-Flash**).
18. **Audio / Footstep / Impact Surface Physics Tags:** Confirm hero footwear/body foley class (e.g., sneakers/sandals vs. heavy metal boots) and armored vs. unarmored hit-impact audio tags (`Surf_Metal` / `Surf_Cardboard` / `Surf_Flesh`) for armor plates/shields.
19. **Budget Sub-Tier, Bone Floor & ASTC Lifecycle:** Lock `LOD0` tris (`14k–18k` `base_kid` vs. `18k–24k` `base_agile`/`heavy`, `<= 2` SMRs/materials), deform bones (`55–75` LOD0, `<= 55` LOD1, `<= 32` LOD2 with `<= 2` weights), Gameplay Flagship (`ASTC 4×4` N / `5×5` Base+_MAES; SD `1K 6×6` on 4 GB) vs. Lobby (`2K ASTC 4×4`, released on match load).

---

## Question Bank B — 3P Weapons & Hero Props Grill (Pick 10–14 Questions)

1. **Camera Role & Poly/Texture Tier:** Pure 3P hero weapon (`3.5k–8k` tris, `1K` or packed in `M_Hero_GearHair`), hero prop (`800–3.5k`), throwable/deployable gadget (`800–2.5k`, `512²` atlas), OR dual 1P-inspect/scoped hero weapon (`10k–20k`, rear-weighted `2K`)?
2. **Exact Metric Length, Ergonomics & Weapon Skeleton Contract:** Total length (`m`), grip cross-section (`32–38 mm`), and exact **`weapon_skeleton_contract`** placements: `wpn_root`, `socket_muzzle` *(lives on Weapon!)*, `socket_grip_L` *(Two-Bone Off-Hand IK target)*, `socket_shell_eject`, `socket_holster`, and `socket_ads_eye`.
3. **3P Camera Parallax & Aim Clearance:** Does the weapon have wide scopes, blades, or shields that intrude on the `2.45 m` over-the-shoulder aim lane or require `>= 3.0 m` camera-to-muzzle convergence protection?
4. **Animated Mechanical Sub-Parts:** List every moving part requiring an independent single-axis pivot (`wpn_slide`, `wpn_mag`, `wpn_trigger`, `wpn_core`, folding stock, spinning drum) and watertight interior AO isolation.
5. **Reload & Inspect Interior Clearance:** Does reload open a chamber, breech, cylinder, or battery bay needing clean internal modeling and top-cartridge geometry?
6. **Modular Attachments & Skin-Swap Rails:** Will optics, suppressors, charms, or mythic variants snap onto standardized `40 mm` rail sockets?
7. **Horizontal-`U` Camo / Chroma UV Orientation:** Which receiver/barrel shells must align strictly horizontally along `U` (`kalyeah_uv_td_pack.py`) so procedural camos and energy sweeps scroll cleanly without diagonal seams?
8. **Surface Finishes (`_MAESMap`) & Storytelling Wear:** Confirm FWN 1-seg bevels, bare metal (`0.68–0.86`, `Metallic=1.0`) vs. painted metal (`0.50–0.68`, `Metallic=0.0`) vs. polymer (`0.42–0.52`), and factory-clean vs. chipped edge wear.
9. **Team-ID, Emissive Feedback & CVD Palette Conflict:** Which ammo gauges, coils, or energy blades map into `_MAESMap.A` for charge/heat tells, and do emissive hues stay team-distinct across Deuteranopia, Protanopia, and Tritanopia?
10. **Audio / Impact Surface Physics Tags & Drop Physics:** Assign collider `PhysicsMaterial` (`Surf_Metal` / `Surf_Wood` / `Surf_Cardboard`), mechanical reload/eject foley cues, ballistic shell/tracer pool needs, and convex `UCX_` drop-collision hull + `LOD1/LOD2`.
11. **Top 3 Non-Negotiable Silhouette Reads:** Name the 3 weapon profile features that must stay unmistakable from `15 m` away in 3P combat.

---

## Question Bank C — Modular Arena Kits, Terrain & Distant Vistas Grill (Pick 12–16 Questions)

1. **Map Identity & Exact `128 px` Trim-Sheet Material Plan:** Which cultural/biome theme drives the **`2048²` Master Trim Sheet** across the 4 locked power-of-2 V-bands (`0.0000–0.5000` Walls/Floors, `0.5000–0.6875` Cornices/Bevels, `0.6875–0.8750` Metal/Rails/Pipes, `0.8750–1.0000` Stripes/Signage)?
2. **3-Ring Spatial Radii & `<= 16` Vista Cap:** Confirm Ring-1 playable footprint (`0–80 m`), Ring-2 mid-ground shell band (`80–300 m`, **`6–12` draw calls**), and Ring-3 horizon strips (`300 m–2 km`, **`2–4` draw calls**; **combined Ring 2+3 `<= 16` draw calls**).
3. **3P Traversal Metrics Gym & Mixed-Height Cover Fairness:** Confirm `>= 4.0 m` corridors, **`>= 4.5 m` interior ceilings (`4.5–6.0 m`)**, `4.0 m` / `8.0 m` vertical ledges, `12.0–20.0 m` aerial flight ceiling, `1.60 m` universal crouch vents, and fair cover heights (**`1.15 m` low crouch cover** or **`>= 2.25 m` full blocker** — banning `1.35–1.48 m` `base_kid` head-glitch walls!).
4. **Calm Background, Zone Callouts & CVD Palette Conflict:** Confirm Ring-1 walls/floors clamp strictly inside **`[45, 165]` sRGB** (`HSV sat <= 0.45`) at hero eye-level (`Z = 0.8–2.2 m`), and verify the 2–4 Zone Callout accent colors (restricted to Trim Band 4, banners, floor stripes) never mimic Ally Blue or Enemy Red/Orange outlines across Deuteranopia/Protanopia/Tritanopia!
5. **Multi-State Breakables (`_Breakable`) vs. Static Lightmapped Architecture:** Explicitly separate permanent walls (`UV1` Lightmap, `Contribute GI = ON`) from destructible cover/kiosks/bridges (`Contribute GI = OFF`, Light Probes + `VC.R` AO, `50% HP` crack decal state, `6–12` watertight pre-fractured chunks + pooled `Debris` + `NavMeshObstacle(Carve=true)`!).
6. **12-Piece Modular Kit, Seam-Hiders & Spline Dressing:** Confirm `4 m` / `2 m` modules, `SM_Kit_Pillar_4m` joint hiders, `26.6°` smooth `UCX_` stair wedges, multi-box `UBX_` doorway colliders (never sealed shut!), `+0.008 m` `Kalyeah_Decal_Mesh_URP` mesh decals (DBuffer banned!), and overhead catenary cables/pipes (`Z >= 4.5 m`, zero collision).
7. **Playable Ground Surface Trio (`VC.R / G / B`) & Water:** Define the 3 ground surfaces blended via `Kalyeah_Env_TriVertexBlend_URP` (Base + `VC.R` secondary + `VC.G` tertiary), whether `VC.B` drives reflective rain puddles (`Smoothness = 0.90`), and whether shallow stylized water/coastline is present.
8. **Biome Foliage & Combat-Lane Turf Policy:** Confirm Ring-1 tree species (`1.5k–4.5k` tris, `< 20%` dead alpha, canopy dome normals + wind `VC.R/G/B/A` via `kalyeah_foliage_prep.py`) and confirm active combat lanes use calm painted turf (`0` alpha grass cards; perimeter-only instanced grass `<= 25 m`).
9. **Time-of-Day Lighting, Skybox, Fog & Ambient Weather Budget:** Lock sun angle, URP Mixed Lighting mode (`Shadowmask` vs. `Subtractive`), Skybox horizon color synced to `Kalyeah_Vista_UnlitFog_URP`, aerial `Z = 0..20 m` Light Probe volume density, and whether camera-box ambient weather (rain/leaves/dust) is enabled within mobile overdraw caps.
10. **Audio Surface `PhysicsMaterial` Registry & Acoustic Reverb Zones:** Map floor/cover surfaces to canonical `Surf_Concrete`, `Surf_Wood`, `Surf_Metal`, `Surf_Puddle` (`128×128` `VC.B` grid query), `Surf_Grass`, and `Surf_Cardboard`, plus `Rev_*` courtyard/corridor/alley reverb boxes and doorway acoustic portals.
11. **Physics Collision Channels & Minimap Readability:** Specify which railings/fences block players (`Env_PlayerBlock`) while letting bullets and `CameraCollision` pass cleanly, and identify elevated `+4 m` decks & A/Mid/B callout labels for the `1024²` orthographic minimap baker.
12. **Hero Landmarks & Sightline Anchors:** Name the 2–3 massive Ring-1/Ring-2 skyline anchors that orient players in `< 1 second` from anywhere on the map (plus `<= 60 m` max sniper lane check).

---

## Question Bank D — Non-Humanoid Constructs (Drones, Turrets, Mechs, Pets & Deployables — Pick 10–14 Questions)

1. **Construct Tier & Poly / Texture Budget:** Lock construct class from [`non_humanoid_constructs_pipeline.md`](./non_humanoid_constructs_pipeline.md):
   - **Tier 1 — Micro Deployable** (mines, traps, beacons, micro-drones): **`1,500–4,000` tris**, `512²–1024²`, `1` material.
   - **Tier 2 — Tactical Turret / Pet / Combat Drone:** **`4,000–10,000` tris**, `1024²`, `1` material.
   - **Tier 3 — Hero Mech / Rideable / Boss Construct:** **`18,000–26,000` tris**, `2048²` (`<= 2` materials).
2. **Mechanical vs. Organic Rig Architecture:** Confirm skeleton type: single-axis mechanical rig (**`root → base → yaw → pitch → recoil → socket_muzzle`**, strict 1-axis pivots), hovering thruster rig, or quadruped/hexapod organic pet rig (`<= 45` deform bones, Generic Unity Avatar).
3. **Exact Metric Footprint, Grounding & Crit/Body Hurtbox Split:** Standing height/radius (`m`) from `Z = 0.000 m` (or hover altitude `m`), whether it carves `NavMeshObstacle`, and exact Armored-Shell vs. glowing Crit-Core hurtbox bounds.
4. **Deployment, Unpack & Stowed Animation States:** Does the construct deploy from a thrown capsule or pocket (`Stowed → Unpack 6–10f → Active Idle → Aim/Track → Fire/Recoil → Disabled`) requiring zero-clipping mechanical fold clearance?
5. **VFX & Gameplay Sockets:** Confirm required `socket_*` empties (`socket_muzzle`, `socket_thruster_01..N`, `socket_core`, `socket_sensor_eye`, `socket_shield_origin`) and attached 3D VFX meshes (beams, domes, AoE ground telegraphs).
6. **Team-ID, Emissive Core & Colorblind (CVD) Readability:** Specify how players distinguish Ally vs. Enemy constructs in `< 100 ms` across Deuteranopia, Protanopia, and Tritanopia (distinct beacon shape, `_MAESMap.A` core glow, CVD outline pass).
7. **Damage State & Destruction Transition:** Does the construct display a `50% HP` cracked/sparking visual state and terminate via pre-fractured pooled debris (`6–8` chunks, `Layer=Debris`) or `Kalyeah_Hero_Dissolve_URP` dissolve swap?
8. **`_MAESMap` Material Finishes & FWN Beveling:** Confirm `1`-seg FWN beveled plates, strict binary Metallic (`1.0` bare steel/brass vs. `0.0` painted armor/polymer), lens/visor Smoothness (`0.92–0.98`), and *VALORANT* calm plane discipline (zero noisy grime).
9. **Rigid Single-Bone Weighting vs. Soft Appendages:** Lock every rigid armor plate, turret barrel, leg piston, and chassis piece to `1.0` single-bone weighting (`0` rubber flex) and cap any soft pet tail/ears/antenna chains at `<= 4` `Magica` springs (`0` on LOD2).
10. **Audio / Impact Surface Physics Tags:** Assign `Surf_Metal` / `Surf_Concrete` / `Surf_Wood` / `Surf_Cardboard` collider physics tag plus mechanical servo, hover hum, lock-on warning, and crit-core shatter SFX cues.
11. **Collision Channel & 3P Camera Policy:** Does it block enemy/ally movement (`Construct_Solid`), permit ally pass-through, and exclude small drones/beacons from `CameraCollision` so the 3P camera never jerks?
12. **LOD1/LOD2 Collapse & `--mode construct` Likeness Anchors:** Confirm `LOD1` (`50%`) and `LOD2` (`25%`, `0` springs, `<= 2` weights) rules plus the **top 3 silhouette anchors** that must stay unmistakable at `25 m`.

---

## Step 0.3 — Freeze Schema-Valid `<asset>_contract.json` → Proceed to Gate 1.5

1. Immediately write **`<asset_dir>/<asset>_contract.json`** capturing every answered decision (archetype/tier, locked dimensions, hitbox bounds, cut-seam rings, bone/spring/collider counts, `_MAESMap` finishes, UV mirror map, CVD palette check, audio `Surf_*` tags, and top 3 likeness anchors) and validate it strictly against **[`resources/schemas/asset_contract.schema.json`](../resources/schemas/asset_contract.schema.json)** (see [`examples/hero_contract_example.json`](../examples/hero_contract_example.json)).
2. Display a tight **1-screen confirmation table** of the locked contract.
3. **Transition Directly to Gate 1.5 ([`concept_to_3d_accuracy_bridge.md`](./concept_to_3d_accuracy_bridge.md)):** Synthesize and obtain explicit user sign-off on the **4-view neutral `35°` A-pose orthographic turnaround** (de-distorted onto canonical archetype proportions) BEFORE invoking `kalyeah_prep_highpoly.py`, `kalyeah_wrap_template.py`, or any 3D authoring script!
