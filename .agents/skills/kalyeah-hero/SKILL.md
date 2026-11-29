---
name: kalyeah-hero
description: >-
  Build a Kalyeah hero from the canonical base_kid, base_agile or base_heavy
  template: landmark wrap onto the hand-made sculpt, modular gear skinning,
  UVs and texel density, LOD1/LOD2, driven by kalyeah_hero_pipeline.py. Use
  when modeling, wrapping, rigging, UV-ing or LOD-ing a Kalyeah hero, or when
  a hero's proportions, hitbox, bones, sockets or silhouette are wrong
  ("cape blocks my crosshair", "too many bones", "hat is unfair").
---

# Kalyeah hero build

Paths are in the hub folder `../kalyeah-3d-pipeline/`. This skill needs a validated contract and Gate 1.5 sign-off.

## Rules

- **Start from a template, never a blank file.**
  - The archetype templates carry the skeleton, sockets, morphs and landmarks.
  - Regenerate them with `scripts/kalyeah_template_rig_builder.py --out-dir assets/templates`. Never edit them in place.
- **Aim lane clear.**
  - Rule: no collar, cape, pauldron or hair may cross `tps_camera_rig.aim_lane_clear_zone_m`.
  - Why: the camera sits behind the right shoulder.
- **Fair silhouette.**
  - Rule: hats, capes and pauldrons stay inside `archetypes.<archetype>.overhang_caps_m`.
  - Why: geometry that cannot be hit misleads aim.
- **Exaggerate for third person.**
  - Rule: scale hands, feet and weapon per `archetypes.<archetype>.exaggeration_3p`.
  - Why: they must read from 2.45 m.
- **Two SkinnedMeshRenderers.**
  - Rule: author 6–8 clean parts, then merge into `SK_Hero_Body` and `SK_Hero_GearHair`, with at most 2 opaque gameplay materials.
  - Why: 12 heroes then cost only 24 draw calls.
- **Gear is separate and skinned by role:** rigid, leaf chain or foot-toe split. Never fuse gear into the body.
- **Rig:**
  - 35° relaxed A-pose bind.
  - Twist bones are children of their limb bones.
  - Unity uses the Generic rig.
  - Keep the 6 body sockets.
  - `socket_muzzle` belongs on the weapon.
- **No image-to-3D meshes.** The wrap target is a hand-made sculpt.

## Load

- `references/hero_archetypes_and_hitboxes.md`: archetypes, hurtboxes, the 62-bone skeleton, landmarks and the template checklist.
- `references/engineering_invariants.md`: the full invariant text.
- Spec keys: `archetypes`, `hero_budgets`, `skeleton_contract`, `lod_generation`, `tps_camera_rig`.

## Steps

1. **Recipe.** Copy `examples/hero_recipe_example.json`. Set `contract_json`, `archetype` and `highpoly_prep`.
2. **Dry run.** It needs no Blender:

   ```sh
   python3 scripts/kalyeah_hero_pipeline.py --contract <c>.json --recipe <r>.json \
     --work-dir build/<hero> --dry-run --plan-out build/<hero>/plan.json
   ```

3. **Run.** Drop `--dry-run`, or use `--from-stage` and `--to-stage`. The stages run in this order:
   - `prep_highpoly`
   - `wrap_template` (`kalyeah_wrap_template.py`)
   - `modular_gear_rig` (`kalyeah_modular_gear_rig.py`)
   - `uv_td_pack` (`kalyeah_uv_td_pack.py --mode hero`)
   - hair and face (`kalyeah-face-hair`)
   - bake (`kalyeah-texturing`)
   - ROM (`kalyeah-animation`)
   - `lod_generate` (`kalyeah_lod_generator.py`)
   - `qa_gate` and `export_unity` (`kalyeah-qa-export`)
4. **Checkpoints.** The run stops at `after_wrap`, `after_bake_synth` and `after_240f_rom`. Open each PNG before continuing.

## Gate

- Pre-flight: the dry run prints `"ready_to_run": true`. If it is false, `missing_inputs` names what a person must provide.
- Revision, at most 3 rounds: each checkpoint report has no errors. Bone, spring and morph counts per LOD stay inside `hero_budgets`.

## Hand off

`kalyeah-face-hair`, then `kalyeah-texturing`, then `kalyeah-animation`, then `kalyeah-qa-export`.
