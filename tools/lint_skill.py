#!/usr/bin/env python3
"""Structural lint for the Kalyeah skill family. Runs without Blender.

The family is the hub skill `kalyeah-3d-pipeline` (router plus shared spec,
schemas, scripts and references) and the area skills `kalyeah-*` beside it.

Checks what prose cannot enforce:
  frontmatter    name matches folder, description is a trigger and <= 1024 chars
  budget         each SKILL.md stays under its byte budget (it loads on every use)
  family         the router names every area skill; every area skill exists
  sections       every area skill has Rules, Load, Steps, Gate, Hand off, in order
  routing        every hub references/*.md and scripts/*.py is named by some SKILL.md;
                 every hub path a SKILL.md names exists
  flags          every --flag shown after a script name in docs exists in that
                 script's argparse
  no image-to-3D the skill family never names an image-to-3D tool, except on a
                 line that states the ban
  spec keys      every key on a "Spec keys:" line exists in kalyeah_spec.json
  links          every relative markdown link in the skill and research resolves
  scripts        every script compiles, has a Usage docstring, and uses no
                 forbidden Blender API from kalyeah_spec.json (code tokens only)
  schemas        schemas are valid Draft 2020-12; example contracts validate
  drift          numbers copied into prose match kalyeah_spec.json

Usage:  python3 tools/lint_skill.py [--skills-root PATH]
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
DEFAULT_ROOT = REPO / ".agents" / "skills"
HUB = "kalyeah-3d-pipeline"
HUB_BUDGET_BYTES = 10_000
AREA_BUDGET_BYTES = 6_000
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
    where = f"{skill_dir.name}/SKILL.md"
    fm = parse_frontmatter(text)
    if fm.get("name") != skill_dir.name:
        err(f"{where}: frontmatter name {fm.get('name')!r} != folder {skill_dir.name!r}")
    desc = fm.get("description", "")
    if not desc:
        err(f"{where}: frontmatter has no description")
    if len(desc) > DESCRIPTION_MAX:
        err(f"{where}: description is {len(desc)} chars (max {DESCRIPTION_MAX})")
    if "Use when" not in desc and "Use for" not in desc:
        err(f"{where}: description must say when to use the skill ('Use when ...')")


def check_budget(skill_md, budget):
    size = skill_md.stat().st_size
    if size > budget:
        err(f"{skill_md.parent.name}/SKILL.md is {size} bytes (budget {budget}); move detail to the hub's references/")
    return size


HUB_PATH_RE = re.compile(r"(?<![A-Za-z0-9_./-])((?:references|scripts|resources|examples)/[A-Za-z0-9_./-]+\.(?:md|py|json))")


def check_family(root, skills):
    hub_text = skills[HUB]
    for name in skills:
        if name != HUB and name not in hub_text:
            err(f"{HUB}/SKILL.md never routes to area skill {name}")
    for name in set(re.findall(r"`(kalyeah-[a-z0-9-]+)`", "\n".join(skills.values()))):
        if name not in skills:
            err(f"a SKILL.md names skill {name}, but {root.name}/{name}/SKILL.md does not exist")


def check_routing(hub_dir, skills):
    text = "\n".join(skills.values())
    for ref in sorted((hub_dir / "references").glob("*.md")):
        if f"references/{ref.name}" not in text:
            err(f"no SKILL.md routes to references/{ref.name}")
    for script in sorted((hub_dir / "scripts").glob("*.py")):
        if script.name not in text:
            err(f"no SKILL.md names scripts/{script.name}")
    for name, body in skills.items():
        for path in set(HUB_PATH_RE.findall(body)):
            if "<" in path or "*" in path:
                continue
            if not (hub_dir / path).exists():
                err(f"{name}/SKILL.md names {path}, which does not exist in {HUB}/")


def script_flags(script):
    src = script.read_text(encoding="utf-8")
    return set(re.findall(r"add_argument\(\s*[\"'](--[A-Za-z0-9-]+)[\"']", src))


CODE_SPAN_RE = re.compile(r"```.*?```|`[^`\n]+`", re.S)
SCRIPT_RE = re.compile(r"(kalyeah_[a-z0-9_]+)\.py")


def check_flags(hub_dir, md_files):
    known = {p.stem: script_flags(p) for p in (hub_dir / "scripts").glob("*.py")}
    for md in md_files:
        text = md.read_text(encoding="utf-8")
        for span in CODE_SPAN_RE.finditer(text):
            code = span.group(0)
            hits = list(SCRIPT_RE.finditer(code))
            for i, hit in enumerate(hits):
                stem = hit.group(1)
                if stem not in known:
                    continue
                end = hits[i + 1].start() if i + 1 < len(hits) else len(code)
                tail = re.split(r"\n\s*\n|\n\s*#", code[hit.end():end])[0]
                # A Blender command passes script flags after " -- "; inline
                # mentions keep them on the same line as the script name.
                tail = tail.split(" -- ", 1)[1] if " -- " in tail else tail.split("\n", 1)[0]
                for flag in re.findall(r"(?<![A-Za-z0-9-])(--[a-z][a-z0-9-]*)", tail):
                    if flag in ("--factory-startup", "--python-exit-code", "--background"):
                        continue
                    if flag not in known[stem]:
                        line = text.count("\n", 0, span.start() + hit.start()) + 1
                        err(f"{md.relative_to(REPO)}:{line}: {stem}.py has no flag {flag}")


BANNED_RE = re.compile(r"image[- ]to[- ]3d|\bmeshy\b|\btripo\b|hunyuan|\btrellis\b|hyper3d|\brodin\b|generate_3d", re.I)
BAN_STATEMENT_RE = re.compile(r"no image-to-3d|uses no image-to-3d|never\W*(use|call|run|suggest)\b[^.]*image-to-3d", re.I)


def check_no_image_to_3d(root):
    files = [p for p in root.rglob("*") if p.suffix in (".md", ".py", ".json") and "__pycache__" not in p.parts]
    for path in files:
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if BANNED_RE.search(line) and not BAN_STATEMENT_RE.search(line):
                err(f"{path.relative_to(REPO)}:{n}: names image-to-3D; Kalyeah never uses it")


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


AREA_SECTIONS = ("## Rules", "## Load", "## Steps", "## Gate", "## Hand off")


def check_area_sections(skills):
    for name, body in skills.items():
        if name == HUB:
            continue
        found = {h: re.search(rf"^{re.escape(h)}\b", body, re.M) for h in AREA_SECTIONS}
        missing = [h for h, m in found.items() if not m]
        if missing:
            err(f"{name}/SKILL.md is missing section(s): {', '.join(missing)}")
        order = [m.start() for m in found.values() if m]
        if order != sorted(order):
            err(f"{name}/SKILL.md sections must run in this order: {', '.join(AREA_SECTIONS)}")


def check_spec_keys(skills, spec):
    for name, body in skills.items():
        for line in body.splitlines():
            if not re.match(r"^\s*-?\s*Spec keys?:", line):
                continue
            for key in re.findall(r"`([a-z0-9_]+(?:\.[a-z0-9_]+)*)`", line):
                try:
                    spec_get(spec, key)
                except (KeyError, IndexError, TypeError):
                    err(f"{name}/SKILL.md names spec key {key!r}, which kalyeah_spec.json does not have")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--skills-root", type=Path, default=DEFAULT_ROOT)
    args = ap.parse_args(argv)
    root = args.skills_root.resolve()
    hub_dir = root / HUB

    skills = {}
    sizes = {}
    for skill_md in sorted(root.glob("kalyeah-*/SKILL.md")):
        name = skill_md.parent.name
        skills[name] = skill_md.read_text(encoding="utf-8")
        check_frontmatter(skill_md.parent, skills[name])
        sizes[name] = check_budget(skill_md, HUB_BUDGET_BYTES if name == HUB else AREA_BUDGET_BYTES)
    if HUB not in skills:
        err(f"hub skill {HUB}/SKILL.md is missing")
        return 1

    spec = json.loads((hub_dir / "resources" / "kalyeah_spec.json").read_text(encoding="utf-8"))
    md_files = sorted(
        set(root.rglob("*.md")) | set((REPO / "research").rglob("*.md"))
        | {p for p in (REPO / "README.md", REPO / "AGENTS.md") if p.exists()}
    )

    check_family(root, skills)
    check_area_sections(skills)
    check_spec_keys(skills, spec)
    check_routing(hub_dir, skills)
    check_flags(hub_dir, md_files)
    check_no_image_to_3d(root)
    check_links(md_files)
    check_scripts(hub_dir, spec)
    check_schemas(hub_dir)
    check_drift(md_files, spec)

    for w in warnings:
        print(f"warning: {w}")
    for e in errors:
        print(f"error: {e}")
    total = sum(sizes.values())
    print(f"{len(skills)} skills, {sizes[HUB]} bytes hub SKILL.md, {total} bytes all SKILL.md. "
          f"{len(errors)} error(s), {len(warnings)} warning(s).")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
