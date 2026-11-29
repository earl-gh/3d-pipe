"""Kalyeah scene snapshot (Blender 5.2.2 LTS).

Writes the names and counts that Unity prefabs, animations and skins bind to: objects, parents,
material slots, modifiers, vertex groups, UV maps, shape keys, mesh attributes, bones, actions.
Take one snapshot before an edit and one after, then run tools/kalyeah_scene_diff.py to prove
the edit touched only what the task asked for.

Usage (Headless):
  blender -b hero.blend --factory-startup --python-exit-code 1 \
    -P kalyeah_scene_snapshot.py -- --out qa/before.json
  (edit, save)
  blender -b hero.blend --factory-startup --python-exit-code 1 \
    -P kalyeah_scene_snapshot.py -- --out qa/after.json
  python3 tools/kalyeah_scene_diff.py qa/before.json qa/after.json --allow SK_Hero_GearHair
"""

import argparse
import json
import os
import sys

try:
    import bpy  # noqa: F401
except ImportError:
    raise SystemExit((__doc__ or "") + "\nThis script runs inside Blender 5.2.2 LTS. See Usage above.")


def _mesh(me):
    return {
        "verts": len(me.vertices),
        "faces": len(me.polygons),
        "uv_maps": [uv.name for uv in me.uv_layers],
        "shape_keys": [k.name for k in me.shape_keys.key_blocks] if me.shape_keys else [],
        "attributes": sorted(a.name for a in me.attributes if not a.name.startswith(".")),
    }


def snapshot():
    objects = {}
    for ob in bpy.data.objects:
        entry = {
            "type": ob.type,
            "parent": ob.parent.name if ob.parent else None,
            "parent_bone": ob.parent_bone or None,
            "materials": [s.material.name if s.material else None for s in ob.material_slots],
            "modifiers": [[m.name, m.type] for m in ob.modifiers],
            "vertex_groups": [g.name for g in ob.vertex_groups],
        }
        if ob.type == "MESH":
            entry.update(_mesh(ob.data))
        elif ob.type == "ARMATURE":
            entry["bones"] = {b.name: (b.parent.name if b.parent else None) for b in ob.data.bones}
        objects[ob.name] = entry
    return {
        "blend": bpy.data.filepath,
        "blender": bpy.app.version_string,
        "objects": objects,
        "actions": sorted(a.name for a in bpy.data.actions),
        "materials": sorted(m.name for m in bpy.data.materials),
    }


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Kalyeah scene snapshot for kalyeah_scene_diff.py")
    p.add_argument("--out", required=True)
    args = p.parse_args(argv)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(snapshot(), f, indent=2, sort_keys=True)
    print(json.dumps({"ok": True, "out": args.out}))


if __name__ == "__main__":
    main()
