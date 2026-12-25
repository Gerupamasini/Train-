"""浦佐駅: 高架の上のホーム 2 面と上屋、西口の色ちがいの壁、東口の橙色の跨線橋。

局所座標: 原点は下り本線の s = 29720、x = 新潟方、y = 左（西）、z = レール面から（130.3 m）。
[資] 輪郭は地図と空中写真、[写] 高さの割り付けと色は駅の写真から。
"""
import numpy as np
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

import parts as P
import spec as S
from data import Frame
from lib.civil import Model
from materials import TILE, sign_uv

F = Frame("D", 29720.0)
X0, X1 = S.URASA_STATION[0] - 29720, S.URASA_STATION[1] - 29720
WEST = ([X0, -112, -99, X1 - 10, X1], [12.4, 13.2, 16.0, 14.0, 10.2])
EAST = ([X0, -113, 85, X1 - 10, X1], [-19.6, -20.4, -21.0, -18.6, -14.6])
G = -13.2
TOP = 1.25
Z = dict(cope=11.2, up=7.4, w1=7.4, w0=2.0, mid=-.6)
STAIRS = [(-74, -62), (-34, -22), (22, 34)]


def west(x):
    return np.interp(x, *WEST)


def east(x):
    return np.interp(x, *EAST)


def outline():
    x = np.r_[X0, -160, -112, -99, -40, 20, 85, 140, X1 - 10, X1]
    return Polygon(np.r_[np.c_[x, west(x)], np.c_[x, east(x)][::-1]])


def outline_world():
    c = np.array(outline().exterior.coords)
    return Polygon(np.stack(F.world(c[:, 0], c[:, 1]), 1))


def walls(m, lod=0):
    """[写] 白い横長のパネルと、連続する窓の帯。"""
    for f, s in ((west, 1), (east, -1)):
        x = np.r_[X0, np.arange(X0 + 13, X1 - 12, 8.8), X1 - 10, X1]
        for a, b in zip(x, x[1:]):
            p, q = (a, float(f(a))), (b, float(f(b)))
            if s > 0:
                p, q = q, p
            c = (a + b) / 2
            rows = [(Z["w1"], Z["cope"], "wall", dict(inner="louvre")), (Z["w0"], Z["w1"], "glass", dict(win=(2.2, 3))), (-1.6, Z["w0"], "wall", dict(inner="louvre"))]
            if s > 0 and -106 < c < 6 or s < 0 and -80 < c < -28:      # 駅舎の部分は下まで壁
                rows += [(-2.7, -1.6, "glassdark", dict(win=(1.1, 1))), (-5.0, -2.7, "wall"), (-7.6, -5.0, "glassdark", dict(win=(1.1, 2))), (-8.9, -7.6, "wall")]
            else:
                rows += [(-3.6, -1.6, "wall")]
            P.facade(m, p, q, rows, lod, 0)
            if not lod:
                for z in (8.7, 9.95, .35, 1.2):            # 横の目地
                    n = np.array([0, s * .02])
                    m.beam("concrete2", (*(p + n), z), (*(q + n), z), .012, .03, caps=False)
        P0 = np.c_[x, f(x), np.full(len(x), Z["cope"] + .06)]
        m.beam("dark", P0[:-1], P0[1:], .36, .16, caps=False)
    # 西側の色ちがいのパネル [写] 茶紫・黄土・水色の市松
    col = ["purple", "ochre", "paleblue", "wall"]
    pat = {-1: [0, 3, 0, 1, 2, 0], 0: [1, 0, 3, 2, 0, 1], 1: [0, 2, 1, 0, 3, 0]}
    rows = [(9.3, 11.0), (7.5, 9.3), (.2, 1.9), (-1.5, .2), (-4.0, -2.75), (-4.95, -4.0)]
    for x0 in (-10.0, -92.0):
        for i, k in enumerate((-1, 0, 1)):
            a, b = x0 + i * 6.6, x0 + (i + 1) * 6.6
            for (z0, z1), c in zip(rows, pat[k]):
                if col[c] != "wall":
                    ya, yb = float(west(a)), float(west(b))
                    P.facade(m, (b, yb + .03), (a, ya + .03), [(z0, z1, col[c])], 1)
    _, uv = sign_uv()
    m.sign("signs", (-66, float(west(-66)) + .12, .3), 12.0, 1.9, (-1, 0, 0), uv["jr_urasa"])


