"""越後湯沢駅の東口: 赤い台形屋根の駅舎、在来線をまたぐ連絡通路、在来線ホームの屋根、バス乗り場、広場。

座標は yuzawa.py と同じ（x = 新潟方、y = 西、z = 新幹線のレール面から）。東口の駅舎は新幹線に対して 8.8° 傾いているので、
正面に沿った座標（u = 正面に沿って北へ、v = 奥へ）で組み立ててから回す。寸法は東口の写真 [写] と空中写真・地図 [資] から。
"""
import numpy as np
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

import parts as P
from data import Frame
from lib.civil import Model
from materials import TILE, sign_uv
from yuzawa import F, east

YAW = np.radians(8.8)
O = np.array([2.0, -86.5])                                 # 正面の線の上の点
G = -18.2                                                  # [資] 東口の地面（標高データ 349.4 m）
FLOOR = -6.9                                               # 2 階コンコースの床（西口の広場と同じ高さ）
c_, s_ = np.cos(YAW), np.sin(YAW)
xy = lambda u, v: np.stack([O[0] + np.asarray(u, float) * c_ - np.asarray(v, float) * s_, O[1] + np.asarray(u, float) * s_ + np.asarray(v, float) * c_], -1)


def hall(m, lod=0):
    """駅舎本体。[写] 幕板の折れ点と窓の位置。"""
    _, uv = sign_uv()
    line = [(-15.6, -9.35), (-10.8, -9.35), (1.8, -4.55), (14.8, -4.55), (20.9, -8.1)]    # 幕板の上端
    T, D = 1.35, 15.0                                      # 幕板の厚さと、建物の奥行
    front = -1.3                                           # 軒の出
    # 屋根（幕板の形のまま奥へ）
    prof = np.array(line)
    low = prof - [0, T]
    for (a, b), (c, d) in zip(zip(prof, prof[1:]), zip(low, low[1:])):
        m.quads("roofred", [[(a[0], front, a[1]), (b[0], front, b[1]), (b[0], D, b[1]), (a[0], D, a[1])]])
        m.quads("fascia", [[(c[0], front, c[1]), (d[0], front, d[1]), (b[0], front, b[1]), (a[0], front, a[1])]])
        m.quads("fascia", [[(d[0], D, d[1]), (c[0], D, c[1]), (a[0], D, a[1]), (b[0], D, b[1])]])
        m.quads("louvre", [[(c[0], D, c[1]), (d[0], D, d[1]), (d[0], front, d[1]), (c[0], front, c[1])]])
    for (x, z), s in ((line[0], -1), (line[-1], 1)):
        q = np.array([(x, D, z - T), (x, front, z - T), (x, front, z), (x, D, z)], float)
        m.quads("fascia", [q if s < 0 else q[::-1]])
    # 白い壁: 幕板の下から 1 階まで
    zt = lambda u: np.interp(u, low[:, 0], low[:, 1]) + .05
    w = [(-3.5, G), (20.0, G), (20.0, float(zt(20.0))), (14.8, float(zt(14.8))), (1.8, float(zt(1.8))), (-3.5, float(zt(-3.5)))]
    m.prism("wall", w, "xz", 0, .3)
    if not lod:
        for u in np.arange(-3.5 + .92, 20, .92):           # 縦の継ぎ目
            m.box("concrete2", (u - .015, -.006, -13.8), (u + .015, 0, float(zt(u))), "b t y1")
    m.box("wall", (19.7, 0, G), (20.0, D, -9.3), "b").box("wall", (-15.2, 14.7, G), (20.0, D, -9.4), "b")
    m.box("wall", (-15.2, 0, G), (-14.9, D, -10.7), "b")
    # 斜めの幕板の下のガラス
    g = [(-14.9, -13.0), (-3.5, -13.0), (-3.5, float(zt(-3.5))), (-10.8, float(zt(-10.8))), (-14.9, float(zt(-14.9)))]
    m.prism("glassdark", g, "xz", .25, .3)
    for u in np.arange(-14.9, -3.4, .95 if not lod else 4):
        m.box("black", (u - .04, .12, -13.0), (u + .04, .3, float(zt(u))), "b")
    # 窓 [写]
    win = [(5.7, 12.8, -9.4, -7.65)] + [(u, u + .85, -9.5, -8.2) for u in (.7, 2.4, 4.0, 13.7, 15.4)] + [(u, u + .75, -11.7, -10.95) for u in (5.7, 7.35, 8.95, 10.55, 12.2)]
    for a, b, z0, z1 in win:
        m.box("glassdark", (a, -.03, z0), (b, .05, z1), "y1")
        if not lod:
            m.box("black", [(a - .05, -.07, z0 - .05), (a - .05, -.07, z1), (a - .05, -.07, z0), (b, -.07, z0)], [(b + .05, .05, z0), (b + .05, .05, z1 + .05), (a, .05, z1), (b + .05, .05, z1)], "y1")
            if b - a > 2:
                for u in np.linspace(a, b, 9)[1:-1]:
                    m.box("black", (u - .025, -.05, z0), (u + .025, 0, z1), "b t y1")
    # 1 階: 右はクリーム色の壁とポスターの窓、左はガラスの出入口
    m.box("beige", (-5.4, -.12, G), (16.0, 0, -14.0), "b y1")
    for i, u in enumerate((-4.7, -2.2, -.9, 1.6, 3.6, 7.2, 9.4, 11.6, 13.8)):
        m.box("fascia" if i % 3 == 0 else "glassdark", (u, -.16, G + 1.0), (u + .95, -.1, G + 2.6), "y1")
    a, b = (-22.0, -5.4)
    m.box("glass", (a, .28, G), (b, .32, G + 3.2), "b t")
    m.box("wall", (a, .1, G + 3.2), (b, .5, -14.0))
    for u in np.linspace(a, b, 10):
        m.box("black", (u - .05, .22, G), (u + .05, .38, G + 3.2), "b t")
    m.box("black", (a, .22, G + 2.3), (b, .38, G + 2.42))
    # 出入口の中: 床・奥の壁・明かり・エスカレーター
    m.box("pave", (a, .3, G - .2), (20, D, G + .02), "b")
    m.box("wall", (a, 11.0, G), (-3.5, 11.2, -13.0), "b").box("louvre", (a, .3, -14.0), (-3.5, 11, -13.9))
    for v in (2.5, 6.0, 9.0):
        for u in np.arange(a + 1, b, 3.0):
            m.box("lamp", (u, v, -14.04), (u + 1.8, v + .15, -14.0), "t")
    P.stairs(m, (-14, 3.5), (-14, 11), 3.0, G, G + 3.6, "wall", h=1.0, lod=lod)
    m.sign("signs", (-13.5, 10.95, G + 3.4), 7.0, .7, (1, 0, 0), uv["exit"])
    # 左の寄棟の低い屋根 [資] 地図の輪郭
    P.gable(m, "roofred", [(-41.5, -1.5), (-17, -1.5), (-17, 12.5), (-41.5, 7)], -12.4, -10.3, wall="wall")
    m.box("wall", (-38, 0, G), (-22.0, .3, -12.4), "b").box("wall", (-41, 6.5, G), (-17, 6.8, -12.3), "b").box("wall", (-41, 0, G), (-40.7, 6.8, -12.3), "b")
    m.box("glassdark", (-36, -.05, G + .9), (-24, .0, G + 2.7), "y1")
    if not lod:
        for u in np.linspace(-36, -24, 9):
            m.box("alu", (u - .04, -.09, G + .9), (u + .04, 0, G + 2.7), "b t y1")


