# Gate 1.5 — Concept-to-3D Accuracy Bridge & Image-to-3D Salvage Protocol (Kalyeah v4.0.0)

> **Purpose:** Mandatory visual-to-spatial verification bridge between **Phase 0 (`<asset>_contract.json` freeze)** and **Phase 2 (canonical wrapping, modeling, and baking)**. Eliminates silhouette drift, perspective guesswork, fused AI blobs, and proportion creep by enforcing neutral `35°` A-pose orthographic turnarounds, quantitative focal-length de-distortion, disciplined Image-to-3D salvage, pixel-locked Blender 5.2.2 LTS reference planes, and closed-loop Silhouette IoU / Hausdorff sign-off via [`scripts/kalyeah_visual_diff_qa.py`](../scripts/kalyeah_visual_diff_qa.py).

---

## 1. Why Gate 1.5 Is Mandatory (The Single-Concept Failure Mode)

Jumping directly from a single 2D concept image into 3D modeling or Image-to-3D (`Meshy`, `Tripo`, `Hunyuan3D`) fails silently in five predictable ways:

1. **Perspective Lies About Proportions:** Hero splash art is typically painted at `28–40 mm` equivalent heroic low-angle perspective—enlarging boots and near hands by `15–25%`, shrinking heads, and compressing far shoulders by `cos(theta)`.
2. **Dynamic Poses Hide Joint Centers:** Twisting spines, raised arms, crossed knees, and billowing capes obscure true clavicle height, iliac crest width, and inseam length, causing `kalyeah_wrap_template.py` to bake pose asymmetry permanently into the rest skeleton.
3. **Unseen Back Syndrome (*Marvel Rivals* 95% Camera):** Players stare at the hero's back from `2.45 m` behind the right shoulder all match. Guessing rear hair parting, cape hem, collar closures, and back straps during 3D modeling guarantees mid-production rework.
4. **Fused Gear-to-Skin AI Blobs:** Feeding a clothed splash directly into Image-to-3D fuses lips, eyelids, fingers, masks, hoods, sandals, and straps into a single solid shell—breaking facial BlendShapes, finger curls, and modular skin swaps.
5. **Subjective "Looks Close Enough" Drift:** Without pixel-registered orthographic diffing, subtle `6–10%` drift in head size, brow angle, or shoulder width accumulates across wrap, sculpt, and LOD stages until the hero no longer resembles the approved concept.

```mermaid
flowchart LR
    G0["Phase 0: Grill\nFreeze contract.json"] --> G15A["Gate 1.5A: De-Distort\n4-View 35deg A-Pose Orthos"]
    G15A --> G15B["Gate 1.5B: User Sign-Off\nBare-Body + Clothed Views"]
    G15B --> G15C["Phase 1C: Source Prep\nTemplate OR Salvaged Highpoly"]
    G15C --> QA["Closed-Loop Visual Diff\nIoU >= 0.88 & Hausdorff <= 3.5% H"]
    QA -->|Pass| P2["Phase 2: Wrap, Bake,\nRig, ROM & Export"]
    QA -->|Fail| G15C
```

---

## 2. Input Concept Triage Matrix

Classify every incoming visual reference before touching Blender or any 2D/3D generator:

| Input Source Type | Accuracy Risk | Mandatory Gate 1.5 Action Before 3D | Expected Prep Time |
| :--- | :---: | :--- | :---: |
| **Single 3/4 Perspective Splash Art** | High | Run focal-length de-distortion → synthesize **Bare-Body + Clothed 4-view `35°` A-pose orthos** → lock user sign-off. | 15–25 min |
| **Dramatic Action / Foreshortened Pose** | Critical | Un-pose limb lengths onto canonical archetype grid (`base_kid` / `base_agile` / `base_heavy`) → generate neutral `35°` A-pose 4-view sheet → verify against `<asset>_contract.json`. | 20–30 min |
| **Rough Sketch / Silhouette Thumbnail** | Critical | Resolve all unseen rear/side/material gaps in Phase 0 Grill first → synthesize clean flat-lit orthographic turnaround + `60-30-10` color callout sheet → user sign-off. | 25–40 min |
| **Approved 4-View Production Orthos** | Low | Verify `35°` A-pose alignment, `Z = 0.000 m` foot leveling, exact archetype height ratio, and right-shoulder aim-lane clearance → import directly to Blender reference planes. | 5–10 min |

