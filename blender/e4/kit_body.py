"""印刷キット: 車体の前後、継ぎ輪、妻板、床下の前後。

外板の上の線（継ぎ目・窓・扉・灯具）は body.py の Builder がそのまま引く。ここでは線を受け取って、
三角形分割の代わりに、溝・開口・くぼみを彫る立体にする。
"""
import numpy as np

import body
import kit_geom as G
import kit_spec as Q
import spec as S
from kit_geom import add, both, box, common, cut, cyl, mirrored, prism, sweep
from mesh import Soup, resample, rrect, unit

MM = Q.MM


class Lines(body.Builder):
    """body.Builder の線だけを集める"""

    def __init__(self, form):
        self.sh = form.sh
        self.umax = float(self.sh.uv(np.array([[S.D_END, 0.0]]))[0, 0])
        self.skin, self.glass, self.trim = Soup(), Soup(), Soup()
        self.loops, self.regions = {}, []
        self.grooves, self.holes, self.panes, self.doors = [], [], [], []

    def border(self, pt, closed=True):
        return self.clip(self.sh.uv(pt))

    def region(self, *a, **k):
        pass

    def groove(self, pt, w=.006, depth=.010, mat="gap", closed=False, ends=None):
        self.grooves.append((np.asarray(pt, float), closed))

    def box_hole(self, loop, depth, mat="", floor=None):
        self.holes.append((loop, depth))

    def pane(self, loop, gmat, *a, **k):
        self.panes.append((loop, gmat))

    def door(self, bx, win, *a, **k):
        self.doors.append((bx, win))

    class _Pen:
        def line(self, *a):
            return self
    patch = _Pen()

    def collect(self):
        self.paint_lines()
        self.cover_seam()
        n = len(self.grooves)
        self.windscreen()
        self.headlight()
        del self.grooves[n:]                         # 窓と灯具の縁の細い線は部品の境目が代わりになる
        self.side_parts()
        return self


def merge(objs):
    objs = [o for o in objs if o is not None]
    return add(objs[0], *objs[1:]) if objs else None


# ---- 溝・くぼみ ------------------------------------------------------------------
def groove(F, pt, closed=False, w=Q.LINE_W, depth=Q.LINE_D):
    P, N = F.pos(pt), F.nor(pt)
    if not closed:                                   # 中心線で終わる線は、反対側まで少し延ばして鏡像とつなぐ
        for e, k in ((0, 1), (-1, -2)):
            if min(abs(pt[e, 1]), abs(pt[e, 1] - 1)) < 1e-9:
                m = np.array([1, -1, 1])
                a, b = (P[k] * m)[None], (N[k] * m)[None]
                f = lambda x, y: np.vstack([y, x]) if e == 0 else np.vstack([x, y])
                P, N = f(P, a), f(N, b)
    keep = np.r_[True, np.linalg.norm(np.diff(P, axis=0), axis=1) > .05]
    return sweep(P[keep], N[keep], w, .6, depth, closed)


def recess(F, loop, depth, minw=0.0, up=1.0):
    """面のくぼみ（小さな穴・表示器）"""
    P = F.pos(loop)
    fr, uv = G.frame(P, F.nor(loop).mean(0))
    w = np.ptp(uv, axis=0).min()
    if w < minw:
        uv = G.grow(uv, .5 * (minw - w))
    return prism(uv, fr, -depth, up)


def rib(F, d0, d1, z, w, out):
    """側面の細い張り出し"""
    d = np.linspace(d0, d1, 8)
    P, N = F.side(np.stack([d, d * 0 + z], 1))
    return sweep(P, N, w, out, .5)