def canopies(m, lod=0):
    """正面の黒いひさし（上は白い屋根）と、北へ続く低いひさし。"""
    _, uv = sign_uv()
    for a, b, z0, z1, y0 in ((-42.5, 14.5, -14.1, -12.6, -8.0), (14.5, 40.5, -14.75, -13.7, -7.6)):
        y1 = y0 + 7.6
        m.box("dark", (a, y0, z0), (b, y0 + .3, z1))
        m.box("dark", (a, y0 + .3, z0), (a + .3, y1, z1)).box("dark", (b - .3, y0 + .3, z0), (b, y1, z1))
        m.box("roofwhite", (a + .3, y0 + .3, z1 - .35), (b - .3, y1, z1 - .15))
        m.box("wall", (a + .3, y0 + .3, z0 + .05), (b - .3, y1, z0 + .12))
        if lod:
            continue
        for u in np.arange(a + 2, b - 2, 3.4):
            m.box("lamp", (u, y0 + 3.4, z0 + .02), (u + 1.3, y0 + 3.55, z0 + .05), "t")
    m.sign("signs", (-6.7, -8.02, -13.35), 16.6, 1.18, (1, 0, 0), uv["east"])
    for us, y, zt in (((-37, -30, -23, -14.2, -5.6, 5.1, 13.1), -7.3, -14.1), ((22.5, 28.5, 34.4, 39.8), -7.0, -14.75)):
        P.posts(m, "black", [(u, y) for u in us], G - 1, zt, .42)
    m.box("concrete2", (-42.5, -7.9, G - .6), (40, 0, G), "b")


