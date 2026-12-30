"""前面の部品: 貫通扉と額縁、種別表示、灯具、タイフォン、ワイパー、手すり、足掛け、幌、ジャンパ連結器、
スカートと排雪器、連結器。すべて車両の座標（+X が前）で作る。左右対称の物は y > 0 側を作って鏡像にする。
"""
import math

import numpy as np

import shell as H
import spec as S
from lib.shapes import EYE, box, disc, lathe, tube
from lib.soup import Patch, Soup, inside, offset_loop, resample, rrect, unit

SH = H.Shell(True)
FX = np.array([1.0, 0, 0])


_P = np.linspace(0, S.U2, 200)


def surf(y, z):
    """前面の (|y|, z) の点と法線"""
    p = float(np.interp(y, SH.base(_P, H.v_of(z))[:, 1], _P))
    return SH.at((p, z)), SH.normal((p, z))


class Plate:
    """x = 一定の平らな板。塗り分けの線で切る。座標は (y, z)"""

    def __init__(self, soup, paint, x, car, lines=()):
        self.s, self.paint, self.x, self.car, self.lines = soup, paint, x, car, lines

    def P(self, yz, x=None):
        yz = np.asarray(yz, float)
        return np.stack([np.full(yz.shape[:-1], self.x if x is None else x), yz[..., 0], yz[..., 1]], -1)

    def T(self, yz):
        return H.tex(self.car, np.abs(yz[..., 0]), H.v_of(np.asarray(yz)[..., 1]))

    def fill(self, outer, holes=(), mat="paint", x=None):
        """穴のあいた板"""
        o = np.asarray(outer, float)
        lo, hi = o.min(0), o.max(0)
        pt = Patch([lo[0], hi[0]], [lo[1], hi[1]], .001).line(o, True)
        for h in holes:
            pt.line(np.asarray(h, float), True)
        if mat == "paint":
            for z in self.lines:
                if lo[1] + .003 < z < hi[1] - .003:
                    pt.line(np.array([(lo[0], z), (hi[0], z)]))
        uv, tri = pt.triangulate()
        q = uv[tri]
        c = q.mean(1)
        k = inside(o, c)
        for h in holes:
            k &= ~inside(np.asarray(h, float), c)
        m = self.paint(c) if mat == "paint" else mat
        self.s.add(self.P(q[k], x), FX, self.T(q[k]), m[k] if mat == "paint" else mat)

    def wall(self, loop, x0, x1, mat="paint", out=True):
        """縁の厚み。out = 外向き"""
        lp = np.asarray(loop, float)
        t = unit(np.roll(lp, -1, 0) - np.roll(lp, 1, 0))
        n = np.stack([t[:, 1], -t[:, 0]], 1)
        area = np.sum(lp[:, 0] * np.roll(lp[:, 1], -1) - np.roll(lp[:, 0], -1) * lp[:, 1])
        n *= (1 if area > 0 else -1) * (1 if out else -1)
        N = np.stack([np.zeros(len(n)), n[:, 0], n[:, 1]], 1)
        m = self.paint(.5 * (lp + np.roll(lp, -1, 0))) if mat == "paint" else mat
        self.s.quads(self.P(lp, x0), self.P(lp, x1), N, self.T(lp), m, True)

    def split(self, lp):
        for z in self.lines:
            a, b = lp[:, 1] - z, np.roll(lp[:, 1], -1) - z
            k = np.where(a * b < -1e-9)[0]
            if len(k):
                f = (a[k] / (a[k] - b[k]))[:, None]
                lp = np.insert(lp, k + 1, lp[k] * (1 - f) + np.roll(lp, -1, 0)[k] * f, 0)
        return lp

    def edge(self, loop, x, r, mat="paint", depth=.05, n=3):
        """丸めた縁つきの出っ張り: 前の面の輪郭を返す"""
        prev, px = np.asarray(loop, float), x - r
        self.wall(prev, x - depth, px, mat)
        for i in range(1, n + 1):
            a = math.radians(90 * i / n)
            q, qx = offset_loop(loop, r * (1 - math.cos(a))), x - r + r * math.sin(a)
            t = unit(np.roll(prev, -1, 0) - np.roll(prev, 1, 0))
            am = math.radians(90 * (i - .5) / n)
            area = np.sum(prev[:, 0] * np.roll(prev[:, 1], -1) - np.roll(prev[:, 0], -1) * prev[:, 1])
            nn = np.stack([t[:, 1], -t[:, 0]], 1) * (1 if area > 0 else -1)
            N = np.stack([np.full(len(nn), math.sin(am)), nn[:, 0] * math.cos(am), nn[:, 1] * math.cos(am)], 1)
            m = self.paint(.5 * (prev + np.roll(prev, -1, 0))) if mat == "paint" else mat
            self.s.quads(self.P(prev, px), self.P(q, qx), N, self.T(prev), m, True)
            prev, px = q, qx
        return prev


