---
name: kalyeah-environment
description: >-
  Kalyeah arenas and world art: 4 m modular kits and the greybox traversal
  metrics, the 128 px trim-sheet V-bands, collision and lightmap UVs, stylized
  foliage, terrain and water vertex colors, pre-fractured breakables, and the
  Ring 2 and Ring 3 distant vistas. Use when building, checking or exporting a
  Kalyeah map, kit piece, prop, tree, cover object or skyline.
---

# Kalyeah environment

Paths are inside the hub skill folder `../kalyeah-3d-pipeline/`. Gate type: **pre-flight**. It needs a validated Bank C contract.

## Load

- `references/environment_and_vista_pipeline.md`:
  - section 3: traversal metrics
  - section 4: kits and trim sheets
  - section 5: ground, foliage and decals
  - section 6: breakables
  - section 7: vistas
  - section 8: the arena truth QA
  - section 9: commands
- Examples: `examples/arena_vista_recipe_example.json`, `examples/vfx_foliage_breakable_recipes.json`.
- Spec keys: `level_metrics`, `trim_sheet_v_bands_2048`, `non_character_budgets`, `physics_layers`, `audio_surface_registry`.

## Steps

1. **Greybox** on the 4 m grid. Check corridors, ceilings, cover heights and jump gaps against `level_metrics`.
2. **Trim UVs:** `scripts/kalyeah_uv_td_pack.py --object <piece> --mode trim --px-per-m 512 --save kit_uv.blend`.
3. **Kit QA and export:**

   ```sh
   blender -b arena_kit.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_env_qa_and_export.py -- \
     --grid 4.0 --gen-collision auto --gen-lods --out-dir export/env
   ```

4. **Foliage:** `scripts/kalyeah_foliage_prep.py --canopy <obj> --trunk <obj> --alpha-image <png> --save tree.blend --out-json qa/foliage_qa.json`.
5. **Ground, water and breakables:** `scripts/kalyeah_env_terrain_breakable.py --mode ground|water|breakable --target <obj>`. For breakables, add `--chunks 8 --seed 42`.
6. **Vistas:** `scripts/kalyeah_vista_builder.py --recipe arena_vista_recipe.json --out-fbx SM_Arena_Vista.fbx`. The Ring 2 and Ring 3 total stays within the draw-call cap.
7. **Lighting and probes** go to `kalyeah-unity`.

## Never

- Use URP DBuffer decals. Use mesh decals (`Kalyeah_Decal_Mesh_URP`).
- Lightmap a `_Breakable` piece. Light it with probes and use prefab swap, not runtime fracture.
- Put colliders or shadow casters on vista rings.
- No image-to-3D, even for blockouts. Build them from kit pieces by hand.
