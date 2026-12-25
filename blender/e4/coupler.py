"""先頭部の分割併合の装置: 左右に開く連結器カバー、開口の中の機器、前後に動く連結器。

動く部品は 3 つ（左右のカバーと連結器）で、build.py が別のオブジェクトとして置き、motion.py が動かす。
  cover()   左のカバー。原点は回転の中心。右は鏡像
  mouth()   車体の側: 開口の縁、外板の内側、奥の壁、機器の台（左半分）
  coupler() 密着連結器と、その上の電気連結器。原点は連結面の中心（レール上面の高さ）、+X が前
形は高崎駅で連結を待つ 8 号車の写真 2 枚から読み取った。奥の機器は見える範囲だけの略した形。
"""
import math

import numpy as np
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon
from scipy.interpolate import PchipInterpolator

import spec as S
from details import X, box, disc, lathe, tube
from mesh import Soup, unit

EYE = np.eye(3)
PIVOT = lambda: np.array([S.X_TIP - S.COVER_PIVOT[0], S.COVER_PIVOT[1], 0.0])


# ---- カバー ---------------------------------------------------------------------
def _grid(s, sh, d0, d1, v, u, off, mat, ymin=0.0):
    """外板の内側に平行な面（裏を向く）。d0(v)〜d1(v) を u の割合で分ける"""
    pt = np.stack([d0[:, None] + (d1 - d0)[:, None] * u, np.repeat(v[:, None], len(u), 1)], -1)
    P, N = sh.pos(pt, np.full(pt.shape[:2], -off)), -sh.nor(pt)
    P[..., 1] = np.maximum(P[..., 1], ymin)
    for i in range(len(v) - 1):
        for k in ((0, 0), (0, 1), (1, 1)), ((0, 0), (1, 1), (1, 0)):
            q = [(i + a, np.arange(len(u) - 1) + b) for a, b in k]
            s.add(np.stack([P[t] for t in q], 1), np.stack([N[t] for t in q], 1), None, mat)


def profile(sh, e, n=26):
    """カバーの中央の合わせ目 [(点, 法線)]。上の継ぎ目から先端を回って下の継ぎ目まで"""
    a, b = np.linspace(1, 0, n) ** 1.5 * e[0, 0], np.linspace(0, 1, n)[1:] ** 1.5 * e[-1, 0]
    pt = np.vstack([np.stack([a, a * 0], 1), np.stack([b, b * 0 + 1], 1)])
    P, N = sh.pos(pt), sh.nor(pt)
    N[:, 1] = 0
    return P, unit(N)


