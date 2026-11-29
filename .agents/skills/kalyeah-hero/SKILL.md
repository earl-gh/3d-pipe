---
name: kalyeah-hero
description: >-
  Build a Kalyeah hero from the canonical base_kid, base_agile or base_heavy
  template: landmark wrap onto the hand-made sculpt, modular gear skinning,
  UVs and texel density, LOD1/LOD2, driven by kalyeah_hero_pipeline.py. Use
  when modeling, wrapping, rigging, UV-ing or LOD-ing a Kalyeah hero, or
  checking hero proportions, hitboxes, bones or sockets.
---

# Kalyeah hero build

Paths are inside the hub skill folder `../kalyeah-3d-pipeline/`. Gate type: **pre-flight**. It needs a validated contract and, for a new hero, the Gate 1.5 sign-off from `kalyeah-concept-to-ortho`.

## Load

- `references/hero_archetypes_and_hitboxes.md`: archetypes, hurtboxes and overhang caps, the 62-bone skeleton, landmarks, and the template checklist.
- `references/engineering_invariants.md`: the full hero invariants.
- Spec keys: `archetypes`, `hero_budgets`, `skeleton_contract`, `lod_generation`.

## Steps

1. **Recipe.** Copy `examples/hero_recipe_example.json` and point `contract_json`, `archetype` and `highpoly_prep` at this hero.
2. **Dry run.** This works in plain Python 3, no Blender:

   ```sh
   python3 scripts/kalyeah_hero_pipeline.py --contract <c>.json --recipe <r>.json \
     --work-dir build/<hero> --dry-run --plan-out build/<hero>/plan.json
   ```

   Fix anything that does not print `"ok": true`.
3. **Run the stages** with the same command without `--dry-run`, or one stage at a time with `--from-stage` and `--to-stage`. Stage order: `prep_highpoly`, `wrap_template` (`kalyeah_wrap_template.py`), `modular_gear_rig` (`kalyeah_modular_gear_rig.py`), `uv_td_pack` (`kalyeah_uv_td_pack.py --mode hero`), hair and face, bake, ROM, `lod_generate` (`kalyeah_lod_generator.py`), `qa_gate`, `export_unity`.
4. **Hand off the specialist stages.**
   - Hair and face: `kalyeah-face-hair`.
   - Bake: `kalyeah-texturing`.
   - ROM and clips: `kalyeah-animation`.
   - QA and export: `kalyeah-qa-export`.
5. **Checkpoints.** The orchestrator stops at `after_wrap`, `after_bake_synth` and `after_240f_rom`. Open each checkpoint PNG before you continue.

## Invariants (values in the spec)

- Export at most 2 SkinnedMeshRenderers, `SK_Hero_Body` and `SK_Hero_GearHair`, with at most 2 opaque gameplay materials.
- Bind in a 35° relaxed A-pose. Twist bones are children of their limb bones. Unity uses a Generic runtime rig.
- Keep the 6 body sockets. `socket_muzzle` lives on the weapon, never on the hero.
- Deform-bone, spring-bone and morph caps per LOD: `hero_budgets`.
- Gear is separate meshes, skinned by role. Never fuse gear into the body.

## Never

- No image-to-3D meshes. Model and wrap only onto a hand-made sculpt.
- Edit `assets/templates/*.blend` in place. Rebuild them with `scripts/kalyeah_template_rig_builder.py --out-dir assets/templates`.
