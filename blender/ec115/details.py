"""側面と妻面の部品: 雨どい、縦どい、乗務員扉の手すり、札差し、車側灯、妻板、車間の幌、床下の台枠、標記。"""
import numpy as np

import front
import shell as H
import spec as S
from lib.shapes import EYE, box, disc, lathe, tube
from lib.soup import Patch, Soup, inside, rrect, unit


def gutter(s, skin, lite=False):
    """屋根の肩の雨どい。先頭車は前端が下へ曲がる。左側"""
    x0 = -9.735
    x1 = 9.735 if not skin.head else 10 - .985
    y, z = float(H.half(S.Z_GUTTER)), S.Z_GUTTER
    m = skin.paint([(6.0, z)])[0]
    prof = np.array([(y - .012, z - .030), (y + .022, z - .024), (y + .030, z - .010), (y + .030, z + .016), (y + .022, z + .016), (y + .018, z + .002), (y - .010, z + .004)])
    xs = [x0, x1]
    for a, b in zip(prof[:-1], prof[1:]):
        t = b - a
        n = unit([0, t[1], -t[0]])
        n *= np.sign(n[1] * (.5 * (a + b)[0] - y) + n[2] * (.5 * (a + b)[1] - z) + 1e-9)
        A = np.array([(x, *a) for x in xs])
        s.quads(A, A + [0, *t], np.repeat(n[None], 2, 0), None, m)
    s.polygon(np.array([(x1, *p) for p in prof]), [1, 0, 0], None, m)
    s.polygon(np.array([(x0, *p) for p in prof]), [-1, 0, 0], None, m)
    if skin.head and not lite:                               # 前端の水切り
        P, N = skin.sh.at((S.P0 + .985, z)), skin.sh.normal((S.P0 + .985, z))
        q = [P + N * .016 + [0, 0, -.004], skin.sh.at((S.P0 + .90, z - .045)) + N * .016, skin.sh.at((S.P0 + .79, z - .085)) + N * .012]
        tube(s, q, [.024, .016, .005], m, 8)


def side_fittings(s, skin):
    """乗務員扉の手すり、札差し、車側灯、縦どい。左側の座標"""
    sh, P0 = skin.sh, S.P0
    col = lambda d, z: skin.paint([(d + P0, z)])[0]
    if skin.head:
        c0, c1 = skin.w["crew"]
        for d in (c0 - .035, c1 + .035):                     # 乗務員扉の両脇
            pts = []
            for z in (1.42, 1.43, 1.75, 2.10, 2.66, 2.67):
                P, N = sh.at((d + P0, z)), sh.normal((d + P0, z))
                pts.append(P + N * (0 if z in (1.42, 2.67) else .045))
            tube(s, pts, .012, col(d, 2.2), 8)
            for z in (1.42, 2.05, 2.67):
                P, N = sh.at((d + P0, z)), sh.normal((d + P0, z))
                tube(s, [P, P + N * .045], .008, col(d, z), 6)
        P, N = sh.at((c1 - .06 + P0, 2.02), .022), sh.normal((c1 + P0, 2.02))
        disc(s, P, N, .022, "steel", 12, .006)
        tube(s, [P, P + N * .040, P + N * .045 + [.10, 0, -.012]], .009, "steel", 8)
        if skin.car == "Mc" and skin.side == "L":            # 戸袋窓との間に並ぶ小さなフック
            for z in (1.86, 2.16, 2.52, 2.88, 3.22):
                P, N = sh.at((c1 + .20 + P0, z)), sh.normal((c1 + .20 + P0, z))
                box(s, P + N * .010, EYE, (.040, .010, .006), col(2.1, z), .002)
                box(s, P + N * .010 + [0, 0, .035], EYE, (.040, .010, .006), col(2.1, z), .002)
                box(s, P + N * .024 + [-.03, 0, .010], EYE, (.006, .005, .030), col(2.1, z), .002)
    for d in (S.DOORS[0] - .98, S.DOORS[2] + .98):           # 号車札・種別札の差し
        for a, w in ((-.10, .075), (.09, .045)):
            z0, z1 = 2.985, 3.125
            P = lambda x, z: sh.at((d + a + x + P0, z)) + [0, .008, 0]
            m = col(d, 3.0)
            for q in ((P(-w, z1), P(-w, z0)), (P(-w, z0), P(w, z0)), (P(w, z0), P(w, z1))):
                c = .5 * (q[0] + q[1])
                h = np.abs(q[1] - q[0]) / 2
                box(s, c, EYE, (max(h[0], .007), .008, max(h[2], .007)), m, .002)
    for d, z, m in ((6.89, 3.065, "side_lamp"), (13.11, 2.78, "side_lamp_dark"), (13.11, 3.065, "side_lamp_dark")):
        P, N = sh.at((d + P0, z)), sh.normal((d + P0, z))    # 車側灯
        lathe(s, P, N, [(.034, 0), (.034, .014), (.028, .020)], col(d, z), 14)
        disc(s, P + N * .014, N, .028, m, 14, .008, .012)
    ends = (-1,) if skin.head else (-1, 1)
    for sg in ends:                                          # 妻の角の縦どい
        d = 19.72 if sg < 0 else .28
        q = [sh.at((d + P0, z)) + sh.normal((d + P0, z)) * .012 for z in (3.33, 3.0, 2.2, 1.85, 1.60, 1.38, 1.20, 1.03)]
        tube(s, q, .019, "pipe", 8)
        for z in (3.05, 2.4, 1.7, 1.15):
            box(s, sh.at((d + P0, z)) + [0, .012, 0], EYE, (.028, .014, .010), "pipe", .003)