def cover(b):
    """左のカバー（回転の中心を原点とする）"""
    sh, s = b.sh, Soup().merge(b.cover)
    e, r, T = b.loops["cover_edge"], b.loops["mouth"], .024
    f = 2 if b.lite else 1
    sh.wall(s, e, r, 0, -T, "gasket", False)                          # 後ろの縁と、すき間の底になる帯
    sh.ring(s, e, sh.shift(e, .012 * _side(sh, e, r), False), -.012, "gap", False)
    v = np.linspace(0, 1, 40 // f + 1)
    _grid(s, sh, v * 0, np.interp(v, e[:, 1], e[:, 0]), v, np.linspace(0, 1, 14 // f + 1) ** 1.4, T, "under", .0125)
    # 合わせ目の枠: 幅 8 cm の板。写真では、左右に 1 本ずつボルトが見える
    P, N = profile(sh, e, 26 // f)
    y0, y1, w = .0024, .0125, .080
    A, B = P - N * .002, P - N * w
    at = lambda q, y: q * [1, 0, 1] + [0, y, 0]
    s.quads(at(A, y0), at(B, y0), [0, -1, 0], None, "cover_frame")
    s.quads(at(A, y1), at(B, y1), [0, 1, 0], None, "cover_frame")
    s.quads(at(B, y0), at(B, y1), -N, None, "cover_frame")
    if not b.lite:
        g = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        on = lambda t, k: np.array([np.interp(t, g, (P - N * k)[:, i]) for i in range(3)]) * [1, 0, 1] + [0, y0, 0]
        disc(s, on(.56 * g[-1], .044), [0, -1, 0], .014, "bolt", 12, .0015, .0006)
        # 内側の補強（前後方向の骨 2 本）
        for z in (1.02, 1.42):
            q = np.linspace(.12, .92, 9)
            pt = sh.side(np.stack([q * .56, q * 0 + z], 1))
            pt = pt[sh.pos(pt)[:, 1] > .16]
            a, n = sh.pos(pt, -T), sh.nor(pt)
            s.quads(a, a - n * .035, [0, 0, 1], None, "hood_frame")
            s.quads(a, a - n * .035, [0, 0, -1], None, "hood_frame")
            s.quads(a - n * .035 + [0, 0, .006], a - n * .035 - [0, 0, .006], -n, None, "hood_frame")
    return s.moved(-PIVOT())


def _side(sh, a, b):
    """curve a を shift したとき正の向きが b の側なら +1"""
    m = len(a) // 2
    q = sh.shift(a, .004, False)
    d = lambda c: np.linalg.norm(sh.pos(c[m:m + 1]) - sh.pos(b), axis=1).min()
    return 1 if d(q) < d(a) else -1


def cover_matrix(k, right=False):
    """カバーの置き方。k = 0 閉じる〜1 開く"""
    q = np.array(S.COVER_PATH)
    t = np.linspace(0, 1, len(q))
    a, dx, dy, dz = [np.interp(k, t, q[:, i]) for i in range(4)]
    p, g = PIVOT() + [dx, dy, dz], -1 if right else 1
    return Matrix.Translation((p[0], g * p[1], p[2])) @ Matrix.Rotation(math.radians(a) * g, 4, "Z")


def coupler_matrix(k):
    """連結器の置き方。k = 0 しまう〜1 出す"""
    return Matrix.Translation((S.X_TIP - S.COUPLE_FACE - S.COUPLE_STOW * (1 - k), 0, 0))


# ---- 車体の側 -------------------------------------------------------------------
def mouth(b):
    """開口の縁と中（左半分、車両の座標）"""
    sh, s = b.sh, Soup()
    e, r, D = b.loops["cover_edge"], b.loops["mouth"], S.MOUTH_END
    f = 2 if b.lite else 1
    sh.wall(s, r, e, 0, -.008, "gasket", False)
    v = np.linspace(0, 1, 40 // f + 1)
    _grid(s, sh, np.interp(v, r[:, 1], r[:, 0]), v * 0 + D, v, np.linspace(0, 1, 9 // f + 1), .008, "under_dark")
    # 下の縁の立ち上がり
    P, N = sh.pos(r, -.008) - [.010, 0, 0], sh.nor(r)
    w = np.where(r[:, 1] > .6, PchipInterpolator(*S.COVER_RIM)(np.minimum(P[:, 1], S.COVER_RIM[0][-1])), 0)
    k = np.where(w > .002)[0]
    A, B = P[k], (P - N * w[:, None])[k]
    B[-1, 1] = 0
    for g, x in ((1, 0.0), (-1, -.006)):
        s.quads(A + [x, 0, 0], B + [x, 0, 0], [g, 0, 0], None, "gasket")
    if not b.lite:
        tube(s, B - [.003, 0, 0], .0045, "hood_frame", 6, False)
    # 奥の壁
    pt = np.stack([v * 0 + D, v], 1)
    Q = sh.pos(pt, -.008)
    s.polygon(np.vstack([Q, [[X(D), 0, Q[-1, 2]]], [[X(D), 0, Q[0, 2]]]])[:-1], [1, 0, 0], None, "under_dark")
    # 台、側板、柱、上のはり
    B = lambda d, y, z, h, m, c=0.0: box(s, (X(d), y, z), EYE, h, m, c)
    B(1.30, .165, .800, (.48, .165, .012), "mouth")
    B(.80, .235, .790, (.030, .095, .024), "mouth", .004)
    B(1.36, .325, 1.18, (.42, .006, .38), "mouth")
    B(.945, .315, 1.21, (.022, .022, .42), "mouth", .004)
    B(.875, .23, 1.590, (.030, .23, .034), "mouth", .004)
    B(.900, .23, 1.548, (.075, .22, .006), "under")
    B(.885, .045, 1.665, (.050, .045, .045), "under", .004)
    B(.672, .048, 1.688, (.028, .048, .018), "ac_frame", .003)         # 開口の上の明るい箱
    B(1.05, .20, 1.505, (.12, .10, .008), "cover_frame", .003)
    B(.955, .275, 1.44, (.020, .020, .055), "under", .003)
    B(1.02, .296, 1.27, (.050, .020, .050), "under", .004)
    if not b.lite:
        a = np.linspace(-.5, 1.1, 9)                                  # 電気連結器を導く曲がった板
        q = np.stack([X(1.00) + .20 * np.cos(a), .06 + .20 * np.sin(a), a * 0 + 1.490], 1)
        o = np.stack([X(1.00) + .24 * np.cos(a), .06 + .24 * np.sin(a), a * 0 + 1.490], 1)
        for z, n in ((.005, 1), (-.005, -1)):
            s.quads(np.maximum(q, [-99, 0, 0]) + [0, 0, z], np.maximum(o, [-99, 0, 0]) + [0, 0, z], [0, 0, n], None, "bogie")
        s.quads(np.maximum(o, [-99, 0, 0]) + [0, 0, .005], np.maximum(o, [-99, 0, 0]) - [0, 0, .005], [1, 0, 0], None, "bogie")
        for y in (.20, .24, .28):
            tube(s, [(X(1.10), y, .86), (X(1.35), y, .84), (X(1.75), y - .03, .86)], .012, "conduit", 8)
    return s


# ---- 連結器 ---------------------------------------------------------------------
def _plate(s, outer, holes, x, mat):
    """x = 一定の平らな面（穴つき、前向き）"""
    loops = [np.asarray(q, float) for q in (outer, *holes)]
    p = np.concatenate(loops)
    P = np.stack([p[:, 0] * 0 + x, p[:, 0], p[:, 1]], 1)
    t = np.array(tessellate_polygon([[Vector((0, *v)) for v in q] for q in loops]))
    s.add(P[t], [1, 0, 0], None, mat)


def coupler(lite=False):
    s, z0, seg = Soup(), S.COUPLE_Z, 16 if lite else 32
    B = lambda x, y, z, h, m, c=0.0: box(s, (x, y, z), EYE, h, m, c)
    yc, rc, W = .083, .064, .165                                      # 円すいと穴の中心の y、穴の半径、頭の半幅
    # 頭: 上に切り欠き、下がとがった六角形。前から見て左（−y）に円すい、右（+y）に穴
    out = [(-W, .984), (0, .922), (W, .984), (W, 1.174), (.027, 1.174), (.022, 1.126), (-.026, 1.126), (-.029, 1.174), (-W, 1.174)]
    th = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    hole = np.stack([yc + rc * np.cos(th), z0 + rc * np.sin(th)], 1)
    c = np.array([0, 1.075])
    front = [c + (np.array(q) - c) * .968 for q in out]                # 角を落とす
    _plate(s, front, [hole], 0.0, "ac_frame")
    F, G = [np.array([(x, *q) for q in p + p[:1]]) for x, p in ((0.0, front), (-.008, [np.array(q) for q in out]))]
    n = np.stack([np.zeros(len(out)), *(np.roll(np.array(out), -1, 0) - np.array(out)).T], 1)
    n = unit(np.stack([n[:, 0], n[:, 2], -n[:, 1]], 1))                # 反時計回りの外形の外向き
    for i in range(len(out)):
        s.quads(F[[i, i + 1]], G[[i, i + 1]], n[i] + [1, 0, 0], None, "ac_frame")
        s.quads(G[[i, i + 1]], G[[i, i + 1]] - [.030, 0, 0], n[i], None, "ac_frame")
        s.quads(G[[i, i + 1]] - [.030, 0, 0], (G[[i, i + 1]] - [0, 0, c[1]]) * [1, .93, .93] + [-.27, 0, c[1]], n[i], None, "damper")
    lathe(s, (0, yc, z0), [1, 0, 0], [(rc, 0), (rc * .97, -.06), (rc * .72, -.165), (0, -.168)], "steel_dark", seg)
    r = [(.0630, 0), (.0615, .022), (.0555, .060), (.0450, .104), (.0330, .138), (.0200, .153), (0, .157)]
    lathe(s, (0, -yc, z0), [1, 0, 0], r, "ac_frame", seg)
    disc(s, (.118, -yc - .012, z0 + .038), unit([.75, -.15, .64]), .0125, "gap", 14, .0012)
    B(-.022, .030, z0 - .008, (.023, .050, .036), "bogie", .004)       # 円すいの付け根から穴の中へ伸びる錠の爪
    lathe(s, (0, 0, .945), [1, 0, 0], [(.021, 0), (.021, .003), (.012, .003), (.012, -.012), (0, -.012)], "gasket", 18)
    lathe(s, (0, 0, .945), [1, 0, 0], [(.030, 0), (.030, .002), (.021, .002)], "brass", 18)
    B(-.030, W + .020, 1.075, (.020, .018, .014), "ac_frame", .003)    # 右の解放てこ
    B(-.030, W + .034, 1.100, (.012, .006, .040), "ac_frame", .002)
    B(-.050, -W - .014, 1.090, (.030, .012, .018), "ac_frame", .003)
    # 胴と緩衝器
    B(-.41, 0, z0 - .010, (.13, .125, .105), "damper", .015)
    B(-.80, 0, z0 - .010, (.30, .085, .080), "steel_dark", .010)
    B(-1.02, 0, z0 - .010, (.10, .150, .125), "under", .012)
    # 電気連結器: 両車の筒（巻き取り式のふた）が向かい合って接する
    xr, zr, rr = -.060, 1.322, .058
    lathe(s, (xr, -.010, zr), [0, 1, 0], [(0, -.160), (rr, -.160), (rr, .160), (0, .160)], "bogie", seg)
    for y in (-.168, .152):
        lathe(s, (xr, y, zr), [0, 1, 0], [(0, 0), (rr + .003, 0), (rr + .003, .012), (0, .012)], "ac_frame" if y > 0 else "hood_frame", seg)
    B(-.082, .176, 1.325, (.055, .012, .076), "ac_frame", .004)        # 右端の明るい板
    B(-.018, 0, 1.250, (.012, .205, .0075), "ac_frame", .002)          # 筒の下の枠の棒
    B(-.29, 0, 1.250, (.26, .200, .005), "hood_frame")
    for g in (-1, 1):
        y = g * .226
        B(-.026, y, 1.212, (.010, .008, .050), "ac_frame", .002)
        B(-.34, y, 1.212, (.31, .005, .028), "hood_frame")
        B(-.40, g * .213, 1.166, (.36, .016, .006), "hood_frame")
        lathe(s, (-.045, g * .132, 1.243), [0, 0, -1], [(0, -.002), (.019, -.002), (.019, .012), (.012, .030), (.012, .050), (.004, .062), (0, .062)][::1], "brake_disc", 16)
        B(-.72, g * .150, 1.232, (.10, .030, .040), "hood_frame", .004)  # 車体の側の案内
    B(-.050, 0, 1.166, (.030, .222, .006), "hood_frame")
    B(-.040, -.006, 1.205, (.016, .036, .020), "under", .003)
    B(-.27, 0, 1.325, (.145, .165, .066), "under", .010)
    for y in (-.02, .035, .090):                                      # 上の空気管の口
        lathe(s, (-.20, y, 1.390), [0, 0, 1], [(.017, 0), (.017, .030), (.013, .036), (.013, .052), (0, .052)], "brake_disc", 14)
        if not lite:
            tube(s, [(-.205, y, 1.432), (-.25, y, 1.452), (-.40, y + .01, 1.448), (-.60, y + .02, 1.40)], .011, "rubber", 8)
    lathe(s, (-.70, .185, 1.345), [1, 0, 0], [(0, 0), (.046, 0), (.046, .30), (.030, .315), (.018, .315), (.018, .43), (0, .43)], "damper", seg // 2)
    if not lite:                                                      # 左端のリンク
        tube(s, [(-.075, -.180, 1.322), (-.060, -.205, 1.322), (-.030, -.222, 1.300)], .008, "ac_frame", 8)
        q = np.linspace(0, 1.4 * np.pi, 12)
        tube(s, np.stack([-.120 + .024 * np.cos(q), q * 0 - .190, 1.378 + .024 * np.sin(q)], 1), .005, "hood_frame", 6)
        for y in np.linspace(-.13, .13, 5):
            disc(s, (-.14, y, 1.391), [0, 0, 1], .006, "bolt", 8, .003)
    return s
