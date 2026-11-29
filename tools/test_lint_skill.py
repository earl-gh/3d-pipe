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

    def test_real_tree_is_clean(self):
        L.REPO = self._repo
        self.assertEqual(L.main([]), 0, L.errors)


if __name__ == "__main__":
    unittest.main()
