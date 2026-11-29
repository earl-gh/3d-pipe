#!/usr/bin/env python3
"""Structural lint for the kalyeah-3d-pipeline skill. Runs without Blender.

Checks what prose cannot enforce:
  frontmatter    name matches folder, description is a trigger and <= 1024 chars
  budget         SKILL.md stays under its byte budget (it loads on every use)
  routing        every references/*.md and scripts/*.py is named in SKILL.md
  links          every relative markdown link in the skill and research resolves
  scripts        every script compiles, has a Usage docstring, and uses no
                 forbidden Blender API from kalyeah_spec.json (code tokens only)
  schemas        schemas are valid Draft 2020-12; example contracts validate
  drift          numbers copied into prose match kalyeah_spec.json

Usage:  python3 tools/lint_skill.py [--skill-dir PATH]
Exit 0 when clean, 1 on any error. Needs `jsonschema` for the schema checks
(skipped with a warning when it is missing).
"""

import argparse
import io
import json
import re
import sys
import tokenize
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_SKILL = REPO / ".agents" / "skills" / "kalyeah-3d-pipeline"
SKILL_MD_BUDGET_BYTES = 12_000
DESCRIPTION_MAX = 1024

errors = []
warnings = []


def err(msg):
    errors.append(msg)


def spec_get(spec, dotted):
    node = spec
    for part in dotted.split("."):
        node = node[int(part)] if isinstance(node, list) else node[part]
    return node


# Numbers that prose repeats from kalyeah_spec.json. Each entry: a regex whose
# group(1) is the number, the spec path it must equal, a label, and optionally a
# regex for lines to skip (a different quantity using the same wording).
# Prefer pointing prose at the spec key over adding an entry here.
ARCHETYPES = ("base_kid", "base_agile", "base_heavy")
DRIFT_RULES = []
for a in ARCHETYPES:
    DRIFT_RULES += [
        (rf"{a}`\*{{0,2}} \(?`([0-9]\.[0-9]{{2}}) m`", f"archetypes.{a}.canonical_height_m", "height", r"[Cc]rouch"),
        (rf"{a}` `R ?= ?([0-9]\.[0-9]+) m`", f"archetypes.{a}.body_hurtbox_capsule.radius_m", "body hurtbox radius"),
        (rf"`{a}`\)\*\* \| `kalyeah_{a}\.blend` \|[^|]*\|[^|]*\| `([0-9.]+)[–-]", f"archetypes.{a}.shoulder_width_m.0", "shoulder width min"),
        (rf"`{a}`\)\*\* \| `kalyeah_{a}\.blend` \|[^|]*\|[^|]*\| `[0-9.]+[–-]([0-9.]+) m`", f"archetypes.{a}.shoulder_width_m.1", "shoulder width max"),
        (rf"`{a}`\)\*\* \|(?:[^|]*\|){{4}} `R = ([0-9.]+) m`", f"archetypes.{a}.character_controller.radius_m", "standing radius"),
    ]
DRIFT_RULES += [
    (r"IoU[^0-9\n]{0,12}>= ?(0\.[0-9]+)", "visual_qa_6cam.visual_diff_thresholds.min_silhouette_iou", "silhouette IoU"),
    (r"aim-lane[^0-9\n]{0,40}<= ?([0-9.]+)%", "visual_qa_6cam.visual_diff_thresholds.max_aim_lane_intrusion_pct", "aim-lane intrusion"),
    (r"canonical \*\*`([0-9]+)`\*\* deform", "hero_budgets.canonical_deform_bones_lod0", "canonical deform bones"),
    (r"`>= ([0-9.]+) m` min ceiling", "level_metrics.min_ceiling_height_m", "min ceiling"),
]


def parse_frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}
    fm, key = {}, None
    for line in m.group(1).splitlines():
        km = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
        if km:
            key, val = km.group(1), km.group(2).strip()
            fm[key] = "" if val in (">-", ">", "|") else val
        elif key:
            fm[key] = (fm[key] + " " + line.strip()).strip()
    return fm


def check_frontmatter(skill_dir, text):
    fm = parse_frontmatter(text)
    if fm.get("name") != skill_dir.name:
        err(f"SKILL.md: frontmatter name {fm.get('name')!r} != folder {skill_dir.name!r}")
    desc = fm.get("description", "")
    if not desc:
        err("SKILL.md: frontmatter has no description")
    if len(desc) > DESCRIPTION_MAX:
        err(f"SKILL.md: description is {len(desc)} chars (max {DESCRIPTION_MAX})")
    if "Use when" not in desc and "Use for" not in desc:
        err("SKILL.md: description must say when to use the skill ('Use when ...')")


def check_budget(skill_md):
    size = skill_md.stat().st_size
    if size > SKILL_MD_BUDGET_BYTES:
        err(f"SKILL.md is {size} bytes (budget {SKILL_MD_BUDGET_BYTES}); move detail to references/")
    return size