def roof(m, lod=0):
    x = np.linspace(X0, X1, 27)
    w, e, o = west(x), east(x), np.ones(len(x))
    r1, r0 = 1.3 * o, -8.6 * o                             # [資] 中央の帯
    for ya, yb, za, zb in ((w, r1, 10.6, 11.6), (r1, r0, 11.9, 11.9), (r0, e, 11.6, 10.6)):
        A, B = np.c_[x, ya, o * za], np.c_[x, yb, o * zb]
        m.quads("roofwhite", np.stack([A[:-1], B[:-1], B[1:], A[1:]], 1)).quads("louvre", np.stack([A[1:], B[1:], B[:-1], A[:-1]], 1) - [0, 0, .2])
    for y, s in ((1.3, 1), (-8.6, -1)):
        f = np.array([(X0, y, 11.4), (X1, y, 11.4), (X1, y, 11.95), (X0, y, 11.95)])
        m.quads("roofwhite", [f[::-s]])
    for x_, s in ((X0, -1), (X1, 1)):                      # 妻面の幕板
        w_, e_ = float(west(x_)), float(east(x_))
        m.prism("wall", [(e_, 7.0), (w_, 7.0), (w_, Z["cope"]), (1.3, 12.2), (-8.6, 12.2), (e_, Z["cope"])], "yz", x_, x_ - s * .16)
    zr = lambda y, x_: np.where(y > 1.3, 10.6 + (west(x_) - y) / (west(x_) - 1.3), np.where(y < -8.6, 10.6 + (y - east(x_)) / (-8.6 - east(x_)), 11.6))
    X = np.arange(X0 + 4, X1 - 2, 8.8)
    for v in X:
        w_, e_ = float(west(v)), float(east(v))
        rows = [(w_ - .5, -S.FORM), (3.3, TOP - 1.9), (2.35, -S.FORM), (-6.75, -S.FORM), (e_ + .5, -S.FORM)]
        for y, z in (rows[0], rows[2], rows[3], rows[4]):
            m.box("frame", (v - .24, y - .24, z), (v + .24, y + .24, float(zr(y, v)) - .5), "b t")
            if not lod:
                for s in (-1, 1):
                    if e_ + .6 < y + s * 2.6 < w_ - .6:
                        m.beam("frame", (v, y, 8.4), (v, y + s * 2.6, 10.6), .16, .24, caps=False)
        pts = [(w_ - .3, 10.1), (1.3, 11.1), (-8.6, 11.1), (e_ + .3, 10.1)]
        for p, q in zip(pts, pts[1:]):
            m.beam("frame", (v, *p), (v, *q), .24, .6, caps=False)
    if not lod:
        x = np.linspace(X0 + .3, X1 - .3, 24)
        for t in np.linspace(.04, .96, 11):
            y = west(x) + (east(x) - west(x)) * t
            q = np.c_[x, y, zr(y, x) - .35]
            m.beam("frame", q[:-1], q[1:], .12, .2, caps=False)


