"""外装の部品: 灯具、ワイパー、排障器、屋根の黒い長方形、握り棒、水切り、台車まわりの覆い、車端の部品と全周幌、マーク。

位置はすべて車体の曲面 (surf.Shell) と spec.py の寸法から決まる。1 両分は fittings、どの車端にも付く部品は end_gear、
文字とマークは decals が作る。
"""
import math

import numpy as np
from scipy.interpolate import PchipInterpolator

import body
import spec as S
import textures as T
from lib import bl
from lib.shapes import EYE, UP, box, disc, grid, lathe, tube
from lib.soup import Soup, resample, round_corners, rrect, unit


def X(d):
    return S.X_TIP - d


def frame(sh, pt):
    """曲面の点とその法線、前後方向、上方向"""
    p, n = sh.pos(pt)[0], sh.nor(pt)[0]
    t = unit(np.array([1.0, 0, 0]) - n * n[0])
    u = np.cross(n, t)
    return p, n, t, u if u[2] > 0 else -u


def bolts(sh, soup, pts, r=.008, mat="bolt", h=.003, seg=8):
    for p, n in zip(sh.pos(pts), sh.nor(pts)):
        disc(soup, p, n, r, mat, seg, h, .0012)


# ---- 先頭部 -----------------------------------------------------------------------
def lamps(b, soup):
    """運転席の上の灯室: ガラスの奥の灰色の板に、角の丸い前照灯 4 灯（片側 2 灯）と、外側に赤い LED の柱が並ぶ尾灯"""
    sh = b.sh
    at = lambda y, z, o=0.0: sh.pos(sh.front(np.stack(np.broadcast_arrays(np.maximum(y, 1e-5), z), -1).reshape(-1, 2)), o - S.LAMP_BACK)
    # 板と周りの壁。ガラスの輪郭より少し外まで広げ、柱の裏に隠す
    q = b.loops["glass_lamp"]
    w = sh.shift(q, -.012, False)
    if sh.pos(w)[:, 1].max() < sh.pos(q)[:, 1].max():
        w = sh.shift(q, .012, False)
    w[0, 1] = w[-1, 1] = 0.0
    P = sh.pos(w)
    a, c = P[:, 1:], int(np.argmax(P[:, 1]))
    ys = np.linspace(0, a[c, 0] - .001, 25)
    ends = [np.interp(ys, *e[np.argsort(e[:, 0])].T) for e in (a[:c + 1], a[c:])]
    lo, up_ = np.minimum(*ends), np.maximum(*ends)
    G = np.array([at(np.full(9, y), np.linspace(l, u, 9)) for y, l, u in zip(ys, lo, up_)])
    n = unit(sh.nor(sh.front([(.2, S.LAMP_Z)]))[0])
    grid(soup, G, "lamp_house", n)
    A, B = sh.pos(w, -.006), sh.pos(w, -S.LAMP_BACK - .001)
    soup.quads(A, B, unit((P.mean(0) * [1, 0, 1] - P) * [0, 1, 1]), None, "lamp_house")

    def plate(y, z, w, t, r, o, mat, cone=0.0):
        """板から o だけ浮いた角丸の面"""
        k = rrect(-w / 2, w / 2, -t / 2, t / 2, r, 6)
        g = lambda f, e: at(y + k[:, 0] * f, z + k[:, 1] * f, e)
        R = [g(1, .0), g(1, o), g(.93, o + .004)]
        for i, (a, b_) in enumerate(zip(R[:-1], R[1:])):
            rad = unit(a - a.mean(0))
            soup.quads(a, b_, rad if i == 0 else unit(rad + n), None, "lamp_bezel", True)
        soup.polygon(R[-1], n, None, mat)
    for y, w in S.LAMPS:
        plate(y, S.LAMP_Z, w - .012, S.LAMP_H - .006, .030, .016, "lens")
    # 尾灯: 縦 3 列。外の 1 列は 1 段低い
    e = S.TAIL_Y
    for i in range(3):
        top = S.TAIL_Z[1] if i < 2 else S.TAIL_Z[2]
        m = 8 if i < 2 else 6
        g = np.linspace(S.TAIL_Z[0] + .012, top, m + 1)
        for a, c in zip(g[:-1], g[1:]):
            plate(.5 * (e[i] + e[i + 1]), .5 * (a + c), e[i + 1] - e[i] - .005, c - a - .004, .004, .010, "tail")