def gable(s, sign, bare=False, lite=False):
    """妻板: 中央に貫通路。sign = +1 で +X 側の妻、-1 で -X 側"""
    x = sign * (10 - S.BODY_END)
    n = np.array([sign, 0, 0.0])
    half = H.SEC[::4] if not lite else H.SEC[::12]
    half = np.vstack([half, H.SEC[-1:]])
    o = np.vstack([half, (half * [-1, 1])[-2::-1]])
    way = rrect(-.42, .42, 1.21, 3.06, .05, 5)
    pt = Patch([-1.45, 1.45], [S.Z_BOT, S.Z_TOP], .001).line(o, True).line(way, True)
    uv, tri = pt.triangulate()
    c = uv[tri].mean(1)
    k = inside(o, c) & ~inside(way, c)
    q = uv[tri][k]
    s.add(np.stack([np.full(q.shape[:2], x), q[..., 0], q[..., 1]], -1), n, None, "end_wall")
    if lite:
        return
    P = lambda yz, xx: np.stack([np.full(len(yz), xx), yz[:, 0], yz[:, 1]], 1)
    # 貫通路の額と車間の幌（車両 1 両分。連結面まで）
    fr = rrect(-.50, .50, 1.13, 3.14, .06, 4)
    ring(s, fr, way, x + sign * .03, n, "end_wall")
    tube_ring(s, fr, x, x + sign * .03, "end_wall")
    for i in range(5):
        a, b, m = x + sign * (.03 + .044 * i), x + sign * (.03 + .044 * (i + .5)), x + sign * (.03 + .044 * (i + 1))
        lo, hi = rrect(-.505, .505, 1.12, 3.15, .07, 4), rrect(-.545, .545, 1.08, 3.19, .09, 4)
        for u, v, xa, xb in ((lo, hi, a, b), (hi, lo, b, m)):
            A, B = P(u, xa), P(v, xb)
            N = unit(np.cross(unit(np.roll(A, -1, 0) - np.roll(A, 1, 0)), B - A))
            N *= np.sign(np.einsum("ij,ij->i", N, A - A.mean(0)))[:, None]
            s.quads(A, B, N, None, "hood", True)
    tube_ring(s, way, x + sign * .25, x - sign * .09, "lining", False)
    for sg in (-1, 1):                                       # 昇降用の手すり、ジャンパ線の受け
        for z in (1.35, 1.75, 2.15, 2.55, 2.95) if sg > 0 else ():
            tube(s, [(x, sg * .72, z), (x + sign * .05, sg * .72, z), (x + sign * .05, sg * 1.02, z), (x, sg * 1.02, z)], .009, "end_wall", 6)
        box(s, (x + sign * .035, sg * .95, 1.16), EYE, (.035, .10, .06), "under", .008)
    for y in (-.98, -.80, .80, .98):                         # 車間のジャンパ線
        t = np.linspace(0, 1, 9)
        q = np.stack([x + sign * (.05 + .20 * t), np.full(9, y), 1.12 - .42 * np.sin(np.pi / 2 * t)], 1)
        tube(s, q, .022, "hose", 8)


