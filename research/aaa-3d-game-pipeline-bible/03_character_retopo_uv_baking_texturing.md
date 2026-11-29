# Chapter 3: Character Modeling, Sculpting, Retopology, UVs, Baking, Hair/Eyes & Texturing/Lookdev

> **Audience & Standard:** Principal Character Artist & Technical Art engineering manual for AAA and cross-platform real-time production. Every rule below is battle-tested against rigging deformation, MikkTSpace baking math, GPU block compression, and live-service asset pipelines—stripping away beginner myths in favor of the microscopic technical disciplines that prevent catastrophic downstream rework.

---

## Master Gate-Driven Character Production Pipeline

Every hour spent fixing silhouette proportions, armpit deformation, or UV padding *after* texturing costs **5× to 15×** more than catching it at its origin gate. Top AAA character teams enforce strict **Sign-Off Gates** between phases:

```mermaid
flowchart LR
    G1["1. Concept Audit & Tech Spec (Orthos, Ratios, Shader Budget)"] --> G2["2. Gameplay Proxy / Greybox (Engine FOV, Scale, Auto-Skin)"]
    G2 -->|"Gate A: Silhouette & Clipping OK"| G3["3. High-Poly Production (Anatomy, Scan Wrap, MD Cloth, Bevels)"]
    G3 -->|"Gate B: Forms & Bevel Width OK"| G4["4. Production Retopology (Deformation Loops, Poles, Locked Tris)"]
    G4 -->|"Gate C: Deformation Tested"| G5["5. UV Unwrap & TD Allocation (Hard-Edge=Seam, Padding, +1U)"]
    G5 -->|"Gate D: Checker & Stretch OK"| G6["6. Synchronized Baking (MikkTSpace, Cage/Skew, AO Isolation)"]
    G6 -->|"Gate E: Zero Engine Artifacts"| G7["7. Texturing, Packing & Lookdev (PBR/NPR, ORM 5:6:5, Turntable)"]
```

---

## 1. Pre-Production, Blockout & Gameplay Proxy (Eliminating Double Work Before Sculpting)

The single biggest source of wasted weeks in character production is diving straight into ZBrush to sculpt pores and armor filigree before validating **orthographic feasibility, bind-pose deformation clearance, and real-engine camera readability**.

### 1.1 Concept Sheet Technical Audit

Before placing a single polygon, the character artist audits the concept sheet as an **engineering blueprint**, not an illustration:

1. **Orthographic Cross-Projection Check:**
   - Align Front, Side, and Back views horizontally along anatomical landmarks: crown of skull, brow ridge, chin, acromion (shoulder tip), nipple line, iliac crest, pubic symphysis, patella center, and lateral malleolus (ankle).
   - **Catch 2D Illustration Cheats Early:** Concept artists routinely cheat shoulder pad volume (huge in front view, impossibly paper-thin in side view), floating belts with no fastening mechanism, hair silhouettes that shift mass between angles, or asymmetrical boots that break modular mirror-UV budgets. Resolve every contradiction with the Art Director *in greybox*—never during final retopo.
2. **Proportion Grid, World Scale & Coordinate-Axis Hygiene:**
   - Lock exact world scale, up-axis, and frozen transforms *before* placing the first blockout cube (cross-reference **Chapter 4** for skeleton root/bone-axis alignment):
     - **Z-Up Ecosystems:** **Unreal Engine** (Left-Handed **Z-Up**, `1 unit = 1 cm`, character faces `+X` or `+Y` per studio convention) and **Blender** (Right-Handed **Z-Up**, `1 unit = 1 m` — requires `0.01` scene scale or exact FBX `Apply Scalings: FBX Units Scale` conversion to prevent `100×` micro/giant imports).
     - **Y-Up Ecosystems:** **Maya** (Right-Handed **Y-Up**, `1 unit = 1 cm`) and **Unity** (Left-Handed **Y-Up**, `1 unit = 1 m`).
     - **Mandatory Export Freeze:** Every exported mesh and proxy MUST carry **`Location = 0,0,0` (feet planted cleanly on world `0` ground plane), `Rotation = 0,0,0`, and `Scale = 1.0, 1.0, 1.0`**—never rely on negative mirror scales (`-1.0`) or unapplied DCC unit multipliers in FBX exports, which invert face winding, corrupt MikkTSpace tangent handedness, and break physics capsules!
   - Calibrate exact head-to-body ratio before blockout:
     - **Photorealistic AAA (e.g., *The Last of Us*, *Resident Evil*):** `7.5 – 8.0` heads tall (`170–185 cm` average human).
     - **Heroic / Stylized TPS & FPS (e.g., *Overwatch*, *VALORANT*):** `7.0 – 8.0` heads with elongated legs (`~52–55%` of total height), broadened shoulder-to-hip ratios, and slightly enlarged hands (`~1.05×–1.15×`) for weapon-readability.
     - **Top-Down / Isometric / MOBA (e.g., *League of Legends*):** `5.5 – 6.5` heads, exaggerated head (`1.2×–1.35×`), shoulders, hands, and weapon silhouettes; tapered feet/ankles so the top-down 45° camera reads upper-body focal landmarks instantly.
   - Verify classic anatomical cross-checks: hand length ≈ chin-to-hairline; foot length ≈ ulna/forearm length; elbow aligns near lower rib margin/navel; wrists align near greater trochanter (upper thigh).
3. **3-Distance Black-Fill Silhouette Test:**
   - Render the greybox blockout in flat unlit black (`0,0,0`) against a neutral mid-grey background at **Close-Up (Cutscene/Lobby)**, **Gameplay Distance (3–8 m TPS / 12–18 m Top-Down)**, and **Far Recognition Distance (25 m+)**.
   - Confirm distinct negative-space gaps (between arms and torso, legs, cape hem, weapon silhouette) and unmistakable class/faction identity without relying on texture color.
4. **Material, Rigging & Technical Callout Matrix:**
   - Tag every sub-element on the concept sheet up front:
     - `Rigid Skin` (100% bound to single bone: buckles, plate pauldrons, helmet)
     - `Deforming Organic / Fitted Cloth` (smooth multi-bone weights: skin, undershirts, trousers)
     - `Dynamic Cloth / Physics` (Chaos Cloth / AnimDynamics / bone chains: cape hems, coats, tassels)
     - `Special Shader Slots` (Eye Shader, Subsurface Profile Skin, Hair Marschner/Card Masked, Translucent Glass/VFX)
   - Locking this table early tells you exact **material slot counts (draw calls)**, **bone budget allocation**, and **UV tile splits** before high-poly sculpting starts.

### 1.2 Production Bind Pose Engineering (Relaxed A-Pose vs. T-Pose)

Your character's modeling/bind pose directly dictates **shoulder deformation longevity**, **armpit sculpting access**, **baking ray clearance**, and **IK solver stability**.

| Pose Configuration | Exact Joint Angles | Rigging & Deformation Behavior | Sculpting & Baking Impact | Production Verdict |
| :--- | :--- | :--- | :--- | :--- |
| **Strict T-Pose** | Arms `0°` horizontal; legs straight `0°`; hands flat | **Worst shoulder deformation in neutral gameplay:** Underarm skin/latissimus is stretched flat while deltoid is bunched upward. When arms drop `80°–90°` to idle posture (where characters spend 85%+ of runtime), the armpit collapses violently and shoulders lose volume ("candy-wrapper / pinched balloon"). | Clean armpit baking clearance, trivial world-X axis mirroring for legacy mocap retargeting (MotionBuilder / older HIK). | **Avoid for modern game art** unless pipeline mandates legacy T-pose mocap bind (even then, sculpt/bake in A-pose and retarget or bake corrective pose). |
| **Relaxed A-Pose (AAA Gold Standard)** | Arms angled **`30°–45°`** below horizontal (`30°–35°` slim/cloth; `40°–45°` broad/armored); elbows bent **`5°–10°`** forward; knees bent **`5°–10°`** forward; feet shoulder-width (`5°–10°` toe-out); palms angled slightly downward/inward; fingers curled **`10°–15°`** with **`15°–20°`** spread | **Splits rotational error in half:** Arm only rotates `~40°` down to rest and `~45°–90°` up to aim/reach. Preserves deltoid roundness, pectoral insertion volume, and armpit fold stability across the entire ROM. Slight elbow/knee bends give IK solvers an unambiguous pole-vector bend direction (eliminating IK flip/pop bugs). | Leaves clear physical gap between inner arm and ribcage/hips, preventing bake cage intersections and cross-bleed on normal/AO maps. Spread fingers prevent interdigital ray collisions during baking. | **Mandatory AAA Standard** for modern Unreal/Unity/proprietary pipelines. |
| **Extreme Low A-Pose** | Arms dropped **`55°–75°`** close to thighs/ribs | Looks natural in static turntable renders, but raising arms overhead requires `>140°` deformation stretch from bind pose—tearing armpit textures and crushing shoulder topology. | **Baking nightmare:** Inner forearm/wrist cages collide with hips/belts; armpit cavity becomes nearly inaccessible to sculpting brushes, UV painting, and ambient occlusion rays (black AO bleed across ribs & inner bicep). | **Never bind or bake here** (only use relaxed pose for final marketing turntable *after* skinning). |

> **Principal Micro-Rule — Hand & Finger Bind Pose:** Never model fingers pressed tightly together (`0°` gap) or dead straight (`0°` curl). Keep **`15°–20°` lateral splay** between fingers and a subtle **`10°–15°` natural curl** at each phalanx, with the thumb angled **`~35°–45°` downward and forward** out of the palm plane (anatomical opposition neutral). Pressing fingers together causes baking cages to intersect across adjacent digits, printing fingernail normals onto neighboring fingers!

### 1.3 Gameplay Greybox / Proxy Mesh Validation Gate

Before investing 60–120 hours into high-poly sculpting:

1. **Build a Dirty-Clean Gameplay Proxy (`1,500 – 4,000 tris`):** Block out every major silhouette mass—head, torso, limbs, armor pauldrons, cloak hem, backpack, and primary weapon—using primitives and quick DynaMesh/SubD forms. Assign flat color-coded materials to distinguish skin, cloth, metal, and emissive focal points.
2. **Auto-Skin & Import to Real Engine Immediately:** Run a 15-minute heat-map/voxel bind onto the studio's existing master gameplay skeleton (e.g., UE5 Manny/Quinn skeleton or project master rig) and drop the proxy directly into a real gameplay test level.
3. **Stress-Test Real Camera & Motion Extremes:**
   - Inspect at **exact gameplay FOV** (e.g., `60°–90°` TPS/FPS or `35°–45°` tactical/isometric) and **actual gameplay lighting** (not a flattering Marmoset 3-point rim studio!).
   - Play core gameplay animations: **Sprint, Crouch, 90° Aim-Down-Sights (ADS), Overhead Melee Swing, Reload, and Idle**.
   - **Classic Double-Work Catches at Proxy Gate:**
     - Oversized pauldrons impaling the character's jaw during ADS/rifle aim → trim/pivot pauldron design *now* instead of post-texturing.
     - Long rigid coat tails clipping straight through knees during sprint → split coat hem slits or add physics skirt clearance *now*.
     - First-person viewmodel forearms obstructing the reticle or looking stubby at `90°` weapon FOV → adjust cuff bulk *now*.
     - Top-down silhouette turning into an unreadable blob at 15 m → increase shoulder-to-waist taper and weapon scale *now*.

---

## 2. High-Poly Production (Anatomy, Garments & Hard-Surface Engineering)

High-poly production exists for **two reasons only**: defining unmistakable silhouette forms and encoding crisp surface curvature that survives **2D pixel rasterization, BC5/BC7 compression, and mipmapping** down on the game mesh.

### 2.1 Organic Sculpting vs. Scan Cleanup & Topology Wrapping

Whether hand-sculpting from a studio archetype base mesh or processing photogrammetry / 4D facial scans (e.g., 3D Scan Store, Light Stage, multi-camera rig):

- **The 70 / 20 / 10 Form Budget:**
  - **70% Primary Forms:** Macro silhouette, bony landmarks (clavicles, acromion, iliac crest, malleoli, zygomatic arch, brow ridge), major muscle volume balance. If primary forms look soft in flat matte grey clay from 5 meters away, no amount of pores will save it.
  - **20% Secondary Forms:** Tendon insertions, fat-pad transitions, major compression/tension drapery folds, armor panel bevel breaks.
  - **10% Tertiary Micro-Detail:** Pores, fine crow's-feet wrinkles, micro-fabric weave, scratches. **Micro-Rule:** Do *not* over-bake microscopic 0.1 mm skin pores into the main 2K body normal map where texel density (`~5–10 px/cm`) will turn them into noisy shimmering TV static! Delegate sub-millimeter skin pores and fine fabric weaves to **tileable Detail Normal / Detail Roughness maps** in the shader (Section 6.2), keeping the baked high-poly normal map focused on medium-to-large readable shapes.
- **Photogrammetry / Scan-to-Production Transfer (Faceform Wrap / ZWrap Pipeline):**
  1. **Raw Scan Hygiene:** Strip floating scan islands, fill non-manifold holes (nostrils, behind ears, under chin), align head to world origin/Frankfurt horizontal plane, and neutralize lighting in raw color scans (de-lighting via ambient occlusion/gradient removal).
  2. **Landmark & Spline Wrapping (Faceform Wrap — formerly R3DS Wrap — or ZWrap inside ZBrush):** Load your **studio production base mesh** (which already carries validated FACS-ready facial loops, eye/mouth bags, and clean UVs) alongside the raw scan. Place matching landmark points on immutable anatomical anchors (medial/lateral canthi, nasion, alar base, oral commissures, tragus, ear helix) and draw splines along eyelid margins and lip borders. Mask off inner mouth/eye sockets so wrapping never tangles interior bags.
  3. **Projection & Micro-Detail Transfer:** Wrap the clean base mesh onto the raw scan geometry, apply local cleanup brushes on nostrils/lips, then project high-frequency pore displacement (`ZTexTransfer` / Wrap `TransferTexture` / TexturingXYZ multi-channel maps) directly into the base mesh's UV layout. Result: a scan-accurate hero head that immediately plugs into your existing studio FACS blendshape rig and shader templates—eliminating 100% of manual face retopology.

### 2.2 Marvelous Designer / CLO3D AAA Garment Pipeline

Marvelous Designer (MD) produces physical cloth drapery in hours instead of days, but raw simulated MD meshes are chaotic triangulated messes with un-animatable topology. Senior character artists run a strict MD pipeline:

#### Simulation & Pattern Engineering Rules
- **Particle Distance Progression (Never Simulate Fine Early):**
  - **Drafting & Fit Stage:** `15 – 20 mm` particle distance (fast real-time drape; validate silhouette, sleeve pitch matching your `30°–45°` A-pose avatar, and seam placement).
  - **Secondary Fold Refinement:** `8 – 10 mm` (adjust fabric presets—denim/canvas higher bending stiffness vs silk/jersey low stiffness; add internal lines for pleats, darts, and topstitching tension).
  - **Final Export Pass:** `5 mm` standard (`3 – 4 mm` only for hero close-up lapels/collars/cuffs). Lowering below `3 mm` skyrockets polycount and slows simulation with zero visual gain once baked to a 2K/4K normal map.
