"""Assemble the OTO Melara 127/54 Compact from the part modules.

  python3 blender/oto127/build.py          -> build and print a summary

Groups: Base (fixed on the deck), Turret (training: drum, shell, fittings),
Gun (elevating: barrel, brake, cradle).
"""
import os
import sys

import bpy  # noqa: F401  (load bpy before bmesh users)

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from lib import bl          # noqa: E402
import base as B            # noqa: E402
import details as D         # noqa: E402
import gun as G             # noqa: E402
import materials as M       # noqa: E402
import shell as SH          # noqa: E402

GROUPS = ("Base", "Turret", "Gun")


def build(nu=320, nv=160):
    bl.reset_scene()
    mats = M.build()
    root = bl.collection("Oto127")
    cols = {k: bl.collection(f"Oto127_{k}", root) for k in GROUPS}
    tmp = bl.collection("_build_tmp")
    parts = {}
    parts.update(B.build_fixed(cols["Base"], mats))
    parts.update(B.build_turret(cols["Turret"], mats))
    shell = SH.build(cols["Turret"], mats["paint"], nu, nv)
    # the slot walls and floor keep the cutters' dark material
    bl.boolean(shell, D.slot_cutters(tmp, mats["dark"]), transfer_materials=True)
    bl.shade(shell, 40.0)
    parts["Shell"] = shell
    parts.update(D.build(cols["Turret"], mats))
    parts.update(G.build(cols["Gun"], mats))
    parts.update(D.fairing(cols["Gun"], mats))
    for o in list(tmp.objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(tmp)
    return parts, cols, mats


if __name__ == "__main__":
    import time
    t = time.time()
    parts, cols, mats = build()
    print("[oto127] built", len(parts), "objects in", round(time.time() - t, 1), "s")
    tris = 0
    for k, o in sorted(parts.items()):
        n = sum(len(p.vertices) - 2 for p in o.data.polygons)
        tris += n
        print(f"   {k:20s} {n:7d} tris")
    print("   total", tris)
