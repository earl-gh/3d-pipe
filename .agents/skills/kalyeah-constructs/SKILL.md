---
name: kalyeah-constructs
description: >-
  Kalyeah non-humanoid constructs: drones, turrets, mechs, pets, deployable
  barriers and traps. Covers the three budget tiers, the single-axis
  mechanical rig, quadruped rigs, team readability and --mode construct QA.
  Use when building, rigging or checking any Kalyeah summon, deployable,
  vehicle-like mech or companion creature.
---

# Kalyeah constructs

Paths are inside the hub skill folder `../kalyeah-3d-pipeline/`. Gate type: **pre-flight**. It needs a validated Bank D contract.

## Load

- `references/non_humanoid_constructs_pipeline.md`: tiers (section 1), the mechanical rig (2), quadruped pets (3), deployables (4) and QA (5).
- Spec keys: `construct_budgets.micro_deployable`, `construct_budgets.turret_or_pet`, `construct_budgets.mech_or_large_summon`.

## Steps

1. **Pick the tier** from the contract and read its triangle, bone and material caps in `construct_budgets`.
2. **Model by hand.** Hard surface follows the weapon prep approach (`scripts/kalyeah_hardsurface_weapon_prep.py --apply-fwn`). Organic pets go through `kalyeah-concept-to-ortho` first. Kalyeah uses no image-to-3D.
3. **Rig.**
   - Mechanical: the single-axis chain `root → base → yaw → pitch → recoil → socket_muzzle`.
   - Pets: the quadruped rig from section 3.
4. **Texture** with `kalyeah-texturing`. **Animate** with `kalyeah-animation`.
5. **QA:**

   ```sh
   blender -b construct.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_qa_gate.py -- \
     --mode construct --construct-tier turret_or_pet --contract <c>.json --out-json qa/construct_qa.json
   ```

   Without `--construct-tier`, the tier comes from the contract's `construct_spec.construct_tier`.

## Hand off

`kalyeah-qa-export`, then `kalyeah-unity`.
