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

Put the agent on the right path: pick the area skill, call it, follow it. Every number lives in `resources/kalyeah_spec.json`.

## Calling an area skill

Area skills are sibling folders, `../kalyeah-<area>/SKILL.md`. If your agent invokes skills by name, invoke `kalyeah-<area>`. Otherwise read that file and follow it.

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

## Pipelines by asset type

Run the skills in order. Skip a step only when the contract says the asset does not need it.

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
   - Why: this is what makes VALORANT read instead of looking muddy.
4. **The camera sits behind the right shoulder** (`tps_camera_rig`).
   - Rule: players see the back most of the match, so design and detail it. Keep the right-shoulder aim lane clear (`tps_camera_rig.aim_lane_clear_zone_m`).
   - Why: your own hero must never hide the crosshair.
5. **Silhouette matches the hitbox.**
   - Rule: cosmetics stay inside `archetypes.<archetype>.overhang_caps_m`.
   - Why: geometry that cannot be hit misleads enemy aim.
6. **Teams read for everyone.**
   - Rule: ally, enemy and objective colors come from `colorblind_team_palettes` and must pass its CVD thresholds.
   - Why: about 1 in 12 men has a color vision deficiency.
7. **Space for acrobatics.**
   - Rule: corridors, ceilings, jumps and airspace come from `level_metrics`.
   - Why: real-world 2.4 m rooms trap the third-person camera and double jumps.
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

- **No image-to-3D, ever.** Do not call, suggest or import output from an image-to-3D generator. Model and sculpt by hand from the templates, guided by the approved orthos.
- **Contract first.** No mesh work before `<asset>_contract.json` validates.
- **The spec wins** over memory and prose.
- **Never loosen** a threshold, budget or schema to make a gate pass.
- **Never hand-overwrite** `assets/templates/*.blend`. Rebuild them with `scripts/kalyeah_template_rig_builder.py`, or confirm first.
- **Banned code is checked, not just listed.** From the repo root, run `python3 tools/kalyeah_code_lint.py <files>` on every Blender script, C# file or shader you write. Fix every hit at its root cause; each message names the fix. `--list` prints the rules: the spec's `dcc.forbidden_apis`, `MaterialPropertyBlock`, `clip()` in living-hero shaders, DBuffer decals, depth texture, `UsePass` ShadowCaster, and calls to tools that Kalyeah bans (no image-to-3D).
- **No excuses in prose.**
  - Never write a comment, note or doc line explaining why a rule does not apply here.
  - A real exception is a contract field that the schema validates. Anything else is a failed gate, reported as failed.
- **Copy only clean patterns.** Agents copy whatever looks established, so the templates, examples and reference code must stay correct. If one is wrong, fix it at the source first, then copy it.
- **Fix the single-asset loop before automating.** Get one asset through every gate before batch or manifest runs. Never use `--continue-on-error` to push past a failing gate.

## When the user corrects you

Take the first fix that works, highest first:

1. **Make the mistake impossible.** Change the template, recipe, spec value or script default.
2. **Add a deterministic check,** with an error message that names the root-cause fix. Put it in:
   - `tools/kalyeah_code_lint.py` for code
   - the QA gate or a schema constraint for assets
   - `tools/lint_skill.py` for the skills
3. **Edit prose last, and only for a judgment call.** Change the one line that covers it, adding a Bad/Good example. Never add a second line that repeats it, and never turn one correction into an absolute rule.

## Gates and the done report

Every area skill has a gate of one type:

- **Pre-flight:** blocks entry until its input exists.
- **Revision:** fix and recheck, at most 3 rounds. Escalate sooner if a round does not reduce the failures.
- **Escalation:** show the failing metric with its report JSON or PNG, then wait.
- **Abort:** when Blender, Unity or an input is missing. Say so, and mark those gates `not run`.

End every task by listing each gate as `pass`, `fail` or `not run`, with its command and key output. Give the path of each artifact the user should look at: truth sheets, diff PNGs, report JSON. Artifacts, not descriptions, are what gets reviewed. Then add one or two lines: what you did not check, and any risk the user must know.

## Shared files in this folder

| Path | Holds |
| :--- | :--- |
| `resources/kalyeah_spec.json` | Every budget, threshold, palette and naming rule |
| `resources/schemas/asset_contract.schema.json` | Contract schema (plus `archetype_template`, `bake_zones`) |
| `references/engineering_invariants.md` | Full text of the hard invariants |
| `references/script_catalog.md` | Every script and what it does |
| `references/studio_bible_routing.md` | Edge cases across the AAA research bible |
| `scripts/` | Blender scripts. Run `python3 scripts/<script>.py` outside Blender to print its usage |
| `examples/` | Example contract, recipes and animation manifest |

Run a script headless: `blender -b in.blend --factory-startup --python-exit-code 1 -P scripts/<script>.py -- <args>`. Validate a contract from the repo root: `python3 tools/validate_contract.py <asset>_contract.json`.

## Maintaining the skill family

Run `python3 tools/lint_skill.py` and `python3 -m unittest tools/test_lint_skill.py` from the repo root after any edit. Put a new number in the spec, not in prose. A new ban goes in `tools/kalyeah_code_lint.py` with a test, not only in a SKILL.md. Behavior tasks live in `evals/kalyeah-3d-pipeline/tasks.json`.
