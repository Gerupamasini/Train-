"""外装の部品: 灯具、ワイパー、水切り、台車まわりの覆い、アンテナ、連結面と全周幌、マーク。

位置はすべて車体の曲面 (surf.Shell) と spec.py の寸法から決まる。左半分を作って鏡像にするものと、
左右で違うもの（ワイパー、連結面、文字）を分けて返す。
"""
import math

import numpy as np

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
    """透明カバーの奥の壁に付く前照灯 2 灯と、灯室の内側の壁の尾灯（消灯中）"""
    ax = unit([1.0, .08, .03])
    for d, y, z, r in S.LAMPS:
        c = np.array([X(d), y, z])
        lathe(soup, c - ax * .055, ax, [(r + .006, .0), (r + .006, .054), (r + .002, .059), (r, .056)], "lamp_bezel", 36)
        lathe(soup, c - ax * .055, ax, [(r, .056), (r * .86, .030), (r * .45, .010), (0, .004)], "reflector", 36, True)
        lathe(soup, c, ax, [(r * .985, -.006), (r * .92, .002), (r * .80, .009)], "lens_rim", 36)                    # 縁は少し暗く、中心ほど明るい
        lathe(soup, c, ax, [(r * .80, .009), (r * .60, .0165), (r * .30, .0225), (0, .024)], "lens", 36)
    # 尾灯: 車体の中心寄りの壁の、前から 2/3 ほどを占める細長い面
    A, B = b.loops["lamp_wall"]
    k = np.where((A[:, 1] < 1.0) & (A[:, 0] < X(.74)) & (A[:, 0] > X(1.22)))[0]
    k = k[np.argsort(-A[k, 0])]
    e = np.linspace(0, 1, 25)
    t = np.linspace(0, 1, len(k))
    a, c = (np.stack([np.interp(e, t, Q[k, i]) for i in range(3)], 1) for Q in (A, B))
    w = unit(c - a)
    n = unit(np.cross(np.gradient(a, axis=0), w))
    n *= np.sign(n[:, 1:2])
    down = unit(np.cross(n, np.gradient(a, axis=0)))
    down *= -np.sign(down[:, 2:])
    rows = [a + n * .010 + down * h for h in np.linspace(.012, .066, 5)]
    grid(soup, np.stack(rows, 1), "tail", np.array([0, 1.0, .3]))


def wiper(sh, soup):
    """1 本だけのワイパー。窓の前の縁の中央に軸があり、2 本の平行な腕が車の右側 (y < 0) へ倒れて、ブレードは縦に止まる"""
    w = S.WIPER

    def on(d, y, h=0.0):
        q = sh.top([(d, abs(y))])
        f = np.array([1, -1.0 if y < 0 else 1.0, 1])
        return (sh.pos(q)[0] + sh.nor(q)[0] * h) * f, sh.nor(q)[0] * f
    pd, py = w["pivot"]
    p, n = on(pd, py)
    t = unit(on(pd - .05, py)[0] - on(pd + .05, py)[0])
    s = np.cross(n, t)
    box(soup, p + n * .001 + t * .030, [t, s, n], (.034, .088, .0022), "cover", .001)           # 白い台座の板と 4 本のねじ
    for a in (-1, 1):
        for c in (-1, 1):
            disc(soup, p + t * (.030 + .022 * a) + s * .074 * c + n * .003, n, .005, "bolt", 8, .0015)
    box(soup, p + n * .026, [t, s, n], (.040, .036, .026), "black_plastic", .010)
    for a in (-.024, .024):
        lathe(soup, p + s * a + n * .030, n, [(.022, 0), (.021, .030), (.012, .038), (0, .040)], "black_plastic", 18)
    # 平行な 2 本の腕
    jd, jy = w["joint"]
    for off, r in ((-.020, .0095), (.020, .0075)):
        g = np.linspace(0, 1, 9)
        way = [on(pd + .035 + (jd - pd - .035) * k, (jy + off * .5) * k + off * (1 - k), .054 - .018 * k + .004 * math.sin(math.pi * k))[0] for k in g]
        tube(soup, body.spline(way, .04), r * np.linspace(1.15, .8, len(body.spline(way, .04))), "black_plastic", 8)
    box(soup, on(jd, jy, .036)[0], [t, s, n], (.048, .028, .012), "black_plastic", .005)
    # ブレード
    (d0, y0), (d1, y1) = w["tip"], w["heel"]
    g = np.linspace(0, 1, 30)
    pn = [on(d0 + (d1 - d0) * k, y0 + (y1 - y0) * k + .010 * math.sin(math.pi * k)) for k in g]
    P, N = np.array([a for a, _ in pn]), np.array([b for _, b in pn])
    tube(soup, P + N * (.017 + .007 * np.sin(np.pi * g))[:, None], .0070, "black_plastic", 6)
    e = unit(np.gradient(P, axis=0))
    sd = np.cross(N, e)
    for k in (1, -1):
        soup.quads(P + N * .017 + sd * .004 * k, P + N * .002 + sd * .0015 * k, sd * k, None, "rubber")
    for k in (3, 9, 15, 21, 26):
        box(soup, P[k] + N[k] * .021, [e[k], sd[k], N[k]], (.030, .009, .008), "black_plastic", .003)