def details(F, L):
    """外板に彫るもの・盛るもの。(左右共通に彫る, 左だけ, 右だけ（左の座標で）, 盛る)"""
    dig = [groove(F, p, c) for p, c in L.grooves]
    # カバー中央の合わせ目
    q = L.loops["cover"]
    for e, dm in ((0.0, q[0, 0]), (1.0, q[-1, 0])):
        d = np.linspace(.02, 1, 24) ** 2 * dm
        P = F.pos(np.stack([d, np.full(24, e)], 1)) * [1, 0, 1]
        N = F.nor(np.stack([d, np.full(24, e)], 1)) * [1, 0, 1]
        k = np.r_[True, np.linalg.norm(np.diff(P, axis=0), axis=1) > .05]
        dig.append(sweep(P[k], N[k], Q.LINE_W, .6, Q.LINE_D))
    for loop, depth in L.holes:
        dig.append(recess(F, loop, .45, .6))
    for loop, m in L.panes:
        if m.startswith("led"):
            dig.append(recess(F, loop, .3))
    rect = lambda w: L.sh.side(resample(np.array([(w[0], w[2]), (w[1], w[2]), (w[1], w[3]), (w[0], w[3])]), .1, True))
    left = [recess(F, rect(w), .35, .6) for w in S.LEFT_WINDOWS]
    right = [recess(F, rect(w), .35, .6) for w in S.RIGHT_WINDOWS]
    for a, b, c, d in [[np.array(p) for p in q] for q in S.LOUVERS]:          # 通風口。実車の 17 段を 6 段に
        for k in range(6):
            v = (k + .5) / 6
            ln = np.linspace(a + (d - a) * v, b + (c - b) * v, 6)
            P, N = F.side(ln)
            right.append(sweep(P, N, Q.LINE_W, .6, Q.LINE_D))
    up = [rib(F, x0, x1, z, .45, .40) for x0, x1, z in S.DRIPS]
    P, N = F.side([S.SIDE_LAMP])
    up.append(cyl(P[0], N[0], .5, -.6, .40, .32, 20))
    # 屋根の点検ふた
    lid = box(-MM(24.02), -MM(23.16), 0, MM(.84), 49, 53)
    up.append(common(lid, F.inner(-.30, 262.0, 282.0)))
    hinge = [rib(F, a, b, S.HINGE[2] - .012, .35, .22) for a, b in S.HINGE[:2]]
    return dig, left, right, up, hinge


def roof_cut(F):
    """屋根の波板と中央の浅い溝"""
    c = []
    for a, b in S.ROOF_GRID:
        for y in np.arange(0, MM(S.ROOF_Y) - .6, 1.1):
            c.append(box(-MM(b), -MM(a) + (.5 if a == S.ROOF_GRID[0][0] else 0), y - .25, y + .25, 48, 54))
    d0, d1 = S.ROOF_GRID[0][1] + .03, S.ROOF_GRID[1][0] - .03
    c.append(box(-MM(d1), -MM(d0), -.1, MM(.115), 48, 54))
    return cut(merge(c), F.inner(.35, 125.0, 245.0))


# ---- 開口 ----------------------------------------------------------------------
def loop_xz(b, grow=0.0):
    """(d0, d1, z0, z1, r) [m] → xz 面の角丸の輪 [mm]"""
    x0, x1, z0, z1, r = b
    g = grow
    return rrect(-MM(x1) - g, -MM(x0) + g, MM(z0) - g, MM(z1) + g, max(MM(r) + g, .2), 8)


def window_boxes():
    return ([(a, b, *S.WIN_UP_Z, S.WIN_R) for a, b in S.WINDOWS_UP], [(a, b, *S.WIN_LOW_Z, S.WIN_R) for a, b in S.WINDOWS_LOW])


DOORS = {"crew": (S.CREW_DOOR, S.CREW_WIN), "front": (S.DOOR_F, S.DOOR_F_WIN), "rear": (S.DOOR_R, S.DOOR_R_WIN)}


def screen_frame(F, L):
    """前面窓: 抜く方向の座標系と、輪郭"""
    half = L.loops["screen"]
    P = F.pos(half)
    full = np.vstack([P, P[-2:0:-1] * [1, -1, 1]])
    n = F.nor(half).mean(0) * [1, 0, 1]
    return G.frame(full, n)


