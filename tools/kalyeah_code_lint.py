#!/usr/bin/env python3
"""Lint code an agent writes for Kalyeah: Blender Python, Unity C#, and URP shaders.

Each rule is a Kalyeah ban that used to live only in prose. A hit prints the
file, line, rule id and the root-cause fix, and the run exits 1.

Usage:
  python3 tools/kalyeah_code_lint.py <file or folder> [...]
  python3 tools/kalyeah_code_lint.py --list        # print every rule

Scans .py, .cs, .shader, .hlsl, .cginc and .compute files. Comments and string
literals are ignored, so a line that only mentions a ban does not trip it.
"""

import json
import re
import sys
from pathlib import Path

SPEC = (Path(__file__).resolve().parent.parent / ".agents" / "skills" / "kalyeah-3d-pipeline"
        / "resources" / "kalyeah_spec.json")

# Fixes for the Blender APIs listed in kalyeah_spec.json dcc.forbidden_apis.
# An API in the spec without an entry here still fails, with a generic fix.
BLENDER_FIXES = {
    "action.fcurves": "Blender 5.x removed it. Use the slotted Action channelbag "
                      "(bpy_extras.anim_utils.action_get_channelbag_for_slot), as kalyeah_anim_qa.py does.",
    "mesh.use_auto_smooth": "Removed in Blender 4.1+. Use smooth shading plus mesh.normals_split_custom_set().",
    "BLENDER_EEVEE_NEXT": "Renamed in Blender 5.x. Use 'BLENDER_EEVEE'.",
    "BooleanModifier.solver='FAST'": "Use solver='EXACT' (or 'MANIFOLD') for watertight results.",
    "scene.node_tree": "Blender 5.x moved the compositor to node groups. Use scene.compositing_node_group.",
    "mesh.primitive_quad_sphere_add": "No such operator. Use bpy.ops.mesh.primitive_uv_sphere_add or primitive_ico_sphere_add.",
}

# (id, file kinds, pattern on code with comments and strings removed, fix, optional file filter)
RULES = [
    ("unity-mpb", {"cs"}, r"\bMaterialPropertyBlock\b",
     "Breaks the SRP Batcher. Use a material instance, the 32-bit RSUV, or the pre-allocated "
     "material pool (kalyeah-unity; chromas: kalyeah-skins)."),
    ("unity-dbuffer-decals", {"cs"}, r"\bDecalRendererFeature\b",
     "URP DBuffer decals are banned on mobile TBDR. Use mesh decals with Kalyeah_Decal_Mesh_URP (kalyeah-environment)."),
    ("unity-require-depth", {"cs"}, r"\brequireDepthTexture\s*=\s*true\b",
     "Depth texture is off on mobile tiers. Use VC.A plus near-fade instead of depth soft effects (kalyeah-vfx)."),
    ("unity-shadowcaster-usepass", {"shader"}, r'\bUsePass\b',
     "UsePass of URP Lit's ShadowCaster breaks the SRP Batcher. Write a custom ShadowCaster and DepthOnly pass "
     "inside the shader's HLSLINCLUDE CBUFFER (unity_shaders_hero_and_fx.md section 3)."),
    ("hero-shader-alpha-test", {"shader"}, r"\b(clip|discard)\b",
     "Alpha test in a living-hero shader defeats early-Z on tile-based GPUs. Keep the hero opaque and swap to "
     "Kalyeah_Hero_Dissolve_URP on death (kalyeah-unity).",
     lambda text: re.search(r'Shader\s+"[^"]*Hero[^"]*"', text) and not re.search(r'Shader\s+"[^"]*Dissolve[^"]*"', text)),
    ("image-to-3d", {"py", "cs"}, r"\b(meshy|tripo|tripo3d|hunyuan3d|hunyuan|trellis|rodin|hyper3d)\b",
     "Kalyeah uses no image-to-3D. Model or sculpt by hand from assets/templates (kalyeah-concept-to-ortho)."),
]

KINDS = {".py": "py", ".cs": "cs", ".shader": "shader", ".hlsl": "shader", ".cginc": "shader", ".compute": "shader"}