def hook(sh, soup):
    """窓の上の吊り金具（ほぼ前後の向きに立つ小さな輪 [P01・P02・P06]）"""
    p, n, t, _ = frame(sh, np.array([[S.HOOK[0], 0.0]]))
    lathe(soup, p, n, [(.017, 0), (.016, .008), (.008, .012)], "cover", 20)
    a = np.linspace(0, 2 * np.pi, 13)
    lathe(soup, p + n * .034, np.cross(unit(t + [0, .45, 0]), n), list(zip(.023 + .0085 * np.cos(a), .0085 * np.sin(a))), "cover", 28)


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
    d0, d1, z = S.DRIP_R
    for ln in (body.spline(S.DRIP_F, .12), np.array([(d, z) for d in np.linspace(d0, d1, 6)])):      # 水切り: 細い筋が 2 本平行に走る [P06]
        for e in (-.017, .017):
            strip(sh, soup, ln + [0, e], .005, .008, "drip")
        bolts(sh, soup, sh.side(ln[1:-1:2]), .004, "drip", .002)
    # 敷居
    for (x0, x1, z0, _, _), w in ((S.DOOR_F, .006), (S.DOOR_R, .012)):
        strip(sh, soup, [(x0 + .058, z0 - .022), (x1 - .066, z0 - .022)], .020, w, "alu")
    # 車側灯
    p, n, _, _ = frame(sh, sh.side([S.SIDE_LAMP]))
    lathe(soup, p, n, [(.034, 0), (.034, .006), (.028, .010)], "gasket", 20)
    lathe(soup, p, n, [(.027, .008), (.025, .016), (.016, .023), (0, .026)], "side_lamp", 20)
    # 台車の上の白い覆いと、その上の黒い口。黒い小箱
    for x0, x1, z0, z1, g0, g1 in S.STEP_COVER:
        bump(sh, soup, (x0 - .006, x1 + .006, z0 - .006, z1 + .006), .096, [(0, -.004), (0, .006), (.012, .008)], "gasket")
        bump(sh, soup, (x0, x1, z0, z1), .092, [(0, -.004), (0, .012), (.004, .032), (.012, .050), (.024, .064), (.040, .075), (.058, .081), (.076, .083)], "cover")     # 断面は半円に近い [P02・P06]
        bump(sh, soup, (g0, g1, z1 - .012, z1 + .030), .008, [(0, 0), (0, .036), (.004, .040)], "gasket")
    bump(sh, soup, S.BLACK_BOX, .012, [(0, 0), (0, .022), (.005, .027)], "gasket")
    # 鍵穴、扉の取っ手
    for d, z in ((8.672, 2.222), (8.672, 1.436), (23.752, 1.915), (23.752, 1.43)):
        bump(sh, soup, (d - .007, d + .007, z - .040, z + .040), .004, [(0, 0), (0, .003), (.002, .005)], "bolt")
    p, n, t, u = frame(sh, sh.side([(8.245, 2.080)]))
    box(soup, p + n * .002, [t, u, n], (.055, .017, .004), "seam", .002)
    # ボルト: ロゴの下のふた、床下カバー、台車の覆い
    x0, x1, z0, z1 = S.SMALL_COVER
    bolts(sh, soup, sh.side([(a, c) for a in (x0, x1) for c in (z0, z1)]), .010)
    G = [d for d in S.SKIRT_SEAMS if 8.15 <= d <= 21.2]
    for a, c in zip(G[:-1], G[1:]):
        if c - a < .45 or any(a - .2 < l[0] < c for l in S.LOUVERS):
            continue
        d = np.array([a + .10, .5 * (a + c), c - .10]) if c - a > .9 else np.array([a + .10, c - .10])
        bolts(sh, soup, sh.side([(q, zz) for q in d for zz in (.826, .425)]), .012, h=.004)
    for a in (21.542, 25.543):
        s = 1 if a < 23 else -1
        bolts(sh, soup, sh.side([(a + s * .16, .826), (a + s * .16, .64)]), .012)
    for a in (22.813, 24.416):
        bolts(sh, soup, sh.side([(a + e, zz) for e in (-.055, .055) for zz in (.826, .61)]), .011)
    for a in (5.223, 6.870):
        bolts(sh, soup, sh.side([(a + e, zz) for e in (-.05, .05) for zz in (.83, .47)]), .009)
    bolts(sh, soup, sh.side([(4.05 + .235 * i, .842) for i in range(17)]), .006)
    for a in S.NOSE_SEAMS:
        bolts(sh, soup, sh.side([(a, zz) for zz in np.linspace(.42, .80, 5)]), .007)
    # 点検ふたの留め金
    for x0, x1, z0, z1 in S.HATCHES[:2]:
        bolts(sh, soup, sh.side([(x0 + .06, z0 + .05), (x1 - .06, z0 + .05)]), .019, h=.003, seg=14)
    for x0, x1, z0, z1 in S.HATCHES[2:5]:
        for q in (x0 - .035, x1 + .035):
            bump(sh, soup, (q - .045, q + .045, z0 - .02, z0 + .035), .010, [(0, 0), (0, .010), (.004, .013)], "bolt")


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
            z = np.linspace(.28, zc, 10)
            e = sh.pos(sh.side(np.stack([z * 0 + d, z], 1)), -.18)
            o = sh.pos(sh.side(np.stack([z * 0 + d + s * .15, z], 1)), -.03)
            soup.polygon(np.vstack([[(X(d), 0, .22), (X(d), 1.2, .22)], e, [(X(d), 0, zc)]]), [s, 0, 0], None, "under_dark")
            soup.quads(e, o, [s, -1, 0], None, "under_dark")
            soup.polygon(np.array([e[-1], o[-1], [X(d), o[-1, 1], zc]]), [0, 0, -1], None, "under_dark")


