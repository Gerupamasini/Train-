"""屋根上の機器: シングルアームパンタグラフ（E5 系 PS208、E6 系 PS209）と、その両脇の防音板。

上げた姿勢と畳んだ姿勢の 2 種類を作る。防音板の台形の輪郭は写真、前後の寸法と、枠・腕・集電舟の細かい寸法は推定。
座標は、原点 = 連結面の中心・レール上面、車両は +X 側（details.end_gear と同じ）。x がそのまま連結面からの距離になる。
"""
import numpy as np

import spec as S
from lib.shapes import EYE, UP, box, disc, lathe, tube
from lib.soup import unit, Soup

ARM = (1.42, 1.56)                                         # 下腕と上腕の長さ [推]
HEAD_W = .975                                              # 集電舟の半幅 [推]


def roof(sh):
    """|y| → 客室部分の屋根の高さ"""
    i = min(int(np.searchsorted(sh.d, 18.0)), len(sh.d) - 1)
    k = int(np.argmax(sh.G[i, :, 1]))
    return lambda y: np.interp(np.abs(y), sh.G[i, :k, 1], sh.G[i, :k, 2])


def patch(s, P, N, mat):
    """格子点の面。法線は点ごと"""
    i, j = [q.ravel() for q in np.mgrid[0:P.shape[0] - 1, 0:P.shape[1] - 1]]
    for t in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
        s.add(np.stack([P[i + u, j + v] for u, v in t], 1), np.stack([N[i + u, j + v] for u, v in t], 1), None, mat)


# ---- 碍子とパンタグラフ -------------------------------------------------------------
def insulator(s, p, h, r=.085, n=5):
    """ひだのある白い碍子（縦置き）"""
    prof = [(r * .55, 0.0)]
    for i in range(n):
        z = h * (i + .5) / n
        prof += [(r * .55, z - h * .30 / n), (r, z - h * .10 / n), (r, z + h * .06 / n), (r * .55, z + h * .30 / n)]
    prof += [(r * .55, h), (0, h)]
    lathe(s, p, UP, prof, "insulator", 14)


