"""街並み: 国土地理院の地図の建物の輪郭を、種類に応じた高さで立ち上げる。屋根の色は空中写真から。

元データは data/town.json（tools/joetsu/town.py が作る）。600 m 四方ごとに 1 つのモデルにまとめる。
高い建物は、遠景の写真からカメラの位置を求めて高さを測った（models/joetsu/REFERENCES.md）。
"""
import json
import os

import numpy as np
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

import spec as S
from data import HERE, LINES, ground
from lib.civil import Model, polygons
from materials import TILE

CELL = 600.0
STREY = {"house": 3.0, "rc": 3.1}
# [写] 高さを測った建物: (本線の距離, 右への距離, 高さ, 外壁)
TALL = [(-83, -151, 40, "rc_gray"), (-249, -91, 34, "rc_slate"), (-234, -199, 35, "rc_yellow"), (-489, -297, 23, "rc_white"), (-407, -332, 18, "rc_white"), (-412, -363, 15, "rc_white"), (-610, -429, 13, "rc_beige"), (-721, -477, 11, "rc_beige"), (28, -39, 13.5, "rc_brick"),
        (-419, 43, 42, "rc_yellow"), (64, -178, 22, "rc_tan"), (142, -124, 14, "rc_slate"), (182, -93, 28, "rc_white"), (218, -70, 15, "rc_white"), (30, -93, 13, "rc_gray"), (367, -156, 20, "rc_tan"), (317, -130, 14, "rc_white"),
        (207, -292, 30, "rc_yellow"), (313, -271, 22, "rc_yellow"), (412, -274, 19, "rc_tan"), (578, -267, 27, "rc_white"), (764, -193, 35, "rc_tan"), (468, -182, 18, "rc_white"), (-92, -234, 16, "rc_gray"), (142, 171, 14, "rc_tan"),
        (449, 132, 12, "rc_white"), (-577, 472, 14, "rc_white"), (55, 481, 14, "rc_white"), (-580, 820, 13, "rc_white")]
# 町でいちばん高い塔（本線の西、トンネルの南）。位置と向きは基図の輪郭、高さと段は遠景写真から
# parts: 塔に沿った座標での (u0, u1, v0, v1, 高さ)。u は写真の正面側、v は写真の右側
TOWER = dict(s=-672.0, o=-444.0, yaw=-30.0, parts=[(-14, 9, -15.5, 15.5, 98.0), (9, 14, -6, 15.5, 56.0), (-31, -14, 7, 37, 43.0)], roof=(-2.5, 0.0, 9.5, 8.0))
ROOFS = dict(roofred=(150, 80, 70), roofdark=(70, 74, 78), roofgray=(128, 131, 134), roofwhite=(196, 196, 194), roofblue=(92, 116, 146), roofbrown=(112, 96, 86), roofgreen=(84, 118, 108))
_cache = None


def _roof(c):
    """空中写真の色に、いちばん近い屋根の材質。色合いを明るさより重く見る。"""
    c = np.array(c, float)
    k = lambda v: np.r_[(v[0] - v[1]) * 2.2, (v[2] - v[1]) * 2.2, v.mean() * .8]
    return min(ROOFS, key=lambda n: np.linalg.norm(k(np.array(ROOFS[n], float)) - k(c)))


def _taken():
    """専用のモデルがある所。"""
    import gala
    import urasa
    import viaduct
    import yuzawa
    import yuzawa_east
    out = []
    for F, g in ((yuzawa.F, yuzawa.outline().buffer(6)), (yuzawa.F, box(-30, 18, 32, 30)), (yuzawa_east.F, yuzawa_east.footprints()), (gala.F, gala.footprints()), (urasa.F, urasa.footprints())):
        for p in polygons(g):
            c = np.array(p.exterior.coords)
            out.append(Polygon(np.stack(F.world(c[:, 0], c[:, 1]), 1)))
    return unary_union(out + [viaduct.Deck(d[0]).shape.buffer(1.5) for d in S.DECKS])


def buildings():
    """[(種類, 高さ, 外壁, 屋根, 輪郭)]"""
    global _cache
    if _cache is not None:
        return _cache
    taken, D = _taken(), LINES["D"]
    from shapely.prepared import prep
    near = prep(taken)
    P, W = [], []
    for code, lv, col, q in json.load(open(os.path.join(HERE, "data", "town.json"))):
        g = Polygon(np.array(q, float).reshape(-1, 2) / 10 * [1, -1]).buffer(0)
        for p in polygons(g)[:1]:
            if near.intersects(p) and taken.intersection(p).area > .2 * p.area:
                continue
            P.append(Polygon(p.exterior))
            W.append((code, lv, _roof(col)))
    c = np.array([[p.centroid.x, p.centroid.y] for p in P])
    s, o = D.project(c)
    tall = {}
    for a, b, h, w in TALL:
        d = np.hypot(s - a, o - b) + np.array([0 if q[0] == 3102 else 15 for q in W])
        i = int(d.argmin())
        assert d[i] < 25, (a, b, d[i])
        tall[i] = (h, w)
    out = []
    for i, (p, (code, lv, roof)) in enumerate(zip(P, W)):
        A = p.area
        r = (int(abs(c[i][0]) * 10) * 7919 + int(abs(c[i][1]) * 10) * 104729) % 1000 / 1000     # 場所で決まる乱数
        if i in tall:
            h, wall = tall[i]
        elif code in (3111, 3112):                         # 壁のない屋根
            h, wall = 3.6 if A < 300 else 5.0, None
        elif code == 3102:
            h = lv * 3.1 + 1 if lv else 9.8 if A < 300 else 12.9 if A < 900 else 11.0
            wall = ("rc_white", "rc_beige", "rc_gray", "rc_tan")[int(r * 4)]
        else:
            h = lv * 3.0 if lv else 3.4 if A < 38 else 6.0 + (r > .55) * 1.2 if A < 260 else 7.4
            wall = ("house_white", "house_cream", "house_gray", "house_brown", "house_white", "house_cream")[int(r * 6)]
        out.append((code, h, wall, roof, p))
    _cache = out
    return out


