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


def lathe(soup, c, axis, prof, mat, seg=28):
    """回転体: prof [(半径, 軸方向の位置)]。面の表は、線の進む向きの右側（外側を後ろから前へ、内側を前から後ろへたどる）"""
    c, w = np.asarray(c, float), unit(axis)
    a = unit(np.cross(w, [0.2, 0.1, 1.0]))
    b = np.cross(w, a)
    th = np.linspace(0, 2 * np.pi, seg + 1)
    d = np.cos(th)[:, None] * a + np.sin(th)[:, None] * b
    pr = np.asarray(prof, float)
    for (r0, a0), (r1, a1) in zip(pr[:-1], pr[1:]):
        n2 = np.array([a1 - a0, -(r1 - r0)])
        n2 = n2 / max(np.linalg.norm(n2), 1e-12)
        soup.quads(c + d * r0 + w * a0, c + d * r1 + w * a1, d * n2[0] + w * n2[1], None, mat)


# ---- 先頭部 ---------------------------------------------------------------------
def lamps(sh, soup):
    """透明なカバーの奥の灯: 大小の丸い前照灯と、上側の赤い尾灯 LED"""
    fwd = unit(np.array([1.0, 0.05, 0.02]))
    for ((d, y, z), r), refl in zip(S.LAMPS, ("reflector", "reflector_w")):
        c = np.array([X(d), y, z])
        lathe(soup, c, fwd, [(r * .90, -.070), (r * 1.02, .000), (r * 1.10, .010), (r * 1.10, .018), (r * 1.0, .022)], "lamp_bezel", 32)
        # 反射鏡: 放物面。写真で輪に見える段を 1 つ入れる
        bowl = [(q, -.066 + .078 * q * q) for q in (.90, .80, .70, .58, .44, .30, .0)]
        lathe(soup, c, fwd, [(r * 1.0, .022), (r * .93, .010)] + [(r * q, h - (.007 if q < .6 else 0)) for q, h in bowl], refl, 40)
        a = np.linspace(0, math.pi / 2, 7)
        lathe(soup, c, fwd, [(r * .36 * math.cos(q), -.058 + .030 * math.sin(q)) for q in a], "lens", 24)
    # 後部標識灯: 後ろの縁に沿った黒い台と、2 段の LED
    P = np.array(body.SHAPE["lamp"])
    rear = P[P[:, 0] > np.interp(P[:, 1], *zip(*sorted((p[1], p[0]) for p in ((2.75, .95), (2.95, 1.45)))))]
    rear = rear[np.argsort(rear[:, 1])]
    y = np.linspace(*S.TAIL_Y, 7)
    d = np.interp(y, rear[:, 1], rear[:, 0])
    rows = []
    for k in range(2):
        q = sh.top(np.stack([d - .036 - .024 * k, y], 1))
        rows.append(sh.pos(q, -.026))
        for p, n in zip(rows[-1], sh.nor(q)):
            disc(soup, p, unit(fwd + .6 * n), .0085, "tail", 10, .004, .004)
    a, b = rows
    e = unit(a[-1] - a[0])
    u = unit((b - a).mean(0) - e * ((b - a).mean(0) @ e))
    n = np.cross(e, u) * np.sign(np.cross(e, u)[2])
    box(soup, .25 * (a[0] + a[-1] + b[0] + b[-1]) - n * .012, [e, u, n], (.5 * np.linalg.norm(a[-1] - a[0]) + .018, .028, .007), "desk_dark", .003)