def beam(s, a, b, w0, w1, t0, t1, mat):
    """2 点を結ぶ、先細りの平たい腕。w = 半幅 (y)、t = 半厚"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    e = unit(b - a)
    n = unit(np.cross(e, [0, 1.0, 0]))
    q = np.linspace(0, 2 * np.pi, 17)[:-1] + np.pi / 16
    c = np.stack([np.sign(np.cos(q)) * np.abs(np.cos(q)) ** .5, np.sign(np.sin(q)) * np.abs(np.sin(q)) ** .5], 1)
    A, C = (p + np.outer(c[:, 0], [0, 1.0, 0]) * w + np.outer(c[:, 1], n) * t for p, w, t in ((a, w0, t0), (b, w1, t1)))
    N = unit(np.outer(np.cos(q), [0, 1.0, 0]) + np.outer(np.sin(q), n))
    s.quads(A, C, N, None, mat, True)
    s.polygon(A, -e, None, mat)
    s.polygon(C, e, None, mat)


def pose(up):
    """(下腕の軸, ひじ, 上腕の先) の (x, z)。集電舟の中心が x = PANTA"""
    p, h = np.array([S.PANTA - .12, S.Z_ROOF + .235]), np.array([S.PANTA, (S.Z_BOW if up else S.Z_ROOF + .60) - .115])
    d = np.linalg.norm(h - p)
    a = (ARM[0] ** 2 - ARM[1] ** 2 + d * d) / (2 * d)
    e = (h - p) / d
    n = np.array([e[1], -e[0]])
    return p, p + e * a + n * np.sqrt(ARM[0] ** 2 - a * a), h


def pantograph(up=True):
    s = Soup()
    p, e, h = pose(up)
    P3 = lambda q, y=0.0: np.array([q[0], y, q[1]])
    zf = S.Z_ROOF + .185                                   # 台枠
    for x in (-.55, .75):                                  # 碍子と台枠
        for y in (-.52, .52):
            insulator(s, (S.PANTA + x, y, S.Z_ROOF - .045), .205, .080, 4)
        box(s, (S.PANTA + x, 0, zf), EYE, (.045, .60, .024), "panta", .010)
    for y in (-.30, .30):
        box(s, (S.PANTA + .10, y, zf), EYE, (.72, .036, .024), "panta", .010)
    box(s, (S.PANTA + .40, 0, zf + .030), EYE, (.30, .16, .050), "panta_dark", .020)                # ばねと空気シリンダーの箱
    for y in (-.155, .155):
        box(s, (p[0], y, p[1] - .015), EYE, (.075, .026, .070), "panta_dark", .012)
    tube(s, [P3(p, -.21), P3(p, .21)], .042, "panta_dark", 16)
    beam(s, P3(p), P3(e), .082, .060, .050, .036, "panta")                                          # 下腕
    tube(s, [P3(p + [.16, -.035], .11), P3(e + [.075, -.055], .075)], .013, "panta_dark", 8)        # 釣合い棒
    tube(s, [P3(e, -.085), P3(e, .095)], .044, "panta_dark", 16)
    beam(s, P3(e), P3(h), .052, .032, .034, .022, "panta")                                          # 上腕
    tube(s, [P3(e + [-.02, .062], -.045), P3(h + [.03, .010], -.030)], .008, "panta_dark", 6)
    tube(s, [P3(h, -.30), P3(h, .30)], .024, "panta_dark", 12)                                      # 舟支え
    z = h[1] + .115
    for y in (-.27, .27):
        box(s, (h[0], y, h[1] + .042), EYE, (.052, .024, .046), "panta_dark", .012)
    k = np.linspace(-1, 1, 41)                                                                      # 集電舟: 端で下がる翼形の 1 本の舟
    dz = -.215 * np.clip((np.abs(k) - .62) / .38, 0, 1) ** 1.7
    c = np.stack([k * 0 + h[0], k * HEAD_W, z - .034 + dz], 1)
    w = np.interp(np.abs(k), [0, .62, .97, 1], [.046, .046, .024, .012])
    q = np.linspace(0, 2 * np.pi, 13)[:-1]
    R = np.stack([c + np.stack([w * np.cos(a), a * 0 * k, .40 * w * np.sin(a)], 1) for a in q], 1)
    for i in range(len(k) - 1):
        s.quads(R[i], R[i + 1], np.stack([np.cos(q), q * 0, 2 * np.sin(q)], 1), None, "panta", True)
    for i, g in ((0, -1), (-1, 1)):
        s.polygon(R[i], [0, g, 0], None, "panta")
    for y in np.arange(-5, 6) * .1:                                                                 # 分割されたすり板
        box(s, (h[0], y, z - .010), EYE, (.024, .0475, .010), "panta_dark", .003)
    x = S.PANTA - .55                                                                               # 導線と避雷器
    insulator(s, (x - .42, .34, S.Z_ROOF - .025), .30, .070, 6)
    lathe(s, (x - .42, .34, S.Z_ROOF + .275), UP, [(.045, 0), (.045, .03), (0, .035)], "panta_dark", 14)
    tube(s, [(x - .42, .34, S.Z_ROOF + .30), (x - .22, .32, S.Z_ROOF + .33), (x, .30, zf + .02)], .013, "cable", 8)
    insulator(s, (x - .42, -.30, S.Z_ROOF - .025), .20, .085, 4)
    tube(s, [(x - .42, -.30, S.Z_ROOF + .19), (x - .20, -.30, S.Z_ROOF + .24), (x, -.30, zf + .02)], .016, "cable", 8)
    box(s, (x - .66, -.30, S.Z_ROOF + .035), EYE, (.28, .13, .070), "roof_box", .025)               # 特高圧ケーブルの端の箱
    return s


def panels(sh):
    """パンタグラフの両脇に立つ台形の防音板。外の面はなめらかで、内側に支えの骨が並ぶ"""
    s, rz, D = Soup(), roof(sh), S.PANEL
    (b0, b1), (t0, t1), zt, y0, t = D["base"], D["top"], D["z"], D["y"], .022
    zb = float(rz(y0))
    lean = .055                                            # 上端は少し内へ倒れる
    Y = lambda z: y0 - lean * (z - zb) / (zt - zb)
    foot = lambda x: float(rz(y0)) - .03
    # 輪郭: 下の端から斜辺、丸い角、上辺
    o = [(b0, zb)]
    for (x, z), (u0, u1) in (((t0, zt), ((b0 - t0, zb - zt), (1, 0))), ((t1, zt), ((-1, 0), (b1 - t1, zb - zt)))):
        a, c = np.array([x, z]) + unit(np.array(u0, float)) * .22, np.array([x, z]) + unit(np.array(u1, float)) * .22
        k = np.linspace(0, 1, 9)[:, None]
        o += list(a * (1 - k) ** 2 + 2 * np.array([x, z]) * k * (1 - k) + c * k ** 2)
    o = np.array(o + [(b1, zb)])
    n = unit(np.array([0, 1.0, lean / (zt - zb)]))
    at = lambda off: np.stack([o[:, 0], [Y(z) + off for z in o[:, 1]], o[:, 1]], 1)
    A, B = at(0), at(-t)
    low = lambda P: np.vstack([P, [[b1, P[-1, 1], foot(b1)], [b0, P[0, 1], foot(b0)]]])
    s.polygon(low(A), n, None, "panel")
    s.polygon(low(B), -n, None, "panel")
    e = np.gradient(o, axis=0)
    s.quads(A, B, unit(np.stack([-e[:, 1], e[:, 0] * 0, e[:, 0]], 1)), None, "panel")
    for x in np.linspace(t0 + .12, t1 - .12, 6):                                                    # 内側の骨と控え
        q = [(x, Y(zb) - t, zb), (x, Y(zt - .12) - t, zt - .12), (x, Y(zt - .12) - t - .035, zt - .12), (x, y0 - .30, float(rz(y0 - .30)) - .01)]
        for g in (-1, 1):
            s.polygon(np.array(q) + [g * .010, 0, 0], [g, 0, 0], None, "panel")
        s.quads(np.array(q[2:]) - [.010, 0, 0], np.array(q[2:]) + [.010, 0, 0], unit([0, -1, .4]), None, "panel")
    for x in np.arange(b0 + .30, b1 - .2, .34):                                                     # 裾の留め具
        disc(s, (x, y0 + .001, zb + .055), n, .011, "bolt", 8, .006)
    for x in np.linspace(b0, b1, 5)[1:-1]:                                                          # 板の継ぎ目
        zz = np.array([zb + .01, np.interp(x, o[:, 0], o[:, 1]) - .01])
        p = np.stack([zz * 0 + x, [Y(z) for z in zz], zz], 1) + n * .0012
        s.quads(p - [.003, 0, 0], p + [.003, 0, 0], n, None, "seam")
    return s.merge(s.mirrored())