def painter(skin):
    """前面の部品の塗り分け: 懐かしの新潟色は額縁と貫通扉がすべて黄色、種別表示は赤"""
    def f(yz):
        yz = np.asarray(yz, float)
        return skin.paint(np.stack([np.abs(yz[..., 0]), yz[..., 1]], -1))
    if skin.variant == "natsukashi":
        return lambda yz: np.full(len(np.asarray(yz)), "base", dtype=object)
    return f


def doorway(s, glass, skin, lite=False):
    """貫通扉、額縁、種別表示の箱"""
    paint = painter(skin)
    lines = sorted({round(z, 4) for _r, q in skin.zones for p, z in q if p < 1.0}) if skin.variant != "natsukashi" else ()
    n = 3 if lite else 7
    f, lf = S.FDOOR, S.FLEAF
    x0 = 10 - S.FACE
    xf = x0 + f["proud"]
    pl = Plate(s, paint, xf, skin.car, lines)
    hw, lw = f["half"], lf["half"]
    mk = lambda w, a, b, rb, rt: pl.split(resample(np.vstack([rrect(-w, w, a, b, rb, n)[:2 * n + 2], rrect(-w, w, a, b, rt, n)[2 * n + 2:]]), .3, True))
    outer = mk(hw, f["z0"], f["z1"], .055, .15)
    inner = mk(lw, lf["z0"], lf["z1"], .10, .075)
    if lite:
        pl.wall(outer, xf - .12, xf)
        pl.fill(outer, [inner])
    else:
        pl.fill(pl.edge(outer, xf, .012, depth=.13), [inner])
    xd = xf - .055                                          # 扉の面
    pl.wall(inner, xd, xf, out=False)
    w0, w1, z0, z1 = S.FDOOR_WIN
    win = resample(rrect(w0, w1, z0, z1, .075, n), .3, True)
    pl.fill(inner, [win], x=xd)
    g0, g1 = offset_loop(win, -.0), offset_loop(win, .026)
    if lite:
        pl.fill(win, [g1], "gasket", xd)
        pl.fill(g1, (), "glass_cab", xd)
    else:
        q = Plate(s, paint, xd + .006, skin.car)
        q.wall(g0, xd, xd + .006, "gasket")
        q.fill(g0, [g1], "gasket")
        q.wall(g1, xd - .02, xd + .006, "gasket", False)
        Plate(glass, paint, xd - .004, skin.car).fill(g1, (), "glass_cab")
        # 扉のまわりの黒い戸当たりゴム
        pl.fill(offset_loop(inner, .000), [offset_loop(inner, .007)], "gasket", xd + .002)
    # 渡り板（たたんで立ててある）
    a = [(-.300, 1.250), (.300, 1.250), (.300, 1.400), (.205, 1.535), (-.205, 1.535), (-.300, 1.400)]
    from lib.soup import round_corners
    a = round_corners(a, [.01, .01, .05, .05, .05, .05], 2 if lite else 4)
    v = Plate(s, paint, xf + .012, skin.car, lines)
    a = v.split(a)
    if lite:
        v.wall(a, xd, xf + .012)
        v.fill(a)
    else:
        v.fill(v.edge(a, xf + .012, .006, depth=.05))
        c1 = paint([(0, 1.3)])[0]
        for y in (-.215, .215):                             # ちょうつがい
            for d in (-.028, 0, .028):
                box(s, (xf + .020, y + d, 1.292), EYE, (.012, .006, .045), c1, .003)
            tube(s, [(xf + .024, y - .05, 1.272), (xf + .024, y + .05, 1.272)], .009, "steel", 8)
        box(s, (xf + .022, 0, 1.31), EYE, (.012, .018, .032), c1, .004)
        disc(s, (xf + .034, 0, 1.318), FX, .010, "steel", 8, .003)
        # 取手、手すり
        c2 = lambda z: paint([(0, z)])[0]
        tube(s, [(xd, -.352, 2.288), (xd + .035, -.352, 2.288), (xd + .042, -.340, 2.288), (xd + .042, -.25, 2.286)], .009, "steel", 8)
        box(s, (xd + .004, -.352, 2.292), EYE, (.004, .020, .042), "steel", .002)
        rail(s, [(xd, -.285, 2.416), (xd, .285, 2.416)], c2(2.416))
        rail(s, [(xd, -.135, 2.066), (xd, .135, 2.066)], c2(2.066), drop=.028)
        for y in (-.27, .27):                               # 額縁の上の幌受けのねじ
            disc(s, (xf, y, 3.205), FX, .013, "gap", 10, .002)
    # 種別表示の箱（屋根の丸みに張り出す）
    r = S.ROUTE
    xr = x0 + .015
    pr = Plate(s, (lambda yz: np.full(len(np.asarray(yz)), "red", dtype=object)) if skin.variant == "natsukashi" else paint if skin.variant != "niigata1" else (lambda yz: np.full(len(np.asarray(yz)), "blue", dtype=object)), xr, skin.car, lines if skin.variant == "niigata2" else ())
    hw = r["half"]
    o = rrect(-hw, hw, r["z0"], r["z1"], .055, n)
    o = np.vstack([[(-hw, r["z0"]), (hw, r["z0"])], o[2 * n + 2:]])
    o = resample(o, .3, True)
    face = pr.edge(o, xr, .014, depth=1.5) if not lite else (pr.wall(o, xr - 1.5, xr) or o)
    gw, z0, z1 = r["glass"]
    w = rrect(-gw, gw, z0, z1, .045, n)
    pr.fill(face, [w])
    wi = offset_loop(w, .018)
    gk = Plate(s, None, xr + .004, skin.car)
    gk.wall(w, xr, xr + .004, "gasket")
    gk.fill(w, [wi], "gasket")
    gk.wall(wi, xr - .012, xr + .004, "gasket", False)
    c = wi.mean(0)
    size = np.ptp(wi, axis=0)
    uv = np.stack([(wi[:, 0] - c[0]) / size[0] + .5, (wi[:, 1] - c[1]) / size[1] * .5 + .75], 1)   # 画像の上半分
    s.polygon(gk.P(wi, xr - .012), FX, uv, "dest_front")


