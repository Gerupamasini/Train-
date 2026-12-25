"""N700A 783 形（1 号車）を、開いている Blender ファイルに組み立てる。

  python3 blender/n700a/build.py [g|x]      書き出さずに確かめる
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
import surf         # noqa: E402
import textures     # noqa: E402
from lib import bl  # noqa: E402

TEX = os.path.join(ROOT, "models", "n700a", "textures")
DEFAULT = "g"
_shell = []


def shell():
    """曲面の表は作るのに時間がかかるので、1 回の実行では使い回す"""
    if not _shell:
        _shell.append(surf.Shell())
    return _shell[0]


def _mirror_glass(g):
    """右側のガラス。表示器は右側面でも読める向きに直す"""
    m = g.mirrored()
    for t, mat in zip(m.T, m.M):
        k = np.isin(mat, body.SCREENS)
        t[k, :, 0] = 1 - t[k, :, 0]
    return m


def skin(variant, k=1.0):
    """(左の Builder, 外板, ガラス)。大きな A のロゴの車は、帯の切れ方が違う右側を別に作る"""
    logo = S.VARIANTS[variant]["logo"]
    L = body.Builder(k, logo, False, shell()).build()
    R = body.Builder(k, logo, True, shell()).build() if logo == "big" else L
    right = R.skin.mirrored(), _mirror_glass(R.glass)
    return L, L.skin.merge(right[0]), L.glass.merge(right[1])


def build(variant=DEFAULT, exterior_only=False):
    """(親, {名前: オブジェクト}, マテリアル) を返す"""
    bl.reset_scene()
    b, sk, gl = skin(variant)
    mats = materials.build(textures.build(variant, b.sh, TEX))
    coll = bl.collection("N700A")
    root = bpy.data.objects.new("N700A", None)
    coll.objects.link(root)
    half, full, dec = details.build(b, variant)
    half.merge(b.trim)
    half.merge(half.mirrored()).merge(full)
    out = {"Body": sk.to_object("Body", coll, mats), "Fittings": half.to_object("Fittings", coll, mats),
           "Glass": gl.to_object("Glass", coll, mats), "Decals": dec.to_object("Decals", coll, mats)}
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
    v = next((a for a in sys.argv[1:] if a in S.VARIANTS), DEFAULT)
    r, parts_, _m = build(v)
    objs = [r] + list(r.children_recursive)
    pts = np.concatenate([np.array([o.matrix_world @ c.co for c in o.data.vertices]) for o in objs if o.type == "MESH"])
    print("[n700a]", v, len(objs), "objects,", tri_count(objs), "triangles; bounds", np.round(pts.min(0), 3), np.round(pts.max(0), 3))
