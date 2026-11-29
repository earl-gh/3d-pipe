---
name: kalyeah-vfx
description: >-
  Kalyeah ability VFX for 6v6 mobile: 3D effect meshes (beams, shields and
  domes, polar-UV shockwave rings, AoE telegraphs, projectiles, smears),
  vertex-color and UV2 flow packing, flipbooks, the VFX uber shader, ultimate
  overdraw caps, pooled shells and tracers, and ambient weather. Use when
  building or budgeting any Kalyeah ability effect or world FX ("ult clash
  drops frames", "smoke blinds the player").
---

# Kalyeah VFX

Paths are in the hub folder `../kalyeah-3d-pipeline/`. This skill needs a validated contract.

## Rules

- **Meshes before particles.** Shaped 3D meshes with scrolling UVs beat stacks of billboards on overdraw.
- **Overdraw caps per URP tier** come from section 5 of the reference.
  - Why: 4–6 simultaneous ultimates thermally throttle mobile GPUs.
- **No depth soft particles on any tier.** Use `VC.A` and near-fade instead.
- **Never blind the aim lane.** Fade emission within 1.8 m of the camera (`_NearFadeStart`, `_NearFadeRange`).
- **Premultiplied alpha in daylight.** Keep additive blending for laser cores and sparks.
  - Why: additive turns into white soup in sunlit arenas.
- **Tight-cut polygon sprites,** not square quads.
- **Team tells** use `colorblind_team_palettes`. AoE telegraphs stay visible to their full range.
- **SRP Batcher safe:** use `Kalyeah_VFX_Uber_URP`. Never use per-instance `MaterialPropertyBlock`.

## Load

- `references/vfx_ability_mesh_pipeline.md`:

  | Section | Covers |
  | :--- | :--- |
  | 1 | Mesh archetypes |
  | 2 | VC and UV2 packing |
  | 3 | Flipbooks |
  | 4 | Uber shader |
  | 5 | Overdraw |
  | 6 | Pooled ballistics |
  | 7 | Weather |

- Spec keys: `vfx_budgets`, `colorblind_team_palettes`.
- Example: the `vfx_ability_meshes` block in `examples/vfx_foliage_breakable_recipes.json`.

## Steps

1. **Base meshes:** `scripts/kalyeah_hardsurface_weapon_prep.py --build-vfx smear|shockwave|beam|all --save vfx_kit.blend`. Shape anything else by hand.
2. **Pack** vertex colors R/G/B/A and UV2 flow per section 2. Flipbooks are `4×4` or `8×8`.
3. **Pool** shells and tracers per section 6. Never `Instantiate` mid-fight.

## Gate

- Revision, at most 3 rounds: `scripts/kalyeah_env_terrain_breakable.py --mode qa_vfx --target <obj>` passes.
- In Unity, a 6v6 ultimate-clash capture stays inside the section 5 caps. Without Unity, report it `not run`.

## Hand off

`kalyeah-unity`.