def wiper(sh, soup):
    """1 本だけのワイパー（車体の左寄りに軸がある）"""
    on = lambda d, y, h: (lambda q: sh.pos(q)[0] + sh.nor(q)[0] * h)(sh.top([(d, y)]))
    n = lambda d, y: sh.nor(sh.top([(d, y)]))[0]
    p0 = (3.637, .375)
    lathe(soup, on(*p0, 0), n(*p0), [(.046, 0.0), (.044, .030), (.034, .046), (.018, .056), (0.0, .058)], "black_plastic", 20)
    f = unit(on(3.789, .36, 0) - on(3.556, .33, 0))
    box(soup, on(3.667, .330, .014), [f, np.cross(n(*p0), f), n(*p0)], (.060, .030, .014), "black_plastic", .006)
    # 腕（窓の下の縁をまたぐ）。2 本の平行な棒の先にブレード
    for dy, r in ((0.0, .0085), (-.045, .005)):
        way = [(3.637, .375 + dy, .044), (3.738, .395 + dy, .046), (3.890, .425 + dy, .044), (4.062, .462 + dy * .8, .038), (4.244, .500 + dy * .5, .033), (4.386, .532 + dy * .2, .030)]
        tube(soup, body.spline([on(*w) for w in way], .03), r, "black_plastic", 8)
    g = np.linspace(0, 1, 26)
    d, y = 4.026 + .789 * g, .440 + .125 * g - .055 * g ** 3
    q = sh.top(np.stack([d, y], 1))
    P, N = sh.pos(q), sh.nor(q)
    tube(soup, P + N * (.018 + .006 * np.sin(np.pi * g))[:, None], .0065, "black_plastic", 6)
    t = unit(np.gradient(P, axis=0))
    s = np.cross(N, t)
    for k in (1, -1):
        soup.quads(P + N * .018 + s * .004 * k, P + N * .002 + s * .0015 * k, s * k, None, "rubber")
    for k in (4, 9, 16, 21):
        box(soup, P[k] + N[k] * .021, [t[k], s[k], N[k]], (.030, .009, .008), "black_plastic", .003)
    m = np.argmin(np.abs(d - 4.386))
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
    f = np.clip((2.068 - w[:, 0]) / .5, 0, 1)[:, None]        # 後端では平らにして消える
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
    """片側の部品（b.side の側だけに付くものを含む）。左側面の座標で作る"""
    ax = lambda n: [[1, 0, 0], n, np.cross([1, 0, 0], n)]
    for x0, x1, z in S.DRIPS:
        strip(sh, soup, x0, x1, z, .016, .020, "drip")
    if S.HEAD:
        crew_door(sh, soup, ax)
        for sc in b.screws:
            bolts(sh, soup, np.array([sc]), .0045, "bolt", .0008, 8)
        bolts(sh, soup, sh.side(row(6.49, 9.911, 1.018, .187)), .007)
        for x0, x1, z1, z0 in S.STEPS:                         # 足掛けの棒
            q = sh.side([(x0 + .06, z1 - .035), (x1 - .06, z1 - .035)])
            tube(soup, sh.pos(q) - sh.nor(q) * .012, .010, "alu", 8)
    # 車側灯
    q = sh.side([S.SIDE_LAMP])
    p, n = sh.pos(q)[0], sh.nor(q)[0]
    lathe(soup, p, n, [(.040, 0), (.040, .008), (.033, .012)], "gasket", 20)
    lathe(soup, p, n, [(.032, .010), (.030, .022), (.020, .032), (0, .036)], "side_lamp", 20)
    # 2 連窓の中の縦桟
    for x0, x1, z0, z1, _r, m, sides in S.WINDOWS:
        if m and b.on(sides):
            q = sh.side([(.5 * (x0 + x1), z0 + .02), (.5 * (x0 + x1), z1 - .02)])
            P, N = sh.pos(q), sh.nor(q)
            box(soup, P.mean(0) - N[0] * .040, ax(N[0]), (.020, .014, .5 * (z1 - z0) - .02), "reveal", .004)
    # 車端のボルト: 裾のカバーの上縁、屋根肩のパネル、台車前の点検ふた
    z_ = np.arange(1.44, 4.06, .171)
    for f, e, _s in S.ENDS:
        at = lambda bs, z: np.array([(f(u), z) for u in np.atleast_1d(bs)])
        bolts(sh, soup, sh.side(at(np.linspace(1.530, 3.505, 5), .980)), .011, seg=6)
        bolts(sh, soup, sh.side(at(np.linspace(2.18, 3.50, 4), .315)), .009, seg=6)
        bolts(sh, soup, sh.side(np.stack([z_ * 0 + f(S.B_END - .022), z_], 1)), .0075, seg=5)      # 車体の縁の縦の列
        for a, c in ((-.847, 1.34), (1.491, 2.82), (2.968, 3.47)):
            bolts(sh, soup, sh.side(at(np.arange(a, c, .218), 4.110)), .009, seg=6)
        for u in (-.963, 1.440) + (() if e.get("panta") else (2.924,)):
            z, y = np.array([4.14, 4.24, 4.33]), np.array([1.34, 1.42])
            bolts(sh, soup, sh.side(np.stack([z * 0 + f(u), z], 1)), .009, seg=6)
            bolts(sh, soup, sh.top(np.stack([y * 0 + f(u), y], 1)), .009, seg=6)
        if b.on("b"):
            bolts(sh, soup, sh.side(np.vstack([at((-2.871, -2.405, -1.940), 1.005), at((-2.856, -2.142), .448)])), .010)
    for (x0, x1, z0, z1, _r), sides, lat in S.PANELS:
        if b.on(sides):
            if lat is None:                                    # 金具の見えないふた
                continue
            if lat == "screw":                                 # 丸い点検ふたは上縁にねじ
                bolts(sh, soup, sh.side(row(x0 + .16, x1 - .10, z1 - .035, .24)), .008, seg=6)
            else:
                for u in (.27, .73):
                    q = sh.side([(x0 + (x1 - x0) * u, lat)])
                    box(soup, sh.pos(q)[0], ax(sh.nor(q)[0]), (.010, .004, .030), "gap", .002)
    for d, z in S.LATCHES:                                     # 床下カバーの丸い留め金
        bolts(sh, soup, sh.side([(d, z)]), .022, "bolt", .002, 16)
    # 扉のわきの破線の四角（四隅の点と短い線）
    for x0, x1, z0, z1 in S.MARKS:
        c = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
        bolts(sh, soup, sh.side(c), .009, "mark_line", .002, 6)
        for (p0, q0), (p1, q1) in zip(c, c[1:] + c[:1]):
            for u, v in ((.12, .30), (.41, .59), (.70, .88)):
                thin(sh, soup, (p0 + (p1 - p0) * u, q0 + (q1 - q0) * u), (p0 + (p1 - p0) * v, q0 + (q1 - q0) * v), .007, "mark_line")
    # 大扉の通風口と、その下の床下ルーバー
    for (x0, x1, z0, z1), sides in S.VENTS:
        if b.on(sides):
            vent(sh, soup, x0, x1, z0, z1)
    for (x0, x1, z0, z1), sides in S.SKIRT:
        if b.on(sides):
            louver(sh, soup, [(x0, z1), (x1, z1), (x1, z0), (x0, z0)], 14)
            q = sh.side([(x0 - .01, z0 - .012), (x1 + .01, z0 - .012)])
            box(soup, sh.pos(q).mean(0) + sh.nor(q)[0] * .004, ax(sh.nor(q)[0]), (.5 * (x1 - x0) + .01, .008, .011), "alu", .003)
    if b.on("b"):                                              # 台形ふたの格子
        for x0, x1, z0, z1 in S.GRILLES:
            louver(sh, soup, [(x0, z1), (x1, z1), (x1, z0), (x0, z0)], 5)
    if S.COVER and b.on("b"):
        cable_cover(sh, soup, *S.COVER)


