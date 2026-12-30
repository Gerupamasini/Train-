"""外装の部品: 灯具、ワイパー、排障器、握り棒、水切り、台車の空間、車端の部品と全周幌、マーク（E5 系・E6 系共通）。

位置はすべて車体の曲面 (surf.Shell) と spec.py の寸法から決まる。1 両分は fittings、どの車端にも付く部品は end_gear、
文字とマークは decals が作る。
"""
import math

import numpy as np

import spec as S
import textures as T
from lib import bl
from lib.shapes import EYE, UP, box, disc, grid, lathe, tube
from lib.soup import Soup, rrect, unit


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
def _bulb(soup, p, n, r, back):
    """プロジェクター形の前照灯: 銀の筒と、光るレンズ。p = ガラス面の点、n = 外向き"""
    c = p - n * back
    lathe(soup, c, n, [(r * 1.12, 0), (r * 1.12, .018), (r * 1.0, .022), (r * .92, .012)], "lamp_bezel", 28)
    lathe(soup, c, n, [(r * .92, .010), (r * .80, .022), (r * .45, .032), (0, .035)], "lens", 28)


def lamps(b, soup):
    """E5 系の前面窓の上の灯室: 黒い箱の中に前照灯 4 灯が並び、両端に尾灯"""
    sh = b.sh
    q = b.loops["glass_lamp"]
    P, B = sh.pos(q, -.006), sh.pos(q, -S.LAMP_BACK - .03)
    c = P.mean(0) * [1, 0, 1]
    soup.quads(P, B, unit((c - P) * [0, 1, 1] + [0, 1e-6, 0]), None, "lamp_house")
    pts = np.vstack([B, B[:1]])
    m = len(B) // 2
    for i in range(len(B) - 1):                                                              # 奥の板: 中心線から扇形に張る
        tri = np.array([c * [1, 0, 1] - sh.nor(q[[m]])[0] * [S.LAMP_BACK + .024, 0, S.LAMP_BACK + .024], pts[i], pts[i + 1]])
        soup.add(tri[None], [1, 0, .3], None, "lamp_house")
    n = unit(np.array([1.0, 0, .12]))
    for y, z in S.LAMPS:
        _bulb(soup, sh.pos(sh.front([(y, z)]))[0], n, S.LAMP_R, S.LAMP_BACK)
    for y, z, w, h in S.TAILS:
        p = sh.pos(sh.front([(y, z)]))[0] - n * .034
        box(soup, p, [n, [0, 1.0, 0], np.cross(n, [0, 1.0, 0])], (.008, w / 2, h / 2), "tail", .003)


def headlight(b, soup):
    """E6 系の頬の前照灯: 斜めのカバーガラスの奥に、上下 2 灯と、外側の縁に沿う尾灯"""
    sh, h = b.sh, S.HEADLIGHT
    q = sh.shift(b.loops["headlight"], .008)
    P, B = sh.pos(q, -.004), sh.pos(q, -h["back"])
    c = P.mean(0)
    n0 = unit(sh.nor(q).mean(0))
    B = P - n0 * ((P - c) @ n0 - ((P - c) @ n0).min() + h["back"] * .5)[:, None]       # 奥の板は平ら
    r = c - P
    soup.quads(P, B, unit(r - n0 * (r @ n0)[:, None]), None, "lamp_house", True)
    soup.polygon(B, n0, None, "lamp_house")
    ax = unit(np.array([1.0, .10, .10]))                                                     # 光軸はほぼ前向き
    ends = [sh.pos(sh.near([k]))[0] for k in h["lens"]]
    for p in ends:
        n = unit(n0 + ax * .8)
        _bulb(soup, p + n * .004, n, h["r"], h["back"] * .78)
    u = unit(ends[0] - ends[1])
    t = np.cross(n0, u)
    t = t if t[1] > 0 else -t
    a = np.linspace(-.05, 1.05, 9)[:, None]
    line = ends[1] + (ends[0] - ends[1]) * a + t * .098 - n0 * (h["back"] * .75)              # 尾灯の細い列 [推]
    for p in line:
        box(soup, p, [n0, t, u], (.006, .010, .036), "tail", .002)