def lamp_frame(F, L):
    """前照灯のくぼみ: 座標系、輪郭、底の深さ（座標系の軸方向）"""
    lp = L.loops["lamp"]
    fr, uv = G.frame(F.pos(lp), F.nor(lp).mean(0))
    h = (F.pos(lp) - fr[0]) @ fr[3]
    return fr, uv, h.min() - 1.3


AC = (MM(S.ROOF_AC[1] + .02), MM(S.ROOF_AC[2]), MM(S.ROOF_PANEL_Y - .02))     # 冷房の格子 d0, d1, 半幅
AC_Z = 49.7                                                                    # 格子をはめるくぼみの底


def wall_depth(F, L):
    """壁の厚みの分布: 基本 2 mm、補強の輪と前照灯の裏で厚くする"""
    fr, uv, floor = lamp_frame(F, L)
    c = fr[0]

    def off(P):
        P = P.reshape(-1, 3)
        d, z = -P[:, 0], P[:, 2]
        o = np.full(len(P), Q.WALL)
        zf = np.clip(z - Q.RIB_Z, 0, 1)
        for c0, h, w in Q.RIBS:
            o += h * np.clip(1 - (np.abs(d - c0) - w) / h, 0, 1) * zf
        r = np.linalg.norm(P * [1, 0, 1] + np.abs(P * [0, 1, 0]) - c, axis=1)
        t = np.clip((9.5 - r) / 4.0, 0, 1)
        return o + 1.9 * t * t * (3 - 2 * t)
    return lambda P: off(P).reshape(P.shape[:-1])


def chin():
    """先頭の中実部分。後ろの面は 45 度なので、鼻先を上に立てて印刷するとき支えがいらない"""
    d0, z0, zt = Q.WELL_F[0], 2.7, Q.CHIN_Z
    a = d0 + z0 + 5
    b = d0 + z0 - zt
    return prism([(-a, -5), (-b, zt), (-(b + 16), zt + 16), (5, zt + 16), (5, -5)], "XZ", -30, 30)


def taper(F, ds, offs):
    """深さが距離 ds ごとに offs と変わる立体"""
    return F.loft(F.rings(np.array(ds, float), lambda P: np.interp(-P[..., 0], ds, offs)))


def arch_poly(a):
    c = body.spline(np.array(a[1:-1]), .04)
    p = np.vstack([a[:1], c, a[-1:]])
    p = np.vstack([p, [(a[-1][0], -.3), (a[0][0], -.3)]])
    return np.stack([-MM(p[:, 0]), MM(p[:, 1])], 1)


def boss(d, z0, F):
    """側壁につながるねじ受け（左）。印刷で下を向く面は 45 度"""
    s = 1 if d < Q.SPLIT else -1
    y0, y1 = 10.4, 21.0
    p = [(-(d - 3 * s), y1), (-(d - 3 * s), y0), (-(d + 3 * s), y0), (-(d + 3 * s + s * (y1 - y0)), y1)]
    b = prism(p, "XY", z0, z0 + Q.BOSS_H)
    return common(b, F.inner(1.0))