def row(a, c, z, st):
    d = np.arange(a, c, st)
    return np.stack([d, d * 0 + z], 1)


def thin(sh, soup, p, q, w, mat, off=.0012):
    """側面に描く細い線分"""
    p, q = np.array(p, float), np.array(q, float)
    t = (q - p) / np.linalg.norm(q - p)
    n = np.array([-t[1], t[0]]) * w / 2
    a, b = sh.side(np.array([p - n, q - n])), sh.side(np.array([p + n, q + n]))
    soup.quads(sh.pos(a) + sh.nor(a) * off, sh.pos(b) + sh.nor(b) * off, sh.nor(a), None, mat)


def crew_door(sh, soup, ax):
    q = sh.side([(8.180, 2.335)])                              # 乗務員扉の小さな札
    box(soup, sh.pos(q)[0] - sh.nor(q)[0] * .015, ax(sh.nor(q)[0]), (.026, .003, .020), "alu", .001)
    z0, z1 = S.RAILS[2:]
    for d in S.RAILS[:2]:                                      # 手すり
        z = np.array([z0, z0, z0 + .03, *np.linspace(z0 + .1, z1 - .1, 6), z1 - .03, z1, z1])
        o = np.array([-.055, -.020, -.010, *[-.010] * 6, -.010, -.020, -.055])
        q = sh.side(np.stack([z * 0 + d, z], 1))
        tube(soup, sh.pos(q) + sh.nor(q) * o[:, None], .0115, "handrail", 10)
    q = sh.side([(8.408, 2.140)])                              # 取っ手と鍵
    n = sh.nor(q)[0]
    c = sh.pos(q)[0] - n * .012
    box(soup, c, ax(n), (.030, .004, .075), "gasket", .003)
    tube(soup, [c + [.0, 0, -.05], c + n * .022 + [0, 0, -.045], c + n * .022 + [0, 0, .045], c + [0, 0, .05]], .007, "handrail", 8)


def plate(sh, soup, x0, x1, z0, z1, off, slope=0.0):
    """側面に沿う四角い板。塗り分けの帯のところで色を変える。slope = 下端をさらに出す量"""
    d = .5 * (x0 + x1)
    zs = [z0] + [z for z in (float(body.band_z(d, 1)), float(body.band_z(d, 0))) if z0 + 1e-4 < z < z1 - 1e-4] + [z1]
    for a, c in zip(zs[:-1], zs[1:]):
        m = .5 * (a + c)
        mat = "white" if m > body.band_z(d, 0) else "band" if m > body.band_z(d, 1) else "blue"
        P, Q = sh.side([(x0, a), (x1, a)]), sh.side([(x0, c), (x1, c)])
        o = lambda z: off + slope * (z1 - z) / (z1 - z0)
        A, B = sh.pos(P) + sh.nor(P) * o(a), sh.pos(Q) + sh.nor(Q) * o(c)
        n = unit(np.cross(A[1] - A[0], B[0] - A[0]))
        soup.quads(A, B, n if n[1] > 0 else -n, None, mat)


