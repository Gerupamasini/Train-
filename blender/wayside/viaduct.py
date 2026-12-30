"""ラーメン高架橋。床版は左半分（中心から高欄まで）と、複線の内側（中心から軌道間の中央まで）。"""
import bmesh
from mathutils import Vector

import spec as S
from lib import bl, sweep


def deck_outer(name, coll, m, lod=0):
    d = S.DECK
    e, t, h = d["edge"], d["parapet_t"], d["parapet_h"]
    b0, b1, bz = d["beam_y"] - d["beam_w"] / 2, d["beam_y"] + d["beam_w"] / 2, -d["beam_h"]
    top = [(0, 0), (e - t - .55, 0), (e - t - .55, d["walk"]), (e - t, d["walk"]), (e - t, h - .02), (e - t + .02, h), (e - .02, h), (e, h - .02), (e, -d["tip"]), (b1 + .12, -d["slab"])]
    low = [(b1, -d["slab"] - .10), (b1, bz + .03), (b1 - .03, bz), (b0 + .03, bz), (b0, bz + .03), (b0, -d["slab"] - .10), (b0 - .12, -d["slab"]), (0, -d["slab"])]
    if lod:
        top = [(0, 0), (e - t, 0), (e - t, h), (e, h), (e, -d["tip"]), (b1, -d["slab"])]
        low = [(b1, bz), (b0, bz), (b0, -d["slab"]), (0, -d["slab"])]
    parts = [sweep.strip(name, coll, top + low, S.MODULE, m["concrete"], tile=2.0, smooth=30)]
    if not lod:                                               # 高欄の上の手すり
        parts.append(sweep.strip(name + "_rail", coll, bl.rrect(.05, .05, .02, 2, e - t / 2, h + .30)[::-1], S.MODULE, m["steel"], closed=True, smooth=50))
        parts.append(bl.box(name + "_post", coll, (.05, .05, .30), (S.MODULE / 2, e - t / 2, h + .15), m["steel"]))
        parts.append(bl.box(name + "_seam", coll, (.012, .004, h - d["walk"] - .05), (.006, e - t - .001, (h + d["walk"]) / 2), m["dark_concrete"]))
    return bl.join(parts, name)


def deck_inner(name, coll, m, lod=0):
    d = S.DECK
    return sweep.strip(name, coll, [(0, 0), (S.PAIR / 2, 0), (S.PAIR / 2, -.02), (S.PAIR / 2, -d["slab"]), (0, -d["slab"])], S.MODULE, m["concrete"], tile=2.0, smooth=30)


def _box(name, coll, mn, mx, mat, bevel, tile=2.0):
    return sweep.box_uv(bl.box_minmax(name, coll, mn, mx, mat, bevel, 1), tile)


def cap(name, coll, m, y1, lod=0):
    """横梁。中心から y1 まで。"""
    p, z = S.PIER, -S.DECK["slab"]
    return _box(name, coll, (-p["cap_w"] / 2, 0, z - p["cap_h"]), (p["cap_w"] / 2, y1, z), m["concrete"], 0)


def column(name, coll, m, lod=0):
    """柱（上端 z = 0、長さ 1 m。シミュレーターが縦に伸ばす）。"""
    c = S.PIER["col"] / 2
    return _box(name, coll, (-c, -c, -1.0), (c, c, 0), m["concrete"], 0)


def footing(name, coll, m, lod=0):
    a, b, h = S.PIER["footing"]
    return _box(name, coll, (-a / 2, -b / 2, -h), (a / 2, b / 2, .12), m["dark_concrete"], 0)


def girder(name, coll, m, lod=0):
    """箱桁の左半分（床版の下）。"""
    g, z = S.GIRDER, -S.DECK["slab"]
    prof = [(g["top"] + .25, z), (g["top"], z - .25), (g["bottom"], z - g["h"]), (0, z - g["h"])]
    return sweep.strip(name, coll, prof, S.MODULE, m["concrete"], tile=2.0, smooth=20)


def wall(name, coll, m, lod=0):
    """壁の橋脚の左半分（上端 z = 0、長さ 1 m。シミュレーターが縦に伸ばす）。角は丸い。"""
    q = S.WALL
    n = 2 if lod else 5
    import math
    r = .7
    prof = [(-q["x"], 0)] + [(-q["x"] + r - r * math.cos(a), q["y"] - r + r * math.sin(a)) for a in (math.pi / 2 * i / n for i in range(n + 1))]
    prof += [(-x, y) for x, y in prof[::-1]]
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    d = 0.0
    for (x0, y0), (x1, y1) in zip(prof, prof[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 1e-6:
            continue
        f = bm.faces.new([bm.verts.new(p) for p in ((x0, y0, 0), (x1, y1, 0), (x1, y1, -1), (x0, y0, -1))])
        for lp, c in zip(f.loops, ((d, 0), (d + L, 0), (d + L, 1), (d, 1))):
            lp[uv].uv = (c[0] / 2, c[1] / 2)
        d += L
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if sum(f.normal.dot(f.calc_center_median() - Vector((0, 0, -.5))) for f in bm.faces) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    ob = bl.from_bm(name, bm, coll)
    ob.data.materials.append(m["concrete"])
    bl.shade(ob, 35)
    return ob


def head(name, coll, m, lod=0):
    """橋脚の頭（桁を受ける張り出し）の左半分。"""
    q, z = S.WALL, -S.DECK["slab"] - S.GIRDER["h"]
    return _box(name, coll, (-q["head_x"], 0, z - q["head_h"]), (q["head_x"], q["head_y"], z), m["concrete"], 0)
