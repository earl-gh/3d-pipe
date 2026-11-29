---
name: kalyeah-skins
description: >-
  Kalyeah live-service skins and cosmetics: the four cosmetic tiers, locked
  neck, wrist, waist and ankle cut-seam rings, strip-and-seal of hidden body
  faces, Unity SkinnedMeshRenderer bone rebinding, skin leaf chains, and
  10 KB RGBA zone-mask chroma tints. Use when planning or building a Kalyeah
  skin, chroma, recolor or swappable cosmetic part.
---

# Kalyeah skins and cosmetics

Paths are inside the hub skill folder `../kalyeah-3d-pipeline/`. Gate type: **pre-flight**. It needs the base hero from `kalyeah-hero` and a skin contract.

## Load

- `references/modular_skins_and_cosmetics.md`:
  - section 1: tiers
  - section 2: cut-seam rings
  - section 3: strip-and-seal
  - section 4: SMR rebinding and leaf chains
  - section 5: chroma tint

## Steps

1. **Pick the tier** (section 1). It sets the VRAM and engineering cost, from a chroma tint up to a full model swap.
2. **Respect the rings.** Swappable parts meet the body only at the locked cut-seam rings, with matching vertex count, seam weights and split normals.
3. **Strip and seal** body faces hidden under opaque gear:

   ```sh
   blender -b hero_skin.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_modular_gear_rig.py -- \
     --armature Rig_Hero --body SK_Hero_Body --strip-by SM_Jacket SM_Pants --border-rings 2 --save hero_skin_rigged.blend
   ```

   Add `--seal-borders` only where an opening shows the border. Keep the full anatomy under any gear the contract marks as toggleable.
4. **Chroma** is a zone-mask material instance (section 5), not a new texture set.
5. **Rebind in Unity** by bone name onto the shared Generic skeleton (section 4).

## Never

- Use `MaterialPropertyBlock` for chromas, because it breaks the SRP Batcher.
- Change ring vertex counts or seam weights. Every existing skin depends on them.

## Hand off

`kalyeah-texturing`, then `kalyeah-qa-export`.
