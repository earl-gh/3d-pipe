# Gate 1.5 — Concept-to-3D Accuracy Bridge & Sculpt Intake Protocol (Kalyeah v4.1)

> **Policy: Kalyeah uses no image-to-3D generation.** Every mesh is modeled or sculpted from the canonical templates in Blender (or sculpted in ZBrush and brought in), guided by the approved ortho turnaround. Never call, suggest or import output from an image-to-3D tool.

> **Purpose:** Mandatory visual-to-spatial verification bridge between **Phase 0 (`<asset>_contract.json` freeze)** and **Phase 2 (canonical wrapping, modeling, and baking)**. Eliminates silhouette drift, perspective guesswork, fused gear-to-skin sculpts, and proportion creep by enforcing neutral `35°` A-pose orthographic turnarounds, quantitative focal-length de-distortion, disciplined sculpt intake, pixel-locked Blender 5.2.2 LTS reference planes, and closed-loop Silhouette IoU / Hausdorff sign-off via [`scripts/kalyeah_visual_diff_qa.py`](../scripts/kalyeah_visual_diff_qa.py).

---

## 1. Why Gate 1.5 Is Mandatory (The Single-Concept Failure Mode)

Jumping directly from a single 2D concept image into 3D modeling fails silently in five predictable ways:

1. **Perspective Lies About Proportions:** Hero splash art is typically painted at `28–40 mm` equivalent heroic low-angle perspective—enlarging boots and near hands by `15–25%`, shrinking heads, and compressing far shoulders by `cos(theta)`.
2. **Dynamic Poses Hide Joint Centers:** Twisting spines, raised arms, crossed knees, and billowing capes obscure true clavicle height, iliac crest width, and inseam length, causing `kalyeah_wrap_template.py` to bake pose asymmetry permanently into the rest skeleton.
3. **Unseen Back Syndrome (*Marvel Rivals* 95% Camera):** Players stare at the hero's back from `2.45 m` behind the right shoulder all match. Guessing rear hair parting, cape hem, collar closures, and back straps during 3D modeling guarantees mid-production rework.
4. **Fused Gear-to-Skin Sculpts:** Sculpting straight from a clothed splash fuses lips, eyelids, fingers, masks, hoods, sandals, and straps into a single solid shell—breaking facial BlendShapes, finger curls, and modular skin swaps. Sculpt the bare body from the template first, then gear as separate meshes.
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
| **Layer A: Bare-Body Canonical Sheet** | Front, Back, Left, Right | Strict **orthographic projection** (zero lens convergence), arms angled **`35°` downward** from horizontal, palms facing down/inward `10°`, fingers relaxed and clearly separated, legs parallel at shoulder width, soles flat on **`Z = 0.000 m`**, eyes level forward, relaxed neutral lips, zero torso twist. | Verifies exact archetype fit (`base_kid` `1.50 m` / `base_agile` `1.75 m` / `base_heavy` `2.02 m`), locks bare-body landmarks (`L_crown` → `L_ankle`), and is the reference the bare-body sculpt is matched to. |
| **Layer B: Clothed & Gear-Layered Sheet** | Front, Back, Left, Right *(+ Top if wide gear)* | Identical `35°` A-pose pixel-registered to Layer A with horizontal alignment guides across **10 anatomical levels** (`Crown`, `Brow`, `Chin`, `Clavicle`, `Elbow`, `Waist`, `Hip/Crotch`, `Knee`, `Ankle`, `Sole Z = 0.000 m`). | Resolves unseen 3P Back (`95%` camera), verifies Right-Shoulder Aim-Lane (`X = +0.18..+0.35 m`, `Z = 74–94% H`), locks modular skin cut-seam rings (Neck/Wrist/Waist/Ankle), and serves as ground truth for `kalyeah_visual_diff_qa.py`. |

### 3.2 Turnaround Synthesis & Flat-Light Hygiene Rules

When synthesizing missing Front/Back/Side orthographic views (via 2D paintover or controlled image-to-image synthesis):

1. **Flat Neutral Albedo Lighting Only:** Render the turnaround in flat, shadowless diffuse lighting on a neutral mid-grey background (`#808080`). Ban dramatic rim lights, directional sun casts, bloom, and dark vignette—baked lighting fools reviewers and sculptors into carving shadows as geometry.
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

## 5. High-Poly Sculpt Source & Intake Checklist (No Image-to-3D)

The high-poly source that `kalyeah_wrap_template.py` wraps onto is always authored by hand:

- **Organic body and face:** sculpt on a copy of `assets/templates/kalyeah_base_{kid,agile,heavy}.blend` in Blender, with the approved Layer A ortho views loaded as reference planes (section 6). Starting from the template keeps the mouth bag, eyelids, fingers and proportions right from the first stroke.
- **Gear, masks, footwear, hair shells:** model or sculpt each as a separate object over the body. Never fuse gear into skin.
- **Hard-surface parts** (VALORANT Asaro bevels, armor plates): box-model clean quads on the archetype base; this is faster than sculpting planar precision.
- **External sculpts** (ZBrush or another DCC): allowed, but they enter through `kalyeah_prep_highpoly.py` like any other sculpt.