def vent(sh, soup, x0, x1, z0, z1):
    """大扉の通風口: 奥まった口に横の羽根 17 枚、外側に薄い枠"""
    n = 17
    h = (z1 - z0) / n
    for k in range(n):
        plate(sh, soup, x0 + .004, x1 - .004, z0 + h * (k + .04), z0 + h * (k + .84), -.026, .022)
    for u in (.25, .5, .75):
        d = x0 + (x1 - x0) * u
        a = sh.side([(d - .003, z0), (d - .003, z1)])
        c = sh.side([(d + .003, z0), (d + .003, z1)])
        soup.quads(sh.pos(a) - sh.nor(a) * .0025, sh.pos(c) - sh.nor(c) * .0025, sh.nor(a), None, "gap")
    w = .032
    for q in ((x0 - w, x1 + w, z1, z1 + w), (x0 - w, x1 + w, z0 - w, z0), (x0 - w, x0, z0, z1), (x1, x1 + w, z0, z1)):
        plate(sh, soup, *q, .004)


def louver(sh, soup, quad, n=17):
    """床下カバーの横羽根のルーバー (d, z) の四角形"""
    grid(soup, patch(sh, quad, .0010), "under_dark", np.array([0, 1.0, 0]))
    a, b, c, d = [np.array(p, float) for p in quad]
    for k in range(n):
        v0, v1 = (k + .02) / n, (k + .55) / n
        e = sh.side([a + (d - a) * v0, b + (c - b) * v0])
        f = sh.side([a + (d - a) * v1, b + (c - b) * v1])
        A, B = sh.pos(e) + sh.nor(e) * .0015, sh.pos(f) + sh.nor(f) * .009
        soup.quads(A, B, unit(sh.nor(e) + UP * .8), None, "blue")
        soup.quads(B, sh.pos(f) + sh.nor(f) * .0015, -UP, None, "under_dark")


def cable_cover(sh, soup, d0, d1):
    """b 側の屋根肩を通るケーブルの覆い。両端は平行四辺形の箱 [写真]"""
    h = .036
    q0 = sh.top([(d0, 1.365)])[0, 1]
    q1, q2 = sh.side([(d0, 4.288)])[0, 1], sh.side([(d0, 4.238)])[0, 1]

    def raised(poly):
        """(d, q) の多角形を h だけ持ち上げた板"""
        p = np.array(poly, float)
        P, N = sh.pos(p), sh.nor(p)
        top = P + N * h
        soup.polygon(top, N.mean(0), None, "white")
        c = P.mean(0)
        for i in range(len(p)):
            j = (i + 1) % len(p)
            n = np.cross(P[j] - P[i], N[i])
            n = n * np.sign(n @ (.5 * (P[i] + P[j]) - c))
            soup.quads(np.array([P[i], P[j]]), top[[i, j]], unit(n), None, "white")
    m = .5 * (q0 + q1)
    raised([(d0, q0), (d1, q0), (d1, m), (d0, m)])
    raised([(d0, m), (d1, m), (d1, q1), (d0, q1)])
    for a, s in ((d1, 1), (d0, -1)):
        raised([(a, q0), (a + s * .52, q0), (a + s * .60, .5 * (q0 + q2)), (a + s * .64, q2), (a + s * .16, q2), (a, q1)])
    for d in np.arange(d0 + .35, d1, .98):                     # 金具
        q = np.array([[d, .5 * (m + q1)]])
        n = sh.nor(q)[0]
        box(soup, sh.pos(q)[0] + n * (h + .006), [[1, 0, 0], n, np.cross([1, 0, 0], n)], (.045, .008, .028), "alu", .003)


def patch(sh, quad, off, n=6):
    """側面の四角形 (d, z) を面に沿う格子点にする"""
    a, b, c, d = [np.array(q, float) for q in quad]
    u, v = np.linspace(0, 1, n)[:, None, None], np.linspace(0, 1, n)[None, :, None]
    G = (a * (1 - u) + b * u) * (1 - v) + (d * (1 - u) + c * u) * v
    q = sh.side(G.reshape(-1, 2))
    return (sh.pos(q) + sh.nor(q) * off).reshape(n, n, 3)