def ring(s, outer, inner, x, n, mat):
    lo, hi = outer.min(0), outer.max(0)
    uv, tri = Patch([lo[0], hi[0]], [lo[1], hi[1]], .001).line(outer, True).line(inner, True).triangulate()
    c = uv[tri].mean(1)
    q = uv[tri][inside(outer, c) & ~inside(inner, c)]
    s.add(np.stack([np.full(q.shape[:2], x), q[..., 0], q[..., 1]], -1), n, None, mat)


def tube_ring(s, loop, x0, x1, mat, out=True):
    t = unit(np.roll(loop, -1, 0) - np.roll(loop, 1, 0))
    n = np.stack([0 * t[:, 0], t[:, 1], -t[:, 0]], 1) * (1 if out else -1)
    f = lambda x: np.stack([np.full(len(loop), x), loop[:, 0], loop[:, 1]], 1)
    s.quads(f(x0), f(x1), n, None, mat, True)


def rear_coupler(s, sign):
    """中間の連結器（連結面まで）"""
    t = Soup()
    front.coupler(t)
    for p, n, u, m in zip(t.P, t.N, t.T, t.M):
        k = p[..., 0].max(1) < 10 + 1e-6                     # 突き出た頭は相手に重なるので省く
        s.P.append(p[k] * ([sign, sign, 1])), s.N.append(n[k] * ([sign, sign, 1])), s.T.append(u[k]), s.M.append(m[k])


def underframe(s, car):
    """台枠の下面、横ばり、側ばりの内側"""
    x0, x1 = -9.74, 9.74 if car == "M" else 9.30
    z = 1.075
    s.add([[(x0, -1.37, z), (x1, -1.37, z), (x1, 1.37, z)], [(x0, -1.37, z), (x1, 1.37, z), (x0, 1.37, z)]], [0, 0, -1], None, "under")
    for sg in (-1, 1):                                       # 裾の内側
        s.add([[(x0, sg * 1.375, 1.025), (x1, sg * 1.375, 1.025), (x1, sg * 1.38, 1.09)], [(x0, sg * 1.375, 1.025), (x1, sg * 1.38, 1.09), (x0, sg * 1.38, 1.09)]], [0, -sg, 0], None, "under")
        s.add([[(x0, sg * 1.375, 1.025), (x1, sg * 1.375, 1.025), (x1, sg * 1.386, 1.025)], [(x0, sg * 1.375, 1.025), (x1, sg * 1.386, 1.025), (x0, sg * 1.386, 1.025)]], [0, 0, -1], None, "under")
    for x in np.arange(-9.2, 9.25, 1.15):
        box(s, (x, 0, 1.02), EYE, (.035, 1.33, .055), "under")
    for y in (-.45, .45):
        box(s, (.5 * (x0 + x1), y, 1.01), EYE, ((x1 - x0) / 2, .05, .065), "under")