### 5.1 Sculpt Intake Checklist

Every sculpt imported from outside the working `.blend` (`.fbx` / `.obj` / `.glb`) passes these checks before `kalyeah_wrap_template.py` or `kalyeah_bake_and_synth.py`:

| # | Check | Required Fix / Invariant | Automated By |
| :---: | :--- | :--- | :--- |
| **1** | **Forward & Up Axis** | Hero faces **`-Y`**, head up **`+Z`**; all transforms applied (`Scale = (1, 1, 1)`). | `kalyeah_prep_highpoly.py` |
| **2** | **Ground & Symmetry Center** | Lowest sole vertex at **`Z = 0.000 m`**, pelvis midpoint on **`X = 0.000 m`**. | `kalyeah_prep_highpoly.py` |
| **3** | **Weld & Manifold Clean** | Weld split vertices, delete floating debris, recalculate outward normals, purge stale custom normals. | `kalyeah_prep_highpoly.py` |
| **4** | **Archetype Height** | Uniform rescale to the contract height (`kalyeah_spec.json` `archetypes.*.canonical_height_m`) and audit shoulder/head/inseam ratios. | `kalyeah_prep_highpoly.py` |
| **5** | **Lips Separated** | Upper and lower lips are not bridged; or exclude the mouth from shrinkwrap so the template's mouth bag survives. | Sculpt / `kalyeah_wrap_template.py --exclude-groups` |
| **6** | **Eyelids & Cornea Clear** | `>= 2.0 mm` radial eyeball clearance so `Blink_Half` / `Blink_Full` never clip. | Sculpt / `kalyeah_facial_blendshapes.py --check-blink` |
| **7** | **Fingers Separated** | Fingers split to the knuckle webs, palm aligned to the `35°` A-pose arm axis. | Sculpt / `kalyeah_wrap_template.py --exclude-groups` |
| **8** | **Gear Detached** | Masks, hoods, collars, backpacks and straps are separate objects, never shrinkwrapped into the body. | Manual split + `kalyeah_modular_gear_rig.py` |
| **9** | **Landmarks & Symmetry** | Landmark anchors (`L_crown`, `L_chin`, `L_shoulder_L/R`, `L_elbow_L/R`, `L_wrist_L/R`, `L_hip_L/R`, `L_knee_L/R`, `L_ankle_L/R`) emitted; bilateral symmetry error `<= 2.0% H`. | `kalyeah_prep_highpoly.py` |

### 5.2 Headless Command (`kalyeah_prep_highpoly.py`)

```sh
blender -b --factory-startup --python-exit-code 1 \
  -P scripts/kalyeah_prep_highpoly.py -- \
  --in-file ./sculpt/hero_bare_high.fbx \
  --archetype agile \
  --landmarks-out ./work/hero_highpoly_landmarks.json \
  --save ./work/hero_highpoly_prepped.blend
```

For a sculpt already in the open `.blend`, pass `--objects <name>` instead of `--in-file`.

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
  --ref-ortho ./refs/ortho_front_clothed.png --ortho-view front `
  --out-dir   ./qa/visual_diff_after_wrap/front --out-json ./qa/visual_diff_after_wrap/front.json
```

The script diffs one view per run. Repeat with `--ortho-view back` / `left` / `right` and the matching ortho PNG.

---

## 8. Gate 1.5 Sign-Off Checklist (Hard Gate Before Phase 2)

- `[ ]` Phase 0 `<asset>_contract.json` is frozen and schema-valid against [`resources/schemas/asset_contract.schema.json`](../resources/schemas/asset_contract.schema.json).
- `[ ]` Concept perspective distortion diagnosed and normalized onto canonical `base_kid` (`1.50 m`), `base_agile` (`1.75 m`), or `base_heavy` (`2.02 m`) grid.
- `[ ]` Neutral `35°` A-pose 4-view orthographic turnaround (Bare-Body + Clothed, flat neutral lighting, 10 horizontal registration guides) explicitly approved by user.
- `[ ]` Unseen 3P Back (`95%` camera) and Right-Shoulder Aim-Lane (`X = +0.18..+0.35 m`, `Z = 74–94% H`) explicitly resolved on the Back View.
- `[ ]` The high-poly source was modeled or sculpted by hand from the template (no image-to-3D), and any imported sculpt passed the section 5.1 intake checks via `kalyeah_prep_highpoly.py`.
- `[ ]` Blender orthographic reference planes and `CAM_QA_*` cameras match `ortho_scale = target_height_m * 1.15`.
- `[ ]` `kalyeah_visual_diff_qa.py` achieves **Silhouette IoU `>= 0.88`**, **Hausdorff `<= 3.5% H`**, **Aim-Lane intrusion `<= 5%`**, and green `420 px` + CVD readability checks.