---

## 3. Four-View Neutral `35°` A-Pose Turnaround Synthesis Protocol

Every Hero Character (and any complex Construct/Weapon with non-trivial depth) requires a **pixel-aligned 4-view orthographic turnaround** (`Front`, `Back`, `Left`, `Right`; add `Top` if the hero wears a wide hat, wings, or broad cape) before 3D execution begins.

### 3.1 The Two-Layer Ortho Requirement (Bare-Body First, Clothed Second)

| Ortho Layer | Required Views | Exact Neutral Pose & Projection Contract | Purpose in Pipeline |
| :--- | :--- | :--- | :--- |
| **Layer A: Bare-Body Canonical Sheet** | Front, Back, Left, Right | Strict **orthographic projection** (zero lens convergence), arms angled **`35°` downward** from horizontal, palms facing down/inward `10°`, fingers relaxed and clearly separated, legs parallel at shoulder width, soles flat on **`Z = 0.000 m`**, eyes level forward, relaxed neutral lips, zero torso twist. | Verifies exact archetype fit (`base_kid` `1.50 m` / `base_agile` `1.75 m` / `base_heavy` `2.02 m`), locks bare-body landmarks (`L_crown` → `L_ankle`), and supplies a clean source if Image-to-3D is used for bare-body volume. |
| **Layer B: Clothed & Gear-Layered Sheet** | Front, Back, Left, Right *(+ Top if wide gear)* | Identical `35°` A-pose pixel-registered to Layer A with horizontal alignment guides across **10 anatomical levels** (`Crown`, `Brow`, `Chin`, `Clavicle`, `Elbow`, `Waist`, `Hip/Crotch`, `Knee`, `Ankle`, `Sole Z = 0.000 m`). | Resolves unseen 3P Back (`95%` camera), verifies Right-Shoulder Aim-Lane (`X = +0.18..+0.35 m`, `Z = 74–94% H`), locks modular skin cut-seam rings (Neck/Wrist/Waist/Ankle), and serves as ground truth for `kalyeah_visual_diff_qa.py`. |

### 3.2 Turnaround Synthesis & Flat-Light Hygiene Rules

When synthesizing missing Front/Back/Side orthographic views (via 2D paintover or controlled image-to-image synthesis):

1. **Flat Neutral Albedo Lighting Only:** Render the turnaround in flat, shadowless diffuse lighting on a neutral mid-grey background (`#808080`). Ban dramatic rim lights, directional sun casts, bloom, and dark vignette—baked lighting fools both human reviewers and Image-to-3D generators into carving shadows as geometry.
2. **Strict Horizontal Cross-View Alignment:** Draw 1 px horizontal registration lines across all four panels at `Crown`, `Eye-Line`, `Chin`, `Shoulder Acromion`, `Elbow`, `Wrist`, `Crotch`, `Knee`, `Ankle`, and `Sole Z = 0.000 m`. A vertical mismatch exceeding `1.5% H` between Front and Side views invalidates the turnaround.
3. **Explicit Unseen-Geometry Resolution:** The **Back View** must unambiguously define back-hair parting and layering, rear collar/hood/strap clasps, cape/coat hem curve, weapon holster attachment, and rear shoe/heel construction.
4. **Right-Shoulder Aim-Lane Pre-Audit:** Overlay the 3P aim-lane exclusion box (`X = +0.18..+0.35 m`, `Z = 74–94% H`) onto the Back View before user sign-off. Flag and trim oversized right-side collars, pauldrons, or asymmetric hair masses here—never after rigging.
5. **Mandatory User Sign-Off:** Present the 4-view turnaround (with alignment guides and aim-lane box) alongside `<asset>_contract.json` and obtain explicit approval before generating or sculpting 3D geometry.

