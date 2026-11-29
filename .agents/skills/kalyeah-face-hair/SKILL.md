---
name: kalyeah-face-hair
description: >-
  Kalyeah faces, eyes and hair: L/R facial BlendShapes and visemes,
  cornea-safe progressive blinks, gameplay versus lobby eyes, VALORANT ribbon
  hair with dome normals, and capes and cloth with Magica Cloth 2 or spring
  bones. Use when building or fixing a Kalyeah hero's face, eyes, lip-sync,
  hair, cape or other secondary motion.
---

# Kalyeah face and hair

Paths are inside the hub skill folder `../kalyeah-3d-pipeline/`. Gate type: **pre-flight**. It needs a wrapped hero from `kalyeah-hero`.

## Load

- Faces, eyes, blinks and visemes: `references/facial_and_eye_pipeline.md`.
- Hair, capes, cloth colliders and the hitstop freeze: `references/hair_and_secondary_dynamics.md`.
- Spec keys: `facial_rig_contract`, `hero_budgets`.

## Face

1. Transfer and split the morphs, then check blink clearance:

   ```sh
   blender -b hero.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_facial_blendshapes.py -- \
     --target SK_Hero_Body --split-lr --check-blink --fix-cornea-clip --out-json qa/facial_report.json
   ```

2. BlendShapes live only on `SK_Hero_Body`. In Unity, set `Blend Shape Normals = Import`.
3. Blinks go `Blink_Half` then `Blink_Full`, or use eyelid bones. Never use a linear blink that clips the cornea.
4. The gameplay eye is opaque and stays inside the 2-material cap. Glossy cornea shells belong only to the lobby tier.

## Hair and cloth

1. Choose between sculpted ribbons (the default) and cutout cards using the reference's TBDR matrix.
2. Apply dome normals and ribbon UVs:

   ```sh
   blender -b hero.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_hair_normals_uv.py -- \
     --object SK_Hero_Hair --dome-blend 0.68 --save hero_hair.blend
   ```

3. Capes and skirts get zero leg weight. Skin them with `scripts/kalyeah_modular_gear_rig.py --skin-mode leaf_chain_only`.
4. Spring-bone caps per LOD are in `hero_budgets`. LOD2 has none.

## Gate

Revision, cap 3. Facial report: no blink clearance failures. Hero ROM (`kalyeah-animation`): no cloth poke-through.