def shell(F, L):
    """車体（分割する前）"""
    o = F.outer()
    ribs = [c + k for c, h, w in Q.RIBS for k in (-w - h, -w, w, w + h)]
    cav = F.inner(wall_depth(F, L), 9.0, Q.END + 5, 1.0, tuple(ribs))
    cut(cav, chin())
    cut(o, cav)
    # 屋根の格子の受け
    d0, d1, hy = AC
    zb = AC_Z - 1.8
    pad = prism([(-(d0 - 1.2 - 5), zb + 5), (-(d0 - 1.2), zb), (-(d1 + 1.2), zb), (-(d1 + 1.2), zb + 5)], "XZ", -hy - 1.6, hy + 1.6)
    add(o, common(pad, F.inner(1.0)))
    # ねじ受け
    for d in Q.SCREW_LOW:
        add(o, both(boss(d, Q.Z_BOT + Q.PLATE + .05, F)))
    for d in Q.SCREW_DECK:
        add(o, both(boss(d, Q.Z_DECK + Q.PLATE + .05, F)))
    # 台車の切り欠き、底の開口、妻板の座
    big = [prism(arch_poly(a), "XZ", -30, 30) for a in (S.ARCH_F, S.ARCH_R)]
    big += [box(-Q.END - 9, -60, -Q.OPEN_Y, Q.OPEN_Y, -5, Q.Z_BOT + Q.PLATE + .04), box(-Q.END - 9, -(Q.END - Q.CAP), -30, 30, 12.65, 60)]
    big.append(box(-d1, -d0, -hy, hy, AC_Z, 60))
    big.append(box(-45, -Q.WELL_F[0], -14.4, 14.4, -5, 6.2))        # 先頭の中実部分の後ろに残る薄い底（前の車輪に当たる）
    cut(o, *big)
    # 先頭の差し込み穴、排障器のねじと位置決め
    t, w = Q.TAB
    cut(o, box(-40, -(t - .3), -w - .2, w + .2, Q.Z_DECK - Q.FIT, Q.Z_DECK + Q.PLATE + Q.FIT))
    cut(o, cyl((-PLOW_SCREW, 0, 0), [0, 0, 1], Q.PILOT / 2, 0, 11.0, seg=20))
    for y in (-PLOW_PEG[1], PLOW_PEG[1]):
        cut(o, cyl((-PLOW_PEG[0], y, 0), [0, 0, 1], 1.0 + Q.FIT, 0, 6.6, seg=20))
    # 下穴
    for ds, z in ((Q.SCREW_LOW, Q.Z_BOT + Q.PLATE), (Q.SCREW_DECK, Q.Z_DECK + Q.PLATE)):
        for d in ds:
            for s in (-1, 1):
                cut(o, cyl((-d, s * Q.SCREW_Y, 0), [0, 0, 1], Q.PILOT / 2, z - 1, z + Q.BOSS_H - 1.2, seg=20))
    # 窓・扉・前面窓・前照灯
    side = []
    for row in window_boxes():
        side += [prism(loop_xz(b), "XZ", 12, 30) for b in row]
    side += [prism(loop_xz(b), "XZ", 12, 30) for b, _ in DOORS.values()]
    fr, uv, floor = lamp_frame(F, L)
    side.append(prism(uv, fr, floor, 8))
    for c in side:
        cut(o, mirrored(c), c)
    fr, uv = screen_frame(F, L)
    cut(o, prism(uv, fr, -11, 9))
    # 分割面と後端の、内側の角の面取り
    c, w = Q.SPLIT, Q.SPLIT_CH
    cut(o, cut(taper(F, [c - w, c, c + w], [Q.WALL, Q.WALL - w, Q.WALL]), F.inner(Q.WALL + .02, 120.0, 142.0)))
    c, w = Q.END - Q.CAP, Q.CAP_CH
    cut(o, common(taper(F, [c - w, c, c + 1], [Q.WALL, Q.WALL - w, Q.WALL - w]), box(-Q.END - 9, 0, -30, 30, 12.65, 60)))
    # 表面の細部
    dig, left, right, up, hinge = details(F, L)
    dig = merge(dig + [roof_cut(F)])
    left = merge(left)
    right = mirrored(merge(right))
    cut(o, mirrored(dig), dig, left, right)
    up = merge(up)
    add(o, mirrored(up), up, hinge[0], mirrored(hinge[1]))
    return o


PLOW_SCREW = MM(1.15)
PLOW_PEG = (MM(1.62), 6.2)


