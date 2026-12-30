"""車体の外板: 塗り分け、継ぎ目、扉、窓、台車の切り欠き、カバー下縁の口。

曲面 (surf.Shell) の上に、すべての境目を線として引いてから三角形に分ける。塗り分けも
窓も継ぎ目も三角形の辺になるので、どれだけ近づいてもぼやけない。
吸気口や小窓は左右で違うので、Builder は片側ずつ作る。どちらも左半分の座標で作り、右側は鏡像にする。
"""
import json
import os

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator

import hull
import spec as S
from lib.soup import Patch, Soup, inside, resample, round_corners, rrect, unit
from surf import SMEAN, Shell

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "shape.json")) as _f:
    SHAPE = json.load(_f)
SCREENS = ("led", "led_small")
GLASS = ("glass_side", "glass_cab") + SCREENS


def band_z(d, low=False):
    """帯の上端（low なら下端）の高さ。先端では E223 形と E224 形で少し違う。中間車では一定"""
    d = np.asarray(d, float) if S.HEAD else np.asarray(d, float) * 0 + 20.0
    return hull.band(d, S.FIRST, low)


def clip_line(P, a, b):
    """閉じた多角形 P の、線 a → b の左側だけを残す"""
    n = np.array([-(b - a)[1], (b - a)[0]])
    s = (P - a) @ n
    out = []
    for p, q, u, v in zip(P, np.roll(P, -1, 0), s, np.roll(s, -1)):
        if u >= 0:
            out.append(p)
        if u * v < 0:
            out.append(p + (q - p) * u / (u - v))
    return np.array(out)


def corner(P, deg=25.):
    """多角形の頂点のうち、折れ目の大きいもの"""
    a, b = unit(P - np.roll(P, 1, 0)), unit(np.roll(P, -1, 0) - P)
    return (a * b).sum(1) < np.cos(np.radians(deg))


def round_open(P, r):
    """開いた折れ線の、大きな折れ目だけを丸める"""
    Q = np.vstack([P, [[-1.0, P[-1, 1]], [-1.0, P[0, 1]]]])
    k = corner(Q)
    k[-2:] = k[0] = k[len(P) - 1] = False
    q = round_corners(Q, np.where(k, r, 1e-4), 5)
    q = q[q[:, 0] > 1e-4]
    return q[np.r_[True, np.linalg.norm(np.diff(q, axis=0), axis=1) > 1e-4]]


def spline(pts, step, closed=False):
    """点を通る滑らかな曲線を、等間隔 step の点列にする"""
    p = np.asarray(pts, float)
    if closed:
        p = np.vstack([p, p[:1]])
    t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1) ** .7)])
    f = CubicSpline(t, p, bc_type="periodic" if closed else "natural")
    q = f(np.linspace(0, t[-1], 60 * len(p)))
    a = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    n = max(3, int(np.ceil(a[-1] / step)))
    g = np.linspace(0, a[-1], n + 1)
    out = np.stack([np.interp(g, a, q[:, i]) for i in range(p.shape[1])], 1)
    return out[:-1] if closed else out


def grid_d(k):
    """格子の d の刻み。断面が変わる先頭部だけ細かくする"""
    rear = np.linspace(hull.END if S.HEAD else S.D0, S.D_END, int((30 if S.HEAD else 48) / k) + 1)
    return np.concatenate([np.linspace(0, 1, int(30 / k) + 1)[:-1] ** 2 * .6, np.arange(.6, hull.END, .048 * k), rear]) if S.HEAD else rear


def grid_q(sh, k, sag=.0005):
    """格子の q の刻み。ふだんは 4.5 cm おき、肩と裾の丸みでは面が曲面から sag 以上離れない細かさにする"""
    i = min(int(np.searchsorted(sh.d, 15.0)), len(sh.d) - 1)
    s, n = sh.s[i], sh.N[i]
    bend = np.arccos(np.clip((n[1:] * n[:-1]).sum(1), -1, 1)) / np.diff(s)               # 曲率 [1/m]
    bend = np.convolve(np.pad(bend, 6, "edge"), np.ones(13) / 13, "valid")
    c = np.concatenate([[0], np.cumsum(np.maximum(1 / .0455, np.sqrt(bend / (8 * sag))) / k * np.diff(s))])
    return np.interp(np.linspace(0, c[-1], int(np.ceil(c[-1])) + 1), c, sh.q)