def concourse(m, lod=0):
    """在来線をまたぐ連絡通路（2 階）: 赤い切妻屋根と、縦目地の白い壁。[資] 輪郭"""
    q = np.array([(-26.0, -27.0), (-18.0, -78.0), (15.0, -73.0), (11.0, -27.0)])   # 南西・南東・北東・北西
    side = [(q[0], q[1]), (q[1], q[2]), (q[2], q[3])]
    rows = [(-8.1, -7.4, "concrete"), (-7.4, -6.2, "wall"), (-6.2, -5.0, "glassdark", dict(win=(1.85, 1))), (-5.0, -3.95, "wall")]
    for a, b in side:
        P.facade(m, a, b, rows, lod, .92, "concrete2")
    P.slab(m, "concrete2", q, -8.1, FLOOR, "concrete")
    r0, r1 = np.array([-6.5, -26.0]), np.array([-1.6, -76.5])
    z0, z1 = -3.9, -1.7
    out = lambda p, dx, dy: np.r_[p + [dx, dy], z0 - .1]
    A, B, C, D = out(q[0], -.7, 0), out(q[1], -.7, -.7), out(q[2], .7, -.7), out(q[3], .7, 0)
    R0, R1 = np.r_[r0, z1], np.r_[r1 + [.1, -.7], z1]
    m.quads("roofred", [[A, B, R1, R0], [C, D, R0, R1]]).quads("louvre", [[B - [0, 0, .15], A - [0, 0, .15], R0 - [0, 0, .15], R1 - [0, 0, .15]], [D - [0, 0, .15], C - [0, 0, .15], R1 - [0, 0, .15], R0 - [0, 0, .15]]])
    m.add("wall", [[np.r_[q[1], -3.95], np.r_[q[2], -3.95], np.r_[r1, z1 - .1]]])
    m.beam("wall", [A, B, C], [B, R1, R1], .3, .35)
    # 橋脚
    for t in (.12, .34, .56, .78, .97):
        w, e = q[0] + (q[1] - q[0]) * t, q[3] + (q[2] - q[3]) * t
        for k in (.06, .5, .94):
            p = w + (e - w) * k
            m.box("concrete", (p[0] - .45, p[1] - .45, float(F.ground(*p)) - .5), (p[0] + .45, p[1] + .45, -8.1), "b t")
        m.beam("concrete", (*(w + (e - w) * .02), -8.5), (*(w + (e - w) * .98), -8.5), .8, .8)
    # 新幹線側の渡り（上屋の壁との間）
    m.box("wall", (-24, -28, -8.1), (10, -24.6, -3.6), "y0 y1")
    # 南側の、階段室の斜めの屋根 [写]
    P.stairs(m, xy(-27, 11), xy(-16, 11), 4.2, G + 4.2, FLOOR, "wall", "wall", 2.6, lod)
    # ホームへの階段（白い屋根）[資]
    for a, b in (((-34, -65), (-18, -63.5)), ((-30, -79), (-17, -77)), ((-34, -50), (-24, -48.5)), ((34, -61), (15, -64))):
        zg = float(F.ground(*a)) + 1.1
        P.stairs(m, a, b, 3.6, zg, FLOOR - .2, "wall", "roofwhite", 2.6, lod)