def halves(o):
    a = common(G.dup(o), box(-Q.SPLIT, 20, -40, 40, -20, 80))
    b = common(o, box(-Q.END - 20, -Q.SPLIT, -40, 40, -20, 80))
    return a, b


# ---- 継ぎ輪 --------------------------------------------------------------------
def strip_box(row, m=Q.FLANGE):
    """窓の帯の裏板の範囲 (d0, d1, z0, z1) [mm]"""
    return MM(row[0][0]) - m, MM(row[-1][1]) + m, MM(row[0][2]) - m, MM(row[0][3]) + m


def joiner(F):
    a, b = Q.WALL + Q.FIT, Q.WALL + Q.FIT + Q.JOIN_T
    d0, d1 = Q.SPLIT - Q.JOIN_F, Q.SPLIT + Q.JOIN_R
    st = tuple(np.arange(d0 - 1, d1 + 2, 1.0))
    o = F.inner(a, 105.0, 160.0, extra=st)
    cut(o, F.inner(b, 100.0, 165.0, extra=st))
    common(o, box(-d1, -d0, -40, 40, Q.JOIN_Z, 80))
    up, low = window_boxes()
    u, w = strip_box(up), strip_box(low)
    cut(o, box(-200, -(u[0] - .35), -40, 40, u[2] - .35, u[3] + .35), box(-200, -(w[0] - .35), -40, 40, 0, w[3] + .35))
    return o


# ---- 妻板 ----------------------------------------------------------------------
def end_wall(F):
    e, z0 = Q.END, 12.8
    o = F.loft(F.rings(np.array([e - Q.CAP, e]), 0.0))
    a, w = Q.WALL + Q.FIT, Q.CAP_CH
    add(o, taper(F, [e - Q.CAP - 1.8, e - Q.CAP - w, e - Q.CAP, e - Q.CAP + .3], [a, a, a - w, a - w]))        # 45 度で広げて、ふちの下に支えがいらないようにする
    # 外幌: 車体の輪郭に沿う短冊の列
    ds = np.array([e - .4, e + MM(.33)])
    band = cut(F.loft(F.rings(ds, .15)), F.loft(F.rings(ds + [-2, 2], 1.15)))
    zlo, ytop = MM(1.24), MM(1.40)
    cut(band, box(-400, 0, -40, 40, 0, zlo), box(-400, 0, -ytop, ytop, 40, 60))
    q = np.linspace(0, 1, 3000)
    A = F.pos(np.stack([np.full(3000, S.D_END), q], 1))
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(A, axis=0), axis=1))]
    i0, i1 = np.where(A[:, 1] >= ytop)[0][0], np.where(A[:, 2] >= zlo)[0][-1]
    n = 17
    for k in range(1, n):
        v = s[i0] + (s[i1] - s[i0]) * k / n
        i = int(np.searchsorted(s, v))
        N = F.nor(np.array([[S.D_END, q[i]]]))[0]
        fr = (A[i], unit(np.cross(N, [1.0, 0, 0])), np.array([-1.0, 0, 0]), N)
        c = prism([(-.23, .9), (.23, .9), (.23, 9), (-.23, 9)], fr, -3, 3)
        cut(band, mirrored(c), c)
    add(o, band)
    cut(o, box(-400, 0, -40, 40, -5, z0))
    # 貫通扉のくぼみ、幌をはめる浅い溝
    hw, g0, g1 = MM(.375), MM(1.285), MM(3.235)
    yz = lambda y0, y1, a, b, r: rrect(y0, y1, a, b, r, 8)
    x = -e
    g = Q.FIT
    ob = MM(.20)
    cut(o, prism(yz(-hw - ob - g, hw + ob + g, g0 - ob - g, g1 + ob + g, 1.9), "YZ", x - 9, x + .5))
    cut(o, prism(yz(-hw + .1, hw - .1, g0 + .1, g1 - .1, .3), "YZ", x - 9, x + 1.2))
    add(o, prism(yz(-1.3, 1.3, MM(2.05), MM(2.86), .5), "YZ", x + .8, x + 1.6))
    cut(o, prism(yz(-1.0, 1.0, MM(2.05) + .3, MM(2.86) - .3, .4), "YZ", x - 9, x + 1.4))
    # 点検ふた 2 枚、手掛け、配管、継ぎ目
    up = [prism(yz(-MM(1.22), -MM(.66), MM(a), MM(b), .5), "YZ", x - .35, x + .5) for a, b in ((1.33, 1.80), (1.83, 2.30))]
    up += [box(x - .55, x + .3, MM(y) - 1.0, MM(y) + 1.0, MM(z) - .25, MM(z) + .25) for y, z in ((.98, 3.10), (.98, 2.55), (.98, 1.95), (.98, 1.42), (-.98, 2.95), (-.98, 2.42))]
    up += [box(x - .5, x + .3, MM(1.30) - .3, MM(1.30) + .3, 14.6, MM(3.45)), box(x - .5, x + .3, MM(.62), MM(1.30), MM(3.45) - .3, MM(3.45) + .3)]
    up.append(cyl((x - .3, -MM(1.33), 0), [0, 0, 1], .6, MM(2.0), MM(2.9), seg=20))
    for u in up:
        add(o, u)
    cut(o, box(x - 1, x + Q.LINE_D, -17, 17, MM(3.70) - Q.LINE_W / 2, MM(3.70) + Q.LINE_W / 2))
    return o