# ---- 屋根 -----------------------------------------------------------------------
def fin(sh, soup):
    """屋根の後ろ寄りのひれ形アンテナ（前後に傾いた薄い板）"""
    f = S.FIN
    zr = sh.pos(np.array([[26.1, 0.0]]))[0, 2]
    h = f["h"]
    # (d, 高さ, 半幅)
    p = [(f["base"][0], 0, .030), (f["top"][0], h - .010, .016), (f["top"][0] + .05, h, .015), (f["top"][1], h, .008), (f["top"][1], h - .022, .008), (f["neck"][0], h - .030, .014),
         (f["neck"][1], h * .50, .020), (f["base"][1], 0, .030)]
    A = np.array([(X(d), w, zr + z) for d, z, w in p])
    B = A * [1, -1, 1]
    soup.polygon(A, [0, 1, 0], None, "cover")
    soup.polygon(B, [0, -1, 0], None, "cover")
    c = A.mean(0) * [1, 0, 1]
    for i in range(len(A) - 1):
        a, d = A[i], A[i + 1]
        e = unit(d - a)
        n = np.array([-e[2], 0, e[0]])
        n = n if n @ (.5 * (a + d) * [1, 0, 1] - c) > 0 else -n
        soup.quads(np.array([A[i], A[i + 1]]), np.array([B[i], B[i + 1]]), n, None, "cover")
    lathe(soup, (X(26.07), 0, zr - .004), UP, [(.0, .012), (.06, .012), (.075, .006), (.08, 0)], "cover", 24)


# ---- 連結面 ----------------------------------------------------------------------
GANG = (.40, 1.300, 3.200)                                 # 貫通口の半幅、下端、上端 [推]
HOOD_T = .055                                              # 全周幌の厚み [推]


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