def one_side(sh, right):
    """先頭車の片側だけにある小窓、ルーバー、金具（左側面の座標で作る）"""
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
            louver(sh, s, q)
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
    """屋根の左半分（左右対称）"""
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
    # 冷房の格子 [写真]: 中央は前後方向の柱で 4 つに分かれた細い横羽根、両わきは粗い縦の格子（前後 2 列）
    ye = S.ROOF_PANEL_Y - .025
    for _a0, a1, a2 in S.ACS:
        a, b = (a1 + .02, a2) if a2 > a1 else (a2, a1 - .02)
        a, b = a + .004, b - .004
        for y0, y1 in ((0, .032), (.335, .365), (.680, .715), (.735, .780), (ye - .040, ye)):
            slab(a, b, y0, y1, -.030, -.001, "ac_frame", 2)
        for d0, d1 in ((a, a + .030), (b - .030, b)):
            slab(d0, d1, 0, ye, -.030, -.002, "ac_frame", 8)
        n = 13
        for y0, y1 in ((.032, .335), (.365, .680)):
            for k in range(n):
                d = a + .046 + (b - a - .092) * k / (n - 1)
                slab(d - .022, d + .022, y0, y1, -.024, -.012, "grille", 2)
        m = .5 * (a + b)
        slab(m - .022, m + .022, .780, ye - .040, -.030, -.004, "ac_frame", 3)
        for y in np.linspace(.780, ye - .040, 9)[1:-1]:
            slab(a + .030, b - .030, y - .008, y + .008, -.030, -.006, "ac_frame", 2)
    for f, e, _s in S.ENDS:
        if S.HEAD:                                             # 検電アンテナ: くぼみの中央を前後に通る棒
            d0, d1, _y = S.H_ANT
            q = sh.top([(f(d0 + .05), 0), (f(d0 + .09), 0), (f(d1 - .09), 0), (f(d1 - .05), 0)])
            P, N = sh.pos(q), sh.nor(q)
            P[:, 1] = 0
            tube(soup, P + N * np.array([-.055, .030, .030, -.055])[:, None], .013, "insulator", 10)
            for (b0, b1, w), us, ys in ((S.H_LIDS[0], 3, (.09, .36)), (S.H_LIDS[1], 4, (.30, .44))):
                for u in np.linspace(b0 + .10, b1 - .10, us):
                    for y in ys:
                        bolts(sh, soup, sh.top([(f(u), y)]), .008, "bolt", .004)
        elif e.get("lid"):                                     # 四角いふたのねじ
            b0, b1, w = S.E_LID
            q = [(f(b0 + .05 + (b1 - b0 - .1) * k / 6), w - .045) for k in range(7)] + [(f(u), y) for u in (b0 + .05, b1 - .05) for y in (.10, .34, .58)]
            for p in q:
                bolts(sh, soup, sh.top([p]), .007, "bolt", .004, 6)
        elif not e.get("panta"):                               # 屋根板の継ぎ目のねじ
            b, y = S.E_PLATE
            for p in [(b - .03, v) for v in (.10, .30, .55, 1.05)] + [(b - .20 - .32 * k, y + .03) for k in range(4)]:
                bolts(sh, soup, sh.top([(f(p[0]), p[1])]), .007, "bolt", .004, 6)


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
GANG_OUT, GANG_D = .20, .188                              # 幌の幅と張り出し（連結した状態。連結面は車体の端から .20）


