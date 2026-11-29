---
name: kalyeah-contract
description: >-
  Phase 0 for any new Kalyeah asset: audit the reference, ask the Bank A-D
  questions with recommended defaults, then freeze and validate
  <asset>_contract.json. Use when a user brings concept art, a sketch or a
  brief ("make this hero", "new gun", "a turret for X", "build this map"),
  before any modeling. Skip when a valid contract already exists.
---

# Kalyeah contract (Phase 0)

Paths are in the hub folder `../kalyeah-3d-pipeline/`. A 2D reference hides half the asset: the back, depth, the layers under gear, hitbox fairness and deformation extremes. Guessing them causes rework. This skill turns those guesses into decisions.

## Rules

- **Every question changes a contract field:** geometry, topology, UVs, `_MAESMap`, bones, hitboxes, physics, shaders, audio tags or LODs. If no field changes, do not ask.
- **Never ask what the image answers.**
- **Every question has a numbered `(Recommended)` default,** so the user can reply "all defaults except #3".
- **No image-to-3D to fill gaps.** Ask, or record the default.

Bad: "What color is the jacket?" (visible) · "Should it have clean UVs?" (always yes)

Good: "#4 The cape crosses the right-shoulder aim lane. (a) Taper the right side to stay under the intrusion cap (Recommended) (b) Shift bulk to the left shoulder (c) Keep it and document a camera offset."

## Load

- `references/grill_interview_protocol.md`: Banks A–D and the freeze protocol.
- `resources/schemas/asset_contract.schema.json`: the fields. `examples/hero_contract_example.json`: a complete hero.

## Steps

1. **Existing contract?** Validate it (step 6). If it is valid, hand off.
2. **Audit.** Open every image with your file-read tool. Write 5 lines: what is clearly visible, and what is hidden or ambiguous. Typical gaps: the unseen back, aim-lane blockers, gear fused into skin, rigid versus soft finishes, hitbox overhang, team-color conflicts.
3. **Pick the bank.** A: heroes, 14–20 questions. B: weapons and gadgets, 10–14. C: arenas, breakables and vistas, 12–16. D: constructs, 10–14.
4. **Ask** in one message. Use your structured-question tool if you have one; otherwise send a numbered list.
5. **Write** `<asset_dir>/<asset>_contract.json`, with defaults from `resources/kalyeah_spec.json`.
6. **Validate** from the repo root: `python3 tools/validate_contract.py <asset_dir>/<asset>_contract.json`.
7. **Confirm** with a one-screen summary of the locked decisions.

## Gate

Pre-flight for every later skill. The validator prints `valid` and the user has confirmed the summary. Model nothing and start no Blender work before then.

## Hand off

Next skill per the router's pipelines: `kalyeah-concept-to-ortho` for heroes and organic constructs; otherwise `kalyeah-weapons`, `kalyeah-constructs`, `kalyeah-environment` or `kalyeah-vfx`.
