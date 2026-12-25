"""車体の外板: 塗り分け、継ぎ目、扉、窓、灯、台車の切り欠き。

曲面 (surf.Shell) の上に、すべての境目を線として引いてから三角形に分ける。塗り分けも
窓も継ぎ目も三角形の辺になるので、どれだけ近づいてもぼやけない。左半分の座標で作り、右側は鏡像にする。大きな A のロゴのまわりだけは帯の切れ方が
左右で違うので、左右を別々に組み立てる（logo="big" のとき）。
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
_tip = SHAPE["coef"]["zO"][0]                             # 先端の高さ
_grey = PchipInterpolator(np.sqrt(SHAPE["grey_d"]), SHAPE["grey_z"])
SCREENS = ("led", "led_small")
GLASS = ("glass_side", "glass_cab", "glass_lamp") + SCREENS


def grey_z(d):
    """白と灰色の境の高さ"""
    d = np.asarray(d, float)
    w, t = np.clip((d - 6) / 3, 0, 1), np.clip(d / .05, 0, 1)
    z = _grey(np.sqrt(np.clip(d, 0, 10))) * (1 - w) + S.Z_GREY_BACK * w
    return z * t + _tip * (1 - t)                            # 境は先端の点を通る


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
    """格子の d の刻み。断面が変わるところだけ細かくする"""
    r0, r1 = hull.RISE[:2]
    rows = [np.linspace(0, 1, int(34 / k) + 1)[:-1] ** 2 * .6, np.arange(.6, 7.4, .034 * k), np.arange(7.4, hull.END, .05 * k), np.linspace(hull.END, r0, int(40 / k) + 1)[:-1],
            np.linspace(r0, r1, int(20 / k) + 1), np.linspace(r1, S.D_END, int(14 / k) + 1)[1:]]
    return np.concatenate(rows)


def grid_q(sh, k, sag=.0004):
    """格子の q の刻み。稜線・谷・肩・裾の丸みで、面が曲面から sag 以上離れない細かさ（どの断面でも足りるように、いちばん厳しい所に合わせる）"""
    i = np.unique(np.searchsorted(sh.d, np.r_[np.linspace(.6, hull.END, 60), 15.0]))
    s, n = sh.s[i], sh.N[i]
    ds = np.diff(s, axis=1)
    bend = np.arccos(np.clip((n[:, 1:] * n[:, :-1]).sum(2), -1, 1)) / ds                  # 曲率 [1/m]
    bend = np.stack([np.convolve(np.pad(b, 6, "edge"), np.ones(13) / 13, "valid") for b in bend])
    r = np.maximum(1 / .075, np.sqrt(bend / (8 * sag))) * ds
    c = np.concatenate([[0], np.cumsum(np.maximum(np.percentile(r, 92, axis=0), r[-1]))]) / k
    return np.interp(np.linspace(0, c[-1], int(np.ceil(c[-1])) + 1), c, sh.q)


class Builder:
    def __init__(self, k=1.0, logo="big", right=False, shell=None):
        """k = 曲面の格子の粗さ（1 = 詳細版、2 = 軽量版）。塗り分けや窓の線の細かさは変わらない"""
        self.sh = sh = shell or Shell()
        self.logo, self.right = logo, right
        self.df = grid_d(k)
        us = np.unique(np.round(sh.uv(np.stack([self.df, self.df * 0], 1))[:, 0], 7))
        vs = grid_q(sh, k) * SMEAN
        self.patch = Patch(us, vs, .010 * k, rows_from=float(sh.uv(np.array([hull.END, 0.0]))[0]))            # 一様な車体では、格子の横の列を辺として残す
        self.umax = us[-1]
        self.regions, self.colors, self.edges = [], [], []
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
        """ゴム枠つきの窓。loop は (d, q)"""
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
    def color(self, pt, mat):
        """曲線で囲んだ範囲の塗装色"""
        self.colors.append((self.border(pt), mat))

    def edge(self, pt):
        """扉の額縁が色の境を横切る点を求めるための線（u の順）"""
        self.edges.append(self.clip(self.sh.uv(pt)))

    def paint_lines(self):
        sh = self.sh
        g = np.concatenate([np.linspace(0, 1, 40)[1:] ** 2 * .6, self.rows(.6, S.D_END)[1:]])
        p = sh.side(np.stack([g, grey_z(g)], 1))
        p = np.vstack([[0, p[0, 1]], p])
        self.grey = self.border(p, False)
        self.edges.append(self.grey)
        # 太い帯と細い帯。x: 大きな A のロゴの前後で切れる
        top, low = (PchipInterpolator(*np.array(q).T) for q in (S.BAND_TOP, S.BAND_LOW))
        thin = [lambda d, z=z: np.full(np.shape(d), z) for z in S.THIN]
        cuts = [None, None]
        if self.logo == "big":
            cuts = [np.array(q) for q in (S.BAND_CUT, S.THIN_CUT)]
            if self.right:                                    # 右側面ではロゴを読む向きが逆になる
                cuts = [S.LOGO_BIG[0] + S.LOGO_BIG[2] - q[::-1] for q in cuts]
            cuts = [S.PX(q) for q in cuts]
        for f, tips, cut in (((top, low), (S.BAND_TOP[0][0],) * 2, cuts[0]), (thin, S.THIN_TIP, cuts[1])):
            for d0, d1 in (((tips, (S.D_END,) * 2),) if cut is None else ((tips, cut[0]), (cut[1], (S.D_END,) * 2))):
                ln = [sh.side(np.stack([r, h(r)], 1)) for h, r in ((h, self.rows(a, b)) for h, a, b in zip(f, d0, d1))]
                for q in ln:
                    self.edge(q)
                self.color(np.vstack([ln[0], ln[1][::-1]]), "blue")

    def paint(self, c):
        out = np.full(len(c), "white", dtype=object)
        out[c[:, 1] > np.interp(c[:, 0], self.grey[:, 0], self.grey[:, 1])] = "grey"
        for uv, m in self.colors:
            out[inside(uv, c)] = m
        return out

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
    def seam_line(self, key, n=70):
        """先端カバーの継ぎ目: d = f(y, z) を満たす曲面上の点を、中心の上から灰色の境まで求める"""
        sh, h = self.sh, SHAPE[key]

        def f(P):
            z = P[..., 2] - 1.2
            return h[0] + h[1] * z + h[2] * z * z + h[3] * P[..., 1] ** 2
        q = np.linspace(0, .9, 400)
        a, b = np.full(400, 1e-3), np.full(400, 1.2)
        for _ in range(40):
            m = .5 * (a + b)
            s = m < f(sh.pos(np.stack([m, q], 1)))
            a, b = np.where(s, m, a), np.where(s, b, m)
        pt = np.stack([.5 * (a + b), q], 1)
        k = np.argmax(sh.pos(pt)[:, 2] < grey_z(pt[:, 0]) + .01)
        return pt[np.unique(np.linspace(0, k, n).astype(int))]

    def cover_seams(self):
        sh = self.sh
        for key, w in (("seam_outer", .0045), ("seam_inner", .0040)):
            up, lo = self.seam_line(key), sh.near(np.array(S.SEAM_LOW[key]))
            pu, pl = sh.pos(up), sh.pos(lo)                   # 式と読み取り点のつなぎ目は 8 cm ほど空けて、なめらかにつなぐ
            pu = pu[pu[:, 2] > pu[-1, 2] + .08]
            P = np.vstack([pu[::5], pu[-1:], pl[pl[:, 2] < pu[-1, 2] - .10], sh.pos(np.array([[S.SEAM_END[key], 1.0]]))])
            t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
            keep = np.r_[True, np.diff(t) > .004]
            P = PchipInterpolator(t[keep], P[keep])(np.linspace(0, t[-1], int(t[-1] / .03)))
            for _ in range(12):                               # 読み取りの細かな折れをならす
                P[1:-1] = .25 * P[:-2] + .5 * P[1:-1] + .25 * P[2:]
            q = sh.near(np.stack([S.X_TIP - P[:, 0], np.abs(P[:, 1]), P[:, 2]], 1))
            q[0, 1], q[-1, 1] = 0.0, 1.0
            self.loops[key] = q
            self.groove(q, w, .015, ends=(0.0, 1.0))

    def windscreen(self):
        """前面窓: ゴムのすき間 → 黒い枠 → 正面 1 枚と左右の横窓のガラス"""
        sh = self.sh
        a, b = spline(S.RIM_FRONT, .035), spline(S.RIM_BACK, .035)
        out = sh.drop(np.vstack([a[:-1], b]))
        out[0, 1] = out[-1, 1] = 0.0

        def ins(w):
            r = sh.shift(out, w, False)
            if r[0, 0] < out[0, 0]:                          # 前端が後ろへ動く側が内側
                r = sh.shift(out, -w, False)
            r[0, 1] = r[-1, 1] = 0.0
            return r
        g = ins(.006)
        self.loops["screen"] = out
        self.region(out, "void", False)
        self.region(g, ("mat", "frit", .001), False)
        sh.wall(self.skin, out, g, 0, -.010, "gasket", False)
        sh.wall(self.skin, g, out, -.001, -.010, "gasket", False)
        sh.ring(self.skin, out, g, -.010, "gasket", False)
        m = np.vstack([spline(S.GLASS_MAIN[:5], .04)[:-1], spline(S.GLASS_MAIN[4:8], .05)[:-1], spline(S.GLASS_MAIN[7:], .04)])
        m = sh.drop(m)
        m[0, 1] = m[-1, 1] = 0.0
        self.loops["glass_main"] = m
        self.region(m, ("mat", "glass_cab", .001), False)
        s = sh.drop(spline(S.GLASS_SIDE, .03, True))
        self.loops["glass_quarter"] = s
        self.region(s, ("mat", "gasket", .001))               # ガラスを囲む細い黒い縁取り [P02・P06]
        self.region(sh.shift(s, .007), ("mat", "glass_cab", .001))

    def headlight(self):
        """前照灯: 白い縁 → ゴム → 透明カバー、中は灯室"""
        sh = self.sh
        o = sh.drop(spline(S.HEADLIGHT, .025, True))
        m, g, c = sh.shift(o, .003), sh.shift(o, .008), sh.shift(o, .019)
        self.loops["lamp"] = g
        self.region(o, "void")
        self.region(g, ("mat", "glass_lamp", .003))
        sh.wall(self.skin, o, g, 0, -.002, "lamp_rim")
        sh.ring(self.skin, o, m, -.002, "lamp_rim")
        sh.ring(self.skin, m, g, -.002, "gasket")
        sh.wall(self.skin, g, c, -.002, -.006, "gasket")
        # 灯室: カバーの縁から、車体の内側を後ろへ伸びて、2 灯が付く壁で終わる
        A = sh.pos(g, -.005)
        yc, zc, ry, rz = S.LAMP_WALL
        f = np.arctan2((A[:, 2] - zc) / rz, (A[:, 1] - yc) / ry)
        y = yc + ry * np.cos(f)
        B = np.stack([S.X_TIP - S.LAMPS[1][0] - .012 - .35 * (y - S.LAMPS[1][1]), y, zc + rz * np.sin(f)], 1)
        n = -np.stack([0 * f, np.cos(f) / ry, np.sin(f) / rz], 1)
        P = [A + (B - A) * k for k in np.linspace(0, 1, 13)]
        x0, x1, z0, z1 = S.GLOW
        uv = lambda p: np.stack([(S.X_TIP - p[:, 0] - x0) / (x1 - x0), (p[:, 2] - z0) / (z1 - z0)], 1)        # 反射光の画像 (textures.glow)
        for p, q in zip(P[:-1], P[1:]):
            r = uv(p)
            i, j = np.arange(len(p)), np.roll(np.arange(len(p)), -1)
            m, t = unit(n), uv(q)
            self.skin.add(np.stack([p[i], p[j], q[j]], 1), np.stack([m[i], m[j], m[j]], 1), np.stack([r[i], r[j], t[j]], 1), "lamp_house")
            self.skin.add(np.stack([p[i], q[j], q[i]], 1), np.stack([m[i], m[j], m[i]], 1), np.stack([r[i], t[j], t[i]], 1), "lamp_house")
        self.skin.polygon(B, np.broadcast_to(unit([1.0, .35, 0]), B.shape)[0], uv(B), "lamp_house")
        self.loops["lamp_wall"] = np.stack([A, B])

    def chin_hole(self):
        d, y, z, hw, hh = S.CHIN_HOLE
        c = self.sh.near([(d, y, z)])
        P, n = self.sh.pos(c)[0], self.sh.nor(c)[0]
        u = unit(np.cross([0, 0, 1.0], n))
        v = np.cross(n, u)
        q = np.array([P + u * a + v * b for a, b in resample(rrect(-hw, hw, -hh, hh, .008, 3), .03, True)])
        self.box_hole(self.sh.near(np.stack([S.X_TIP - q[:, 0], q[:, 1], q[:, 2]], 1)), .09, "grey_dark", "under_dark")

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

    def side_parts(self):
        sh = self.sh
        # 乗務員扉の窓は浅いくぼみの中にある
        rec = self.rr(*S.CREW_RECESS, 8, .10)
        self.door(S.CREW_DOOR, S.CREW_WIN, .006)
        self.door(S.DOOR_F, S.DOOR_F_WIN, .011)
        self.door(S.DOOR_R, S.DOOR_R_WIN, .010, .014, .012)
        self.groove(rec, .004, .004, "seam", closed=True)
        w = self.rr(*S.CREW_WIN, 8, .10)                     # くぼみの溝を引いたあとで、窓を戻す
        self.regions += [(self.clip(sh.uv(w)), "void"), (self.clip(sh.uv(sh.shift(w, .014))), ("mat", "glass_side", .004))]
        for c in S.WINDOWS:
            self.pane(self.rr(c - S.WIN_W / 2, c + S.WIN_W / 2, *S.WIN_Z, S.WIN_R, 9, .12), "glass_side", .014, .005)
        for (x0, x1, z0, z1, r), m, f in ((S.DEST, "led", .014), (S.SEAT_LED, "led_small", .010)):
            self.pane(self.rr(x0 - f, x1 + f, z0 - f, z1 + f, r + f, 5), m, f, .002, reveal=0, lip=.001)
        for d in S.RAILS[:2]:                                # 格納式の握り棒の溝
            self.groove(self.rr(d - .019, d + .019, S.RAILS[2], S.RAILS[3], .012, 3), .003, .004, "seam", closed=True)

    def skirt(self):
        """床下カバー: 船体から張り出す折れ目、車体とのすき間、縦の継ぎ目、点検ふた、吸気口"""
        sh, G = self.sh, S.GROOVES
        d, zc = np.arange(2.62, 5.0, .06), CubicSpline(hull.SKIRT[:, 0], hull.SKIRT[:, 2])
        crease = []
        for x in d:                                          # 船体と裾板が入れ替わる高さ
            p = sh.side(np.stack([np.full(80, x), np.linspace(zc(x) - .16, zc(x) + .06, 80)], 1))
            P = sh.pos(p)
            f = sh.h.skirt(x, P[:, 1], P[:, 2]) - sh.bare.inside(np.full(80, x), P[:, 1], P[:, 2])
            k = np.where((f[:-1] > 0) & (f[1:] <= 0))[0]
            if len(k):
                crease.append(p[k[-1]])
        self.border(np.array(crease), False)
        for d0, d1, h in G:
            d = self.rows(d0, d1)
            a = sh.side(np.stack([d, grey_z(d) - .004], 1))
            b = sh.side(np.stack([d, grey_z(d) - .004 - h], 1))
            self.region(np.vstack([a, b[::-1]]), "void")
            for p, q in ((a, b), (b, a)):
                sh.wall(self.skin, p, q, 0, -.03, "gap", False)
            sh.ring(self.skin, a, b, -.03, "gap", False)
        arch = lambda d: max([float(np.interp(d, *np.array(a).T)) if a[0][0] < d < a[-1][0] else 0 for a in (S.ARCH_F, S.ARCH_R)])
        for d in S.SKIRT_SEAMS:
            h = next((q[2] for q in G if q[0] - .001 <= d < q[1]), .010)
            top = sh.side([(d, float(grey_z(d)) - .008 - h)])[0, 1]
            bot = sh.side([(d, arch(d) + .006)])[0, 1] if arch(d) else sh.near([(d, 1.25, .225)])[0, 1]
            self.groove(np.stack([np.full(12, d), np.linspace(top, bot, 12)], 1), .007, .012)
        for x0, x1, z0, z1 in S.HATCHES:
            self.groove(self.rr(x0, x1, z0, z1, .012, 3), .003, .004, "seam", closed=True)
        for x0, x1 in S.LOUVERS:
            self.louver(x0, x1, *S.LOUVER_Z)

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
        for a in (S.ARCH_F, S.ARCH_R):
            d0, d1 = a[0][0] - .05, a[-1][0] + .05
            c = sh.side(resample(np.stack([(g := np.linspace(a[0][0], a[-1][0], 90)), PchipInterpolator(*np.array(a).T)(g)], 1), .5))
            c = np.vstack([sh.near([(d0, 1.25, float(hull.SKIRT[8, 4]) if a is S.ARCH_F else .226)]), c, sh.near([(d1, 1.25, .226)])])
            self.region(np.vstack([c, [[d1, 1.0], [d0, 1.0]]]), "void")
            sh.wall(self.skin, c, sh.shift(c, .01, False), 0, -.03, "under", False)
            for d, q0 in ((d0, c[0, 1]), (d1, c[-1, 1])):
                ln = np.stack([np.full(6, d), np.linspace(q0, 1, 6)], 1)
                self.skin.quads(sh.pos(ln), sh.pos(ln, -.03), [1 if d == d1 else -1, 0, 0], None, "under")
            self.wells.append((d0, d1, c))

    def floor(self):
        """床下の平らな底は床下機器のふたの色にする"""
        d = self.rows(2.9, S.D_END)
        q = self.sh.near(np.stack([d, d * 0 + 1.12, np.interp(d, [2.9, 4.5, 9], [.24, .215, .22])], 1))
        e = lambda x, a, b: np.stack([np.full(12, x), np.linspace(a, b, 12)], 1)
        self.region(np.vstack([q, e(S.D_END, q[-1, 1], 1.0)[1:], np.stack([d[::-1], d * 0 + 1.0], 1)[1:-1], e(d[0], 1.0, q[0, 1])[:-1]]), ("mat", "under", 0.0))

    def roof(self):
        """屋根: 高さが変わる区間の継ぎ目、灰色の滑り止め"""
        sh = self.sh
        for d in S.ROOF_SEAMS:
            q = sh.side([(d, 3.33)])[0, 1]
            self.groove(np.stack([np.full(22, d), np.linspace(0, q, 22)], 1), .006, .006, "seam", ends=(0.0, None))
        for a, b in S.ROOF_GRID:
            y = np.linspace(0, S.ROOF_GRID_Y, 8)
            p = sh.top([(a, v) for v in y] + [(b, v) for v in y[::-1]])
            self.region(p, ("mat", "roof_grey", 0.0), False)

    # ---- まとめ --------------------------------------------------------------------
    def build(self):
        sh = self.sh
        self.paint_lines()
        self.floor()
        self.skirt()
        self.arches()
        self.side_parts()
        self.roof()
        self.windscreen()
        self.headlight()
        self.chin_hole()
        self.cover_seams()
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
        for m, (x0, x1, z0, z1, _) in (("led", S.DEST), ("led_small", S.SEAT_LED)):       # 表示器の画面は画像全体を貼る
            k = mat == m
            tx[k] = np.stack([(S.X_TIP - pos[k][..., 0] - x0) / (x1 - x0), (pos[k][..., 2] - z0) / (z1 - z0)], -1)
        self.skin.add(pos[~gl], nor[~gl], tx[~gl], mat[~gl])
        self.glass.add(pos[gl], N[tri][gl], tx[gl], mat[gl])
        return self
