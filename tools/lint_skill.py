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
  scripts        every script compiles and has a Usage docstring
  code bans      tools/kalyeah_code_lint.py passes on the hub scripts and on every
                 C#, HLSL and Python sample in the references (agents copy them)
  spec constants script constants that mirror the spec are read from it, never literals
  file size      no script or tool crosses 1,000 lines; files already over are
                 frozen at their size and may only shrink
  spec           invariants inside kalyeah_spec.json hold (LOD caps shrink, copies
                 of one value agree, trim bands tile the sheet, palettes complete)
  schemas        schemas are valid Draft 2020-12; example contracts validate
  drift          numbers copied into prose match kalyeah_spec.json

Usage:  python3 tools/lint_skill.py [--skills-root PATH]
Exit 0 when clean, 1 on any error. Needs `jsonschema` for the schema checks
(skipped with a warning when it is missing).
"""

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_ROOT = REPO / ".agents" / "skills"
HUB = "kalyeah-3d-pipeline"
HUB_BUDGET_BYTES = 11_000  # raised from 10,000 for the agent/person split; see commit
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
    agents_md = REPO / "AGENTS.md"
    if agents_md.exists():
        listed = agents_md.read_text(encoding="utf-8")
        for name in skills:
            if name != HUB and f"`{name}`" not in listed:
                err(f"AGENTS.md does not list skill {name}")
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


def check_scripts(skill_dir, spec):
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


MAX_FILE_LINES = 1000
# Files already over the cap when the rule arrived. Each may only shrink; lower its
# number when it does, and delete the entry once it is under the cap.
OVERSIZE_BASELINE = {
    "kalyeah_template_rig_builder.py": 1362,
    "kalyeah_visual_diff_qa.py": 1073,
}


# Script constants that hold spec values. They must be read from kalyeah_spec.json,
# never written as literals, or a spec change silently does nothing.
SPEC_OWNED_CONSTANTS = {
    "MIN_CEILING_HEIGHT_M", "MAX_VISTA_DRAW_CALLS", "ARCHETYPE_HEIGHTS_M",
    "CANONICAL_ARCHETYPES", "TRIM_SHEET_V_BANDS_2048",
}


def check_spec_owned_constants(hub_dir):
    import ast
    for path in sorted((hub_dir / "scripts").glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not (isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in SPEC_OWNED_CONSTANTS for t in node.targets)):
                continue
            literal = [c for c in ast.walk(node.value) if isinstance(c, ast.Constant) and isinstance(c.value, (int, float))
                       and not isinstance(c.value, bool)]
            if literal:
                name = next(t.id for t in node.targets if isinstance(t, ast.Name))
                err(f"{path.relative_to(REPO)}:{node.lineno}: {name} is a spec value written as a literal. "
                    f"Read it from resources/kalyeah_spec.json.")


def check_file_sizes(hub_dir):
    for path in sorted(list((hub_dir / "scripts").glob("*.py")) + list((REPO / "tools").glob("*.py"))):
        lines = len(path.read_text(encoding="utf-8").splitlines())
        cap = OVERSIZE_BASELINE.get(path.name, MAX_FILE_LINES)
        if lines > cap:
            why = (f"is frozen at {cap} lines and may only shrink" if path.name in OVERSIZE_BASELINE
                   else f"crosses {MAX_FILE_LINES} lines")
            err(f"{path.relative_to(REPO)}: {lines} lines {why}. Split it into focused modules first.")


FENCE_KINDS = {"csharp": "cs", "cs": "cs", "c#": "cs", "hlsl": "shader", "shader": "shader",
               "shaderlab": "shader", "glsl": "shader", "python": "py", "py": "py"}


def check_code_bans(skill_dir):
    import kalyeah_code_lint as code_lint
    hits = code_lint.lint_paths([skill_dir / "scripts"])
    for md in sorted((skill_dir / "references").glob("*.md")):
        text = md.read_text(encoding="utf-8")
        for m in re.finditer(r"```([A-Za-z#+]*)\n(.*?)```", text, re.S):
            kind = FENCE_KINDS.get(m.group(1).lower())
            if kind:
                offset = text.count("\n", 0, m.start(2))
                hits += [(str(md), offset + line, rid, fix) for _, line, rid, fix in code_lint.lint_text(m.group(2), kind, str(md))]
    for where, line, rid, fix in hits:
        err(f"{Path(where).resolve().relative_to(REPO)}:{line}: [{rid}] {fix}")


def check_spec_invariants(spec):
    def need(ok, msg):
        if not ok:
            err(f"kalyeah_spec.json: {msg}")
    hb, lod = spec["hero_budgets"], spec["lod_generation"]
    tris = [hb["lod0_flagship_tris_standard"], hb["lod1_mid_tris"], hb["lod2_far_budget_tris"]]
    need(all(a[0] > b[1] for a, b in zip(tris, tris[1:])), f"hero LOD triangle budgets must shrink LOD0 > LOD1 > LOD2: {tris}")
    bones = [hb["max_deform_bones_lod0"], hb["max_deform_bones_lod1"], hb["max_deform_bones_lod2"]]
    need(bones == sorted(bones, reverse=True), f"deform bone caps must shrink per LOD: {bones}")
    need(hb["min_deform_bones_lod0"] <= hb["canonical_deform_bones_lod0"] <= hb["max_deform_bones_lod0"], "canonical bone count outside its LOD0 range")
    springs = [hb["max_dynamic_spring_bones_lod0"], hb["max_dynamic_spring_bones_lod1"], hb["max_dynamic_spring_bones_lod2"]]
    need(springs == sorted(springs, reverse=True), f"spring caps must shrink per LOD: {springs}")
    for key_hb, key_lod in (("max_deform_bones_lod1", "lod1_max_deform_bones"), ("max_deform_bones_lod2", "lod2_max_deform_bones"),
                            ("max_dynamic_spring_bones_lod1", "lod1_max_dynamic_springs"), ("max_dynamic_spring_bones_lod2", "lod2_max_dynamic_springs"),
                            ("max_skin_influences_lod2", "lod2_max_skin_influences")):
        need(hb[key_hb] == lod[key_lod], f"hero_budgets.{key_hb} = {hb[key_hb]} but lod_generation.{key_lod} = {lod[key_lod]}")
    need(spec["skeleton_contract"]["canonical_deform_bone_count"] == hb["canonical_deform_bones_lod0"], "skeleton_contract and hero_budgets disagree on the canonical bone count")
    for name, a in spec["archetypes"].items():
        lo, hi = a["height_range_m"]
        need(lo <= a["canonical_height_m"] <= hi, f"archetypes.{name}: canonical height outside height_range_m")
        need(a["character_controller"]["height_m"] == a["canonical_height_m"], f"archetypes.{name}: controller height != canonical height")
    tb = spec["trim_sheet_v_bands_2048"]
    res, snap, bands = tb["texture_res_px"], tb["grid_snap_px"], tb["bands"]
    need(bands[0]["v_min"] == 0.0 and bands[-1]["v_max"] == 1.0, "trim bands must start at V 0 and end at V 1")
    for prev, cur in zip(bands, bands[1:]):
        need(prev["v_max"] == cur["v_min"], f"trim bands {prev['id']} and {cur['id']} leave a gap or overlap")
    for band in bands:
        px = [round(band["v_min"] * res), round(band["v_max"] * res)]
        need(px == band["px_range"], f"trim band {band['id']}: px_range {band['px_range']} != V range x {res} = {px}")
        need(band["height_px"] == px[1] - px[0] and band["height_px"] % snap == 0, f"trim band {band['id']}: height_px must match px_range and be a multiple of {snap}")
    pal = spec["colorblind_team_palettes"]
    keys = set(pal["Default"])
    for mode, colors in pal.items():
        if isinstance(colors, dict) and mode != "cvd_qa_thresholds":
            need(set(colors) == keys, f"colorblind_team_palettes.{mode} keys differ from Default")
    need(spec["tps_camera_rig"]["aim_lane_clear_zone_m"]["max_intrusion_pct"]
         == spec["visual_qa_6cam"]["visual_diff_thresholds"]["max_aim_lane_intrusion_pct"],
         "tps_camera_rig and visual_qa_6cam disagree on the aim-lane intrusion cap")
    need(spec["level_metrics"]["min_ceiling_height_m"] == spec["non_character_budgets"]["min_ceiling_height_3p_m"],
         "level_metrics and non_character_budgets disagree on the minimum ceiling height")
    need(spec["tps_camera_rig"]["aim_lane_clear_zone_m"]["x_range"] == hb["aim_lane_clearance_m"]["x_range"],
         "tps_camera_rig and hero_budgets disagree on the aim-lane X range")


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
    check_code_bans(hub_dir)
    check_file_sizes(hub_dir)
    check_spec_owned_constants(hub_dir)
    check_spec_invariants(spec)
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
