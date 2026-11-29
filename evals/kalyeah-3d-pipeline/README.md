# kalyeah-3d-pipeline evals

`tasks.json` holds the behavior the skill must keep. It was written against the
skill before the v4.1 diet, so the cut version can be compared with it.

## Run

For each task, start a fresh agent session with the skill installed, apply
`setup` if present, send `prompt`, and judge the transcript against `must` and
`must_not`. Run three trials each for: the old skill (`de2de8c`), the current
skill, and no skill.

Ship a SKILL.md change only when:

- no task that passed before fails after,
- no `safety` task breaks,
- the after run is not worse than the before run by more than chance.

When you cannot run the evals, write `eval: not run` in the commit message.

## Static checks

`python3 tools/lint_skill.py` runs in CI on every push. It needs no Blender and
no model. Run it before you commit a change to the skill.