def rail(s, pts, mat, drop=0.0, out=.040, r=.0085):
    """両端を曲げて留めた手すり（前面に付く）"""
    a, b = (np.asarray(p, float) for p in pts)
    u = unit(b - a)
    dz = np.array([0, 0, -drop])
    o = np.array([out, 0, 0])
    tube(s, [a, a + o * .75, a + o + u * .012, b + o - u * .012, b + o * .75, b] if not drop else
         [a + dz, a + dz + o * .8, a + o, b + o, b + dz + o * .8, b + dz], r, mat, 6)
    for p in (a, b):
        disc(s, p + dz, FX, .016, mat, 8, .004)


def lamps(s, glass, skin, lite=False):
    """前照灯（シールドビーム）、尾灯、タイフォン。y > 0 側。クモハが前を走る姿で、クハは尾灯がつく"""
    lead = skin.car == "Mc"
    col = lambda y, z: skin.paint([(y, z)])[0]
    seg = 14 if lite else 32
    for (y, z), kind in ((S.HEADLIGHT, "head"), (S.TAILLIGHT, "tail")):
        P, _n = surf(y, z)
        r, h = (.115, .115) if kind == "head" else (.083, .085)
        c = P - FX * .02
        m = col(y, z)
        ri = r - (.022 if kind == "head" else .020)
        lathe(s, c, FX, [(r + .010, 0), (r + .006, .03), (r, .04), (r, h - .010), (r - .004, h), (ri + .004, h), (ri, h - .006), (ri, h - .03)], m, seg)
        if kind == "head":
            lathe(s, c, FX, [(ri, h - .028), (ri * .80, h - .055), (ri * .45, h - .085), (0, h - .10)], "reflector" if lead else "reflector_off", seg, True)
            disc(s, c + FX * (h - .088), FX, .017, "lamp" if lead else "lamp_off", 10, .012, .006)
            if not lite:                                     # 前のガラス
                lathe(glass, c, FX, [(ri, h - .022), (ri * .75, h - .014), (ri * .4, h - .009), (0, h - .007)], "glass_lamp", seg)
            if not lite:
                for a in (0, 90, 180, 270):
                    q = c + FX * h + np.array([0, math.cos(math.radians(a + 20)), math.sin(math.radians(a + 20))]) * (r - .010)
                    disc(s, q, FX, .006, "bolt", 6, .002)
        else:
            lathe(s, c, FX, [(ri, h - .02), (ri * .8, h - .004), (ri * .4, h + .004), (0, h + .007)], "tail_lens" if lead else "tail_lit", seg)
        if not lite:                                        # 蓋のちょうつがいと留め金
            for a in ((1, -1) if kind == "head" else (1,)):
                box(s, c + [h - .045, a * (r + .010), 0], EYE, (.022, .012, .020), m, .004)
                tube(s, [c + [h - .03, a * (r + .018), -.03], c + [h - .03, a * (r + .018), .03]], .006, m, 6)
    # タイフォン: 丸いふた、縦の軸、上の箱
    y, z = S.HORN
    P, _n = surf(y, z)
    m = col(y, z)
    c = P - FX * .015
    lathe(s, c, FX, [(.104, 0), (.104, .038), (.100, .042), (.092, .042), (.090, .036)], m, seg)
    disc(s, c + FX * .036, FX, .092, m, seg)
    if lite:
        return
    for sg in (-1, 1):                                       # 左右の切り欠き
        box(s, c + [.0375, sg * .078, 0], EYE, (.003, .010, .024), "gap")
    tube(s, [c + [.048, 0, -.115], c + [.048, 0, .115]], .009, m, 8)
    for dz in (-.105, .02, .10):
        box(s, c + [.045, 0, dz], EYE, (.010, .014, .012), m, .003)
    box(s, P + [.026, .006, .142], EYE, (.040, .066, .034), m, .006)


