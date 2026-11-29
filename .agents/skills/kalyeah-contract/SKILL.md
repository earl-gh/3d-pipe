---
name: kalyeah-contract
description: >-
  Phase 0 for any new Kalyeah asset: audit the reference, ask the Bank A-D
  questions with recommended defaults, then freeze and validate
  <asset>_contract.json. Use when a user brings concept art, a sketch or a
  brief for a new Kalyeah hero, weapon, gadget, construct, arena kit, vista or
  VFX, before any modeling. Skip when a valid contract already exists.
---

# Kalyeah contract (Phase 0)

Paths are inside the hub skill folder `../kalyeah-3d-pipeline/`. Gate type: **pre-flight**. Nothing downstream starts until the contract validates.

## Steps

1. **Check for a contract.** If the user supplies an `<asset>_contract.json`, validate it (step 6). If it is valid, hand off to the next skill in the router's pipeline.
2. **Audit the reference.** Open every attached image with your file-read tool. Write a 5-line audit: what is clearly visible, and what is hidden or ambiguous. Typical gaps are the unseen back, right-shoulder aim-lane blockers, gear fused into skin, rigid versus soft finishes, hitbox overhang, and team-color or colorblind conflicts.
3. **Pick the bank** in `references/grill_interview_protocol.md`:
   - Bank A: heroes, 14–20 questions.
   - Bank B: weapons and gadgets, 10–14.
   - Bank C: arenas, breakables and vistas, 12–16.
   - Bank D: constructs, 10–14.
4. **Ask.** Use only questions the image cannot answer, and only ones that change a contract field: geometry, topology, UVs, `_MAESMap`, bones, hitboxes, physics, shaders, audio tags or LODs. Give each question a `(Recommended)` default and number it, so the user can reply "all defaults except #3". Use your structured-question tool if you have one; otherwise send a numbered list.
5. **Write** `<asset_dir>/<asset>_contract.json`. Take field names from `resources/schemas/asset_contract.schema.json` and defaults from `resources/kalyeah_spec.json`. `examples/hero_contract_example.json` shows a complete hero.
6. **Validate** from the repo root with `python3 tools/validate_contract.py <asset_dir>/<asset>_contract.json`. Fix each error it lists and rerun until it prints `valid`.
7. **Confirm.** Show a one-screen summary of the locked decisions. Hand off once the user confirms.

## Never

- Model, script geometry or start any Blender work before step 7.
- Ask what the image already answers, such as colors that are visible or "is this for Unity?".
- No image-to-3D to fill gaps. Ask the user, or record the recommended default.

## Hand off

The next skill comes from the router's "Pipelines by asset type": usually `kalyeah-concept-to-ortho` for heroes and organic constructs, `kalyeah-weapons`, `kalyeah-constructs`, `kalyeah-environment` or `kalyeah-vfx` otherwise.
