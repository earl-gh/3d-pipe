#!/usr/bin/env python3
"""Tests for tools/lint_skill.py. Usage: python3 -m unittest tools/test_lint_skill.py"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lint_skill as L  # noqa: E402

HUB_DIR = L.DEFAULT_ROOT / L.HUB


class LintTest(unittest.TestCase):
    def setUp(self):
        L.errors.clear()
        self.tmp = Path(tempfile.mkdtemp())
        self._repo = L.REPO
        L.REPO = Path("/")

    def tearDown(self):
        L.REPO = self._repo

    def write(self, name, text):
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_flags_catch_unknown_flag_in_block_and_inline(self):
        md = self.write("a.md", "```sh\nblender -b x -P scripts/kalyeah_qa_gate.py -- \\\n  --mode hero --bogus 1\n```\n"
                                "Inline `kalyeah_lod_generator.py --nope`.\n")
        L.check_flags(HUB_DIR, [md])
        self.assertEqual(len(L.errors), 2, L.errors)

    def test_flags_accept_real_flags_and_ignore_comment_lines(self):
        md = self.write("a.md", "```sh\n# kalyeah_qa_gate.py audits the scene\nblender --python-expr x -P scripts/kalyeah_qa_gate.py -- \\\n"
                                "  --mode weapon --out-json q.json\n```\n`kalyeah_qa_gate.py --mode construct`\n")
        L.check_flags(HUB_DIR, [md])
        self.assertEqual(L.errors, [])

    def test_image_to_3d_flagged_unless_line_states_the_ban(self):
        self.write("s/SKILL.md", "Run it through Meshy first.\n- No image-to-3D, even for blockouts.\n**NEVER** use image-to-3D tools.\n")
        L.check_no_image_to_3d(self.tmp)
        self.assertEqual(len(L.errors), 1, L.errors)
        self.assertIn(":1:", L.errors[0])

    def test_drift_catches_copied_number(self):
        md = self.write("a.md", "Silhouette IoU `>= 0.80` and `base_heavy` `R=0.44 m`.\n")
        L.check_drift([md], L.json.loads((HUB_DIR / "resources" / "kalyeah_spec.json").read_text()))
        self.assertEqual(len(L.errors), 1, L.errors)
        self.assertIn("silhouette IoU", L.errors[0])

    def test_area_sections_required_in_order(self):
        good = "## Rules\n## Load\n## Steps\n## Gate\n## Hand off\n"
        L.check_area_sections({"kalyeah-x": good, "kalyeah-y": "## Rules\n## Steps\n## Load\n## Gate\n## Hand off\n",
                               "kalyeah-z": "## Rules\n## Load\n## Steps\n"})
        self.assertEqual(len(L.errors), 2, L.errors)

    def test_spec_keys_must_exist(self):
        spec = {"a": {"b": 1}}
        L.check_spec_keys({"kalyeah-x": "- Spec keys: `a.b`, `a.c`.\nNot a spec line: `zzz`.\n"}, spec)
        self.assertEqual(len(L.errors), 1, L.errors)
        self.assertIn("'a.c'", L.errors[0])

    def test_spec_invariants_catch_internal_drift(self):
        import copy
        spec = L.json.loads((HUB_DIR / "resources" / "kalyeah_spec.json").read_text())
        L.check_spec_invariants(spec)
        self.assertEqual(L.errors, [])
        bad = copy.deepcopy(spec)
        bad["lod_generation"]["lod1_max_deform_bones"] = 60
        bad["trim_sheet_v_bands_2048"]["bands"][1]["v_min"] = 0.49
        L.check_spec_invariants(bad)
        self.assertTrue(any("lod1_max_deform_bones" in e for e in L.errors), L.errors)
        self.assertTrue(any("gap or overlap" in e for e in L.errors), L.errors)

    def test_code_lint_bans_and_ignores_comments_and_strings(self):
        import kalyeah_code_lint as C
        cs = '// MaterialPropertyBlock in a comment\nvar s = "MaterialPropertyBlock";\nvar b = new MaterialPropertyBlock();\n'
        self.assertEqual([h[1:3] for h in C.lint_text(cs, "cs", "x")], [(3, "unity-mpb")])
        py = "me.use_auto_smooth = True\nok = mat.node_tree\nok2 = channelbag.fcurves\nx = action.fcurves\n"
        self.assertEqual(sorted(h[2] for h in C.lint_text(py, "py", "x")), ["blender-action-fcurves", "blender-mesh-use-auto-smooth"])
        hero = 'Shader "Kalyeah/StylizedHero_URP" { clip(a); }'
        dissolve = 'Shader "Kalyeah/Hero_Dissolve_URP" { clip(a); }'
        self.assertEqual(len(C.lint_text(hero, "shader", "x")), 1)
        self.assertEqual(C.lint_text(dissolve, "shader", "x"), [])

    def test_scene_diff_enforces_surgical_edits(self):
        import copy
        import kalyeah_scene_diff as D
        before = {"objects": {
            "SK_Hero_Body": {"type": "MESH", "verts": 100, "shape_keys": ["Basis", "Blink_Full"], "vertex_groups": ["head"]},
            "SM_Cape": {"type": "MESH", "verts": 40, "uv_maps": ["UVMap"], "vertex_groups": ["def_cape_01"]},
            "Rig_Hero": {"type": "ARMATURE", "bones": {"root": None, "hips": "root"}}},
            "actions": ["Run_F"], "materials": ["M_Body"]}
        after = copy.deepcopy(before)
        after["objects"]["SM_Cape"]["verts"] = 36
        self.assertEqual(D.diff(before, after, allow=["SM_Cape*"])[0], [])
        self.assertEqual(len(D.diff(before, after)[0]), 1)
        after["objects"]["SM_Cape"]["vertex_groups"] = ["def_cape_A"]
        self.assertEqual(len(D.diff(before, after, allow=["SM_Cape"])[0]), 1)
        self.assertEqual(D.diff(before, after, allow=["SM_Cape"], allow_renames=True)[0], [])
        renamed = copy.deepcopy(before)
        renamed["objects"]["SK_Hero_Body_v2"] = renamed["objects"].pop("SK_Hero_Body")
        renamed["actions"] = []
        errors, notes = D.diff(before, renamed, allow=["*"])
        self.assertEqual(len(errors), 2, errors)
        self.assertIn("added", notes[0])

    def test_file_size_cap_and_frozen_baseline(self):
        hub = self.tmp / "hub"
        (hub / "scripts").mkdir(parents=True)
        L.REPO = self.tmp
        (self.tmp / "tools").mkdir()
        (hub / "scripts" / "small.py").write_text("x = 1\n" * 10)
        (hub / "scripts" / "big.py").write_text("x = 1\n" * 1001)
        (hub / "scripts" / "kalyeah_visual_diff_qa.py").write_text("x = 1\n" * 1074)
        L.check_file_sizes(hub)
        self.assertEqual(len(L.errors), 2, L.errors)
        self.assertTrue(any("big.py" in e and "crosses" in e for e in L.errors))
        self.assertTrue(any("frozen" in e for e in L.errors))

    def test_spec_owned_constants_must_not_be_literals(self):
        hub = self.tmp / "hub"
        (hub / "scripts").mkdir(parents=True)
        L.REPO = self.tmp
        (hub / "scripts" / "a.py").write_text("MIN_CEILING_HEIGHT_M = 4.5\nOTHER = 3\n")
        (hub / "scripts" / "b.py").write_text("MAX_VISTA_DRAW_CALLS = int(spec['cap'])\n")
        L.check_spec_owned_constants(hub)
        self.assertEqual(len(L.errors), 1, L.errors)
        self.assertIn("a.py:1", L.errors[0])

    def test_real_tree_is_clean(self):
        L.REPO = self._repo
        self.assertEqual(L.main([]), 0, L.errors)


if __name__ == "__main__":
    unittest.main()
