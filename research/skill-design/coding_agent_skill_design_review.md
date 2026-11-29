# How well-built coding-agent skills are made, and what Kalyeah took from them

Reviewed 2026-11-29 from shallow clones of each repo's default branch. Star counts and the authors' benchmark numbers come from the projects or third-party write-ups. They are not verified here.

| Project | What it is | Size of the core skill |
| :--- | :--- | :--- |
| [ponytail](https://github.com/DietrichGebert/ponytail) | "Lazy senior dev": the smallest complete change | 52 lines |
| [caveman](https://github.com/JuliusBrussee/caveman) | Terse output voice; every technical fact kept | 89 lines |
| [pstack](https://github.com/backnotprop/pstack) | Lauren Tan's (poteto) engineering skills, ported from Cursor | 122-line router plus 7–20-line principle leaves |
| [gstack](https://github.com/garrytan/gstack) | Garry Tan's workflow skills: plan, review, QA, ship | 150–1000 lines each, generated from templates |
| [GSD](https://github.com/gsd-build/get-shit-done) | Spec-driven meta-prompting system against context rot | Thin commands, with workflows and references behind them |

## What each one does well

### ponytail: a decision ladder, not a list of tips
- One ordered ladder: does it need to exist, then reuse the repo, then the stdlib, then an installed dependency, then one line, then minimal code. The agent takes the first rung that works, so it never has to weigh ten tips against each other.
- A "never cut" list keeps laziness safe: validation at trust boundaries, data-loss handling, security, accessibility.
- Every reply ends with one or two lines: what was skipped or not checked, and any risk.
- Levels (`lite`, `full`, `ultra`) change one behavior each, in a 3-row table.
- Benchmarks live in the repo (`benchmarks/`, promptfoo configs), so the claims can be rerun.

### caveman: rules with a reason, and a list of when to break them
- A short "Why" section turns each rule into a judgment the model can extend, not a regex to obey.
- Bad/Good pairs show each rule at work.
- "When to break the rules" lists security warnings, irreversible actions, persisted text and questions to the user. The skill knows where it would cause harm.
- A pre-send checklist the model runs on its own output.
- Its benchmark `run.py` and `prompts.json` ship in the repo. Third-party testing measured smaller savings than the headline 65%, which is a reason to keep your own evals.

### pstack: progressive disclosure taken to the limit
- The router (`poteto-mode`) names each principle in one line, saying *when* it applies. The full rule lives in a 10–20-line leaf skill that loads only when needed.
- `principle-encode-lessons-in-structure`: when you catch yourself writing the same instruction twice, make it a lint, a check or a script. The instruction is the symptom.
- `principle-guard-the-context-window`: cap scope per phase and route bulk output away from the main thread.
- `interrogate`: a finding survives only if a run proves it. Style opinions and hypothetical risks are dropped.
- A Harness section maps tool names across Cursor, Claude Code, Codex and others, so one text works everywhere.

### gstack: the clearest method for writing skills (`write-skill`)
- **Levels:** put each fact on the lowest level that still reaches the agent in time. Levels run description, SKILL.md, `references/`, the tool's `--help`, then the tool's errors and tests.
- **Edit ladder:** fix it in the tool first. Add a line only with evidence it helps. Edit the existing line rather than appending. Write a rule, not a story; the incident goes in the commit message.
- **Diet procedure:** measure the size first, write 8–15 eval tasks *before* cutting, then compare before, after and no-skill runs. Commits carry `Skill-Size: before→after` and `Evidence:` lines.
- Weakness: every skill carries a long shared preamble (telemetry, question tuning, plan-mode rules). That is expensive per load, and it ties the skills to gstack's own binaries.

### GSD: gates and context budgets as first-class concepts
- **Gate taxonomy:** every checkpoint is one of four types. Pre-flight blocks entry. Revision loops with an iteration cap and stall detection. Escalation asks the human. Abort stops and preserves state.
- **Context budget:** the orchestrator stays at about 15% of context. Subagents get fresh context and read files from disk instead of having them inlined. The doc names explicit degradation tiers and warning signs, such as vagueness or skipped steps.
- **Flags are inactive unless literally present.** This stops the model from inferring behavior from documentation.
- Questioning is framed as "thinking partner, not interviewer": challenge vagueness, and know when to stop.

## Principles common to the good ones

1. **The description is a trigger.** Say what the skill is, when to use it, and when not to.
2. **SKILL.md is small and loads every time.** It holds only what every use needs. Everything else sits behind a one-line "load when" pointer.
3. **One source of truth per fact.** Copied numbers drift.
4. **Encode recurring lessons in tools.** Use lints, validators and scripts with good `--help` and errors.
5. **Typed gates with caps.** A revision loop without a cap is a bug.
6. **An honest final report.** Say what was not run or not checked.
7. **A short "never" list** for the dangerous areas, kept inline.
8. **Evals in the repo, written before cuts.**
9. **Harness-neutral wording.** Name the capability, not one agent's tool name.

## How Kalyeah v4.0 measured up

| Check | v4.0 state | Problem |
| :--- | :--- | :--- |
| Description | 600 characters of feature list | Said what it contains, not when to use it |
| SKILL.md size | 24.6 KB, about 6k tokens per load | Script catalog and every number inline |
| Single source of truth | Numbers copied across SKILL.md, references and README | Lint found 11 mismatches with `kalyeah_spec.json`, e.g. `base_heavy` radius 0.42 vs 0.44 |
| Gates | Four gates, untyped | Closed-loop visual diff had no iteration cap or escalation |
| Fast paths | Only a skip clause at the end of Phase 0 | Value lookups could trigger a 20-question grill |
| Honest reporting | DoD lists pass criteria | No rule for gates that could not run (no Blender) |
| Harness wording | `read_file`, `generate_3d`, PowerShell-only command | Tied to one agent and one OS |
| Structure checks | None | Broken link to the playbook went unnoticed |
| Evals | None | No way to show a change did not regress behavior |
| Tone | "Zero-assumption", "100%-accuracy", heavy bold | Emphasis everywhere means emphasis nowhere |

The domain content was strong. The schemas were valid, the example contract validated, all 21 scripts compiled, no script used a forbidden Blender API in code, and the orchestrator's `--dry-run` passed without Blender.

## What changed (v4.1)

- `SKILL.md`: 24,644 → 9,586 bytes. Trigger-style description. A path picker (lookup / utility / frozen contract / new asset). Gates typed as GSD types, with the visual-diff loop capped at 3 rounds before escalation. A five-item "Never" list. Invariants point at spec keys. One routing table. A done report with `pass` / `fail` / `not run` and a closing line on what was not checked.
- Moved verbatim, not deleted: `references/engineering_invariants.md` and `references/script_catalog.md`.
- `tools/lint_skill.py`: frontmatter, byte budget, routing coverage, links, script compile/`Usage`/forbidden APIs (code tokens only), schemas, example contracts, and spec-drift rules.
- `evals/kalyeah-3d-pipeline/tasks.json`: 13 tasks (4 safety), written before the diet.
- `.github/workflows/skill-lint.yml`: lint plus the orchestrator dry run on every push.
- Fixed the 11 drifted numbers and the broken link.

## Not done yet

- **Run the evals.** No model runner was available, so the diet is `eval: not run`. Run before, after and no-skill on the tasks.
- **Split `references/unity_urp_integration.md`** (99 KB, about 25k tokens). It is the one reference too big to load casually. Split it by importer, shaders, memory and PSO.
- **Test the Blender scripts in CI.** They import `bpy`, so CI only compiles them. A job with the `bpy` wheel or a Blender container could run `kalyeah_qa_gate.py` on the templates.
- **Lint the other reference prose.** The drift rules cover heights, radii, shoulder widths, IoU, aim lane, bone count and ceiling. Other copied numbers in the references are still unchecked. Prefer replacing them with spec-key pointers over adding rules.
- **Trim the repo README.** It is marketing-heavy, but it is for humans and does not load into the agent.

## v4.2: callable skill family, no image-to-3D

The single skill became a router plus 13 area skills, following the pstack router-and-leaf pattern. Each area skill is 1.6–2.8 KB, and an agent loads only the ones its task needs.

- **Router** (`kalyeah-3d-pipeline`, 6.3 KB): rules for every area, a "pick the path" table, the order of skills per asset type, gate types and the done report. It also holds the shared spec, schemas, scripts and references.
- **Area skills:** contract, concept-to-ortho, hero, face-hair, texturing, animation, weapons, constructs, environment, VFX, skins, Unity and QA/export. Each has a trigger description, what to load, ordered steps with commands checked against the scripts' argparse, a gate, and the next skill.
- **Default agents:** root `AGENTS.md` points any agent at the router, and `CLAUDE.md` imports it.
- **Image-to-3D removed.** The concept bridge's salvage section became a hand-sculpt intake checklist. `kalyeah_prep_highpoly.py` is now documented as sculpt intake. A lint rule fails on any image-to-3D tool name in the skill family, except lines that state the ban.
- **New lint checks:**
  - family routing
  - hub paths named in skills
  - spec keys named in skills
  - CLI flags in docs matching each script's argparse; this found 16 broken commands (for example `--out-blend`, `--fracture`, `--ref-front`, `--tier`), now fixed
- **`tools/validate_contract.py`** gives the contract step a real command.
- **Evals:** 17 tasks (5 safety), adding image-to-3D refusal and routing tasks.

## v4.3: art direction and gameplay in the skills, structure enforced

| Pattern (source) | Applied as |
| :--- | :--- |
| Rules carry their reason (caveman "Why") | Router **Pillars**: 8 VALORANT × Marvel Rivals rules, each with its reason and its spec key |
| Decision ladder (ponytail) | Router **Smallest complete asset**: spec or flag, then chroma or preset, then reuse template or kit, then modifier, then hand model, with a "never cut" list |
| Bad/Good pairs (caveman) | `kalyeah-contract` shows a rejected and an accepted Phase 0 question |
| Levels: what every task needs goes in SKILL.md (gstack) | Each area skill states its judgment rules inline, e.g. the 7 texture laws, aim lane, overhang caps, parallax clamp, calm background law and overdraw rules; detail stays in references |
| Typed gates (GSD) | Every area skill has a `## Gate` with its type, command and 3-round cap |
| Encode structure in tools (pstack) | Lint enforces Rules → Load → Steps → Gate → Hand off in every area skill; `tools/test_lint_skill.py` tests the linter itself (7 tests, run in CI) |
| Fix it below the skill (gstack) | Outside Blender, each Blender script prints its own Usage and a clear message instead of an `ImportError` traceback |
| Guard the context window (pstack, GSD) | `unity_urp_integration.md` (99 KB) split into 5 parts plus an index; line-for-line check found 0 lost lines |

Fixed along the way: `kalyeah-vfx` said depth soft particles were banned on Low and Mid only. The reference bans them on every tier.

Evals: 21 tasks (5 safety), adding art-direction and gameplay routing tasks.

## v4.4: applying "All Code Is Slop (Except Mine)" (Lauren Tan, AI Engineer CODE, 2026-11-11)

Source: the talk transcript in [The-Focus-AI/ai-engineer-code-2026-nov](https://github.com/The-Focus-AI/ai-engineer-code-2026-nov/blob/main/talks/2026-11-11-all-code-is-slop-except-mine/transcript.md). It is an automatic speech-recognition transcript, so some words are garbled.

**Her inverse trust pyramid**, in the order to spend effort:
1. The codebase itself: API design, architecture, refactoring.
2. Static analysis: lint, types, compilers, tests.
3. Runtime and formal verification.
4. Prose (rules, skills, AGENTS.md), only for judgment.

The rest of the talk adds:
- "Whenever you're correcting your agent, think about how you can make that a deterministic check instead of adding another line to your rules."
- Agents copy whatever looks established, so workarounds spread.
- Agents use markdown and comments to justify not doing the right thing, and over-rotate on one correction. Her team banned 99% of comments because comments cannot be enforced.
- Code review shrinks to reviewing verification artifacts.
- "If your inner coding loop produces slop, automating that loop just produces more slop."

| Talk point | Applied to Kalyeah |
| :--- | :--- |
| Corrections become deterministic checks | `tools/kalyeah_code_lint.py`: the prose bans are now lint rules for agent-written bpy, C# and shaders, and every hit names the root-cause fix. Rules: the spec's `dcc.forbidden_apis`, `MaterialPropertyBlock`, `clip()`/`discard` in living-hero shaders, `DecalRendererFeature`, `requireDepthTexture = true`, `UsePass`, and image-to-3D calls. Comments and strings are ignored. |
| Keep the copied codebase pristine | `lint_skill.py` runs the code lint on all 19 C#, 20 HLSL and 1 Python samples in the references, plus the hub scripts. All are clean today, and a future regression fails CI. |
| Static analysis over prose | `check_spec_invariants` proves `kalyeah_spec.json` is self-consistent: LOD caps shrink, duplicated caps agree, trim bands tile the 2048 px sheet in 128 px steps, CVD palettes are complete, and the aim-lane values agree in all three places they appear. |
| Prose last, only for judgment | The router's "When the user corrects you" ladder ranks fixes: make the mistake impossible, then add a check, then edit one prose line. The ban list in prose became a pointer to the lint. |
| No excuses in markdown | Router rule: never justify a rule exception in a comment or note. A real exception is a schema-validated contract field; anything else is a failed gate. |
| Review artifacts | The done report must give the paths to the truth sheets, diff PNGs and report JSON. |
| Fix the inner loop before automating | Router rule: get one asset through every gate before batch runs. Never use `--continue-on-error` to push past a failing gate. |

Tests: 9 linter and code-lint tests. Evals: 24 tasks (6 safety).

## v4.5: Karpathy guidelines

Source: [forrestchang/andrej-karpathy-skills](https://github.com/forrestchang/andrej-karpathy-skills), a 2.4 KB `CLAUDE.md` built from Andrej Karpathy's observations on LLM coding mistakes. It has four principles, each bolded as one line, and a separate `EXAMPLES.md` with Bad/Good pairs. Its stated success signal: "fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes."

| Principle | Kalyeah before | Applied |
| :--- | :--- | :--- |
| Think before coding: state assumptions, present interpretations, ask | The contract interview covered new assets only | Router "Changing an existing asset" step 1: list what you will touch; for ambiguous requests ("make it pop"), name each reading and the pillar it serves, then ask |
| Simplicity first | The smallest-asset ladder | No change |
| Surgical changes: every changed line traces to the request | Nothing | Step 3: never rename objects, bones, sockets, slots, UV maps or shape keys, and don't re-bake or re-UV unrequested parts. Backed by a check, following the poteto talk: `scripts/kalyeah_scene_snapshot.py` (Blender) plus `tools/kalyeah_scene_diff.py` (plain Python, tested), which fails on any change outside `--allow` and any removed or renamed name |
| Goal-driven: turn the task into a verifiable goal, reproduce first | Typed gates per skill | Step 2: run the gate that shows the failure, fix, rerun it; plan as `step → verify: <command>` |

The router stays inside its 10 KB budget: duplicated wording was cut to make room. Evals: 27 tasks (7 safety).

Not found: "thermoneutral". Searches for it together with Claude Code, Codex, Cursor, skills, prompts and AGENTS.md returned nothing related.

## v4.6: thermonuclear code quality review (Thermos plugin)

Source: [cursor/plugins `thermos/`](https://github.com/cursor/plugins/tree/main/thermos). It has three skills:
- `thermo-nuclear-code-quality-review` (12.4 KB)
- `thermo-nuclear-review`: correctness and security (4.5 KB)
- `thermos`: runs both as parallel subagents and merges the results (1.5 KB)

Its ideas:
- Be ambitious: look for "code judo" restructurings that delete complexity rather than move it.
- Never let a PR push a file past 1,000 lines.
- No spaghetti special cases, thin wrappers, wrong-layer logic or non-atomic updates.
- Use an explicit list of presumptive blockers, and do not approve just because the code works.
- Scope the review to the diff, and never report a finding before checking it.
- Calibrate severity, "or devs will lose trust".
- Give a few high-conviction findings ordered by priority.

A Tessl registry review scored one copy 52% and a later one 83%, calling it "extremely verbose and repetitive". So the Kalyeah adaptation keeps its skill at 2.6 KB and puts the rubric in a reference.

| Thermos idea | Kalyeah adaptation |
| :--- | :--- |
| Two passes, run in parallel, then synthesized | New `kalyeah-review` skill: Pass A (breakage) and Pass B (structure), parallel when the agent supports subagents, with deduplication and weighting |
| Correctness pass: side effects, devex, feature leaks, intended breakage | Pass A for assets: the name contract, cross-asset side effects (skins, clips, shared trim and shaders), gameplay (hurtboxes, aim lane, sockets, collision), pipeline breakage (flags, spec keys, schema, templates), and tier leaks (lobby content in gameplay, debug objects in exports) |
| Code judo | Asset judo: recolor becomes chroma; an extra material becomes a trim band or preset; an extra SMR is merged; a custom shader becomes an existing shader plus a parameter; a hand-keyed clip is retargeted |
| 1,000-line rule | Budget sprawl: a count pushed past its cap or within 10% of it. For code, a deterministic check: `lint_skill.py` fails any script or tool over 1,000 lines. The two files already over are frozen at 1,362 and 1,073 lines and may only shrink |
| Presumptive blockers, approval bar | The rubric's "Approval bar". Passing the gates is not approval |
| No unfinished research; calibrated severity | Skill rules, plus an eval task for each |

Following poteto's ordering, `kalyeah-review` runs every deterministic check first and treats their failures as findings. The judgment passes come second. Evals: 30 tasks.

## v4.7: first real runs

Earlier versions were reviewed and linted but never executed. `bpy 5.2.2` installs from PyPI, so the Blender scripts now run here and in CI (`tools/run_in_bpy.py`, `tools/blender_smoke.py`). The first run found two real bugs:

- **Facial blink check.** `kalyeah_facial_blendshapes.py --check-blink` required an unsided `Blink_Full` key. The spec and the templates use `Blink_Full_L/R`, so the check failed on every spec-compliant hero. Fixed: it now checks each side. Both eyes pass, at 1.51 mm progressive clearance with 0 penetrating vertices.
- **Trim-sheet bands.** `kalyeah_uv_td_pack.py --mode trim` had the right V ranges but the wrong meanings: cornices went to the metal-rails band, bevels to the signage band, and callouts to the cornice band. Fixed: bands load from `trim_sheet_v_bands_2048`, and each face kind maps to the band with the same meaning. Verified on a test kit.

Also:
- Five script constants that copied spec values now read the spec, and a lint rule blocks literals for them.
- The orchestrator dry run reports `missing_inputs` and `ready_to_run`, and a real run refuses when inputs are missing.
- The example contract no longer claims an interview and ortho approval that never happened.
- The README's "100%-accuracy" and "all 21 scripts verified" claims were replaced by a "What Is Verified" section.

Open question: `kalyeah_visual_diff_qa.py`'s 2D aim-lane check judges the bind A-pose. On every template the raised right arm crosses the reticle (12.9% occlusion), while the QA gate's 3D check passes at 1.8%. Which pose it should judge is a design decision, so the threshold was left unchanged.