---

## 4. Focal-Length & Foreshortening De-Distortion Protocol

When translating a perspective splash art image into orthographic measurements, separate **camera projection distortion** from **intentional stylized DNA** (locked in Phase 0 Grill Question #4):

### 4.1 Diagnosing Perspective Distortion in Concept Art

| Visual Symptom in Concept | Likely Virtual Lens / Camera | Geometric Distortion Induced | Orthographic Correction Rule |
| :--- | :---: | :--- | :--- |
| Horizon line below knees; massive boots, tapered tiny head | Wide-angle low shot (`24–35 mm`) | Feet/calves inflated `+15–25%`; head/shoulders compressed `-10–15%` | Anchor total height `H` to archetype (`1.50 / 1.75 / 2.02 m`); restore canonical head-to-body ratio (`5.5–6.0` kid / `7.0–7.5` agile / `7.5–8.0` heavy); measure boot width against calf girth, not screen pixels. |
| Camera pitched down; huge head/shoulders, tapered tiny feet | Wide-angle high shot (`28–40 mm`) | Upper torso inflated `+12–20%`; lower legs shortened `-15–20%` | Restore canonical inseam (`44–48% H` adult, `41–44% H` kid) and lock foot length to `14.5–16.0% H` (`0.22–0.28 m` stylized 3P read). |
| 3/4 torso turn (`theta = 25°–45°`) | Portrait lens (`50–85 mm`) | Far shoulder & chest half compressed by `cos(theta)` (`0.71–0.91×`) | Measure the **near-side** clavicle-to-acromion half-width from sternum centerline and mirror symmetrically across `X = 0` (preserving only intentional asymmetric armor/straps). |
| Near hand/weapon thrust toward viewer | Action lens (`24–50 mm`) | Foreshortened forearm length (`0.5–0.7×`) + oversized weapon barrel | Restore true anatomical segment ratios: upper arm `~18.5% H`, forearm `~15.5% H`, wrist aligned near trochanter (`~48–50% H`) in relaxed hang. |

### 4.2 Archetype Proportion Anchor Table (Zero-Guesswork Baseline)

Always cross-check de-distorted orthographic ratios against the locked v4.0.0 Kalyeah archetype templates (full hitbox and landmark specs live in [`hero_archetypes_and_hitboxes.md`](./hero_archetypes_and_hitboxes.md)):

| Canonical Archetype | Template File (`assets/templates/`) | Target Height (`Z`) | Head Ratio | Shoulder Width (`X`) | Standing `CharacterController` (`R × H`, `archetypes.*.character_controller`) |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Small (`base_kid`)** | `kalyeah_base_kid.blend` | **`1.50 m`** (`1.45–1.55 m`) | `5.5–6.0` heads | `0.34–0.40 m` | `R = 0.30 m`, `H = 1.50 m` |
| **Medium (`base_agile`)** | `kalyeah_base_agile.blend` | **`1.75 m`** (`1.72–1.78 m`) | `7.0–7.5` heads | `0.42–0.48 m` | `R = 0.34 m`, `H = 1.75 m` |
| **Large (`base_heavy`)** | `kalyeah_base_heavy.blend` | **`2.02 m`** (`1.95–2.10 m`) | `7.5–8.0` heads | `0.56–0.68 m` | `R = 0.44 m`, `H = 2.02 m` |

---

## 5. Image-to-3D (`Meshy` / `Tripo` / `Hunyuan3D`) Salvage Checklist

Image-to-3D meshes are **HIGH-POLY SCULPT PROXIES ONLY** — they are **NEVER** shipped directly as game-ready topology or used to bypass canonical `kalyeah_base_{kid,agile,heavy}.blend` wrapping.

### 5.1 Go / No-Go Rule: When to Use Image-to-3D vs. Sculpt From Template

- **USE Image-to-3D (then salvage)** when: you need rapid organic silhouette volume for a complex prop, stylized hair blockout, mask/helmet sculpt source, or bare-body proportion reference fed from the approved **Layer A Bare-Body `35°` A-pose** ortho.
- **SKIP Image-to-3D (author directly from `kalyeah_base_*.blend`)** when: the hero has tight modular layers (cardboard mask over face, open-toe sandals, multi-layered straps, floating capes) where AI fusion cleanup would exceed **45 minutes**, OR when hard-surface planar precision (*VALORANT* Asaro bevels) is faster to box-model cleanly on the archetype base.

### 5.2 Mandatory 10-Point Image-to-3D Salvage Checklist

Every imported `.glb` / `.fbx` / `.obj` from `Meshy`, `Tripo`, or `Hunyuan3D` MUST pass all 10 salvage checks before entering `kalyeah_wrap_template.py` or `kalyeah_bake_and_synth.py`:

| # | Salvage Gate | Required Fix / Invariant | Automated By |
| :---: | :--- | :--- | :--- |
| **1** | **Forward & Up Axis Orientation** | Auto-orient hero facing **`-Y`** with head up **`+Z`** (fix `+Y` backward exports, `90°` yaw offsets, and tilted ground planes); apply all transforms (`Scale = (1, 1, 1)`). | `kalyeah_prep_highpoly.py` |
| **2** | **Ground Contact & Symmetry Center** | Translate lowest sole vertex strictly to **`Z = 0.000 m`** and center ankle/pelvis midpoint on **`X = 0.000 m`**. | `kalyeah_prep_highpoly.py` |
| **3** | **glTF UV-Seam Weld & Manifold Clean** | Weld split UV-island vertices (`remove_doubles` at `0.0002 m`), delete stray floating debris (`< 0.1%` volume), recalculate outward normals, and purge corrupted custom split normals. | `kalyeah_prep_highpoly.py` |
| **4** | **Archetype Height & Scale Rescaling** | Uniformly rescale to exact contract `target_height_m` (`1.50 / 1.75 / 2.02 m` ± `0.005 m`) and audit shoulder/head/inseam aspect ratios against `<asset>_contract.json`. | `kalyeah_prep_highpoly.py` |
| **5** | **Separate Fused Lips (Mouth-Bag Cut)** | Inspect mouth line at `200%` zoom: NEVER leave upper and lower lips bridged by solid AI clay. Preserve/carve clean lip separation or exclude mouth interior from BVH shrinkwrap so `kalyeah_base_*.blend`'s clean mouth bag, teeth, and tongue survive uncollapsed. | Sculpt / `kalyeah_wrap_template.py` exclusion group |
| **6** | **Separate Fused Eyelids & Cornea** | Clear fused upper/lower eyelid clay and preserve eyeball clearance (`>= 2.0 mm` radial margin) so `Blink_Half` / `Blink_Full` and `eye_L/R` gaze never clip the cornea. | Sculpt / `kalyeah_facial_blendshapes.py` |
| **7** | **Separate Fused Fingers & Thumbs** | Split webbed AI fingers cleanly down to the proximal knuckle webs and align palm plane flat along the `35°` A-pose arm axis so all `30` finger deform bones bind cleanly with zero cross-finger bleed. | Sculpt / `kalyeah_wrap_template.py` exclusion group |
| **8** | **Detach Fused Gear / Masks / Footwear** | Never shrinkwrap the bare-body mesh onto a mask, hood, collar, backpack, or sandal strap! Slice fused gear into separate high-poly sub-objects (or delete and remodel cleanly as separate modular quad meshes). | Manual split + `kalyeah_modular_gear_rig.py` |
| **9** | **De-Light Baked AI Albedo** | Strip dark baked AI shadows out of eye sockets, nose underside, neck, and armpits before Cycles transfer baking; let `kalyeah_bake_and_synth.py` re-synthesize hue-shifted *VALORANT* AO and vertical gradients cleanly. | `kalyeah_bake_and_synth.py` |
| **10** | **Landmark & Symmetry JSON Emission** | Emit verified 3D landmark anchors (`L_crown`, `L_chin`, `L_shoulder_L/R`, `L_elbow_L/R`, `L_wrist_L/R`, `L_hip_L/R`, `L_knee_L/R`, `L_ankle_L/R`) and bilateral symmetry error report (`<= 2.0% H` on symmetric anatomy). | `kalyeah_prep_highpoly.py` |

### 5.3 Headless Blender 5.2.2 LTS Command (`kalyeah_prep_highpoly.py`)

```powershell
& "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b `
  --factory-startup --python-exit-code 1 `
  -P ".agents\skills\kalyeah-3d-pipeline\scripts\kalyeah_prep_highpoly.py" -- `
  --in-mesh ./raw/meshy_hero_raw.glb `
  --archetype base_agile `
  --target-height 1.75 `
  --out-blend ./work/hero_highpoly_prepped.blend `
  --out-landmarks ./work/hero_highpoly_landmarks.json
```

---

## 6. Blender 5.2.2 LTS Orthographic Reference-Plane & QA Camera Setup

To achieve pixel-exact silhouette matching, both the **viewport reference planes** and the **automated QA orthographic cameras** MUST share identical world coordinates, `Z = 0.000 m` grounding, and `ortho_scale`.

### 6.1 Canonical Reference-Plane Transform Table

Let `H = target_height_m` (e.g., `1.50`, `1.75`, or `2.02 m`), and `ortho_scale = H * 1.15` (adds `7.5%` headroom top and bottom so crowns and soles never clip frame edges):

| Plane / Camera | World Location `(X, Y, Z)` | World Rotation Euler `(X, Y, Z)` | Blender Empty / Camera Flags |
| :--- | :---: | :---: | :--- |
| **`REF_Ortho_Front`** | `(0.0, +1.50, H * 0.50)` | `(90°, 0°, 0°)` | `size = ortho_scale`, `depth = 'BACK'`, `opacity = 0.45`, Ortho Only |
| **`REF_Ortho_Back`** | `(0.0, -1.50, H * 0.50)` | `(90°, 0°, 180°)` | `size = ortho_scale`, `depth = 'BACK'`, `opacity = 0.45`, Ortho Only |
| **`REF_Ortho_Right`** | `(-1.50, 0.0, H * 0.50)` | `(90°, 0°, 90°)` | `size = ortho_scale`, `depth = 'BACK'`, `opacity = 0.45`, Ortho Only |
| **`REF_Ortho_Left`** | `(+1.50, 0.0, H * 0.50)` | `(90°, 0°, -90°)` | `size = ortho_scale`, `depth = 'BACK'`, `opacity = 0.45`, Ortho Only |
| **`CAM_QA_Front`** | `(0.0, -4.00, H * 0.50)` | `(90°, 0°, 0°)` | `type = 'ORTHO'`, `ortho_scale = H * 1.15`, `clip_start = 0.1` |
| **`CAM_QA_Back`** | `(0.0, +4.00, H * 0.50)` | `(90°, 0°, 180°)` | `type = 'ORTHO'`, `ortho_scale = H * 1.15`, `clip_start = 0.1` |
| **`CAM_QA_Right`** | `(+4.00, 0.0, H * 0.50)` | `(90°, 0°, 90°)` | `type = 'ORTHO'`, `ortho_scale = H * 1.15`, `clip_start = 0.1` |
| **`CAM_QA_Left`** | `(-4.00, 0.0, H * 0.50)` | `(90°, 0°, -90°)` | `type = 'ORTHO'`, `ortho_scale = H * 1.15`, `clip_start = 0.1` |

### 6.2 Reusable Blender 5.2.2 LTS Reference-Plane & QA Camera Rig Snippet

```python
import math
import bpy


def setup_gate15_ortho_rig(target_height_m: float, ref_images: dict[str, str]):
    """Spawn pixel-registered Gate 1.5 reference planes and matched ORTHO QA cameras."""
    col = bpy.data.collections.get("Gate15_OrthoRefs")
    if col is None:
        col = bpy.data.collections.new("Gate15_OrthoRefs")
        bpy.context.scene.collection.children.link(col)

    ortho_scale = target_height_m * 1.15
    z_mid = target_height_m * 0.50
    specs = {
        "Front": ((0.0,  1.5, z_mid), (90, 0,   0), (0.0, -4.0, z_mid)),
        "Back":  ((0.0, -1.5, z_mid), (90, 0, 180), (0.0,  4.0, z_mid)),
        "Right": ((-1.5, 0.0, z_mid), (90, 0,  90), (4.0,  0.0, z_mid)),
        "Left":  (( 1.5, 0.0, z_mid), (90, 0, -90), (-4.0, 0.0, z_mid)),
    }

    for view, (ref_loc, rot_deg, cam_loc) in specs.items():
        img_path = ref_images.get(view)
        if img_path:
            emp = bpy.data.objects.new(f"REF_Ortho_{view}", None)
            emp.empty_display_type = "IMAGE"
            emp.data = bpy.data.images.load(img_path, check_existing=True)
            emp.location = ref_loc
            emp.rotation_euler = tuple(math.radians(a) for a in rot_deg)
            emp.empty_display_size = ortho_scale
            emp.use_empty_image_alpha = True
            emp.color[3] = 0.45
            emp.empty_image_depth = "BACK"
            emp.show_empty_image_orthographic = True
            emp.show_empty_image_perspective = False
            emp.hide_select = True
            emp.hide_render = True
            col.objects.link(emp)

        cam_data = bpy.data.cameras.new(f"CAM_QA_{view}")
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = ortho_scale
        cam_data.clip_start = 0.1
        cam_data.clip_end = 50.0
        cam_obj = bpy.data.objects.new(f"CAM_QA_{view}", cam_data)
        cam_obj.location = cam_loc
        cam_obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        col.objects.link(cam_obj)
```

---

## 7. Closed-Loop Quantitative Visual-Diff Sign-Off (`kalyeah_visual_diff_qa.py`)

Never rely on subjective eyeball approval alone. Run [`scripts/kalyeah_visual_diff_qa.py`](../scripts/kalyeah_visual_diff_qa.py) at all three mandatory checkpoints (`after_wrap`, `after_bake_synth`, and `after_240f_rom` / pre-export) to mathematically verify 3D fidelity against the approved Gate 1.5 orthographic sheet and `<asset>_contract.json`.

### 7.1 Hard Pass / Fail Quantitative Gates

| Metric | Pass Gate | Flagship Target | What Failure Indicates & Exact Fix |
| :--- | :---: | :---: | :--- |
| **Silhouette IoU (Front / Back / Side)** | **`>= 0.88`** | `>= 0.92` | Missing garment flare, wrong head/shoulder ratio, or posture drift. Inspect Red/Cyan diff PNG and adjust RBF landmarks or mesh silhouette. |
| **Contour Hausdorff (95th % / Max)** | **`<= 3.5% H`** | `<= 2.0% H` | Localized protrusion or cave-in (e.g., chin angle, boot toe length, hair fringe silhouette). Fix specific vertex zone rather than scaling whole mesh. |
| **Contour Median Chamfer Error** | **`<= 1.8% H`** | `<= 1.0% H` | Global thickness bloat or starvation across limbs/torso; recalibrate shrinkwrap offset or inflate/deflate cloth thickness. |
| **3D Anthropometry vs. Contract** | **`±1.5%`** | `±0.5%` | Total height (`Z`), head-to-body ratio, shoulder width (`X`), or hitbox capsule overhang exceeds contract bounds. Re-run `kalyeah_prep_highpoly.py` or adjust template bone lengths. |
| **3P Right-Shoulder Aim-Lane Intrusion** | **`<= 5.0%`** reticle box | `0.0%` | Right collar, pauldron, cape, or hair mass enters `X = +0.18..+0.35 m`, `Z = 74–94% H`. Taper or shift bulk asymmetrically to left shoulder. |
| **`420 px` + 2 px Blur Mobile Legibility** | Readable focal silhouette | Zero shimmer | High-frequency noise or muddy mid-tone clash vanishes at phone screen size. Increase painterly plane filtering and focal luminance contrast. |
| **Riot Vertical Value Slope (Rec.709)** | `Feet < Mid < Head` | `0.78× → 1.00× → 1.08×` | Bottom-heavy brightness steals eye focus from head/shoulders. Re-run `kalyeah_bake_and_synth.py` vertical value ramp. |
| **Adjacent Zone Grayscale Separation** | **`>= 15%`** pairwise | `>= 20–25%` | Hair merges into face, collar merges into shirt, or weapon blends into torso. Push hue/value contrast between adjacent bake zones. |
| **Brettel/Viénot CVD Contrast (Deut/Prot/Trit)** | Ally vs. Enemy clear | `>= 20%` luminance delta | Team accents or silhouette rims collapse for colorblind players. Shift to locked `colorblind_team_palettes` in `kalyeah_spec.json`. |

### 7.2 Reading the Red / Cyan Pixel Diff Overlay & Closing the Loop

`kalyeah_visual_diff_qa.py` outputs a color-coded silhouette diff image for every orthographic view:
- **White pixels:** True Positive overlap (3D render matches approved Gate 1.5 concept silhouette).
- **Red pixels (`#FF3B30`):** False Negative — the approved concept has volume here, but the 3D mesh is too thin or missing mass.
- **Cyan pixels (`#00E5FF`):** False Positive — the 3D mesh protrudes outside the approved concept silhouette.
- **Maximum Iteration Cap (`3` Cycles):** Execute at most `3` automated diff → sculpt/warp → re-diff loops. If IoU still stalls below `0.88` on cycle 3, stop immediately and inspect whether the 2D Front and Side views contradict each other physically (escalate the exact Red/Cyan overlay to the user to resolve the 2D contradiction).

### 7.3 Headless Blender 5.2.2 LTS Command (`kalyeah_visual_diff_qa.py`)

```powershell
& "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b ./work/hero_wrapped.blend `
  --factory-startup --python-exit-code 1 `
  -P ".agents\skills\kalyeah-3d-pipeline\scripts\kalyeah_visual_diff_qa.py" -- `
  --contract ./work/hero_contract.json `
  --ref-front ./refs/ortho_front_clothed.png `
  --ref-back  ./refs/ortho_back_clothed.png `
  --ref-side  ./refs/ortho_side_clothed.png `
  --out-dir   ./qa/visual_diff_after_wrap
```

---

## 8. Gate 1.5 Sign-Off Checklist (Hard Gate Before Phase 2)

- `[ ]` Phase 0 `<asset>_contract.json` is frozen and schema-valid against [`resources/schemas/asset_contract.schema.json`](../resources/schemas/asset_contract.schema.json).
- `[ ]` Concept perspective distortion diagnosed and normalized onto canonical `base_kid` (`1.50 m`), `base_agile` (`1.75 m`), or `base_heavy` (`2.02 m`) grid.
- `[ ]` Neutral `35°` A-pose 4-view orthographic turnaround (Bare-Body + Clothed, flat neutral lighting, 10 horizontal registration guides) explicitly approved by user.
- `[ ]` Unseen 3P Back (`95%` camera) and Right-Shoulder Aim-Lane (`X = +0.18..+0.35 m`, `Z = 74–94% H`) explicitly resolved on the Back View.
- `[ ]` If Image-to-3D was used: all 10 salvage checks passed (`-Y` forward, `Z = 0.000 m`, welded, separated lips/eyelids/fingers, detached gear, de-lit albedo) via `kalyeah_prep_highpoly.py`.
- `[ ]` Blender orthographic reference planes and `CAM_QA_*` cameras match `ortho_scale = target_height_m * 1.15`.
- `[ ]` `kalyeah_visual_diff_qa.py` achieves **Silhouette IoU `>= 0.88`**, **Hausdorff `<= 3.5% H`**, **Aim-Lane intrusion `<= 5%`**, and green `420 px` + CVD readability checks.
