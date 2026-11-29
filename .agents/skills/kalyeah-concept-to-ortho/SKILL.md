---
name: kalyeah-concept-to-ortho
description: >-
  Gate 1.5 for Kalyeah: turn concept or splash art into an approved 4-view
  35-degree A-pose ortho turnaround, set Blender reference planes and QA
  cameras, sculpt the high-poly by hand from the canonical template, and bring
  external sculpts in with kalyeah_prep_highpoly.py. Use when the contract is
  frozen and before wrapping or modeling a hero or organic construct.
---

# Kalyeah concept to ortho (Gate 1.5)

Paths are inside the hub skill folder `../kalyeah-3d-pipeline/`. Full method: `references/concept_to_3d_accuracy_bridge.md`. Gate type: **pre-flight**, needs a validated contract.

Kalyeah uses no image-to-3D generation. The high-poly is always modeled or sculpted by hand.

## Steps

1. **Diagnose the concept.** Note perspective distortion (lens, low angle, foreshortened limbs), dynamic pose and hidden joint centers. Section 2 of the reference triages the concept; section 4 covers de-distortion.
2. **Get the turnaround.** The deliverable is a 4-view (front, back, left, right) orthographic sheet in a neutral 35° A-pose, flat neutral lighting, for two layers: bare body and clothed. You cannot paint it, so ask the user for it. If it does not exist yet, write the exact brief for the concept artist from section 3.
3. **Check proportions** against the contract archetype in `resources/kalyeah_spec.json` `archetypes` (height, head ratio, shoulder width). Resolve the unseen back and the right-shoulder aim lane on the back view.
4. **Set up Blender.** Add reference planes and the `CAM_QA_*` cameras with `ortho_scale = target height × 1.15` (section 6).
5. **Sculpt the high-poly by hand** on a copy of `assets/templates/kalyeah_base_<archetype>.blend`. Build gear, masks and footwear as separate objects (section 5).
6. **Normalize external sculpts.** A sculpt from ZBrush or another file goes through `scripts/kalyeah_prep_highpoly.py`:

   ```sh
   blender -b --factory-startup --python-exit-code 1 -P scripts/kalyeah_prep_highpoly.py -- \
     --in-file sculpt/hero_bare_high.fbx --archetype agile \
     --landmarks-out work/landmarks.json --save work/hero_highpoly.blend
   ```

   For a sculpt already in the open file, use `--objects <name>` instead of `--in-file`. Pass every check in the reference's section 5.1 table.
7. **Sign off.** The user approves the orthos and proportions. Section 8 is the checklist.

## Gate

Revision, cap 3: `scripts/kalyeah_visual_diff_qa.py` with `--ref-ortho <view png> --ortho-view front|back|left|right` must meet `visual_qa_6cam.visual_diff_thresholds`. After 3 rounds, escalate with the red/cyan diff PNG, because the 2D views may contradict each other.

## Hand off

`kalyeah-hero` for heroes, `kalyeah-constructs` for organic constructs.
