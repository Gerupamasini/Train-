"""車体の外板: 塗り分け、継ぎ目、扉、窓、灯、台車の切り欠き。

曲面 (surf.Shell) の上に、すべての境目を線として引いてから三角形に分ける。塗り分けも
窓も継ぎ目も三角形の辺になるので、どれだけ近づいてもぼやけない。片側ずつ左半分の座標で作り、
右側は鏡像にする。どの車両を作るかは spec.use() で選ぶ。
"""
import json
import os

import numpy as np
from scipy.interpolate import CubicSpline

import hull
import spec as S
import textures as T
from mesh import Patch, Soup, inside, resample, round_corners, rrect, unit
from surf import SMEAN, Shell

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "shape.json")) as _f:
    SHAPE = json.load(_f)
_band = [CubicSpline(SHAPE["band_d"], SHAPE[k], bc_type=("natural", (1, 0.0))) for k in ("band_top", "band_bottom")]


def band_z(d, k):
    """帯の上端 (k=0)・下端 (k=1) の高さ"""
    return _band[k](np.clip(d, 0, SHAPE["band_d"][-1]) if S.HEAD else np.full(np.shape(d), float(SHAPE["band_d"][-1])))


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


def side_rows(sh, step, turn):
    """断面の曲がり具合に合わせた縦の分割: 角度 turn [度] か長さ step ごと"""
    s, n = sh.s[-1], sh.N[-1]
    a = np.concatenate([[0], np.cumsum(np.degrees(np.arccos(np.clip(np.einsum("ij,ij->i", n[1:], n[:-1]), -1, 1))))])
    f = s / step + a / turn
    m = int(np.ceil(f[-1]))
    return np.interp(np.linspace(0, f[-1], m + 1), f, sh.q) * SMEAN


