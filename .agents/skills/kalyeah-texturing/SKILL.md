---
name: kalyeah-texturing
description: >-
  Kalyeah texturing and lookdev: the VALORANT texture laws and material
  presets, smooth-cage Cycles bakes, _MAESMap packing, OpenGL +Y normals, ASTC
  tiers and calm environment albedo. Use when baking, painting, packing or
  reviewing textures or materials for any Kalyeah hero, weapon, construct or
  environment asset.
---

# Kalyeah texturing

Paths are inside the hub skill folder `../kalyeah-3d-pipeline/`. Gate type: **pre-flight**. It needs final low-poly UVs and a hand-made high-poly.

## Load

- `references/valorant_texture_art_direction.md`: the 7 texture laws, the material atlas and the presets.
- Spec keys: `textures_and_pbr` (`_MAESMap` channels, albedo clamp, presets), `urp_quality_tiers` (ASTC).

## Steps

1. **Bake and synthesize.** Each pair is `low:high`:

   ```sh
   blender -b hero.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_bake_and_synth.py -- \
     --pairs SM_Hero_Body:HP_Body --res 2048 --out-dir textures --prefix T_Hero_Body
   ```

   Map material slots to presets with `--preset-overrides '{"M_Gold":"metal_gold"}'`. For environment assets, add `--calm-env` to enforce the calm saturation cap.
2. **Pack `_MAESMap`** with sRGB off: R = AO, G = Smoothness (1 − Roughness), B = Metallic, A = Emissive / ult glow.
3. **Normals** are OpenGL +Y.
4. **Look check.** Read the result at 420 px phone height with `kalyeah-qa-export`'s visual diff: vertical value slope, zone contrast and colorblind team contrast.

## Never

- Bake lighting into albedo. Hue-shifted shadows follow the texture laws.
- Use `MaterialPropertyBlock` for per-hero tints. Use the zone-mask chroma material instance from `kalyeah-skins`.
