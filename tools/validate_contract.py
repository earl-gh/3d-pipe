#!/usr/bin/env python3
"""Validate a Kalyeah <asset>_contract.json against asset_contract.schema.json.

Usage:  python3 tools/validate_contract.py path/to/<asset>_contract.json [...]
Exit 0 when every file is valid, 1 otherwise. Needs `pip install jsonschema`.
"""

import json
import sys
from pathlib import Path

SCHEMA = (Path(__file__).resolve().parent.parent / ".agents" / "skills" / "kalyeah-3d-pipeline"
          / "resources" / "schemas" / "asset_contract.schema.json")


def main(paths):
    if not paths:
        print(__doc__.strip())
        return 1
    try:
        import jsonschema
    except ImportError:
        print("error: jsonschema is not installed. Run: pip install jsonschema")
        return 1
    validator = jsonschema.Draft202012Validator(json.loads(SCHEMA.read_text(encoding="utf-8")))
    bad = 0
    for path in paths:
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"{path}: cannot read: {e}")
            bad += 1
            continue
        errs = sorted(validator.iter_errors(data), key=lambda e: list(e.path))
        for e in errs:
            print(f"{path}: {'/'.join(map(str, e.path)) or '(root)'}: {e.message}")
        print(f"{path}: {'valid' if not errs else f'{len(errs)} error(s)'}")
        bad += bool(errs)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