def hood(sh, soup):
    """全周幌。左右の車体の間を埋める白い幕で、横のひだが並ぶ。この車が持つ半分（連結面まで）を作る"""
    z0 = 1.00
    xe, xf = X(S.D_END), X(S.LENGTH)
    # 車体側の押さえ枠とねじ
    q = np.stack([np.full(400, S.D_END - .036), np.linspace(0, 1, 400)], 1)
    A = sh.arc(q)
    z = sh.pos(q)[:, 2]
    a = np.interp(np.arange(.10, A[np.where(z > z0)[0][-1]], .1885), A, q[:, 1])
    bolts(sh, soup, np.stack([np.full(len(a), S.D_END - .036), a], 1), .0085, "bolt", .001)
    # ひだ: 弧に沿って約 .245 m ごとに谷。車体の外面より 1 cm 低い
    o, N = outline(sh, 0, z0, n=700)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(o, axis=0), axis=1))])
    m = int(round(s[-1] / .245))
    g = np.unique(np.concatenate([np.linspace(0, s[-1], 12 * m + 1), np.linspace(0, s[-1], m + 1)[1:-1] - .004, np.linspace(0, s[-1], m + 1)[1:-1] + .004]))
    ph = (g / s[-1] * m) % 1.0
    dent = .010 + .014 * np.exp(-(np.minimum(ph, 1 - ph) * .245 / .008) ** 2)
    P = np.stack([np.interp(g, s, o[:, k]) for k in (0, 1)], 1)
    n2 = unit(np.stack([np.interp(g, s, N[:, k]) for k in (1, 2)], 1))
    xs = np.linspace(xe, xf + .018, 6)
    sag = lambda x: .006 * math.sin(math.pi * (x - xe) / (xf - xe) * .5)
    F = np.array([np.c_[np.full(len(g), x), P - n2 * (dent + sag(x))[:, None]] for x in xs])
    grid(soup, F, "hood", np.r_[0, n2[len(g) // 2]])
    # 連結面の側の枠と内側
    r = [np.c_[np.full(len(g), x), P - n2 * w] for x, w in ((xf + .018, .006), (xf, .006), (xf, HOOD_T), (xe, HOOD_T))]
    soup.quads(r[0], r[1], np.c_[np.zeros(len(g)), n2], None, "hood_frame")
    soup.quads(r[1], r[2], [-1, 0, 0], None, "hood_frame")
    soup.quads(r[2], r[3], np.c_[np.zeros(len(g)), -n2], None, "hood_in")
    soup.quads(np.array([r[1][-1], r[2][-1]]), np.array([r[1][-1] * [0, 1, 1] + [xe, 0, 0], r[3][-1]]), [0, 0, -1], None, "hood_frame")


def end(sh, soup, full):
    """妻面: 白い妻板、貫通口と内幌、床下の機器"""
    xe, z0 = X(S.D_END), .985
    hw, g0, g1 = GANG
    o, _ = outline(sh, .0, z0)
    path = np.vstack([o, [(0, z0), (0, g0), (hw, g0), (hw, g1), (0, g1)]])
    soup.polygon(np.c_[np.full(len(path), xe + .002), path], [-1, 0, 0], None, "end_white")
    ax = EYE

    def loop(off, r, x):
        q = rrect(-hw - off, hw + off, g0 - off, g1 + off, r, 8)
        return np.c_[np.full(len(q), x), q]
    # 内幌（ゴムの蛇腹）と扉
    prof = [(.15, .12, .0)] + [(.15 - .022 * (i % 2), .12, .022 * i) for i in range(1, 10)] + [(.13, .10, .215), (.05, .05, .215), (.05, .05, .0)]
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
    e = sh.pos(sh.near([(S.D_END, y, .23) for y in (1.0, 1.2)] ))
    s = sh.pos(sh.side(np.stack([ze * 0 + S.D_END, np.linspace(.30, z0, 12)], 1)))
    poly = np.vstack([[(xe, 0, .222)], e * [0, 1, 1] + [xe, 0, 0], s * [0, 1, 1] + [xe, 0, 0], [(xe, 0, z0)]])
    soup.polygon(poly + [.02, 0, 0], [-1, 0, 0], None, "under_dark")
    box(soup, (xe - .03, .62, .90), ax, (.05, .55, .07), "under", .012)
    for y in (.55, .75, .95):                              # 引き通しのケーブルと栓
        lathe(soup, (xe + .01, y, .86), [-1, 0, 0], [(.040, .06), (.040, .10), (.030, .11), (.030, .15), (0, .152)], "steel_dark", 14)
        k = np.linspace(0, 1, 12)
        tube(soup, np.stack([xe - .10 - .13 * np.sin(k * np.pi / 2), np.full(12, y), .86 - .34 * np.sin(k * np.pi / 2) ** 1.5], 1), .021, "rubber", 8)
    # 連結部の黒い枠と、車体の間をつなぐ灰色の筒（連結面までの半分）
    d0, za, zb = S.END_FRAME
    y = float(sh.pos(sh.side([(S.D_END, .88)]))[0, 1])
    pl = np.array([(d0, za + .010), (d0 + .045, zb), (S.LENGTH, zb), (S.LENGTH, za), (d0 + .02, za)])
    P = np.c_[X(pl[:, 0]), np.full(len(pl), y + .020), pl[:, 1]]
    soup.polygon(P, [0, 1, 0], None, "gasket")
    q = P - [0, .10, 0]
    soup.quads(P, q, unit((P - P.mean(0)) * [1, 0, 1]), None, "gasket", True)
    tube(soup, [(X(d0 + .16), y + .012, .878), (X(S.LENGTH), y + .012, .878)], .060, "cover_grey", 20)
    for a in (d0 + .10, d0 + .16):
        tube(soup, [(X(a), y + .014, .878), (X(a + .035), y + .014, .878)], .070, "steel_dark", 18)


def coupler(coll, M):
    """密着連結器（後位）。連結面は全長 27.35 m の位置。高さは妻面の写真からの推定"""
    xf, z = X(S.LENGTH), .93
    return [bl.box("head", coll, (.30, .36, .34), (xf + .15, 0, z), M["coupling"], .018, 2),
            bl.box("neck", coll, (.75, .20, .22), (xf + .62, 0, z), M["steel_dark"], .02, 2),
            bl.revolve("cone", coll, [(0.0, -.135), (.045, -.125), (.070, -.06), (.080, 0.0)], (xf, .085, z), "X", 28, M["brake_disc"]),
            bl.revolve("cup", coll, [(.086, -.002), (.080, -.002), (.066, .05), (.045, .12), (0.0, .125)], (xf, -.095, z), "X", 28, M["under_dark"]),
            bl.cyl("pipe", coll, .030, .02, (xf - .002, 0, z + .125), "X", 16, M["alu"]), bl.cyl("pipe2", coll, .026, .02, (xf - .002, .0, z - .13), "X", 16, M["alu"])]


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


def decals(sh, variant):
    s, v = Soup(), S.VARIANTS[variant]
    for right in (False, True):
        for i, (x0, x1, z0, z1) in enumerate(S.CAR_NO):
            decal(sh, s, "car_no", x0, x1, z0, z1, right, n=(1, 4))
        for d, z in S.NOSMOKE:
            decal(sh, s, "nosmoke", d - .090, d + .090, z - .090, z + .090, right, n=(1, 2))
        decal(sh, s, "jr", *S.JR_MARK, right)
        decal(sh, s, "number", *S.CAR_MARK, right)
        x0, x1, z0, z1 = S.CREW_WIN[:4]
        decal(sh, s, "unit", x0 + .045, x1 - .045, z0 + .035, z0 + .105, right, off=-.0025)             # 乗務員扉の窓の下寄り
        decal(sh, s, "unit_small", 8.62, 8.75, .945, .990, right)
        x0, y0, x1, y1 = S.LOGO_BIG if v["logo"] == "big" else S.LOGO_SMALL
        decal(sh, s, "logo", S.PX(x0), S.PX(x1), S.PZ(y1), S.PZ(y0), right, .0016, (4, 14))
    # 前面窓の内側の編成番号（車の右上）
    u0, v0, u1, v1 = T.rect_uv("unit_front")
    D, Y = np.meshgrid(np.linspace(5.02, 5.125, 3), np.linspace(.385, .135, 5), indexing="ij")
    q = sh.top(np.stack([D.ravel(), Y.ravel()], 1))
    P, N = (sh.pos(q) - sh.nor(q) * .006) * [1, -1, 1], sh.nor(q) * [1, -1, 1]
    put(s, P, N, np.stack([u0 + (u1 - u0) * (.385 - Y.ravel()) / .25, v0 + (v1 - v0) * (D.ravel() - 5.02) / .105], 1), 2, 4)
    return s


def build(b, variant):
    """(左半分, 左右別のもの, マーク)"""
    sh = b.sh
    half, full = Soup(), Soup()
    lamps(b, half)
    side(sh, half, b)
    wells(sh, half, b)
    hood(sh, half)
    end(sh, half, full)
    wiper(sh, full)
    hook(sh, full)
    fin(sh, full)
    return half, full, decals(sh, variant)
