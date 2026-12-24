"""外装の部品: 灯具、ワイパー、排障器、手すり、水切り、屋根の機器、連結面、マーク、床下。

位置はすべて車体の曲面 (surf.Shell) と spec.py の寸法から決まる。左半分を作って鏡像にするものと、
左右で違うもの（ワイパー、連結面、文字）を分けて返す。基本形状 (disc / box / tube / lathe) は
E7 系のモデル（このリポジトリの PR #13、blender/e7/details.py）から。
"""
import math

import numpy as np

import body
import spec as S
import textures as T
from lib import bl
from mesh import Soup, resample, round_corners, rrect, unit

UP = np.array([0, 0, 1.0])
X = lambda d: S.X_TIP - d


# ---- 基本形状 -------------------------------------------------------------------
def disc(soup, c, n, r, mat, seg=12, h=0.0, dome=0.0):
    """面の点 c に立つ、高さ h の丸い頭"""
    c, n = np.asarray(c, float), unit(n)
    a = unit(np.cross(n, [0.3, 0.2, 1.0]))
    b = np.cross(n, a)
    th = np.linspace(0, 2 * np.pi, seg + 1)
    ring = c + r * (np.cos(th)[:, None] * a + np.sin(th)[:, None] * b)
    rad = unit(ring - c)
    top = ring + n * h
    if h > 0:
        soup.quads(ring, top, rad, None, mat)
    ctr = c + n * (h + dome)
    nr = unit(n + rad * (0.6 if dome > 0 else 0.0))
    i = np.arange(seg)
    soup.add(np.stack([top[i], top[i + 1], np.repeat(ctr[None], seg, 0)], 1), np.stack([nr[i], nr[i + 1], np.repeat(n[None], seg, 0)], 1), None, mat)


def box(soup, c, ax, half, mat, bevel=0.0):
    """向きの付いた箱: 中心、3 本の軸（行）、半分の寸法、面取り"""
    c, ax, h = np.asarray(c, float), unit(ax), np.asarray(half, float)
    for i in range(3):
        j, k = (i + 1) % 3, (i + 2) % 3
        for s in (-1, 1):
            o = c + ax[i] * h[i] * s
            u, v = ax[j] * (h[j] - bevel), ax[k] * (h[k] - bevel)
            q = np.array([o - u - v, o + u - v, o + u + v, o - u + v])
            soup.add(q[[[0, 1, 2], [0, 2, 3]]], ax[i] * s, None, mat)
            if bevel > 0:
                for t in (-1, 1):
                    a = c + ax[i] * h[i] * s + ax[k] * (h[k] - bevel) * t
                    b = c + ax[i] * (h[i] - bevel) * s + ax[k] * h[k] * t
                    L = ax[j] * (h[j] - bevel)
                    q = np.array([a - L, a + L, b + L, b - L])
                    soup.add(q[[[0, 1, 2], [0, 2, 3]]], ax[i] * s + ax[k] * t, None, mat)


def tube(soup, pts, r, mat, seg=8, caps=True):
    """折れ線に沿う丸棒。r は定数か点ごとの値"""
    p = np.asarray(pts, float)
    r = np.broadcast_to(r, len(p))
    t = unit(np.gradient(p, axis=0))
    a = unit(np.cross(t[0], [0.12, 0.31, 1.0]))
    th = np.linspace(0, 2 * np.pi, seg + 1)
    rows = []
    for i in range(len(p)):
        a = unit(a - t[i] * (a @ t[i]))
        rows.append(np.cos(th)[:, None] * a + np.sin(th)[:, None] * np.cross(t[i], a))
    rows = np.array(rows)
    P = p[:, None] + rows * r[:, None, None]
    i, k = [q.ravel() for q in np.mgrid[0:len(p) - 1, 0:seg]]
    for tri in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
        soup.add(np.stack([P[i + u, k + v] for u, v in tri], 1), np.stack([rows[i + u, k + v] for u, v in tri], 1), None, mat)
    if caps:
        for i, s in ((0, -1), (-1, 1)):
            soup.add(np.stack([np.repeat(p[i][None], seg, 0), P[i, :-1], P[i, 1:]], 1), t[i] * s, None, mat)


def lathe(soup, c, axis, prof, mat, seg=28, flip=False):
    """回転体: prof [(半径, 軸方向の位置)]"""
    c, w = np.asarray(c, float), unit(axis)
    a = unit(np.cross(w, [0.2, 0.1, 1.0]))
    b = np.cross(w, a)
    th = np.linspace(0, 2 * np.pi, seg + 1)
    d = np.cos(th)[:, None] * a + np.sin(th)[:, None] * b
    pr = np.asarray(prof, float)
    s = -1.0 if flip else 1.0
    for (r0, a0), (r1, a1) in zip(pr[:-1], pr[1:]):
        n2 = np.array([a1 - a0, -(r1 - r0)])
        n2 = n2 / max(np.linalg.norm(n2), 1e-12) * s
        soup.quads(c + d * r0 + w * a0, c + d * r1 + w * a1, d * n2[0] + w * n2[1], None, mat)