- **Layer Stacking & Freeze Discipline:** Always set `Layer` values sequentially (`0` undershirt → `1` vest → `2` jacket → `3` straps/holsters), simulate inner layers first, **Freeze** inner layers once stable, then simulate outer layers over them—resetting all layers to `0` once settled to avoid repelling "floating" offsets. Tune `Collision Thickness` (`1.5 – 2.5 mm`) so cloth sits snug against skin without exploding.
- **Export Settings (Thin vs. Thick & Weld vs. Unweld):**
  - Export **Thin** (single-sided) when retopologizing via the Flat-Panel UV Transfer workflow (add controlled silhouette thickness later in Maya/Blender/ZBrush via ZModeler/Shell so inner/outer borders stay clean and low-poly!).
  - Export **Unwelded** if you want ZBrush `Auto Groups With UV` to isolate every sewing panel into its own Polygroup instantly (massive speedup for adding crisp seam creases, piping, and fabric wear); export **Welded** only for seamless continuous knits where you do not want open borders during subdivision.
  - Always check **Unified UV Coordinates** (`cm` or normalized `0–1` grid matching pattern proportions) so every sewing pattern carries flat, zero-distortion 2D UVs straight out of MD.

#### The AAA Flat-Pattern UV-Transfer Retopology Trick (60–80% Time Savings)
Retopologizing deeply folded 3D cloth manually in 3D space is slow, uneven, and creates crooked edge loops that fight fabric grain and UVs. Instead, AAA character artists retopologize the **flat 2D sewing patterns** and warp them into 3D via UV space:

```mermaid
flowchart LR
    A["MD: Export 3D Draped Mesh (Thin, Unified UV)"] --> D["Maya / Blender: Transfer Vertex Position in UV Space (3D to Low)"]
    B["MD: Reset 2D Arrangement & Export Flat OBJ (Identical UVs)"] --> C["Quad-Draw Clean Low-Poly on Flat 2D (Match Seam Verts)"]
    C -->|"Transfer UVs in World Space (Flat MD to Flat Low)"| D
    D --> E["Clean 3D Draped Low-Poly (Perfect Quads + Pristine UVs)"]
    E --> F["Weld Seams + Hem Thickness -> ZBrush Sculpt or Direct Game Mesh"]
```

**Surgical Execution Protocol:**
1. **Export Pair from MD:** Export `(1) Garment_3D_High.obj` (draped 3D state, Thin, Unified UV) and `(2) Garment_Flat_High.obj` (in MD, select all patterns → `Reset 2D Arrangement`, then export Thin with the *exact same UV coordinates*).
2. **Retopologize Flat in 2D Space:** Import `Garment_Flat_High.obj` into Maya (`Quad Draw`) or Blender (flat plane subdivision / Quad Remesher on flat panels). Drawing clean, grid-aligned quad strips over a dead-flat pattern is **5× faster** than snapping over overlapping 3D folds. **Critical Micro-Rule:** Count and match boundary edge segments along sewing lines (e.g., 16 edges on front shoulder seam ↔ 16 edges on back shoulder seam) so panels weld cleanly without stray triangles later!
3. **Transfer UVs (World Space):** Since your new clean `Garment_Flat_Low` sits directly on top of `Garment_Flat_High` in 3D world coordinates:
   - *Maya:* Select `Garment_Flat_High` (Source) → `Shift+Select` `Garment_Flat_Low` (Target) → `Mesh > Transfer Attributes` (`Vertex Position: Off`, `UV Sets: Current / All`, `Sample Space: World`). Delete history!
   - *Blender:* Add `Data Transfer` modifier to `Garment_Flat_Low` (`Source: Garment_Flat_High`, `Face Corner Data → UVs`, `Mapping: Nearest Face Interpolated`) and Apply.
