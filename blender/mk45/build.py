"""Assemble the Mk 45 gun mount from the part modules.

  variant 'mod4' : Mod 4 (5"/62), JMSDF Munsell N5, fabric boot, tampion
  variant 'mod2' : Mod 2 (5"/54), USN haze gray, rubber boot, open muzzle

Hierarchy (pivots for the game asset):
  Mk45 (root, origin = training axis on the stand mounting surface)
    StandRing                    fixed
    Train (empty, Z axis)        gunhouse, doors, carriage skirt
      Elevation (empty on the trunnion axis, X 0, Z 2.159)
        port shield, flange, cradle, barrel, boot, tampion
"""
import os
import sys

import bpy  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from lib import bl          # noqa: E402
import spec as S            # noqa: E402
import materials as M       # noqa: E402
import shield4              # noqa: E402
import shield2              # noqa: E402
import gun                  # noqa: E402
import base                 # noqa: E402

GROUPS = ("Shield", "Fittings", "Gun", "Base")
FITTINGS = ("Door", "Louver", "FrontDoor", "FrontLouvers", "SlotRim")


def empty(name, coll, loc, parent=None, size=0.6):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "ARROWS"
    e.empty_display_size = size
    coll.objects.link(e)
    e.location = loc
    if parent is not None:
        e.parent = parent
    return e


def reparent(ob, parent):
    bpy.context.view_layer.update()
    mw = ob.matrix_world.copy()
    ob.parent = parent
    ob.matrix_parent_inverse = parent.matrix_world.inverted()
    ob.matrix_world = mw


def build(variant="mod4", reset=True):
    mod, with_tampion = S.VARIANTS[variant]["mod"], S.VARIANTS[variant]["tampion"]
    if reset:
        bl.reset_scene()
    mats = M.build(variant)
    root_c = bl.collection("Mk45")
    cols = {k: bl.collection(f"Mk45_{k}", root_c) for k in GROUPS}
    tmp = bl.collection("_build_tmp")
    parts = {}

    if mod == "mod4":
        sh = shield4.build(cols["Shield"], mats)
        B = S.M4_BASE
    else:
        sh = shield2.build(cols["Shield"], mats, tmp)
        B = S.M2_BASE
    for k, o in sh.items():
        if k.startswith(FITTINGS):
            bl.link(o, cols["Fittings"])
    parts.update(sh)
    parts.update(base.build(cols["Base"], cols["Base"], mats["base"], B))
    gp = gun.build(cols["Gun"], mats, mod, with_tampion, tmp)
    parts.update(gp)

    for o in parts.values():
        o.name = o.name if o.name in parts else o.name
    for o in list(tmp.objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(tmp)

    # pivots
    root = empty("Mk45", root_c, (0, 0, 0), size=1.0)
    train = empty("Train", root_c, (0, 0, 0), root)
    elev = empty("Elevation", root_c, (0, 0, S.ELEV_Z * S.MM), train)
    for k, o in parts.items():
        if k == "StandRing":
            reparent(o, root)
        elif k in gp:
            reparent(o, elev)
        else:
            reparent(o, train)
    pivots = {"root": root, "train": train, "elev": elev}
    return parts, cols, mats, pivots


def pose(pivots, train_deg=0.0, elev_deg=0.0):
    import math
    pivots["train"].rotation_euler = (0.0, 0.0, math.radians(train_deg))
    pivots["elev"].rotation_euler = (0.0, -math.radians(elev_deg), 0.0)
    bpy.context.view_layer.update()


if __name__ == "__main__":
    import time
    t = time.time()
    v = sys.argv[-1] if sys.argv[-1] in S.VARIANTS else "mod4"
    parts, cols, mats, piv = build(v)
    print("[mk45]", v, "built", len(parts), "objects in", round(time.time() - t, 1), "s")
    nv = sum(len(o.data.vertices) for o in parts.values())
    nt = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in parts.values())
    print("[mk45] verts", nv, "tris", nt)
    for k, o in sorted(parts.items()):
        mn, mx = bl.bbox(o)
        print(f"  {k:16s} {len(o.data.vertices):6d}  x {mn.x:+.3f}..{mx.x:+.3f}  y {mn.y:+.3f}..{mx.y:+.3f}"
              f"  z {mn.z:+.3f}..{mx.z:+.3f}")
