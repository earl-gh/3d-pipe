#!/usr/bin/env python3
"""Prove an edit to a Kalyeah .blend was surgical. Runs without Blender.

Compares two snapshots from scripts/kalyeah_scene_snapshot.py. Errors (exit 1):
  - an object, action or material disappeared or was renamed (Unity binds by name),
    unless it is listed in --allow-remove
  - anything changed on an object that is not in --allow
  - a bone, vertex group, shape key or UV map was removed or renamed, even on an
    allowed object, unless --allow-renames is given (skins, clips and prefabs break)
Changes on allowed objects and new objects are listed for the report.

Usage:
  python3 tools/kalyeah_scene_diff.py before.json after.json --allow SK_Hero_GearHair [--allow 'SM_Cape*']
         [--allow-remove OLD_NAME] [--allow-renames]
"""

import argparse
import fnmatch
import json
import sys

NAMED_LISTS = ("bones", "vertex_groups", "shape_keys", "uv_maps")


def _names(value):
    return set(value) if isinstance(value, (list, dict)) else set()


def diff(before, after, allow=(), allow_remove=(), allow_renames=False):
    """Return (errors, notes) as lists of strings."""
    errors, notes = [], []

    def allowed(name, patterns):
        return any(fnmatch.fnmatchcase(name, p) for p in patterns)

    b_objs, a_objs = before.get("objects", {}), after.get("objects", {})
    for name in sorted(set(b_objs) - set(a_objs)):
        if not allowed(name, allow_remove):
            errors.append(f"object {name!r} was removed or renamed. Unity prefabs and skins bind by name; "
                          f"restore it, or pass --allow-remove {name} if the task asked for it.")
    for name in sorted(set(a_objs) - set(b_objs)):
        notes.append(f"object {name!r} added")

    for name in sorted(set(b_objs) & set(a_objs)):
        old, new = b_objs[name], a_objs[name]
        changed = sorted(k for k in set(old) | set(new) if old.get(k) != new.get(k))
        if not changed:
            continue
        if not allowed(name, allow):
            errors.append(f"object {name!r} changed ({', '.join(changed)}) but the task did not ask for it. "
                          f"Revert it, or pass --allow {name} if it is in scope.")
            continue
        notes.append(f"object {name!r} changed: {', '.join(changed)}")
        if not allow_renames:
            for key in NAMED_LISTS:
                gone = sorted(_names(old.get(key)) - _names(new.get(key)))
                if gone:
                    errors.append(f"object {name!r}: {key} removed or renamed: {', '.join(gone)}. Clips, skins and "
                                  f"prefabs bind to these names; keep them, or pass --allow-renames if the task asked.")

    for key in ("actions", "materials"):
        for name in sorted(set(before.get(key, [])) - set(after.get(key, []))):
            if not allowed(name, allow_remove):
                errors.append(f"{key[:-1]} {name!r} was removed or renamed. Restore it, or pass --allow-remove {name}.")
    return errors, notes


def main(argv):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("before")
    p.add_argument("after")
    p.add_argument("--allow", action="append", default=[], help="object name or glob the task may change")
    p.add_argument("--allow-remove", action="append", default=[], help="object, action or material that may disappear")
    p.add_argument("--allow-renames", action="store_true", help="bones, vertex groups, shape keys or UV maps may be renamed")
    args = p.parse_args(argv)
    with open(args.before, encoding="utf-8") as f:
        before = json.load(f)
    with open(args.after, encoding="utf-8") as f:
        after = json.load(f)
    errors, notes = diff(before, after, args.allow, args.allow_remove, args.allow_renames)
    for n in notes:
        print(f"note: {n}")
    for e in errors:
        print(f"error: {e}")
    print(f"{'surgical' if not errors else 'NOT surgical'}: {len(errors)} error(s), {len(notes)} note(s).")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
