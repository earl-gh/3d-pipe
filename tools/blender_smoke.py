#!/usr/bin/env python3
"""Run the Kalyeah Blender scripts for real on the canonical templates and check their reports.

Needs a Python that can `import bpy` (pip install bpy==5.2.2) and, for the render steps,
libEGL (apt-get install libegl1). Every output goes to a temporary folder; the templates
are never written.

Usage:
  python3 tools/blender_smoke.py [--python /path/to/python-with-bpy] [--keep DIR]
Exit 0 only when every step ran and every check below held.
"""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HUB = REPO / ".agents" / "skills" / "kalyeah-3d-pipeline"
SCRIPTS = HUB / "scripts"
TEMPLATES = REPO / "assets" / "templates"

KIT_SCENE = """
import bpy, sys
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 2))
w = bpy.context.object; w.name = "SM_Kit_Wall_4m"; w.scale = (2, 0.1, 2)
bpy.ops.object.transform_apply(scale=True)
m = w.modifiers.new("Bevel", "BEVEL"); m.width = 0.03; m.segments = 1
bpy.ops.object.modifier_apply(modifier=m.name)
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
"""


def report(text):
    """The script's JSON report: the line after @@JSON@@, or the last JSON object printed."""
    if "@@JSON@@" in text:
        return json.loads(text.rsplit("@@JSON@@", 1)[1].strip().splitlines()[0])
    start = text.rfind("\n{")
    return json.loads(text[start:].strip()) if start >= 0 else {}


def steps(out):
    agile = str(TEMPLATES / "kalyeah_base_agile.blend")
    s = []
    for a in ("kid", "agile", "heavy"):
        s.append((f"qa_gate {a}", str(TEMPLATES / f"kalyeah_base_{a}.blend"), "kalyeah_qa_gate.py",
                  ["--mode", "hero", "--compact-kid", "true" if a == "kid" else "false", "--out-json", f"{out}/qa_{a}.json"],
                  lambda r: r.get("pass") is True and r.get("error_count") == 0))
    s += [
        ("rig_builder", "-", "kalyeah_template_rig_builder.py", ["--out-dir", f"{out}/templates"], lambda r: r.get("ok") is True),
        ("snapshot", agile, "kalyeah_scene_snapshot.py", ["--out", f"{out}/snap.json"], lambda r: r.get("ok") is True),
        ("prep_highpoly", agile, "kalyeah_prep_highpoly.py",
         ["--objects", "SM_Hero_Body", "--archetype", "agile", "--landmarks-out", f"{out}/lm.json", "--save", f"{out}/prep.blend"],
         lambda r: r.get("ok") is True and abs(r.get("target_height_m", 0) - 1.75) < 1e-6),
        ("uv hero", agile, "kalyeah_uv_td_pack.py", ["--object", "SM_Hero_Body", "--mode", "hero", "--save", f"{out}/uv.blend"],
         lambda r: r.get("ok") is True),
        ("lod", agile, "kalyeah_lod_generator.py", ["--objects", "SM_Hero_Body", "--armature", "Armature", "--save", f"{out}/lods.blend"],
         lambda r: r.get("ok") is True and not r.get("errors")),
        ("facial", agile, "kalyeah_facial_blendshapes.py", ["--target", "SM_Hero_Body", "--check-blink", "--out-json", f"{out}/facial.json"],
         lambda r: r.get("pass") is True),
        ("rom", agile, "kalyeah_rom_channelbags.py", ["--armature", "Armature", "--save", f"{out}/rom.blend", "--telemetry-out", f"{out}/rom.json"],
         lambda r: r.get("ok") is True),
        ("anim_qa", f"{out}/rom.blend", "kalyeah_anim_qa.py", ["--armature", "Armature", "--out-json", f"{out}/anim_qa.json"],
         lambda r: r.get("pass") is True),
        ("export", agile, "kalyeah_export_unity.py", ["--hero", "Smoke", "--out-fbx", f"{out}/SK_Smoke.fbx", "--sheet", f"{out}/sheet.png"],
         lambda r: r.get("ok") is True and r.get("roundtrip", {}).get("roundtrip_ok") is True),
        ("vista", "-", "kalyeah_vista_builder.py",
         ["--recipe", str(HUB / "examples" / "arena_vista_recipe_example.json"), "--out-fbx", f"{out}/vista.fbx"],
         lambda r: r.get("ok") is True),
        ("vfx meshes", "-", "kalyeah_hardsurface_weapon_prep.py", ["--build-vfx", "all", "--save", f"{out}/vfx.blend"],
         lambda r: r.get("ok") is True),
        ("uv trim", f"{out}/kit.blend", "kalyeah_uv_td_pack.py", ["--object", "SM_Kit_Wall_4m", "--mode", "trim", "--save", f"{out}/kit_uv.blend"],
         lambda r: r.get("uv_result", {}).get("band_face_counts", {}).get("band1_cornices_bevels", 0) > 0
         and r["uv_result"]["band_face_counts"].get("band3_stripes_signage") == 0),
        ("env qa", f"{out}/kit.blend", "kalyeah_env_qa_and_export.py", ["--grid", "4.0", "--gen-collision", "none", "--out-dir", f"{out}/env"],
         lambda r: r.get("piece_count") == 1 and r.get("exported_files")),
    ]
    return s


def main(argv):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--python", default=sys.executable, help="a Python interpreter that can import bpy")
    p.add_argument("--keep", default="", help="keep outputs in this folder")
    args = p.parse_args(argv)
    out = Path(args.keep or tempfile.mkdtemp(prefix="kalyeah_smoke_"))
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run([args.python, "-c", KIT_SCENE, str(out / "kit.blend")], capture_output=True, check=True)

    failed = 0
    for name, blend, script, script_args, ok in steps(out):
        proc = subprocess.run([args.python, str(REPO / "tools" / "run_in_bpy.py"), blend, str(SCRIPTS / script), "--", *script_args],
                              capture_output=True, text=True, timeout=1200)
        text = proc.stdout + proc.stderr
        try:
            rep = report(proc.stdout)
            good = ok(rep)
        except (ValueError, KeyError, IndexError):
            rep, good = {}, False
        failed += not good
        tail = "" if good else " :: " + text.strip().splitlines()[-1][:160] if text.strip() else ""
        print(f"{'PASS' if good else 'FAIL'}  {name:16} exit={proc.returncode}{tail}")
    print(f"{failed} failed. Outputs: {out}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