def end(sh, soup, full, cut):
    """東京方を向いた車端の部品。cut = 屋根のくぼみに合わせて妻板の上を切る形（"" なし、"Pantograph" 落とし込み、"Cable" 円いくぼみ）"""
    pit = cut == "Pantograph"
    xe = X(S.D_END)
    z0 = 1.115
    o = outline(sh, .012, z0)
    hw, g0, g1 = GANG
    # 妻板（貫通口を抜いた半分）
    top, yp = o, -1
    if cut:
        if pit:
            yp, zp = S.E_PIT[1], S.E_PIT[2] + .06
            low = [(0, zp), (yp, zp)]
        else:
            bc, r0, r1, _b = S.E_WELL
            yp, yb = [math.sqrt(r * r - (S.B_END - bc) ** 2) for r in (r0, r1)]
            low = [(0, S.E_PIT[2]), (yb, S.E_PIT[2])]
        k = o[:, 0] > yp
        top = np.vstack([low + [(yp, np.interp(yp, o[:np.argmax(k) + 1, 0], o[:np.argmax(k) + 1, 1]))], o[k]])
    path = np.vstack([top, [(o[-1, 0], z0), (0, z0), (0, g0), (hw, g0), (hw, g1), (0, g1)]])
    soup.polygon(np.c_[np.full(len(path), xe + .012), path], [-1, 0, 0], None, "end_white")
    r0, r1 = outline(sh, 0, z0), outline(sh, .012, z0)
    m = min(len(r0), len(r1))
    k = r0[:m, 0] > yp
    soup.quads(np.c_[np.full(k.sum(), xe), r0[:m][k]], np.c_[np.full(k.sum(), xe + .012), r1[:m][k]], [-1, 0, 0], None, "end_white")
    f = lambda y, z, h=0.0: np.array([xe + .012 - h, y, z])
    ax = np.eye(3)
    # 継ぎ目と黄色い帯
    ln = lambda s, y0, z0_, y1, z1_, w=.0035: s.quads(np.array([f(y0 - (w if y0 == y1 else 0), z0_ - (0 if y0 == y1 else w), .001), f(y1 - (w if y0 == y1 else 0), z1_ - (0 if y0 == y1 else w), .001)]),
                                                      np.array([f(y0 + (w if y0 == y1 else 0), z0_ + (0 if y0 == y1 else w), .001), f(y1 + (w if y0 == y1 else 0), z1_ + (0 if y0 == y1 else w), .001)]), [-1, 0, 0], None, "gap")
    ln(soup, 0, 3.700, 1.62, 3.700)
    ln(soup, .50, 3.700, .50, 3.95 if pit else 4.18 if cut else 4.40)
    yq = np.linspace(yp if cut and not pit else 0, 1.02, 14)
    zt = np.full(14, zp) if pit else np.interp(yq, o[:, 0], o[:, 1])
    soup.quads(np.c_[np.full(14, xe + .010), yq, zt - .004], np.c_[np.full(14, xe + .010), yq, zt - .055], [-1, 0, 0], None, "yellow")
    for y, z in [(.50, 3.80), (.50, 3.95)] + ([] if pit else [(.50, 4.12)] if cut else [(.50, 4.12), (.50, 4.30)]) + [(y, 3.725) for y in (.18, .62, .95, 1.3)]:
        disc(soup, f(y, z), [-1, 0, 0], .011, "bolt", 8, .006, .002)
    # 貫通口: ゴムの幌、枠、奥の扉
    ring = lambda off, r, n=8: (lambda q: q[q[:, 0] >= -1e-9])(rrect(-hw - off, hw + off, g0 - off, g1 + off, r, n))

    def loop(off, r, xx):
        q = rrect(-hw - off, hw + off, g0 - off, g1 + off, r, 8)
        return np.c_[np.full(len(q), xx), q]
    g = GANG_D
    prof = [(GANG_OUT, .17, 0.0), (GANG_OUT, .17, .28 * g), (GANG_OUT - .02, .16, .45 * g), (GANG_OUT, .17, .64 * g), (GANG_OUT - .02, .16, g - .02), (GANG_OUT - .05, .14, g),
            (GANG_OUT - .10, .10, g), (GANG_OUT - .13, .08, g - .02), (GANG_OUT - .13, .08, .02)]
    L = [loop(a, r, xe + .012 - h) for a, r, h in prof]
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
    # 外幌の板。塗り分けが車体から続く。継ぎ目は、外から見て左の車両の板に 1 本だけ [写真]
    q = np.linspace(0, 1, 2400)
    pt = np.stack([np.full(2400, S.D_END), q], 1)
    P, A = sh.pos(pt), sh.arc(pt)
    lo, hi = A[np.where(P[:, 2] >= 1.35)[0][-1]], A[np.where(P[:, 1] >= 1.40)[0][0]]
    cut = [np.interp(-body.band_z(S.D_END, k), -P[:, 2][P[:, 1] > 1.5], A[P[:, 1] > 1.5]) for k in (0, 1)]
    zg = np.interp(-3.70, -P[:, 2][P[:, 1] > 1.2], A[P[:, 1] > 1.2])
    zj = np.interp(-2.826, -P[:, 2][P[:, 1] > 1.2], A[P[:, 1] > 1.2])
    qq = np.stack([np.full(2, S.D_END), np.interp([zj - .010, zj + .010], A, q)], 1)
    p, n = sh.pos(qq) - sh.nor(qq) * .0105, sh.nor(qq)
    full.quads(p, p + [-.186, 0, 0], n, None, "gap")
    for a, c in ((hi, zg - .02), (zg + .03, lo)):
        br = [a] + [v for v in cut if a < v < c] + [c]
        for u, w in zip(br[:-1], br[1:]):
            m = max(4, int((w - u) / .06))
            s = np.linspace(u, w, m)
            qq = np.stack([np.full(m, S.D_END), np.interp(s, A, q)], 1)
            p, n = sh.pos(qq) - sh.nor(qq) * .012, sh.nor(qq)
            mid = .5 * (u + w)
            mat = "strip_white" if mid < cut[0] else "strip_band" if mid < cut[1] else "strip_blue"
            ex = np.array([-.186, 0, 0])
            soup.quads(p, p + ex, n, None, mat)
            soup.quads(p - n * .022, p - n * .022 + ex, -n, None, "hood")
            soup.quads(p + ex, p - n * .022 + ex, [-1, 0, 0], None, mat)
            r = p - n * .004 + ex + [.004, 0, 0]               # 車間の中央の黒いゴム
            soup.quads(r, r + [-.018, 0, 0], n, None, "hood")
        for s, sg in ((a, -1), (c, 1)):
            qq = np.array([[S.D_END, np.interp(s, A, q)]])
            p, n = sh.pos(qq)[0] - sh.nor(qq)[0] * .012, sh.nor(qq)[0]
            tn = np.cross(n, [1.0, 0, 0]) * sg
            tn = tn * (1 if tn[2] * -sg > 0 else -1)
            soup.quads(np.array([p, p + ex]), np.array([p - n * .022, p - n * .022 + ex]), tn, None, "hood")
    # 屋根肩と z = 3.70 の黒い覆い
    ya = np.linspace(.98, 1.405, 8)
    pt2 = sh.top(np.stack([ya * 0 + S.D_END, ya], 1))
    P2, N2 = sh.pos(pt2), sh.nor(pt2)
    soup.quads(P2 - N2 * .020, P2 - N2 * .020 + [-.20, 0, 0], N2, None, "hood")
    soup.quads(P2 - N2 * .150, P2 - N2 * .150 + [-.20, 0, 0], -N2, None, "hood")
    qg = sh.side([(S.D_END, 3.735), (S.D_END, 3.665)])
    P2, N2 = sh.pos(qg), sh.nor(qg)
    soup.quads(P2 + N2 * .004, P2 + N2 * .004 + [-.20, 0, 0], N2, None, "hood")
    # 裾の黒い箱と、車間に垂れるジャンパ線
    box(soup, (xe - .098, 1.44, 1.205), np.eye(3), (.098, .20, .150), "hood", .010)
    for i in range(5):
        y, zb = 1.47 - .075 * i, (.92, .74, .58, .45, .36)[i]
        tube(soup, [(xe + .03, y, zb + .20), (xe - .04, y, zb + .13), (xe - .10, y, zb + .055), (xe - .155, y, zb + .012), (xe - .20, y, zb)], .024, "cable", 7, False)
    # 床から下: 裾の裏、台枠、ジャンパ栓、下の短冊板
    e0 = S.D_END - .916
    g = np.linspace(e0, S.D_END, 6)
    zz = np.linspace(.275, z0, 8)
    for z_a, z_b in zip(zz[:-1], zz[1:]):
        a, c = sh.pos(sh.side(np.stack([g, g * 0 + z_a], 1)), -.03), sh.pos(sh.side(np.stack([g, g * 0 + z_b], 1)), -.03)
        soup.quads(a, c, [0, -1, 0], None, "under")
    for z_a, z_b in zip(zz[:-1], zz[1:]):
        q2 = sh.side([(S.D_END, z_a), (S.D_END, z_b)])
        soup.quads(sh.pos(q2), sh.pos(q2, -.03), [-1, 0, 0], None, "blue")
    y1 = 1.655
    soup.polygon(np.array([(X(e0), 0, z0), (xe + .012, 0, z0), (xe + .012, y1, z0), (X(e0), y1, z0)]), [0, 0, -1], None, "under")
    zq = np.linspace(.285, z0, 10)
    rim = sh.pos(sh.side(np.stack([zq * 0 + e0, zq], 1)), -.035)
    soup.polygon(np.vstack([[(X(e0), 0, .285)], rim, [(X(e0), 0, z0)]]), [-1, 0, 0], None, "under_dark")
    box(soup, (X(S.D_END - .46), .42, 1.02), ax, (.42, .05, .09), "under", .01)
    box(soup, (X(S.D_END - .126), .85, 1.045), ax, (.05, .72, .065), "under", .01)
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