class Builder:
    def __init__(self, side="L", k=1.0, shell=None):
        """選ばれている車両の片側。side = その車両自身の左 L・右 R。
        k = 曲面の格子の粗さ（1 = 詳細版、2 = 軽量版）。塗り分けや窓の線の細かさは変わらない"""
        self.sh = sh = shell or Shell()
        self.side, self.S = side, S.SIDES[side]
        self.stripe = S.VARIANTS[S.VARIANT]["stripe"]
        self.df = grid_d(k)
        us = np.unique(np.round(sh.uv(np.stack([self.df, self.df * 0], 1))[:, 0], 7))
        vs = grid_q(sh, k) * SMEAN
        self.patch = Patch(us, vs, .010 * k, float(sh.uv(np.array([[hull.END, 0.0]]))[0, 0]) if S.HEAD else us[0])      # 断面が一定の所は、横の格子線を必ず辺にする
        self.umin, self.umax = us[0], us[-1]
        self.regions, self.colors, self.edges = [], [], []
        self.skin, self.glass = Soup(), Soup()
        self.loops = {}

    # ---- 下請け -----------------------------------------------------------------
    def clip(self, uv):
        uv = np.array(uv, float)
        uv[:, 0], uv[:, 1] = np.clip(uv[:, 0], self.umin, self.umax), np.clip(uv[:, 1], 0, SMEAN)
        return uv

    def border(self, pt, closed=True):
        uv = self.clip(self.sh.uv(pt))
        self.patch.line(uv, closed)
        return uv

    def region(self, pt, what, closed=True):
        """境目を引き、内側の扱いを決める: "void" = 穴、("mat", 名前, 深さ)、("paint", 深さ)"""
        self.regions.append((self.border(pt, closed), what))

    def groove(self, pt, w=.006, depth=.010, mat="gap", closed=False, ends=None):
        """線に沿った溝（継ぎ目）"""
        sh = self.sh
        a, b = sh.shift(pt, w / 2, closed), sh.shift(pt, -w / 2, closed)
        if ends:                              # 中心線で終わる線は、端をきっちり中心線に乗せる
            for i, e in zip((0, -1), ends):
                if e is not None:
                    a[i, 1] = b[i, 1] = e
        if closed:
            self.region(b, "void")
            self.region(a, "keep")
        else:
            self.region(np.vstack([a, b[::-1]]), "void")
        sh.wall(self.skin, a, b, 0, -depth, mat, closed)
        sh.wall(self.skin, b, a, 0, -depth, mat, closed)
        sh.ring(self.skin, a, b, -depth, mat, closed)

    def pane(self, loop, gmat, frame=.020, depth=.010, fmat="gasket", reveal=.10, rmat="reveal", lip=.003):
        """ゴム（または金属）の枠つきの窓。loop は (d, q)"""
        sh = self.sh
        a, b, c = loop, sh.shift(loop, frame), sh.shift(loop, frame + .004)
        self.region(a, "void")
        self.region(b, ("mat", gmat, depth))
        sh.wall(self.skin, a, b, 0, -lip, fmat)
        sh.ring(self.skin, a, b, -lip, fmat)
        sh.wall(self.skin, b, c, -lip, -depth - .002, fmat)
        if reveal:
            sh.wall(self.skin, b, c, -depth - .004, -reveal, rmat)

    def box_hole(self, loop, depth, mat="under_dark", floor=None):
        """くぼみ（穴）"""
        sh = self.sh
        self.region(loop, "void")
        sh.wall(self.skin, loop, sh.shift(loop, .004), 0, -depth, mat)
        self.fill(self.skin, sh.pos(loop, -depth), sh.nor(loop).mean(0), floor or mat)

    @staticmethod
    def fill(soup, P, n, mat):
        soup.polygon(P, np.broadcast_to(unit(n), P.shape)[0], None, mat)

    def rr(self, x0, x1, z0, z1, r, n=6, step=.10):
        return self.sh.side(resample(rrect(x0, x1, z0, z1, r, n), step, True))

    def slot(self, x0, x1, z0, z1, depth, mat="gap"):
        """長い溝。奥の面も曲面に沿わせる"""
        d = self.rows(x0, x1)
        a, b = (self.sh.side(np.stack([d, np.full(len(d), z)], 1)) for z in (z1, z0))
        self.region(np.vstack([a, b[::-1]]), "void")
        for p, q in ((a, b), (b, a)):
            self.sh.wall(self.skin, p, q, 0, -depth, mat, False)
        self.sh.ring(self.skin, a, b, -depth, mat, False)

    def rows(self, d0, d1, step=.75):
        """d0〜d1 の点列。先頭部と屋根が上がる区間では格子と同じ細かさにする"""
        g = self.df[(self.df > d0 + .02) & (self.df < d1 - .02)]
        return np.concatenate([[d0], g, [d1]])

    # ---- 塗り分け ------------------------------------------------------------------
    def paint_lines(self):
        """白・帯・青の境。先端では帯が左右つながる"""
        sh = self.sh
        self.band = []
        if not S.HEAD:
            g = self.rows(S.D0, S.D_END)
            self.band = [self.border(sh.side(np.stack([g, band_z(g, i)], 1)), False) for i in (False, True)]
            self.edges += self.band
            return
        for i, q0 in ((False, 0.0), (True, 1.0)):
            t = np.linspace(0, .1, 4000)                                       # 帯の縁が中心線から離れ始める d
            z = sh.pos(np.stack([t, t * 0 + q0], 1))[:, 2]
            d0 = t[np.argmax(z < band_z(t, i) if i else z > band_z(t, i))]
            g = np.concatenate([d0 + np.linspace(0, 1, 90)[1:] ** 2 * (.6 - d0), self.rows(.6, S.D_END)[1:]])
            self.band.append(self.border(np.vstack([[(0, q0), (d0, q0)], sh.side(np.stack([g, band_z(g, i)], 1))]), False))
        self.edges += self.band

    def paint(self, c):
        out = np.full(len(c), "white", dtype=object)
        top, low = (np.interp(c[:, 0], b[:, 0], b[:, 1]) for b in self.band)
        out[c[:, 1] > top] = self.stripe
        out[c[:, 1] > low] = "blue"
        return out

    def walkway(self):
        """屋根の灰色の帯。左右 2 本が車端まで続き、端で横につながる"""
        (y0, y1), e1 = S.WALK_Y, S.D_END - .06
        e0 = S.WALK_D if S.HEAD else S.D0 + .06
        for a, b, y, what in ((e0, e1, y1, ("mat", "walk", 0.0)), (e0 + (0.0 if S.HEAD else .30), e1 - .30, y0, ("paint", 0.0))):
            g = self.rows(a, b)
            q = self.sh.top(np.stack([g, g * 0 + y], 1))
            e = lambda d, v: np.stack([np.full(5, d), np.linspace(0, v, 6)[:-1]], 1)
            self.region(np.vstack([e(a, q[0, 1]), q, e(b, q[-1, 1])[::-1]]), what, False)

    def split(self, loop):
        """帯の境目が横切るところに点を足す"""
        for e in self.edges:
            uv = self.sh.uv(loop)
            s = uv[:, 1] - np.interp(uv[:, 0], e[:, 0], e[:, 1])
            ok = (uv[:, 0] > e[0, 0]) & (uv[:, 0] < e[-1, 0])
            t = np.roll(s, -1)
            k = np.where((s * t < 0) & ok & np.roll(ok, -1))[0]
            f = (s[k] / (s[k] - t[k]))[:, None]
            loop = np.insert(loop, k + 1, loop[k] * (1 - f) + np.roll(loop, -1, 0)[k] * f, 0)
        return loop

    # ---- 先頭部 -------------------------------------------------------------------
    def cover_seam(self):
        """前頭カバーの継ぎ目（連結器を納めるカバー）。(y, z) 平面の閉曲線を曲面に投影する。形は E223 形、N 編成と J 編成の E224 形で違う。
        E223 形の写真で見えるのは真上から約 120 度まで。その下は、下まで見えている E224 形の線を同じ大きさに合わせてつなぐ"""
        a0 = np.array(SHAPE["cover_angle"])
        key = {"e223": "cover_radius", "e224": "cover_radius_n", "e224_100": "cover_radius_split"}[S.KIND]
        own, ref = (CubicSpline(a0, SHAPE[k], bc_type=((1, 0.0), (1, 0.0))) for k in (key, "cover_radius_n"))
        a = np.radians(np.linspace(0, 180, 121))
        r = own(a)
        if S.FIRST:
            t = np.clip((a - np.radians(98)) / np.radians(20), 0, 1)
            t = t * t * (3 - 2 * t)
            r = r * (1 - t) + ref(a) * float(own(np.radians(108)) / ref(np.radians(108))) * t
        c, m = SHAPE["cover_centre"]
        q = self.sh.front(np.stack([r * np.sin(a), c + r * np.cos(a) / m], 1))
        q[0, 1], q[-1, 1] = 0.0, 1.0
        self.loops["cover"] = q
        self.groove(q, .0050 if S.FIRST else .0110, .016, ends=(0.0, 1.0))
        if not S.FIRST:                                                        # E224 形は中央に細い線が通る [写真 P02〜P06]
            P = self.sh.pos(q)
            z = np.linspace(P[0, 2] - .012, P[-1, 2] + .012, 60)
            c = self.sh.front(np.stack([z * 0 + .0013, z], 1))
            self.region(np.vstack([[(0.0, 0.0), (c[0, 0], 0.0)], c, [(c[-1, 0], 1.0), (0.0, 1.0)]]), ("mat", "gap", .0015), False)

    def windscreen(self):
        """前面窓: 黒いゴム → 黒灰の枠（縦の柱と横の桟）→ 灯室の窓・正面の下の窓・左右の上下の横窓"""
        sh = self.sh
        a = np.radians(np.linspace(0, 180, 150))
        r = CubicSpline(SHAPE["window_angle"], SHAPE["window_radius"], bc_type=((1, 0.0), (1, 0.0)))(a)
        c, m = SHAPE["window_centre"]
        yz = lambda r: np.stack([r * np.sin(a), c + r * np.cos(a) / m], 1)
        out = sh.front(yz(r))
        out[0, 1] = out[-1, 1] = 0.0

        def ins(w):
            q = sh.shift(out, w, False)
            if sh.pos(q[:1])[0, 2] > sh.pos(out[:1])[0, 2]:                    # 上端が下がる側が内側
                q = sh.shift(out, -w, False)
            q[0, 1] = q[-1, 1] = 0.0
            return q
        g, e = ins(S.RIM), ins(S.RIM + .003)
        self.loops["screen"] = out
        self.region(out, "void", False)
        self.region(g, ("mat", "pillar", .003), False)
        sh.wall(self.skin, out, g, 0, -.002, "gasket", False)
        sh.ring(self.skin, out, g, -.002, "gasket", False)
        sh.wall(self.skin, g, e, -.002, -.0035, "gasket", False)
        P = sh.pos(e)[:, 1:]                                                   # 枠の内側の輪郭（正面図）。これを柱と桟の線で切り分ける
        bar = np.array(S.BAR)
        top = [(bar[i, 0], bar[i, 1]) for i in range(3)]
        low = [(bar[i, 0], bar[i, 2]) for i in range(3)]
        cuts = {"lamp": [(top[0], top[1]), S.PILLAR_TOP[0][::-1]], "main": [(low[1], low[0]), S.PILLAR_LOW[0][::-1]],
                "side_up": [(top[1], top[2]), S.PILLAR_TOP[1]], "side_low": [(low[2], low[1]), S.PILLAR_LOW[1]]}
        half = np.vstack([P, [[-1e-3, P[-1, 1]], [-1e-3, P[0, 1]]]])           # 中心線で閉じる
        for key, ls in cuts.items():
            q = half
            for l in ls:
                q = clip_line(q, *np.array(l))
            mid = key in ("lamp", "main")
            if mid:                                                            # 中心線をまたぐガラス: 右端の線だけを使う
                c0 = q[:, 0] <= 1e-6                                           # 中心線の上の点は続いて並ぶ。その次の点から始める
                k = np.where(c0 & ~np.roll(c0, -1))[0][0]
                q = np.roll(q, -k - 1, 0)
                q = q[q[:, 0] > 1e-6]
                q = np.vstack([[0, q[0, 1]], round_open(q, S.GLASS_R), [0, q[-1, 1]]])
            else:
                q = round_corners(q, np.where(corner(q), S.GLASS_R, 1e-4), 4)
                q = q[np.linalg.norm(q - np.roll(q, 1, 0), axis=1) > 1e-4]
            q = resample(q, .04, not mid)
            pt = sh.front(q)
            if mid:
                pt[0, 1] = pt[-1, 1] = 0.0
            self.loops["glass_" + key] = pt
            self.region(pt, ("mat", "glass_cab", .0015), not mid)
            sh.wall(self.skin, pt, sh.shift(pt, .002, not mid), -.0012, -.0032, "pillar_rim", not mid)
        # 桟の目地
        for z in S.BAR_JOINT:
            y = np.linspace(0, float(np.interp(z, P[::-1, 1][P[::-1, 0] > .7], P[::-1, 0][P[::-1, 0] > .7])) - .004, 40)
            self.groove(sh.front(np.stack([y, np.full(40, z)], 1)), .0035, .008, "gap", ends=(0.0, None))

    def cowl(self):
        """前面窓の上下の化粧板の継ぎ目"""
        sh = self.sh
        for pts in (S.COWL_LOW, S.COWL_TOP):
            p = spline(pts, .04)
            q = sh.top(p)
            self.groove(q, .003, .003, "seam", ends=(0.0, None))

    def mouth(self):
        """カバーの下縁の口と、台車までのスカートの下端。ここから下は抜き、排障器（details.plow）が付く"""
        sh = self.sh
        q = sh.near(spline(S.MOUTH, .03))
        q[0, 1] = 1.0
        q = np.vstack([q, sh.side(spline(S.FOOT, .05))])
        self.loops["mouth"] = q
        self.region(np.vstack([q, [[q[-1, 0], 1.0]]]), "void")
        sh.wall(self.skin, q, sh.shift(q, .01, False), 0, -.035, "blue", False)

    # ---- 側面 ----------------------------------------------------------------------
    def door(self, box, win, gap=.010, leaf=.0, frame=.0):
        """扉: （奥まった扉は丸い額縁 →）すき間 → 扉板 → 窓。leaf = 扉板の奥まり"""
        sh = self.sh
        x0, x1, z0, z1, r = box
        o = self.split(self.rr(x0, x1, z0, z1, r, 8, .12))
        a = o
        if frame:
            o = self.split(self.rr(x0 - frame, x1 + frame, z0 - frame, z1 + frame, r + frame, 8, .12))
            a = sh.shift(o, frame)
            n = len(o)
            P0, P1, N0 = sh.pos(o), sh.pos(a), sh.nor(o)
            inw, tx = unit(P1 - P0), sh.tex(o)
            ouv = self.clip(sh.uv(o))
            paint = self.paint(.5 * (ouv + np.roll(ouv, -1, 0)))
            ks = np.linspace(0, 1, 5)
            i, j = np.arange(n), (np.arange(n) + 1) % n
            for k0, k1 in zip(ks[:-1], ks[1:]):
                A, B = (P0 + (P1 - P0) * k - N0 * leaf * k * k for k in (k0, k1))
                na, nb = (unit(N0 + inw * (leaf / frame) * 2 * k) for k in (k0, k1))
                self.skin.add(np.stack([A[i], A[j], B[j]], 1), np.stack([na[i], na[j], nb[j]], 1), np.stack([tx[i], tx[j], tx[j]], 1), paint)
                self.skin.add(np.stack([A[i], B[j], B[i]], 1), np.stack([na[i], nb[j], nb[i]], 1), np.stack([tx[i], tx[j], tx[i]], 1), paint)
        b = sh.shift(a, gap)
        self.region(o, "void")
        self.region(b, ("paint", leaf))
        sh.wall(self.skin, a, b, -leaf, -leaf - .03, "gap")
        sh.wall(self.skin, b, a, -leaf, -leaf - .03, "gap")
        sh.ring(self.skin, a, b, -leaf - .03, "gap")
        # 窓
        w = self.rr(*win, 8, .10)
        c = sh.shift(w, .014)
        self.region(w, "void")
        self.region(c, ("mat", "glass_side", leaf + .004))
        sh.wall(self.skin, w, c, -leaf, -leaf - .002, "gasket")
        sh.ring(self.skin, w, c, -leaf - .002, "gasket")
        sh.wall(self.skin, c, sh.shift(w, .018), -leaf - .002, -leaf - .06, "gasket")
        return b

    def crew_door(self):
        """乗務員扉: 奥まった扉板と、両脇の握り棒の逃げ。開口と逃げは 1 つの輪郭にまとめる"""
        sh, h = self.sh, S.CREW_DEEP
        x0, x1, z0, z1, r = S.CREW_DOOR
        a0, a1, b0, b1 = S.CREW_SLOT
        o = round_corners([(x0, z0), (x1, z0), (x1, b0), (a1, b0), (a1, b1), (x1, b1), (x1, z1), (x0, z1), (x0, b1), (a0, b1), (a0, b0), (x0, b0)],
                          [r, r, .004, .010, .010, .004, r, r, .004, .010, .010, .004], 5)
        o = self.split(sh.side(resample(o, .10, True)))
        inn = sh.shift(o, .010)
        lf = self.split(self.rr(x0 + .018, x1 - .018, z0 + .012, z1 - .016, r - .012, 8, .10))
        gp = sh.shift(lf, .007)
        self.region(o, "void")
        self.region(inn, ("paint", h))
        self.region(lf, "void")
        self.region(gp, ("paint", h))
        paint = self.paint(.5 * ((uv := self.clip(sh.uv(o))) + np.roll(uv, -1, 0)))
        n = np.arange(len(o))
        A, B, N, T = sh.pos(o), sh.pos(inn, -h), sh.nor(o), sh.tex(o)
        inw = unit(sh.pos(inn) - A)
        ks = np.linspace(0, 1, 4)
        j = (n + 1) % len(o)
        for k0, k1 in zip(ks[:-1], ks[1:]):                                    # 角を小さく丸めた縁
            f = lambda k: A + (sh.pos(inn) - A) * np.sin(k * np.pi / 2) ** 1.5 - N * h * (1 - np.cos(k * np.pi / 2))
            g = lambda k: unit(N * (1 - k) * .6 + inw)
            P, Q, na, nb = f(k0), f(k1), g(k0), g(k1)
            self.skin.add(np.stack([P[n], P[j], Q[j]], 1), np.stack([na[n], na[j], nb[j]], 1), np.stack([T[n], T[j], T[j]], 1), paint)
            self.skin.add(np.stack([P[n], Q[j], Q[n]], 1), np.stack([na[n], nb[j], nb[n]], 1), np.stack([T[n], T[j], T[n]], 1), paint)
        sh.wall(self.skin, lf, gp, -h, -h - .03, "gap")
        sh.wall(self.skin, gp, lf, -h, -h - .03, "gap")
        sh.ring(self.skin, lf, gp, -h - .03, "gap")
        # 窓: 灰色の金枠 → ゴム → ガラス
        w = self.rr(*S.CREW_WIN, 8, .08)
        m, c = sh.shift(w, .016), sh.shift(w, .024)
        self.region(w, "void")
        self.region(c, ("mat", "glass_side", h + .006))
        sh.wall(self.skin, w, m, -h, -h + .003, "frame_metal")
        self.skin.quads(sh.pos(w, -h + .003), sh.pos(m, -h + .001), sh.nor(w), None, "frame_metal", True)
        self.skin.quads(sh.pos(m, -h + .001), sh.pos(c, -h - .002), sh.nor(w), None, "gasket", True)
        sh.wall(self.skin, c, sh.shift(w, .030), -h - .002, -h - .05, "gasket")
        # 鍵の座と、取っ手のくぼみ
        self.region(self.rr(*S.CREW_KEY, .008, 3), ("mat", "frame_metal", h))
        hd = self.rr(*S.CREW_HANDLE, .030, 6)
        self.region(hd, "void")
        sh.wall(self.skin, hd, sh.shift(hd, .004), -h, -h - .035, "recess")
        self.fill(self.skin, sh.pos(hd, -h - .035), sh.nor(hd).mean(0), "recess")

    def side_parts(self):
        st, f = S.STYLE, .014
        if S.HEAD:
            self.crew_door()
        for q in st["doors"]:
            self.door(q["box"], q["win"], .008, q["leaf"], q["frame"])
        for x0, x1, z0, z1, r, big in S.WINDOWS:
            self.pane(self.rr(x0, x1, z0, z1, r, 9, .12), "glass_side", .022, .005)
            if big:                                                            # 大窓の中央の縦の桟
                c = .5 * (x0 + x1)
                self.region(self.rr(c - .017, c + .017, z0 + .0225, z1 - .0225, .001, 1, .3), ("mat", "gasket", .002))
        for q in self.S["small"]:
            self.pane(self.rr(*q["box"], 9, .12), "glass_side", *((.030, .008, "frame_metal") if q["metal"] else (.022, .005)))
        for c in st["dest"]:
            self.pane(self.rr(c - S.DEST_W / 2 - f, c + S.DEST_W / 2 + f, S.DEST_Z[0] - f, S.DEST_Z[1] + f, .022, 5), "led", f, .002, reveal=0, lip=.001)
        for c in st["leds"]:
            self.pane(self.rr(c - S.LED_W / 2 - .008, c + S.LED_W / 2 + .008, S.LED_Z[0] - .008, S.LED_Z[1] + .008, .018, 5), "led_small", .008, .002, reveal=0, lip=.001)
        for x0, x1 in st["covers"]:
            self.groove(self.rr(x0, x1, *S.COVER_Z, .010, 3), .004, .005, "seam", closed=True)

    def gaps(self):
        """車体とスカートのすき間 [(d0, d1, z0, z1)]。車端では一段上がる"""
        e = self.S["steps"]
        if S.HEAD:
            return [(S.GROOVE_D, e[0], *S.GROOVE_Z), (e[0], S.D_END, *S.STEP_Z)]
        return [(S.D0, e[0], *S.STEP_Z), (e[0], e[1], *S.GROOVE_Z), (e[1], S.D_END, *S.STEP_Z)]

    def arch(self, d):
        """その位置の台車の切り欠きの高さ。切り欠きの外では 0"""
        return max([float(np.interp(d, *np.array(a).T)) if a[0][0] < d < a[-1][0] else 0 for a in self.S["arches"]])

    def skirt(self):
        """床下カバー: 車体とのすき間、縦の継ぎ目、下端の縁、小さな角穴、吸気口、点検ふた"""
        sh = self.sh
        if S.HEAD:
            q = sh.side(spline(S.GROOVE_LINE, .05))
            self.loops["groove_line"] = q
            self.groove(q, .006, .012, "gap")
        for g in self.gaps():
            self.slot(*g, .034)
        low = lambda d: sh.side([(d, self.arch(d) + .006)])[0, 1] if self.arch(d) else sh.near([(d, 1.55, S.FLANGE_Z[1])])[0, 1]
        for d in self.S["seams"] + self.S["steps"]:
            step = d in self.S["steps"]
            top = sh.side([(d, (S.STEP_Z if step else S.GROOVE_Z)[0] - .004)])[0, 1]
            x = d + (0 if not step else .004 if d > S.LENGTH / 2 else -.004)
            self.groove(np.stack([np.full(12, x), np.linspace(top, low(x), 12)], 1), .006, .012)
        for x0, x1, a, b in self.S["holes"]:
            self.box_hole(self.rr(x0, x1, a, b, .008, 3), .07, "under_dark")
        for x0, x1 in self.S["louvers"]:
            self.louver(x0, x1, *S.LOUVER_Z)
        for c, w in self.S["panels"]:                                          # E223 形の海側に 9 枚並ぶふた
            self.groove(self.rr(c, c + w, .285, .690, .012, 3), .005, .006, closed=True)
        for x0, x1, z, _ in self.S["lids"]:
            p = [(x0, S.FLANGE_Z[1] + .02), (x0, z), (x1, z), (x1, S.FLANGE_Z[1] + .02)]
            self.groove(sh.side(resample(p, .08)), .005, .008)

    def louver(self, x0, x1, z0, z1, n=9):
        """横長の羽根が並ぶ吸気口"""
        sh = self.sh
        loop = self.rr(x0, x1, z0, z1, .012, 2, .25)
        self.region(loop, "void")
        sh.wall(self.skin, loop, sh.shift(loop, .004), 0, -.07, "under")
        self.fill(self.skin, sh.pos(loop, -.07), sh.nor(loop).mean(0), "under_dark")
        g = np.linspace(z0 + .012, z1 - .012, n + 1)
        row = lambda z, off: sh.pos(sh.side([(x0 + .008, z), (x1 - .008, z)]), off)
        for a, b in zip(g[:-1], g[1:]):
            h = b - a
            A, B, C = row(a + .35 * h, -.004), row(a + .85 * h, -.004), row(a + .10 * h, -.045)
            self.skin.quads(A, B, [0, 1, 0], None, "louver")
            self.skin.quads(A, C, [0, .3, -1], None, "louver")
            self.skin.quads(B, row(a + .60 * h, -.045), [0, .2, 1], None, "louver")

    def arches(self):
        """台車の切り欠き: 側面の曲線から床の中心線まで抜く"""
        sh = self.sh
        self.wells = []
        for a in self.S["arches"]:
            a = np.array(a)
            t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(a, axis=0), axis=1))])
            c = PchipInterpolator(t, a)(np.linspace(0, t[-1], 110))
            c = sh.side(c)
            d0, d1 = c[0, 0], c[-1, 0]
            self.region(np.vstack([c, [[d1, 1.0], [d0, 1.0]]]), "void")
            sh.wall(self.skin, c, sh.shift(c, .01, False), 0, -.03, "blue", False)
            for d, q0 in ((d0, c[0, 1]), (d1, c[-1, 1]))[1 if S.HEAD and d0 < 4 else 0:]:      # 先頭車の前の台車の前は、スカートの下端につながる
                ln = np.stack([np.full(6, d), np.linspace(q0, 1, 6)], 1)
                self.skin.quads(sh.pos(ln), sh.pos(ln, -.03), [1 if d == d1 else -1, 0, 0], None, "under")
            self.wells.append((d0, d1, c))

    def floor(self):
        """床下の平らな底と、スカート下端の縁"""
        a = 5.2 if S.HEAD else S.D0
        d = self.rows(a, S.D_END)
        q = self.sh.near(np.stack([d, d * 0 + 1.56, d * 0 + S.FLANGE_Z[1]], 1))
        self.region(np.vstack([q, [(S.D_END, 1.0), (a, 1.0)]]), ("mat", "under", 0.0))

    # ---- まとめ --------------------------------------------------------------------
    def build(self):
        sh = self.sh
        self.paint_lines()
        self.walkway()
        self.floor()
        self.skirt()
        self.arches()
        self.side_parts()
        if S.HEAD:
            self.cowl()
            self.windscreen()
            self.cover_seam()
            self.mouth()
        uv, tri = self.patch.triangulate()
        uv = self.clip(uv)
        c = uv[tri].mean(1)
        base = self.paint(c)
        mat, depth, keep = base.copy(), np.zeros(len(c)), np.ones(len(c), bool)
        for poly, what in self.regions:
            k = inside(poly, c)
            if what == "void":
                keep[k] = False
            elif what == "keep":
                keep[k], mat[k], depth[k] = True, base[k], 0.0
            elif what[0] == "mat":
                keep[k], mat[k], depth[k] = True, what[1], what[2]
            elif what[0] == "paint":
                keep[k], mat[k], depth[k] = True, base[k], what[1]
        tri, mat, depth = tri[keep], mat[keep], depth[keep]
        pt = sh.pt(uv)
        P, N, T = sh.pos(pt), sh.nor(pt), sh.tex(pt)
        P[np.abs(P[:, 1]) < 1e-5, 1] = 0.0
        pos = P[tri] - N[tri] * depth[:, None, None]
        nor = N[tri]
        tx = T[tri]
        gl = np.isin(mat, GLASS)
        for m, cs, w, (z0, z1) in (("led", S.STYLE["dest"], S.DEST_W, S.DEST_Z), ("led_small", S.STYLE["leds"], S.LED_W, S.LED_Z)):       # 表示器の画面は画像全体を貼る
            k = mat == m
            for c in cs:
                tx[k] = np.stack([(S.X_TIP - pos[k][..., 0] - c) / w + .5, (pos[k][..., 2] - z0) / (z1 - z0)], -1)
        self.skin.add(pos[~gl], nor[~gl], tx[~gl], mat[~gl])
        self.glass.add(pos[gl], N[tri][gl], tx[gl], mat[gl])
        return self
