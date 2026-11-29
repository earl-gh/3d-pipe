---
name: kalyeah-concept-to-ortho
description: >-
  Gate 1.5 for Kalyeah: turn concept or splash art into an approved 4-view
  35-degree A-pose ortho turnaround, set Blender reference planes and QA
  cameras, sculpt the high-poly by hand from the canonical template, and bring
  external sculpts in with kalyeah_prep_highpoly.py. Use when the contract is
  frozen and a hero or organic construct needs modeling, or when a model
  "doesn't look like the concept".
---

# Kalyeah concept to ortho (Gate 1.5)

Paths are in the hub folder `../kalyeah-3d-pipeline/`. Full method: `references/concept_to_3d_accuracy_bridge.md`.

## Rules

- **Never model from a 3/4 splash.**
  - Splash art lies: a 28–40 mm heroic lens grows boots and near hands 15–25% and shrinks heads.
  - Model only from de-distorted orthos.
- **Two layers, bare body first.** The bare-body sheet locks anatomy and landmarks. The clothed sheet adds gear as separate objects. Fused gear breaks BlendShapes, fingers and skin swaps.
- **Design the back.** Players see it from 2.45 m behind the right shoulder for most of the match.
- **No image-to-3D.** The high-poly is sculpted by hand on a copy of the template, which keeps the mouth bag, eyelids and fingers clean from the first stroke.

## Load

`references/concept_to_3d_accuracy_bridge.md`:

| Section | Covers |
| :--- | :--- |
| 2 | Concept triage |
| 3 | Turnaround spec |
| 4 | De-distortion |
| 5 | Sculpt source and intake |
| 6 | Reference planes |
| 7 | Visual diff |
| 8 | Sign-off |

## Steps

1. **Triage** the concept for lens distortion, dynamic pose and hidden joints.
2. **Get the turnaround.** You need front, back, left and right views, orthographic, neutral 35° A-pose, flat grey lighting, in both layers. You cannot paint it, so ask the user for it. If it does not exist, write the concept-artist brief from section 3.
3. **Check proportions** against `archetypes.<archetype>` in `resources/kalyeah_spec.json`. Resolve the back and the aim lane on the back view.
4. **Set up Blender.** Add reference planes and `CAM_QA_*` cameras with `ortho_scale = target height × 1.15`.
5. **Sculpt** on a copy of `assets/templates/kalyeah_base_<archetype>.blend`. Gear goes on separate objects.
6. **Normalize** sculpts from outside the file:

   ```sh
   blender -b --factory-startup --python-exit-code 1 -P scripts/kalyeah_prep_highpoly.py -- \
     --in-file sculpt/hero_bare_high.fbx --archetype agile \
     --landmarks-out work/landmarks.json --save work/hero_highpoly.blend
   ```

   Use `--objects <name>` for a sculpt already in the file. Pass the section 5.1 intake table.

## Gate

Revision, at most 3 rounds. Run `scripts/kalyeah_visual_diff_qa.py --ref-ortho <png> --ortho-view front|back|left|right` once per view. Each view must meet `visual_qa_6cam.visual_diff_thresholds`. If it still fails, escalate with the red and cyan diff PNG, because the 2D views may contradict each other. Then the user signs off the orthos (section 8).

## Hand off

`kalyeah-hero` for heroes, `kalyeah-constructs` for organic constructs.
