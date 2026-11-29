---
name: kalyeah-environment
description: >-
  Kalyeah arenas and world art: 4 m modular kits and the greybox traversal
  metrics for 3P acrobatics, 128 px trim-sheet V-bands, collision and
  lightmap UVs, stylized foliage, terrain and water vertex colors,
  pre-fractured breakables, and the Ring 2 and Ring 3 distant vistas. Use when
  building, checking or exporting a Kalyeah map, kit piece, prop, tree, cover
  object or skyline ("heroes get lost against the walls", "camera clips the
  ceiling").
---

# Kalyeah environment

Paths are in the hub folder `../kalyeah-3d-pipeline/`. This skill needs a validated Bank C contract.

## Rules

- **Calm background.**
  - Rule: playable walls and floors stay inside `non_character_budgets.calm_env_albedo_srgb` and `calm_env_max_hsv_saturation`, with clean areas of rest at hero eye height.
  - Why: heroes own the screen, and heads read in under 50 ms.
- **Zone color goes on trim bands, banners, signs and floor stripes,** above or below head height. Never use it as busy wallpaper behind sightlines.
- **Build for third-person acrobatics.**
  - Rule: corridors, ceilings, cover heights, jumps and airspace come from `level_metrics`.
  - Why: real-world 2.4 m rooms trap the camera and double jumps.
- **Two collision channels:** smooth `UBX_` player walls that never snag, plus separate weapon-trace hulls.
- **Breakables:**
  - Rule: never lightmap them; light them with probes. Use pre-fracture plus prefab swap, not runtime fracture.
  - Why: baked shadows float when cover breaks.
- **Vistas:** Ring 2 and Ring 3 stay inside the draw-call cap, with no colliders and no shadow casters.
- **Decals are mesh decals** (`Kalyeah_Decal_Mesh_URP`). Never use URP DBuffer decals.
- **No image-to-3D, even for blockouts.** Greybox from kit pieces by hand.

## Load

- `references/environment_and_vista_pipeline.md`:

  | Section | Covers |
  | :--- | :--- |
  | 2 | Readability |
  | 3 | Traversal metrics |
  | 4 | Kits and trim |
  | 5 | Ground, foliage and decals |
  | 6 | Breakables |
  | 7 | Vistas |
  | 8 | Arena truth QA |
  | 9 | Commands |

- Examples: `examples/arena_vista_recipe_example.json`, `examples/vfx_foliage_breakable_recipes.json`.
- Spec keys: `level_metrics`, `trim_sheet_v_bands_2048`, `non_character_budgets`, `physics_layers`, `audio_surface_registry`.

## Steps

1. **Greybox** on the 4 m grid against `level_metrics`.
2. **Trim UVs:** `scripts/kalyeah_uv_td_pack.py --object <piece> --mode trim --px-per-m 512 --save kit_uv.blend`.
3. **Foliage:** `scripts/kalyeah_foliage_prep.py --canopy <obj> --trunk <obj> --alpha-image <png> --save tree.blend --out-json qa/foliage_qa.json`.
4. **Ground, water and breakables:** `scripts/kalyeah_env_terrain_breakable.py --mode ground|water|breakable --target <obj>`. For breakables, add `--chunks 8 --seed 42`.
5. **Vistas:** `scripts/kalyeah_vista_builder.py --recipe arena_vista_recipe.json --out-fbx SM_Arena_Vista.fbx`.
6. **Texture** trim sheets with `kalyeah-texturing`, baking with `kalyeah_bake_and_synth.py --calm-env`. Lighting and probes go to `kalyeah-unity`.

## Gate

Revision, at most 3 rounds. The kit QA and export must pass:

```sh
blender -b arena_kit.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_env_qa_and_export.py -- \
  --grid 4.0 --gen-collision auto --gen-lods --out-dir export/env
```

It checks the grid, ceilings, face-weighted normals, Z-fighting, lightmap UVs, colliders and the FBX round trip. Then run the arena truth QA (section 8).

## Hand off

`kalyeah-qa-export` for the handoff, then `kalyeah-unity`.