def wipers(sh, soup):
    """左右のワイパー。根元の黒い軸から腕が上へ伸び、ブレードは止まった位置で縦"""
    w = S.WIPERS

    def on(d, y, h=0.0):
        q = sh.top([(d, abs(y))])
        g = np.array([1, 1.0 if y >= 0 else -1.0, 1])
        n = sh.nor(q)[0] * g
        return sh.pos(q)[0] * g + n * h, n
    (pd, py), (td, ty) = w["pivot"], w["tip"]
    for sg in w["side"]:
        p, n = on(pd, sg * py)
        t = unit(on(pd - .05, sg * py)[0] - on(pd + .05, sg * py)[0])
        s = np.cross(n, t)
        box(soup, p + n * .004, [t, s, n], (.034, .060, .005), "black_plastic", .004)
        lathe(soup, p, n, [(.040, .004), (.038, .034), (.030, .046), (.026, .070), (.014, .078), (0, .079)], "black_plastic", 20)
        k = np.linspace(0, 1, 14)
        loop = [p + s * (.030 + .055 * math.sin(math.pi * a)) + t * (.045 - .085 * a) + n * (.026 + .016 * math.sin(math.pi * a)) for a in k]
        tube(soup, loop, .0045, "black_plastic", 6)
        g = np.linspace(0, 1, 26)
        arm = np.array([on(pd + (td - pd) * .62 * a, sg * (py + (ty - py) * .62 * a), .056 - .018 * a)[0] for a in np.linspace(0, 1, 12)])
        tube(soup, arm, np.linspace(.015, .008, 12), "black_plastic", 8)
        d0, y0 = pd + (td - pd) * .26, py + (ty - py) * .26 - .030
        pn = [on(d0 + (td - d0) * a, sg * (y0 + (ty - y0) * a)) for a in g]
        P, N = np.array([a for a, _ in pn]), np.array([b_ for _, b_ in pn])
        tube(soup, P + N * (.018 + .010 * np.sin(np.pi * g))[:, None], .0072, "black_plastic", 6)
        e = unit(np.gradient(P, axis=0))
        sd = np.cross(N, e)
        for a in (1, -1):
            soup.quads(P + N * .018 + sd * .004 * a, P + N * .002 + sd * .0015 * a, sd * a, None, "rubber")
        for a in (3, 9, 16, 22):
            box(soup, P[a] + N[a] * .021, [e[a], sd[a], N[a]], (.030, .009, .008), "black_plastic", .003)
        m = int(np.argmin(np.linalg.norm(P - arm[-1], axis=1)))
        box(soup, .5 * (P[m] + N[m] * .030 + arm[-1]), [e[m], sd[m], N[m]], (.050, .016, .013), "black_plastic", .005)


def plow(b, soup):
    """排障器 [写真、厚みと奥は推]: 唇の切り欠きの奥から両脇へ下がる、浅い V 字の白い梁。車体と同じ色で、両脇にボルト穴が並ぶ"""
    y1, (z0, z1) = S.PLOW["y"], S.PLOW["z"]
    y = np.linspace(0, y1, 25)
    d = S.plow_d(y)
    k = np.linspace(0, 1, 7)
    t = np.clip((y - .80) / (y1 - .80), 0, 1)
    low = z0 + (z1 - .03 - z0) * t * t * (3 - 2 * t)                                    # 両端は外板の下端へせり上がって消える
    P = np.array([np.stack([X(d + .07 * a), y, low + (z1 - low) * a], 1) for a in k])
    w = np.linspace(.6, 1.6, 101)                                                        # 外板の外へ出る端は、すその内側へ寄せる
    lim = np.array([w[np.maximum(np.argmin(b.sh.h.inside(np.full(101, a), w, np.full(101, z1 + .02)) > .03) - 1, 0)] for a in d])
    P[..., 1] = np.minimum(P[..., 1], np.where(y > .8, np.maximum(lim, .8), 9.0))
    P[:, 0, 1] = 0
    grid(soup, P, "plow", np.array([1.0, .3, 0]))
    N = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)))
    N *= np.sign(N[..., :1].mean())
    b0 = P[0] - [.16, 0, 0]                                            # 梁の底の面と、奥の面
    soup.quads(P[0], b0, -UP, None, "plow")
    soup.quads(b0, np.stack([b0[:, 0], b0[:, 1], b0[:, 2] * 0 + z1], 1), -N[0], None, "under_dark")
    for c in (.45, .72):
        for e in (-.105, -.035, .035, .105):
            i = np.interp(c + e, y, np.arange(len(y)))
            p = np.array([np.interp(c + e, y, P[2, :, a]) for a in range(3)])
            disc(soup, p + N[2, int(round(i))] * .001, N[2, int(round(i))], .021, "under_dark", 14, .002, .002)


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