# ---- 床下 ----------------------------------------------------------------------
def deck_edge(F, ds, arch):
    """台車の上の床の半幅: 下から差し込む間に通る高さすべてで、壁の内側に収まる値"""
    p = arch_poly(arch)[:-2]
    za = np.interp(ds, -p[:, 0], p[:, 1])
    za = np.where(ds < Q.WELL_F[0], np.maximum(Q.WELL_F[0] + 2.7 - ds, 5), za)
    R = F.rings(ds, Q.WALL)[:, :len(F.q)]
    out = []
    for r, z in zip(R, za):
        zz = np.linspace(min(max(z, 5.2), Q.Z_DECK), Q.Z_DECK + Q.PLATE, 12)
        i = np.argmax(r[:, 1])
        low = r[i:]                                  # 最大幅から下
        out.append(np.interp(zz, low[::-1, 2], low[::-1, 1]).min() if zz[-1] <= low[0, 2] else min(np.interp(zz[zz <= low[0, 2]], low[::-1, 2], low[::-1, 1]).min(), np.interp(zz, r[:i + 1][::-1, 2], r[:i + 1][::-1, 1])[-1]))
    return np.array(out) - Q.FIT - .1


def plate(ds, ys, z0, z1):
    p = np.vstack([np.stack([-ds, ys], 1), np.stack([-ds, -ys], 1)[::-1]])
    return prism(p, "XY", z0, z1)


def screw_hole(d, y, z0):
    """下からの皿ねじの通し穴"""
    r = Q.CSK / 2
    return [cyl((-d, y, z0), [0, 0, 1], Q.HOLE / 2, -1, 9, seg=28), cyl((-d, y, z0), [0, 0, 1], r + .5, -.5, r - Q.HOLE / 2 + .2, Q.HOLE / 2 - .2, 28)]


