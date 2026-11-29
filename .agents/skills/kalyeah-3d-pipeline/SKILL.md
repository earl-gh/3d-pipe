---
name: kalyeah-3d-pipeline
description: >-
  Entry point for Kalyeah 3D work (Blender 5.2.2 LTS to Unity URP flagship
  mobile, VALORANT-style stylized PBR, third-person hero shooter). Routes the
  agent to the right area skill and the right order of work, and holds the
  shared spec, schemas, scripts and references. Use when a task mentions
  Kalyeah or touches a Kalyeah hero, weapon, gadget, construct, arena,
  foliage, breakable, VFX mesh, vista, skin, texture, animation, Unity import
  or export, or asks for a Kalyeah budget or spec value. Not for general Unity
  gameplay code or other projects.
---

# Kalyeah 3D Pipeline: router

This skill puts the agent on the right path. It holds no area detail itself: pick the area skill below, call it, and follow it. Every number lives in `resources/kalyeah_spec.json`.

## How to call an area skill

The area skills are folders next to this one: `../kalyeah-<area>/SKILL.md`. If your agent invokes skills by name (a slash command or a skill tool), invoke `kalyeah-<area>`. Otherwise read that `SKILL.md` and follow it. Area skills run scripts and read references from this folder.

## Rules for every area

- **No image-to-3D, ever.** Do not call, suggest or import output from an image-to-3D generator. Every mesh is modeled or sculpted by hand from the canonical templates or kit pieces, guided by the approved orthos.
- **Contract first.** New assets start in `kalyeah-contract`. No mesh work before `<asset>_contract.json` validates.
- **The spec wins.** Take numbers from `resources/kalyeah_spec.json`, not from memory or prose.
- **Never loosen a threshold, budget or schema** to make a gate pass.
- **Never hand-overwrite** `assets/templates/*.blend`. Regenerate them with `scripts/kalyeah_template_rig_builder.py`, or confirm first.
- **Never use** an API in the spec's `dcc.forbidden_apis` (use Action channelbags, never `action.fcurves`), `MaterialPropertyBlock`, `clip()` on living-hero shaders, or URP DBuffer decals.
- **Report honestly.** A gate you could not run is `not run`, never `pass`.

## Pick the path

| The user wants | Call |
| :--- | :--- |
| A spec or budget value | Answer from `resources/kalyeah_spec.json`; no skill needed |
| A new asset from concept art, a sketch or a brief | `kalyeah-contract` first, then the pipeline below |
| Concept art turned into orthos; a sculpt brought in | `kalyeah-concept-to-ortho` |
| Hero body, wrap, rig, gear, UVs, LODs | `kalyeah-hero` |
| Faces, eyes, blinks, visemes, hair, capes, cloth | `kalyeah-face-hair` |
| Bakes, `_MAESMap`, VALORANT look, material presets | `kalyeah-texturing` |
| Retargeting, ROM tests, clip QA, Unity runtime animation | `kalyeah-animation` |
| Weapons and gadgets | `kalyeah-weapons` |
| Drones, turrets, mechs, pets, deployables | `kalyeah-constructs` |
| Arena kits, trim sheets, foliage, terrain, breakables, vistas | `kalyeah-environment` |
| Ability VFX meshes and particles | `kalyeah-vfx` |
| Skins, chromas, cut-seam rings, cosmetics | `kalyeah-skins` |
| Unity URP import, shaders, lighting, memory, combat states | `kalyeah-unity` |
| QA gates, visual diff, FBX export, CI, handoff | `kalyeah-qa-export` |

A request that is only a QA or export run goes straight to `kalyeah-qa-export`, with no contract interview.

## Pipelines by asset type

Run the skills in this order. Skip a step only when the contract says the asset does not need it.

- **Hero:** `kalyeah-contract` → `kalyeah-concept-to-ortho` → `kalyeah-hero` → `kalyeah-face-hair` → `kalyeah-texturing` → `kalyeah-animation` → `kalyeah-qa-export` → `kalyeah-unity`. Add `kalyeah-skins` for skin lines.
- **Weapon or gadget:** `kalyeah-contract` → `kalyeah-weapons` → `kalyeah-texturing` → `kalyeah-animation` (moving parts, hero movesets) → `kalyeah-qa-export` → `kalyeah-unity`.
- **Construct:** `kalyeah-contract` → `kalyeah-concept-to-ortho` (organic constructs) → `kalyeah-constructs` → `kalyeah-texturing` → `kalyeah-animation` → `kalyeah-qa-export` → `kalyeah-unity`.
- **Arena, foliage, breakable or vista:** `kalyeah-contract` → `kalyeah-environment` → `kalyeah-texturing` (trim sheets) → `kalyeah-qa-export` → `kalyeah-unity` (lighting).
- **Ability VFX:** `kalyeah-contract` → `kalyeah-vfx` → `kalyeah-unity`.

## Gate types

Every check in the area skills is one of four types:

- **Pre-flight** blocks entry until its input exists, for example a validated contract or approved orthos.
- **Revision** loops fix and recheck, with a cap of 3 rounds. Escalate sooner if a round does not reduce the failures.
- **Escalation** shows the user the failing metric and its evidence (report JSON, diff PNG), then waits.
- **Abort** applies when Blender, Unity or an input file is missing. Stop, say what is missing, and mark the gates that need it `not run`.

## Done report

End every task with each gate run as `pass`, `fail` or `not run`, with the command and its key output. Then one or two lines: what you did not check, and any risk the user must know.

## Shared files in this folder

| Path | Holds |
| :--- | :--- |
| `resources/kalyeah_spec.json` | Every budget, threshold and naming rule |
| `resources/schemas/asset_contract.schema.json` | The contract schema (with `archetype_template` and `bake_zones` schemas beside it) |
| `references/engineering_invariants.md` | Full text of the hard invariants |
| `references/script_catalog.md` | Every script, with what it does |
| `references/studio_bible_routing.md` | Edge cases across the AAA research bible |
| `scripts/` | Blender 5.2.2 LTS scripts; each docstring has its `Usage` |
| `examples/` | Example contract, recipes and animation manifest |

Run scripts headless from this folder:

```sh
blender -b in.blend --factory-startup --python-exit-code 1 -P scripts/<script>.py -- <args>
```

From the repo root, validate a contract with `python3 tools/validate_contract.py <asset>_contract.json`.

## Maintaining the skill family

Run `python3 tools/lint_skill.py` from the repo root after any edit. It checks each skill's frontmatter and size, routing, links, script flags, forbidden APIs, that no image-to-3D tool is named, schemas and spec drift. Put a new number in the spec, not in prose. Behavior tasks are in `evals/kalyeah-3d-pipeline/tasks.json`.