def side(sh, soup, b):
    st = S.STYLE
    drips = [(q["box"][0] - q["frame"] - .045, q["box"][1] + q["frame"] + .045, q["box"][3] + S.DRIP + q["frame"]) for q in st["doors"]]
    if S.HEAD:
        drips.append((S.CREW_DOOR[0] - .06, S.CREW_DOOR[1] + .06, S.CREW_DOOR[3] + S.DRIP))
    for d0, d1, z in drips:                                                                   # 水切り
        g = np.linspace(d0, d1, 7)
        strip(sh, soup, np.stack([g, g * 0 + z], 1), .012, .013, "drip")
    for q in st["doors"]:                                                                     # 敷居
        x0, x1, z0 = q["box"][:3]
        strip(sh, soup, [(x0 + .062, z0 - .010 - q["frame"]), (x1 - .062, z0 - .010 - q["frame"])], .012, .004, "alu")
    if S.HEAD:                                                                                # 乗務員扉の握り棒: くぼみの中に立つ
        for x0, x1, z0, z1 in S.CREW_SLOTS:
            z = np.linspace(z0 + .02, z1 - .02, 12)
            q = sh.side(np.stack([z * 0 + .5 * (x0 + x1), z], 1))
            tube(soup, sh.pos(q, -.018), .0115, "alu", 12)
            for a in (0, 5, -1):
                p, n = sh.pos(q[[a]], -.018)[0], sh.nor(q[[a]])[0]
                tube(soup, [p, p - n * .034], .007, "alu", 8)
    # 車側灯
    p, n, _, _ = frame(sh, sh.side([(st["lamp"], S.SIDE_LAMP_Z)]))
    lathe(soup, p, n, [(.036, 0), (.036, .006), (.030, .010)], "gasket", 20)
    lathe(soup, p, n, [(.029, .008), (.027, .016), (.017, .023), (0, .026)], "side_lamp", 20)
    z0, z1 = S.COVER_Z
    for x0, x1 in st["covers"]:                                                               # 点検ふたの四隅のボルト
        bolts(sh, soup, sh.side([(a, c) for a in (x0 + .045, x1 - .045) for c in (z0 + .040, z1 - .040)]), .011, h=.004)
    # 車体と床下カバーのすき間の縁の、細かく並ぶボルト [写真]
    for x0, x1, z0, z1 in b.gaps():
        g = b.rows(x0, x1)
        strip(sh, soup, np.stack([g, g * 0 + z1 + .008], 1), .012, .010, "alu")
        for p, n in zip(sh.pos(q_ := sh.side([(d, z0 - .020) for d in np.arange(x0 + .12, x1 - .05, .245)])), sh.nor(q_)):
            disc(soup, p, n, .010, "bolt", 6, .006)
    lou = lambda d: any(a - .10 < d < c + .10 for a, c in b.S["louvers"])
    for a in b.S["seams"]:
        for e in (-.055, .055):
            if not lou(a + e):
                bolts(sh, soup, sh.side([(a + e, z) for z in (.800, .340)]), .009, h=.003)


