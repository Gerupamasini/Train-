"""車体の外板: 塗り分け、継ぎ目、扉、窓、灯、台車の切り欠き。

曲面 (surf.Shell) の上に、すべての境目を線として引いてから三角形に分ける。塗り分けも
窓も継ぎ目も三角形の辺になるので、どれだけ近づいてもぼやけない。左半分を作って鏡像を足す。
"""
import json
import os

import numpy as np
from scipy.interpolate import CubicSpline

import hull
import spec as S
from mesh import Patch, Soup, inside, resample, round_corners, rrect, unit
from surf import SMEAN, Shell

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "shape.json")) as _f:
    SHAPE = json.load(_f)
_band = [CubicSpline(SHAPE["band_d"], SHAPE[k], bc_type=("natural", (1, 0.0))) for k in ("band_top", "band_bottom")]


def band_z(d, k):
    """帯の上端 (k=0)・下端 (k=1) の高さ"""
    return _band[k](np.clip(d, 0, SHAPE["band_d"][-1]))


def spline(pts, step, closed=False):
    """点を通る滑らかな曲線を、等間隔 step の点列にする"""
    p = np.asarray(pts, float)
    if closed:
        p = np.vstack([p, p[:1]])
    t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    f = CubicSpline(t, p, bc_type="periodic" if closed else "natural")
    q = f(np.linspace(0, t[-1], 60 * len(p)))
    a = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    n = max(3, int(np.ceil(a[-1] / step)))
    g = np.linspace(0, a[-1], n + 1)
    out = np.stack([np.interp(g, a, q[:, i]) for i in range(p.shape[1])], 1)
    return out[:-1] if closed else out


