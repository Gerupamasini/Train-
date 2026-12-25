"""ガーラ湯沢駅と、駅につながるスキーセンターの建物。

局所座標: 原点は西線（1 番線側）の l = 2100、x = 終点の向き、y = 左（山側）、z = レール面から（350.38 m）。
[資] 輪郭は地図と空中写真、[写] 高さと外観は駅の写真から。
"""
import numpy as np
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

import parts as P
import spec as S
from data import LINES, Frame
from lib.civil import Model
from materials import TILE, sign_uv

F = Frame("G1", 2100.0)
ROOF = [(-59, -8, -.8), (-34, -10, -.3), (-34, -15.2, 5.2), (4, -17, 5.8), (65, -18, 5.2)]   # 屋根の (x, 東の端, 西の端)
HALL = [(65, 5), (65, -50), (103, -51), (103, -53), (129, -53), (129, -51), (167, -52), (167, -44), (195, -44), (211, 3), (130, 5), (130, 7), (103, 7), (103, 5)]
PX = (-15.0, 209.0)                                        # ホームの範囲


def track_y(k, x):
    L = LINES[k]
    q = F.local(np.c_[L.X, L.Y])
    i = q[:, 0] > -400
    return np.interp(x, q[i, 0], q[i, 1])


def top_z(x):
    """建物の上端の線。[写] 入口の塔から左右へ、ゆるい弧を描いて下がる。"""
    return np.interp(x, [65, 80, 103, 103.01, 129, 129.01, 145, 167, 167.01, 211], [18.2, 19.2, 19.8, 23.5, 21.6, 18.2, 17.0, 14.6, 13.0, 11.5])


def platform(m, lod=0):
    """島式ホーム 1 面。"""
    x = np.linspace(*PX, 40)
    a, b = track_y("G1", x) - 1.78, track_y("G2", x) + 1.78
    lane = lambda mat, u, v, z: m.solid(Polygon(np.r_[np.c_[x, u], np.c_[x, v][::-1]]), z - .02, z, mat)
    T = 1.25
    m.solid(Polygon(np.r_[np.c_[x, a], np.c_[x, b][::-1]]), -.9, T, "asphalt", "concrete")
    for u, s in ((a, -1), (b, 1)):
        lane("concrete", u, u + s * .8, T + .004)
        lane("tactile", u + s * .8, u + s * 1.1, T + .006)
    # 柱と屋根（クリーム色の鉄骨、灰色の折板）
    X = np.arange(-56, 64, 6.0)
    q = np.array(ROOF, float)
    lo, hi = np.interp(X, q[:, 0], q[:, 1]), np.interp(X, q[:, 0], q[:, 2])
    rz = lambda y, x_: 7.9 - .13 * np.abs(y - (track_y("G1", x_) + track_y("G2", x_)) / 2)
    for i, v in enumerate(X):
        c = (track_y("G1", v) + track_y("G2", v)) / 2
        half = max(.6, abs(track_y("G1", v) - track_y("G2", v)) / 2 - 3.6)
        for y in ((c - half, c + half) if v > -36 else (c,)):
            m.box("beige", (v - .17, y - .17, -.9 if v < PX[0] else T), (v + .17, y + .17, float(rz(y, v)) - .5), "b t")
        for s, e in ((-1, lo[i]), (1, hi[i])):
            m.beam("beige", (v, c, float(rz(c, v)) - .45), (v, e, float(rz(e, v)) - .3), .16, .36, caps=False)
    n = 24
    xs = np.r_[np.linspace(-59, -34.01, 5), np.linspace(-34, 65, n)]
    lo, hi = np.interp(xs, q[:, 0], q[:, 1]), np.interp(xs, q[:, 0], q[:, 2])
    lo[:5], hi[:5] = np.interp(xs[:5], [-59, -34], [-8, -10]), np.interp(xs[:5], [-59, -34], [-.8, -.3])
    c = (track_y("G1", xs) + track_y("G2", xs)) / 2
    for u, v in ((lo, c), (c, hi)):
        A, B = np.c_[xs, u, rz(u, xs)], np.c_[xs, v, rz(v, xs)]
        m.quads("roofwhite", np.stack([A[:-1], A[1:], B[1:], B[:-1]], 1) + [0, 0, .14]).quads("roofgray", np.stack([B[:-1], B[1:], A[1:], A[:-1]], 1))
    for u, s in ((lo, 1), (hi, -1)):
        A = np.c_[xs, u, rz(u, xs)]
        f = np.stack([A[:-1] - [0, 0, .15], A[1:] - [0, 0, .15], A[1:] + [0, 0, .2], A[:-1] + [0, 0, .2]], 1)
        m.quads("green", f[:, ::s]).quads("green", f[:, ::-s])
    for e, i in ((-1, 0), (1, 5)):
        pass
    _, uv = sign_uv()
    Xl = np.r_[np.arange(-30, 62, 5.0), np.arange(68, 205, 5.0)]
    for k, s in (("G1", -1), ("G2", 1)):
        y = track_y(k, Xl) + s * 2.6
        z = np.where(Xl < 65, 6.4, 6.2)
        m.box("lamp", np.c_[Xl, y - .07, z], np.c_[Xl + 2.6, y + .07, z + .07], "t")
    if lod:
        return
    for v in (-6.0, 24.0, 54.0, 96.0, 140.0, 184.0):
        yc = float(track_y("G1", v) + track_y("G2", v)) / 2
        m.box("black", (v - .09, yc - 1.5, 4.0), (v + .09, yc + 1.5, 4.96))
        for s in (-1, 1):
            m.sign("signs", (v + s * .1, yc, 4.48), 2.9, .88, (0, s, 0), uv["nb_gala"])
            m.tube("beige", (v, yc + s * 1.2, 4.9), (v, yc + s * 1.2, 7.2), .03, 5)
    for v in np.arange(0, 60, 14.0):
        yc = float(track_y("G1", v) + track_y("G2", v)) / 2
        m.box("bench", (v, yc - .3, T + .4), (v + 2.4, yc + .3, T + .46)).box("galv", (v + .3, yc - .2, T), (v + .5, yc + .2, T + .4), "b").box("galv", (v + 1.9, yc - .2, T), (v + 2.1, yc + .2, T + .4), "b")
    m.box("wall", (48, -8.0, T), (53, -4.4, T + 2.9), "b").box("glassdark", (47.96, -7.4, T + .3), (53.04, -5.0, T + 2.3), "b t y0 y1")   # 待合室