4. **Warp Flat Low-Poly into 3D Draped Shape (UV Space):** Now `Garment_Flat_Low` and `Garment_3D_High` share the **exact same UV coordinates**:
   - *Maya:* Select `Garment_3D_High` (Source) → `Shift+Select` `Garment_Flat_Low` (Target) → `Mesh > Transfer Attributes` (`Vertex Position: On`, `UV Sets: Off`, `Sample Space: UV`). Delete history! Your flat quad retopo snaps instantaneously into the 3D folded garment!
   - *Blender:* Use a 3-node **Geometry Nodes** setup (`Sample UV Surface` reading `Position` from `Garment_3D_High` evaluated at `Garment_Flat_Low`'s UV attribute → `Set Position`) and Apply modifier (or Shape Key transfer addons).
5. **Weld, Thicken & Polish:** Merge seam vertices (`Merge by Distance` at `0.5–1.0 mm`), selectively extrude thickness **only at visible hems/cuffs/collars** (never full double-sided interiors that double triangle count and poke through!), and send to ZBrush if adding hero sculpted folds—your UVs and clean quad game base are already done!

### 2.3 Hard-Surface Bevel Width Engineering (Normal-Map Survival Math)

Junior artists model armor plates, buckles, and sci-fi cybernetics with razor-sharp CAD edges (`0.2–0.5 mm` chamfers) that look sleek in KeyShot/ZBrush at 4K—then wonder why their in-engine bake turns into pixelated, shimmering static.

**Why Razor-Sharp 90° Edges Fail to Bake:**
A tangent-space normal map captures an edge highlight by painting a smooth vector transition across pixels along the bevel corner. As established in classic Polycount / Marmoset hard-surface baking methodology (e.g., Joe "EarthQuake" Wilson's bevel guidelines):
- If a high-poly bevel projects onto **< 2 pixels** in the UV map, the baker cannot represent a smooth curve—you get harsh **1-pixel aliasing (jaggies)**, **BC5 block compression artifacts**, and total highlight disappearance by **Mip 1 or Mip 2** (3–6 meters from camera).
- **The 3–4 Texel Minimum Bevel Law:** A baked high-poly edge bevel must span **at least `3 to 4 pixels`** (ideally `4–6 px` on curved/diagonal edges) across the final texture resolution at Mip 0 to shade cleanly and survive mipmapping.

#### Engineering Formula & Physical Bevel Width Lookup Table
$$\text{Minimum High-Poly Bevel Width (mm)} = \frac{\text{Target Bevel Span (px)}}{\text{Texel Density (px/cm)}} \times 10$$

| Production Target | Typical Texel Density (TD) | 1 Pixel in World Space | Minimum Bevel Width (`4 px` Span) | Recommended Stylized / Safe Bevel (`6 px` Span) | Typical Use Case |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **FPS Viewmodel / Cutscene Hero** | `20.48 px/cm` | `0.49 mm` | **`2.0 mm`** | `3.0 mm` | FPS gloves, watch, weapon receiver, visor trim |
| **AAA TPS Hero Character** | `10.24 px/cm` | `0.98 mm` | **`3.9 mm`** | `5.9 mm` | Hero armor plates, buckles, cybernetic limbs |
| **Open-World / Mid-Range TPS** | `5.12 px/cm` | `1.95 mm` | **`7.8 mm`** | `11.7 mm` | Standard RPG armor, boots, belt hardware |
| **Stylized / Top-Down / Mobile** | `2.56 px/cm` | `3.91 mm` | **`15.6 mm`** | `23.4 mm` | MOBA / Mobile armor bevels (intentionally chunky!) |

**Hard-Surface Micro-Tricks for Cleaner Bakes:**
1. **Scale Bevel Softness Inversely With Distance:** Always deliberately exaggerate high-poly bevel width slightly *wider* than real machined metal; exaggerated bevels catch strong, readable rim specular highlights at gameplay distance and survive aggressive mip reduction.
2. **Avoid 90° Vertical Drop-Ins on Floaters/Bolts:** When modeling recessed panels, seams, or screw heads that bake onto a flat low-poly face, **taper sidewalls inward at `30°–45°` sloped chamfers**! A vertical `90°` recessed wall is invisible to perpendicular baking rays (0 pixels of projection width), whereas a `45°` sloped recess bakes a crisp, bright-and-dark directional catchlight across `4–6` pixels.
3. **2× Supersampling Bake-Down:** Bake normal maps at double target resolution (e.g., `4096×4096` with `16×` or `4×` AA, downsampled cleanly in Marmoset/Substance to `2048×2048`) to smooth diagonal bevel gradients before BC5 compression.

---

## 3. The Delicate Art of Production Retopology

Production retopology is **functional mechanical engineering**, not tracing a high-poly sculpt with pretty squares. Every edge loop must justify its existence through one of two jobs: **(1) holding silhouette curvature** or **(2) enabling clean anatomical/joint deformation without volume collapse**.

### 3.1 Facial Topology (Microscopic Deformation Architecture)

Facial rigs (both joint-based and FACS/ARKit blendshape-driven) rely on **concentric sphincter and tension loops** mirroring underlying facial musculature (*orbicularis oculi*, *orbicularis oris*, *levator labii*, *zygomaticus*, *frontalis*, and *masseter*).

#### The 6 Mandatory Facial Loop Systems
1. **Orbicularis Oculi (Eye & Mask Loops):**
   - `5–7` concentric quad loops spiraling around each eye socket, bridged across the glabella/nasal bridge into a continuous figure-8 **"raccoon/bandit mask"** loop.
   - **Eyelid Thickness & Waterline Margin (Critical Micro-Detail):** Never end eyelids as paper-thin razor sheets! Model **2–3 tight interior edge loops** wrapping inward around the upper and lower eyelid margins (tarsal plate thickness `~1.5–2.0 mm`) hugging the spherical curvature of the eyeball. When the upper lid closes `100%` during a blink, this thickness prevents hollow gaps and eyeball clipping while holding the wet specular margin.
   - **Upper Lid Fold Crease:** Place `2–3` extra close-packed loops along the supratarsal fold so opening/closing the eye unfolds real skin slack instead of rubber-stretching 2 huge polygons.
2. **Orbicularis Oris (Mouth Loops & Sealed Inner Mouth Bag):**
   - `5–6` concentric loops radiating outward from the lip border, matching **exact upper-to-lower vertex parity** (e.g., 12–16 vertices across upper lip ↔ 12–16 vertices across lower lip) so the lips zip shut cleanly with zero vertex offset during bilabial phonemes (`M`, `B`, `P`).
   - **Inner Mouth Bag (Watertight Oral Cavity):** Continue lip loops smoothly inward behind the vermilion border into a sealed, low-density (`~150–300 tris`) dark oral cavity encompassing separate **upper/lower gums**, **teeth arcs** (modeled as curved strip geometry or individual hero teeth for close-ups), and an **articulated 3-segment tongue**. Never leave an open hole inside the mouth—bright skylight/environment reflections leak into the throat during speech!
3. **Nasolabial / Muzzle Loop:**
   - A continuous horseshoe loop originating high on the nasal bridge, sweeping outside the alar crease (nostril wings), descending directly along the **nasolabial fold**, and wrapping cleanly underneath the lower lip and chin crease (*mentolabial sulcus*).
   - **Why it is non-negotiable:** During a smile (FACS AU12) or sneer (AU9), skin folds *along* this exact line. If horizontal cheek grid lines cross the nasolabial crease diagonally, every smile produces jagged sawtooth shading artifacts!
4. **Forehead / Brow & Cheekbone Flow:**
   - Horizontal tension loops across the forehead (*frontalis*) allow brow raises (AU1/AU2) to compress evenly; vertical glabella loops between the eyebrows allow angry furrowing (AU4) without collapsing the nasal bridge.
5. **Jawline & Mandibular-to-Neck Transition:**
   - A continuous loop running directly beneath the mandibular border (from beneath the ear lobe down under the chin) acts as a clean deformation hinge separating rigid skull/jaw mass from twisting neck cylinders (*sternocleidomastoid* loops angling diagonally toward the sternal notch).
6. **Ear Topology Isolation (Stopping Loop Leakage):**
   - The human ear (helix, antihelix, tragus, concha) demands localized curved loops. Terminate ear density inside a **concentric perimeter ring surrounding the ear base** (step-down quads / localized E-poles behind the ear and at the jaw corner) so high-density ear loops NEVER shoot 15 wasted edge rings horizontally across the cheek and forehead!

#### Facial Concentric Loop & Safe Pole Map (ASCII Blueprint)

```text
                    [Forehead / Frontalis Horizontal Loops]
               =================================================
             //   [P1: Inner Brow E-Pole]  ||  [P1]             \\
            //   .-------.     Glabella    ||     .-------.      \\
           ||   / ( EYE ) \   ===========  ||   / ( EYE ) \       ||
           ||  |   Oculi   |   Nasal Brdg  ||  |   Oculi   |      ||
           ||   \  Loops  /   /         \  ||   \  Loops  /       ||
           ||    '-------'   /           \ ||    '-------'        ||
    [P4]   ||  [P2: Zygomatic]  [Nose]    \|| [P2: Zygomatic]     || [P4: Ear
  (Ear     ||   Cheek Hollow   /  Alae \   ||  Cheek Hollow       ||  Perimeter
  Isolate) ||      (5-pole)   (  [P3]   )  ||    (5-pole)         ||  Step-Down)
           ||        \         \_______/   ||        /            ||
           ||         \    Nasolabial / Muzzle Loop /             ||
           ||          \     .---------------.     /              ||
            \\          \   /   (  MOUTH  )   \   /              //
             \\          \  |   Oris Loops    |  /              //
              \\          \  \_______________/  /              //
               \\          '---[ Chin Loop ]---'              //
                '=========[ Mandibular Jawline Loop ]========='
                              |   Neck / SCM   |

  KEY POLES (Deliberately Hidden in Low-Stretch Zones):
  [P1] Inner Brow Junction (5-pole): Redirects Mask Loop into Forehead & Nasal Bridge.
  [P2] Zygomatic / Cheekbone Hollow (5-pole): Bridges Eye Mask, Nasolabial & Cheek Flow.
  [P3] Alar Base / Nostril Wing (3-pole & 5-pole pair): Isolates nostril opening cleanly.
  [P4] Pre-Auricular / Jaw Corner (5-pole): Stops dense ear loops from invading the cheek.
```

### 3.2 Joint & Limb Topology (Hippydrome / Articulation Engineering)

Drawing directly from industry articulation standards (such as Pixar veteran TD Brian Tindall's ***The Art of Moving Points*** / `hippydrome.com` methodology and Polycount Wiki Limb Topology specs), every bending joint faces an asymmetric physical problem: **the inner flexion crease compresses to `~30–40%` of its bind length while the outer extension cap stretches to `~140–170%`**.

#### 1. Shoulder, Deltoid, Clavicle & Armpit Flow
- **Fatal Amateur Mistake:** Plugging an arm cylinder perpendicularly into a grid-box torso. Raising the arm tears a V-shaped trench into the deltoid; dropping it collapses the torso ribs.
- **Principal Architecture:**
  - Flow chest loops diagonally upward from the sternum across the **pectoralis major insertion** into the anterior deltoid, wrapping smoothly over the **deltoid cap** and back across the **scapula/trapezius**.
  - Build a dedicated **concentric deltoid/shoulder socket ring** angled at `~45°` (following the natural anatomical shoulder line from acromion down to the axillary fold), NOT vertically straight up-and-down.
  - Inside the **armpit**, cluster `3–4` narrow collapsible loops (axillary gusset) so dropping the arm compresses the soft armpit pocket inward while overhead raises unfold slack cleanly without stretching chest polygons.

#### 2. Elbow & Knee Solutions (3-Loop Minimum + Collapsible Kite / Double-Diamond)
- **3-Loop Minimum Rule (Standard / Mid-LOD Joints):** Never bend a joint on a single edge ring (`1` loop collapses to razor-thin zero volume at `90°`). Always place a **centerline pivot loop** aligned directly with the anatomical hinge axis, flanked by **2 tight support loops** (one proximal, one distal).
- **Collapsible Kite / Diamond / Double-Diamond Architecture (Hero AAA Joints):**
  - Instead of running identical loop density around both the inside and outside of the joint, **expand loops over the bony outer cap** (patella / olecranon) and **collapse loops inside the flexion crease** (popliteal fossa / cubital fossa) using a clean **Quad Kite / Double-Diamond** redirection:

```text
  OUTSIDE OF JOINT (Extension Side: Knee Patella / Elbow Olecranon)
  Needs 4-5 spread loops to stretch smoothly & hold curved silhouette!

       |       |       |       |       |
  -----+-------+-------+-------+-------+-----  <- Upper Support Loop
       |       |       |       |       |
  -----+-------+-------+-------+-------+-----  <- Outer Expansion Ring A
       |       |       |       |       |
  -----+-------+-------+-------+-------+-----  <- Center Pivot Axis (Patella/Olecranon)
       |       |       |       |       |
  -----+-------+-------+-------+-------+-----  <- Outer Expansion Ring B
       |       |       |       |       |
  -----+-------+-------+-------+-------+-----  <- Lower Support Loop

  ======================================================================

  INSIDE OF JOINT (Flexion Crease: Back of Knee / Inner Elbow)
  Loops collapse via Kite / Double-Diamond so inner skin folds cleanly
  without piling up and self-intersecting at 135° bend!

       |               |               |
  -----+---------------+---------------+-----  <- Upper Limb Loop
       |       \       |       /       |
       |        \   [5-pole]  /        |       <- Kite Upper Redirect
       |         \   /   \   /         |
  -----+----------( )     ( )----------+-----  <- Collapsing Center Crease
       |         /   \   /   \         |          (Only 1-2 tight hinge rings!)
       |        /   [5-pole]  \        |       <- Kite Lower Redirect
       |       /       |       \       |
  -----+---------------+---------------+-----  <- Lower Limb Loop
       |               |               |
```

> **Why Kite / Double-Diamond Wins:** At a `130°` deep crouch or arm curl, the outer `5` loops wrap gracefully around the elbow/knee cap with zero faceting, while the collapsed inner crease pinches into a clean anatomical fold instead of overlapping 4 layers of crushed geometry through itself!

#### 3. Hip, Pelvis & Glute Flow ("Underwear / Briefs" Loop Direction)
- **Fatal Amateur Mistake:** Running flat, horizontal cylinder rings horizontally straight across the pelvis and upper thighs. When the character kicks forward or crouches (`90°–110°` hip flexion), horizontal thigh rings fold perpendicularly against horizontal torso rings—creating a massive ugly crease/dent across the front hip and flattening the buttocks completely.
- **Principal Architecture:** Angle hip loops **diagonally following the iliac crest & inguinal ligament** (the natural V-line of athletic briefs/underwear), sweeping down between the legs and curving cleanly along the **sub-gluteal fold** underneath each buttock cheek. This places edge loops directly parallel to the hip-flexion hinge line, preserving full gluteal volume during crouches/sprints and clean inguinal folding in front!

#### 4. Wrist Pronation / Supination Twist Distribution
- Human forearm rotation (`~160°–180°` from palm-up supination to palm-down pronation) does **NOT** happen at the wrist hinge—it distributes progressively along the radius rolling over the ulna from elbow to wrist!
- **Topology Mandate:** Maintain **`3–5` evenly spaced cylindrical edge loops** along the length of the forearm (matching the rig's `2–3` forearm twist bones). Never starve the mid-forearm down to 1 long cylinder segment and dump all loops at the wrist—twisting the hand will immediately pinch the wrist into an hourglass "candy-wrapper" collapse!

#### 5. Fingers, Knuckles & Thumb Web Loops
- **Knuckles (MCP, PIP, DIP):** Apply miniature kite/3-loop logic—`3` evenly spaced loops across the dorsal (top) knuckle surface expanding over the joint, tapering closer together on the palmar (bottom) flexion crease.
- **Thumb CMC Saddle Joint:** Wrap concentric radial loops around the **thenar eminence** (meaty base of the thumb) so the thumb can sweep across the palm in opposition without pulling palm polygons sideways.
- **Interdigital Webbing:** Place at least **`1–2` buffer quad strips** sitting cleanly between adjacent finger bases (angled slightly downward from dorsal to palmar side, mimicking real human skin webbing). Connecting fingers edge-to-edge with zero buffer strip creates razor-sharp pinching whenever fingers spread.

### 3.3 Poles & Triangulation Science

#### Exact Valence & Pole Definitions
- **Regular Vertex (Valence 4):** `4` connected edges. Deforms and subdivides neutrally with zero directional bias.
- **N-Pole (Valence 3):** Exactly **`3` connected edges** (named for "Nose" / corner termination). Terminates or steps down an edge loop; naturally occurs at convex corners and density step-downs.
- **E-Pole (Valence 5):** Exactly **`5` connected edges** (named for "Extrusion" / branching). Redirects edge flow and splits loops; unavoidable wherever two perpendicular loop systems intersect (e.g., eye mask meeting cheek flow).
- **HARD RULE — ZERO 6+ Valence Poles in Deforming Regions:** Vertices with `6`, `7`, or `8+` edges (like the pole of a standard UV sphere!) create severe star-shaped shading pinches under skinning, break smooth normal interpolation, and corrupt normal-map tangent frames. Convert sphere caps to **quad-grids (cube-spheres)** and break up any accidental 6-pole immediately!

#### Intentional Pole Placement Table (Safe vs. Forbidden Zones)

| Pole Status | Exact Anatomical / Character Locations | Why It Works / Fails Here |
| :--- | :--- | :--- |
| **SAFE Zones (Deliberately Hide 3/5-Poles Here)** | • **Cheekbone hollow / Zygomatic junction** (below outer eye, outside nasolabial fold)<br>• **Inner brow / Glabella corner**<br>• **Pre-auricular jaw corner** (perimeter of ear)<br>• **Static acromion pocket** (top-rear shoulder seam)<br>• **Center of flat non-deforming armor plates** (away from beveled rims)<br>• **Mid-forearm / Mid-shin static shafts** (for clean 3-to-1 / 2-to-1 density step-downs) | Minimal surface stretch/curvature change during animation; matte or shadowed regions hide micro-interpolation bias cleanly. |
| **FORBIDDEN Zones (Zero Poles Permitted!)** | • **Directly on eyelid crease or lip corners**<br>• **Directly along the nasolabial fold crease line**<br>• **Dead-center of patella (knee) or olecranon (elbow) silhouette**<br>• **Across glossy curved hard-surface visors / metallic domes**<br>• **Directly on a bending hinge axis line** | Extreme stretch + specular curvature turns any 5-pole into a glaring dimple, pinch, or flickering triangle artifact in motion. |

#### Explicit Diagonal Triangulation Direction Across Bending Joints
Every GPU renders **triangles**, never quads. Every quad contains an invisible diagonal edge that splits it into two triangles. When a quad bends across a joint, **the direction of that diagonal determines whether the surface folds smoothly inward along the hinge OR pops outward into a jagged crease!**

```text
  BENDING JOINT CREASE (Flexion Axis runs horizontally:  <======>)

  [A] CORRECT TRIANGULATION (Symmetric Chevron / Parallel to Fold)
  Diagonals angle symmetrically away from centerline toward outer edges,
  allowing both triangles to hinge smoothly INWARD along the fold axis:

      +-------+-------+-------+-------+
      |     / |     / | \     | \     |
      |   /   |   /   |   \   |   \   |   <- Upper side folds cleanly IN
      | /     | /     |     \ |     \ |
  ====+=======+=======+=======+=======+====  <-- EXACT JOINT FLEXION AXIS
      | \     | \     |     / |     / |
      |   \   |   \   |   /   |   /   |   <- Lower side folds cleanly IN
      |     \ |     \ | /     | /     |
      +-------+-------+-------+-------+

  [B] WRONG TRIANGULATION (All Diagonals Slanted Same Way / Asymmetric)
  Left side folds inward while right side tents OUTWARD across the bend,
  creating an ugly twisted diagonal ridge & asymmetric lighting pop!

      +-------+-------+-------+-------+
      |     / |     / |     / |     / |
  ====+=======+=======+=======+=======+====
      |     / |     / |     / |     / |   <- Right half pinches/bulges!
      +-------+-------+-------+-------+
```

- **Concave Fold Valley vs. Convex Outer-Cap Edge Turning:**
  - **Concave Inner Creases (Inner Elbow, Back of Knee, Upper Eyelid Fold, Nasolabial Crease):** Turn quad diagonals **symmetrically into a chevron converging along the flexion valley** (or aligned parallel to the fold crease) so opposing triangles hinge cleanly *inward* like pages of a closing book rather than bridging straight across the valley and pinching outward!
  - **Convex Outer Caps (Patella, Olecranon, Deltoid Dome, Knuckles, Curved Armor Rims):** Turn quad diagonals to **follow the primary convex silhouette curvature**—never allow a diagonal edge to cut a flat chord directly across a protruding bony cap, which creates an ugly flattened triangle facet ("flat-spot") along the bending silhouette!
- **Where Explicit Edge-Turning Is Mandatory:** Inner elbow/knee folds, outer patella/olecranon caps, upper eyelid blink loops, nasolabial smile creases, finger knuckles, and curved armor silhouettes.
- **THE CONTROLLED PRE-BAKE TRIANGULATION MANDATE:**
  - Author, UV-unwrap, and weight-paint on a clean **quad-dominant working mesh** (keeping edge-loop selection and skinning fast).
  - **BEFORE BAKING AND BEFORE ENGINE EXPORT:** Apply explicit triangulation (Maya `Triangulate` after manually turning key joint diagonals; Blender `Triangulate` modifier with `Keep Normals` enabled, applied on export) and feed that **EXACT identical triangulated mesh** to BOTH your baker (Marmoset/Substance) AND your game engine (Unreal/Unity).
  - **Why:** Different applications use different auto-triangulation heuristics (shortest diagonal vs vertex index order vs fixed quad split). If Substance Painter splits a quad `A–C` during normal baking while Unreal Engine splits that same quad `B–D` on FBX import, the interpolated MikkTSpace vertex normals and tangent basis diverge completely—producing glaring **diagonal X-shaped shading artifacts** across your character's face and armor!

### 3.4 Silhouette Budget, Density Gradients & Anti-Poke-Through Layered Clothing

- **Silhouette-First Polygon Allocation:**
  - The player's eye reads **silhouette edges** first and interior shading second (normal maps fake interior detail, but *never* fix a blocky 8-sided head dome or jagged shoulder curve!).
  - **Where to Spend Polys:** Cranial dome profile, jawline curve, deltoid contour, knee/calf silhouette, cape hems, collar rims, curved armor pauldrons, weapon sights/barrels (`16–32` sides on hero close-up cylinders vs `8–12` on thin mid-distance straps).
  - **Where to Strip Polys:** Flat interior sternum/upper-back planes, flat shin fronts, static backpack backs, undersides of soles. Use clean **2-to-1** or **3-to-1** quad density step-downs safely in non-deforming zones rather than running 40 forehead loops all the way down the back of the skull and spine!
- **Layered Clothing & Armor Flow Matching (Killing Poke-Through):**
  - When a character wears layered garments (shirt under open vest, trousers under thigh holster straps, mail beneath segmented tassets), **match the underlying body's loop positions and joint hinge rows** directly onto the outer garment mesh!
  - Because Linear Blend Skinning (LBS) interpolates bone weights linearly between vertices, two overlapping layers with mismatched loop spacing travel along *different* chord paths during a `90°` bend—guaranteeing skin poke-through! Matching vertex rows across elbows, waist, knees, and shoulders lets both layers copy/transfer skin weights cleanly and bend in lockstep.
  - **Hidden Body Culling Rule:** For **non-modular** hero characters wearing permanent sealed clothing (e.g., tactical jacket + combat boots), **delete completely unseen underlying torso/leg geometry** (leaving a `2–3` quad overlap tuck inside collars, cuffs, and waistbands so gaps never peek open during extreme stretches) to save triangles, UV space, and skinning cost. For **modular / swappable cosmetic** characters (RPGs, live-service skins), keep a standardized modular body mesh underneath and drive visibility via **body-mask opacity maps or modular mesh-part swapping** so outfits never clip.

### 3.5 Hair, Eyes & Eyelashes (Real-Time AAA Engineering)

#### Hair Cards Architecture (Cross-Platform AAA Standard)
Building convincing real-time card hair is an exercise in **silhouette layering, texture strip discipline, and transparency math**:

1. **4-Tier Hair Card Layering Stack:**
   - **Tier 0 — Scalp Base Cap:** A tight-fitting opaque head-hugging scalp mesh painted with hair-root texture, micro-baby-hairs, and subtle bump. **Eliminates bald-spot light leaks** peeking between hair cards under harsh backlighting!
   - **Tier 1 — Primary Blockout Clumps (`~45–55%` of card mass):** Wide, dense, mostly opaque-core strips shaping the macro hairstyle volume and silhouette; curved slightly in cross-section (subtle V-shape or C-cupped 3-vertex width instead of dead-flat 2-vertex ribbons) so cards hold volume from side angles and avoid paper-thin disappearance.
   - **Tier 2 — Secondary Breakup Clumps (`~30–35%`):** Narrower, semi-transparent tapered clumps layered over Tier 1 to break up uniform silhouette rhythms, define locks, bangs, and partings.
   - **Tier 3 — Tertiary Flyaways & Transition Strands (`~10–20%`):** Ultra-sparse wispy cards placed along the hairline, temples, nape, and outer silhouette halo to dissolve harsh polygonal edges and catch rim backlighting.
2. **Hair Texture Atlas & Strip UV Discipline:**
   - Pack hair clump strips **strictly vertically from Top (Root) to Bottom (Tip)** across the `0–1` UV square (typically organized left-to-right from densest Tier-1 opaque clumps → medium Tier-2 breakup → sparse Tier-3 flyaways).
   - **Why Vertical Alignment Is Sacred:** Real-time anisotropic hair shaders (Marschner / Kajiya-Kay) orient specular shift along the UV **V-axis** (or Flow Map vector). Rotating a hair card strip `90°` sideways to squeeze packing space breaks anisotropic highlights instantly, creating blinding sideways plastic streaks!
   - **Essential Hair Card Map Set:** `Alpha / Opacity`, `Depth / Height` (drives subtle Pixel Depth Offset so cards softly intersect rather than hard-clip), `Root-to-Tip Gradient` (tints dark roots → sun-bleached tips + drives tip transparency), `Random Strand ID` (per-strand melanin/color breakup), `Ambient Occlusion` (crevice grounding), `Normal`, and **`Flow / Tangent Map`** (encodes curved fiber direction across the card so specular highlights bend realistically along curls and waves).
3. **Alpha-Test vs. Alpha-Blend vs. Dithered Masked (`DitherTemporalAA`):**

| Transparency Method | Visual Edge Quality | Sorting Artifacts | Performance / Overdraw | AAA Production Verdict |
| :--- | :--- | :--- | :--- | :--- |
| **Pure Alpha-Blend (`Translucent`)** | Smooth wispy strands | **CATASTROPHIC ("Sorting Hell"):** Overlapping curved hair cards render out-of-order relative to camera depth, causing back strands to pop in front of bangs and eyes! | Heavy pixel overdraw; disables deferred lighting/depth writes cleanly. | **Avoid for multi-layered 3D hair** (use only on a single outermost translucent fuzz pass if engine supports dual-pass hair sorting). |
| **Raw Alpha-Test (`Masked` Hard Clip)** | Harsh jagged aliased pixel edges ("crunchy lego hair"); clumps shimmer/pop at mip distances. | **Zero** (writes cleanly to depth buffer!). | Fast, full deferred lighting & shadow casting. | Acceptable only for ultra-low-spec mobile / stylized solid chunk hair (compensate with crisp tapered geometry tips). |
| **Dithered Masked (`DitherTemporalAA` in UE5 / Alpha-to-Coverage in MSAA)** | **Soft, wispy faux-translucency** reconstructed across frames by TAA / TSR / DLSS! | **Zero sorting artifacts** (full depth-buffer precision + crisp shadows!). | Near-opaque performance; minimal overdraw compared to translucency. | **Modern AAA Gold Standard** (paired with UE5 `Hair` Marschner Shading Model + `Pixel Depth Offset` + **Vertex-Color / Baked Scalp AO** transferred from a smooth head shell to unify shading normals across individual cards!). |

> **Principal Hair-Normal Trick (Killing "Cardy" Faceted Shading):** Raw polygon normals on scattered hair cards catch light in wildly different directions, screaming *"I am made of flat strips!"* Transfer smooth vertex normals from a sculpted solid helmet/hair-volume proxy mesh onto your hair card vertices (blended `50–80%` with local card normals), and bake/transfer vertex-color Ambient Occlusion darkening near the scalp. Instantly transforms flat polygonal strips into a cohesive, volumetric hair mass!

#### Strand-Based Groom (UE5 Groom / Alembic) & LOD Fallback
- For next-gen PC/Console hero characters (e.g., *MetaHuman*, *Black Myth: Wukong*, *Final Fantasy XVI*): author dense guide curves (`30,000–100,000+` strands) in Maya XGen, Ornatrix, Houdini, or Blender Hair Curves, exporting Alembic (`.abc`) with explicit attributes (`groom_root_uv`, `groom_width`, `groom_group_id`).
- **Mandatory Multi-Tier Groom LOD Chain:** Never ship strand-only hair without fallbacks!
  - `LOD 0–1 (0–4 m):` Full real-time Strands with GPU Niagara/XPBD simulation.
  - `LOD 2–3 (4–15 m):` **Hair Cards Fallback** (generated via UE5 Groom **Hair Card Generator** Dataflow graph or hand-authored cards matched to the exact silhouette) — cuts GPU rasterization cost by 70–85%.
  - `LOD 4+ (>15 m):` **Solid Helmet / Proxy Mesh** with baked normal/flow map (`500–1,200 tris`) — virtually zero shader overhead at crowd/far distances.

#### Real-Time Photorealistic Eyes (Two Distinct AAA Architectures + Shared Orbital Stack)
A single flat-textured sphere will *always* look like a dead plastic doll because real human eyes derive lifelike depth from **corneal refraction, recessed iris parallax, wet eyelid meniscus reflections, and orbital shadow occlusion**. Crucially, AAA production uses **two distinct, mutually exclusive eyeball architectures** depending on the engine—**never conflate them into one redundant mesh stack**:

```text
  [ARCHITECTURE A: DUAL-MESH PHYSICAL]      [ARCHITECTURE B: SINGLE-MESH OPAQUE SHADER]
  (Marmoset / Unity Custom / Legacy UE)     (UE5 `Eye` Shading Model / MetaHuman)

         Upper Eyelid (2-3 loop margin)            Upper Eyelid (2-3 loop margin)
       ~~~~~~~~~~~~~~~\\                         ~~~~~~~~~~~~~~~\\
                       \\ [S1] Tearline                          \\ [S1] Tearline
         [S2] EyeShell  \\ (Meniscus)              [S2] EyeShell  \\ (Meniscus)
         (AO Multiply)   | \                       (AO Multiply)   | \
                         |  \ [A2] SEPARATE                        |  \ [B1] ONE UNIFIED
      .---------.        |   | Transparent       .---------.       |   | OPAQUE EYEBALL
    /             \      |   | Cornea Dome     /             \     |   | (Outer Corneal
   | [A1] Inner    | [Concave| (IOR 1.336-    |  Single Opaque|    |   |  Contour; ZERO
   |  Sclera/Iris  |  Iris   |  1.376; risks  |  Sclera +     |    |   |  separate glass
   |  Mesh         |  Bowl)  |  sorting/clip) |  Cornea Mesh  |  <-+---+  cornea mesh!
    \             /      |  /                  \             /     |  /   Shader bends ray
      '---------'       // [S1] Lower            '---------'      //      via Iris Mask &
       ~~~~~~~~~~~~~~~//   Tearline +             ~~~~~~~~~~~~~~~//       Iris Distance!)
         Lower Eyelid      Caruncle                 Lower Eyelid
```

1. **Architecture A — Dual-Mesh Physical Layering (Marmoset Toolbag, Unity Custom Shaders, Legacy Multi-Mesh Setups like *A Boy and His Kite*):**
   - **`[A1]` Inner Sclera & Physically Concave Iris Bowl:** Spherical base (`~24 mm` realistic human diameter) with a physically recessed/concave depression behind the corneal plane and concentric radial UVs centered on the pupil (supporting shader pupil dilation).
   - **`[A2]` Separate Outer Transparent Cornea Dome:** An offset, translucent outer glass shell bulging asymmetrically forward with real-world corneal **Index of Refraction (`IOR 1.336 – 1.376`)** and near-zero roughness (`0.0–0.03`).
   - *Production Tradeoffs:* Intuitive to lookdev in offline/Marmoset viewports, **BUT** introduces translucent sorting hazards (especially behind eyeglasses or volumetric fog), extra translucent pixel overdraw, and strict **shared-pivot / identical `1.0` eye-bone weight sync** requirements (any slight misalignment causes cornea clipping during extreme eye darts).
2. **Architecture B — Single-Mesh Opaque Shader Parallax (UE5 `Eye` Shading Model / MetaHuman `M_EyeRefraction` — Modern UE AAA Standard):**
   - **`[B1]` Unified Single-Surface Opaque Eyeball Mesh:** One single **Opaque** mesh shaped with the *outer* anatomical corneal bulge—**NO separate transparent cornea dome mesh!**
   - **Virtual Corneal Refraction in Shader:** Unreal's specialized `Eye` Shading Model uses `Iris Mask`, `Iris Distance` (depth scale), and physical **cornea/aqueous humor IOR (`1.336 – 1.376`)** to bend the incoming camera view vector mathematically inside the pixel shader—offsetting the iris UVs to create convincing 3D liquid parallax, internal **iris caustics**, and a soft blurred **limbal ring transition** on a 100% opaque surface!
   - *Production Tradeoffs:* Completely eliminates translucent sorting glitches, glass-reflection blackness, and double-mesh overdraw while retaining deferred lighting fidelity; demands strict adherence to the shader's expected radial UV layout and corneal contour profile.
3. **Shared Supporting Orbital Meshes (Used With BOTH Architecture A & Architecture B):**
   - **`[S1]` Tearline Meniscus & Medial Caruncle Mesh:** A slender translucent ribbon tucked tightly along the upper and lower eyelid waterline intersections plus a separate pinkish **caruncle** mesh at the medial corner. Authored with near-zero roughness (`0.0–0.05`), crisp specular highlights, subtle SSS, and **Depth Fade / Pixel Depth Offset** for wet capillary blending.
   - **`[S2]` Ocular Occlusion (`EyeShell` / `EyeOcclusion`) Shadow Mesh:** A lightweight translucent multiply-blend curved shell seated directly inside the orbital socket over the eyeball front—faking soft upper-eyelid ambient occlusion, upper lash shadows, and wet sclera corner darkening dynamically without relying on noisy screen-space AO.
   - **Rig Sync Rule:** Under Architecture A, `[A1]` and `[A2]` MUST share the exact same geometric pivot and `1.0` eye-aim bone weight; under BOTH architectures, `[S1]` Tearline, eyelashes, and `[S2]` EyeShell follow eyelid-blink joints/blendshapes in lockstep so blinking never detaches the meniscus or clips the eyeball.

---

## 4. The Delicate Science of UVs & Texel Density

Bad UVs sabotage every stage downstream: they ruin normal-map bevels, create glaring dark seams at mip distance, waste 30% of VRAM, and force texture artists to fight pixel stair-stepping by hand.

### 4.1 Texel Density (TD) Mathematics & Priority Weighting

**Texel Density** measures how many texture pixels (texels) cover one real-world unit of 3D surface length—standardized across AAA studios (notably popularized by Leonardo Iezzi's *All You Need to Know About Texel Density* framework) in **`px/cm`** or **`px/m`** (`10.24 px/cm = 1024 px/m`):

$$\text{TD (px/cm)} = \frac{\text{Texture Resolution (px)} \times \text{UV Edge Length (0–1 space)}}{\text{3D World Edge Length (cm)}}$$

*Quick Sanity Check:* A `100 cm × 100 cm` (`1 m²`) flat square filling `100%` of a `1024×1024` texture has a TD of exactly **`10.24 px/cm` (`1024 px/m`)**; filling `100%` of a `2048×2048` texture gives **`20.48 px/cm`**.

#### Industry Character Texel Density Benchmark Table

| Platform / Camera Perspective | Baseline Character Body TD | Hero Face / Head Tile TD | Typical Texture Sheet Budget | Technical Rationale |
| :--- | :--- | :--- | :--- | :--- |
| **Cutscene / Digital Double (PC/Next-Gen)** | `10.24 – 20.48 px/cm` | `20.48 – 40.96 px/cm` | Multiple `4K` sets / UDIMs (`4K` Head + `4K` Torso/Arms + `2K` Hair/Eyes) | Extreme camera close-ups (macro pores, iris threads, fabric micro-weave) paired with tileable detail maps. |
| **FPS Viewmodel (Arms, Gloves, Weapon)** | `15.36 – 20.48+ px/cm` | N/A (3P body uses TPS budget) | Dedicated `2K–4K` 1P Arms + `2K–4K` Weapon | Occupies `30–50%` of screen pixels continuously at `15–40 cm` camera distance. |
| **AAA Third-Person Hero (TPS)** | `5.12 – 10.24 px/cm` | `10.24 – 20.48 px/cm` | `2–4` Material Sets at `2K` (or `4K` Head/Torso downscaled on consoles) | Balanced against `5.12–10.24 px/cm` environment TD so character stays crisp without VRAM bloat. |
| **Stylized / Tactical / MOBA (Top-Down)** | `2.56 – 5.12 px/cm` | `5.12 – 10.24 px/cm` | `1–2` sheets (`1K–2K` gameplay; separate `2K–4K` lobby showcase model) | Camera sits `8–18 m` away; bold hand-painted value contrast beats high-frequency micro-noise. |
| **Mobile / Crowds / Background NPCs** | `1.28 – 2.56 px/cm` | `2.56 – 5.12 px/cm` | Single `512×512` or `1024×1024` atlas (ASTC compressed) | Strict mobile memory bandwidth & thermal budgets. |

#### Deliberate Character UV Priority Weighting (Breaking Uniform TD on Purpose!)
While environment props demand uniform TD across walls and crates, **hero characters deliberately break uniform texel density** to invest pixels where the human eye actually looks:

| Character Anatomical / Gear Zone | TD Multiplier (vs. Body Baseline `1.0×`) | Rationale & Packing Rule |
| :--- | :--- | :--- |
| **Head, Face, Eyes & Mouth Exterior** | **`1.5× – 2.0×`** (often isolated on its own dedicated Head texture set!) | Primary focal zone in dialogue, portraits, kill-cams, and emotional acting. Zero tolerance for blurry lips or pixel-stepped eyelids. |
| **Hands, Forearms, Hero Weapon, Chest Crest/Emblem** | **`1.2× – 1.5×`** | Constantly close to camera during interactions, melee swings, aiming, and inspection animations. |
| **Upper Torso, Shoulders, Primary Jacket / Armor** | **`1.0×`** (Baseline) | Main mid-screen read zone; establishes baseline material resolution. |
| **Lower Legs, Trousers, Boots, Rear Cloak** | **`0.65× – 0.85×`** | Viewed obliquely or near bottom edge of viewport; safely absorbs modest scale-down to free space for upper body. |
| **Hidden / Occluded Zones** (boot soles, inner mouth bag, inside collars/pockets, undersides of belts/straps) | **`0.25× – 0.50×`** | Rarely seen directly; shrink heavily (keeping enough pixels to prevent solid black mip bleed) so hero islands grow larger! |

### 4.2 Mipmap Edge Padding Exact Pixel Table & Bleed Math

When a game engine renders a character at distance, GPU hardware swaps textures down a **Mipmap Chain** (halving width and height recursively: `2048 → 1024 → 512 → 256 → 128 → 64`) and samples neighboring texels using bilinear/trilinear/anisotropic filtering.

**Why Insufficient Padding Causes Ugly Dark / Colored Seam Bleeding:**
If UV islands sit tightly packed with only `2 px` gaps on a `2048` texture, by **Mip 3 (`256×256`)** every `8×8` block of original pixels has collapsed into **1 single pixel**. That single mip pixel averages the edge of your UV shell with the **empty black gutter (or an adjacent differently colored UV island)**! Suddenly, crisp brown leather seams glow with dark black or neon-blue zipper halos whenever the character walks 5 meters away from the camera!

#### Verified Polycount Standard Mipmap Edge Padding & Gutter Math Table

At **Mip Level $k$**, every single downsampled texel averages a **$2^k \times 2^k$** block of original Mip-0 pixels (`Mip 1 = 2×2`, `Mip 2 = 4×4`, `Mip 3 = 8×8`, `Mip 4 = 16×16`, `Mip 5 = 32×32`). Furthermore, because *two* adjacent UV islands dilate outward toward each other across a shared empty gap, **the geometric law is strictly:**

$$\text{Minimum Shell-to-Shell Gutter (px)} \ge 2 \times \text{Single-Side Dilation Padding (px)}$$

If two shells each require `16 px` of single-side padding, they MUST have at least **`32 px`** of total empty gutter separating them—otherwise both dilated borders collide at `8 px` inside a `16 px` gutter and bleed neighboring island colors across the seam!

| Target Texture Resolution | Polycount Standard Minimum Single-Side Padding (Bleed) | Mandatory Minimum Shell-to-Shell Gutter (`2×` Single-Side) | UV Tile Border Margin (Along `0–1` Edge) | Exact Mip Survival Before Adjacent-Shell Bleed ($2^k \times 2^k$ Block Math) |
| :--- | :--- | :--- | :--- | :--- |
| **`128 × 128`** | `2 px` | **`4 px`** | `2 px` | Clean through **Mip 1** (`2×2`); bleeds at Mip 2 (`4×4`) |
| **`256 × 256`** | **`2 px`** | **`4 px`** | `2 px` | Clean through **Mip 1** (`2×2`); bleeds at Mip 2 (`4×4`) |
| **`512 × 512`** | **`4 px`** | **`8 px`** | `4 px` | Clean through **Mip 2** (`4×4`); bleeds at Mip 3 (`8×8`) |
| **`1024 × 1024`** | **`8 px`** | **`16 px`** | `8 px` | Clean through **Mip 3** (`8×8`); bleeds at Mip 4 (`16×16`) |
| **`2048 × 2048`** | **`16 px`** *(tight pack floor: `8 px`/side)* | **`32 px`** *(tight pack floor: `16 px` total)* | `16 px` *(floor: `8 px`)* | `16 px`/side (`32 px` gutter) clean through **Mip 4** (`16×16`); `8 px`/side (`16 px` gutter) clean through **Mip 3** (`8×8`), bleeds at Mip 4 |
| **`4096 × 4096`** | **`32 px`** *(tight pack floor: `16 px`/side)* | **`64 px`** *(tight pack floor: `32 px` total)* | `32 px` *(floor: `16 px`)* | `32 px`/side (`64 px` gutter) clean through **Mip 5** (`32×32`); `16 px`/side (`32 px` gutter) clean through **Mip 4** (`16×16`) |
| **`8192 × 8192`** | **`64 px`** *(tight pack floor: `32 px`/side)* | **`128 px`** *(tight pack floor: `64 px` total)* | `64 px` *(floor: `32 px`)* | `64 px`/side (`128 px` gutter) clean through **Mip 6** (`64×64`); `32 px`/side (`64 px` gutter) clean through **Mip 5** (`32×32`) |

> **Two Non-Negotiable Padding Rules:**
> 1. **Gutter Space Must Pre-Exist in Your UV Pack (Mind Your Packer's Setting!):** Check whether your UV packer's "Padding" input specifies **total shell-to-shell gutter** (e.g., Maya `Layout UV → Shell Padding` / Blender `UV Pack Islands Margin`) or **single-side radius**! To survive cleanly through Mip 4 on a `2048` texture (`16 px` per side), enforce **`32 px` total shell-to-shell gutter** (or at absolute tight-packing minimum, `16 px` total gutter = `8 px` per side, surviving safely through Mip 3 [`256×256`]).
> 2. **Export with Infinite / Extreme Dilation (Never Black Void):** In Substance Painter (`Dilation Infinite`) and Marmoset Toolbag (`Padding: Extreme`), flood the entire empty UV background with extended border pixels rather than leaving black `(0,0,0)` gutters. Infinite dilation stops dark background bleed completely while the pre-packed gutter guarantees adjacent shells don't collide prematurely!

### 4.3 Straightening UV Strips & Controlling Distortion Budgets

Curved tubular or banded UV islands—**belts, armor rims, trouser legs, boot collars, sleeves, cape hems, zippers, and hair cards**—create two severe problems when left arched across the `0–1` UV grid:
1. **Pixel Stair-Stepping (Aliasing):** Diagonal stitches, hard-surface bevels, and fabric stripes cut across square pixel grids at `30°–45°`, producing jagged sawtooth edges that shimmer in motion and break normal-map bevels.
2. **Packing Waste:** Curved banana-shaped shells leave massive dead void triangles, slashing UV packing efficiency from **`78–85%`** down to **`55–65%`**.

**Straightening Discipline & Distortion Limits:**
- **Rectilinearize (`Straighten UVs` / `Follow Active Quads` / RizomUV `Align`):** Flatten rectangular belts, cylindrical sleeves/legs, armor trims, and hair strips into crisp horizontal or vertical pixel-aligned rectangles.
- **Keep Grain & Direction Consistent:** Orient all cloth shells vertically (`+V` = Up on character) so directional weave, gravity-dripping dirt, rain streaks, and anisotropic shaders behave uniformly across seams.
- **Distortion Tolerance Budget:**
  - **Hero Face & Patterned Woven Fabrics (plaid, pinstripes, chainmail):** Strictly **`< 5% – 8%`** area/angle distortion (inspect with high-res numbered checkerboard—squares must stay square!). Do *not* forcefully square-off a round organic face or flared skirt hem if it stretches patterns visibly.
  - **Leather Straps, Solid Metal Trims, Piping & Cylindrical Collars:** Up to **`10% – 15%`** micro-stretch is happily tolerated in exchange for razor-sharp, zero-aliasing horizontal bevels and stitches.

### 4.4 The Golden Normal-Map Rule: Hard Edges ↔ UV Seams

Every technical artist drills this law into character teams on Day 1—violating it ruins more normal bakes than any other mistake in 3D game art:

> **THE GOLDEN LAW:** **Every Hard Edge (smoothing group split / sharp edge) MUST have a corresponding UV Seam + Padding. However, NOT every UV Seam requires a Hard Edge!**

#### Why This Math Is Absolute
When you mark a low-poly edge as **Hard** (e.g., a `90°` armor corner), the two adjacent triangles get **divergent vertex normals** pointing `90°` apart.
- **If those two faces share a continuous welded UV edge (`Hard Edge + NO UV Seam`):** The baker's tangent-space projection tries to encode *two contradictory shading corrections* into the **exact same row of texels** along the shared UV edge—and GPU bilinear filtering blurs them together! Result: an unfixable **dark/bright hairline ridge (seam artifact)** permanently burned into every hard edge, worsening drastically at lower mipmaps.
- **If you split the UVs along every Hard Edge (`Hard Edge + UV Seam + Padding`):** Each side owns its own isolated pixel border + edge dilation, letting the normal map store clean, flat gradients (`~[128, 128, 255]`) across each face with **zero shading error and better BC5 compression**!
- **Conversely, why `Soft Edge + UV Seam` IS Completely Valid:** On organic character skin (e.g., seam hidden down the back of an arm, inner leg, or behind the ear), keeping the vertex normals **Smooth/Soft** across the UV seam works seamlessly under synchronized **MikkTSpace** baking! Never gratuitously harden organic UV seams—every hard edge **duplicates vertices in the GPU vertex buffer** (increasing runtime vertex processing & skinning cost) and adds visible specular breaks on skin.

| Low-Poly Edge State | UV Seam Present? | Baking & Engine Result | Where to Use |
| :--- | :--- | :--- | :--- |
| **Hard Edge** (`>60°–75°` angle) | **NO UV Seam** | **FATAL ARTIFACT:** Black/bright seam ridges, broken normal bevels, worsening at mip distance. | **NEVER. Strictly forbidden.** |
| **Hard Edge** (`>60°–75°` angle) | **YES + Padding** | **PRISTINE:** Flat low-gradient normal maps, ultra-clean BC5 compression, zero gradient banding. | Hard-surface armor plates, metallic crates, sharp mechanical folds, rigid accessories. |
| **Soft (Smooth) Edge** | **YES + Padding** | **VALID (MikkTSpace Synced):** Seamless shading across organic UV splits without extra normal-split seams. | Hidden organic seams (inner leg, underarm, rear scalp/neck, side torso). |
| **Soft (Smooth) Edge** | **NO UV Seam** | **OPTIMAL:** Lowest GPU vertex count; continuous tangent frame. | Interior organic body, face, curved clothing panels. |

### 4.5 Mirrored / Stacked UVs & Overlapping Offset Discipline

To push higher texel density on symmetrical gear (**boots, shin guards, gauntlets, pauldrons, straps, buckles, buttons, inner teeth**), AAA character artists mirror or stack identical UV shells on top of one another—reclaiming **`25% – 45%`** UV space.

- **MANDATORY PRE-BAKE OFFSET RULE (`+1.0 U` Shift):**
  - **NEVER bake with two overlapping UV islands both sitting inside the `0–1` UV square!** Both meshes will project contradictory normal/AO rays onto the exact same texels simultaneously, creating black splotches, reversed shadows, and garbled curvature maps.
  - **The Exact Fix:** Before exporting the low-poly mesh to your baker, select every mirrored/stacked duplicate shell (e.g., Right Boot, Right Gauntlet, duplicate pouches) and translate their UVs by **exactly `+1.0` in U** (placing them cleanly in the `1.0 – 2.0` UV tile while leaving them untouched on the 3D mesh!).
  - **Why It Works Seamlessly:** Bakers (Substance Painter, Marmoset Toolbag) restrict baking strictly to the primary `0–1` tile—ignoring the `+1.0 U` duplicates completely while keeping their geometry present to cast realistic world-space AO if desired. Once imported into Unreal/Unity, UV texture wrapping (`Wrap/Repeat` mode) automatically maps `U = 1.0–2.0` straight back onto the `0–1` texture with **zero extra runtime cost!**
- **Artistic & Tangent-Space Caveats for Mirroring:**
  - **Avoid Center-Line Seam on Realistic Faces/Chests:** Mirroring down the nose or sternum creates an artificial "Rorschach butterfly" symmetry in skin pores/scars and risks subtle specular seam artifacts across the center mirror plane if normals aren't perfectly perpendicular to the symmetry plane. Mirror hands/feet/boots/symmetric hardware, keep hero faces and asymmetric battle-damaged armor unique.
  - **Check Mirrored Tangent Handedness:** Under MikkTSpace, mirrored shells flip bitangent handedness (`Tangent.w = -1`). Always verify mirrored normal maps directly inside your target game engine (not just Maya/Blender viewport) to ensure seams remain invisible under grazing directional lights.

### 4.6 UDIM Virtual Texturing vs. Multi-Material Single-Tile Architecture

| Architecture Dimension | Multi-Material Single-Tile (`0–1` per Material Slot) | UDIM Streaming Virtual Texturing (SVT — e.g., `1001–1004` on 1 Material) |
| :--- | :--- | :--- |
| **Draw Calls** | **Higher:** `1` draw call per material section per render pass (e.g., Head + Body + Armor + Hair + Eyes = `5` draw calls/character + shadow passes). Bottlenecks CPU in crowds (`50+` characters). | **Lower:** Consolidates multiple tiles into **1 material slot / 1 draw call** for the unified body surface. |
| **VRAM & Streaming Efficiency** | **All-or-Nothing per Slot:** Full mip maps for each assigned material stay loaded whenever the character is in view. | **Tile-Level Paging:** Only visible UDIM screen-space tiles and required mip pages stream into the GPU Virtual Texture pool—massive VRAM win for `4K` hero cinematic assets. |
| **Shading Model Flexibility** | **MAXIMUM:** Assign distinct GPU Shading Models per slot effortlessly (`Subsurface Profile` for Head/Skin, `Eye` for Eyes, `Hair` for Hair, `Default Lit` for Armor, `Cloth` for Velvet/Silk). | **LIMITED:** Entire UDIM mesh shares a single shader graph; mixing specialized shading models (Eyes, Hair, SSS Skin) inside one UDIM material requires expensive shader branching or Substrate layering—so AAA pipelines STILL split **Hair & Eyes** onto separate lightweight slots even when using UDIMs for body/clothes! |
| **Live-Service Modular Skins** | **IDEAL:** Swap boots, jackets, helmets, or torso cosmetics independently without re-authoring or re-packing the entire character sheet. | **RIGID:** Best for unified, non-modular hero story characters (e.g., narrative single-player protagonists). |
| **Platform Compatibility** | **Universal** (Mobile, Switch, Console, PC, VR). | **PC / Current-Gen Console First** (higher feedback-pass GPU overhead and occasional fast-camera-cut mip pop on low-spec hardware/mobile). |

---

## 5. The Delicate Science of Baking

Baking is a **mathematical coordinate-space contract** between your 3D DCC, your baker, and your game engine's pixel shader. If a single checkbox disagrees across that chain, your flawless high-poly sculpt turns into faceted plastic with glowing seams.

### 5.1 MikkTSpace Synchronized Tangent Basis & OpenGL (+Y) vs. DirectX (-Y) Matrix

Historically, Maya, 3ds Max, Blender, and engines each used incompatible proprietary tangent math—forcing artists to over-segment low-poly meshes with endless support loops to hide shading gradients. **MikkTSpace** (authored by Morten S. Mikkelsen) standardized tangent-space basis calculation across the industry so that a low-poly mesh baked in Substance/Marmoset renders with **zero shading mismatch** inside Unreal/Unity—**provided three parameters are locked in sync**:

1. **Identical Triangulation** (explicitly triangulate before baking AND export that exact mesh to engine).
2. **Identical Bitangent / Binormal Calculation Mode** (**Per-Fragment** in pixel shader vs **Per-Vertex** interpolated from vertex shader).
3. **Identical Normal Map Green-Channel (Y-Axis) Polarity** (**OpenGL `+Y` Up** vs **DirectX `-Y` Down**).

#### Master Cross-Application MikkTSpace & Normal Polarity Verification Matrix

| Application / Game Engine | Tangent Basis Algorithm | Bitangent (Binormal) Computation | Native Normal Map Green Channel (`Y`) | Exact Pipeline Configuration Rule |
| :--- | :--- | :--- | :--- | :--- |
| **Unreal Engine 4 & 5** | **MikkTSpace** (Native) | **Per-Fragment (Pixel Shader):** `cross(N, T) * T.w` | **DirectX (`-Y` Down)** | Import FBX with `Import Normals` (recompute MikkTSpace tangents on import, or verify matched MikkTSpace export). Normal texture: `Compression = Normalmap (BC5)`, `sRGB = OFF`. If an OpenGL map is mistakenly imported, toggle **`Flip Green Channel = True`** inside UE Texture Editor! |
| **Unity (Built-in & URP)** | **MikkTSpace** (Unity 5.3+) | **Per-Vertex** (Interpolated to fragment) | **OpenGL (`+Y` Up)** | In Substance Painter: **`Compute tangent space per fragment = OFF`**, Format = **OpenGL**. In Marmoset: Tangent Space = **Unity**. |
| **Unity HDRP** | **MikkTSpace** | **Per-Fragment** (Pixel Shader) | **OpenGL (`+Y` Up)** | Per Adobe Substance 3D docs: **`Compute tangent space per fragment = ON`**, Format = **OpenGL**. |
| **Substance 3D Painter** | **MikkTSpace** | Configurable (`Compute tangent space per fragment`) | Configurable (**DirectX** or **OpenGL**) | **For UE4/UE5:** `Compute tangent space per fragment = CHECKED (ON)`, Normal Format = **DirectX** (or match export preset). **Must re-bake if toggled later!** |
| **Marmoset Toolbag 4/5** | **Mikk / xNormal**, Unity, Maya, Max | **Per-Fragment** when set to `Mikk / xNormal` | **Defaults to OpenGL (`+Y`)** in BOTH Baker & Material Viewport | Set Low-Poly Mesh `Tangent Space = Mikk / xNormal` for UE4/UE5. **Two Separate `Flip Y` Toggles:** (1) In **Bake Project → Normal output**, enable **`Flip Y`** to bake **DirectX (`-Y`)** maps for Unreal Engine (leave OFF for OpenGL/Unity); (2) Because Toolbag's **Material viewport** also natively expects OpenGL (`+Y`), whenever previewing a baked DirectX (`-Y`) normal map inside Toolbag, you MUST *also* check **`Flip Y`** on the Material's Normal Map input slot (otherwise raised details preview inverted inside Toolbag!). |
| **Blender (3.x / 4.x)** | **MikkTSpace** (Native) | Per-Fragment (Cycles/EEVEE) | **OpenGL (`+Y` Up)** | Export FBX explicitly triangulated (`Triangulate` modifier w/ `Keep Normals`), omit tangents if letting UE/Substance calculate MikkTSpace uniformly. |
| **Godot 4 / glTF 2.0 Spec** | **MikkTSpace** (Mandated by glTF spec) | Per-Fragment | **OpenGL (`+Y` Up)** | Export glTF/GLB triangulated with OpenGL `+Y` normals. |

> **Visual 2-Second Sanity Check for Inverted Green Channel (`Y` Flip Bug):** Inspect your character's normal map in 2D space. Look at a convex bump (like a round button, nostril, or raised belt ridge):
> - **OpenGL (`+Y`):** Bright **mint-green** highlight sits on the **TOP** edge of the bump; magenta/purple sits on the bottom.
> - **DirectX (`-Y`):** Bright **mint-green** highlight sits on the **BOTTOM** edge of the bump; magenta/purple sits on the top.
> In-engine, an inverted green channel makes raised armor rivets look like stamped dimples and lights wrinkles upside-down!

### 5.2 Cage Extrusion, Ray Distance, Skew Fixing & Waviness Elimination

#### 1. Why You MUST Bake with an Averaged Projection Cage (Never Un-Averaged Hard Edges!)
When baking with raw **un-averaged vertex normals** on a hard-edged low-poly mesh, projection rays shoot outward along the split face normals—**ripping open a `90°` triangular blind spot at every hard corner** where no rays strike the high-poly bevel at all!
- **The Fix:** Always bake using an **Averaged Smooth Projection Cage** (Marmoset Toolbag smooth cage envelope via `Min/Max Offset` + `Paint Offset` brush; Substance Painter `Average Normals = ON` or explicit custom cage mesh with identical vertex count/order). The cage averages projection directions continuously across hard edges so rays capture 100% of the high-poly corner bevel, while STILL encoding the baked normal relative to the low-poly mesh's actual hard-edge vertex normals!
- **Cage Sizing Rule:** Push the cage outward *just* enough to fully encapsulate the high-poly silhouette without intersecting neighboring parts (e.g., between fingers, behind ears, inside belt straps). Use **Marmoset `Paint Offset`** locally to pull tight cages in around fingertips while pushing them out over protruding shoulder spikes.

#### 2. Fixing Skewed Normal Details (Ovals Instead of Round Bolts/Rivets)
Averaged cage normals bend diagonally near corners and cylinder caps. When those tilted rays strike a flat high-poly bolt, circular cutout, or panel seam sitting near a corner, the detail projects **stretched, smeared, or tilted sideways ("skewed")**.

**The 3 AAA Skew-Elimination Workflows:**
1. **Marmoset Toolbag `Paint Skew` (Fastest Production Standard):** Switch to the Bake Group's `Paint Skew` brush and paint **black** directly over skewed rivets, vents, and belt holes. Painting black overrides the averaged cage ray vector locally, forcing rays perpendicular (`90°`) to the polygon face—instantly snapping oval-smeared bolts back into laser-crisp circles without adding a single triangle!
2. **Temporary Skewmesh Technique (For Substance / xNormal Pipelines):** Duplicate your low-poly mesh, insert temporary supporting edge loops tightly around flat faces containing bolts/details (forcing vertex normals straight perpendicular across the flat plane), **bake using this dense skewmesh**, and then **discard the skewmesh** and apply the baked normal map back onto the original clean low-poly! *(Micro-Caveat: Only valid on planar/flat regions where removing the support loops does not alter the low-poly's underlying smooth shading gradient; never use on smooth curved organic cylinders where removing loops alters vertex normals!)*
3. **Permanent Low-Poly Support Chamfers:** On hero curved silhouettes (armor breastplates, helmet visors), spend a real low-poly bevel loop (`1` chamfer segment) rather than forcing a raw `90°` hard edge—simultaneously fixing silhouette faceting, ray skew, and grazing Fresnel reflections.

#### 3. Eliminating Cylindrical Waviness
Baking a circular high-poly scope, bracer, or rifle barrel with crisp circumferential grooves onto a low-segment cylinder (`12–16` sides) produces **undulating wavy stripes** along the cylinder rim because the faceted low-poly chord cuts *inside* the circular high-poly arc, altering ray angles at every segment edge.
- **Fixes Ranked by Effectiveness:**
  1. **Match Cylinder Density to Silhouette Importance:** Hero close-up cylinders (FPS forearms/scopes/gauntlet cuffs) need `20–32` sides; never starve a focal cylinder to `8` sides and expect normal maps to fix waviness.
  2. **Add Tight End-Cap Support Loops:** Place an edge ring close to cylindrical end-caps/bevel bands to flatten cage ray divergence before it reaches the cap normal transition.
  3. **Paint Skew / Straighten End-Cap Rays:** In Marmoset, paint zero-skew on the cylinder wall bands so rays cast radially straight outward instead of leaning toward the cap.
  4. **Project From Slightly Larger Cylinder Diameter (Silhouette Matching):** Size your low-poly cylinder vertices so edge midpoints and vertices split the error around the high-poly radius rather than sitting completely inside it.

### 5.3 Match-by-Name (`_high` / `_low`) vs. Explode Baking & Animated-Part Isolation

Old-school "Explode Baking" (keyframing every strap, pouch, helmet, and arm flying apart across Frame 0 → Frame 10) is slow, error-prone, and **95% obsolete** for normal/curvature baking thanks to **Match-by-Name Bake Groups**:

- **Match-by-Name Naming Discipline:**
  - Append exact, case-sensitive suffixes to every distinct sub-mesh pair: e.g., `hero_torso_low` ↔ `hero_torso_high`, `hero_pauldron_L_low` ↔ `hero_pauldron_L_high`, `hero_pouch_01_low` ↔ `hero_pouch_01_high`.
  - In **Substance Painter** (`Match: By Mesh Name`) and **Marmoset Toolbag** (`Quick Loader` auto-groups `_low`/`_high`), rays from `pauldron_L_low` ONLY intersect `pauldron_L_high`—eliminating 100% of ray bleed between touching armor plates, straps, holsters, and weapons *without moving a single vertex*!
- **THE ANIMATED-PART AMBIENT OCCLUSION ISOLATION RULE (Critical Anti-Disaster Gate!):**
  - While Match-by-Name isolates Normal/Curvature rays automatically, **Ambient Occlusion (AO)** often defaults to *"Always / Scene-Wide"* so parts cast grounding contact shadows onto each other.
  - **The Trap:** If you bake Scene-Wide AO with a holstered sword pressed against the thigh, hinged armor flaps resting over the belt, closed/half-closed eyelids, or arms resting near the ribs, the baker burns a **permanent pitch-black shadow scar** directly onto the character's skin and clothing! The moment the player draws the sword, lifts an arm, opens the eyes wide, or runs (bouncing the pouch), an ugly jet-black silhouette tattoo stays frozen underneath!
  - **Principal AO Architecture:**
    1. **Isolate All Animated, Removable, & Hinged Parts Into Separate AO Ignore-Groups:** Holstered weapons, removable helmets/masks, hinged pouches/tassets, floating capes, **upper/lower eyelids** (or bake eyelids open in neutral rest!), **teeth/tongue/inner mouth**, and **adjacent fingers** (`Ignore Groups` ON in Marmoset / `Self Occlusion: Only Same Mesh Name` in Substance).
    2. **Composite Controlled Contact AO Manually:** Bake a **100% clean Local Self-AO** (`Only Same Mesh Name`) for moving joints/weapons, and a subtle **Scene AO** only for permanently welded static seams (collar-to-jacket, sewn pockets, riveted plates)—blending them non-destructively in Substance Painter so dynamic moving gear relies on real-time engine **Capsule Shadows / SSAO / Lumen / RTAO** instead of baked dark scars!

### 5.4 The Complete Production Bake Map Stack (8 Essential Maps)

| # | Bake Map | Bit Depth & Sampling Spec | Primary Production Purpose | Principal Micro-Rule / Engine Hook |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **Tangent-Space Normal** | Bake **`16-bit`** PNG/TGA/EXR at **`2×` resolution** (e.g., `4K→2K`, `16×–64×` AA); export **`8-bit Dithered`** (or `16-bit` for hero close-ups) | Primary surface lighting & curvature redirection. | **Never export raw un-dithered 8-bit normal maps!** Smooth gradients across human cheeks/curved armor step into ugly contour banding under BC5 compression; Substance **8-bit Dithering** breaks banding cleanly at half the memory cost of 16-bit. |
| **2** | **World-Space Normal (WSN)** | `16-bit` (internal baker map, not shipped to engine) | Drives directional generators in Substance (top-down dust, rain streaks, sun-bleaching, stylized zenith lighting). | Always keep character upright in standard bind orientation (`+Z` Up UE / `+Y` Up Maya/Unity) during bake so top-down masks align cleanly. |
| **3** | **Ambient Occlusion (AO)** | `16-bit` internal → `8-bit` packed into **ORM Red channel** (`Cosine` distribution, `256–512` rays) | Grounding indirect/sky occlusion in deep folds, cavities, and sewn seams. | **NEVER bake AO into PBR Albedo (Base Color)!** Multiplying AO into Albedo unnaturally blackens creases even under direct noon sunlight/flashlights. Plug AO solely into the engine's **Ambient Occlusion** input (which modulates *indirect* light only!). *(Exception: Hand-painted/stylized non-PBR workflows where AO seeds hue-shifted crevice color.)* |
| **4** | **Curvature** | `16-bit` (`Sobel` / `Ray-traced high-poly`) | Isolates convex edges (scratches, chipped paint, shiny skin highlights) and concave crevices (grime, sweat, blood, tarnish). | Always bake high-poly ray-traced curvature (not low-poly-normal-derived) so clean smooth curves don't inherit low-poly triangle seams! |
| **5** | **Bent Normals** | `16-bit` Tangent-Space (`Cosine` distribution, **EXACT same Max Occluder Distance as AO!**) | Stores average *unoccluded* sky direction per texel; drives **Specular / Reflection Occlusion** and prevents light-leaking in armpits, nostrils, and deep armor crevices. | In **Unreal Engine 5**, pipe into the Material **`BentNormal` Custom Output** node *together with* the matching **AO** map plugged into `Ambient Occlusion`. UE intersects the specular cone with the unoccluded Bent Normal cone to extinguish fake floating specular highlights inside dark crevices! |
| **6** | **Thickness** | `16-bit` inverted-ray bake (`Cosine` distribution, `Self-Occlusion: Same Mesh Name`) | Maps physical thinness of geometry (ears, nasal alae, nostrils, eyelids, fingers, thin sheer fabric). | Essential driver for **Subsurface Scattering (SSS) Opacity / Scatter Radius Masks** so sunlit ears and fingertips glow warmly red-orange without turning the entire skull into glowing wax! |
| **7** | **Position (Object-Space)** | `16-bit` (internal baker map, RGB = XYZ bounds) | Drives vertical bottom-to-top grounding gradients (muddy boots → clean shoulders, Riot-style dark-feet-to-bright-head value hierarchy). | Normalized per-character bounding box (not per-mesh part) so gradients sweep seamlessly across modular body & outfit pieces! |
| **8** | **Color ID / Material ID** | `8-bit` flat un-antialiased (or `Vertex Color` / `Material Color` source) | Instant zero-bleed smart-material isolation across `10–30+` sub-materials (brass buckles, waxed leather, wool coat, skin, cloth stitches). | Disable anti-aliasing or use strict ID tolerance (`0.05`) in Substance Mask-by-Color to prevent fuzzy 1-pixel rainbow halos at material borders! |

---

## 6. Texturing, Channel Packing & Real-Time Lookdev

A character texture is **not a painting**—it is a suite of **calibrated optical data maps** feeding a real-time shader under unpredictable dynamic lighting rigs (noon sun, moonlight, neon indoor bounce, flashlight cones).

### 6.1 Physically Based Rendering (PBR) Calibration Laws

Grounded in measured optical reflectance standards (*Adobe Substance 3D PBR Guide*, *Unreal Engine PBR Docs*, *Marmoset PBR Theory*):

#### 1. Albedo (Base Color) Reflectance Clamping Table

| Material Category | Valid sRGB Range (`0–255`) | Approximate Linear Reflectance (`0.0–1.0`) | Fatal Violation & Engine Consequence |
| :--- | :--- | :--- | :--- |
| **Darkest Real Dielectrics** (Charcoal, Fresh Asphalt, Jet-Black Velvet/Cloth) | **`30 – 50` sRGB** *(safe studio floor: **`45–50` sRGB**)* | `0.02 – 0.04` (4% reflectance) | Painting `0–20` sRGB swallows 100% of diffuse light—turning black tactical gear into featureless unlit void holes that lose all fold detail in shadows! |
| **Typical Mid-Value Dielectrics** (Skin, Leather, Denim, Wood, Stone) | **`60 – 195` sRGB** (Human skin typically `~110–215` depending on melanin) | `0.05 – 0.55` | Over-saturating skin/cloth (`>75%` saturation) clips bright lights into neon plastic under ACES Filmic tonemapping. |
| **Brightest Real Dielectrics** (Fresh Snow, Pure White Chalk, Bleached Linen) | **`220 – 240` sRGB** (**NEVER `> 240`!**) | `0.72 – 0.85` (85% ceiling) | Painting `255,255,255` violates energy conservation, blowing out HDR exposure, erasing specular highlight separation, and causing bloom artifacts! |
| **Raw Conductors / Metals** (Iron, Steel, Brass, Gold, Silver, Chrome) | **`180 – 250` sRGB** *(Iron ~196; Gold ~255,215,140; Copper ~250,190,165; Silver ~250,248,245)* | `0.50 – 0.98` (Base Color encodes F0 specular reflectance!) | Darkening raw metal albedo down to `60` sRGB turns bare steel into greasy black rubber; control dark iron primarily via **Roughness** & **Oxide/Dirt dielectric overlays** instead! |

- **Zero Baked Lighting Mandate:** Photorealistic PBR Base Color MUST contain **zero directional highlights, zero baked shadows, and zero painted AO**. Audit every final texture using Substance Painter's built-in **`PBR Validate`** filter and Unreal Engine's **`Buffer Visualization → Base Color`** mode before Lookdev sign-off.

#### 2. Metallic Binary Discipline
- Real-world matter is either a **Dielectric (`Metallic = 0.0`)** or a **Conductor (`Metallic = 1.0`)**.
- **NEVER paint grey metallic values (`0.25 – 0.75`)** across entire surfaces (like "dusty iron" or "semi-metallic leather")—intermediate metallic values corrupt Fresnel F0 calculations and look like slimy iridescent oil-slick plastic!
- **How Real Dirty/Rusted Metal Works:** Keep exposed bare metal strictly at **`1.0`** and layer rust, paint chips, oil film, or dust strictly at **`0.0`**, allowing grey transition values *only* across `1–2 px` anti-aliased edges between bare metal and dielectric coating.

#### 3. Roughness Storytelling (The #1 Realism Driver)
Principals routinely spend **60% of their texturing effort on the Roughness map** while juniors spend 90% on Albedo. Under physically based grazing Fresnel lighting, **roughness contrast carries 80% of material believability**:
- **Zonal Human Skin Roughness (Never Uniform Matte Skin!):**
  - *Oily T-Zone (Forehead center, nose tip/bridge, chin crease, nasolabial folds):* **`0.32 – 0.42`** (sharp specular catchlights).
  - *Cheeks, Jawline, Neck & Forearms:* **`0.48 – 0.62`** (softer vellus-hair peach-fuzz scatter).
  - *Wet Lips & Eyelid Waterline:* **`0.18 – 0.30`** (moist sheen).
  - *Calloused Palms / Dry Knuckles / Scabs:* **`0.65 – 0.80`**.
- **Wear-Driven Material Roughness Contrast:**
  - *Worn Leather:* Creases and scuff marks are **rougher/matte** (`0.65–0.80`), while friction-rubbed high points (elbows, belt edges, strap bends) polish **smoother/glossier** (`0.30–0.45`)!
  - *Painted Armor:* Matte chipped paint (`0.55–0.70`) contrasting against crisp exposed glossy steel scratches (`0.20–0.35`) and matte dusty recessed bolts (`0.80–0.92`).

### 6.2 Stylized PBR, Hand-Painted & Anime NPR Character Pipelines

1. **Riot Games / Stylized Hand-Painted Hierarchy (*League of Legends* "Areas of Focus vs. Rest" / "So Much Detail" Art Philosophy):**
   - **Baked Top-Down Value Gradient:** Drawing on Riot's widely cited *League of Legends* character art guidance (dev blogs and GDC talks emphasizing focal hierarchy rather than uniform micro-detail), blend your baked **Position** (vertical Z/Y gradient), **World-Space Normal** (+Up mask), and **Bent Normal / AO** into Base Color to anchor the character visually: **darkest, lowest-contrast values at the feet/boots** → **mid-values at torso/hips** → **brightest, highest-contrast focal zone at the face, shoulders, chest crest, and weapon!**
   - **Hue-Shifted Shadows & Cavity Tinting:** Never darken stylized crevices toward pure black or muddy grey—shift shadow hues warmer (deep crimson/umber in skin crevices) or cooler (deep indigo/violet in metal/cloth folds) using baked AO and Curvature cavity masks.
   - **Crisp Curvature Edge Accents:** Multiply/Screen baked convex Curvature subtly (`10–25%`) to pop stylized silhouettes cleanly from top-down or mid-range cameras without needing harsh photorealistic specular noise.
2. **HoYoverse / Modern Anime NPR Pipeline (*Genshin Impact*, *Honkai: Star Rail*, *Zenless Zone Zero*):**
   - **Custom Edited / Transferred Face Vertex Normals:** Standard anatomical facial normals cast harsh, ugly realistic shadows across the nose bridge and cheekbones when cel-shaded. Artists transfer smooth vertex normals from an **ovoid / simplified ellipsoid proxy mesh** onto the face vertices (using Maya `Transfer Attributes` / Blender `Data Transfer` / custom normal editing scripts), creating clean, painterly anime lighting planes across 360° camera rotation.
   - **Signed Distance Field (SDF) Face Shadow Maps:** To achieve iconic, razor-crisp anime nose and cheek shadows that sweep artfully across the face as lights rotate without low-poly geometry glitches, artists bake or paint a **2D SDF Face Shadow Texture** storing progressive shadow thresholds across light yaw angles. The shader compares the horizontal light direction `dot(LightDir, HeadRight/Forward)` against the SDF threshold (mirroring U for left vs right light angles; see **Chapter 1** for exact shader math & encoding conventions) to snap crisp, art-directed cel shadow lines dynamically!
   - **`_LightMap` RGBA Channel Packing & Inverted-Hull Outlines:** Aligning with HoYoverse's documented NPR LightMap convention (Chapter 1 — noting minor title-specific channel adjustments across *Genshin Impact*, *Honkai: Star Rail*, and *Zenless Zone Zero*), pack linear NPR shading masks into a single RGBA `_LightMap`: **`R = Metallic / Specular Reflection Intensity`**, **`G = Shadow AO / Ramp Threshold`**, **`B = Specular Sharpness / Highlight Mask`**, and **`A = Material / Ramp Row ID`** (indexing distinct skin, silk, leather, and metal rows in the 2D Shadow Ramp texture). For **inverted-hull backface outlines**, bake **smooth averaged vertex normals into Vertex Color RGB** (so extruded outline shells expand cleanly without cracking open at hard UV/edge splits!) and encode **per-zone outline thickness bias in Vertex Color Alpha** (thin `0.2` on delicate eyelids/lips, bold `0.8–1.0` on outer cape/hair silhouettes).
3. **Tileable Micro-Detail Normal & Roughness Maps (Zero-VRAM-Bloat Close-Up Fidelity):**
   - Rather than upgrading a character's base torso sheet from `2K` to `8K` (`16×` VRAM!) just to see denim twill weave or skin pores in cutscenes, blend small `256×256` or `512×512` **tileable Detail Normal + Detail Roughness maps** tiled `20×–60×` across UVs, masked per material zone via a lightweight `512×512` **Detail ID Mask** (Channel R = Skin Pores, G = Cotton Twill, B = Fine Leather Grain, A = Brushed Steel), faded out smoothly beyond `3–5 m` camera distance to prevent mip shimmering!

### 6.3 Channel Packing, Color Space Flags & GPU Block Compression Science

#### Standard PBR Channel Packing Layouts
Packing 3 single-channel greyscale masks into a single RGB texture slashes texture fetches (`3` sampler calls → `1`) and cuts VRAM footprint by `66%`:

| Packing Standard | Red (`R`) | Green (`G`) | Blue (`B`) | Alpha (`A` — Optional) | Primary Ecosystem & BC1 Verdict |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`ORM` (AAA Unreal Standard)** | **Ambient Occlusion** | **Roughness** *(6-bit BC1!)* | **Metallic** | *(Avoid! Keeps BC1 half-size)* | Unreal Engine 4/5, glTF 2.0 — **Optimal for BC1 `5:6:5`**. |
| **`MRAO`** | **Metallic** | **Roughness** *(6-bit BC1!)* | **Ambient Occlusion** | *(Omit for BC1)* | Custom AAA engines (Frostbite / RE-style variants) — **Optimal for BC1 `5:6:5`**. |
| **`RMA` (Legacy / Suboptimal on BC1)** | **Roughness** *(5-bit only!)* | **Metallic** *(wastes 6-bit G!)* | **Ambient Occlusion** | *(Omit for BC1)* | Common older indie/Marketplace pack — **Inferior under BC1** because Roughness is starved to 5 bits while binary Metallic wastes the 6-bit Green channel; prefer `ORM`/`MRAO` or compress with **BC7**! |
| **`Unity HDRP Mask Map` (HDRP Lit ONLY)** | **Metallic** | **Ambient Occlusion** | **Detail Mask** | **Smoothness** *(8-bit BC3/BC7)* | Unity **HDRP** Lit Shader exclusively (dedicated 8-bit Alpha block for Smoothness). |
| **`Unity URP Lit` (No Unified Mask Map)** | **Metallic** *(in Metallic Map RGB)* | *(Separate standalone **Occlusion Map**: `G = AO`!)* | *(Unused in Metallic Map)* | **Smoothness** *(in Metallic Map `A` — OR in `BaseMap.A`)* | Unity **URP** Lit Shader has **no 4-channel Mask Map slot**; feeding an HDRP Mask Map into URP Metallic injects AO into Metallic! *(Requires custom Shader Graph to read `ORM`/HDRP Mask Maps directly.)* |

> **CRITICAL UNITY TRAP — Smoothness Inversion (`Smoothness = 1.0 - Roughness`):** Unlike Unreal Engine, Blender, and glTF 2.0 (which evaluate **Roughness**, where `0.0` = mirror glossy and `1.0` = pure matte), **Unity Standard, URP, and HDRP Lit shaders evaluate Smoothness**—the exact mathematical inverse (`0.0` = pure matte, `1.0` = mirror glossy)! Failing to invert your Roughness channel (`1.0 - Roughness` in Substance Export Preset) turns matte wool coats into wet chrome mirrors and polished steel armor into flat chalk!

#### THE HARDWARE 5:6:5 SECRET — Why Roughness ALWAYS Goes in Green!
When an RGB mask texture (like `ORM` without an alpha channel) is compressed using **BC1 / DXT1** (the default `Masks (no sRGB)` GPU compression in Unreal Engine):
- BC1 compresses each `4×4` pixel block into two 16-bit RGB endpoints allocated as **5 bits Red (`32` levels), 6 bits Green (`64` levels), and 5 bits Blue (`32` levels)**—because the human retina is biologically most sensitive to green luminance!
- **Engineering Consequence:** **Roughness** holds delicate smooth gradients across curved skin and glossy armor where 32-level quantization creates ugly stair-stepped blocky specular reflections. Placing **Roughness in the Green channel (`ORM` / `MRAO`)** grants it **double the bit precision (`64` endpoint levels)** for free! Meanwhile, **Metallic** (nearly binary `0` or `1`) and soft **AO** easily tolerate 5-bit Red/Blue quantization.
- **Warning — BC1 Cross-Channel Bleed:** Because BC1 interpolates R, G, and B together along a *single* shared line through 3D RGB color space per `4×4` block, packing wildly uncorrelated high-contrast patterns into all 3 channels (e.g., noisy sharp rust edges in Red + smooth glossy cheek gradient in Green + sharp bolt dots in Blue) causes **cross-channel block contamination** (the sharp metallic bolt prints faint ghost squares onto your smooth roughness map!). **Fixes:** (1) Keep AO/Metallic clean and correlated with Roughness transitions, OR (2) upgrade hero character masks to **BC7** (independent partition subsets, virtually zero cross-channel bleed at `2×` BC1 memory).

#### sRGB vs. Linear Flag Discipline (The $0.5^{2.2}$ Greasy-Plastic Catastrophe)
- **`sRGB = ON` (Gamma-Encoded Color):** **Base Color / Albedo**, **Emissive Color**, and **Subsurface Tint** ONLY.
- **`sRGB = OFF` (Linear Math Data):** **Normal Map**, **ORM / RMA / MRAO**, **Roughness**, **Metallic**, **AO**, **Bent Normal**, **Thickness / SSS Mask**, **Opacity / Alpha**, **Height / Displacement**, and **RGB Tint / ID Masks**.
- **What Happens If You Forget to Uncheck `sRGB` on an ORM Map:** The GPU applies an inverse gamma curve ($\approx x^{2.2}$) on read. A physically matte cloth roughness of **`0.50`** gets crushed down to $0.50^{2.2} \approx \mathbf{0.218}$—instantly turning matte wool, weathered leather, and human skin into **wet, shiny, shrink-wrapped plastic**! Always inspect imported mask textures in Unreal (`Compression Settings: Masks (no sRGB)`) and Unity (`sRGB (Color Texture): Unchecked`).

#### GPU Texture Compression Matrix (2048×2048 with Mipmaps)

| Format | Channels & Precision | Bits/Pixel (bpp) | `2K` VRAM (w/ Mips) | Ideal Character Map Assignment | Pitfalls & Mitigation |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **BC1 (DXT1)** | RGB `5:6:5` (no alpha / 1-bit punch) | `4 bpp` | **`~2.7 MB`** | Opaque Base Color (standard), **ORM** (`G=Roughness`) on tight budgets | Cross-channel bleed on uncorrelated masks; color banding on subtle skin tones. |
| **BC3 (DXT5)** | RGB `5:6:5` + dedicated `8-bit` Alpha | `8 bpp` | **`~5.3 MB`** | Albedo + Alpha (hair cards, lashes, masked cloth) | Doubles VRAM over BC1—NEVER leave a blank unused white Alpha channel in a TGA/PNG or you silently double memory! |
| **BC5 (3Dc / ATI2)** | **2-Channel `RG`** (dedicated high-precision blocks; `B` reconstructed via $\sqrt{1 - x^2 - y^2}$) | `8 bpp` | **`~5.3 MB`** | **Tangent-Space Normal Maps & Bent Normals** (Industry Standard!) | Completely eliminates RGB cross-bleed; requires `8-bit Dithered` or `16-bit` source input to avoid subtle smooth-surface banding. |
| **BC7** | High-quality RGB or RGBA (multi-mode subsets, up to 8-bit precision) | `8 bpp` | **`~5.3 MB`** | **Hero Skin Albedo**, **Hero ORM / Tint Masks**, stylized anime ramps, high-fidelity metallic armor | Zero visible blockiness or cross-channel bleed; slightly slower offline cook time, identical runtime GPU cost to BC3/BC5! |
| **ASTC (`4×4` to `8×8`)** | Flexible RGB/RGBA variable block sizes (Mobile iOS/Android) | `8 bpp` (`4×4`) → `3.56 bpp` (`6×6`) → `2 bpp` (`8×8`) | `~5.3 MB` (`4×4`) → `~2.4 MB` (`6×6`) → `~1.3 MB` (`8×8`) | **Mobile Cross-Platform Standard:** Use `ASTC 4×4` for hero Normal/Face Albedo, `ASTC 6×6` for body ORM/Albedo, `ASTC 8×8` for distant props/LODs. | Never compress mobile Normal Maps above `ASTC 6×6` (`8×8` destroys bevel readability and produces shimmering blotches). |

### 6.4 Modular Live-Service Skin & Recolor Architecture

Live-service games (*VALORANT*, *Overwatch*, *Apex Legends*, *Honor of Kings*, *Warframe*) ship dozens of high-value character chromas, team esports uniforms, and seasonal variants without multiplying `4K` Base Color textures in VRAM:

1. **RGBA Tint / Zone Mask Architecture:** Pack up to **4 clean material recolor regions** into a single lightweight `1K` linear RGBA mask (`R = Primary Jacket/Cloth`, `G = Secondary Leather/Straps`, `B = Trim/Armor Accent`, `A = Secondary Metal/Emissive Zone`). Store clean **non-overlapping masks** (or a discrete Material ID index map) driving parameterized **Material Instances** (`Primary_Tint`, `Primary_Roughness_Bias`, `Primary_Metallic_Override`, `Pattern_Tile_Index`).
2. **Neutral Mid-Grey Albedo Authoring (Preventing Crushed Darks & Blown Whites):** Author tintable zones in the Base Color map around **neutral desaturated mid-grey (`~140 – 190` sRGB)** preserving subtle stitch darkening, grime, and fabric grain contrast—NOT saturated red or pitch-black charcoal! Multiplying a `170` sRGB neutral leather base by a shader Tint Vector cleanly renders rich crimson, deep navy, forest green, OR bright ivory snow while keeping PBR clamping intact (`30–240` sRGB).
3. **Shared Master Skeleton, UV Layout & Socket Standards:** Lock standard material slot order (`Slot 0: Head`, `Slot 1: Body/Upper`, `Slot 2: Lower/Boots`, `Slot 3: Hair`, `Slot 4: Eyes`, `Slot 5: VFX/Glass`), weapon attachment sockets, and standardized UV boundaries across hero skin lines so animations, cloth physics profiles, facial rigs, and ability VFX drop onto new legendary skins with zero technical-art rewiring.

---

## 7. Character-Specific "DO NOT DO" Compendium & AAA Speed Multipliers

### 7.1 The 15 Fatal Character Art Anti-Patterns ("DO NOT DO" Table)

| # | Fatal Anti-Pattern ("DO NOT DO") | Downstream Blast Radius | Visible Symptom / Failure Mode | Surgical Principal Fix |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **Sculpting & binding in a strict `0°` T-Pose or extreme `65°` low A-Pose** | **CRITICAL** (Full re-sculpt / re-skin / re-bake) | Collapsed/pinched armpits in idle (`T-Pose`) OR ray-bleed cages & torn overhead arm raises (`Low A-Pose`). | Enforce **`30°–45°` Relaxed A-Pose** with `5°–10°` elbow/knee bend and `15°–20°` finger splay from Day 1. |
| **2** | **Skipping the Gameplay Greybox Proxy Engine Gate** | **CRITICAL** (40–100 hrs double work) | Hero pauldrons stab the chin during ADS; coat clips legs in sprint; silhouette reads muddy at gameplay FOV. | Auto-skin a `2K-tri` greybox onto the real engine rig and test core locomotion/combat anims *before* ZBrush detailing. |
| **3** | **Modeling razor-sharp CAD `90°` bevels (`<1 mm`) on high-poly armor** | **HIGH** (Re-bevel & re-bake) | Shimmering pixel stair-steps at close range; completely vanished metallic catchlights by Mip 1–2. | Engineer bevel width to span **`≥ 4–6 px`** at target TD (`~4–6 mm` at `10.24 px/cm`) and taper recessed floaters at `30°–45°`. |
| **4** | **Placing horizontal cylinder rings across hips/pelvis & single-loop joints** | **CRITICAL** (Full limb retopo + re-UV + re-skin) | Deep ugly crease across thighs in crouches, flattened glutes, paper-thin collapsing elbows/knees. | Flow hip loops diagonally along the **iliac crest → gluteal fold** ("underwear flow"); use **3-loop minimum / Kite-Diamond** on elbows & knees. |
| **5** | **Allowing 6+ valence poles in faces/joints or hiding 5-poles on creases** | **HIGH** (Shading pinch + broken blendshapes) | Star-shaped dimples during smiles/blinks; broken specular highlights across forehead/kneecaps. | Strictly **ZERO 6+ poles** in deforming meshes; deliberately hide 3/5-poles in cheekbone hollows, inner brow, and static ear/jaw corners. |
| **6** | **Leaving quads un-triangulated between baker and game engine** | **HIGH** (Re-export + re-bake) | Glaring diagonal **"X-shaped" shading glitches** across cheeks, shoulders, and curved armor plates. | Turn joint diagonals symmetrically along flexion creases, **explicitly triangulate BEFORE baking**, and export that exact mesh to engine! |
| **7** | **Putting a Hard Edge inside a continuous welded UV shell** | **HIGH** (Re-UV + re-bake + re-texture) | Irreversible dark/bright hairline seam ridges burning across every hard armor corner, worsening with distance. | Obey the **Golden Rule:** Every Hard Edge MUST have a UV Seam + proper mip padding/gutter (`16 px`/side = `32 px` gutter at `2K`; `32 px`/side = `64 px` gutter at `4K`). |
| **8** | **Baking stacked/mirrored UV islands both inside `0–1` space** | **HIGH** (Corrupted bake maps) | Black blotches, flipped normal noise, and double-projected shadows on mirrored boots/gauntlets. | Shift ALL duplicate mirrored/stacked UV islands by exactly **`+1.0` in U** before baking! |
| **9** | **Baking Scene-Wide AO onto animated weapons, pouches, eyelids, or fingers** | **MEDIUM–HIGH** (Visible black scars in motion) | Drawing a holstered weapon, blinking, or raising arms reveals pitch-black shadow tattoos baked onto skin/clothes. | Isolate moving/detachable parts into **AO Ignore-Groups** (`Only Same Mesh Name`); bake eyes open; rely on engine dynamic contact AO. |
| **10** | **Mismatching MikkTSpace Bitangent Mode or OpenGL/DirectX Green Channel** | **HIGH** (Inverted lighting & UV seams) | Recessed seams pop outward like ridges; smooth lighting breaks harshly along UV borders in-engine. | Match exact matrix: **UE4/UE5 = Per-Fragment ON + DirectX (`-Y`)**; **Unity Built-in/URP = Per-Vertex (OFF) + OpenGL (`+Y`)**. |
| **11** | **Exporting raw un-dithered `8-bit` Normal Maps** | **MEDIUM** (Ugly contour rings) | Visible topographic stair-step banding across smooth skin, cheeks, and glossy helmets under BC5 compression. | Always bake **`16-bit`** internally and export **`8-bit Dithered`** (or `16-bit` for hero cinematics). |
| **12** | **Leaving `sRGB = ON` on ORM / Roughness / Metallic / Mask textures** | **CRITICAL** (Destroys entire material lookdev) | Gamma `2.2` crushes `0.50` roughness to `0.218`, turning cloth, wood, and skin into greasy wet plastic! | Enforce **`sRGB = OFF` (Linear)** on EVERY non-color data map; verify via automated engine import rules (`_ORM`, `_N`, `_M`). |
| **13** | **Painting `0,0,0` charcoal, `255,255,255` white, or `0.5` grey metallic** | **MEDIUM–HIGH** (Broken lighting response) | Crushed black holes in shadows, blown-out HDR snow, slimy oil-slick half-metals, ruined nighttime lighting. | Clamp dielectric Albedo **`30–50` to `240` sRGB**; keep Metallic strictly binary (`0.0` or `1.0`); run Substance `PBR Validate` on every export. |
| **14** | **Using pure `Alpha-Blend (Translucent)` on layered 3D Hair Cards** | **HIGH** (Visual glitching across every angle) | Catastrophic depth-sorting pop (back hair jumps in front of bangs/eyes), heavy overdraw, broken shadows. | Use **`Masked` + `DitherTemporalAA` (UE5) / Alpha-to-Coverage** + Pixel Depth Offset + Scalp Cap + Transferred Smooth Proxy Normals. |
| **15** | **Skipping Eyelid Thickness, Inner Mouth Bag, or Unused Blank Alpha Channels** | **MEDIUM** (Immersion break + 2× VRAM waste) | Razor-thin eyelids clip eyeballs on blink; open-mouth dialogue shows bright sky inside throat; accidental blank Alpha converts BC1 → BC3 (**doubling VRAM!**). | Model `2–3` eyelid waterline loops + watertight mouth bag/gums/teeth/tongue; strip unused Alpha channels cleanly on export! |

### 7.2 AAA Production Speed Multipliers (3× Output Without Sacrificing Fidelity)

Top character teams do not work faster by rushing artistry—they eliminate **repetitive non-creative geometry/setup labor** through five studio multipliers:

1. **Validated Studio Archetype Base Mesh Libraries:**
   - Maintain pre-sculpted, pre-retopologized, pre-UV'd, pre-weighted **Hero Archetypes** (e.g., *Tall Male, Medium Female, Muscular Heavy, Stylized Youth* — each with FACS-ready facial loops, watertight mouth/eye bags, Kite-Diamond joints, and synchronized eye/tearline stacks).
   - **Impact:** No artist ever retopologizes a human ear, hand, knuckle, or eyelid from scratch again—saving **`25 – 40 hours per character`** while guaranteeing instant rig & animation retargeting compatibility across the entire studio!
2. **Marvelous Designer Flat-Pattern UV-Transfer Retopology:**
   - Retopologize flat 2D MD sewing panels in Maya/Blender and warp them into 3D folded space via **World-Space UV Transfer → UV-Space Position Transfer** (Section 2.2).
   - **Impact:** Slashes complex jacket, trousers, cloak, and pleated garment retopology + UV unwrapping time by **`60% – 80%`** while producing zero-distortion, weave-aligned game UVs automatically.
3. **Faceform Wrap (R3DS Wrap) / ZWrap Scan & Concept-Sculpt Topology Transfer:**
   - Rather than retopologizing unique organic creature/human head sculpts or photogrammetry scans manually, conform your studio's FACS-ready base head onto the new sculpt/scan via landmark + spline wrapping in **`20 – 45 minutes`**, transferring pore displacement (`ZTexTransfer` / TexturingXYZ) straight onto pre-existing studio UVs.
4. **Calibrated Substance 3D Smart Material, Skin Stack & Master Shader Templates:**
   - Pre-build studio-calibrated **Master PBR Skin Layer Stacks** (subdermal blood/hemoglobin zones, melanin variance, zonal T-zone vs cheek roughness layers, pore micro-normal multipliers, automated `PBR Validate` top check layer) and **Master Armor/Fabric Smart Materials** keyed to standardized Color ID palettes.
   - **Impact:** Artists spend their budget on hero storytelling (scars, weathering, silhouette readability) rather than rebuilding basic skin roughness or iron F0 reflectance from zero on every asset.
5. **Locked Marmoset/Substance Bake Presets & One-Click DCC Pre-Flight Python Validators:**
   - Distribute version-controlled JSON bake presets (`MikkTSpace`, `Compute Tangent Space Per Fragment = ON`, `DirectX -Y`, `16-bit Normal → 8-bit Dithered`, `ORM 5:6:5 Export Preset`, `16px/32px Infinite Dilation`) alongside a one-click Maya/Blender Python **Pre-Bake Gate Script** that automatically audits:
     - `Zero N-gons / Zero 6+ valence poles in deforming vertex groups`
     - `Hard-Edge-Without-UV-Seam detector` (highlights any illegal hard edge in glowing red!)
     - `Un-shifted overlapping UV island detector` (flags overlapping faces inside `0–1` missing `+1.0 U` offset)
     - `Frozen transforms, clean _low/_high naming parity, explicit locked triangulation, and stripped blank alpha checks`
   - Catching 100% of mechanical pipeline bugs in **3 seconds before hitting Bake** saves an entire day of trial-and-error rebaking per character!

---

## Verified Technical Reference Standards

The engineering constants, shader conventions, and baking specifications documented in this chapter align with the following canonical industry references:
- **Polycount Wiki:** *Normal Map Modeling*, *Edge Padding (Mipmap Pixel Table: 256=2px → 4096=32px)*, *Limb Topology*, and *Face Topology* (including Joe "EarthQuake" Wilson's hard-surface bevel & cage projection guidelines).
- **MikkTSpace Specification (Morten S. Mikkelsen):** Synchronized tangent-space basis standard across Blender, Substance 3D, Marmoset Toolbag, Unreal Engine, Unity, and glTF 2.0.
- **Adobe Substance 3D Documentation & *The PBR Guide*:** Official `Compute tangent space per fragment` engine parity matrix (UE4/UE5 & Unity HDRP = ON; Unity Built-in/URP = OFF), 16-bit vs. 8-bit dithered normal exports, and physically measured dielectric/metallic sRGB albedo clamping (`30–50` charcoal floor to `240` snow ceiling).
- **Epic Games Unreal Engine 5 & MetaHuman Documentation:** `Eye` Shading Model (`M_EyeRefraction` single-mesh opaque virtual corneal refraction at IOR `1.336–1.376` via `Iris Mask`/`Iris Distance`, separate `Tearline` meniscus & `EyeShell`/`EyeOcclusion` AO meshes vs. legacy dual-mesh physical cornea setups), `Hair` Marschner Shading Model (`Masked` + `DitherTemporalAA`, Groom Alembic & Hair Card Generator LOD fallbacks), `BentNormal` Custom Output + AO Specular Occlusion, Streaming Virtual Textures (UDIM SVT), and BC1 (`5:6:5` Green-channel Roughness) / BC5 / BC7 / ASTC compression architectures.
- **Brian Tindall (*The Art of Moving Points* / `hippydrome.com`):** Joint deformation mechanics, facial concentric sphincter loop architecture, and collapsible kite/diamond limb articulation.
- **Leonardo Iezzi:** *All You Need to Know About Texel Density* (`px/cm` standardization across FPS/TPS/Mobile).
- **Riot Games & HoYoverse Character Production Principles:** Top-down gameplay silhouette & value gradient hierarchy (Riot's *League of Legends* "Areas of Focus vs. Rest" / "So Much Detail" art philosophy across dev blogs & GDC talks), custom transferred face vertex normals, SDF face shadow maps, `_LightMap` RGBA conventions, and smooth-normal vertex-color inverted-hull outlines.