def platforms(m, lod=0):
    """在来線のホームと屋根。[資] 地図・空中写真の輪郭"""
    plat = [[(-177, -74.8), (-122, -62.6), (-74, -54.2), (-61, -49), (-36, -44.7), (-8, -42.4), (42, -41.3), (43, -43.1), (-4, -49.7), (-63, -58.4), (-96, -63.2), (-147, -72.8), (-176, -79.6)],
            [(-102, -79.6), (-34, -69.2), (115, -43.9), (114, -39.0), (-35, -63.9), (-102, -74.2)], [(-86, -86.3), (-52, -84.1), (-33, -81.1), (113, -56.9), (112, -53.2), (-33, -76.2), (-56, -79.4), (-86, -84.4)]]
    top = lambda p: F.ground(p[:, 0], p[:, 1]) + 1.12
    for q in plat:
        g = Polygon(q).buffer(0)
        x0, _, x1, _ = g.bounds
        from shapely.geometry import box
        for x in np.arange(x0, x1, 10.0):                  # 地面の起伏に合わせて、少しずつ
            h = g.intersection(box(x, -120, x + 10.0, 0))
            zc = float(np.mean(F.ground(np.array([x + 5.]), np.array([np.interp(x + 5, [-177, 115], [-76, -48])])))) + 1.1
            m.solid(h, zc - 2.0, zc, "asphalt", "concrete")
            m.solid(h.difference(g.buffer(-.8)), zc - .01, zc + .01, "concrete")
            m.solid(g.buffer(-.8).difference(g.buffer(-1.1)).intersection(h), zc - .01, zc + .015, "tactile")
    roofs = [((-130, -66.5), (-80, -58.5), 4.6, 3.5, 4.0), ((-79, -57.5), (-61, -55), 5.8, 3.5, 4.2), ((-60, -53.0), (-23, -48.6), 8.6, 4.2, 5.2), ((-91, -74.5), (-55, -69.6), 6.8, 3.5, 4.3), ((-55, -69.0), (-33, -65.8), 4.6, 3.5, 4.0),
             ((33, -67.8), (92, -58.0), 3.6, 3.4, 3.9), ((-53, -82.6), (-28, -79.0), 5.2, 3.4, 3.7)]
    for i, (a, b, w, e, r) in enumerate(roofs):
        a, b = np.array(a), np.array(b)
        d = (b - a) / np.linalg.norm(b - a)
        n = np.array([-d[1], d[0]]) * w / 2
        zc = float(np.mean(F.ground(*((a + b) / 2)))) + 1.1
        P.gable(m, "roofgray" if i == 6 else "roofred", [a - n, b - n, b + n, a + n], zc + e, zc + r, .2)
        L = np.linalg.norm(b - a)
        c = [a + d * u for u in np.arange(3, L - 1, 7.0)]
        for s in ((-1, 1) if w > 6 else (0,)):
            pp = np.array(c) + n * s * .5
            m.box("galv", np.c_[pp - .1, np.full(len(pp), zc - .2)], np.c_[pp + .1, np.full(len(pp), zc + e)], "b t")
            m.beam("galv", np.c_[pp - n * .9, np.full(len(pp), zc + e - .05)], np.c_[pp + n * .9, np.full(len(pp), zc + e - .05)], .12, .18, caps=False)


