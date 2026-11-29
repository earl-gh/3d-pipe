---
name: kalyeah-3d-pipeline
description: >-
  Entry point for Kalyeah 3D work: Blender 5.2.2 LTS to Unity URP flagship
  mobile, VALORANT-style stylized PBR, Marvel Rivals-style third-person 6v6
  hero combat. Routes to the right area skill and order of work, and holds the
  shared spec, schemas, scripts and references. Use when a task mentions
  Kalyeah, or asks to make, model, rig, texture, animate, check or export a
  Kalyeah hero, weapon, gadget, construct, map, prop, skin or ability effect;
  when an asset "looks muddy", "blocks the crosshair" or "reads badly on
  phone"; or for a Kalyeah budget or spec value. Not for general Unity
  gameplay code or other projects.
---

# Kalyeah 3D Pipeline: router

Pick the area skill, call it, follow it. Every number lives in `resources/kalyeah_spec.json`.

Area skills are sibling folders, `../kalyeah-<area>/SKILL.md`. Invoke them by name if your agent can; otherwise read the file and follow it.

## What you do, and what a person provides

| You can do alone | A person must provide |
| :--- | :--- |
| Write and validate contracts, run every script, QA gate and export, lint code, review changes, answer spec questions | Concept art and approved 4-view orthos, the hand-made sculpt, gear and hair, source animation clips, a Unity project |

When a right-column input is missing, name it and stop that step. The orchestrator dry run lists these inputs under `missing_inputs` and reports `ready_to_run: false`. Never invent a missing input or mark it approved.

No Blender app? Run `pip install bpy==5.2.2`, then use `python3 tools/run_in_bpy.py <file.blend> <hub>/scripts/<script>.py -- <args>` from the repo root.

## Pick the path

| The user wants | Call |
| :--- | :--- |
| A spec or budget value | Answer from `resources/kalyeah_spec.json`. No skill needed |
| A new asset from concept art, a sketch or a brief | `kalyeah-contract`, then the pipeline below |
| Concept art turned into orthos, or a sculpt brought in | `kalyeah-concept-to-ortho` |
| Hero body, wrap, rig, gear, UVs, LODs | `kalyeah-hero` |
| Faces, eyes, blinks, visemes, hair, capes, cloth | `kalyeah-face-hair` |
| Bakes, `_MAESMap`, the VALORANT look, materials | `kalyeah-texturing` |
| Retargets, ROM tests, clip QA, Unity runtime animation | `kalyeah-animation` |
| Weapons and gadgets | `kalyeah-weapons` |
| Drones, turrets, mechs, pets, deployables | `kalyeah-constructs` |
| Arena kits, trim sheets, foliage, terrain, breakables, vistas | `kalyeah-environment` |
| Ability VFX meshes and particles | `kalyeah-vfx` |
| Skins, chromas, cut-seam rings, cosmetics | `kalyeah-skins` |
| Unity URP import, shaders, lighting, memory, combat states | `kalyeah-unity` |
| QA, visual diff, FBX export, CI, handoff, "does it pass?" | `kalyeah-qa-export` |
| Review a change or branch, "is this good?" | `kalyeah-review` |

## Pipelines by asset type

Run the skills in order; skip a step only when the contract says so. Run `kalyeah-review` before merging any change.

- **Hero:** `kalyeah-contract` → `kalyeah-concept-to-ortho` → `kalyeah-hero` → `kalyeah-face-hair` → `kalyeah-texturing` → `kalyeah-animation` → `kalyeah-qa-export` → `kalyeah-unity`. Add `kalyeah-skins` for skin lines.
- **Weapon or gadget:** `kalyeah-contract` → `kalyeah-weapons` → `kalyeah-texturing` → `kalyeah-animation` → `kalyeah-qa-export` → `kalyeah-unity`.
- **Construct:** `kalyeah-contract` → `kalyeah-concept-to-ortho` (organic only) → `kalyeah-constructs` → `kalyeah-texturing` → `kalyeah-animation` → `kalyeah-qa-export` → `kalyeah-unity`.
- **Map piece, foliage, breakable or vista:** `kalyeah-contract` → `kalyeah-environment` → `kalyeah-texturing` → `kalyeah-qa-export` → `kalyeah-unity`.
- **Ability VFX:** `kalyeah-contract` → `kalyeah-vfx` → `kalyeah-unity`.

## Pillars

These drive every decision. When a rule elsewhere is unclear, decide by these.

1. **Heroes own the screen.**
   - Rule: hero albedo spans `textures_and_pbr.albedo_srgb_clamp`. Playable walls and floors stay calm inside `non_character_budgets.calm_env_albedo_srgb` and `calm_env_max_hsv_saturation`.
   - Why: in a 6v6 fight, an enemy head must read in under 50 ms on a phone.
2. **Calm planes, sharp focal detail.**
   - Rule: keep 60–70% of each surface as clean painterly planes. Detail goes on seams, faces, collars and weapons. No photoreal noise.
   - Why: micro-noise shimmers into static at phone size.
3. **Value hierarchy.**
   - Rule: use 60-30-10 color, at least 15% grayscale separation between adjacent zones, and the Riot vertical gradient (dark feet, bright head and chest). Shadows shift hue; never shade toward grey or black.
   - Why: this is what keeps the VALORANT look from going muddy.
4. **The camera sits behind the right shoulder** (`tps_camera_rig`).
   - Rule: players see the back most of the match, so design and detail it. Keep the right-shoulder aim lane clear (`tps_camera_rig.aim_lane_clear_zone_m`).
   - Why: your own hero must never hide the crosshair.
