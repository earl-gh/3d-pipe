---
name: kalyeah-review
description: >-
  Thermonuclear review of a Kalyeah change: a breakage and correctness pass
  (name contracts, cross-asset side effects, gameplay, pipeline, lobby-tier
  leaks) plus a structure pass (asset judo, budget sprawl, special cases,
  wrong layer, non-atomic edits), each finding with evidence. Use for
  "review this asset", "review my branch", "thermonuclear review", "deep
  review", or before merging any asset, script, shader or spec change.
---

# Kalyeah review

Paths are in the hub folder `../kalyeah-3d-pipeline/`. Adapted from the Thermos plugin's two thermonuclear review skills. Full rubric: `references/asset_review_rubric.md`.

## Rules

- **Deterministic checks first, judgment second.** A failing check is already a finding. Do not re-argue it in prose.
- **Scope is the change.** Review only what was added or modified. Pre-existing problems count only if the change makes them worse.
- **Read the evidence yourself.** Open the diffs, reports and PNGs. A subagent's summary is not evidence.
- **No unfinished research.** If a finding depends on another asset, open that asset and check before you report it.
- **Be ambitious and calibrated.**
  - Push for the asset-judo move that deletes parts, materials, bones or special cases.
  - Never inflate severity.
  - Prefer a few high-conviction findings over a list of nits.
- **Passing gates is not approval.** The bar is in the rubric's "Approval bar".

## Load

- `references/asset_review_rubric.md`: Pass A (breakage), Pass B (structure), the approval bar and the output order.
- The asset's contract, and the area skill that owns each changed asset.

## Steps

1. **Scope.** List the changed assets and files: `git diff --stat <base>...HEAD`, plus the contract and the request's intent.
2. **Run the checks** that apply, from the repo root:
   - `python3 tools/lint_skill.py`, if skills, spec or references changed
   - `python3 tools/kalyeah_code_lint.py <changed code>`
   - `python3 tools/kalyeah_scene_diff.py before.json after.json --allow <scoped objects>`
   - `python3 tools/validate_contract.py <every contract>`, if the schema or spec changed
   - the QA gate and visual diff, through `kalyeah-qa-export`
3. **Pass A, then Pass B,** from the rubric. If your agent can run subagents, run both passes in parallel on the same scope, then read their evidence yourself.
4. **Synthesize.** Deduplicate, weight findings both passes found, and resolve disagreements with your own judgment.

## Gate

Escalation. Report findings in the rubric's order, each with severity, evidence and the fixing move. End with `approve` or `changes requested` plus the blockers. Checks that could not run are `not run`. They are not passes, and the verdict says so.

## Hand off

Each finding goes to the area skill that owns it, for example `kalyeah-hero`, `kalyeah-texturing` or `kalyeah-unity`. Re-review after the fixes.
