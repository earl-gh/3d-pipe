---
name: kalyeah-face-hair
description: >-
  Kalyeah faces, eyes and hair: L/R facial BlendShapes and visemes,
  cornea-safe progressive blinks, gameplay versus lobby eyes, VALORANT ribbon
  hair with dome normals, and capes and cloth with Magica Cloth 2 or spring
  bones. Use when building or fixing a hero's face, eyes, lip-sync, hair,
  cape or secondary motion ("eyelids clip", "hair looks noisy", "cape
  stretches into the legs").
---

# Kalyeah face and hair

Paths are in the hub folder `../kalyeah-3d-pipeline/`. This skill needs a wrapped hero from `kalyeah-hero`.

## Rules

- **BlendShapes live only on `SK_Hero_Body`.** In Unity, set `Blend Shape Normals = Import`.
- **Blinks run `Blink_Half` then `Blink_Full`,** or use eyelid bones. A linear blink cuts through the cornea.
- **Gameplay eyes are opaque and single-mesh,** inside the 2-material cap. Glossy cornea shells belong only to the lobby tier.
- **Hair is sculpted planar ribbons with dome normals** by default.
  - Use cutout cards only where the TBDR matrix allows.
  - Why: alpha-heavy cards cost overdraw and shimmer on mobile.
- **Capes and skirts get zero leg weight.**
  - Rule: they ride leaf chains only.
  - Why: leg weights plus cloth physics double-transform and tear.
- **Cloth freezes on hitstop** (the `timeScale = 0` hook), so impacts read crisply.
- **Spring-bone caps per LOD** come from `hero_budgets`. LOD2 has none.

## Load

- `references/facial_and_eye_pipeline.md`: morphs, visemes, blinks and the eye tiers.
- `references/hair_and_secondary_dynamics.md`: the ribbon versus card matrix, dome normals, cloth colliders and the hitstop hook.
- Spec keys: `facial_rig_contract`, `hero_budgets`.

## Steps

1. **Face:**

   ```sh
   blender -b hero.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_facial_blendshapes.py -- \
     --target SK_Hero_Body --split-lr --check-blink --fix-cornea-clip --out-json qa/facial_report.json
   ```

2. **Hair:**

   ```sh
   blender -b hero.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_hair_normals_uv.py -- \
     --object SK_Hero_Hair --dome-blend 0.68 --save hero_hair.blend
   ```

3. **Cloth skinning:** `scripts/kalyeah_modular_gear_rig.py --skin-mode leaf_chain_only` for capes and skirts.

## Gate

Revision, at most 3 rounds. The facial report shows no blink-clearance failures. The hero ROM (`kalyeah-animation`) shows no cloth poke-through.

## Hand off

`kalyeah-texturing`.
