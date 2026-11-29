#!/usr/bin/env python3
"""Run a Kalyeah Blender script with the `bpy` Python module instead of the Blender app.

Same effect as `blender -b <blend> --factory-startup --python-exit-code 1 -P <script> -- <args>`.
Use it where Blender is not installed but `pip install bpy==5.2.2` works (CI, cloud sessions).

Usage:
  python3 tools/run_in_bpy.py <file.blend | -> <script.py> -- <script args>
  ("-" starts from an empty factory scene.)
"""

import runpy
import sys


def main(argv):
    if len(argv) < 2:
        print(__doc__.strip())
        return 1
    import bpy

    blend, script, rest = argv[0], argv[1], argv[2:]
    if blend == "-":
        bpy.ops.wm.read_factory_settings(use_empty=True)
    else:
        bpy.ops.wm.open_mainfile(filepath=blend)
    sys.argv = ["blender", "-b", blend, "-P", script] + rest
    try:
        runpy.run_path(script, run_name="__main__")
    except SystemExit as e:
        if isinstance(e.code, int) or e.code is None:
            return e.code or 0
        print(e.code)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
