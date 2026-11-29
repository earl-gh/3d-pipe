---
name: kalyeah-vfx
description: >-
  Kalyeah ability VFX: 3D effect meshes (beams, shields and domes, polar-UV
  shockwave rings, AoE telegraphs, projectiles, smears), vertex-color and UV2
  flow packing, flipbooks, the VFX uber shader, 6v6 overdraw caps, pooled
  shells and tracers, and ambient weather. Use when building or budgeting any
  Kalyeah ability effect or world FX.
---

# Kalyeah VFX

Paths are inside the hub skill folder `../kalyeah-3d-pipeline/`. Gate type: **pre-flight**. It needs a validated contract.

## Load

- `references/vfx_ability_mesh_pipeline.md`:
  - section 1: mesh archetypes
  - section 2: VC and UV2 packing
  - section 3: flipbooks
  - section 4: the uber shader
  - section 5: overdraw
  - section 6: pooled ballistics
  - section 7: weather
- Spec key: `vfx_budgets`.
- Example: the `vfx_ability_meshes` block in `examples/vfx_foliage_breakable_recipes.json`.

## Steps

1. **Build base meshes:** `scripts/kalyeah_hardsurface_weapon_prep.py --build-vfx smear|shockwave|beam|all --save vfx_kit.blend`. Shape anything else by hand.
2. **Pack data.** Use vertex colors R/G/B/A and UV2 flow per section 2. Flipbooks are `4×4` or `8×8`.
3. **Validate:** `scripts/kalyeah_env_terrain_breakable.py --mode qa_vfx --target <obj>` checks polar UVs and vertex colors.
4. **Shader and budget.** Use `Kalyeah_VFX_Uber_URP` (SRP Batcher safe). Keep ultimate overdraw within the section 5 cap. There are no depth soft particles on Low or Mid tiers.
5. **Unity integration** and combat-state shaders go to `kalyeah-unity`.

## Never

- Use transparency stacking past the overdraw cap, or per-instance `MaterialPropertyBlock`.