def _cells():
    d = {}
    for b in buildings():
        c = b[4].centroid
        d.setdefault((int(np.floor(c.x / CELL)), int(np.floor(c.y / CELL))), []).append(b)
    return d


def keys():
    return [f"town_{i}_{j}" for i, j in sorted(_cells())]


def walls(m, mat, g, z0, z1, z_top=None):
    """外壁。窓が半端に切れないよう、1 面ごとに窓の数を整数にする。z_top: 屋根に沿った上端（関数）"""
    kind = mat.split("_")[0]
    n = max(1, round((z1 - z0) / STREY[kind]))
    q = np.array(g.exterior.coords)[:-1]
    if not g.exterior.is_ccw:
        q = q[::-1]
    a, b = q, np.roll(q, -1, 0)
    L = np.linalg.norm(b - a, axis=1)
    k = L > .05
    a, b, L = a[k], b[k], L[k]
    u = np.maximum(np.round(L / 3.6), np.where(L > 1.8, 1, .25))
    f = lambda p: np.full(len(p), z1) if z_top is None else z_top(p)
    za, zb = f(a), f(b)
    v = lambda z: (z - z0) / (z1 - z0) * n
    base = z0 - 3.0                                        # 斜面の下がった側まで
    Q = np.stack([np.c_[a, np.full(len(a), base)], np.c_[b, np.full(len(b), base)], np.c_[b, zb], np.c_[a, za]], 1)
    o = 0 * u
    m.quads(mat, Q, np.stack([np.c_[o, o + v(base)], np.c_[u, o + v(base)], np.c_[u, v(zb)], np.c_[o, v(za)]], 1))


def house(m, g, h, wall, roof, z0, lod):
    """切妻の家。棟は長い辺に平行。"""
    r = np.array(g.minimum_rotated_rectangle.exterior.coords)[:4]
    e = [np.linalg.norm(r[1] - r[0]), np.linalg.norm(r[2] - r[1])]
    d = (r[1] - r[0]) / e[0] if e[0] >= e[1] else (r[2] - r[1]) / e[1]
    n, w, c = np.array([-d[1], d[0]]), min(e) / 2, r.mean(0)
    k = min(.42, 2.3 / w)                                  # 屋根の勾配
    zr = lambda p: z0 + h + k * (w - np.abs((np.asarray(p)[:, :2] - c) @ n))
    # 棟で 2 つに分けて、それぞれを平らな屋根面にする
    halves = [Polygon([c - d * 99, c + d * 99, c + d * 99 + n * s * 99, c - d * 99 + n * s * 99]) for s in (1, -1)]
    for s, H in zip((1, -1), halves):
        plane = lambda p, s=s: z0 + h + k * (w - s * ((np.asarray(p)[:, :2] - c) @ n))
        over = g.buffer(.45 if not lod else .0, join_style="mitre").intersection(H)
        for q in polygons(over):
            loops = [np.array(q.exterior.coords)[:-1]]
            m.poly(roof, loops, lambda p, f=plane: f(p) + .12, True)
            if not lod:
                on = lambda a, b: (np.abs((a - c) @ n) < .02) & (np.abs((b - c) @ n) < .02)
                m.solid(q, lambda p, f=plane: f(p) - .10, lambda p, f=plane: f(p) + .12, None, roof, None, on)
        for q in polygons(g.intersection(H)):
            walls_half(m, wall, q, z0, z0 + h, plane, lambda a, b: (np.abs((a - c) @ n) < .02) & (np.abs((b - c) @ n) < .02))


