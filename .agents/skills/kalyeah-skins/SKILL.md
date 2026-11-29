---
name: kalyeah-skins
description: >-
  Kalyeah live-service skins and cosmetics: the four cosmetic tiers, locked
  neck, wrist, waist and ankle cut-seam rings, strip-and-seal of hidden body
  faces, Unity SkinnedMeshRenderer bone rebinding, skin leaf chains, and
  10 KB RGBA zone-mask chroma tints. Use when planning or building a skin,
  chroma, recolor or swappable cosmetic part ("make a red variant", "new
  outfit for Karding").
---

# Kalyeah skins and cosmetics

Paths are in the hub folder `../kalyeah-3d-pipeline/`. This skill needs the base hero from `kalyeah-hero` and a skin contract.

## Rules

- **Cheapest tier first.** A chroma tint (a zone-mask material instance, about 10 KB) beats a new texture set, which beats a new mesh. Pick the lowest tier that meets the brief.
- **The rings are locked.**
  - Rule: swappable parts meet the body only at the neck, wrist, waist and ankle cut-seam rings. Vertex count, seam weights and split normals must match.
  - Why: every existing skin depends on them.
- **Strip and seal hidden body faces** under opaque outerwear, keeping 1–2 tucked rim loops.
  - Why: hidden faces waste triangles and poke through at LOD1 and LOD2.
- **Keep full anatomy under toggleable gear** (masks, visors, removable jackets) declared in the contract.
- **Never use `MaterialPropertyBlock` for chromas.** It breaks the SRP Batcher.

## Load

- `references/modular_skins_and_cosmetics.md`:

  | Section | Covers |
  | :--- | :--- |
  | 1 | Tiers |
  | 2 | Rings |
  | 3 | Strip-and-seal |
  | 4 | SMR rebinding and leaf chains |
  | 5 | Chroma tint |

## Steps

1. **Pick the tier** (section 1).
2. **Model** new parts by hand to the rings. No image-to-3D.
3. **Strip and seal:**

   ```sh
   blender -b hero_skin.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_modular_gear_rig.py -- \
     --armature Rig_Hero --body SK_Hero_Body --strip-by SM_Jacket SM_Pants --border-rings 2 --save hero_skin_rigged.blend
   ```

   Add `--seal-borders` only where an opening shows the border.
4. **Rebind in Unity** by bone name onto the shared Generic skeleton (section 4).

## Gate

Revision, at most 3 rounds. `kalyeah-qa-export`'s QA gate passes on the skinned hero. Ring seams show no cracks or shading lines in the 6-camera sheet.

## Hand off

`kalyeah-texturing` for new texture sets, then `kalyeah-qa-export`.