def wiper(sh, soup):
    """1 本だけのワイパー（運転席側 = 左）。台座の黒い板から太い腕が外へ倒れ、ブレードは窓の外寄りに縦に止まる [P04・P07]"""
    w = S.WIPER

    def on(d, y, h=0.0):
        q = sh.top([(d, y)])
        return sh.pos(q)[0] + sh.nor(q)[0] * h, sh.nor(q)[0]
    pd, py = w["pivot"]
    p, n = on(pd, py)
    t = unit(on(pd - .05, py)[0] - on(pd + .05, py)[0])
    s = np.cross(n, t)
    c = on(pd, .5 * sum(w["plate"]))[0]
    box(soup, c + n * .003, [t, s, n], (.021, .5 * (w["plate"][1] - w["plate"][0]), .004), "black_plastic", .003)
    for a in (-.072, .072):
        disc(soup, c + s * a + n * .007, n, .008, "bolt", 8, .003)
    lathe(soup, p, n, [(.034, .004), (.033, .030), (.026, .042), (.024, .066), (.014, .074), (0, .075)], "black_plastic", 20)
    # 洗浄液のホース
    k = np.linspace(0, 1, 14)
    loop = [p + s * (.030 + .050 * math.sin(math.pi * a)) + t * (.045 - .085 * a) + n * (.030 + .018 * math.sin(math.pi * a)) for a in k]
    tube(soup, loop, .0045, "black_plastic", 6)
    # 腕: 根元が太く、継ぎ手へ向けて細くなる
    jd, jy = w["joint"]
    way = np.array([on(pd + (jd - pd) * a, py + (jy - py) * a, .056 - .018 * a + .010 * math.sin(math.pi * a))[0] for a in np.linspace(0, 1, 13)])
    e = unit(np.gradient(way, axis=0))
    nn = np.array([on(pd + (jd - pd) * a, py + (jy - py) * a)[1] for a in np.linspace(0, 1, 13)])
    sd = unit(np.cross(nn, e))
    wd = np.interp(np.linspace(0, 1, 13), [0, .12, .55, .6, 1], [.022, .024, .019, .013, .010])[:, None]
    th = np.interp(np.linspace(0, 1, 13), [0, .55, .6, 1], [.013, .011, .007, .006])[:, None]
    A, B, C, D = way - sd * wd - nn * th, way - sd * wd * .7 + nn * th, way + sd * wd * .7 + nn * th, way + sd * wd - nn * th
    for u, v, m in ((A, B, -sd + nn * .3), (B, C, nn), (C, D, sd + nn * .3), (D, A, -nn)):
        soup.quads(u, v, unit(m), None, "black_plastic")
    # ブレード
    (d1, y1), (d0, y0) = w["tip"], w["heel"]
    g = np.linspace(0, 1, 30)
    pn = [on(d0 + (d1 - d0) * a, y0 + (y1 - y0) * a + .008 * math.sin(math.pi * a)) for a in g]
    P, N = np.array([a for a, _ in pn]), np.array([b_ for _, b_ in pn])
    tube(soup, P + N * (.018 + .010 * np.sin(np.pi * g))[:, None], .0075, "black_plastic", 6)
    e = unit(np.gradient(P, axis=0))
    sd = np.cross(N, e)
    for a in (1, -1):
        soup.quads(P + N * .018 + sd * .004 * a, P + N * .002 + sd * .0015 * a, sd * a, None, "rubber")
    for a in (3, 10, 19, 26):
        box(soup, P[a] + N[a] * .021, [e[a], sd[a], N[a]], (.030, .009, .008), "black_plastic", .003)
    m = int(np.argmin(np.linalg.norm(P - way[-1], axis=1)))
    box(soup, .5 * (P[m] + N[m] * .030 + way[-1]), [e[m], sd[m], N[m]], (.050, .016, .013), "black_plastic", .005)


