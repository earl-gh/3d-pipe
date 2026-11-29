---
name: kalyeah-animation
description: >-
  Kalyeah animation: retarget Mixamo or Cascadeur clips onto the Kalyeah rig
  with Action channelbags, run the 240-frame ROM stress test, QA clips, write
  AE_* event sidecars, and set up Unity Generic runtime IK, aim offset,
  turn-in-place and interrupt-safe hitboxes. Use when retargeting, keying,
  validating or wiring Kalyeah hero, weapon or construct animation.
---

# Kalyeah animation

Paths are inside the hub skill folder `../kalyeah-3d-pipeline/`. Gate type: **pre-flight**. It needs a rigged asset.

## Load

- Unity runtime IK, aim offset, motion warping, hitbox teardown and ragdoll: `references/unity_generic_animation_runtime.md`.
- Hero movesets, smears and the `AE_*` sidecar contract: `references/weapons_and_animation_pipeline.md` (sections 4–7).
- Batch manifest example: `examples/anim_manifest_example.json`.

## Steps

1. **Retarget** a single clip or a manifest:

   ```sh
   blender -b master_rig.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_anim_retarget.py -- \
     --target-arm Rig_Hero --manifest anim_manifest.json --out-dir export
   ```

   For a single clip, use `--src-fbx run.fbx --clip-name Run_F --loop --out-fbx export/SK_Hero@Run_F.fbx --events-out export/SK_Hero@Run_F.events.json`.
2. **ROM stress test.** Run this on every new hero and every change to gear or cloth:

   ```sh
   blender -b hero.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_rom_channelbags.py -- \
     --armature Rig_Hero --save hero_rom.blend --telemetry-out qa/rom_telemetry.json
   ```

3. **Clip QA** checks gimbal spikes, loop seams, scale keys, root drift and the sidecar schema:

   ```sh
   blender -b hero_rom.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_anim_qa.py -- \
     --armature Rig_Hero --loop --events-json export/SK_Hero@Run_F.events.json --out-json qa/anim_qa.json
   ```

4. **Unity.** Use the Generic rig at runtime; Humanoid is only for offline retargeting. Tear hitboxes and smears down in `StateMachineBehaviour.OnStateExit` so interrupts stay clean.

## Never

- Touch `action.fcurves`. Use Action channelbags, as the scripts do.
- Hand-key acrobatic clips in raw Python. Retarget first (`weapons_and_animation_pipeline.md` section 5).

## Gate

Revision, cap 3: `anim_qa.json` has no errors, and the ROM telemetry shows no poke-through. Otherwise escalate with the telemetry.
