# Asset Review Rubric (Thermonuclear Review for Kalyeah)

Used by `kalyeah-review`. Adapted from the Thermos plugin's `thermo-nuclear-review` and `thermo-nuclear-code-quality-review` skills in [cursor/plugins](https://github.com/cursor/plugins/tree/main/thermos), translated from code to 3D assets.

Scope: only what the change adds or modifies. Pre-existing problems in untouched assets are out of scope; mention one only if the change makes it worse.

## Pass A: breakage and correctness

Trace every change to everything that depends on it. A 3D asset has many consumers that bind by name or by shape.

| Look for | Typical evidence |
| :--- | :--- |
| **Name contract broken:** a renamed or removed object, bone, socket, material slot, UV map, shape key, vertex group or action | `tools/kalyeah_scene_diff.py` errors |
| **Cross-asset side effects:**<br>• a skin's cut-seam ring no longer matches the body<br>• clips retargeted to a changed skeleton<br>• a shared trim sheet or material used by other kit pieces<br>• a shared shader that every hero uses<br>• a prefab or Addressables address | Open the dependent asset and check it. Never guess |
| **Gameplay broken:**<br>• hurtbox or overhang moved<br>• aim-lane intrusion<br>• `socket_muzzle` moved<br>• collision channel (`UBX_`, weapon-trace hull)<br>• physics layer<br>• NavMesh carving | QA gate, visual diff, spec keys `archetypes`, `tps_camera_rig`, `physics_layers` |
| **Pipeline broken:**<br>• a script flag or default changed<br>• a spec key renamed<br>• a schema change that invalidates existing contracts<br>• a template rebuild that shifts every hero<br>• VAL-01 naming or the folder tree broken | `tools/lint_skill.py`; `tools/validate_contract.py` on every contract in the repo; dry runs |
| **Tier leaks:**<br>• lobby-only content (2K lobby textures, glossy cornea shells, lobby lighting) referenced by gameplay prefabs or materials<br>• debug, test or placeholder objects and materials in an export<br>• an unreleased skin in a shipped Addressables group | Import settings, prefab references, object names |

- **Intended breakage:** if the contract or request asks for the break (a planned bone rename with a migration) and its scope is contained, do not report it. Report it anyway if the author probably missed how far it reaches, for example every skin.
- **No unfinished research:** never write "this breaks X unless Y handles it" when you can open Y and check. Check it first.
- **Calibrate severity honestly:** a high-priority finding that is not one costs the reviewer's trust.

## Pass B: structure and quality

Be ambitious. Look for asset judo: a reframing that makes whole parts, materials, bones or special cases disappear, not one that rearranges them.

| Smell | Judo move to propose |
| :--- | :--- |
| A new texture set for a recolor | Zone-mask chroma material instance (`kalyeah-skins`) |
| An extra material or slot for one surface | A trim band, an existing preset in `textures_and_pbr.valorant_material_presets`, or a `_MAESMap` channel |
| A new bone chain for one cape flap | An existing leaf chain, or springs within `hero_budgets` |
| An extra mesh or SMR | Merge into `SK_Hero_Body` / `SK_Hero_GearHair` |
| A custom shader or keyword for one hero | An existing Kalyeah shader plus a material parameter |
| A new kit piece | An existing piece plus a trim band |
| A hand-keyed clip | Retarget (`kalyeah-animation`) |
| A manual fix with no rerunnable step | The script or flag that already does it, or a new one |

Also flag:

- **Budget sprawl** (the 1,000-line rule for assets): a change that pushes a count from comfortably under its cap to over it, or to within 10% of it. This covers triangles, materials, draw calls, bones, springs, morphs, texture memory and shader variants. Ask what can be removed first.
- **Special-case growth:**
  - one-off material slots, extra UV sets or vertex-color conventions
  - `if hero == "<Name>"` branches in shared scripts, shaders or the importer
  - contract fields used as waivers
- **Wrong layer:**
  - hero-specific logic in shared tools
  - numbers hard-coded in a script instead of read from `kalyeah_spec.json`
  - an art problem patched in Unity that belongs in the Blender source, or fixed in the export instead of the source
- **Magic values:** hand-tuned numbers with no spec key; a setup nobody can rerun.
- **Non-atomic changes:**
  - LOD0 changed but LOD1/LOD2 not regenerated
  - mesh changed but bake not redone
  - skeleton changed but clips and skins not updated
  - spec changed but the prose or scripts that use it not updated

## Approval bar

Passing every gate is not enough to approve. These are presumptive blockers unless the change justifies them:

- A visible judo move would delete real complexity, and the change keeps the complexity.
- A count crosses its cap, or a file crosses 1,000 lines.
- A special case is added to a shared path.
- An existing name is broken, or a tier leaks.
- Logic sits in the wrong layer, or an existing tool, preset or piece is duplicated.
- The change is non-atomic and leaves dependent outputs stale.

## Output

Findings first, in this order:

1. Breakage
2. Missed judo
3. Special-case growth
4. Boundary and layer problems
5. Budget sprawl
6. Legibility

For each finding, give:

- severity
- the evidence: object name, report JSON key, PNG path, or `file:line`
- the concrete move that fixes it

Prefer a few high-conviction findings over many nits. End with the verdict: `approve` or `changes requested`, listing the blockers.