def bus(m, lod=0):
    """赤い屋根のバス乗り場。[資] 中心線は空中写真、[写] 高さと三角の飾り。"""
    _, uv = sign_uv()
    c = LineString([(-18.5, -99.5), (-16.2, -121), (-13.5, -138), (-10.5, -144.5), (-4, -148), (14, -150.5), (24, -153.5)])
    L = c.length
    wid = lambda s: np.interp(s, [0, 38, 46, 54, L - 3, L], [4.3, 4.3, 4.6, 2.6, 2.6, 1.2])
    n = 26 if not lod else 12
    s = np.linspace(0, L, n)
    p = np.array([c.interpolate(v).coords[0] for v in s])
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    r = np.c_[t[:, 1], -t[:, 0], 0 * s]
    gz = F.ground(p[:, 0], p[:, 1])
    z = np.interp(s, [0, L], [gz[0], gz[-1]])
    e, k = z + 2.7, z + 2.7 + np.interp(s, [0, 44, 54, L], [2.9, 2.9, 1.3, .8])
    W = wid(s)[:, None]
    C = np.c_[p, 0 * s]
    up = np.array([0, 0, 1.])
    E1, E2 = C + r * W + up * e[:, None], C - r * W + up * e[:, None]
    K1, K2 = C + r * W * .28 + up * k[:, None], C - r * W * .28 + up * k[:, None]
    for a, b in ((K1, E1), (E2, K2), (K2, K1)):
        m.quads("roofred", np.stack([a[:-1], b[:-1], b[1:], a[1:]], 1))
    m.quads("wall", np.stack([E1[:-1], E2[:-1], E2[1:], E1[1:]], 1) - [0, 0, .28])
    for a, s_g in ((E1, 1), (E2, -1)):
        q = np.stack([a[:-1] - up * .28, a[1:] - up * .28, a[1:], a[:-1]], 1)
        m.quads("wall", q if s_g > 0 else q[:, ::-1])
    for i, g in ((0, 1), (-1, -1)):
        q = np.array([E2[i] - up * .28, E1[i] - up * .28, E1[i], K1[i], K2[i], E2[i]])
        f = np.array([[q[0], q[1], q[2]], [q[0], q[2], q[5]], [q[5], q[2], q[3]], [q[5], q[3], q[4]]])
        m.add("wall", f if g < 0 else f[:, ::-1])
    v = np.arange(1.5, L - 1, 5.2)
    for a in v:
        q = np.array(c.interpolate(a).coords[0])
        i = min(n - 1, int(round(a / L * (n - 1))))
        for g in (-1, 1):
            o = q + r[i, :2] * g * (wid(a) - .9)
            m.tube("beige", (*o, float(np.interp(a, s, z)) - .8), (*o, float(np.interp(a, s, e)) - .2), .17, 6 if lod else 12)
    if not lod:
        for a in (8, 19, 24, 38):                          # 三角の飾り（BUS STOP）
            q = np.array(c.interpolate(a).coords[0])
            i = int(round(a / L * (n - 1)))
            d, o = t[i], r[i, :2]
            b, ze = q + o * (wid(a) + .1), float(np.interp(a, s, e))
            P0, P1, P2 = np.r_[b - d * 1.6, ze - .1], np.r_[b + d * 1.6, ze - .1], np.r_[b, ze + 2.0]
            back = np.r_[q + o * wid(a) * .3, ze + 2.0]
            m.add("wall", [[P0, P1, P2]]).add("roofred", [[P1, back, P2], [P0, P2, back]])
            m.sign("signs", np.r_[b + o * .03, ze + .55], 1.5, .45, (*d, 0), uv["busstop"])
    # 西側・南側の白い屋根の通路 [資]
    c = LineString([(-40, -98.5), (-66, -103.5), (-68, -107), (-67, -120), (-65.5, -134), (-69, -141), (-73, -144.5)])
    s = np.linspace(0, c.length, 22)
    p = np.array([c.interpolate(v).coords[0] for v in s])
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    z = np.interp(s, [0, c.length], [float(F.ground(*p[0])), float(F.ground(*p[-1]))]) + 3.0
    R = np.c_[t[:, 1], -t[:, 0], 0 * s]
    m.sweep("roofwhite", [(-2.4, 0), (-2.4, .35), (2.4, .35), (2.4, 0), (-2.4, 0)], np.c_[p, z], R)
    for i in range(1, len(s) - 1, 2):
        for g in (-1, 1):
            o = p[i] + R[i, :2] * g * 1.9
            m.tube("galv", (*o, z[i] - 3.8), (*o, z[i]), .09, 6)