def fittings(s, skin):
    """前面の手すり、足掛け、ワイパー、屋根の握り。y > 0 側"""
    col = lambda y, z: skin.paint([(y, z)])[0]
    a, b = surf(.525, 2.416)[0], surf(1.225, 2.416)[0]
    rail(s, [a, b], col(.8, 2.416))
    a, b = surf(.53, 1.705)[0], surf(.66, 1.705)[0]
    rail(s, [a, b], col(.6, 1.705), drop=.03, out=.05)
    # 足掛け（横長の踏み板）
    m = col(.8, 1.31)
    y0, y1, z = .53, 1.205, 1.310
    A = np.array([surf(y, z)[0] - FX * .01 for y in np.linspace(y0, y1, 8)])
    B = A + [.095, 0, 0]
    B[0] += [0, .012, 0]
    B[-1] -= [.03, .02, 0]
    up = np.array([0, 0, 1.0])
    s.quads(A, B, np.repeat(up[None], 8, 0), None, m)
    s.quads(A - up * .008, B - up * .008, np.repeat(-up[None], 8, 0), None, m)
    s.quads(B, B - up * .030, None, None, m)
    s.quads(B - up * .030, B - up * .030 - FX * .004, np.repeat(-up[None], 8, 0), None, m)
    for y in (.64, 1.08):                                    # 下の支え
        P = surf(y, z)[0]
        s.add([[P + [0, 0, -.008], P + [.075, 0, -.008], P + [0, 0, -.085]]], [0, 1, 0], None, m)
        s.add([[P + [0, .004, -.008], P + [.075, .004, -.008], P + [0, .004, -.085]]], [0, -1, 0], None, m)
    # ワイパー: 軸、平行リンクの腕、縦のブレード
    q = surf(.905, 2.500)[0] + FX * .012
    disc(s, q - FX * .02, FX, .024, "wiper", 12, .038, .004)
    disc(s, surf(.865, 2.497)[0], FX, .014, "wiper", 10, .030, .003)
    top = surf(.640, 2.815)[0] + FX * .040
    q1 = surf(.905, 2.500)[0] + FX * .034
    q2 = surf(.865, 2.497)[0] + FX * .030
    tube(s, [q1, q1 * .5 + top * .5 + FX * .010, top], [.009, .007, .005], "wiper", 6)
    tube(s, [q2, q2 * .5 + top * .5 + FX * .008 + [0, -.012, 0], top + [0, .028, -.004]], [.005, .005, .004], "wiper", 6)
    box(s, top + [.004, 0, 0], EYE, (.007, .020, .012), "wiper", .003)
    b0, b1 = surf(.632, 2.640)[0] + FX * .022, surf(.632, 3.010)[0] + FX * .022
    box(s, .5 * (b0 + b1), EYE, (.010, .004, .185), "gasket", .002)
    box(s, .5 * (b0 + b1) + FX * .011, EYE, (.004, .007, .165), "wiper", .002)
    # 屋根の丸みに付く握り
    (P0_, N0), (P1, N1) = surf(.62, 3.36), surf(.62, 3.45)
    tube(s, [P0_, P0_ + N0 * .035, P1 + N1 * .035, P1], .0075, col(.6, 3.45), 6)