def building(m, lod=0):
    """[写] 白いパネルの大きな壁、赤い絵と GALA の文字、ガラスの塔の入口。線路とホームが 1 階に入る。"""
    _, uv = sign_uv()
    h = np.array(HALL, float)[::-1]                        # 反時計回りにそろえる
    if Polygon(h).exterior.is_ccw is False:
        h = h[::-1]
    for a, b in zip(h, np.roll(h, -1, 0)):
        n = max(1, int(np.ceil(np.linalg.norm(b - a) / 6)))
        for i in range(n):
            p, q = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
            mid = (p + q) / 2
            z0 = float(F.ground(*mid)) - 1.0
            z0 = min(z0, -.9)
            if abs(mid[0] - 65) < .1 and mid[1] > -19:     # 線路の入る口
                z0 = 7.0
            e = (q - p) / np.linalg.norm(q - p) * .02
            za, zb = [float(top_z(np.clip(v[0], 65, 211) + s * (.02 if abs(q[0] - p[0]) > 1 else 0))) for v, s in ((p, np.sign(q[0] - p[0])), (q, np.sign(p[0] - q[0])))]
            if mid[0] > 102.9 and mid[0] < 103.1 or 128.9 < mid[0] < 129.1:
                za = zb = 23.5 if mid[0] < 110 else 21.6
            m.quads("roofwhite", [[np.r_[p, z0], np.r_[q, z0], np.r_[q, zb], np.r_[p, za]]])
            m.beam("alu", np.r_[p, za + .1], np.r_[q, zb + .1], .5, .3, caps=False)
            if not lod:                                    # パネルの目地
                d = (q - p) / np.linalg.norm(q - p)
                o = np.r_[d[1], -d[0], 0] * .006
                for z in np.arange(3, min(za, zb) - .5, 3.0):
                    if z > z0:
                        m.beam("concrete2", np.r_[p, z] + o, np.r_[q, z] + o, .012, .03, caps=False)
                m.beam("concrete2", np.r_[p, z0] + o, np.r_[p, za] + o, .03, .012, up=(*d, 0), caps=False)
    # 屋根: x の向きに弧を描く
    x = np.r_[np.linspace(65, 103, 5), np.linspace(103.01, 129, 4), np.linspace(129.01, 167, 5), np.linspace(167.01, 211, 5)]
    g = Polygon(HALL)
    for a, b in zip(x, x[1:]):
        if b - a < .1:
            z0, z1 = sorted((float(top_z(a)), float(top_z(b))))
            y0, y1 = g.intersection(box(a - .3, -99, b + .3, 99)).bounds[1::2]
            s = 1 if top_z(b) < top_z(a) else -1
            f = np.array([(a, y0, z0), (a, y1, z0), (a, y1, z1), (a, y0, z1)], float)
            m.quads("roofwhite", [f if s > 0 else f[::-1]])
            continue
        q = g.intersection(box(a, -99, b, 99))
        za, zb = float(top_z(a + .001)), float(top_z(b - .001))
        m.solid(q, 0, lambda p: za + (zb - za) * (p[:, 0] - a) / (b - a) - .3, "roofwhite")
    # 中: 天井・壁・柱
    m.box("louvre", (65, -19, 7.0), (210, 4.6, 7.1), "t x0 x1 y0 y1")
    for y, s in ((-18.6, 1), (4.4, -1)):
        f = np.array([(65, y, -1), (208, y, -1), (208, y, 7), (65, y, 7)], float)
        m.quads("wall", [f[::-s]])
    f = np.array([(208, -19, -1), (208, 4.6, -1), (208, 4.6, 7), (208, -19, 7)], float)
    m.quads("wall", [f[::-1]])
    m.box("concrete", (65, -18.6, -1.2), (208, 4.4, -.85), "b x1 y0 y1")
    v = np.arange(71, 206, 8.0)
    c = (track_y("G1", v) + track_y("G2", v)) / 2
    m.box("beige", np.c_[v - .35, c - .35, np.full(len(v), 1.25)], np.c_[v + .35, c + .35, np.full(len(v), 7.0)], "b t")
    # 入口の塔のガラス面 [写]
    y = -53.0
    g0 = float(F.ground(116, -56))
    P.facade(m, (106.5, y - .05), (126.5, y - .05), [(g0 + 6.5, 18.8, "glassdark", dict(win=(2.0, 7)))], lod)
    m.box("wall", (109, y - 4.6, g0 + 4.0), (125, y, g0 + 5.3))
    m.box("green", (109, y - 4.66, g0 + 4.1), (125, y - 4.6, g0 + 5.2), "y1")
    m.sign("signs", (117, y - 4.7, g0 + 4.65), 11.4, 1.0, (1, 0, 0), uv["gala_st"])
    for u in (110, 113.8, 120.2, 124):
        m.tube("beige", (u, y - 4.0, g0 - .5), (u, y - 4.0, g0 + 4), .28, 12)
    P.facade(m, (110, y - .06), (124, y - .06), [(g0, g0 + 3.6, "glassdark", dict(win=(1.75, 1)))], lod)
    # 赤い絵と GALA の文字 [写]
    px = np.array([(84, 174), (100, 163), (130, 162), (165, 168), (172, 147), (190, 150), (205, 163), (232, 153), (243, 160), (240, 182), (290, 192), (320, 208), (312, 222), (285, 226), (255, 222), (266, 238), (258, 240), (232, 222), (208, 218), (190, 228), (168, 225), (172, 212), (150, 205), (110, 194), (88, 184)], float)
    k = 27.0 / 236
    pts = np.c_[84 + (px[:, 0] - 202) * k, 11.5 - (px[:, 1] - 195) * k]
    m.prism("galared", pts, "xz", -51.4, -50.2)
    m.sign("signs", (148, -51.65, 9.0), 17.0, 4.16, (1, 0, 0), uv["gala"])
    # 小さな窓
    for a in (74, 79, 91, 96):
        m.box("glassdark", (a, -51.1, 3.0), (a + 1.6, -50.0, 5.2), "y1")
    for a in np.arange(133, 164, 5):
        m.box("glassdark", (a, -52.1, 2.0), (a + 1.6, -51.0, 3.6), "y1")
    # 山側の別棟（白い 2 階建て）[資]
    q = [(45, 14), (86, 13.5), (86, 28.5), (45, 29)]
    g1 = min(float(F.ground(*p)) for p in q) - .5
    for a, b in zip(q, q[1:] + q[:1]):
        P.facade(m, a, b, [(g1, 9.0, "wall"), (9.0, 11.0, "glassdark", dict(win=(1.8, 1))), (11.0, 13.0, "wall")], lod)
    m.poly("roofwhite", [q], 12.9)
    m.box("wall", (86, 5, 7), (91, 23, 10.5))