class Builder:
    def __init__(self, side="L", k=1.0, sh=None):
        """side = 作る側（"L" 左、"R" 右。どちらも左側面の座標で作る）。
        k = 曲面の格子の粗さ（1 = 詳細版、2 = 軽量版）。塗り分けや窓の線の細かさは変わらない"""
        self.sh = sh = sh or Shell()
        self.side, self.k, self.lite = side, k, k > 1          # lite: 溝・枠・額縁を平らな面で済ませる
        if S.HEAD:
            df = np.concatenate([np.linspace(0, 1, int(25 / k) + 1)[:-1] ** 2 * .6, np.arange(.6, S.CUT, .048 * k), np.arange(S.CUT, S.D_END - .4, .75), [S.D_END]])
            vs = np.linspace(0, SMEAN, int(132 / k) + 1)
        else:
            df = np.linspace(S.D0, S.D_END, 30)
            vs = side_rows(sh, .20 * k, 4.0 * k)
        us = np.unique(np.round(sh.uv(np.stack([df, df * 0], 1))[:, 0], 7))
        self.patch = Patch(us, vs, .010 * k)
        self.umin, self.umax = us[0], us[-1]
        self.regions, self.areas = [], []                      # 切り分け、屋根の塗り分け
        self.skin, self.glass, self.trim, self.cover = Soup(), Soup(), Soup(), Soup()          # cover = 連結器カバー（動く部品）
        self.loops = {}

    def on(self, sides):
        """この側に付く部品か"""
        own = S.LEFT if self.side == "L" else "ab".replace(S.LEFT, "")
        return sides in ("*", self.side, own)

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
        if self.lite:
            sh.ring(self.skin, a, b, 0, mat, closed)
            return
        sh.wall(self.skin, a, b, 0, -depth, mat, closed)
        sh.wall(self.skin, b, a, 0, -depth, mat, closed)
        sh.ring(self.skin, a, b, -depth, mat, closed)

    def pane(self, loop, gmat, frame=.020, depth=.010, fmat="gasket", soup=None, reveal=S.WALL + .005, rmat="reveal", lip=.003):
        """ゴム枠つきの窓。loop は (d, q)"""
        sh = self.sh
        a, b = loop, sh.shift(loop, frame)
        self.region(a, "void")
        self.border(b)
        self.regions.append((self.clip(sh.uv(b)), ("mat", gmat, 0 if self.lite else depth)))
        if self.lite:
            sh.ring(self.skin, a, b, 0, fmat)
            return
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
        if not S.HEAD:
            for k in (0, 1):
                d = np.linspace(S.D0, S.D_END, 30)
                self.band.append(self.border(sh.side(np.stack([d, band_z(d, k)], 1)), False))
            return
        for k in (0, 1):
            t = np.linspace(0, 1, 4000)
            d = t ** 2 * .5
            top = np.interp(d, sh.d, sh.G[:, 0, 2])
            d0 = d[np.argmax(top >= band_z(d, k))]          # 中心線でこの高さになるところ
            g = np.concatenate([d0 + np.linspace(0, 1, 30) ** 2 * .30, np.arange(d0 + .33, 1.2, .035), np.arange(1.2, S.CUT, .06), np.arange(S.CUT, S.D_END - .2, .75), [S.D_END]])
            p = sh.side(np.stack([g, band_z(g, k)], 1))
            p[0, 1] = 0.0
            self.band.append(self.border(p, False))

    def area(self, dy, mat):
        """屋根の面の塗り分け。dy = (d, |y|) の多角形。中心線 (y = 0) に乗る辺には境目を引かない"""
        p = self.sh.top(dy)
        n = len(p)
        on = [p[i, 1] < 1e-9 and p[(i + 1) % n, 1] < 1e-9 for i in range(n)]
        k = on.index(True) + 1 if any(on) else 0
        run = [p[k % n]]
        for i in range(k, k + n):
            if on[i % n]:
                if len(run) > 1:
                    self.border(np.array(run), False)
                run = [p[(i + 1) % n]]
            else:
                run.append(p[(i + 1) % n])
        if len(run) > 1:
            self.border(np.array(run), False)
        self.areas.append((self.clip(self.sh.uv(p)), mat))

    def paint(self, c):
        out = np.full(len(c), "white", dtype=object)
        for uv, m in zip(self.band, ("band", "blue")):
            v = np.interp(c[:, 0], uv[:, 0], uv[:, 1])
            v = np.where(c[:, 0] < uv[0, 0], 0.0, v)
            out[c[:, 1] > v] = m
        for poly, m in self.areas:
            out[inside(poly, c)] = m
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
        # カバーは動く部品なので、溝の前（カバー）と後ろ（車体）を別々に作る（続きは coupler.py）
        e = [sh.shift(q, w, False) for w in (.005, -.005)]
        e.sort(key=lambda c: c[:, 0].mean())
        for c in e:
            c[0, 1], c[-1, 1] = 0.0, 1.0
        self.loops["cover_edge"], self.loops["mouth"] = e
        self.region(np.vstack([e[0], e[1][::-1]]), "void")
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
        out = sh.near(spline(SHAPE["screen"], .024))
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
            d = np.linspace(3.637, 5.256, 34)
            # 柱は写真では上へ行くほどわずかに中央へ寄る
            k = (lambda y: y - (.028 if y > .1 else 0) * (d - 4.072) / .81)
            A, B = sh.top(np.stack([d, k(y0)], 1)), sh.top(np.stack([d, k(y1)], 1))
            poly = self.sh.uv(np.vstack([A, B[::-1]]))
            fuv = self.clip(sh.uv(fr))
            keepA, keepB = [self._inside_line(self.sh.uv(q), fuv) for q in (A, B)]
            for q in (keepA, keepB):
                if q is not None and q[:, 1].max() > 1e-6:
                    self.patch.line(q, False)
            self.regions.append((poly, ("within", fuv, "pillar", .002)))
        # 窓の上下の押さえ金（細い継ぎ目とねじ）
        self.screws = []
        for ln in (S.SCREEN_LO, S.SCREEN_UP):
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
        o = sh.near(spline(SHAPE["lamp"], .024, True))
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
        A = sh.pos(g, -.008)
        B = A * [0, 1, 1] + [S.X_TIP - S.LAMP_BACK, 0, 0]                # まっすぐ後ろへ、垂直な奥の壁まで
        self.skin.quads(A, B, unit((sh.pos(c) - sh.pos(g)) * [0, 1, 1]), None, "lamp_house", True)
        self.fill(self.skin, B, [1, 0, 0], "lamp_house")

    # ---- 側面 ----------------------------------------------------------------------
    def rr(self, x0, x1, z0, z1, r, n=6, step=.10):
        if self.lite:
            n, step = min(n, 3), max(step, .5)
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
        ks = np.linspace(0, 1, 3 if self.lite else 5)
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
        if self.lite:
            sh.ring(self.skin, a, b, -leaf, "gap")
        else:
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
        if not self.lite:
            sh.wall(self.skin, c, sh.shift(w, f + .004), -leaf - .001, -leaf - .06, "gasket")
        return b

    def side_parts(self):
        sh = self.sh
        for box, win in S.DOORS:
            self.door(box, win, .032 if box == S.CREW_DOOR else .045)
        # 機器室の大扉: 黒いゴムの縁、中央の 2 本の縦線、通風口
        for (x0, x1, z0, z1, r), post, sides in S.BIG:
            if self.on(sides):
                self.groove(self.rr(x0, x1, z0, z1, r, 6, .25), .030, .006, "gasket", closed=True)
                for d in post:
                    self.groove(sh.side(resample(np.array([(d, z1 - .010), (d, z0 + .010)]), .12)), .024, .006, "gasket")
        for (x0, x1, z0, z1), sides in S.VENTS:
            if self.on(sides):
                self.box_hole(self.split(self.rr(x0, x1, z0, z1, .012, 2, .12)), .050, "under_dark")
        for (x0, x1, z0, z1), sides in S.BLACK:
            if self.on(sides):
                self.pane(self.rr(x0, x1, z0, z1, .012, 3), "frit", .014, .010, reveal=0)
        for x0, x1, z0, z1, r, _m, sides in S.WINDOWS:
            if self.on(sides):
                self.pane(self.split(self.rr(x0, x1, z0, z1, r, 8, .12)), "glass_side", .022, .008)
        # 表示器（黒い枠と画面）
        for x0, x1, z0, z1, r, m, f in S.LEDS:
            self.pane(self.rr(x0 - f, x1 + f, z0 - f, z1 + f, r + f, 5), m, f, .004, reveal=0)
        # 手すりの溝
        for d in S.RAILS[:2] if S.HEAD else ():
            self.box_hole(self.rr(d - .021, d + .021, S.RAILS[2] - .02, S.RAILS[3] + .02, .02, 4), .060, "gasket")
        # 床下カバーの継ぎ目、点検ふた、穴
        for ln in S.SEAMS:
            self.groove(sh.side(resample(np.array(ln), .25)), .005, .008)
        for poly, slots, ln, sides in S.HATCHES:
            if self.on(sides):
                self.groove(sh.side(resample(np.array(ln), .25)), .005, .008)
                self.groove(sh.side(resample(round_corners(poly, .085, 6), .2, True)), .011, .014, closed=True)
                for x0, x1, z in slots:
                    self.box_hole(self.rr(x0, x1, z - .012, z + .012, .011, 4), .03)
        for q, sides, _lat in S.PANELS:
            if self.on(sides):
                self.groove(self.rr(*q, 6, .2), .006, .008, closed=True)
        for x0, x1, z0, z1, r in S.SLOTS + S.SQUARES:
            self.box_hole(self.rr(x0, x1, z0, z1, r, 4), .06)
        for x0, x1, z1, z0 in S.STEPS if S.HEAD else ():
            q = round_corners([(x0, z1), (x1, z1), (x1 - .13, z0), (x0 + .13, z0)], .015, 3)
            self.box_hole(sh.side(q), .11, "alu", "under_dark")
        # 側面を全長に通る細い横線（先頭車では、斜面の手前まで）
        for z, start in S.LINES:
            d = np.linspace(start if S.HEAD else S.D0 + .01, S.D_END - .01, 60 if S.HEAD else 26)
            self.groove(sh.side(np.stack([d, d * 0 + z], 1)), .0045, .003, "seam")
        # 屋根肩のボルト止めの継ぎ目（冷房の区画）
        zb = S.E_SHOULDER[3]
        for d0, d1, d2, de in S.SHOULDERS:
            self.groove(sh.side(resample(np.array([(d0, zb), (de, zb)]), .4)), .005, .006)
            for d in (d0, d1, d2):
                if d is not None:
                    a, b = sh.top([(d, S.ROOF_PANEL_Y)])[0, 1], sh.side([(d, zb - .001)])[0, 1]
                    self.groove(np.stack([np.full(9, d), np.linspace(a, b - .001, 9)], 1), .005, .006)

    def arches(self):
        """台車の切り欠き: 側面の曲線から床の中心線まで抜く"""
        sh = self.sh
        self.wells = []
        for a in S.ARCHES:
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
        e = S.D_END - .916
        rows = [(2.625, e, ("mat", "under", 0.0))] if S.HEAD else [(S.D0, S.D0 + .916, "void"), (S.D0 + .916, e, ("mat", "under", 0.0))]
        for d0, d1, what in rows + [(e, S.D_END, "void")]:
            g = np.linspace(d0, d1, 12)
            q = sh.side([(d, .300) for d in g])               # ここから下は裏側へ回り込む
            self.region(np.vstack([q, [(d1, 1.0), (d0, 1.0)]]), what)

    def roof(self):
        """屋根: すべり止め塗装、縁の溝、冷房の開口、ふたと屋根板の継ぎ目、ケーブルの頭のくぼみ、パンタグラフの落とし込み"""
        sh = self.sh
        ln = lambda *p: sh.top(resample(np.array(p, float), .5))
        for poly, mat in S.ANTISLIP:
            self.area(poly, mat)
        a, b = S.ROOF_EDGE
        self.groove(ln((a, S.ROOF_Y), (b, S.ROOF_Y)), S.ROOF_GUTTER, .014)
        for a0, a1, a2 in S.ACS:
            self.aircon(a0, a1, a2)
        for d0, d1, s in S.PITS:
            self.pit(d0, d1, s)
        for f, s in S.WELLS:
            self.well(f, s)
        for d0, d1, y, mat in S.LIDS:
            self.groove(ln((d0, 0), (d0, y), (d1, y), (d1, 0)), .016 if mat == "seal_red" else .010, .006, mat, ends=(0.0, 0.0))
        for f, e, _s in S.ENDS:
            if e.get("panta"):
                continue
            b, y = S.E_PLATE
            top = S.ROOF_PANEL_Y - .002
            if S.HEAD:                                         # ふたの外側だけ
                self.groove(ln((f(b), S.H_LIDS[1][2] + .02), (f(b), top)), .004, .004, "seam")
            elif not e.get("lid"):
                sg = np.sign(f(1) - f(0))
                self.groove(ln((f(b), 0), (f(b), top)), .004, .004, "seam", ends=(0.0, None))
                self.groove(ln((f(S.E_AC[2] + .02), y), (f(b) - .004 * sg, y)), .007, .004)
                if not e.get("cable"):                         # 中央の合わせ目
                    self.area([(f(b) + .003 * sg, 0), (f(b) + .003 * sg, .003), (f(S.B_END), .003), (f(S.B_END), 0)], "gap")
        if S.HEAD:
            d0, d1, y0, y1 = S.NOSE_DUCT[0]
            self.groove(ln((d1, y0), (d0, y0), (d0, y1)), .005, .004, "seam")
            for d0, d1, y0, y1, n in S.NOSE_DUCT[1:]:
                w = (y1 - y0) / (n - .55)
                for k in range(n):
                    u = y0 + w * k
                    self.box_hole(sh.top([(d0, u), (d1, u), (d1, u + .45 * w), (d0, u + .45 * w)]), .030, "gap")
            d0, d1, y = S.H_ANT
            f = S.ENDS[-1][0]
            self.sink([(f(d0), y), (f(d1), y)], .060, "gap", "antenna_pit")

    def sink(self, dy, depth, mat, floor):
        """中心線をまたぐ四角いくぼみ。dy = 外側の辺の両端 (d, y)"""
        sh = self.sh
        (d0, y), (d1, _) = dy
        p = sh.top(np.vstack([[(d0, 0)], resample(np.array([(d0, y), (d1, y)]), .3), [(d1, 0)]]))
        self.region(p, "void", False)
        P, Q = sh.pos(p), sh.pos(p, -depth)
        c = np.array([.5 * (P[0, 0] + P[-1, 0]), 0, P[:, 2].mean()])
        for i in range(len(P) - 1):
            m = .5 * (P[i] + P[i + 1])
            t = unit(np.cross(P[i + 1] - P[i], [0, 0, 1.0]))
            self.skin.quads(P[i:i + 2], Q[i:i + 2], t * np.sign((c - m) @ t), None, mat)
        self.skin.polygon(Q, [0, 0, 1], None, floor)

    def aircon(self, a0, a1, a2):
        """冷房: ステンレスの平らなふたと、格子の開口（格子は details.roof）"""
        sh = self.sh
        g = .02 if a1 > a0 else -.02
        yp = S.ROOF_PANEL_Y - .02
        ring = lambda d0, d1: sh.top([(d0, 0), (d0, .45), (d0, .9), (d0, yp), (d1, yp), (d1, .9), (d1, .45), (d1, 0)])
        p = ring(a0, a1)
        self.region(p, ("mat", "ac_cover", 0.0), False)
        self.groove(p, .012, .015, ends=(0.0, 0.0))
        p = ring(a1 + g, a2)
        self.region(p, "void", False)
        q = sh.pos(p, -.16)
        self.skin.quads(sh.pos(p), q, unit(np.array([sh.pos(p[[1, 2, 5, 6]]).mean(0)]) - sh.pos(p)) * [1, 1, 0], None, "ac_frame")
        self.skin.quads(q[:4], q[:3:-1], [0, 0, 1], None, "under_dark")       # 底

    def pit(self, d0, d1, s):
        """パンタグラフの落とし込み"""
        sh = self.sh
        _b, yp, zf = S.E_PIT
        g = np.linspace(0, yp, 6)
        in_, out = sh.top(np.stack([g * 0 + d0, g], 1)), sh.top(np.stack([g * 0 + d1, g], 1))
        self.region(np.vstack([in_, out[::-1]]), "void", False)
        e = sh.top(np.stack([np.linspace(d0, d1, 5), np.full(5, yp)], 1))
        low = lambda P: np.c_[P[:, :2], np.full(len(P), zf)]
        self.skin.quads(sh.pos(e), low(sh.pos(e)), [0, -1, 0], None, "pit")
        self.skin.quads(sh.pos(in_), low(sh.pos(in_)), [-s, 0, 0], None, "pit")
        x0, x1 = S.X_TIP - d0, S.X_TIP - d1
        self.skin.quads(np.array([(x0, 0, zf), (x0, yp, zf)]), np.array([(x1, 0, zf), (x1, yp, zf)]), [0, 0, 1], None, "pit")

    def well(self, f, s):
        """ケーブルの頭の円いくぼみ（すり鉢形。車端の側は開いている）"""
        sh = self.sh
        bc, r0, r1, _b = S.E_WELL
        zf, n = S.E_PIT[2], 10 if self.lite else 22

        def arc(r):
            a = np.linspace(-np.pi / 2, np.arcsin(min((S.B_END - bc) / r, 1.0)), n)
            return np.stack([bc + r * np.sin(a), r * np.cos(a)], 1)
        A, B = arc(r0), arc(r1)
        A[0, 1] = B[0, 1] = 0.0
        p = sh.top([(f(b), y) for b, y in A])
        self.region(np.vstack([p, [(f(S.B_END), 0.0)]]), "void", False)
        P, Q = sh.pos(p), np.array([(S.X_TIP - f(b), y, zf) for b, y in B])
        c = np.array([S.X_TIP - f(bc), 0, 0])
        self.skin.quads(P, Q, unit((c - P) * [1, 1, 0] + [0, 0, .35]), None, "pit")
        self.skin.polygon(np.vstack([Q, [(S.X_TIP - f(S.B_END), 0, zf)]]), [0, 0, 1], None, "pit")

    # ---- まとめ --------------------------------------------------------------------
    def build(self):
        sh = self.sh
        self.paint_lines()
        self.floor()
        self.arches()
        self.side_parts()
        self.roof()
        if S.HEAD:
            self.windscreen()
            self.headlight()
            self.cover_seam()
            q = self.patch.vs / SMEAN                        # 先頭部と後ろを分ける線
            self.border(np.stack([q * 0 + S.CUT, q], 1), False)
        uv, tri = self.patch.triangulate(lambda q: sh.pos(sh.pt(self.clip(q))), .0018 * self.k ** 2)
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
        P, N, TX = sh.pos(pt), sh.nor(pt), sh.tex(pt)
        P[np.abs(P[:, 1]) < 1e-5, 1] = 0.0
        pos = P[tri] - N[tri] * depth[:, None, None]
        tx = TX[tri]
        # 表示器の画面は、表示の画像の中の 1 区画を貼る
        dd = S.X_TIP - pos[..., 0]
        for x0, x1, z0, z1, _r, m, _f in S.LEDS:
            k = (mat == m) & (dd.mean(1) > x0 - .05) & (dd.mean(1) < x1 + .05)
            a = (dd[k] - x0) / (x1 - x0)                     # 右側面でも読める向きにする
            r = T.led_rect(m, S.NO)
            tx[k] = np.stack([r[0] + (r[2] - r[0]) * (a if self.side == "L" else 1 - a), r[1] + (r[3] - r[1]) * (pos[k][..., 2] - z0) / (z1 - z0)], -1)
            mat[k] = "led"
        gl = np.isin(mat, ["glass_side", "glass_cab", "glass_lamp", "led"])
        cov = inside(sh.uv(np.vstack([[(0, 0)], self.loops["cover"], [(0, 1)]])), uv[tri].mean(1)) if S.HEAD else np.zeros(len(tri), bool)
        for soup, k in ((self.skin, ~gl & ~cov), (self.glass, gl), (self.cover, cov)):
            if k.any():
                soup.add(pos[k], N[tri][k], tx[k], mat[k])
        return self