# ---- 台車の空間 -------------------------------------------------------------------
def wells(sh, soup, b):
    zc = 1.06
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
            e = sh.pos(sh.side(np.stack([z * 0 + d, z], 1)), -.10)
            o = sh.pos(sh.side(np.stack([z * 0 + d + s * .07, z], 1)), -.03)
            soup.polygon(np.vstack([[(X(d), 0, .22), (X(d), 1.2, .22)], e, [(X(d), 0, zc)]]), [s, 0, 0], None, "under_dark")
            soup.quads(e, o, [s, -1, 0], None, "under_dark")
            soup.polygon(np.array([e[-1], o[-1], [X(d), o[-1, 1], zc]]), [0, 0, -1], None, "under_dark")


# ---- 連結面 ----------------------------------------------------------------------
# 連結面までは 0.25 m [写真 060]。どの車端も同じ形にして、メッシュを共有する
GANG = (.40, 1.300, 3.130)                                 # 貫通口の半幅、下端、上端 [推]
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
    """全周幌。側面から屋根まで 1 色の板で、合わせ目へ向かって内へ巻き込む。この車が持つ半分（連結面まで）を作る"""
    z0, z1 = S.HOOD_Z
    xe, xf = X(S.D_END), X(S.LENGTH)
    o, N = outline(sh, 0, z0, n=500)
    k = o[:, 1] <= z1
    z = np.linspace(z0, z1, 26)
    y = np.interp(z, o[k][::-1, 1], o[k][::-1, 0])
    ny, nz = (np.interp(z, o[k][::-1, 1], N[k][::-1, i]) for i in (1, 2))
    n2 = unit(np.stack([ny, nz], 1))
    # 断面: 車体の縁の押さえ → 板 → 連結面で内へ巻き込む (x, 外板からの深さ)
    prof = [(xe, .000), (xe - .038, .000), (xe - .039, .010), (xe - .075, .010), (xe - .150, .014), (xe - .190, .022), (xe - .216, .040), (xe - .230, .068), (xf + .012, .110), (xf + .012, .170)]
    F = np.array([np.c_[np.full(len(z), a), np.stack([y, z], 1) - n2 * w] for a, w in prof])
    M = np.full(len(z) - 1, "hood", dtype=object)
    dx = np.diff(np.array(prof), axis=0)
    for i in range(len(prof) - 1):
        nn = unit(np.c_[np.full(len(z), dx[i, 1]), -n2 * dx[i, 0]])                           # 外と後ろを向く
        nn[:, 0] = -np.abs(nn[:, 0])
        a, b_ = np.arange(len(z) - 1), np.arange(1, len(z))
        for q in ((F[i][a], F[i][b_], F[i + 1][b_]), (F[i][a], F[i + 1][b_], F[i + 1][a])):
            soup.add(np.stack(q, 1), np.stack([nn[a], nn[b_], nn[b_]], 1), None, M)
    soup.quads(F[:-1, -1], F[1:, -1], UP, None, "hood")
    soup.quads(F[:-1, 0], F[1:, 0], -UP, None, "hood")
    q = sh.side(np.stack([np.full(12, S.D_END - .001), np.linspace(z0 + .08, z1 - .06, 12)], 1))
    for p, n in zip(sh.pos(q), sh.nor(q)):
        disc(soup, p + [-.020, 0, 0], n * [0, 1, 1], .007, "bolt", 8, .003)
    # 肩から上: 白い縁、その内側の黒いゴム
    k = o[:, 1] >= z1 - .01
    P, n2 = o[k][::4], unit(N[k][::4, 1:])
    R = [np.c_[np.full(len(P), a), P - n2 * w] for a, w in ((xe, .0), (xe - .070, .0), (xe - .070, .055), (xe - .160, .070), (xf, .062))]
    for i, (m, nn) in enumerate((("hood", 0), ("hood", 1), ("hood_in", 0), ("rubber", 0))):
        soup.quads(R[i], R[i + 1], [-1, 0, 0] if nn else np.c_[np.zeros(len(P)), n2], None, m)
    soup.quads(R[-1], np.c_[np.full(len(P), xf), P - n2 * .16], [-1, 0, 0], None, "rubber")
    # 内側
    r = [np.c_[np.full(len(o[::10]), a), o[::10] - unit(N[::10, 1:]) * .18] for a in (xe, xf + .012)]
    soup.quads(r[0], r[1], np.c_[np.zeros(len(r[0])), -unit(N[::10, 1:])], None, "hood_in")


