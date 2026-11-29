---
name: kalyeah-qa-export
description: >-
  Kalyeah QA and shipping: the spec and contract QA gate (--mode hero, weapon,
  prop or construct), closed-loop visual diff with 420 px phone legibility
  and colorblind team checks, 2-SMR Unity FBX export with round-trip
  verification and the 6-camera truth sheet, VAL-01 naming, CI and handoff.
  Use when checking, exporting or handing off any Kalyeah asset, or when asked
  "does it pass?", "is it ready?" or "export it".
---

# Kalyeah QA and export

Paths are in the hub folder `../kalyeah-3d-pipeline/`. A pure QA or export request starts here, with no contract interview. Pass `--contract` when a contract exists.

## Rules

- **Never lower a threshold to pass.** A failing gate reports the failure.
- **Look at the pictures.** Open the diff PNG and the 6-camera sheet. Numbers alone miss bad silhouettes.
- **Fix the root cause once, in the shared stage** (wrap, bake or gear), not by hand-patching the export.
- **Names follow `naming_conventions`** (VAL-01). Folders follow the studio ops tree.

## Load

- `references/studio_ops_vcs_ci_handoff.md`: Unity folder tree, VAL-01, prefab builder, Addressables, LFS and typemap, CI, profiling and handoffs.
- Spec keys: `visual_qa_6cam`, `fbx_export_unity_skeletal`, `naming_conventions`.

## Steps

1. **QA gate.** Use `--mode weapon`, `prop` or `construct` to match the asset:

   ```sh
   blender -b asset.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_qa_gate.py -- \
     --mode hero --contract <c>.json --out-json qa/qa_report.json
   ```

2. **Visual diff,** one ortho view per run:

   ```sh
   blender -b asset.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_visual_diff_qa.py -- \
     --contract <c>.json --ref-ortho refs/front.png --ortho-view front --out-dir qa/visual --out-json qa/visual/front.json
   ```

3. **Export** a hero (environment kits export through `kalyeah-environment`):

   ```sh
   blender -b hero.blend --factory-startup --python-exit-code 1 -P scripts/kalyeah_export_unity.py -- \
     --hero <Name> --out-fbx export/SK_<Name>.fbx --sheet qa/<Name>_6cam.png
   ```

4. **Edits to existing assets:** diff the snapshots from `scripts/kalyeah_scene_snapshot.py` with `python3 tools/kalyeah_scene_diff.py before.json after.json --allow <object>`. It must print `surgical`.
5. **Hand off** using the studio ops folder tree.

## Gate

Revision, at most 3 rounds, or fewer if a round does not reduce the failures. Then escalate with the metric, the report JSON and the PNG.

- **QA gate:** `"pass": true`, `error_count` 0.
- **Visual diff:** meets `visual_qa_6cam.visual_diff_thresholds`.
- **Export round trip:**
  - armature scale `[1,1,1]`
  - no stray leaf bones
  - custom normals kept
  - at most 2 SMRs

## Hand off

`kalyeah-unity`. Report every gate as `pass`, `fail` or `not run`. Without the Blender app, run the scripts through `bpy` (see the router); only a missing input makes a gate `not run`.