# ---- 先頭部 ---------------------------------------------------------------------
def lamps(sh, soup):
    """透明なカバーの奥の灯: 大小の丸い前照灯と、上側の赤い尾灯 LED"""
    fwd = unit(np.array([1.0, 0.05, 0.02]))
    for (d, y, r), dep in zip(S.LAMPS, (.110, .100)):
        pt = sh.top([(d, y)])
        c = sh.pos(pt)[0] - sh.nor(pt)[0] * dep
        lathe(soup, c, fwd, [(r * .90, -.11), (r * 1.02, .000), (r * 1.10, .010), (r * 1.10, .018), (r * 1.0, .022)], "lamp_bezel", 32)
        lathe(soup, c, fwd, [(r * 1.0, .022), (r * .90, .000), (r * .62, -.045), (r * .30, -.070), (0.0, -.074)], "reflector", 32, flip=True)
        a = np.linspace(0, math.pi / 2, 7)
        lathe(soup, c, fwd, [(r * .36 * math.cos(q), -.066 + .030 * math.sin(q)) for q in a], "lens", 24)
        # 灯の受け板
        side = unit(np.cross(UP, fwd))
        box(soup, c - fwd * .075, [fwd, side, np.cross(fwd, side)], (.010, r * 1.30, r * 1.22), "lamp_house", .006)
    for k in range(9):
        q = sh.top([(3.055 - .004 * k, 1.300 - .022 * k)])
        c = sh.pos(q)[0] - sh.nor(q)[0] * .030
        disc(soup, c, unit(fwd + [0, .1, .35]), .0085, "tail", 10, .004, .004)
    q = sh.top([(3.055, 1.320), (3.010, 1.100)])
    a = sh.pos(q) - sh.nor(q) * .040
    e = unit(a[1] - a[0])
    n = unit(fwd + [0, .1, .35])
    n = unit(n - e * (n @ e))
    box(soup, a.mean(0) - n * .008, [e, n, np.cross(e, n)], (.115, .006, .020), "desk_dark", .003)


def wiper(sh, soup):
    """1 本だけのワイパー（車体の左寄りに軸がある）"""
    on = lambda d, y, h: (lambda q: sh.pos(q)[0] + sh.nor(q)[0] * h)(sh.top([(d, y)]))
    n = lambda d, y: sh.nor(sh.top([(d, y)]))[0]
    p0 = (3.600, .375)
    lathe(soup, on(*p0, 0), n(*p0), [(.046, 0.0), (.044, .030), (.034, .046), (.018, .056), (0.0, .058)], "black_plastic", 20)
    f = unit(on(3.75, .36, 0) - on(3.52, .33, 0))
    box(soup, on(3.63, .330, .014), [f, np.cross(n(*p0), f), n(*p0)], (.060, .030, .014), "black_plastic", .006)
    # 腕（窓の下の縁をまたぐ）。2 本の平行な棒の先にブレード
    for dy, r in ((0.0, .0085), (-.045, .005)):
        way = [(3.60, .375 + dy, .044), (3.70, .395 + dy, .046), (3.85, .425 + dy, .044), (4.02, .462 + dy * .8, .038), (4.20, .500 + dy * .5, .033), (4.34, .532 + dy * .2, .030)]
        tube(soup, body.spline([on(*w) for w in way], .03), r, "black_plastic", 8)
    g = np.linspace(0, 1, 26)
    d, y = 3.985 + .78 * g, .440 + .125 * g - .055 * g ** 3
    q = sh.top(np.stack([d, y], 1))
    P, N = sh.pos(q), sh.nor(q)
    tube(soup, P + N * (.018 + .006 * np.sin(np.pi * g))[:, None], .0065, "black_plastic", 6)
    t = unit(np.gradient(P, axis=0))
    s = np.cross(N, t)
    for k in (1, -1):
        soup.quads(P + N * .018 + s * .004 * k, P + N * .002 + s * .0015 * k, s * k, None, "rubber")
    for k in (4, 9, 16, 21):
        box(soup, P[k] + N[k] * .021, [t[k], s[k], N[k]], (.030, .009, .008), "black_plastic", .003)
    m = np.argmin(np.abs(d - 4.34))
    box(soup, P[m] + N[m] * .029, [t[m], s[m], N[m]], (.045, .014, .010), "black_plastic", .004)