def platform(m, sgn, lod=0):
    """相対に置いた、待避線の外側のホーム。"""
    xa, xb = -210.0, 200.0
    x = np.unique(np.r_[np.linspace(xa, xb, 32), [v for q in STAIRS for v in q]])
    yi = np.full(len(x), 7.40 if sgn > 0 else -11.70)
    yo = (west(x) if sgn > 0 else east(x)) - sgn * .9
    g = Polygon(np.r_[np.c_[x, yi], np.c_[x, yo][::-1]])
    holes = []
    for a, b in STAIRS:
        c = float((yi[0] + (west if sgn > 0 else east)((a + b) / 2)) / 2) + sgn * .6
        holes.append((a, b, c - 1.6, c + 1.6))
        g = g.difference(box(a, c - 1.6, b, c + 1.6))
    m.solid(g, -S.FORM, TOP, "asphalt", "concrete")
    lane = lambda mat, u, v, z: m.solid(Polygon(np.r_[np.c_[x, u], np.c_[x, v][::-1]]), z - .01, z, mat)
    lane("concrete", yi, yi + sgn * .8, TOP + .004)
    lane("tactile", yi + sgn * .8, yi + sgn * 1.1, TOP + .006)
    for a, b, y0, y1 in holes:
        for i in range(24 if not lod else 6):
            n = 24 if not lod else 6
            u = b - (b - a) * (i + 1) / n
            z = TOP - 6.0 * (i + 1) / n
            m.box("concrete2", (u, y0, z - .3), (u + (b - a) / n, y1, z), "y0 y1 b x1")
        for yy, s in ((y0, 1), (y1, -1)):
            q = np.array([(a, yy, -6), (b, yy, -6), (b, yy, TOP), (a, yy, TOP)], float)
            m.quads("wall", [q[::-s]])
        for c0, c1 in (((a - .12, y0 - .12), (b, y0)), ((a - .12, y1), (b, y1 + .12)), ((a - .12, y0), (a, y1))):
            m.box("concrete2", (*c0, TOP), (*c1, TOP + 1.1), "b")
    yl = yi[0] + sgn * 1.8
    v = np.arange(xa + 3, xb - 3, 4.4)
    m.box("lamp", np.c_[v, np.full(len(v), yl - .07), np.full(len(v), 7.2)], np.c_[v + 2.5, np.full(len(v), yl + .07), np.full(len(v), 7.27)], "t")
    if lod:
        return
    _, uv = sign_uv()
    for v in np.arange(-190, 190, 48.0):
        y = yi[0] + sgn * 2.4
        for dx, key, w, h, zc in ((0, "led", 5.2 * .7, .62, 3.4), (16, "nb_urasa", 2.9, .88, 3.3)):
            u = v + dx
            m.box("black", (u - .09, y - w / 2 - .04, TOP + zc - h / 2 - .04), (u + .09, y + w / 2 + .04, TOP + zc + h / 2 + .04))
            for s in (-1, 1):
                m.sign("signs", (u + s * .1, y, TOP + zc), w, h, (0, s, 0), uv[key]).tube("frame", (u, y + s * w * .42, TOP + zc), (u, y + s * w * .42, 10.4), .03, 5)
        yb = float(yo[0]) - sgn * 1.2
        m.box("bench", (v + 6, yb - .25, TOP + .4), (v + 9, yb + .25, TOP + .46)).box("galv", (v + 6.4, yb - .2, TOP), (v + 6.6, yb + .2, TOP + .4), "b").box("galv", (v + 8.4, yb - .2, TOP), (v + 8.6, yb + .2, TOP + .4), "b")
    y = yi[0] + sgn * 1.5                                  # 固定柵（扉の所をあける）
    for v in np.arange(xa + 6, xb - 8, 6.25):
        for z in (1.05, .6, .15):
            m.tube("white", (v, y, TOP + z), (v + 3.3, y, TOP + z), .022, 5)
        k = np.linspace(v, v + 3.3, 9)
        m.tube("white", np.c_[k, np.full(9, y), np.full(9, TOP)], np.c_[k, np.full(9, y), np.full(9, TOP + 1.05)], .015, 4)


def lower(m, lod=0):
    """西口の 1 階（濃い色の帯とガラスの出入口）と、高架下の壁。"""
    a, b = -104.0, 4.0
    x = np.linspace(a, b, 13)
    for u, v in zip(x, x[1:]):
        p, q = (v, float(west(v))), (u, float(west(u)))
        P.facade(m, p, q, [(-9.9, -8.9, "blue" if 0 else "dark", dict(out=1.6))], 1)
        P.facade(m, (p[0], p[1] - 1.6), (q[0], q[1] - 1.6), [(G - .5, G + .5, "concrete"), (G + .5, -9.9, "glassdark", dict(win=(1.5, 1), frame="dark"))], lod)
        m.box("dark", (u - .4, p[1] - .9, G - .6), (u + .4, p[1] - .1, -8.9), "b t")
    for y, s in ((float(west(-50)) - 1.7, 1), (-20.0, -1)):
        pass
    m.box("concrete", (-104, -8.0, G - .6), (4, -7.7, -1.8), "b")
    for x_ in (-104.0, 4.0):
        m.box("wall", (x_ - .12, -7.8, G - .6), (x_ + .12, float(west(x_)) - 1.6, -1.8), "b")