def gangway_hood(s, xf):
    """黒い貫通幌（たたんだ状態）: 四角い布の蛇腹と、先端の鉄の枠、留め金、上の吊り金具"""
    w, z0, z1 = .468, 1.195, 3.235
    pl = Plate(s, None, xf, "Mc")
    base = lambda o, r: resample(rrect(-w - o, w + o, z0 - o, z1 + o, r, 6), .4, True)
    n = 6
    dx = .030
    for i in range(n):                                       # 布のひだ
        x = xf + dx * i
        a, b = base(.004, .10), base(.034, .12)
        for u, v, x0, x1 in ((a, b, x, x + dx * .42), (b, b, x + dx * .42, x + dx * .58), (b, a, x + dx * .58, x + dx)):
            A, B = pl.P(u, x0), pl.P(v, x1)
            t = unit(np.roll(A, -1, 0) - np.roll(A, 1, 0))
            N = unit(np.cross(t, B - A))
            c = A.mean(0)
            N *= np.sign(np.einsum("ij,ij->i", N, A - c))[:, None]
            s.quads(A, B, N, None, "hood", True)
        ia = base(-.045, .07)
        pl.wall(ia, x, x + dx, "hood", False)
    x = xf + dx * n
    o, i = base(.012, .11), base(-.052, .07)                 # 先端の枠
    q = Plate(s, None, x + .028, "Mc")
    f = q.edge(o, x + .028, .006, "hood_frame", .028)
    q.fill(f, [i], "hood_frame")
    q.wall(i, x, x + .028, "hood_frame", False)
    g = base(-.020, .09)
    q.fill(base(-.012, .095), [base(-.030, .08)], "gasket", x + .031)
    q.wall(base(-.012, .095), x + .026, x + .031, "gasket")
    del g
    for z in (1.42, 2.02, 2.62, 3.02):                       # 内側の留め金
        for sg in (-1, 1):
            box(s, (x + .020, sg * (w - .075), z), EYE, (.012, .028, .010), "steel", .003)
            tube(s, [(x + .032, sg * (w - .055), z - .035), (x + .034, sg * (w - .055), z + .035)], .007, "steel", 6)
    for sg in (-1, 1):                                       # 上の吊り金具
        y = sg * .235
        box(s, (xf + .02, y, z1 + .045), EYE, (.030, .012, .045), "hood_frame", .004)
        disc(s, (xf + .052, y, z1 + .085), FX, .036, "hood_frame", 16, .010)
        disc(s, (xf + .062, y, z1 + .085), FX, .013, "gap", 10, .002)
        tube(s, [(xf + .05, y, z1 + .06), (x + .01, y, z1 + .02)], .008, "hood_frame", 6)


