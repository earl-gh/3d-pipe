---
name: kalyeah-weapons
description: >-
  Kalyeah third-person weapons and gadgets: hard-surface prep with 1-segment
  bevels and face-weighted normals, exploded bake layout, the weapon mechanical
  skeleton with socket_muzzle, off-hand IK grip, camera-to-muzzle parallax,
  camo UVs and --mode weapon QA. Use when modeling, rigging, baking or
  checking a Kalyeah weapon or hand-held gadget.
---

# Kalyeah weapons and gadgets

Paths are inside the hub skill folder `../kalyeah-3d-pipeline/`. Gate type: **pre-flight**. It needs a validated Bank B contract from `kalyeah-contract`.

## Load

- `references/weapons_and_animation_pipeline.md`, sections 1–3: the weapon skeleton contract, the off-hand IK grip, and 3P parallax and wall-clip.
- Example: `examples/weapon_recipe_example.json`.
- Spec keys: `weapon_skeleton_contract`, `gadget_budgets`, `tps_camera_rig`.

## Steps

1. **Model by hand** in clean quads. Kalyeah uses no image-to-3D.
2. **Prep and rig:**

   ```sh
   blender -b weapon.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_hardsurface_weapon_prep.py -- \
     --weapon-name Rifle_01 --apply-fwn --build-rig --save weapon_rigged.blend
   ```

   Add `--explode-bake` to lay out high and low for baking, and `--unexplode` to restore the layout afterwards.
3. **UVs.** Run `scripts/kalyeah_uv_td_pack.py --mode weapon` so camo runs along horizontal U.
4. **Bake** with `kalyeah-texturing`. Moving parts (slide, mag, trigger) and hero grip animations go to `kalyeah-animation`.
5. **QA:** `scripts/kalyeah_qa_gate.py --mode weapon --out-json qa/weapon_qa.json`. This checks that the grip sits at the origin.

## Invariants

- `socket_muzzle` is on the weapon skeleton, not the hero.
- The off-hand grip uses two-bone IK, and its target transform stays exposed under `Optimize Game Objects`.
- Clamp the camera-to-muzzle parallax per the reference, and use the proximity dither, not transparency.

## Hand off

`kalyeah-qa-export` for export, then `kalyeah-unity`.