def overbridge(m, lod=0):
    """[写] 東口: 橙色の壁の跨線橋、駅名と時計の塔、北へ下りる 2 本の階段。"""
    _, uv = sign_uv()
    fl = G + 6.3
    rows = [(fl - .9, fl, "concrete"), (fl, fl + 1.1, "orange"), (fl + 1.1, fl + 2.3, "glassdark", dict(win=(1.6, 1))), (fl + 2.3, fl + 3.6, "orange")]
    con = [(-71, -20.6), (-71, -40), (-36, -40), (-36, -20.6)]
    for a, b in zip(con, con[1:]):
        P.facade(m, a, b, [(fl - .9, fl + .9, "wall"), (fl + .9, fl + 2.6, "glassdark", dict(win=(1.6, 1))), (fl + 2.6, fl + 4.6, "wall")], lod, 0)
    P.slab(m, "brown", con, fl + 4.3, fl + 4.6, "wall")
    P.slab(m, "concrete2", con, fl - .9, fl, "concrete")
    br = [(-70.6, -40), (-70.6, -72.6), (-62, -72.6), (-62, -40)]
    for a, b in zip(br, br[1:]):
        P.facade(m, a, b, rows, lod, 0)
    P.slab(m, "brown", br, fl + 3.3, fl + 3.6, "orange")
    P.slab(m, "concrete2", br, fl - .9, fl, "concrete")
    # 正面の塔 [写]
    m.box("orange", (-71.4, -74.0, fl - 1.2), (-61.2, -72.6, fl + 7.0))
    if not lod:
        for z in np.arange(fl - .6, fl + 7, .6):
            m.box("brown", (-71.41, -74.01, z), (-61.19, -72.7, z + .03))
    m.sign("signs", (-66.3, -74.05, fl + 5.6), 6.6, .85, (1, 0, 0), uv["urasa_e"])
    m.tube("white", (-66.3, -73.9, fl + 3.9), (-66.3, -74.12, fl + 3.9), .75, 24, caps=True)
    m.box("black", (-66.33, -74.15, fl + 3.9), (-66.27, -74.12, fl + 4.5)).box("black", (-66.3, -74.15, fl + 3.87), (-65.9, -74.12, fl + 3.93))
    for y in (-60, -71.5):                                 # 階段（北へ下りる）
        g = float(F.ground(-46, y))
        P.stairs(m, (-46.5, y), (-62, y), 3.0, g, fl, "orange", "brown", 2.5, lod)
    P.posts(m, "concrete", [(x, y) for x in (-69.8, -62.8) for y in (-46, -54, -62, -70)] + [(x, y) for x in (-70, -53.5, -37) for y in (-26, -39)], G - 1, fl - .9, .8)
    P.gable(m, "roofred", [(-115, -47.5), (-71, -46), (-71, -42.6), (-115, -44)], G + 3.0, G + 3.7, .2)
    P.posts(m, "galv", [(x, -45.4) for x in np.arange(-112, -72, 6)], G - 1, G + 3.0, .16)
    P.gable(m, "roofred", [(-62, -46), (-32, -46), (-32, -42.6), (-62, -42.6)], G + 3.0, G + 3.7, .2)
    P.posts(m, "galv", [(x, -44.3) for x in np.arange(-60, -32, 6)], G - 1, G + 3.0, .16)
    # 在来線の島式ホーム [資]
    m.box("asphalt", (-161, -33.6, G - .8), (100, -28.0, G + .55), "b")
    for a, b in ((-101, -71), (-36, 20)):
        P.gable(m, "roofred", [(a, -33.8), (b, -33.8), (b, -28), (a, -28)], G + 4.3, G + 4.9, .2)
        P.posts(m, "galv", [(x, y) for x in np.arange(a + 3, b, 7.0) for y in (-32.4, -29.4)], G + .5, G + 4.35, .2)


def footprints():
    return unary_union([outline().buffer(1.5), box(-116, -75, -30, -20), box(-162, -36, 100, -27)])


def build(lod=0):
    m = Model(TILE)
    walls(m, lod)
    roof(m, lod)
    platform(m, 1, lod)
    platform(m, -1, lod)
    lower(m, lod)
    overbridge(m, lod)
    P.paving(m, "road", Polygon([(-122, -47), (-122, -92), (-20, -92), (-20, -47), (-46, -47), (-46, -75), (-73, -75), (-73, -47)]), F, 2.0 if not lod else 8.0, .09 if not lod else .4)
    P.paving(m, "road", Polygon([(-104, 18), (-104, 24), (-78, 26), (-78, 62), (-10, 62), (-10, 30), (4, 30), (4, 17)]), F, 2.0 if not lod else 8.0, .09 if not lod else .4)
    if not lod:
        P.lines(m, "white", [((x, 41), (x, 46)) for x in np.arange(-66, -46, 2.6)] + [((-13, y), (-18, y)) for y in np.arange(30, 60, 2.6)] + [((x, -90), (x, -85)) for x in np.arange(-68, -30, 2.6)], F)
    return m, F.item()
