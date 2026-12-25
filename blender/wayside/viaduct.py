"""ラーメン高架橋。床版は左半分（中心から高欄まで）と、複線の内側（中心から軌道間の中央まで）。"""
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