def walls_half(m, mat, g, z0, z1, plane, skip):
    kind = mat.split("_")[0]
    q = np.array(g.exterior.coords)[:-1]
    if not g.exterior.is_ccw:
        q = q[::-1]
    a, b = q, np.roll(q, -1, 0)
    L = np.linalg.norm(b - a, axis=1)
    k = (L > .05) & ~skip(a, b)
    a, b, L = a[k], b[k], L[k]
    if not len(a):
        return
    n = max(1, round((z1 - z0) / STREY[kind]))
    u = np.maximum(np.round(L / 3.6), np.where(L > 1.8, 1, .25))
    v = lambda z: (z - z0) / (z1 - z0) * n
    base, o, za, zb = z0 - 1.5, 0 * u, plane(a), plane(b)
    zt = np.full(len(a), z1)
    Q = np.stack([np.c_[a, o + base], np.c_[b, o + base], np.c_[b, zt], np.c_[a, zt]], 1)
    m.quads(mat, Q, np.stack([np.c_[o, o + v(base)], np.c_[u, o + v(base)], np.c_[u, o + n], np.c_[o, o + n]], 1))
    t = (za > z1 + .05) | (zb > z1 + .05)                  # 妻の壁（窓なしの部分の色を使う）
    if t.any():
        Q = np.stack([np.c_[a, zt], np.c_[b, zt], np.c_[b, zb], np.c_[a, za]], 1)[t]
        m.quads(mat, Q, np.array([[(.02, .72), (.2, .72), (.2, .98), (.02, .98)]]))


def block(m, g, h, wall, roof, z0, lod, tall):
    """陸屋根の建物。"""
    walls(m, wall, g, z0, z0 + h)
    ring = g.buffer(-.35, join_style="mitre")
    if lod or ring.is_empty:
        m.solid(g, z0 + h, z0 + h, roof)
        return
    m.solid(ring, z0 + h - .6, z0 + h - .5, roof)
    m.solid(g.difference(ring), z0 + h - .6, z0 + h, "concrete", "concrete")
    if h > 9 and g.area > 150:                             # 塔屋と設備
        c = g.representative_point()
        r = np.array(g.minimum_rotated_rectangle.exterior.coords)[:2]
        yaw = np.arctan2(*(r[1] - r[0])[::-1])
        m.obox("concrete", (c.x, c.y, z0 + h + 1.1), (min(7, g.area ** .5 * .35), min(5, g.area ** .5 * .25), 3.2), yaw, "b")


def tower(m, o, lod):
    """町でいちばん高い塔: 段の付いた角柱と、四角すいの屋根 [写]"""
    T = TOWER
    X, Y = LINES["D"].offset(T["s"], T["o"]) - o[:2]
    z0 = float(ground(X + o[0], Y + o[1])) - o[2]
    th = np.radians(T["yaw"]) + float(LINES["D"].at(T["s"])[3])
    R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
    at = lambda q: np.array(q, float) @ R.T + [X, Y]
    rect = lambda a, b, c, d, e=0: Polygon(at([(a - e, c - e), (b + e, c - e), (b + e, d + e), (a - e, d + e)]))
    for a, b, c, d, h in T["parts"]:
        walls(m, "rc_beige", rect(a, b, c, d), z0 - 6, z0 + h)
        m.solid(rect(a, b, c, d, .5), z0 + h, z0 + h + 1.2, "concrete", "concrete", "concrete")
    u, v, r, rise = T["roof"]
    z = z0 + T["parts"][0][4] + 1.2
    m.solid(rect(u - r + 1.5, u + r - 1.5, v - r + 1.5, v + r - 1.5), z, z + 3.0, "beige", "beige", "beige")
    c = at([(u - r, v - r), (u + r, v - r), (u + r, v + r), (u - r, v + r)])
    top = np.r_[at([(u, v)])[0], z + 3.0 + rise]
    for i in range(4):
        m.add("roofbrown", [[np.r_[c[i], z + 3.0], np.r_[c[(i + 1) % 4], z + 3.0], top]])


def build(key, lod=0):
    i, j = map(int, key.split("_")[1:])
    B = _cells()[i, j]
    c = np.mean([[b[4].centroid.x, b[4].centroid.y] for b in B], 0)
    o = np.array([*c, float(ground(*c))])
    m = Model(TILE)
    for code, h, wall, roof, g in B:
        q = np.array(g.exterior.coords)[:-1]
        z0 = float(np.median(ground(q[:, 0], q[:, 1]))) - o[2]
        g = Polygon(q - c).buffer(0)
        if g.geom_type != "Polygon" or g.is_empty:
            continue
        if wall is None:
            m.solid(g, z0 + h - .25, z0 + h, roof, roof, "louvre")
            if not lod:
                r = np.array(g.minimum_rotated_rectangle.buffer(-.5, join_style="mitre").exterior.coords)[:4] if g.area > 20 else q[:0]
                for p in r:
                    m.box("galv", (*(p - .08), z0 - .5), (*(p + .08), z0 + h - .2), "b t")
        elif wall.startswith("house") and g.area < 900 and h < 12:
            house(m, g, h, wall, roof, z0, lod)
        else:
            block(m, g, h, wall, roof if roof != "roofred" else "roofgray", z0, lod, h > 20)
    X, Y = LINES["D"].offset(TOWER["s"], TOWER["o"])
    if (int(np.floor(X / CELL)), int(np.floor(Y / CELL))) == (i, j):
        tower(m, o, lod)
    return m, dict(x=round(float(o[0]), 3), y=round(float(o[2]), 3), z=round(float(-o[1]), 3))
