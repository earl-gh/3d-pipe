---
name: kalyeah-texturing
description: >-
  Kalyeah texturing and lookdev in VALORANT style: the 7 texture laws,
  material presets, smooth-cage Cycles bakes, _MAESMap packing, OpenGL +Y
  normals, ASTC tiers and calm environment albedo. Use when baking, painting,
  packing or reviewing textures or materials for any Kalyeah asset, or when
  something "looks muddy", "looks plastic", "is too noisy" or "blends into
  the wall".
---

# Kalyeah texturing (VALORANT look)

Paths are in the hub folder `../kalyeah-3d-pipeline/`. This skill needs final low-poly UVs and a hand-made high-poly.

## Rules: the 7 texture laws

1. **Areas of rest.**
   - Rule: 60–70% of each surface is clean painterly planes. No pores, weaves, grunge or grit.
   - Why: micro-noise shimmers at phone size.
2. **Hue-shifted shadows.**
   - Rule: every material shifts hue in shadow. Skin goes warm coral, white cloth goes cool lavender, foliage goes teal. Never grey or black.
   - Why: grey shading reads as dead CG plastic.
3. **60-30-10 color and grayscale separation.**
   - Rule: calm base, structural secondary, and a high-chroma accent kept for head, hands, weapon and ability tells. Adjacent zones differ by at least 15% in grayscale.
4. **Baked light anchors.**
   - Rule: the Riot vertical gradient (dark feet, bright head and chest) plus a top-down sky bias (`textures_and_pbr.riot_value_gradient_mult`, `valorant_top_down_hemisphere`).
5. **Blocky smoothness.**
   - Rule: `_MAESMap.G` is clean per material, with no spotted grunge. `_MAESMap.B` metallic is strictly 0 or 1.
6. **Crisp 4–6 px bevel highlights** with tight hue-shifted contact lines. No fuzzy black AO halos.
7. **Heroes and environment separated.**
   - Rule: hero albedo stays inside `textures_and_pbr.albedo_srgb_clamp`. Playable walls stay inside `non_character_budgets.calm_env_albedo_srgb` and `calm_env_max_hsv_saturation`.
   - Why: heroes must never camouflage into the map.

## Load

- `references/valorant_texture_art_direction.md`: the laws in full, face and hair painting, the 17-material atlas, and the anti-pattern checklist.
- Spec key: `textures_and_pbr`, which holds the presets, `_MAESMap` channels, cavity AO tint and ASTC.

## Steps

1. **Bake.** Pairs are `low:high`:

   ```sh
   blender -b hero.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_bake_and_synth.py -- \
     --pairs SM_Hero_Body:HP_Body --res 2048 --out-dir textures --prefix T_Hero_Body
   ```

   Map slots to presets with `--preset-overrides '{"M_Gold":"metal_gold"}'`. Add `--calm-env` for environment assets.
2. **Pack `_MAESMap`** with sRGB off: R = AO (tinted, never raw grey), G = Smoothness (1 − Roughness), B = Metallic, A = Emissive / ult glow.
3. **Normals** are OpenGL +Y.

## Gate

Revision, at most 3 rounds:

- `kalyeah-qa-export`'s visual diff passes at 420 px phone height: vertical value slope, at least 15% zone grayscale delta, CVD team contrast.
- The anti-pattern checklist in section 4 of the reference is clean.

## Hand off

`kalyeah-animation` for heroes, weapons and constructs. `kalyeah-qa-export` for static assets. Chromas go to `kalyeah-skins`.