# ---- 標記（透過画像の板） ---------------------------------------------------------------
def decals(skin_l, skin_r, variant, car, rect_uv):
    """車番、所属、ATS の標記、JR マーク、編成番号、注意札"""
    s = Soup()

    def on_side(sk, name, d, z, h, w=None):
        """側面に貼る。d = 中心、z = 中心の高さ、h = 高さ"""
        u0, v0, u1, v1, asp = rect_uv(name)
        w = w or h * asp
        n = 5
        zz = np.linspace(z - h / 2, z + h / 2, n)
        A = np.stack([np.full(n, d - w / 2 + S.P0), zz], 1)
        B = np.stack([np.full(n, d + w / 2 + S.P0), zz], 1)
        P0_, P1, N = sk.sh.at(A, -.0018), sk.sh.at(B, -.0018), sk.sh.normal(A)
        vv = v0 + (v1 - v0) * (zz - zz[0]) / h
        # 左側面は外から見て前が左、右側面は前が右
        ua, ub = (u0, u1) if sk.side == "L" else (u1, u0)
        q = Soup()
        i, j = np.arange(n - 1), np.arange(1, n)
        Ta, Tb = np.stack([np.full(n, ua), vv], 1), np.stack([np.full(n, ub), vv], 1)
        q.add(np.stack([P0_[i], P1[i], P1[j]], 1), np.stack([N[i], N[i], N[j]], 1), np.stack([Ta[i], Tb[i], Tb[j]], 1), "mark")
        q.add(np.stack([P0_[i], P1[j], P0_[j]], 1), np.stack([N[i], N[j], N[j]], 1), np.stack([Ta[i], Tb[j], Ta[j]], 1), "mark")
        s.merge(q if sk.side == "L" else q.mirrored())
    for sk in (skin_l, skin_r):
        num_d, depot_d = {("Mc", "L"): (7.75, 2.53), ("Mc", "R"): (17.6, 19.3), ("M", "L"): (7.75, .62), ("M", "R"): (17.2, 19.25)}.get((car, sk.side), (7.3, 19.2) if sk.side == "R" else (13.4, 19.2))
        on_side(sk, "number_" + car, num_d, 1.235, .098)
        on_side(sk, "depot_" + car, depot_d, 1.245, .135)
        for d in S.DOORS:
            on_side(sk, "caution", d, 1.145, .060)
        if car != "M":
            c0, c1 = sk.w["crew"]
            on_side(sk, "ps", c0 - .13, 1.80, .100)
            on_side(sk, "one" if car == "T" else "two", c0 - .10, 1.13, .085)
        if variant == "niigata1":                            # JR マーク: 1 次は大きく、2 次はルーバーの下、3 次は乗務員扉の後ろ
            on_side(sk, "jr", 13.55, 1.45, .50)
        elif variant == "niigata2":
            on_side(sk, "jr", 19.43, 2.10, .10)
        elif variant == "niigata3" and car != "M":
            on_side(sk, "jr", sk.w["crew"][1] + .17, 2.66, .10)
        on_side(sk, "jack", 12.64, 1.36, .150)
        on_side(sk, "priority", 18.6 if car != "T" else 13.855, 2.72, .20)
    if car != "M":                                           # 前面: 編成番号（助士側の窓の左上。内側から貼ってある）
        u0, v0, u1, v1, asp = rect_uv("unit")
        h = .075
        w = h * asp
        sh = front.SH
        y0, z = -1.19, 3.045
        n = 4
        yy = np.linspace(y0, y0 + w, n)
        lo = np.array([sh.at((y, z - h / 2), -.002 + .010) for y in yy])
        hi = np.array([sh.at((y, z + h / 2), -.002 + .010) for y in yy])
        N = np.array([sh.normal((y, z)) for y in yy])
        uu = u0 + (u1 - u0) * np.linspace(0, 1, n)
        i, j = np.arange(n - 1), np.arange(1, n)
        a, b = np.stack([uu, np.full(n, v0)], 1), np.stack([uu, np.full(n, v1)], 1)
        s.add(np.stack([lo[i], lo[j], hi[j]], 1), np.stack([N[i], N[j], N[j]], 1), np.stack([a[i], a[j], b[j]], 1), "mark")
        s.add(np.stack([lo[i], hi[j], hi[i]], 1), np.stack([N[i], N[j], N[i]], 1), np.stack([a[i], b[j], b[i]], 1), "mark")
    return s