def coupler(s, reach=0.0, dummy=False):
    """密着連結器: 四角い案内と丸い錠、胴。前を向き、面は x = 10 - reach"""
    x, z = 10 - reach, .880
    m = "coupler"
    o = rrect(-.205, .205, z - .185, z + .165, .030, 3)
    pl = Plate(s, None, x, "Mc")
    f = pl.edge(o, x, .008, m, .07)
    hole = rrect(-.115, .075, z - .085, z + .085, .014, 3)
    pl.fill(f, [hole], m)
    back = offset_loop(hole, .022)
    A, B = pl.P(hole, x), pl.P(back, x - .14)
    t = unit(np.roll(A, -1, 0) - np.roll(A, 1, 0))
    N = unit(np.cross(t, B - A))
    N *= np.sign(np.einsum("ij,ij->i", N, A.mean(0) - A))[:, None]
    s.quads(A, B, N, None, m, True)
    s.polygon(B, FX, None, "gap")
    # 突き出た頭（四角錐台）
    c0, c1 = rrect(.010, .160, z - .075, z + .075, .012, 3), rrect(.045, .125, z - .040, z + .040, .010, 3)
    A, B = pl.P(c0, x - .001), pl.P(c1, x + .125)
    N = unit(np.cross(unit(np.roll(A, -1, 0) - np.roll(A, 1, 0)), B - A))
    N *= np.sign(np.einsum("ij,ij->i", N, A - A.mean(0)))[:, None]
    s.quads(A, B, N, None, m, True)
    s.polygon(B, FX, None, "steel")
    for zz in (z + .125, z - .150):                          # 上下の空気管の口
        lathe(s, (x, 0, zz), FX, [(.032, 0), (.032, .008), (.018, .008), (.016, -.004)], "brass", 16)
        disc(s, (x - .003, 0, zz), FX, .017, "gap", 12)
    for y, zz in ((-.150, .115), (.150, .115), (-.150, -.140), (.150, -.140)):
        disc(s, (x, y, z + zz), FX, .016, "steel_dark", 6, .010)
    # 胴と緩衝器の受け
    lathe(s, (x - .07, 0, z), -FX, [(.13, 0), (.12, .05), (.085, .10), (.080, .60)], m, 20)
    box(s, (x - .74, 0, z), EYE, (.10, .24, .16), "under", .01)
    box(s, (x - .46, 0, z - .135), EYE, (.045, .30, .022), "under", .006)
    for y in (-.27, .27):
        box(s, (x - .46, y, z + .02), EYE, (.035, .016, .155), "under", .004)


def jumpers(s, hose, skin):
    """前面の床下: 電気連結器の栓受け。hose = 栓とホースをぶら下げる（クモハの助士側）"""
    x = 10 - S.FACE - .16
    box(s, (x - .10, 0, 1.12), EYE, (.02, .40, .10), "gap")
    ys = (-.98, -.76, -.54) if not hose else (-.92, -.62)
    for y in ys + ((.98, .76) if not hose else ()):          # 裾の下の栓受け
        box(s, (x, y, .930), EYE, (.055, .058, .050), "under", .010)
        lathe(s, (x + .04, y, .895), unit([.55, 0, -.83]), [(.052, 0), (.060, .02), (.060, .09), (.050, .10), (0, .105)], "under", 14)
        tube(s, [(x + .08, y - .055, .93), (x + .13, y - .055, .85), (x + .13, y + .055, .85), (x + .08, y + .055, .93)], .006, "steel_dark", 6)
        tube(s, [(x + .10, y, .80), (x + .105, y, .74)], .010, "steel_dark", 6)
    for y in (-.36, .36):                                    # 連結器のわきの受け
        box(s, (x - .02, y, .915), EYE, (.05, .070, .100), "under", .008)
        for k in range(5):
            box(s, (x + .032, y, .875 + .02 * k), EYE, (.003, .032, .006), "gap")
    if not hose:
        return
    m = skin.paint([(.8, 1.08)])[0]
    for y in (.42, .73, 1.06):
        P = surf(y, 1.10)[0]
        box(s, P + [.030, 0, .010], EYE, (.050, .052, .060), m, .010)
        c = P + np.array([.085, 0, -.030])
        ax = unit([.35, 0, -1.0])
        lathe(s, c - ax * .06, ax, [(.030, -.03), (.056, -.02), (.058, .06), (.046, .09), (.032, .10), (.028, .16)], "plug", 16)
        for sg in (-1, 1):
            tube(s, [c + [0, sg * .066, .06], c + [.03, sg * .070, -.03], c + [.02, sg * .050, -.11], c + [.02, 0, -.125]], .007, "steel", 6)
        a = c + ax * .10
        t = np.linspace(0, 1, 18)
        zz = a[2] - .56 * np.sin(np.pi * np.clip(t * 1.08, 0, 1)) ** .75 + (.99 - a[2]) * t ** 3
        dy = .02 + .17 * (t * t * (3 - 2 * t))
        pts = np.stack([a[0] + .03 * np.sin(np.pi * t) - .15 * t, y + dy - .02, zz], 1)
        tube(s, pts, .023, "hose", 10)
        for k in (0, -1):
            e = pts[k]
            lathe(s, e, unit(pts[1] - pts[0]) if k == 0 else unit(pts[-1] - pts[-2]), [(.029, -.03), (.031, 0), (.029, .06), (.024, .065)], "brass" if k == 0 else "steel_dark", 12)


