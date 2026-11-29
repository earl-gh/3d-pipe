---
name: kalyeah-weapons
description: >-
  Kalyeah third-person weapons and gadgets: hard-surface prep with 1-segment
  bevels and face-weighted normals, exploded bake layout, the weapon
  mechanical skeleton with socket_muzzle, off-hand IK grip, camera-to-muzzle
  parallax and wall-clip, camo UVs and --mode weapon QA. Use when modeling,
  rigging, baking or checking a Kalyeah weapon or hand-held gadget ("bullets
  hit the wall next to me", "gun clips the camera").
---

# Kalyeah weapons and gadgets

Paths are in the hub folder `../kalyeah-3d-pipeline/`. This skill needs a validated Bank B contract.

## Rules

- **`socket_muzzle` lives on the weapon skeleton, never on the hero.** Projectiles spawn there.
- **The crosshair ray starts at the camera, and the bullet at the muzzle.**
  - Clamp the convergence to `tps_camera_rig.aim_convergence_min_clamp_m`.
  - Show a blocked-shot tell when cover blocks the barrel.
  - Why: without this, close shots hit the wall beside the player.
- **Dither near the camera; never make the hero transparent.**
  - Rule: use `tps_camera_rig.proximity_hero_dither`.
  - Why: a transparent queue breaks sorting and doubles overdraw.
- **The off-hand grip is two-bone IK,** with its target exposed under `Optimize Game Objects`.
- **Hard surface:** 1-segment bevels with face-weighted normals. The camo runs along horizontal U.
- **Model by hand.** No image-to-3D.

## Load

- `references/weapons_and_animation_pipeline.md`, sections 1–3: the skeleton contract, IK grip, parallax and wall-clip.
- Example: `examples/weapon_recipe_example.json`.
- Spec keys: `weapon_skeleton_contract`, `gadget_budgets`, `tps_camera_rig`.

## Steps

1. **Prep and rig:**

   ```sh
   blender -b weapon.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_hardsurface_weapon_prep.py -- \
     --weapon-name Rifle_01 --apply-fwn --build-rig --save weapon_rigged.blend
   ```

   Use `--explode-bake` before baking and `--unexplode` after.
2. **UVs:** `scripts/kalyeah_uv_td_pack.py --mode weapon`.
3. **Bake** with `kalyeah-texturing`. Moving parts and grip poses go to `kalyeah-animation`.

## Gate

Revision, at most 3 rounds: `scripts/kalyeah_qa_gate.py --mode weapon --out-json qa/weapon_qa.json` reports `"pass": true`. This includes the grip sitting at the origin.

## Hand off

`kalyeah-qa-export`, then `kalyeah-unity`.