def plow(b, soup):
    """排障器: カバーの下縁のすぐ内側から、中央の角を先頭に V 字に開く、内へ凹んだ板。左右にボルト 4 本の板が付き、
    その下に鋼の板がレール面近くまで下がる [P03・P04・P06、写真 201]"""
    sh = b.sh
    m = 40
    top, low = (body.spline(p, .04) for p in (S.PLOW_TOP, S.PLOW_LOW))
    g = np.linspace(0, 1, m + 1)
    f = lambda p: np.stack([np.interp(g, np.linspace(0, 1, len(p)), p[:, i]) for i in range(3)], 1)
    top, low = f(top), f(low)
    for p in (top, low):                                                                      # 後ろの端はスカートの内側に納める
        k = p[:, 0] > 1.59
        y = sh.pos(sh.side(np.stack([p[k, 0], np.maximum(p[k, 2], np.interp(p[k, 0], *np.array(S.FOOT).T) + .01)], 1)))[:, 1]
        p[k, 1] = np.minimum(p[k, 1], y - .010)
    # 上端は口の縁から始まり、いったん後ろへ凹んで、下端で前へ張り出す（上下に滑らかな 1 枚の面）
    lip = b.loops["mouth"]
    lip = lip[lip[:, 0] < 2.09]
    L = sh.pos(lip, -.012)
    L = np.stack([np.interp(g, np.linspace(0, 1, len(L)), v) for v in (S.X_TIP - L[:, 0], L[:, 1], L[:, 2])], 1)
    L[0, 1] = 0.0
    ctl = np.stack([np.maximum(top[:, 0], low[:, 0]) + .050, .5 * (top[:, 1] + low[:, 1]) - .010, .42 * top[:, 2] + .58 * low[:, 2]], 1)
    ctl[0, 1] = 0.0
    B = lambda v: top * (1 - v) ** 2 + ctl * 2 * v * (1 - v) + low * v ** 2                   # 板の凹み
    Q = PchipInterpolator([0, .34, .56, .78, 1], np.stack([L, B(.18), B(.45), B(.72), low]))(np.linspace(0, 1, 21))          # (上下, 左右)
    P = np.stack([X(Q[..., 0]), Q[..., 1], Q[..., 2]], -1).transpose(1, 0, 2)
    N = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)))
    N *= np.sign(N[..., :1].mean())
    i, j = [a.ravel() for a in np.mgrid[0:P.shape[0] - 1, 0:P.shape[1] - 1]]
    for off, s, mat in ((0.0, 1, "blue_dull"), (.014, -1, "under_dark")):
        R = P - N * off
        for tri in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
            soup.add(np.stack([R[i + u, j + w] for u, w in tri], 1), s * np.stack([N[i + u, j + w] for u, w in tri], 1), np.zeros((len(i), 3, 2)) + [.5 / 25.8, .5], mat)
    R = P - N * .014
    soup.quads(P[:, -1], R[:, -1], -UP, None, "blue_dull")
    # 中央の合わせ目
    tube(soup, P[0] * [1, 0, 1] + [.001, 0, 0], .0035, "gap", 6)
    # ボルト板と、その下の鋼の板。板の面を (|y|, z) で引く
    yy, zz = P[..., 1].ravel(), P[..., 2].ravel()

    def on(y, z, off=0.0):
        a = int(np.argmin(np.abs(yy - y) + np.abs(zz - z)))
        a, c = divmod(a, P.shape[1])
        a, c = min(max(a, 1), P.shape[0] - 2), min(max(c, 1), P.shape[1] - 2)
        p, n = P[a, c], N[a, c]
        return p + np.array([-(n[1] * (y - p[1]) + n[2] * (z - p[2])) / n[0], y - p[1], z - p[2]]) + n * off, n
    (ya, za), (yb, zb), (yc, zc), (yd, zd) = S.PLOW_PLATE
    zl = .206
    q = np.linspace(0, 1, 9)
    for o0, o1, z0, z1, mat in ((.0, .007, zl, za, "blue_dull"),):
        F = np.array([[on(ya + (yb - ya) * u, z0 + (z1 - z0) * w, o1)[0] for w in q] for u in q])
        grid(soup, F, mat, N[m // 2, 6])
        Bk = np.array([[on(ya + (yb - ya) * u, z0 + (z1 - z0) * w, o0 - .001)[0] for w in q] for u in q])
        for a, c, d in ((F[0], Bk[0], [0, -1, 0]), (F[-1], Bk[-1], [0, 1, 0]), (F[:, 0], Bk[:, 0], -UP), (F[:, -1], Bk[:, -1], UP)):
            soup.quads(a, c, d, None, "blue_dull")
    for u in (.14, .38, .62, .86):
        p, n = on(ya + (yb - ya) * u, S.PLOW_BOLT_Z, .007)
        disc(soup, p, n, .024, "blue_dull", 16, .008, .007)
        disc(soup, p, n, .013, "bolt", 6, .019)
    A = np.array([on(ya + .075 + (yd - yc) * u, zl + .012, -.012)[0] for u in q])
    n = unit(np.cross(A[-1] - A[0], UP))
    n *= np.sign(n[0])
    B = A.copy()
    B[:, 2] = zc
    for o, s in ((0, 1), (-.022, -1)):
        soup.quads(A + n * o, B + n * o, n * s, None, "steel_dark")
    soup.quads(B, B - n * .022, -UP, None, "steel_dark")
    for k, s in ((0, -1), (-1, 1)):
        soup.quads(np.array([A[k], B[k]]), np.array([A[k], B[k]]) - n * .022, [0, s, 0], None, "steel_dark")
    # 板とスカートの内側をふさぐ暗い面（下からのぞいたとき、車内が見えないように）
    d = np.concatenate([S.X_TIP - P[::3, 9, 0], np.linspace(2.16, 2.73, 6)])
    y = np.interp(d, S.X_TIP - P[:, 9, 0], P[:, 9, 1]) - .01
    z = np.interp(d, S.X_TIP - P[:, 9, 0], P[:, 9, 2])
    k = d > 1.84
    z[k] = np.maximum(z[k], .34)
    y[k] = np.minimum(y[k], sh.pos(sh.side(np.stack([d[k], z[k]], 1)))[:, 1] - .04)
    k = d > 2.09
    y[k] = sh.pos(sh.side(np.stack([d[k], z[k]], 1)))[:, 1] - .04
    E = np.stack([X(d), y, z], 1)
    soup.quads(E * [1, 0, 1], E, -UP, None, "under_dark")


# ---- 屋根 -----------------------------------------------------------------------
def roof_pad(sh, soup):
    """運転台のふくらみの後ろ、客室の屋根の始まりにある黒い長方形。屋根の面に沿わせ、縁を少しだけ立てる"""
    d0, d1, y0, y1 = S.ROOF_PAD
    D, Y = np.meshgrid(np.linspace(d0, d1, 34), np.linspace(y0, y1, 12), indexing="ij")
    q = sh.top(np.stack([D.ravel(), Y.ravel()], 1))
    P, N = (sh.pos(q) + sh.nor(q) * .003).reshape(*D.shape, 3), sh.nor(q).reshape(*D.shape, 3)
    for a in range(len(P) - 1):
        for tri in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
            g = [(a + i, slice(j, D.shape[1] - 1 + j)) for i, j in tri]
            soup.add(np.stack([P[k] for k in g], 1), np.stack([N[k] for k in g], 1), None, "roof_pad")
    for e, o in ((P[0], [1, 0, 0]), (P[-1], [-1, 0, 0]), (P[:, 0], [0, -1, 0]), (P[:, -1], [0, 1, 0])):
        soup.quads(e - [0, 0, .006], e, o, None, "roof_pad")


# ---- 側面 -----------------------------------------------------------------------
def strip(sh, soup, line, h, out, mat):
    """側面の線 (d, z) に沿った細長い張り出し（水切り）"""
    p = np.asarray(line, float)
    a, b = sh.side(p - [0, h / 2]), sh.side(p + [0, h / 2])
    n = sh.nor(a)
    A, B = sh.pos(a), sh.pos(b)
    soup.quads(A + n * out, B + n * out * .8, n, None, mat)
    soup.quads(B, B + n * out * .8, UP, None, mat)
    soup.quads(A, A + n * out, -UP, None, mat)
    for k, s in ((0, 1), (-1, -1)):
        soup.quads(np.array([A[k], B[k]]), np.array([A[k] + n[k] * out, B[k] + n[k] * out * .8]), [s, 0, 0], None, mat)


def bump(sh, soup, box_, r, prof, mat):
    """外板から盛り上がる角の丸い覆い。prof = [(内側への寄り, 高さ)]"""
    x0, x1, z0, z1 = box_
    o = sh.side(resample(rrect(x0, x1, z0, z1, r, 6), .10, True))
    rows = []
    for w, h in prof:
        q = sh.shift(o, w) if w else o
        rows.append(sh.pos(q) + sh.nor(q) * h)
    c = np.mean(rows[0], 0)
    nb = sh.nor(o)
    for i, (a, b) in enumerate(zip(rows[:-1], rows[1:])):
        e = unit(a - c - nb * np.sum((a - c) * nb, 1)[:, None])
        dw, dh = prof[i + 1][0] - prof[i][0], prof[i + 1][1] - prof[i][1]
        soup.quads(a, b, unit(e * dh + nb * dw), None, mat, True)
    soup.polygon(rows[-1], nb.mean(0), None, mat)


def side(sh, soup, b):
    st = S.STYLE
    drips = [(q["box"][0] - q["frame"] - .042, q["box"][1] + q["frame"] + .023, S.DRIP_Z + q["frame"]) for q in st["doors"]] + ([S.CREW_DRIP] if S.HEAD else [])
    for d0, d1, z in drips:                                                                   # 水切り: 両端の丸い細い棒
        g = np.linspace(d0, d1, 7)
        q = sh.side(np.stack([g, g * 0 + z], 1))
        strip(sh, soup, np.stack([g, g * 0 + z], 1), .012, .013, "drip")
        bolts(sh, soup, q[[0, -1]], .006, "drip", .009)
    for q in st["doors"]:                                                                     # 敷居
        x0, x1, z0 = q["box"][:3]
        strip(sh, soup, [(x0 + .062, z0 - .010 - q["frame"]), (x1 - .062, z0 - .010 - q["frame"])], .012, .004, "alu")
    if S.HEAD:                                                                                # 乗務員扉の握り棒: 逃げの中に立つ
        _, _, z0, z1 = S.CREW_SLOT
        for d in S.CREW_RAIL_D:
            z = np.linspace(z0 + .012, z1 - .012, 12)
            q = sh.side(np.stack([z * 0 + d, z], 1))
            tube(soup, sh.pos(q, -.014), .0115, "alu", 12)
            for a in (0, 5, -1):
                p, n = sh.pos(q[[a]], -.014)[0], sh.nor(q[[a]])[0]
                tube(soup, [p, p - n * .026], .007, "alu", 8)
    # 車側灯
    p, n, _, _ = frame(sh, sh.side([(st["lamp"]["S" if b.S["sea"] else "M"], S.SIDE_LAMP_Z)]))
    lathe(soup, p, n, [(.034, 0), (.034, .006), (.028, .010)], "gasket", 20)
    lathe(soup, p, n, [(.027, .008), (.025, .016), (.016, .023), (0, .026)], "side_lamp", 20)
    # 点検ふた: 上下の庇と、四隅のボルト
    z0, z1 = S.COVER_Z
    for x0, x1 in st["covers"]:
        strip(sh, soup, [(x0 - .012, z1 + .010), (x1 + .012, z1 + .010)], .006, .010, "blue")
        bolts(sh, soup, sh.side([(a, c) for a in (x0 + .045, x1 - .045) for c in (z0 + .040, z1 - .040)]), .011, h=.004)
    # 車体とスカートのすき間の中の取り付けボルト
    for x0, x1, z0, z1 in b.gaps():
        q = sh.side([(d, .5 * (z0 + z1)) for d in np.arange(x0 + .15, x1 - .05, .52)])
        for p, n in zip(sh.pos(q, -.032), sh.nor(q)):
            disc(soup, p, n, .011, "bolt", 8, .014, .002)
    # スカートの継ぎ目の両脇と、下端の縁のボルト
    arch = lambda d: any(a[0][0] - .05 < d < a[-1][0] + .05 for a in b.S["arches"])
    lou = lambda d: any(a - .10 < d < c + .10 for a, c in b.S["louvers"])
    for a in b.S["seams"] + b.S["steps"]:
        for e in (-.055, .055):
            if not arch(a + e) and not lou(a + e):
                bolts(sh, soup, sh.side([(a + e, z) for z in (.690, .300)]), .009, h=.003)
    zf = .5 * sum(S.FLANGE_Z)
    q = [d for d in np.arange(6.45 if S.HEAD else S.D0 + .15, S.D_END - .1, .30) if not arch(d)]
    bolts(sh, soup, sh.near([(d, 1.60, zf + .035) for d in q]), .009, h=.003)
    for x0, x1, z, rear in b.S["lids"]:                                                       # 車端のふたの下の、暗い角穴
        c = .5 * (x0 + x1) + .06 * (1 if rear else -1)
        q = sh.side(rrect(c - .05, c + .05, .29, .34, .006, 2))
        soup.polygon(sh.pos(q, .0012), sh.nor(q).mean(0), None, "under_dark")


# ---- 台車の空間 -------------------------------------------------------------------
def wells(sh, soup, b):
    zc = 1.09
    for d0, d1, c in b.wells:
        P = sh.pos(c, -.03)
        Q = P.copy()
        Q[:, 2] = zc
        soup.quads(P, Q, [0, -1, 0], None, "under_dark")
        A = Q.copy()
        A[:, 1] = 0
        soup.quads(Q, A, [0, 0, -1], None, "under_dark")
        for d, s in ((d0, -1), (d1, 1)):
            # 端の壁。外板に近い縁は斜めに逃がす（外板のすぐ裏に、真横を向く薄い縁を残さない）
            z = np.linspace(.26, zc, 10)
            e = sh.pos(sh.side(np.stack([z * 0 + d, z], 1)), -.18)
            o = sh.pos(sh.side(np.stack([z * 0 + d + s * .15, z], 1)), -.03)
            soup.polygon(np.vstack([[(X(d), 0, .22), (X(d), 1.2, .22)], e, [(X(d), 0, zc)]]), [s, 0, 0], None, "under_dark")
            soup.quads(e, o, [s, -1, 0], None, "under_dark")
            soup.polygon(np.array([e[-1], o[-1], [X(d), o[-1, 1], zc]]), [0, 0, -1], None, "under_dark")


# ---- 連結面 ----------------------------------------------------------------------
# 連結面までは 0.25 m [写真 060]。どの車端も同じ形にして、メッシュを共有する
GANG = (.40, 1.300, 3.200)                                 # 貫通口の半幅、下端、上端 [推]
HOOD_T = .055                                              # 全周幌の厚み [推]
HOOD_Z = (.985, 3.300)                                     # 側面の板の下端・上端 [写真 100]


def outline(sh, off, z0, d=None, n=160):
    """後端の半断面（屋根の中心から高さ z0 まで）。off だけ内側"""
    q = np.stack([np.full(n, d or S.D_END), np.linspace(0, 1, n)], 1)
    P, N = sh.pos(q), sh.nor(q)
    k = np.where(P[:, 2] >= z0)[0][-1]
    f = (P[k, 2] - z0) / (P[k, 2] - P[k + 1, 2])
    P = np.vstack([P[:k + 1], P[k] + (P[k + 1] - P[k]) * f])
    N = np.vstack([N[:k + 1], N[k]])
    N[-1] = [0, 1, 0]
    P = P - N * off
    P[0, 1] = 0
    return P[:, 1:], N


def hood(sh, soup, stripe):
    """全周幌。側面は車体と同じ 3 色に塗った板で、合わせ目へ向かって内へ巻き込む。肩から上は白い縁と黒いゴム。
    この車が持つ半分（連結面まで）を作る [写真 100]"""
    z0, z1 = HOOD_Z
    xe, xf = X(S.D_END), X(S.LENGTH)
    zt, zb = (float(body.band_z(np.array([S.D_END]), i)[0]) for i in (False, True))
    o, N = outline(sh, 0, z0, n=500)
    k = o[:, 1] <= z1
    z = np.unique(np.concatenate([np.linspace(z0, z1, 26), [zt, zb]]))
    y = np.interp(z, o[k][::-1, 1], o[k][::-1, 0])
    ny, nz = (np.interp(z, o[k][::-1, 1], N[k][::-1, i]) for i in (1, 2))
    n2 = unit(np.stack([ny, nz], 1))
    # 断面: 車体の縁の押さえ → 板 → 連結面で内へ巻き込む (x, 外板からの深さ)
    prof = [(xe, .000), (xe - .038, .000), (xe - .039, .010), (xe - .075, .010), (xe - .150, .014), (xe - .190, .022), (xe - .216, .040), (xe - .230, .068), (xf + .012, .110), (xf + .012, .170)]
    F = np.array([np.c_[np.full(len(z), a), np.stack([y, z], 1) - n2 * w] for a, w in prof])
    M = np.where(z[:-1] >= zt - 1e-6, "hood_white", np.where(z[:-1] >= zb - 1e-6, "hood_" + stripe, "hood_blue"))
    dx = np.diff(np.array(prof), axis=0)
    for i in range(len(prof) - 1):
        nn = unit(np.c_[np.full(len(z), dx[i, 1]), -n2 * dx[i, 0]])                           # 外と後ろを向く
        nn[:, 0] = -np.abs(nn[:, 0])
        a, b_ = np.arange(len(z) - 1), np.arange(1, len(z))
        for q in ((F[i][a], F[i][b_], F[i + 1][b_]), (F[i][a], F[i + 1][b_], F[i + 1][a])):
            soup.add(np.stack(q, 1), np.stack([nn[a], nn[b_], nn[b_]], 1), None, M)
    soup.quads(F[:-1, -1], F[1:, -1], UP, None, "hood_white")
    soup.quads(F[:-1, 0], F[1:, 0], -UP, None, "hood_blue")
    q = sh.side(np.stack([np.full(12, S.D_END - .001), np.linspace(z0 + .08, z1 - .06, 12)], 1))
    for p, n in zip(sh.pos(q), sh.nor(q)):
        disc(soup, p + [-.020, 0, 0], n * [0, 1, 1], .007, "bolt", 8, .003)
    # 肩から上: 白い縁、その内側の黒いゴム
    k = o[:, 1] >= z1 - .01
    P, n2 = o[k][::4], unit(N[k][::4, 1:])
    R = [np.c_[np.full(len(P), a), P - n2 * w] for a, w in ((xe, .0), (xe - .070, .0), (xe - .070, .055), (xe - .160, .070), (xf, .062))]
    for i, (m, nn) in enumerate((("hood_white", 0), ("hood_white", 1), ("rubber", 0), ("rubber", 0))):
        soup.quads(R[i], R[i + 1], [-1, 0, 0] if nn else np.c_[np.zeros(len(P)), n2], None, m)
    soup.quads(R[-1], np.c_[np.full(len(P), xf), P - n2 * .16], [-1, 0, 0], None, "rubber")
    # 内側
    r = [np.c_[np.full(len(o[::10]), a), o[::10] - unit(N[::10, 1:]) * .18] for a in (xe, xf + .012)]
    soup.quads(r[0], r[1], np.c_[np.zeros(len(r[0])), -unit(N[::10, 1:])], None, "hood_in")


def end(sh, soup, full):
    """妻面: 白い妻板、貫通口と内幌、床下の機器"""
    xe, z0 = X(S.D_END), HOOD_Z[0]
    hw, g0, g1 = GANG
    o, _ = outline(sh, .0, z0)
    path = np.vstack([o, [(0, z0), (0, g0), (hw, g0), (hw, g1), (0, g1)]])
    soup.polygon(np.c_[np.full(len(path), xe + .002), path], [-1, 0, 0], None, "end_white")
    ax = EYE

    def loop(off, r, x):
        q = rrect(-hw - off, hw + off, g0 - off, g1 + off, r, 8)
        return np.c_[np.full(len(q), x), q]
    # 内幌（ゴムの蛇腹）と扉
    prof = [(.15, .12, .0)] + [(.15 - .022 * (i % 2), .12, .0245 * i) for i in range(1, 10)] + [(.13, .10, .244), (.05, .05, .244), (.05, .05, .0)]
    L = [loop(a, r, xe - h) for a, r, h in prof]
    c = np.array([0, 0, .5 * (g0 + g1)])
    for i, (p, q) in enumerate(zip(L[:-1], L[1:])):
        out = unit((p - c) * [0, 1, 1])
        dx, dw = prof[i + 1][2] - prof[i][2], prof[i + 1][0] - prof[i][0]
        n = out * dx + np.array([1.0, 0, 0]) * dw if abs(dx) + abs(dw) > 0 else out
        full.quads(p, q, unit(n) if dx >= 0 else -out, None, "rubber" if i < 10 else "hood_frame", True)
    a, b = L[-1], loop(0, .02, xe + .02)
    full.quads(a, b, [-1, 0, 0], None, "hood_frame", True)
    full.quads(b, b + [.30, 0, 0], unit((c - b) * [0, 1, 1]), None, "end_white", True)
    full.polygon(np.array([(xe + .32, -hw, g0), (xe + .32, hw, g0), (xe + .32, hw, g1), (xe + .32, -hw, g1)]), [-1, 0, 0], None, "end_white")
    box(full, (xe + .312, .02, 2.42), ax, (.004, .13, .46), "gasket")
    box(full, (xe + .05, 0, g0 + .004), ax, (.27, hw, .004), "alu")
    # 妻板の配管と足掛け、車体間ダンパの受け
    for y in (1.18, 1.26):
        tube(soup, [(xe - .035, y, z0 + .02), (xe - .035, y, 2.2), (xe - .035, y, 3.02)], .014, "end_white", 8)
    for z in (1.3, 1.9, 2.5, 3.0):
        box(soup, (xe - .02, 1.22, z), ax, (.022, .075, .018), "bolt", .003)
    box(soup, (xe - .055, .78, 2.95), ax, (.055, .10, .07), "steel_dark", .01)
    lathe(soup, (xe - .10, .78, 1.55), UP, [(.028, 0), (.028, .50), (.042, .52), (.042, 1.10), (.020, 1.12), (.020, 1.36)], "damper", 16)
    box(soup, (xe - .055, .78, 1.50), ax, (.055, .10, .06), "steel_dark", .01)
    # 床下カバーの後端の裏と台枠
    ze = np.linspace(.23, z0, 12)
    e = sh.pos(sh.near([(S.D_END, y, .21) for y in (1.0, 1.2)] ))
    s = sh.pos(sh.side(np.stack([ze * 0 + S.D_END, np.linspace(.30, z0, 12)], 1)))
    poly = np.vstack([[(xe, 0, .208)], e * [0, 1, 1] + [xe, 0, 0], s * [0, 1, 1] + [xe, 0, 0], [(xe, 0, z0)]])
    soup.polygon(poly + [.02, 0, 0], [-1, 0, 0], None, "under_dark")
    box(soup, (xe - .03, .62, .90), ax, (.05, .55, .07), "under", .012)
    for y in (.55, .75, .95):                              # 引き通しのケーブルと栓
        lathe(soup, (xe + .01, y, .86), [-1, 0, 0], [(.040, .06), (.040, .10), (.030, .11), (.030, .15), (0, .152)], "steel_dark", 14)
        k = np.linspace(0, 1, 12)
        tube(soup, np.stack([xe - .10 - .12 * np.sin(k * np.pi / 2), np.full(12, y), .86 - .34 * np.sin(k * np.pi / 2) ** 1.5], 1), .021, "rubber", 8)


def coupler(coll, M):
    """密着連結器。原点 = 連結面の中心、-X を向く。高さは妻面の写真からの推定"""
    z = .93
    return [bl.box("head", coll, (.30, .36, .34), (.15, 0, z), M["coupling"], .018, 2),
            bl.box("neck", coll, (.75, .20, .22), (.62, 0, z), M["steel_dark"], .02, 2),
            bl.revolve("cone", coll, [(0.0, -.135), (.045, -.125), (.070, -.06), (.080, 0.0)], (0, .085, z), "X", 28, M["brake_disc"]),
            bl.revolve("cup", coll, [(.086, -.002), (.080, -.002), (.066, .05), (.045, .12), (0.0, .125)], (0, -.095, z), "X", 28, M["under_dark"]),
            bl.cyl("pipe", coll, .030, .02, (-.002, 0, z + .125), "X", 16, M["alu"]), bl.cyl("pipe2", coll, .026, .02, (-.002, .0, z - .13), "X", 16, M["alu"])]


def end_gear(sh, stripe):
    """車端に付く部品すべて。原点 = 連結面の中心・レール上面、車両は +X 側にある"""
    half, full = Soup(), Soup()
    hood(sh, half, stripe)
    end(sh, half, full)
    out = half.merge(half.mirrored()).merge(full)
    out.P = [p - [X(S.LENGTH), 0, 0] for p in out.P]
    return out


# ---- マーク -----------------------------------------------------------------------
def put(soup, P, N, uv, m, n):
    """格子点 (m+1) x (n+1) を画像つきの面にする"""
    w = n + 1
    i, j = [k.ravel() for k in np.mgrid[0:m, 0:n]]
    for tri in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
        k = np.stack([(i + s) * w + j + t for s, t in tri], 1)
        soup.add(P[k], N[k], uv[k], "mark")


def decal(sh, soup, name, d0, d1, z0, z1, right, off=.0013, n=(1, 1)):
    """側面に貼るマーク。right=True は右側面 (y < 0)。文字は外から見て正しく読める向き"""
    u0, v0, u1, v1 = T.rect_uv(name)
    D, Z = np.meshgrid(np.linspace(d0, d1, n[0] + 1), np.linspace(z0, z1, n[1] + 1), indexing="ij")
    q = sh.side(np.stack([D.ravel(), Z.ravel()], 1))
    P, N = sh.pos(q) + sh.nor(q) * off, sh.nor(q)
    a = (D.ravel() - d0) / (d1 - d0)
    if right:                                              # 右側面では後ろが左
        a, P, N = 1 - a, P * [1, -1, 1], N * [1, -1, 1]
    put(soup, P, N, np.stack([u0 + (u1 - u0) * a, v0 + (v1 - v0) * (Z.ravel() - z0) / (z1 - z0)], 1), *n)


def decals(sh):
    """選ばれている車両の文字とマーク"""
    s, st, no = Soup(), S.STYLE, S.NO
    text = S.CAR["form"] if not S.HEAD else "JR " + S.CAR["form"]
    w = T.MARK_W * len(text)
    for side in "LR":
        right, e = side == "R", S.SIDES[side]["emblem"]
        for d, sg in st["plates"]:                                                          # 号車札と禁煙: 扉の脇
            a, b = sorted((d + sg * .081, d + sg * (.081 + S.CAR_NO_W)))
            decal(sh, s, f"no{no}", a, b, *S.CAR_NO_Z, right, n=(1, 3))
            c = d + sg * .255
            decal(sh, s, "nosmoke", c - .046, c + .046, S.NOSMOKE_Z - .046, S.NOSMOKE_Z + .046, right, n=(1, 2))
        a = st["mark"] if S.HEAD else st["mark"] - w
        decal(sh, s, f"mark{no}", a, a + w, *S.CAR_MARK_Z, right)
        if "clover" in st:                                                                  # グリーン車の四つ葉
            c = st["clover"]
            decal(sh, s, "clover", c - .130, c + .130, 2.915, 3.195, right, n=(1, 5))
        if S.HEAD:
            x0, x1, z0, z1 = S.CREW_WIN[:4]
            decal(sh, s, "unit", x0 + .100, x1 - .100, z0 + .050, z0 + .117, right, off=-S.CREW_DEEP - .0035)       # 乗務員扉の窓の下寄り
        if S.FIRST:
            d, z = S.ROUND_MARK
            decal(sh, s, "round", d - .035, d + .035, z - .035, z + .035, right)
        if e is not None:
            m = S.EMBLEM[S.VARIANTS[S.VARIANT]["emblem"]]
            k, (s0, s1, z0, z1) = m["k"] * (.93 if S.GREEN and right else 1.0), m["box"]
            f = lambda z: m["z0"] + k * (z - 2.6)
            a, b = sorted((e - k * s0, e - k * s1) if right else (e + k * s0, e + k * s1))
            decal(sh, s, "emblem", a, b, f(z0), f(z1), right, .0016, (2, 44))
    if S.HEAD:                                                                              # 前面窓の内側の編成番号（車の右上）
        u0, v0, u1, v1 = T.rect_uv("unit_front")
        yc, zc, w, h = S.UNIT_MARK
        Y, Z = np.meshgrid(np.linspace(-yc - w / 2, -yc + w / 2, 7), np.linspace(zc - h / 2, zc + h / 2, 3), indexing="ij")
        q = sh.front(np.stack([Y.ravel(), Z.ravel()], 1))
        P, N = (sh.pos(q) - sh.nor(q) * .0008) * [1, -1, 1], sh.nor(q) * [1, -1, 1]
        put(s, P, N, np.stack([u0 + (u1 - u0) * (1 - (Y.ravel() + yc + w / 2) / w), v0 + (v1 - v0) * (Z.ravel() - zc + h / 2) / h], 1), 6, 2)
    return s


def fittings(bl_, br):
    """1 両の外装の部品（車端の部品と屋根上の機器を除く）。bl_, br = 左右の Builder"""
    sh, out = bl_.sh, Soup()
    for b in (bl_, br):
        half = Soup()
        side(sh, half, b)
        wells(sh, half, b)
        out.merge(half if b.side == "L" else half.mirrored())
    if S.HEAD:
        half = Soup()
        lamps(bl_, half)
        plow(bl_, half)
        roof_pad(sh, half)
        out.merge(half).merge(half.mirrored())
        wiper(sh, out)
    return out