def coupler(coll, M, xf):
    """密着連結器。xf = 連結面の x"""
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
def decal(sh, soup, name, d0, d1, z0, z1, right, flip=False, off=.002, n=(1, 1)):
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


def logo(sh, s, kind, right):
    """先頭車の後ろ扉の後方のマーク。トキはいつも先端を向く"""
    if kind == "toki":
        d0, d1, z0, z1 = S.LOGO_TOKI
        kx, kz = (d1 - d0) / 1287.0, (z1 - z0) / 709.0         # 写真 1 画素の大きさ
        gx, gz = lambda x: d1 - (x - 213) * kx, lambda y: z1 - (y - 87) * kz
        for n, org, k, flip in (("birds", T.BIRD_ORG, T.BIRD_K, not right), ("label_r" if right else "label_l", T.LAB_ORG, T.LAB_K, False)):
            w, h = T.RECT[n][2:]
            decal(sh, s, n, gx(org[0] + w / k), gx(org[0]), gz(org[1] + h / k), gz(org[1]), right, flip, .003, (6, 10))
        return
    d0, d1 = S.LOGO_MAX
    k = (d1 - d0) / 655.0                                      # 193〜848 画素
    w, h = T.RECT["max"][2:]
    zb = float(body.band_z(S.D_END, 0))
    y0, y1 = T.OLD_ORG[1], T.OLD_ORG[1] + h / T.OLD_K
    if right:                                                  # 右側面では M が後ろ寄り
        a, c = d1 + (193 - T.OLD_ORG[0]) * k - w / T.OLD_K * k, d1 + (193 - T.OLD_ORG[0]) * k
    else:
        a = d0 - (193 - T.OLD_ORG[0]) * k
        c = a + w / T.OLD_K * k
    decal(sh, s, "max", a, c, zb - (y1 - 445) * k, zb + (445 - y0) * k, right, False, .003, (6, 10))