def strip_c_like(src):
    """Blank out // and /* */ comments and "..." strings, keeping line numbers."""
    out, i, n = [], 0, len(src)
    while i < n:
        two = src[i:i + 2]
        if two == "//":
            j = src.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i)); i = j
        elif two == "/*":
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append(re.sub(r"[^\n]", " ", src[i:j])); i = j
        elif src[i] == '"':
            j = i + 1
            while j < n and src[j] != '"' and src[j] != "\n":
                j += 2 if src[j] == "\\" else 1
            j = min(j + 1, n)
            out.append('""' + " " * max(0, j - i - 2)); i = j
        else:
            out.append(src[i]); i += 1
    return "".join(out)


def strip_python(src):
    """Blank out # comments and string literals, keeping line numbers."""
    import io
    import tokenize
    lines = src.splitlines(keepends=True)
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return src
    out = [list(l) for l in lines]
    for tok in toks:
        if tok.type in (tokenize.COMMENT, tokenize.STRING):
            (sr, sc), (er, ec) = tok.start, tok.end
            for r in range(sr - 1, er):
                a = sc if r == sr - 1 else 0
                b = ec if r == er - 1 else len(out[r])
                for c in range(a, b):
                    if out[r][c] != "\n":
                        out[r][c] = " "
    return "".join("".join(l) for l in out)


# Attributes that are valid on other objects (channelbag.fcurves, material.node_tree):
# for these, match the full owner.attribute path from the spec.
AMBIGUOUS_ATTRS = {"fcurves", "node_tree"}


def blender_rules():
    """One rule per API in kalyeah_spec.json dcc.forbidden_apis."""
    try:
        apis = json.loads(SPEC.read_text(encoding="utf-8"))["dcc"]["forbidden_apis"]
    except (OSError, KeyError, json.JSONDecodeError):
        apis = list(BLENDER_FIXES)
    rules = []
    for api in apis:
        fix = BLENDER_FIXES.get(api, "Forbidden by kalyeah_spec.json dcc.forbidden_apis.")
        rid = "blender-" + re.sub(r"[^a-z0-9]+", "-", api.lower()).strip("-")
        if "=" in api:
            # Assignment such as BooleanModifier.solver='FAST': match <anything>.solver = 'FAST'.
            attr, value = api.split("=", 1)
            pat = r"\." + re.escape(attr.split(".")[-1]) + r"\s*=\s*['\"]" + re.escape(value.strip("'\"")) + r"['\"]"
            rules.append((rid, {"py-strings"}, pat, fix))
        elif api.isupper():
            # Enum value, written as a string literal.
            rules.append((rid, {"py-strings"}, r"['\"]" + re.escape(api) + r"['\"]", fix))
        else:
            attr = api.split(".")[-1]
            pat = r"\b" + re.escape(api) + r"\b" if attr in AMBIGUOUS_ATTRS else r"\." + re.escape(attr) + r"\b"
            rules.append((rid, {"py"}, pat, fix))
    return rules


def lint_text(text, kind, where):
    """Return [(where, line, rule_id, fix)] for one source text of a given kind."""
    code = strip_python(text) if kind == "py" else strip_c_like(text)
    hits = []
    for rule in RULES + blender_rules():
        rid, kinds, pattern, fix = rule[:4]
        cond = rule[4] if len(rule) > 4 else None
        if kind == "py" and "py-strings" in kinds:
            target = strip_python_comments_only(text)
        elif kind in kinds:
            target = code
        else:
            continue
        if cond and not cond(text):
            continue
        flags = re.I if rid == "image-to-3d" else 0
        for m in re.finditer(pattern, target, flags):
            hits.append((where, target.count("\n", 0, m.start()) + 1, rid, fix))
    return hits


def strip_python_comments_only(src):
    return "\n".join(re.sub(r"(^|\s)#.*$", "", line) for line in src.splitlines())


def lint_paths(paths):
    hits = []
    for p in paths:
        files = [p] if p.is_file() else [f for f in p.rglob("*") if f.suffix in KINDS]
        for f in files:
            kind = KINDS.get(f.suffix)
            if kind:
                hits += lint_text(f.read_text(encoding="utf-8", errors="replace"), kind, str(f))
    return hits


def main(argv):
    if not argv:
        print(__doc__.strip())
        return 1
    if argv == ["--list"]:
        for rule in RULES + blender_rules():
            print(f"{rule[0]:28} {'/'.join(sorted(rule[1]))}: {rule[3]}")
        return 0
    hits = lint_paths([Path(a) for a in argv])
    for where, line, rid, fix in hits:
        print(f"{where}:{line}: [{rid}] {fix}")
    print(f"{len(hits)} problem(s).")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
