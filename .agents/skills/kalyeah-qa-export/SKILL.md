---
name: kalyeah-qa-export
description: >-
  Kalyeah QA and shipping: the spec and contract QA gate (--mode hero, weapon,
  prop or construct), closed-loop visual diff with mobile legibility and
  colorblind checks, 2-SMR Unity FBX export with round-trip verification and
  the 6-camera truth sheet, VAL-01 naming, CI and handoff. Use when checking,
  exporting or handing off any Kalyeah asset, or when asked whether an asset
  passes.
---

# Kalyeah QA and export

Paths are inside the hub skill folder `../kalyeah-3d-pipeline/`. A pure QA or export request starts here, with no contract interview. Pass `--contract` when one exists.

## Load

- `references/studio_ops_vcs_ci_handoff.md`: Unity folder tree, VAL-01 naming, prefab builder, Addressables, LFS and typemap, CI, profiling, handoffs.
- Spec keys: `visual_qa_6cam`, `fbx_export_unity_skeletal`, `naming_conventions`.

## Steps

1. **QA gate.** Use `--mode weapon`, `prop` or `construct` to match the asset:

   ```sh
   blender -b asset.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_qa_gate.py -- \
     --mode hero --contract <c>.json --out-json qa/qa_report.json
   ```

   It must report `"pass": true` and `error_count` 0.
2. **Visual diff**, one ortho view per run:

   ```sh
   blender -b asset.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_visual_diff_qa.py -- \
     --contract <c>.json --ref-ortho refs/front.png --ortho-view front --out-dir qa/visual --out-json qa/visual/front.json
   ```

   It must meet `visual_qa_6cam.visual_diff_thresholds`. Open the diff PNG and look at it.
3. **Export the hero:**

   ```sh
   blender -b hero.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_export_unity.py -- \
     --hero <Name> --out-fbx export/SK_<Name>.fbx --sheet qa/<Name>_6cam.png
   ```

   The round trip must show armature scale `[1,1,1]`, no stray leaf bones, kept custom normals and at most 2 SMRs. Open the 6-camera sheet. Environment kits export through `kalyeah-environment`.
4. **Hand off** using the folder tree and naming from the studio ops reference. Unity import goes to `kalyeah-unity`.

## Revision loop

Fix the root cause and rerun. After 3 failed rounds, or a round that does not reduce failures, escalate: show the failing metric, the report JSON and the PNG. Never lower a threshold to pass.

## Report

List every gate as `pass`, `fail` or `not run`, with its command and key output. Without Blender, every gate here is `not run`.