def check_routing(skill_dir, text):
    for ref in sorted((skill_dir / "references").glob("*.md")):
        if f"references/{ref.name}" not in text:
            err(f"SKILL.md never routes to references/{ref.name}")
    for script in sorted((skill_dir / "scripts").glob("*.py")):
        if script.name not in text:
            err(f"SKILL.md never names scripts/{script.name}")
    for name in re.findall(r"scripts/([A-Za-z0-9_]+\.py)", text):
        if not (skill_dir / "scripts" / name).exists():
            err(f"SKILL.md names missing script scripts/{name}")


LINK_RE = re.compile(r"\]\(([^)\s]+)\)")


def check_links(md_files):
    for md in md_files:
        for target in LINK_RE.findall(md.read_text(encoding="utf-8")):
            if re.match(r"^(https?:|mailto:|#)", target):
                continue
            path = target.split("#", 1)[0]
            if path and not (md.parent / path).resolve().exists():
                err(f"{md.relative_to(REPO)}: broken link {target}")


def code_tokens(source):
    """Source text with comments and string literals removed."""
    out = []
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type not in (tokenize.COMMENT, tokenize.STRING):
            out.append(tok.string)
    return " ".join(out)


def check_scripts(skill_dir, spec):
    forbidden = spec.get("dcc", {}).get("forbidden_apis", [])
    for script in sorted((skill_dir / "scripts").glob("*.py")):
        src = script.read_text(encoding="utf-8")
        rel = script.relative_to(REPO)
        try:
            compile(src, str(script), "exec")
        except SyntaxError as e:
            err(f"{rel}: does not compile: {e}")
            continue
        doc = re.match(r'^\s*(?:#[^\n]*\n)*\s*"""(.*?)"""', src, re.S)
        if not doc or "Usage" not in doc.group(1):
            err(f"{rel}: module docstring must include a Usage section")
        code = re.sub(r"\s+", "", code_tokens(src))
        for api in forbidden:
            needle = re.sub(r"\s+", "", api).replace('"', "'")
            if needle in code.replace('"', "'"):
                err(f"{rel}: uses forbidden Blender API {api!r} (kalyeah_spec.json dcc.forbidden_apis)")


def check_schemas(skill_dir):
    try:
        import jsonschema
    except ImportError:
        warnings.append("jsonschema not installed: schema checks skipped (pip install jsonschema)")
        return
    schemas = {}
    for path in sorted((skill_dir / "resources" / "schemas").glob("*.json")):
        schema = json.loads(path.read_text(encoding="utf-8"))
        try:
            jsonschema.Draft202012Validator.check_schema(schema)
        except jsonschema.SchemaError as e:
            err(f"{path.relative_to(REPO)}: invalid schema: {e.message}")
            continue
        schemas[path.name] = schema
    contract_schema = schemas.get("asset_contract.schema.json")
    if not contract_schema:
        return
    validator = jsonschema.Draft202012Validator(contract_schema)
    for ex in sorted((skill_dir / "examples").glob("*contract*.json")):
        for e in validator.iter_errors(json.loads(ex.read_text(encoding="utf-8"))):
            err(f"{ex.relative_to(REPO)}: {'/'.join(map(str, e.path))}: {e.message}")
    for ex in sorted((skill_dir / "examples").glob("*.json")):
        try:
            json.loads(ex.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            err(f"{ex.relative_to(REPO)}: invalid JSON: {e}")


def check_drift(md_files, spec):
    for md in md_files:
        text = md.read_text(encoding="utf-8")
        for pattern, key, label, *skip in DRIFT_RULES:
            want = float(spec_get(spec, key))
            for m in re.finditer(pattern, text):
                line_text = text[text.rfind("\n", 0, m.start()) + 1 : text.find("\n", m.end())]
                if skip and re.search(skip[0], line_text):
                    continue
                got = float(m.group(1))
                if abs(got - want) > 1e-9:
                    line = text.count("\n", 0, m.start()) + 1
                    err(f"{md.relative_to(REPO)}:{line}: {label} {got:g} != kalyeah_spec.json {key} = {want:g}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--skill-dir", type=Path, default=DEFAULT_SKILL)
    args = ap.parse_args(argv)
    skill_dir = args.skill_dir.resolve()

    skill_md = skill_dir / "SKILL.md"
    text = skill_md.read_text(encoding="utf-8")
    spec = json.loads((skill_dir / "resources" / "kalyeah_spec.json").read_text(encoding="utf-8"))
    md_files = sorted(set(skill_dir.rglob("*.md")) | set((REPO / "research").rglob("*.md")) | {REPO / "README.md"})

    check_frontmatter(skill_dir, text)
    size = check_budget(skill_md)
    check_routing(skill_dir, text)
    check_links(md_files)
    check_scripts(skill_dir, spec)
    check_schemas(skill_dir)
    check_drift(md_files, spec)

    for w in warnings:
        print(f"warning: {w}")
    for e in errors:
        print(f"error: {e}")
    print(f"SKILL.md {size} bytes / {SKILL_MD_BUDGET_BYTES} budget. {len(errors)} error(s), {len(warnings)} warning(s).")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