def grid(soup, P, mat, ref):
    """格子状の点 P (m, n, 3) を滑らかな面にする。法線は ref の側を向く"""
    N = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)))
    m, n = P.shape[:2]
    if np.sum(N[m // 2, n // 2] * ref) < 0:
        N = -N
    N[:, 0, 1] = np.where(np.abs(P[:, 0, 1]) < 1e-9, 0, N[:, 0, 1])
    N = unit(N)
    i, j = [a.ravel() for a in np.mgrid[0:m - 1, 0:n - 1]]
    for tri in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
        soup.add(np.stack([P[i + u, j + w] for u, w in tri], 1), np.stack([N[i + u, j + w] for u, w in tri], 1), None, mat)
    return N


def plow(sh, soup):
    """V 字の排障器。下端から後ろへ傾いて折れ線まで立ち上がり、くぼんだ面であごの下につながる"""
    from scipy.interpolate import PchipInterpolator as Pc
    g = np.unique(np.concatenate([np.linspace(0, 1, 90) ** 1.3, np.linspace(.93, 1, 14)]))

    def along(a):
        a = np.array(a)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(a[:, :2], axis=0), axis=1))])
        return np.stack([Pc(s / s[-1], a[:, k])(g) for k in range(3)], 1)
    b, w = along(S.PLOW_BOTTOM), along(S.PLOW_VALLEY)
    R = np.array(S.PLOW_RIDGE)
    zr, back = Pc(R[:, 0], R[:, 1])(b[:, 0]), Pc(R[:, 0], R[:, 2])(b[:, 0])
    q = sh.near(w)
    q[0, 1] = 1.0
    H = sh.pos(q) - sh.nor(q) * .004
    lo = np.stack([X(b[:, 0]), b[:, 1], b[:, 2]], 1)
    rg = np.stack([X(b[:, 0] + back), b[:, 1], zr], 1)
    t = unit(np.gradient(b[:, :2], axis=0))
    o = np.stack([t[:, 1], t[:, 0], 0 * g], 1)              # 外向き (x, y)
    ref = np.array([.6, .8, 0])
    k = np.linspace(0, 1, 7)[:, None, None]
    P = lo + (rg - lo) * k                                  # 折れ線までの平らな面
    N = grid(soup, P, "plow", ref)
    h = np.maximum(H[:, 2] - zr, .03)
    c1 = rg + np.stack([-back * .10, 0 * g, h * .50], 1)
    nh, v = sh.nor(q), rg - H
    v = v - nh * np.sum(v * nh, 1)[:, None]                 # 付け根では車体の面に沿わせる
    f = np.clip((2.05 - w[:, 0]) / .5, 0, 1)[:, None]        # 後端では平らにして消える
    c2 = H + .5 * (v * f + (rg - H) * (1 - f))
    k = np.linspace(0, 1, 16)[:, None, None]
    F = (1 - k) ** 3 * rg + 3 * k * (1 - k) ** 2 * c1 + 3 * k * k * (1 - k) * c2 + k ** 3 * H     # くぼみ
    grid(soup, F, "plow", ref)
    # 後端のふた、下端の厚み、裏
    e = np.vstack([P[:, -1], F[1:, -1], [[lo[-1, 0], lo[-1, 1] - .12, lo[-1, 2]]]])
    soup.polygon(e, [-1, 0, 0], None, "plow")
    ins = lo - o * .035
    ins[:, 1] = np.maximum(ins[:, 1], 0)
    soup.quads(lo, ins, [0, 0, -1], None, "plow")
    up = rg - o * .035
    up[:, 1] = np.maximum(up[:, 1], 0)
    soup.quads(ins, up, -o, None, "under_dark")
    # ボルト止めの補助板
    d0, d1, zb = S.PLOW_PLATE
    k = np.where((b[:, 0] >= d0 - .01) & (b[:, 0] <= d1 + .01))[0]
    A = lo[k] + o[k] * .003
    Z = lambda z: np.stack([A[:, 0], A[:, 1], 0 * k + z], 1)
    soup.quads(Z(.215) - o[k] * .012, Z(zb) - o[k] * .012, o[k], None, "bogie")
    soup.quads(Z(.215) - o[k] * .024, Z(zb) - o[k] * .024, -o[k], None, "bogie")
    soup.quads(Z(zb) - o[k] * .012, Z(zb) - o[k] * .024, [0, 0, -1], None, "bogie")
    on = lambda dd, h: np.array([np.interp(dd, b[:, 0], P[0, :, 0] + (P[6, :, 0] - P[0, :, 0]) * h), np.interp(dd, b[:, 0], P[0, :, 1] + (P[6, :, 1] - P[0, :, 1]) * h),
                                 np.interp(dd, b[:, 0], P[0, :, 2] + (P[6, :, 2] - P[0, :, 2]) * h)])
    nn = N[3, k[len(k) // 2]]
    for dd in np.linspace(d0 + .05, d1 - .05, 4):
        disc(soup, on(dd, .45), nn, .021, "bolt", 14, .004)
        disc(soup, on(dd, .45) + nn * .004, nn, .013, "steel_dark", 6, .009)
    for ln in ([(d0, .02), (d0, .97)], [(d1, .02), (d1, .97)], [(d0, .97), (d1, .97)]):
        a = np.array([on(u, h) for u, h in resample(np.array(ln, float), .06)])
        e = unit(np.gradient(a, axis=0))
        sd = np.cross(nn, e) * .0022
        soup.quads(a + nn * .0012 + sd, a + nn * .0012 - sd, nn, None, "gap")


# ---- 側面 -----------------------------------------------------------------------
def strip(sh, soup, d0, d1, z, h, out, mat, step=.10):
    """側面に付いた細長い張り出し（水切りなど）"""
    d = np.linspace(d0, d1, max(2, int((d1 - d0) / step) + 1))
    a, b = sh.side(np.stack([d, d * 0 + z - h / 2], 1)), sh.side(np.stack([d, d * 0 + z + h / 2], 1))
    n = sh.nor(a)
    Pa, Pb = sh.pos(a), sh.pos(b)
    soup.quads(Pa + n * out, Pb + n * out * .6, n, None, mat)
    soup.quads(Pb, Pb + n * out * .6, UP, None, mat)
    soup.quads(Pa, Pa + n * out, -UP, None, mat)
    for k, s in ((0, 1), (-1, -1)):
        soup.quads(np.array([Pa[k], Pb[k]]), np.array([Pa[k] + n[k] * out, Pb[k] + n[k] * out * .6]), [s, 0, 0], None, mat)


def bolts(sh, soup, pts, r=.008, mat="bolt", h=.003, seg=8):
    P, N = sh.pos(pts), sh.nor(pts)
    for p, n in zip(P, N):
        disc(soup, p, n, r, mat, seg, h, .0015)


def side(sh, soup, b):
    q = sh.side([(8.09, 2.335)])                            # 乗務員扉の小さな札
    box(soup, sh.pos(q)[0] - sh.nor(q)[0] * .015, [[1, 0, 0], sh.nor(q)[0], np.cross([1, 0, 0], sh.nor(q)[0])], (.026, .003, .020), "alu", .001)
    for x0, x1, z in S.DRIPS:
        strip(sh, soup, x0, x1, z, .016, .020, "drip")
    # 乗務員扉の手すり
    z0, z1 = S.RAILS[2:]
    for d in S.RAILS[:2]:
        z = np.array([z0, z0, z0 + .03, *np.linspace(z0 + .1, z1 - .1, 6), z1 - .03, z1, z1])
        o = np.array([-.055, -.020, -.010, *[-.010] * 6, -.010, -.020, -.055])
        q = sh.side(np.stack([z * 0 + d, z], 1))
        tube(soup, sh.pos(q) + sh.nor(q) * o[:, None], .0115, "handrail", 10)
    # 乗務員扉の取っ手と鍵、客用扉の外の非常コック
    q = sh.side([(8.315, 2.140)])
    n = sh.nor(q)[0]
    c = sh.pos(q)[0] - n * .012
    box(soup, c, [[1, 0, 0], n, np.cross([1, 0, 0], n)], (.030, .004, .075), "gasket", .003)
    tube(soup, [c + [.0, 0, -.05], c + n * .022 + [0, 0, -.045], c + n * .022 + [0, 0, .045], c + [0, 0, .05]], .007, "handrail", 8)
    # 車側灯
    q = sh.side([S.SIDE_LAMP])
    p, n = sh.pos(q)[0], sh.nor(q)[0]
    lathe(soup, p, n, [(.040, 0), (.040, .008), (.033, .012)], "gasket", 20)
    lathe(soup, p, n, [(.032, .010), (.030, .022), (.020, .032), (0, .036)], "side_lamp", 20)
    # 窓の中の縦桟
    for (x0, x1), z in [(w, S.WIN_UP_Z) for w in S.WINDOWS_UP[:2]] + [(w, S.WIN_LOW_Z) for w in S.WINDOWS_LOW[1:]]:
        q = sh.side([(.5 * (x0 + x1), z[0] + .02), (.5 * (x0 + x1), z[1] - .02)])
        P, N = sh.pos(q), sh.nor(q)
        box(soup, P.mean(0) - N[0] * .040, [[1, 0, 0], N[0], np.cross([1, 0, 0], N[0])], (.020, .014, .5 * (z[1] - z[0]) - .02), "reveal", .004)
    # ボルト: 後ろのパネルの上縁、点検ふた、屋根肩、台車の上のパネル
    row = lambda a, c, z, st: np.stack([np.arange(a, c, st), np.full(len(np.arange(a, c, st)), z)], 1)
    bolts(sh, soup, sh.side(row(23.26, 25.12, 1.022, .165)), .009)
    for a, c in ((20.86, 23.02), (23.17, 24.48), (24.63, 25.12)):
        bolts(sh, soup, sh.side(row(a, c, 4.110, .215)), .009)
    for d in (20.745, 23.120, 24.586):
        z = np.array([4.14, 4.24, 4.33])
        bolts(sh, soup, sh.side(np.stack([z * 0 + d, z], 1)), .009)
        y = np.array([1.34, 1.42])
        bolts(sh, soup, sh.top(np.stack([y * 0 + d, y], 1)), .009)
    bolts(sh, soup, sh.side(row(6.42, 9.80, 1.018, .185)), .007)
    bolts(sh, soup, sh.side([(18.86, 1.005), (19.32, 1.005), (19.78, 1.005), (18.875, .448), (19.58, .448)]), .010)
    # 床下カバーの丸い留め金
    for d, z in S.LATCHES:
        bolts(sh, soup, sh.side([(d, z)]), .022, "bolt", .002, 16)
    # 足掛けの棒
    for x0, x1, z1, z0 in S.STEPS:
        q = sh.side([(x0 + .06, z1 - .035), (x1 - .06, z1 - .035)])
        P = sh.pos(q) - sh.nor(q) * .012
        tube(soup, P, .010, "alu", 8)
    for sc in b.screws:
        bolts(sh, soup, np.array([sc]), .0045, "bolt", .0008, 8)


def patch(sh, quad, off, n=6):
    """側面の四角形 (d, z) を面に沿う格子点にする"""
    a, b, c, d = [np.array(q, float) for q in quad]
    u, v = np.linspace(0, 1, n)[:, None, None], np.linspace(0, 1, n)[None, :, None]
    G = (a * (1 - u) + b * u) * (1 - v) + (d * (1 - u) + c * u) * v
    q = sh.side(G.reshape(-1, 2))
    return (sh.pos(q) + sh.nor(q) * off).reshape(n, n, 3)


def one_side(sh, right):
    """片側だけにある小窓、ルーバー、金具（左側面の座標で作り、右側面は鏡像にする）"""
    s = Soup()
    rect = lambda x0, x1, z0, z1: [(x0, z1), (x1, z1), (x1, z0), (x0, z0)]
    out = np.array([0, 1.0, 0])
    for w in (S.RIGHT_WINDOWS if right else S.LEFT_WINDOWS):
        grid(s, patch(sh, rect(w[0] - .010, w[1] + .010, w[2] - .010, w[3] + .010), .0008), "alu", out)
        grid(s, patch(sh, rect(*w), .0014), "under_dark", out)
    d0, d1 = S.HINGE[int(right)]
    strip(sh, s, d0, d1, S.HINGE[2], .012, .006, "alu", .4)
    if right:
        for q in S.LOUVERS:
            grid(s, patch(sh, q, .0010), "under_dark", out)
            a, b, c, d = [np.array(p) for p in q]
            n = 17
            for k in range(n):
                v0, v1 = (k + .02) / n, (k + .55) / n
                p, r = a + (d - a) * v0, b + (c - b) * v0
                m, t = a + (d - a) * v1, b + (c - b) * v1
                e = sh.side([p, r])
                f = sh.side([m, t])
                A, B = sh.pos(e) + sh.nor(e) * .0015, sh.pos(f) + sh.nor(f) * .009
                nn = unit(sh.nor(e) + UP * .8)
                s.quads(A, B, nn, None, "blue")
                s.quads(B, sh.pos(f) + sh.nor(f) * .0015, -UP, None, "under_dark")
        s = s.mirrored()
    return s


# ---- 台車の空間 -------------------------------------------------------------------
def wells(sh, soup, b):
    zc = 1.14
    for d0, d1, c in b.wells:
        P = sh.pos(c, -.035)
        Q = P.copy()
        Q[:, 2] = zc
        n = np.zeros(P.shape)
        n[:, 1] = -1
        soup.quads(P, Q, n, None, "under_dark")
        A = Q.copy()
        A[:, 1] = 0
        soup.quads(Q, A, [0, 0, -1], None, "under_dark")
        for d, s in ((d0, -1), (d1, 1)):
            z = np.linspace(.27, zc, 10)
            e = sh.pos(sh.side(np.stack([z * 0 + d, z], 1)), -.035)
            soup.polygon(np.vstack([[(X(d), 0, .27)], e, [(X(d), 0, zc)]]), [s, 0, 0], None, "under_dark")


# ---- 屋根 -----------------------------------------------------------------------
def roof(sh, soup):
    dg = lambda a, b, n: np.linspace(a, b, n)

    def slab(d0, d1, y0, y1, h0, h1, mat, ny=4):
        """屋根の面に沿う板（h0〜h1 の高さ）"""
        y = dg(y0, y1, ny)
        A, B = sh.top(np.stack([y * 0 + d0, y], 1)), sh.top(np.stack([y * 0 + d1, y], 1))
        a, b, n = sh.pos(A), sh.pos(B), sh.nor(A)
        soup.quads(a + n * h1, b + n * h1, n, None, mat)
        for p, s in ((a, 1), (b, -1)):
            soup.quads(p + n * h0, p + n * h1, [s, 0, 0], None, mat)
        for k, s in ((0, -1), (-1, 1)):
            if y[k] > 1e-6:
                t = unit(np.cross(n[k], [1.0, 0, 0])) * (1 if np.cross(n[k], [1.0, 0, 0])[1] * s > 0 else -1)
                soup.quads(np.array([a[k] + n[k] * h0, b[k] + n[k] * h0]), np.array([a[k] + n[k] * h1, b[k] + n[k] * h1]), t, None, mat)
    # 波板: 前後方向の細い山
    for a, b in S.ROOF_GRID:
        for y in np.arange(.02, S.ROOF_Y - .04, .048):
            slab(a + .012, b - .012, y, y + .024, -.013, -.003, "roof_grey", 2)
    # 冷房: 3 段の角穴と、外側の網 2 枚
    a, b = S.ROOF_AC[1] + .02, S.ROOF_AC[2]
    ye = S.ROOF_PANEL_Y - .025
    rows = [0.0, .27, .52, .75, .955]
    for y in rows:
        slab(a, b, max(y - .022, 0), y + .022, -.03, -.002, "white", 3)
    slab(a, b, ye - .03, ye, -.03, -.002, "white", 2)
    n = 10
    for k in range(n + 1):
        d = a + (b - a - .03) * k / n
        slab(d, d + .030, 0, rows[-1], -.03, -.003, "white", 12)
    for k in (0, 5, 10):
        d = a + (b - a - .03) * k / n
        slab(d, d + .030, rows[-1], ye, -.03, -.003, "white", 5)
    for d in np.arange(a + .04, b - .03, .022):
        slab(d, d + .009, rows[-1] + .02, ye - .02, -.022, -.010, "grille", 4)
    # 後ろの点検ふたと、その後ろの黒い手すり
    slab(23.16, 24.02, 0, .84, 0, .010, "white", 6)
    for d in (23.20, 23.98):
        for y in (.10, .40, .70):
            bolts(sh, soup, sh.top([(d, y)]) * [1, 1], .008, "bolt", .013)
    q = sh.top([(24.42, .92), (24.42, .92), (25.08, .92), (25.08, .92)])
    P, N = sh.pos(q), sh.nor(q)
    tube(soup, P + N * np.array([0, .035, .035, 0])[:, None], .010, "black_plastic", 8)


# ---- 連結面 ----------------------------------------------------------------------
def outline(sh, off, z0):
    """後端の半断面（屋根の中心から z0 まで）。off だけ内側"""
    q = np.stack([np.full(300, S.D_END), np.linspace(0, 1, 300)], 1)
    P = sh.pos(q) - sh.nor(q) * off
    k = np.where(P[:, 2] >= z0)[0][-1]
    P = P[:k + 1]
    P[0, 1] = 0
    return P[:, 1:]


GANG = (.375, 1.285, 3.235)                                # 貫通口の半幅、下端、上端
GANG_OUT, GANG_D = .20, .44                               # 幌の幅と張り出し


def end(sh, b, soup, full):
    xe = X(S.D_END)
    z0 = 1.115
    o = outline(sh, .012, z0)
    hw, g0, g1 = GANG
    # 妻板（貫通口を抜いた半分）
    path = np.vstack([o, [(hw, z0), (hw, g1), (0, g1)]])
    path = np.vstack([o, [(o[-1, 0], z0), (0, z0), (0, g0), (hw, g0), (hw, g1), (0, g1)]])
    soup.polygon(np.c_[np.full(len(path), xe + .012), path], [-1, 0, 0], None, "end_white")
    r0, r1 = outline(sh, 0, z0), outline(sh, .012, z0)
    m = min(len(r0), len(r1))
    soup.quads(np.c_[np.full(m, xe), r0[:m]], np.c_[np.full(m, xe + .012), r1[:m]], [-1, 0, 0], None, "end_white")
    f = lambda y, z, h=0.0: np.array([xe + .012 - h, y, z])
    ax = np.eye(3)
    # 継ぎ目と黄色い帯
    ln = lambda s, y0, z0_, y1, z1_, w=.0035: s.quads(np.array([f(y0 - (w if y0 == y1 else 0), z0_ - (0 if y0 == y1 else w), .001), f(y1 - (w if y0 == y1 else 0), z1_ - (0 if y0 == y1 else w), .001)]),
                                                      np.array([f(y0 + (w if y0 == y1 else 0), z0_ + (0 if y0 == y1 else w), .001), f(y1 + (w if y0 == y1 else 0), z1_ + (0 if y0 == y1 else w), .001)]), [-1, 0, 0], None, "gap")
    ln(soup, 0, 3.700, 1.62, 3.700)
    ln(soup, .50, 3.700, .50, 4.40)
    yq = np.linspace(0, 1.02, 14)
    zt = np.interp(yq, o[:, 0], o[:, 1])
    soup.quads(np.c_[np.full(14, xe + .010), yq, zt - .004], np.c_[np.full(14, xe + .010), yq, zt - .055], [-1, 0, 0], None, "yellow")
    for y, z in [(.50, 3.80), (.50, 4.05), (.50, 4.30)] + [(y, 3.725) for y in (.18, .62, .95, 1.3)]:
        disc(soup, f(y, z), [-1, 0, 0], .011, "bolt", 8, .006, .002)
    # 貫通口: ゴムの幌、枠、奥の扉
    ring = lambda off, r, n=8: (lambda q: q[q[:, 0] >= -1e-9])(rrect(-hw - off, hw + off, g0 - off, g1 + off, r, n))

    def loop(off, r, xx):
        q = rrect(-hw - off, hw + off, g0 - off, g1 + off, r, 8)
        return np.c_[np.full(len(q), xx), q]
    prof = [(GANG_OUT, .17, 0.0), (GANG_OUT, .17, .12), (GANG_OUT - .02, .16, .20), (GANG_OUT, .17, .28), (GANG_OUT - .02, .16, GANG_D - .03), (GANG_OUT - .05, .14, GANG_D),
            (GANG_OUT - .10, .10, GANG_D), (GANG_OUT - .13, .08, GANG_D - .03), (GANG_OUT - .13, .08, .02)]
    L = [loop(a, r, xe + .012 - h) for a, r, h in prof]
    L = [resample(np.vstack([q, q[:1]]), 9, False) if False else q for q in L]
    cx = np.array([0, 0, .5 * (g0 + g1)])
    for i, (p, q) in enumerate(zip(L[:-1], L[1:])):
        out = unit((p - cx) * [0, 1, 1])
        dv = q - p
        n = unit(np.cross(np.roll(p, -1, 0) - p, dv))
        sgn = np.sign(np.einsum("ij,ij->i", n, out + np.array([-1.0, 0, 0]) if i < 6 else -out))
        full.quads(p, q, n * sgn[:, None], None, "hood" if i < 5 or i > 6 else "hood_frame", True)
    a, c = L[-1], loop(0, .02, xe + .012 - .02)
    full.quads(a, c, [-1, 0, 0], None, "hood_frame", True)
    full.quads(c, c + [.55, 0, 0], unit((cx - c) * [0, 1, 1]), None, "gangway", True)
    full.polygon(np.array([(xe + .55, -hw, g0), (xe + .55, hw, g0), (xe + .55, hw, g1), (xe + .55, -hw, g1)]), [-1, 0, 0], None, "gangway")
    box(full, (xe + .535, .03, 2.45), ax, (.004, .11, .42), "gasket")
    box(full, (xe + .20, 0, g0 + .004), ax, (.34, hw, .004), "alu")
    # 配管、取っ手、足掛け（左＝+y）
    tube(full, [f(1.44, 1.24, .04), f(1.44, 2.5, .04), f(1.44, 3.78, .04)], .016, "end_white", 10)
    for z in (1.32, 1.95, 2.55, 3.2, 3.66):
        box(full, f(1.44, z, .024), ax, (.028, .048, .022), "steel_dark", .004)
    tube(full, [f(1.44, 3.45, .03), f(1.10, 3.46, .03), f(.60, 3.44, .03)], .009, "end_white", 8)
    grip = lambda y, z, w=.085: tube(full, [f(y - w, z, 0), f(y - w, z, .045), f(y - w * .8, z, .055), f(y + w * .8, z, .055), f(y + w, z, .045), f(y + w, z, 0)], .010, "bolt", 8)
    for y, z in ((.98, 3.10), (.98, 2.55), (.98, 1.95), (.98, 1.42), (-.98, 2.95), (-.98, 2.42), (-.98, 1.24)):
        grip(y, z)
    # 点検ふた 2 枚と車端ダンパ（右＝-y）
    for za, zb in ((1.33, 1.80), (1.83, 2.30)):
        q = rrect(-1.22, -.66, za, zb, .05, 5)
        Q = np.c_[np.full(len(q), xe + .012), q]
        full.quads(Q, Q - [.014, 0, 0], unit(Q - Q.mean(0)), None, "end_white", True)
        full.polygon(Q - [.014, 0, 0], [-1, 0, 0], None, "end_white")
        for y in (-1.18, -.70):
            for z in (za + .05, zb - .05):
                disc(full, f(y, z, .014), [-1, 0, 0], .016, "steel_dark", 10, .010)
    for z in (1.98, 2.92):
        box(full, f(-1.42, z, .04), ax, (.040, .075, .085), "steel_dark", .010)
    lathe(full, f(-1.42, 1.98, .11), UP, [(.030, 0), (.030, .16), (.052, .17), (.052, .60), (.030, .62), (.030, .94)], "end_white", 18)
    box(full, f(-1.05, 2.70, .05), ax, (.045, .16, .035), "end_white", .010)
    # 短冊状の外幌。塗り分けが車体から続く
    q = np.linspace(0, 1, 2400)
    pt = np.stack([np.full(2400, S.D_END), q], 1)
    P, A = sh.pos(pt), sh.arc(pt)
    lo, hi = A[np.where(P[:, 2] >= 1.24)[0][-1]], A[np.where(P[:, 1] >= 1.40)[0][0]]
    cut = [np.interp(-body.band_z(25.2, k), -P[:, 2][P[:, 1] > 1.5], A[P[:, 1] > 1.5]) for k in (0, 1)]
    zg = np.interp(-3.70, -P[:, 2][P[:, 1] > 1.2], A[P[:, 1] > 1.2])
    e = np.concatenate([np.linspace(hi, zg - .02, 4), np.linspace(zg + .03, lo, 16)])
    for i, (a, c) in enumerate(zip(e[:-1], e[1:])):
        if i == 3:
            continue
        a, c = a + .004, c - .004
        br = [a] + [v for v in cut if a < v < c] + [c]
        for u, w in zip(br[:-1], br[1:]):
            s = np.linspace(u, w, 4)
            qq = np.stack([np.full(4, S.D_END), np.interp(s, A, q)], 1)
            p, n = sh.pos(qq) - sh.nor(qq) * .012, sh.nor(qq)
            mid = .5 * (u + w)
            mat = "white" if mid < cut[0] else "band" if mid < cut[1] else "blue"
            ex = np.array([-.33, 0, 0])
            soup.quads(p, p + ex, n, None, mat)
            soup.quads(p - n * .022, p - n * .022 + ex, -n, None, "hood")
            soup.quads(p + ex, p - n * .022 + ex, [-1, 0, 0], None, mat)
        for s, sg in ((a, -1), (c, 1)):
            qq = np.array([[S.D_END, np.interp(s, A, q)]])
            p, n = sh.pos(qq)[0] - sh.nor(qq)[0] * .012, sh.nor(qq)[0]
            tn = np.cross(n, [1.0, 0, 0]) * sg
            tn = tn * (1 if tn[2] * -sg > 0 else -1)
            soup.quads(np.array([p, p + ex]), np.array([p - n * .022, p - n * .022 + ex]), tn, None, "hood")
    # 床から下: 裾の裏、台枠、ジャンパ栓、下の短冊板
    g = np.linspace(24.30, S.D_END, 6)
    zz = np.linspace(.275, z0, 8)
    for z_a, z_b in zip(zz[:-1], zz[1:]):
        a, c = sh.pos(sh.side(np.stack([g, g * 0 + z_a], 1)), -.03), sh.pos(sh.side(np.stack([g, g * 0 + z_b], 1)), -.03)
        soup.quads(a, c, [0, -1, 0], None, "under")
    for z_a, z_b in zip(zz[:-1], zz[1:]):
        q2 = sh.side([(S.D_END, z_a), (S.D_END, z_b)])
        soup.quads(sh.pos(q2), sh.pos(q2, -.03), [-1, 0, 0], None, "blue")
    y1 = 1.655
    soup.polygon(np.array([(X(24.30), 0, z0), (xe + .012, 0, z0), (xe + .012, y1, z0), (X(24.30), y1, z0)]), [0, 0, -1], None, "under")
    soup.polygon(np.array([(X(24.30), 0, .262), (X(24.30), 1.45, .262), (X(24.30), y1, .55), (X(24.30), y1, z0), (X(24.30), 0, z0)]), [-1, 0, 0], None, "under_dark")
    box(soup, (X(24.75), .42, 1.02), ax, (.42, .05, .09), "under", .01)
    box(soup, (X(25.08), .85, 1.045), ax, (.05, .72, .065), "under", .01)
    for y in (1.02, 1.17):                                 # ジャンパ栓
        for z in (.90, .99):
            c = np.array([xe - .02, y, z])
            lathe(soup, c + [.08, 0, 0], [-1, 0, 0], [(.034, 0), (.034, .07), (.040, .075), (.040, .095), (.026, .10), (0, .10)], "bolt", 16)
    box(soup, (xe + .06, 1.095, .945), ax, (.045, .16, .11), "steel_dark", .008)
    q = np.array([(xe - .16, .40), (xe - .13, .285)])
    for y0 in np.arange(0, 1.24, .155):
        a, c = y0 + .004, min(y0 + .151, 1.26)
        A2 = np.array([(q[0, 0], a, q[0, 1]), (q[0, 0], c, q[0, 1])])
        B2 = np.array([(q[1, 0], a, q[1, 1]), (q[1, 0], c, q[1, 1])])
        n = unit([-(q[0, 1] - q[1, 1]), 0, (q[1, 0] - q[0, 0]) * -1])
        soup.quads(A2, B2, n, None, "end_white")
        soup.quads(A2 + [.016, 0, 0], B2 + [.016, 0, 0], -n, None, "end_white")
        soup.quads(A2, A2 + [.016, 0, 0], UP, None, "end_white")
        soup.quads(B2, B2 + [.016, 0, 0], -UP, None, "end_white")
    tube(soup, [(xe + .05, .52, 1.06), (xe - .03, .52, .85), (xe - .05, .52, .62), (xe - .13, .52, .38)], .022, "end_white", 8)


def coupler(coll, M):
    """密着連結器（後位）。連結面は全長 25.70 m の位置"""
    xf = X(S.LENGTH)
    z = 1.0
    p = [bl.box("head", coll, (.30, .36, .34), (xf + .15, 0, z), M["coupling"], .018, 2),
         bl.box("neck", coll, (.75, .20, .22), (xf + .62, 0, z), M["steel_dark"], .02, 2),
         bl.box("draft", coll, (.36, .46, .30), (xf + .98, 0, z), M["under"], .02, 2),
         bl.revolve("cone", coll, [(0.0, -.135), (.045, -.125), (.070, -.06), (.080, 0.0)], (xf, .085, z), "X", 28, M["brake_disc"]),
         bl.revolve("cup", coll, [(.086, -.002), (.080, -.002), (.066, .05), (.045, .12), (0.0, .125)], (xf, -.095, z), "X", 28, M["under_dark"]),
         bl.cyl("pipe", coll, .030, .02, (xf - .002, 0, z + .125), "X", 16, M["alu"]),
         bl.cyl("pipe2", coll, .026, .02, (xf - .002, .0, z - .13), "X", 16, M["alu"])]
    return p


# ---- マーク -----------------------------------------------------------------------
def decal(sh, soup, name, d0, d1, z0, z1, right, flip=False, off=.0013, n=(1, 1)):
    """側面に貼るマーク。right=True は右側面 (y<0)。文字は外から見て正しく読める向き"""
    u0, v0, u1, v1 = T.rect_uv(name)
    ds, zs = np.linspace(d0, d1, n[0] + 1), np.linspace(z0, z1, n[1] + 1)
    D, Z = np.meshgrid(ds, zs, indexing="ij")
    q = sh.side(np.stack([D.ravel(), Z.ravel()], 1))
    P, N = sh.pos(q) + sh.nor(q) * off, sh.nor(q)
    a = (D.ravel() - d0) / (d1 - d0)
    if right != flip:                                      # 右側面では後ろが左
        a = 1 - a
    if right:
        P, N = P * [1, -1, 1], N * [1, -1, 1]
    uv = np.stack([u0 + (u1 - u0) * a, v0 + (v1 - v0) * (Z.ravel() - z0) / (z1 - z0)], 1)
    w = n[1] + 1
    i, j = [k.ravel() for k in np.mgrid[0:n[0], 0:n[1]]]
    for tri in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
        k = np.stack([(i + s) * w + j + t for s, t in tri], 1)
        soup.add(P[k], N[k], uv[k], "mark")


def decals(sh, variant):
    s = Soup()
    toki = S.VARIANTS[variant]["logo"] == "toki"
    for right in (False, True):
        if toki:
            d0, d1, z0, z1 = S.LOGO_TOKI
            kx, kz = (d1 - d0) / 1287.0, (z1 - z0) / 709.0     # 写真 1 画素の大きさ
            gx, gz = lambda x: d1 - (x - 213) * kx, lambda y: z1 - (y - 87) * kz
            for n, org, k, flip in (("birds", T.BIRD_ORG, T.BIRD_K, not right), ("label_r" if right else "label_l", T.LAB_ORG, T.LAB_K, False)):
                w, h = T.RECT[n][2:]
                decal(sh, s, n, gx(org[0] + w / k), gx(org[0]), gz(org[1] + h / k), gz(org[1]), right, flip, .0013, (6, 10))
        else:
            d0, d1 = S.LOGO_MAX
            k = (d1 - d0) / 655.0                               # 193〜848 画素
            w, h = T.RECT["max"][2:]
            zb = float(body.band_z(23.0, 0))
            y0, y1 = T.OLD_ORG[1], T.OLD_ORG[1] + h / T.OLD_K
            x0 = d0 - (193 - T.OLD_ORG[0]) * k
            if right:                                      # 右側面では M が後ろ寄り
                a, c = d1 + (193 - T.OLD_ORG[0]) * k - w / T.OLD_K * k, d1 + (193 - T.OLD_ORG[0]) * k
            else:
                a, c = x0, x0 + w / T.OLD_K * k
            decal(sh, s, "max", a, c, zb - (y1 - 445) * k, zb + (445 - y0) * k, right, False, .0013, (6, 10))
        decal(sh, s, "number", 21.330, 21.830, 1.378, 1.443, right)
        decal(sh, s, "jr", 8.470, 8.636, 1.350, 1.433, right)
        for d, z in S.NOSMOKE:
            decal(sh, s, "nosmoke", d - .048, d + .048, z - .048, z + .048, right)
        for d in (10.86, 18.731):
            decal(sh, s, "green", d - .122, d + .122, 3.459 - .122, 3.459 + .122, right, n=(1, 3))
        for d in (9.976, 19.952):
            decal(sh, s, "floors", d, d + .172, 2.815, 2.944, right)
        decal(sh, s, "unit", 8.000, 8.178, 2.452, 2.570, right, off=-.0225)          # 乗務員扉の窓の下寄り
        for d in (6.95, 17.95):
            decal(sh, s, "jack", d - .045, d + .045, .60, .667, right)
    # 妻面の銘板
    xe = X(S.D_END) + .012 - .002
    for n, y in (("plate_a", 1.20), ("plate_b", .82)):
        u0, v0, u1, v1 = T.rect_uv(n)
        q = np.array([(xe, y + .17, 1.13), (xe, y - .17, 1.13), (xe, y - .17, 1.29), (xe, y + .17, 1.29)])
        t = np.array([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
        i = np.array([[0, 1, 2], [0, 2, 3]])
        s.add(q[i], [-1, 0, 0], t[i], "mark")
    return s


def build(b, variant):
    """(左半分, 左右別のもの, マーク)"""
    sh = b.sh
    half, full = Soup(), Soup()
    lamps(sh, half)
    plow(sh, half)
    side(sh, half, b)
    wells(sh, half, b)
    roof(sh, half)
    wiper(sh, full)
    end(sh, b, half, full)
    full.merge(one_side(sh, False)).merge(one_side(sh, True))
    return half, full, decals(sh, variant)
