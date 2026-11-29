---
name: kalyeah-constructs
description: >-
  Kalyeah non-humanoid constructs: drones, turrets, mechs, pets, deployable
  barriers and traps. Covers the three budget tiers, the single-axis
  mechanical rig, quadruped rigs, team readability, pooling and --mode
  construct QA. Use when building, rigging or checking any Kalyeah summon,
  deployable, mech or companion creature.
---

# Kalyeah constructs

Paths are in the hub folder `../kalyeah-3d-pipeline/`. This skill needs a validated Bank D contract.

## Rules

- **Tier sets the budget.** Read the tier's triangle, bone and material caps before you model.
- **Mechanical rigs are a single-axis chain:** `root → base → yaw → pitch → recoil → socket_muzzle`. Pets use the quadruped rig.
- **Team readable.**
  - Rule: opaque constructs use `Kalyeah_StylizedHero_URP` and energy barriers use `Kalyeah_VFX_Uber_URP`, both with team or CVD-mapped Fresnel rims from `colorblind_team_palettes`.
  - Why: a friendly turret must never look like an enemy one.
- **Damage shows through `_MAESMap.A` emissive,** with no extra material. Swap to dissolve or prefab-swap debris only on destruction.
- **Pool at match load. Never `Instantiate` mid-fight.**
- **Model by hand.** No image-to-3D.

## Load

- `references/non_humanoid_constructs_pipeline.md`:

  | Section | Covers |
  | :--- | :--- |
  | 1 | Tiers |
  | 2 | Mechanical rig |
  | 3 | Quadruped pets |
  | 4 | Deployables and team readability |
  | 5 | QA |

- Spec keys: `construct_budgets.micro_deployable`, `construct_budgets.turret_or_pet`, `construct_budgets.mech_or_large_summon`, `colorblind_team_palettes`.

## Steps

1. **Pick the tier** from the contract.
2. **Model.** For hard surface, follow the weapon prep approach (`scripts/kalyeah_hardsurface_weapon_prep.py --apply-fwn`). Organic pets go through `kalyeah-concept-to-ortho` first.
3. **Rig, texture** (`kalyeah-texturing`) **and animate** (`kalyeah-animation`).

## Gate

Revision, at most 3 rounds. This must report `"pass": true`:

```sh
blender -b construct.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_qa_gate.py -- \
  --mode construct --construct-tier turret_or_pet --contract <c>.json --out-json qa/construct_qa.json
```

Without `--construct-tier`, the tier comes from the contract's `construct_spec.construct_tier`.

## Hand off

`kalyeah-qa-export`, then `kalyeah-unity`.