WEST = Polygon([(-88, 22), (62, 22), (62, 49), (36, 49), (36, 62.5), (4, 61), (-16, 61), (-33, 61.5), (-34.5, 30), (-88, 29)])     # 西口広場の輪郭


def west_lines():
    """西口広場の区画線 [空]: まわり道に囲まれた長円の駐車場と、上下のしま模様。"""
    a = np.linspace(np.pi / 2, 3 * np.pi / 2, 9)
    q = [(3.5, 33.0), *[(-12 + 8.0 * np.cos(t), 41 + 8.0 * np.sin(t)) for t in a[::-1]], (3.5, 49.0), *[(3.5 - 7.0 * np.cos(t), 41 + 8.0 * np.sin(t)) for t in a]]
    g = list(zip(q, q[1:] + q[:1]))
    for y0, y1, x0, x1 in ((46.4, 49.0, -11.5, 6.0), (33.2, 35.6, -14.5, 5.5)):
        g += [((x, y0), (x + 1.6, y1)) for x in np.arange(x0, x1, 1.5)] + [((x0, y0), (x1 + 1.6, y0))]
    g += [((x, 35.6), (x, 46.4)) for x in (-12.4, -7.4, -2.4, 2.9)] + [((-12.4, y), (2.9, y)) for y in (39.0, 42.6)]
    g += [((x, 40.0), (x, 60.0)) for x in (-23.0, -20.6)] + [((-23.0, y), (-20.6, y)) for y in (40.0, 45.0, 50.0, 55.0, 60.0)]
    g += [((x, 58.4), (x + 1.8, 60.8)) for x in np.arange(-15, 3, 1.5)]
    g += [((x, 28.6), (x, 31.6)) for x in np.arange(-20, 9, 2.7)]
    return [(tuple(map(float, a)), tuple(map(float, b))) for a, b in g if np.hypot(a[0] - b[0], a[1] - b[1]) > .05] + [((x, 43.5), (x, 48.5)) for x in np.arange(43, 57, 2.6)]


def plaza(m, lod=0):
    """広場の舗装と白線・照明。"""
    main = Polygon([(-66, -106), (-42, -101), (40, -89), (44, -96), (30, -104), (30, -128), (34, -140), (26, -153), (-8, -148.5), (-30, -145), (-50, -143), (-64, -139), (-64, -112)])
    P.paving(m, "road", main, F, 2.0 if not lod else 8.0, .09 if not lod else .4)
    P.paving(m, "road", WEST, F, 2.0 if not lod else 8.0, .09 if not lod else .4)      # 西口
    if lod:
        return
    seg = [((-14 + 6.2 * i, -103.2 + .95 * i), (-10.5 + 6.2 * i, -122 + .95 * i)) for i in range(7)]
    P.lines(m, "yellow", seg, F)
    seg = [((x, -105.5 - (x + 58) * -.1), (x + .8, -110.5 - (x + 58) * -.1)) for x in np.arange(-56, -28, 2.6)] + [((x, -114.5 - (x + 58) * -.1), (x + .8, -119.5 - (x + 58) * -.1)) for x in np.arange(-56, -28, 2.6)]
    seg += [((x, -128.5 - (x + 48) * -.1), (x + 1.2, -139 - (x + 48) * -.1)) for x in np.arange(-48, -20, 2.6)]
    P.lines(m, "white", seg, F)
    P.lines(m, "white", west_lines(), F)
    for x, y in ((18, -118.5), (-45, -124)):               # [写] 6 灯の照明柱
        z = float(F.ground(x, y))
        m.box("concrete", (x - .55, y - .55, z - .2), (x + .55, y + .55, z + .7), "b").tube("galv", (x, y, z), (x, y, z + 14.2), .17, 10, .10)
        for a in np.arange(6) * np.pi / 3:
            d = np.array([np.cos(a), np.sin(a)])
            m.tube("galv", (x, y, z + 13.6), (x + d[0] * .7, y + d[1] * .7, z + 13.7), .04, 5).tube("white", (x + d[0] * .7, y + d[1] * .7, z + 13.9), (x + d[0] * 1.15, y + d[1] * 1.15, z + 13.3), .12, 8, .34, True)