class Builder:
    def __init__(self, k=1.0):
        """k = 曲面の格子の粗さ（1 = 詳細版、2 = 軽量版）。塗り分けや窓の線の細かさは変わらない"""
        self.sh = Shell()
        sh = self.sh
        df = np.concatenate([np.linspace(0, 1, int(25 / k) + 1)[:-1] ** 2 * .6, np.arange(.6, 11.2, .048 * k), np.arange(11.2, S.D_END - .4, .75), [S.D_END]])
        us = np.unique(np.round(sh.uv(np.stack([df, df * 0], 1))[:, 0], 7))
        vs = np.linspace(0, SMEAN, int(132 / k) + 1)
        self.patch = Patch(us, vs, .010 * k)
        self.umax = us[-1]
        self.regions = []
        self.skin, self.glass, self.trim = Soup(), Soup(), Soup()
        self.loops = {}

    # ---- 下請け -----------------------------------------------------------------
    def clip(self, uv):
        uv = np.array(uv, float)
        uv[:, 0], uv[:, 1] = np.clip(uv[:, 0], 0, self.umax), np.clip(uv[:, 1], 0, SMEAN)
        return uv

    def border(self, pt, closed=True):
        uv = self.clip(self.sh.uv(pt))
        self.patch.line(uv, closed)
        return uv

    def region(self, pt, what, closed=True):
        """境目を引き、内側の扱いを決める: 'void' = 穴、("mat", 名前, 深さ)、("paint", 深さ)"""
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
            o, i = b, a
            self.region(o, "void")
            self.region(i, "keep")
        else:
            self.region(np.vstack([a, b[::-1]]), "void")
        sh.wall(self.skin, a, b, 0, -depth, mat, closed)
        sh.wall(self.skin, b, a, 0, -depth, mat, closed)
        sh.ring(self.skin, a, b, -depth, mat, closed)

    def pane(self, loop, gmat, frame=.020, depth=.010, fmat="gasket", soup=None, reveal=.10, rmat="reveal", lip=.003):
        """ゴム枠つきの窓。loop は (d, q)"""
        sh = self.sh
        a, b = loop, sh.shift(loop, frame)
        self.region(a, "void")
        self.border(b)
        self.regions.append((self.clip(sh.uv(b)), ("mat", gmat, depth)))
        c = sh.shift(loop, frame + .004)
        sh.wall(self.skin, a, b, 0, -lip, fmat)
        sh.ring(self.skin, a, b, -lip, fmat)
        sh.wall(self.skin, b, c, -lip, -depth - .002, fmat)
        if reveal:
            sh.wall(self.skin, b, c, -depth - .004, -reveal, rmat)

    def box_hole(self, loop, depth, mat="under_dark", floor=None):
        """くぼみ（穴）"""
        sh = self.sh
        c = sh.shift(loop, .004)
        self.region(loop, "void")
        sh.wall(self.skin, loop, c, 0, -depth, mat)
        self.fill(self.skin, sh.pos(loop, -depth), sh.nor(loop).mean(0), floor or mat)

    @staticmethod
    def fill(soup, P, n, mat):
        soup.polygon(P, np.broadcast_to(unit(n), P.shape)[0], None, mat)

    # ---- 塗り分け ------------------------------------------------------------------
    def paint_lines(self):
        sh = self.sh
        self.band = []
        for k in (0, 1):
            t = np.linspace(0, 1, 4000)
            d = t ** 2 * .5
            top = np.interp(d, sh.d, sh.G[:, 0, 2])
            d0 = d[np.argmax(top >= band_z(d, k))]          # 中心線でこの高さになるところ
            g = np.concatenate([d0 + np.linspace(0, 1, 30) ** 2 * .30, np.arange(d0 + .33, 1.2, .035), np.arange(1.2, 11.2, .06), np.arange(11.2, S.D_END - .2, .75), [S.D_END]])
            p = sh.side(np.stack([g, band_z(g, k)], 1))
            p[0, 1] = 0.0
            self.band.append(self.border(p, False))

    def paint(self, c):
        out = np.full(len(c), "white", dtype=object)
        for uv, m in zip(self.band, ("band", "blue")):
            v = np.interp(c[:, 0], uv[:, 0], uv[:, 1])
            v = np.where(c[:, 0] < uv[0, 0], 0.0, v)
            out[c[:, 1] > v] = m
        return out

    def split(self, loop):
        """帯の境目が横切るところに点を足す"""
        for band in self.band:
            uv = self.sh.uv(loop)
            s = uv[:, 1] - np.interp(uv[:, 0], band[:, 0], band[:, 1])
            t = np.roll(s, -1)
            k = np.where(s * t < 0)[0]
            f = (s[k] / (s[k] - t[k]))[:, None]
            loop = np.insert(loop, k + 1, loop[k] * (1 - f) + np.roll(loop, -1, 0)[k] * f, 0)
        return loop

    # ---- 先頭部 -------------------------------------------------------------------
    def cover_seam(self):
        """連結器カバーの継ぎ目（上は中心線から側面へ、下は床下の中心線まで）"""
        sh = self.sh
        h = SHAPE["cover_seam"]
        f = lambda z: h[0] + h[1] * (z - 1.2) + h[2] * (z - 1.2) ** 2
        top = lambda d: np.interp(d, sh.d, sh.G[:, 0, 2])
        z = 1.7
        for _ in range(60):
            z = top(f(z))                                    # 中心線との交点
        zs = z - (z - .99) * np.linspace(0, 1, 60) ** 1.7
        up = sh.side(np.stack([f(zs), zs], 1))
        lo = sh.near(np.array(S.COVER_LOW))
        pt = np.vstack([up, lo])
        pt[0, 1], pt[-1, 1] = 0.0, 1.0
        P = sh.pos(pt)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        # 上半分は写真の線そのもの、下の角は点を通る曲線
        keep = np.r_[0:60:6, 58, 60:len(pt)]
        g = np.linspace(0, s[-1], int(s[-1] / .03))
        P = CubicSpline(s[keep], P[keep])(g)
        q = sh.near(np.stack([S.X_TIP - P[:, 0], np.abs(P[:, 1]), P[:, 2]], 1))
        q[0, 1], q[-1, 1] = 0.0, 1.0
        self.loops["cover"] = q
        self.groove(q, .010, .030, ends=(0.0, 1.0))
        # カバー中央の合わせ目（上は継ぎ目まで、下も継ぎ目まで）
        for e, dm, qs in ((0.0, q[0, 0], 1), (1.0, q[-1, 0], -1)):
            d = np.linspace(.012, 1, 40) ** 2 * (dm - .005)
            w = .0022 / np.maximum(np.interp(d, sh.d, sh.s[:, -1]), .05)
            a = np.stack([d, np.full(len(d), e)], 1)
            b = np.stack([d, e + qs * w], 1)
            self.border(b, False)
            self.regions.append((self.clip(sh.uv(np.vstack([a, b[::-1]]))), ("mat", "gap", 0.0)))
        # あごの継ぎ目（カバーの下の角から台車の上まで）
        c = sh.near(spline(S.CHIN_SEAM, .06))
        self.groove(c, .005, .008)

    def windscreen(self):
        sh = self.sh
        o = sh.top(spline(S.WINDSCREEN[:-5], .035)[:-1])
        o2 = sh.top(spline(S.WINDSCREEN[-5:], .035))
        out = np.vstack([o, o2])
        out[0, 1] = out[-1, 1] = 0.0

        def ins(w):
            r = sh.shift(out, w, False)
            r2 = sh.shift(out, -w, False)
            r = r if r[0, 0] > out[0, 0] else r2             # 前端が後ろへ動く側が内側
            r[0, 1] = r[-1, 1] = 0.0
            return r
        g, fr = ins(.007), ins(.034)
        self.loops["screen"] = out
        self.region(out, "void", False)
        self.region(g, ("mat", "frit", .002), False)
        self.region(fr, ("mat", "glass_cab", .002), False)
        sh.wall(self.skin, out, g, 0, -.012, "gasket", False)
        sh.wall(self.skin, g, out, -.002, -.012, "gasket", False)
        sh.ring(self.skin, out, g, -.012, "gasket", False)
        # 黒い柱と中央の継ぎ目
        for y0, y1 in (S.SCREEN_BAR, (0.0, S.SCREEN_MID)):
            d = np.linspace(3.60, 5.2, 34)
            # 柱は写真では上へ行くほどわずかに中央へ寄る
            k = (lambda y: y - (.028 if y > .1 else 0) * (d - 4.03) / .8)
            A, B = sh.top(np.stack([d, k(y0)], 1)), sh.top(np.stack([d, k(y1)], 1))
            poly = self.sh.uv(np.vstack([A, B[::-1]]))
            fuv = self.clip(sh.uv(fr))
            keepA, keepB = [self._inside_line(self.sh.uv(q), fuv) for q in (A, B)]
            for q in (keepA, keepB):
                if q is not None and q[:, 1].max() > 1e-6:
                    self.patch.line(q, False)
            self.regions.append((poly, ("within", fuv, "frit", .002)))
        # 窓の上下の押さえ金（細い継ぎ目とねじ）
        self.screws = []
        lo = [(3.797, 0.0), (3.812, .20), (3.840, .35), (3.900, .47), (3.985, .575), (4.02, .612)]
        up = [(4.665, 0.0), (4.690, .25), (4.745, .40), (4.850, .53), (4.945, .592)]
        for ln in (lo, up):
            p = sh.top(spline(ln, .04))
            p[0, 1] = 0.0
            self.groove(p, .0045, .005, ends=(0.0, None))
            m = sh.top(spline(ln, .04))
            k = np.linspace(2, len(m) - 2, 5).astype(int)
            self.screws += [tuple(v) for v in m[k]]

    @staticmethod
    def _inside_line(q, poly):
        k = inside(np.vstack([poly, [poly[-1] * [1, 0], poly[0] * [1, 0]]]), q + [0, 1e-6])
        return q[k] if k.sum() > 1 else None

    def headlight(self):
        sh = self.sh
        o = sh.top(spline(S.HEADLIGHT, .028, True))
        g, c = sh.shift(o, .006), sh.shift(o, .020)
        self.loops["lamp"] = g
        self.groove(sh.shift(o, -.024), .0022, .003, closed=True)       # 枠の外周（灯より先に引く）
        self.region(o, "void")
        self.border(g)
        self.regions.append((self.clip(sh.uv(g)), ("mat", "glass_lamp", .002)))
        sh.wall(self.skin, o, g, 0, -.012, "gasket")
        sh.wall(self.skin, g, o, -.002, -.012, "gasket")
        sh.ring(self.skin, o, g, -.012, "gasket")
        # 灯室
        b = sh.shift(o, .034)
        A, B = sh.pos(g, -.008), sh.pos(b, -.21)
        self.skin.quads(A, B, unit(sh.pos(c) - sh.pos(g)), None, "lamp_house", True)
        self.fill(self.skin, B, sh.nor(b).mean(0), "lamp_house")

    # ---- 側面 ----------------------------------------------------------------------
    def rr(self, x0, x1, z0, z1, r, n=6, step=.10):
        return self.sh.side(resample(rrect(x0, x1, z0, z1, r, n), step, True))

    def door(self, box, win, frame=.045, leaf=.016):
        """奥まった扉: 丸い額縁 → ゴム → 扉板 → 窓"""
        sh = self.sh
        x0, x1, z0, z1, r = box
        o = self.split(self.rr(x0 - frame, x1 + frame, z0 - frame, z1 + frame, r + frame, 8, .12))
        a, b = sh.shift(o, frame - .012), sh.shift(o, frame)
        n = len(o)
        self.region(o, "void")
        # 額縁の丸み（3 段）
        P0, P1, N0 = sh.pos(o), sh.pos(a), sh.nor(o)
        inw = unit(P1 - P0)
        ks = np.linspace(0, 1, 5)
        prof = lambda k: P0 + (P1 - P0) * k - N0 * leaf * (3 * k * k - 2 * k ** 3)
        slope = lambda k: unit(N0 + inw * (leaf / (frame - .012)) * 6 * k * (1 - k))
        ouv = self.clip(sh.uv(o))
        paint = self.paint(.5 * (ouv + np.roll(ouv, -1, 0)))
        tx = sh.tex(o)
        i, j = np.arange(n), (np.arange(n) + 1) % n
        for k0, k1 in zip(ks[:-1], ks[1:]):
            A, B, na, nb = prof(k0), prof(k1), slope(k0), slope(k1)
            self.skin.add(np.stack([A[i], A[j], B[j]], 1), np.stack([na[i], na[j], nb[j]], 1), np.stack([tx[i], tx[j], tx[j]], 1), paint)
            self.skin.add(np.stack([A[i], B[j], B[i]], 1), np.stack([na[i], nb[j], nb[i]], 1), np.stack([tx[i], tx[j], tx[i]], 1), paint)
        self.border(b)
        self.regions.append((self.clip(sh.uv(b)), ("paint", leaf - .002)))
        sh.wall(self.skin, a, b, -leaf, -leaf - .03, "gap")
        sh.wall(self.skin, b, a, -leaf + .002, -leaf - .03, "gap")
        sh.ring(self.skin, a, b, -leaf - .03, "gap")
        # 下の敷居（ステンレス）
        zs = z0 - frame * .55
        self.trim.quads(sh.pos(sh.side([(x0 + r * .6, zs - .009), (x1 - r * .6, zs - .009)]), -.001),
                        sh.pos(sh.side([(x0 + r * .6, zs + .009), (x1 - r * .6, zs + .009)]), .001), [0, 1, 0], None, "alu")
        # 窓
        w = self.rr(*win, 8, .12)
        f = .018
        c = sh.shift(w, f)
        self.region(w, "void")
        self.border(c)
        self.regions.append((self.clip(sh.uv(c)), ("mat", "glass_side", leaf + .008)))
        sh.wall(self.skin, w, c, -leaf + .002, -leaf - .001, "gasket")
        sh.ring(self.skin, w, c, -leaf - .001, "gasket")
        sh.wall(self.skin, c, sh.shift(w, f + .004), -leaf - .001, -leaf - .06, "gasket")
        return b

    def side_parts(self):
        sh = self.sh
        self.leafs = [self.door(S.CREW_DOOR, S.CREW_WIN, .032), self.door(S.DOOR_F, S.DOOR_F_WIN), self.door(S.DOOR_R, S.DOOR_R_WIN)]
        for row, z in ((S.WINDOWS_UP, S.WIN_UP_Z), (S.WINDOWS_LOW, S.WIN_LOW_Z)):
            for x0, x1 in row:
                self.pane(self.rr(x0, x1, z[0], z[1], S.WIN_R, 8, .12), "glass_side", .022, .008)
        # 表示器（黒い枠と画面）
        for (x0, x1, z0, z1, r), m, f in [(S.DEST, "led", .016), (S.SEAT_LED, "led_small", .008)] + [(b, "led_car", .013) for b in S.CAR_LED]:
            self.pane(self.rr(x0 - f, x1 + f, z0 - f, z1 + f, r + f, 5), m, f, .004, reveal=0)
        # 手すりの溝
        for d in S.RAILS[:2]:
            self.box_hole(self.rr(d - .021, d + .021, S.RAILS[2] - .02, S.RAILS[3] + .02, .02, 4), .060, "gasket")
        # 床下カバーの継ぎ目、点検ふた、穴
        for ln in S.SEAMS:
            self.groove(sh.side(resample(np.array(ln), .25)), .005, .008)
        self.groove(sh.side(resample(round_corners(S.HATCH, .06, 5), .2, True)), .006, .010, closed=True)
        for x0, x1, z in S.HATCH_SLOTS:
            self.box_hole(self.rr(x0, x1, z - .012, z + .012, .011, 4), .03)
        for x0, x1, z0, z1, r in S.SLOTS + S.SQUARES:
            self.box_hole(self.rr(x0, x1, z0, z1, r, 4), .06)
        for x0, x1, z1, z0 in S.STEPS:
            q = round_corners([(x0, z1), (x1, z1), (x1 - .13, z0), (x0 + .13, z0)], .015, 3)
            self.box_hole(sh.side(q), .11, "alu", "under_dark")
        # 屋根肩のボルト止めの継ぎ目（冷房の区画）
        zb = 4.085
        self.groove(sh.side(resample(np.array([(20.78, zb), (25.17, zb)]), .4)), .005, .006)
        for d in (20.78, 23.087, 24.553):
            a, b = sh.top([(d, S.ROOF_PANEL_Y)])[0, 1], sh.side([(d, zb - .001)])[0, 1]
            self.groove(np.stack([np.full(9, d), np.linspace(a, b - .001, 9)], 1), .005, .006)

    def arches(self):
        """台車の切り欠き: 側面の曲線から床の中心線まで抜く"""
        sh = self.sh
        self.wells = []
        for a in (S.ARCH_F, S.ARCH_R):
            c = sh.side(resample(spline(a[1:-1], .07), .5))
            ends = sh.near([(a[0][0], 1.40, .262), (a[-1][0], 1.40, .262)])
            c = np.vstack([ends[:1], c, ends[1:]])
            top, bot = c.copy(), np.array([[a[-1][0], 1.0], [a[0][0], 1.0]])
            full = np.vstack([top, bot])
            self.region(full, "void")
            sh.wall(self.skin, c, sh.shift(c, .01, False), 0, -.035, "under", False)
            for d, q0 in ((a[0][0], c[0, 1]), (a[-1][0], c[-1, 1])):
                ln = np.stack([np.full(6, d), np.linspace(q0, 1, 6)], 1)
                self.skin.quads(sh.pos(ln), sh.pos(ln, -.035), [1 if d == a[0][0] else -1, 0, 0], None, "under")
            self.wells.append((a[0][0], a[-1][0], c))

    def floor(self):
        """床下: 平らな底を床下の色にし、連結面の下は開ける"""
        sh = self.sh
        for d0, d1, what in ((2.60, 24.30, ("mat", "under", 0.0)), (24.30, S.D_END, "void")):
            g = np.linspace(d0, d1, 12)
            q = sh.side([(d, .300) for d in g])               # ここから下は裏側へ回り込む
            self.region(np.vstack([q, [(d1, 1.0), (d0, 1.0)]]), what)

    def roof(self):
        """屋根: 中央のカバーの縁の線、灰色の波板の区画、冷房の開口"""
        sh = self.sh
        dg = lambda a, b, s=.5: np.linspace(a, b, max(3, int((b - a) / s) + 1))
        y = S.ROOF_Y
        self.groove(sh.top(np.stack([dg(S.ROOF_LINE, S.ROOF_GRID[1][1] + .06), dg(S.ROOF_LINE, S.ROOF_GRID[1][1] + .06) * 0 + y], 1)), .008, .012)
        # 中央の浅い溝
        d = dg(S.ROOF_GRID[0][1] + .02, S.ROOF_GRID[1][0] - .02)
        self.channel(d, .10, .016, "roof_grey")
        for a, b in S.ROOF_GRID:
            p = sh.top([(a, 0), (a, .6), (a, y - .012), (b, y - .012), (b, .6), (b, 0)])
            self.region(p, ("mat", "roof_grey", .012), False)
            for u, v in ((p[:3], p[3:][::-1]), (p[3:], p[:3][::-1])):
                sh.wall(self.skin, u, v, 0, -.012, "roof_grey", False)
        a0, a1, a2 = S.ROOF_AC
        for (d0, d1), what in (((a0, a1), "paint"), ((a1 + .02, a2), "void")):
            yp = S.ROOF_PANEL_Y - .02
            p = sh.top([(d0, 0), (d0, .45), (d0, .9), (d0, yp), (d1, yp), (d1, .9), (d1, .45), (d1, 0)])
            if what == "paint":
                self.groove(p, .010, .015, ends=(0.0, 0.0))
            else:
                self.region(p, "void", False)
                self.skin.quads(sh.pos(p), sh.pos(p, -.16), unit(np.array([sh.pos(p[[1, 2, 5, 6]]).mean(0)]) - sh.pos(p)) * [1, 1, 0], None, "roof_grey")
                self.ac = p

    def channel(self, d, y, depth, mat):
        sh = self.sh
        a = np.stack([d, d * 0], 1)
        b, c = sh.top(np.stack([d, d * 0 + y], 1)), sh.top(np.stack([d, d * 0 + y + .03], 1))
        for q in (b, c):
            self.border(q, False)
        full = np.vstack([a, c[::-1]])
        self.border(np.vstack([a[:1], c[:1]]), False)
        self.border(np.vstack([a[-1:], c[-1:]]), False)
        self.regions.append((self.clip(sh.uv(full)), "void"))
        sh.ring(self.skin, a, b, -depth, mat, False)
        nb = unit(sh.nor(b) + [0, -.5, 0])
        self.skin.quads(sh.pos(b, -depth), sh.pos(c), nb, sh.tex(b), mat)
        for k in (0, -1):
            self.skin.quads(sh.pos(np.vstack([a[k], c[k]])), sh.pos(np.vstack([a[k], c[k]]), -depth), [1 if k else -1, 0, 0], None, mat)

    # ---- まとめ --------------------------------------------------------------------
    def build(self):
        sh = self.sh
        self.paint_lines()
        self.floor()
        self.arches()
        self.side_parts()
        self.roof()
        self.windscreen()
        self.headlight()
        self.cover_seam()
        uv, tri = self.patch.triangulate()
        uv = self.clip(uv)
        c = uv[tri].mean(1)
        mat = self.paint(c)
        depth = np.zeros(len(c))
        keep = np.ones(len(c), bool)
        base = mat.copy()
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
            elif what[0] == "within":
                k &= inside(np.vstack([what[1], [what[1][-1] * [1, 0], what[1][0] * [1, 0]]]), c)
                mat[k], depth[k] = what[2], what[3]
        tri, mat, depth = tri[keep], mat[keep], depth[keep]
        pt = sh.pt(uv)
        P, N, T = sh.pos(pt), sh.nor(pt), sh.tex(pt)
        P[np.abs(P[:, 1]) < 1e-5, 1] = 0.0
        pos = P[tri] - N[tri] * depth[:, None, None]
        tx = T[tri]
        gl = np.isin(mat, ["glass_side", "glass_cab", "glass_lamp", "led", "led_small", "led_car"])
        # 表示器の画面は画像全体を貼る
        for m, boxes in (("led", [S.DEST]), ("led_small", [S.SEAT_LED]), ("led_car", S.CAR_LED)):
            for x0, x1, z0, z1, _ in boxes:
                dd = S.X_TIP - pos[..., 0]
                k = (mat == m) & (dd.mean(1) > x0 - .05) & (dd.mean(1) < x1 + .05)
                tx[k] = np.stack([(dd[k] - x0) / (x1 - x0), (pos[k][..., 2] - z0) / (z1 - z0)], -1)
        self.skin.add(pos[~gl], N[tri][~gl], tx[~gl], mat[~gl])
        self.glass.add(pos[gl], N[tri][gl], tx[gl], mat[gl])
        return self