def decals(sh, variant, second=False):
    """1 両分の標記。second = 16 両編成の 9〜16 号車"""
    s, unit = Soup(), "unit2" if second else "unit"
    for right in (False, True):
        put = lambda name, d0, d1, z0, z1, **k: decal(sh, s, name, d0, d1, z0, z1, right, **k)
        for d, z in S.NOSMOKE:
            put("nosmoke", d - .048, d + .048, z - .048, z + .048)
        put(f"number{S.NO + 8 * second}", *S.NUMBER)
        for d in S.CLOVER:
            put("green", d - .122, d + .122, 3.459 - .122, 3.459 + .122, n=(1, 3))
        for q in S.FLOORS:
            put("floors", *q)
        if S.HEAD:
            if (S.NO, right) != S.NO_LOGO:                     # 8 号車の海側は洗面所の小窓があるので、マークは無い
                logo(sh, s, S.VARIANTS[variant]["logo"], right)
            put("jr", 8.565, 8.733, 1.350, 1.433)
            put(unit, 8.089, 8.269, 2.452, 2.570, off=-.0225)      # 乗務員扉の窓の下寄り
            if right:                                          # 前面窓の編成番号（助士席側の上）
                g = np.linspace(0, 1, 5)
                a, b, c, e = np.array(S.SCREEN_NO)
                u0, v0, u1, v1 = T.rect_uv(unit)
                (P0, N, t0), (P1, _n, t1) = [(sh.pos(q, .0015) * [1, -1, 1], sh.nor(q) * [1, -1, 1], np.stack([u0 + (u1 - u0) * g, g * 0 + v], 1))
                                             for q, v in ((sh.top((p + (r - p) * g[:, None]) * [1, -1]), v) for p, r, v in ((a, b, v0), (e, c, v1)))]
                i, j = np.arange(4), np.arange(1, 5)
                for A, B, C, ta, tb, tc in ((P0[i], P0[j], P1[j], t0[i], t0[j], t1[j]), (P0[i], P1[j], P1[i], t0[i], t1[j], t1[i])):
                    s.add(np.stack([A, B, C], 1), np.stack([N[i], N[j], N[j]], 1), np.stack([ta, tb, tc], 1), "mark")
            for d in (7.027, 18.158):
                put("jack", d - .045, d + .045, .60, .667)
    return s


def plates(s):
    """妻面の銘板（車端の部品に含める）"""
    xe = X(S.D_END) + .012 - .002
    for n, y in (("plate_a", 1.20), ("plate_b", .82)):
        u0, v0, u1, v1 = T.rect_uv(n)
        q = np.array([(xe, y + .17, 1.13), (xe, y - .17, 1.13), (xe, y - .17, 1.29), (xe, y + .17, 1.29)])
        t = np.array([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
        i = np.array([[0, 1, 2], [0, 2, 3]])
        s.add(q[i], [-1, 0, 0], t[i], "mark")


def build(bl_, br_, variant):
    """1 両分の外装の部品 (soup)。bl_, br_ = 左右の body.Builder"""
    sh = bl_.sh
    sym, out = Soup(), Soup()
    wells(sh, sym, bl_)
    roof(sh, sym)
    if S.HEAD:
        lamps(sh, sym)
        plow(sh, sym)
        wiper(sh, out)
    out.merge(sym).merge(sym.mirrored())
    for b in (bl_, br_):
        s = Soup().merge(b.trim)
        side(sh, s, b)
        if S.HEAD:
            s.merge(one_side(sh, b.side == "R"))
        out.merge(s if b.side == "L" else s.mirrored())
    return out


def end_gear(sh, cut):
    """車端の部品。原点は車体の端の中心・レール上面で、-X を向く"""
    half, full = Soup(), Soup()
    end(sh, half, full, cut)
    plates(full)
    return half.merge(half.mirrored()).merge(full).moved([-X(S.D_END), 0, 0])