def chassis(F):
    """床下（分割した前後）"""
    zb, zd, t = Q.Z_BOT, Q.Z_DECK, Q.PLATE
    oy = Q.OPEN_Y - Q.FIT
    e = Q.END - .3
    f0, f1 = Q.WELL_F
    r0, r1 = Q.WELL_R
    w = Q.END_WALL
    ds = np.linspace(19.3, f1 - .5, 44)
    front = plate(ds, deck_edge(F, ds, S.ARCH_F), zd, zd + t)
    ds = np.linspace(r0 + 1.8, r1 - 2.0, 44)                        # 傾けて差し込むとき、車体の底の縁をかわす
    rear = plate(ds, deck_edge(F, ds, S.ARCH_R), zd, zd + t)
    k = Q.FIT
    c = Q.CH_SPLIT
    ya, yb = Q.RAIL_Y
    lo0, lo1 = Q.RAIL_LOW

    def rails(d0, d1, z0, z1):
        return [box(-d1, -d0, s * ya, s * yb, z0, z1) for s in (-1, 1)]
    # 前
    tip, tw = Q.TAB
    tab = prism([(-24, zd), (-24, zd + t), (-15.9, zd + t), (-tip, zd + 1.25), (-tip, zd)], "XZ", -tw, tw)
    add(front, tab, box(-(f1 + k + w), -(f1 - 2), -oy, oy, zd, zd + t), box(-(f1 + k + w), -(f1 + k), -oy, oy, zb, zd + t), box(-(c - .1), -(f1 + k), -oy, oy, zb, zb + t),
        *rails(26, lo0, zd + 1, Q.RAIL_TOP), *rails(f1 + k + .5, lo0, zb + 1, Q.RAIL_TOP), *rails(lo0 - 1, c - .1, zb + 1, Q.RAIL_TOP_WIN))
    # 後ろ
    add(rear, box(-(r0 + 3), -(r0 - k - w), -oy, oy, zd, zd + t), box(-(r0 - k), -(r0 - k - w), -oy, oy, zb, zd + t),
        box(-(r1 + k + w), -(r1 - 3.2), -oy, oy, zd, zd + t), box(-(r1 + k + w), -(r1 + k), -oy, oy, zb, zd + t),
        box(-(r0 - k), -c, -oy, oy, zb, zb + t), box(-e, -(r1 + k), -oy, oy, zb, zb + t),
        *rails(c, r0 - k - .5, zb + 1, Q.RAIL_TOP_WIN), *rails(lo1, r0 - k - .5, zb + 1, Q.RAIL_TOP), *rails(lo1, 285.5, zd + 1, Q.RAIL_TOP), *rails(r1 + k + .5, 285.5, zb + 1, Q.RAIL_TOP),
        box(-(c + 9), -(c - Q.LAP), -ya + .2, ya - .2, zb + t + .1, zb + t + 5.6), box(-(c + 9), -(c + .3), -ya - .5, ya + .5, zb + 1, zb + t + 5.6))
    # 連結器の受け
    add(rear, box(-286.4, -(r1 + k + 1), -4.6, 4.6, zb + 1, 15), box(-e, -286, -4.6, 4.6, zb + 1, 12.3))
    cut(rear, box(-400, -(Q.END - 12.5), -MM(.18) - k, MM(.18) + k, 9.95, 12.7))
    # 台車の軸（kit_bogie.pivot）のねじ受け
    for o, d in ((front, Q.BOGIES[0]), (rear, Q.BOGIES[1])):
        add(o, cyl((-d, 0, 0), [0, 0, 1], 3.4, zd + .5, zd + 6.5))                      # ねじ受けは床の上。床の下面は平らなので、支えを一度にはがせる
        cut(o, cyl((-d, 0, 0), [0, 0, 1], Q.PILOT / 2, 0, zd + 5.8, seg=20))
    # ねじ穴
    for d in Q.SCREW_LOW:
        for s in (-1, 1):
            cut(front if d < c else rear, *screw_hole(d, s * Q.SCREW_Y, zb))
    for d in Q.SCREW_DECK:
        for s in (-1, 1):
            cut(front if d < c else rear, *screw_hole(d, s * Q.SCREW_Y, zd))
    for x, y in Q.SCREW_LAP:
        for s in (-1, 1):
            cut(front, *screw_hole(c - x, s * y, zb))
            cut(rear, cyl((-(c - x), s * y, 0), [0, 0, 1], Q.PILOT / 2, zb, 20, seg=20))
    return front, rear