def drugstore(m, lod=0):
    """[写] 北どなりの店（白い折板屋根、青と黄の帯）。"""
    q = [(39.5, -83.0), (68.5, -78.0), (66.5, -68.5), (37.5, -74.0)]
    g = min(float(F.ground(*p)) for p in q) - .5
    z = -9.8
    rows = [(g, -14.6, "wall"), (-14.6, -13.7, "yellow", dict(out=.12)), (-13.7, -11.2, "paleblue"), (-11.2, -10.6, "yellow", dict(out=.1)), (-10.6, z, "blue", dict(out=.1))]
    for a, b in zip(q, q[1:] + q[:1]):
        P.facade(m, a, b, rows, lod, 0)
    m.poly("roofwhite", [q], z - .2)
    d = np.subtract(q[1], q[0]) / np.linalg.norm(np.subtract(q[1], q[0]))
    a, b = np.array(q[0]) + d * 2, np.array(q[0]) + d * 16
    P.facade(m, a + [d[1] * .05, -d[0] * .05], b + [d[1] * .05, -d[0] * .05], [(-18.0, -14.9, "glassdark", dict(win=(1.6, 1)))], lod)


def pylons(m, lod=0):
    """[資] 線路に沿う送電線の鉄塔（地図の送電線の折れ点）。[写] 駅のものは高さ 54 m"""
    at = [(-226, -33, 40.0), (-34, -35, 54.0), (202, -39, 42.0)]
    pts = [P.pylon(m, x, y, float(F.ground(x, y)) - .3, h, 0.0, 6.8, lod=lod) for x, y, h in at]
    m.box("concrete", [(x - 4, y - 4, float(F.ground(x, y)) - .6) for x, y, _ in at], [(x + 4, y + 4, float(F.ground(x, y)) + .5) for x, y, _ in at], "b")
    for a, b in zip(pts, pts[1:]):
        for p, q in zip(a, b):
            P.wire(m, p, q, 4.0, 14 if not lod else 5)


def footprints():
    """街並みから外す範囲（局所座標）。"""
    return unary_union([Polygon([(-45, -100), (-45, -28), (22, -28), (28, -100)]), Polygon([(-130, -86), (-130, -44), (45, -40), (95, -40), (95, -70), (37, -90)]), Polygon([(-90, -98), (75, -92), (75, -66), (36, -66)]).convex_hull.intersection(Polygon([(36, -90), (75, -90), (75, -66), (36, -66)])),
                        Polygon([(-24, -98), (-10, -98), (30, -158), (-20, -158)])])


def build(lod=0):
    m = Model(TILE)
    t = Model(TILE)
    hall(t, lod)
    canopies(t, lod)
    m.merge(t, (*O, 0), YAW)
    concourse(m, lod)
    platforms(m, lod)
    bus(m, lod)
    plaza(m, lod)
    drugstore(m, lod)
    pylons(m, lod)
    return m, F.item()
