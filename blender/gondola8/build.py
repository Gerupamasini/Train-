"""Assemble the 8-seat gondola cabin from the part modules.

  variant 'red' | 'blue' | 'silver'  : body paint
  lite=True                          : the light LOD1 (coarser corners and
                                       tubes, no window recess, no small fittings)
  printing=True                      : the 1/200 print version (spec.PRINT):
                                       thick hanger with 45 deg runs, one grip
                                       block on a wedge, 0.3 mm window recess,
                                       V-groove door outline, bottom chamfer

Hierarchy (pivots for the game asset):
  Gondola8 (root, origin = haul rope axis at the grip)
    HaulRope, grip, carriage, wheels    fixed on the rope
    Swing (empty on the hanger pivot)   hanger and cabin (swings about Y)

Every part is a closed (watertight) mesh; the cabin is solid, no interior.
"""
import os
import sys

import bpy
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from lib import bl          # noqa: E402
import spec as S            # noqa: E402
import materials as M       # noqa: E402
import cabin                # noqa: E402
import hanger               # noqa: E402
import grip                 # noqa: E402

GROUPS = ("Cabin", "Hanger", "Grip")


def empty(name, coll, loc, parent=None, size=0.5):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "ARROWS"
    e.empty_display_size = size
    coll.objects.link(e)
    e.location = loc
    if parent is not None:
        e.parent = parent
    return e


def build(variant="red", lite=False, reset=True, printing=False):
    if reset:
        bl.reset_scene()
    mode = "print" if printing else ("lod1" if lite else "lod0")
    mats = M.build(variant)
    root_c = bl.collection("Gondola8")
    cols = {k: bl.collection(f"Gondola8_{k}", root_c) for k in GROUPS}

    swing_parts = {}
    swing_parts.update(cabin.build(cols["Cabin"], mats, mode))
    swing_parts.update(hanger.build(cols["Hanger"], mats, mode))
    down = Matrix.Translation((0.0, 0.0, -S.ROPE_Z))     # cabin frame -> rope frame
    for o in swing_parts.values():
        bl.transform_mesh(o, down)
    fixed_parts = grip.build(cols["Grip"], mats, mode)

    root = empty("Gondola8", root_c, (0, 0, 0), size=0.8)
    swing = empty("Swing", root_c, S.SWING_PIVOT, root)
    for o in fixed_parts.values():
        bl.parent(o, root)
    for o in swing_parts.values():
        bl.parent(o, swing)
    parts = {**fixed_parts, **swing_parts}
    return parts, cols, mats, {"root": root, "swing": swing}


def pose(pivots, swing_deg=0.0):
    import math
    pivots["swing"].rotation_euler = (0.0, math.radians(swing_deg), 0.0)
    bpy.context.view_layer.update()


def check_closed(parts):
    """Number of non-manifold edges per part (0 = closed solid)."""
    import bmesh
    out = {}
    for k, o in parts.items():
        bm = bmesh.new()
        bm.from_mesh(o.data)
        out[k] = sum(1 for e in bm.edges if not e.is_manifold)
        bm.free()
    return out


if __name__ == "__main__":
    import time
    t = time.time()
    v = sys.argv[-1] if sys.argv[-1] in S.VARIANTS else "red"
    parts, cols, mats, piv = build(v, printing="--print" in sys.argv)
    print("[gondola8]", v, "built", len(parts), "objects in", round(time.time() - t, 1), "s")
    nt = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in parts.values())
    print("[gondola8] tris", nt)
    bad = {k: n for k, n in check_closed(parts).items() if n}
    print("[gondola8] open edges:", bad or "none")
    for k, o in sorted(parts.items()):
        mn, mx = bl.bbox(o)
        print(f"  {k:14s} {len(o.data.vertices):6d}  x {mn.x:+.3f}..{mx.x:+.3f}  y {mn.y:+.3f}..{mx.y:+.3f}"
              f"  z {mn.z:+.3f}..{mx.z:+.3f}")