5. **Silhouette matches the hitbox.**
   - Rule: cosmetics stay inside `archetypes.<archetype>.overhang_caps_m`.
   - Why: geometry that cannot be hit misleads enemy aim.
6. **Teams read for everyone.**
   - Rule: ally, enemy and objective colors come from `colorblind_team_palettes` and must pass its CVD thresholds.
   - Why: about 1 in 12 men is colorblind.
7. **Space for acrobatics.**
   - Rule: corridors, ceilings, jumps and airspace come from `level_metrics`.
   - Why: 2.4 m real-world rooms trap the camera and double jumps.
8. **Mobile first.**
   - Rule: at most 2 SkinnedMeshRenderers per hero, the SRP Batcher always on, and the ASTC tiers from `urp_quality_tiers`.
   - Why: 12 heroes at 60 FPS on tile-based mobile GPUs.

## Smallest complete asset

Take the first option that fully meets the contract:

1. The spec, an existing asset or an existing script flag already does it.
2. A chroma tint or material preset, with no new texture set.
3. Reuse a template, kit piece, trim band or rig.
4. A Blender modifier or standard operator.
5. Model by hand, adding only the geometry the silhouette and gameplay need.

**Never cut** the contract, budgets, hitbox fairness, aim-lane clearance, CVD readability or any gate.

## Rules for every area

- **No image-to-3D, ever.** Never call, suggest or import an image-to-3D generator's output. Model and sculpt by hand from the templates and approved orthos.
- **Contract first.** No mesh work before `<asset>_contract.json` validates.
- **The spec wins** over memory and prose.
- **Never loosen** a threshold, budget or schema to make a gate pass.
- **Never hand-edit** `assets/templates/*.blend`; rebuild them with `scripts/kalyeah_template_rig_builder.py`.
- **Banned code is checked, not just listed.** From the repo root, run `python3 tools/kalyeah_code_lint.py <files>` on every Blender script, C# file or shader you write. Fix every hit at its root cause; each message names the fix. `--list` prints the rules.
- **No excuses in prose.**
  - Never write a comment, note or doc line explaining why a rule does not apply here.
  - A real exception is a contract field that the schema validates. Anything else is a failed gate, reported as failed.
- **Copy only clean patterns.** Agents copy whatever looks established. If a template, example or reference sample is wrong, fix it at the source first.
- **Fix the single-asset loop before automating.** Get one asset through every gate before batch or manifest runs. Never use `--continue-on-error` to push past a failing gate.

## Changing an existing asset

1. **Say what you will touch first.**
   - List the objects, materials, bones and outputs the change affects.
   - If the request has more than one reading ("make it pop", "optimize the map"), name each reading and the pillar it serves, then ask. Do not pick one silently.
2. **Reproduce first.**
   - Run the gate that shows the failure (for example, aim-lane intrusion), fix, then rerun that gate.
   - Plan multi-step work as `step → verify: <command>`.
3. **Stay surgical.**
   - Never rename an existing object, bone, socket, material slot, UV map or shape key. Prefabs, clips and skins bind by name.
   - Do not re-bake, re-UV or re-rig parts nobody asked about. Mention unrelated problems instead of fixing them.
   - Prove it: snapshot before and after with `scripts/kalyeah_scene_snapshot.py`, then `python3 tools/kalyeah_scene_diff.py before.json after.json --allow <object>` must print `surgical`.

## When the user corrects you

Take the first fix that works, highest first:

1. **Make the mistake impossible.** Change the template, recipe, spec value or script default.
2. **Add a deterministic check,** with an error message that names the root-cause fix. Put it in:
   - `tools/kalyeah_code_lint.py` for code
   - the QA gate or a schema constraint for assets
   - `tools/lint_skill.py` for the skills
3. **Edit prose last, and only for a judgment call.** Change the one line that covers it, adding a Bad/Good example. Never add a second line that repeats it, and never turn one correction into an absolute rule.

## Gates and the done report

Every area skill has a gate of one of four types:

- **Pre-flight:** blocks entry until its input exists.
- **Revision:** fix and recheck, at most 3 rounds, or fewer if a round does not reduce the failures.
- **Escalation:** show the failing metric and its JSON or PNG, then wait.
- **Abort:** Unity or a person's input is missing (Blender is always available through `bpy`). Say so, and mark the gates that need it `not run`.

End every task by listing each gate as `pass`, `fail` or `not run`, with its command and key output. Give the path of each artifact the user should look at: truth sheets, diff PNGs, report JSON. Artifacts, not descriptions, are what gets reviewed. Then add one or two lines: what you did not check, and any risk the user must know.

## Shared files in this folder

- `resources/`: `kalyeah_spec.json` (every number) and `schemas/` (`asset_contract.schema.json`, `archetype_template`, `bake_zones`).
- `references/`: the detail, including `references/engineering_invariants.md`, `references/script_catalog.md` and `references/studio_bible_routing.md` (the research bible).
- `scripts/`: Blender scripts, run as `blender -b <file> -P scripts/<script>.py -- <args>`. Plain `python3 scripts/<script>.py` prints its usage.
- `examples/`: contract, recipes, animation manifest.

## Maintaining the skill family

After any edit, run `python3 tools/lint_skill.py` and `python3 -m unittest tools/test_lint_skill.py` from the repo root. New numbers go in the spec. New bans go in `tools/kalyeah_code_lint.py` with a test. Behavior tasks: `evals/kalyeah-3d-pipeline/tasks.json`.
