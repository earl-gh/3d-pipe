---
name: kalyeah-animation
description: >-
  Kalyeah animation for Marvel Rivals-style acrobatic 3P combat: retarget
  Mixamo or Cascadeur clips with Action channelbags, the 240-frame ROM stress
  test, clip QA, AE_* event sidecars, smear arcs, and Unity Generic runtime
  IK, aim offset, turn-in-place and interrupt-safe hitboxes. Use when
  retargeting, keying, validating or wiring hero, weapon or construct
  animation ("clip pops at the loop", "hitbox stays on after cancel").
---

# Kalyeah animation

Paths are in the hub folder `../kalyeah-3d-pipeline/`. This skill needs a rigged asset.

## Rules

- **Retarget first; never hand-key acrobatics in raw Python.** The script handles the T to 35° A-pose delta, swing-twist and fingers.
- **Channelbags only.**
  - Rule: never touch `action.fcurves`. `tools/kalyeah_code_lint.py` fails any script that does.
  - Why: Blender 5.x removed it.
- **Generic rig at runtime.** Humanoid is used only offline, for retargeting.
- **Smear arcs, not motion blur.**
  - Rule: use 40–80 triangle ribbon meshes, toggled by `AE_Smear_On` and `AE_Smear_Off`.
  - Why: motion blur costs too much on mobile GPUs and smears readability.
- **Interrupt-safe.**
  - Rule: hitboxes and smears tear down in `StateMachineBehaviour.OnStateExit`.
  - Why: a cancelled attack must never leave a live hitbox.
- **Events live in an `AE_*` JSON sidecar** next to each clip, never only inside the FBX.

## Load

- `references/unity_generic_animation_runtime.md`: foot and hand IK, mesh-space aim offset, turn-in-place, motion warping, teardown, ACL tiers and ragdoll.
- `references/weapons_and_animation_pipeline.md`, sections 4–7: smears, the retarget pipeline, the 32-clip moveset and the sidecar contract.
- Example: `examples/anim_manifest_example.json`.

## Steps

1. **Retarget** from a manifest:

   ```sh
   blender -b master_rig.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_anim_retarget.py -- \
     --target-arm Rig_Hero --manifest anim_manifest.json --out-dir export
   ```

   For one clip, use `--src-fbx run.fbx --clip-name Run_F --loop --out-fbx export/SK_Hero@Run_F.fbx --events-out export/SK_Hero@Run_F.events.json`.
2. **ROM** every new hero, and after any gear or cloth change:

   ```sh
   blender -b hero.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_rom_channelbags.py -- \
     --armature Rig_Hero --save hero_rom.blend --telemetry-out qa/rom_telemetry.json
   ```

3. **Clip QA:**

   ```sh
   blender -b hero_rom.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_anim_qa.py -- \
     --armature Rig_Hero --loop --events-json export/SK_Hero@Run_F.events.json --out-json qa/anim_qa.json
   ```

## Gate

Revision, at most 3 rounds. `anim_qa.json` has no errors, and the ROM telemetry shows no poke-through. Otherwise escalate with the telemetry JSON.

## Hand off

`kalyeah-qa-export`, then `kalyeah-unity` for runtime wiring.