def yard(m, lod=0):
    """保守用車の側線の車庫と、支線の架線柱。"""
    P.gable(m, "roofwhite", [(36, -46.5), (58, -46.5), (58, -39.5), (36, -39.5)], 5.2, 6.2, .3, wall="wall")
    for y in (-46.5, -39.5):
        m.box("wall", (36, y - .08, -1.5), (58, y + .08, 5.2), "b")
    m.box("wall", (57.9, -46.5, -1.5), (58.1, -39.5, 5.2), "b")


def footprints():
    return unary_union([Polygon(HALL).buffer(1), box(-60, -20, 66, 8), box(44, 12, 92, 30), box(35, -48, 60, -38)])


def build(lod=0):
    m = Model(TILE)
    platform(m, lod)
    building(m, lod)
    yard(m, lod)
    plaza = Polygon([(64, -76), (64, -53), (103, -54), (166, -54), (194, -46), (210, -6), (216, -8), (206, -62), (120, -80)])
    P.paving(m, "road", plaza, F, 1.5 if not lod else 8.0, .22 if not lod else .4)
    if not lod:
        P.lines(m, "white", [((x, -62), (x, -57)) for x in np.arange(68, 100, 2.7)] + [((x, -62), (x, -57)) for x in np.arange(132, 164, 2.7)], F)
    return m, F.item()