def end(sh, soup, full):
    """妻面: 白い妻板、貫通口と内幌、床下の機器"""
    xe, z0 = X(S.D_END), S.HOOD_Z[0]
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


def end_gear(sh):
    """車端に付く部品すべて。原点 = 連結面の中心・レール上面、車両は +X 側にある"""
    half, full = Soup(), Soup()
    hood(sh, half)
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
    text = ("JR " if S.HEAD else "") + S.CAR["form"]
    w = T.MARK_W * len(text)
    for side in "LR":
        right = side == "R"
        for d, sg in st["plates"]:                                                          # 号車札と禁煙: 扉の脇
            a, b = sorted((d + sg * .070, d + sg * (.070 + S.CAR_NO_W)))
            decal(sh, s, f"no{no}", a, b, *S.CAR_NO_Z, right, n=(1, 3))
            c = d + sg * (.070 + S.CAR_NO_W + .075)
            decal(sh, s, "nosmoke", c - .048, c + .048, S.NOSMOKE_Z - .048, S.NOSMOKE_Z + .048, right, n=(1, 2))
        decal(sh, s, f"mark{no}", st["mark"], st["mark"] + w, *S.CAR_MARK_Z, right)
        if st["clover"]:                                                                    # グリーン車の四つ葉、グランクラスの銘
            c = st["clover"]
            z = S.CAR_NO_Z[1]
            if S.CLS == "gran":
                decal(sh, s, "gran", c - .22, c + .22, z - .16, z - .02, right, n=(1, 3))
            else:
                decal(sh, s, "clover", c - .130, c + .130, z - .30, z, right, n=(1, 5))
        if S.HEAD:
            x0, x1, z0, z1 = S.CREW_WIN[:4]
            decal(sh, s, "unit", x0 + .080, x1 - .080, z0 + .050, z0 + .105, right, off=-.0025)
        if st["logo"]:
            d0, d1 = st["logo"]
            decal(sh, s, "logo", d0, d1, *S.LOGO_Z, right, .0016, (2, 24))
    if S.HEAD:                                                                              # 前面窓の内側の編成番号（向かって左の上）
        u0, v0, u1, v1 = T.rect_uv("unit_front")
        yc, zc, w, h = S.UNIT_MARK
        Y, Z = np.meshgrid(np.linspace(-yc - w / 2, -yc + w / 2, 7), np.linspace(zc - h / 2, zc + h / 2, 3), indexing="ij")
        q = sh.front(np.stack([Y.ravel(), Z.ravel()], 1))
        P, N = (sh.pos(q) - sh.nor(q) * .0010) * [1, -1, 1], sh.nor(q) * [1, -1, 1]
        put(s, P, N, np.stack([u0 + (u1 - u0) * (1 - (Y.ravel() + yc + w / 2) / w), v0 + (v1 - v0) * (Z.ravel() - zc + h / 2) / h], 1), 6, 2)
    return s


def fittings(b):
    """1 両の外装の部品（車端の部品と屋根上の機器を除く）。b = 左の Builder"""
    sh, half = b.sh, Soup()
    side(sh, half, b)
    wells(sh, half, b)
    if S.HEAD:
        if S.LAMPS:
            lamps(b, half)
        if S.HEADLIGHT:
            headlight(b, half)
        plow(b, half)
    out = half.merge(half.mirrored())
    if S.HEAD:
        wipers(sh, out)
    return out