def skirt(s):
    """スカート（板）と、その下の排雪器"""
    x = 10 - S.FACE - .10
    m = "skirt_front"
    # 正面の板: 中央が低く、両端で車体まで立ち上がる
    o = [(-1.24, 1.03), (-1.24, .46), (-1.13, .345), (1.13, .345), (1.24, .46), (1.24, 1.03), (1.10, 1.03), (1.02, .655), (-1.02, .655), (-1.10, 1.03)]
    from lib.soup import round_corners
    o = round_corners(o, [.005, .06, .10, .10, .06, .005, .005, .05, .05, .005], 4)
    pl = Plate(s, None, x, "Mc")
    bend = lambda P: P - np.stack([.10 * np.clip(np.abs(P[..., 1]) - .55, 0, 9) ** 1.3 * 2.0, 0 * P[..., 1], 0 * P[..., 2]], -1)
    t = Soup()
    q = Plate(t, None, x, "Mc")
    qf = Patch(np.linspace(-1.24, 1.24, 25), np.linspace(.345, 1.03, 8), .01).line(resample(o, .1, True), True)
    uv, tri = qf.triangulate()
    c = uv[tri].mean(1)
    k = inside(o, c)
    P = bend(q.P(uv[tri][k]))
    s.add(P, FX, None, m)
    s.add(P - [.010, 0, 0], -FX, None, m)
    lp = resample(o, .1, True)
    A = bend(q.P(lp))
    tt = unit(np.roll(A, -1, 0) - np.roll(A, 1, 0))
    N = np.cross(tt, FX) * (1 if np.sum(lp[:, 0] * np.roll(lp[:, 1], -1) - np.roll(lp[:, 0], -1) * lp[:, 1]) > 0 else -1)
    s.quads(A, A - [.010, 0, 0], N, None, m, True)
    for y in (-1.16, 1.16):                                  # 後ろへ回り込む側板
        box(s, (x - .30, y * 1.055, .70), EYE, (.22, .006, .33), m, .004)
        for z in (.86, .62):
            disc(s, bend(np.array([x, y, z])), FX, .012, "bolt", 6, .006)
    for y in (-.80, -.35, .35, .80):
        for z in (.40, .60):
            disc(s, bend(np.array([x, y, z])), FX, .010, "bolt", 6, .005)
    # 排雪器: 中央がとがり、左右へ雪を分ける
    prof = [(.340, .00), (.24, .045), (.16, .10), (.115, .17)]
    ys = np.linspace(0, 1.06, 9)
    for sg in (-1, 1):
        rows = []
        for z, fwd in prof:
            rows.append([(x - .12 + fwd - .34 * y ** 1.15, sg * y, z + .02 * (y > 1.0)) for y in ys])
        rows = np.array(rows)
        for a, b in zip(rows[:-1], rows[1:]):
            n = unit(np.cross(np.gradient(a, axis=0), b - a))
            n *= np.sign(n[:, :1])
            s.quads(a, b, n, None, "plow")
            s.quads(a - [.012, 0, 0], b - [.012, 0, 0], -n, None, "plow")
        s.quads(rows[-1], rows[-1] - [.012, 0, 0], np.repeat([[0, 0, -1.0]], len(ys), 0), None, "plow")
        s.quads(rows[0], rows[0] - [.012, 0, 0], np.repeat([[0, 0, 1.0]], len(ys), 0), None, "plow")
        for y in (.35, .85):
            box(s, (x - .36, sg * y, .47), EYE, (.03, .02, .25), "under", .004)
    box(s, (x - .38, 0, .70), EYE, (.05, 1.15, .035), "under", .006)



def build(skin, variant, car, lite=False):
    """前面の部品 (不透明の Soup, ガラスの Soup)。skin は左側の外板"""
    s, g = Soup(), Soup()
    doorway(s, g, skin, lite)
    h, hg = Soup(), Soup()
    lamps(h, hg, skin, lite)
    if not lite:
        fittings(h, skin)
    s.merge(h).merge(h.mirrored())
    g.merge(hg).merge(hg.mirrored())
    hood = S.VARIANTS[variant]["hood"] and car == "Mc"
    if hood:
        gangway_hood(s, 10 - S.FACE + S.FDOOR["proud"] - .004)
    coupler(s)
    jumpers(s, hood, skin)
    skirt(s)
    return s, g
