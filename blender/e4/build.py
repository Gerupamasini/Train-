"""E4 系 E444 形（先頭車）を、開いている Blender ファイルに組み立てる。

  python3 blender/e4/build.py [yamabuki|toki]      書き出さずに確かめる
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

TEX = os.path.join(ROOT, "models", "e4", "textures")


def _mirror_glass(g):
    """左右のガラス。表示器は右側面でも読める向きに直す"""
    m = g.mirrored()
    for t, mat in zip(m.T, m.M):
        k = np.isin(mat, ["led", "led_small", "led_car"])
        t[k, :, 0] = 1 - t[k, :, 0]
    return g.merge(m)


def build(variant="toki", exterior_only=False):
    """(親, {名前: オブジェクト}, マテリアル) を返す"""
    bl.reset_scene()
    b = body.Builder().build()
    mats = materials.build(variant, textures.build(variant, b.sh, TEX))
    coll = bl.collection("E4")
    root = bpy.data.objects.new("E4", None)
    coll.objects.link(root)
    half, full, dec = details.build(b, variant)
    b.skin.merge(b.skin.mirrored())
    half.merge(b.trim)
    half.merge(half.mirrored()).merge(full)
    out = {"Body": b.skin.to_object("Body", coll, mats), "Fittings": half.to_object("Fittings", coll, mats),
           "Glass": _mirror_glass(b.glass).to_object("Glass", coll, mats), "Decals": dec.to_object("Decals", coll, mats)}
    out["Coupler"] = bl.join(details.coupler(coll, mats), "Coupler")
    if not exterior_only:
        for o in interior.build(b, coll, mats):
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
    v = next((a for a in sys.argv[1:] if a in S.VARIANTS), "toki")
    r, parts_, _m = build(v)
    objs = [r] + list(r.children_recursive)
    pts = np.concatenate([np.array([o.matrix_world @ c.co for c in o.data.vertices]) for o in objs if o.type == "MESH"])
    print("[e4]", v, len(objs), "objects,", tri_count(objs), "triangles; bounds", np.round(pts.min(0), 3), np.round(pts.max(0), 3))
