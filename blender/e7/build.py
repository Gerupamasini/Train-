"""Assemble the E7 (E723) or W7 (W723) leading car in the open Blender file.

  python3 blender/e7/build.py [e7|w7]      quick check without export
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
ROOT = os.path.dirname(os.path.dirname(HERE))

import bpy          # noqa: E402
import numpy as np  # noqa: E402

import body         # noqa: E402
import bogies       # noqa: E402
import details      # noqa: E402
import interior     # noqa: E402
import materials    # noqa: E402
import spec as S    # noqa: E402
import textures     # noqa: E402
from lib import bl  # noqa: E402

TEX = os.path.join(ROOT, "models", "e7", "textures")


def _mirror_glass(g):
    """Left half plus right half; the displays stay readable."""
    m = g.mirrored()                       # right side: u runs with +x, as read there
    for t, mat in zip(g.T, g.M):
        k = np.isin(mat, ["led", "led_small"])
        t[k, :, 0] = 1 - t[k, :, 0]
    return g.merge(m)


def build(variant="e7", exterior_only=False):
    """Returns (root object, {name: object}, materials)."""
    bl.reset_scene()
    S.VARIANTS[variant]
    d = body.build()
    sh = d["shell"]
    mats = materials.build(textures.build(variant, sh.sk, TEX))
    coll = bl.collection("E7")
    root = bpy.data.objects.new("E7", None)
    coll.objects.link(root)
    half, full, dec = details.build(sh, d)
    skin = d["skin"]
    skin.merge(skin.mirrored())
    half.merge(half.mirrored()).merge(full)
    out = {"Body": skin.to_object("Body", coll, mats), "Fittings": half.to_object("Fittings", coll, mats),
           "Glass": _mirror_glass(d["glass"]).to_object("Glass", coll, mats), "Decals": dec.to_object("Decals", coll, mats)}
    out["Coupler"] = bl.join(details.coupler(coll, mats), "Coupler")
    if not exterior_only:
        for o in interior.build(sh, coll, mats):
            out[o.name] = o
    for o in bogies.build(coll, mats):
        out[o.name] = o
    for o in out.values():
        if o.parent is None:
            bl.parent(o, root)
    return root, out, mats


def tri_count(objs):
    n = 0
    for o in objs:
        if o.type == "MESH":
            o.data.calc_loop_triangles()
            n += len(o.data.loop_triangles)
    return n


if __name__ == "__main__":
    v = next((a for a in sys.argv[1:] if a in S.VARIANTS), "e7")
    r, parts_, _m = build(v)
    objs = [r] + list(r.children_recursive)
    pts = np.concatenate([np.array([o.matrix_world @ c.co for c in o.data.vertices]) for o in objs if o.type == "MESH"])
    print("[e7]", v, len(objs), "objects,", tri_count(objs), "triangles; bounds", np.round(pts.min(0), 3), np.round(pts.max(0), 3))
