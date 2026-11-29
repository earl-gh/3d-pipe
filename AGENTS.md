# Agent guide: Kalyeah 3D pipeline

This repo is a skill family that guides an AI coding agent through Kalyeah's 3D asset pipeline: Blender 5.2.2 LTS to Unity URP flagship mobile.

## Start here

For any Kalyeah 3D task, read `.agents/skills/kalyeah-3d-pipeline/SKILL.md` first. It is the router. It tells you which area skill to call and in what order:

| Skill | Area |
| :--- | :--- |
| `kalyeah-contract` | Phase 0 interview and `<asset>_contract.json` |
| `kalyeah-concept-to-ortho` | Concept to ortho turnaround, hand-sculpt intake |
| `kalyeah-hero` | Hero wrap, rig, gear, UVs, LODs |
| `kalyeah-face-hair` | Faces, eyes, visemes, hair, cloth |
| `kalyeah-texturing` | Bakes, `_MAESMap`, VALORANT look |
| `kalyeah-animation` | Retarget, ROM, clip QA, Unity runtime animation |
| `kalyeah-weapons` | Weapons and gadgets |
| `kalyeah-constructs` | Drones, turrets, mechs, pets, deployables |
| `kalyeah-environment` | Arenas, trim sheets, foliage, breakables, vistas |
| `kalyeah-vfx` | Ability VFX meshes and particles |
| `kalyeah-skins` | Skins, chromas, cut-seam rings |
| `kalyeah-unity` | Unity URP import, shaders, lighting, memory |
| `kalyeah-qa-export` | QA gates, visual diff, FBX export, CI |
| `kalyeah-review` | Thermonuclear review of a change before merge |

Each lives at `.agents/skills/<name>/SKILL.md`. If your agent invokes skills by name, invoke it. Otherwise read the file.

## Hard rules

- No image-to-3D generation at any stage. Model and sculpt by hand from the templates in `assets/templates/`.
- New assets start with `kalyeah-contract`. No mesh work before the contract validates.
- Every number comes from `.agents/skills/kalyeah-3d-pipeline/resources/kalyeah_spec.json`.
- A check you could not run is reported `not run`, never `pass`.
- When changing an existing asset: say what you will touch, reproduce the failure first, and touch nothing else (prove it with `kalyeah_scene_diff.py`).
- When corrected, fix it in code or a check first (template, spec, `tools/kalyeah_code_lint.py`, QA gate). Edit prose only for judgment calls, and never write excuses into comments or docs.

## Commands that work without Blender

```sh
python3 tools/lint_skill.py                          # skill family structure and drift
python3 -m unittest tools/test_lint_skill.py         # linter self-tests
python3 tools/kalyeah_code_lint.py <files|folder>    # Kalyeah bans in bpy, C# and shaders you write
python3 tools/validate_contract.py <contract>.json   # needs: pip install jsonschema
python3 tools/kalyeah_scene_diff.py before.json after.json --allow <object>   # was an edit surgical?
python3 .agents/skills/kalyeah-3d-pipeline/scripts/kalyeah_hero_pipeline.py \
  --contract <c>.json --recipe <r>.json --work-dir build/x --dry-run --plan-out build/x/plan.json
```

Every other script runs in Blender 5.2.2 LTS: `blender -b <file>.blend --factory-startup --python-exit-code 1 -P <script>.py -- <args>`. No Blender app? `pip install bpy==5.2.2` (and `apt-get install libegl1` for render steps), then:

```sh
python3 tools/run_in_bpy.py <file.blend> .agents/skills/kalyeah-3d-pipeline/scripts/<script>.py -- <args>
python3 tools/blender_smoke.py      # runs the scripts on the three templates and checks their reports
```

## Agent and person

You can do alone: contracts, every script, QA and export, code lint, reviews, spec answers. A person must provide: concept art and approved orthos, the hand-made sculpt, gear and hair, source clips, and a Unity project. When one is missing, name it and stop that step. Never invent it.

## Editing the skills

Run `python3 tools/lint_skill.py` before you commit. Keep each `SKILL.md` small, and put detail in the hub's `references/`. Behavior tasks are in `evals/kalyeah-3d-pipeline/tasks.json`.
