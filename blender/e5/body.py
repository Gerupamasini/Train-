"""車体の外板: 塗り分け、継ぎ目、扉、窓、台車の切り欠き、カバー下縁の口。

曲面 (surf.Shell) の上に、すべての境目を線として引いてから三角形に分ける。塗り分けも
窓も継ぎ目も三角形の辺になるので、どれだけ近づいてもぼやけない。
左半分だけを作り、右側は鏡像にする。寸法と塗り分けの線は、選ばれている形式の spec.py にある（E5 系・E6 系共通）。
"""
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.spatial import ConvexHull

import hull
import spec as S
from lib.soup import Patch, Soup, inside, resample, round_corners, rrect, unit
from lib.shapes import EYE, box
from surf import SMEAN, Shell

SHAPE = hull.shape()
SCREENS = ("led", "led_small")
GLASS = ("glass_side", "glass_cab", "glass_lamp") + SCREENS


def X_(d):
    return S.X_TIP - d


def spline_corner(p, step, r=.06):
    """3D の多角形の角を丸め、細かい点列にする"""
    p = np.asarray(p, float)
    out = []
    for i in range(len(p)):
        a, b, c = p[i - 1], p[i], p[(i + 1) % len(p)]
        u, v = a - b, c - b
        k = min(r, .4 * np.linalg.norm(u), .4 * np.linalg.norm(v))
        s0, s1 = b + unit(u) * k, b + unit(v) * k
        t = np.linspace(0, 1, 6)[:, None]
        out.append(s0 * (1 - t) ** 2 + 2 * b * t * (1 - t) + s1 * t ** 2)
    return resample(np.vstack(out), step, True)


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


def cosine(k, v, a, n=6, stiff=.03):
    """角度 k [度] で読んだ値 v を、低い次数の余弦級数でならした曲線（中心線で左右がなめらかにつながる）"""
    cos = lambda t: np.cos(np.outer(t, np.arange(n)))
    A = np.vstack([cos(np.radians(k)), np.diag(stiff * np.arange(n) ** 2)])
    return cos(a) @ np.linalg.lstsq(A, np.r_[v, np.zeros(n)], rcond=None)[0]


def outline(L):
    """前面窓の外周の右半分 (|y|, z)。写真で読んだ点の凸包の角を順に切って、うねりのない曲線にする"""
    a, (c, m) = np.radians(L["k"]), L["centre"]
    P = np.stack([np.array(L["v"]) * np.sin(a), c + np.array(L["v"]) * np.cos(a) / m], 1)
    P = np.vstack([P, P[-2:0:-1] * [-1, 1]])                                                 # 左右
    P = P[ConvexHull(P).vertices]
    for _ in range(4):
        Q = np.roll(P, -1, 0)
        P = np.stack([.8 * P + .2 * Q, .2 * P + .8 * Q], 1).reshape(-1, 2)
    t = np.arctan2(P[:, 0], P[:, 1] - c)
    g = np.radians(np.linspace(0, 180, 151))
    o = np.argsort(t)
    r = np.interp(g, t[o], np.linalg.norm(P - [0, c], axis=1)[o], period=2 * np.pi)
    return resample(np.stack([r * np.sin(g), c + r * np.cos(g)], 1), .016, False)


def grid_d(k):
    """格子の d の刻み。断面が変わる先頭部だけ細かくする"""
    end = SHAPE["end"]
    rear = np.linspace(end if S.HEAD else S.D0, S.D_END, int((22 if S.HEAD else 40) / k) + 1)
    return np.concatenate([np.linspace(0, 1, int(30 / k) + 1)[:-1] ** 2 * .6, np.arange(.6, end - .02, .055 * k), rear]) if S.HEAD else rear


def grid_q(sh, k, sag=.0005):
    """格子の q の刻み。ふだんは 4.5 cm おき、肩と裾の丸みでは面が曲面から sag 以上離れない細かさにする"""
    i = min(int(np.searchsorted(sh.d, 17.0)), len(sh.d) - 1)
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
        self.df = grid_d(k)
        us = np.unique(np.round(sh.uv(np.stack([self.df, self.df * 0], 1))[:, 0], 7))
        vs = grid_q(sh, k) * SMEAN
        self.patch = Patch(us, vs, .010 * k, float(sh.uv(np.array([[SHAPE["end"], 0.0]]))[0, 0]) if S.HEAD else us[0])      # 断面が一定の所は、横の格子線を必ず辺にする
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
        """塗り分けの境目 (spec.borders) を引く"""
        sh, self.band = self.sh, {}
        for n, pts in S.borders().items():
            if pts[0][0] <= 0:                                             # 先端から始まる線: 中心線から離れ始める d を探す
                t = np.linspace(1e-4, .3, 3000)
                z = sh.pos(np.stack([t, t * 0], 1))[:, 2]
                L = np.interp(t, [p[0] for p in pts], [p[2] for p in pts])
                d0 = float(t[np.argmax(z > L)])
                pts = [p for p in pts if p[0] > d0 + .004]
                q = np.vstack([[(0, 0), (d0, 0)], sh.side([(p[0], p[2]) for p in pts])])
            elif pts[0][1] is None:
                q = sh.side([(p[0], p[2]) for p in pts])
            else:
                q = sh.near(pts)
            self.band[n] = self.border(q, False)
        self.edges += list(self.band.values())

    def paint(self, c):
        """三角形の重心 (u, v) の塗装の名前"""
        d = self.sh.pt(c)[:, 0]
        return S.zones(lambda n: np.interp(c[:, 0], self.band[n][:, 0], self.band[n][:, 1]), d, c[:, 1])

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
    def loop_seam(self, key, w, depth):
        """断面のまわりの角度 → d の線（写真から解いた継ぎ目）を溝にする"""
        L, sh = SHAPE["lines"][key], self.sh
        a = np.linspace(0, np.pi, 141)
        d, c = np.maximum(cosine(L["k"], L["v"], a), .05), L["centre"]
        r = hull._root(lambda t: sh.h.inside(d, t * np.sin(a), c + t * np.cos(a)), a * 0, a * 0 + 3.0)
        q = sh.near(np.stack([d, r * np.sin(a), c + r * np.cos(a)], 1))
        q[0, 1], q[-1, 1] = 0.0, 1.0
        self.loops[key] = q
        self.groove(q, w, depth, ends=(0.0, 1.0))
        return q

    def cover_seam(self):
        """前頭カバー（連結器を納める左右 2 枚のふた）の継ぎ目と、中央の合わせ目"""
        q = self.loop_seam("H", .012, .016)
        P = self.sh.pos(q)
        tip = self.sh.G[0, 0, 2]                                                # 鼻先のごく近くは、線が面の上で急に曲がるので細かく取る
        z = np.linspace(P[0, 2] - .010, P[-1, 2] + .010, 60)
        z = np.unique(np.r_[z, tip + np.sinh(np.linspace(-1, 1, 81) * 4) / np.sinh(4) * .04])[::-1]
        c = self.sh.front(np.stack([z * 0 + .0014, z], 1))
        c = c[c[:, 0] < np.interp(np.linspace(0, 1, len(c)), [0, 1], [q[0, 0], q[-1, 0]]) - .004]
        self.region(np.vstack([[(0.0, 0.0), (c[0, 0], 0.0)], c, [(c[-1, 0], 1.0), (0.0, 1.0)]]), ("mat", "gap", .0015), False)
        if "H2" in SHAPE["lines"]:
            self.loop_seam("H2", .005, .008)

    def windscreen(self):
        """前面窓: 黒いゴム → 縁まで黒い 1 枚の曲面ガラス → 中の透明な窓（正面・灯室・左右の横窓）"""
        sh, L = self.sh, SHAPE["lines"]["W"]
        out = sh.front(outline(L))
        out[0, 1] = out[-1, 1] = 0.0

        def ins(w):
            q = sh.shift(out, w, False)
            if sh.pos(q[:1])[0, 2] > sh.pos(out[:1])[0, 2]:                    # 上端が下がる側が内側
                q = sh.shift(out, -w, False)
            q[0, 1] = q[-1, 1] = 0.0
            return q
        g = ins(S.RIM)
        self.loops["screen"] = out
        self.region(out, "void", False)
        self.region(g, ("mat", "pillar", .002), False)
        sh.wall(self.skin, out, g, 0, -.003, "gasket", False)
        sh.ring(self.skin, out, g, -.003, "gasket", False)
        P = sh.pos(ins(S.RIM + S.SIDE_INSET))[:, 1:]                           # 横窓の外側の輪郭（正面図）
        for key, poly in (("main", S.FRONT_GLASS), ("lamp", S.LAMP_GLASS), ("side", S.SIDE_GLASS)):
            if poly is None:
                continue
            mid = key != "side"
            q = np.array(poly, float)
            if mid:
                q = round_open(q, S.GLASS_R)
                q = np.vstack([[0, q[0, 1]], q, [0, q[-1, 1]]])
            else:
                py = np.interp(P[:, 1], q[:3, 1][::-1], q[:3, 0][::-1])        # 柱の側の線。ほかの辺は外周に沿う
                k = (P[:, 0] > py + .01) & (P[:, 1] < q[0, 1]) & (P[:, 1] > q[2, 1])
                w = np.vstack([P[k], [(np.interp(P[k][-1, 1], q[:3, 1][::-1], q[:3, 0][::-1]), P[k][-1, 1])], [q[1]], [(np.interp(P[k][0, 1], q[:3, 1][::-1], q[:3, 0][::-1]), P[k][0, 1])]])
                q = round_corners(w, np.where(corner(w), S.GLASS_R, 1e-4), 4)
                q = q[np.linalg.norm(q - np.roll(q, 1, 0), axis=1) > 1e-4]
            q = resample(q, .04, not mid)
            pt = sh.front(q)
            if mid:
                pt[0, 1] = pt[-1, 1] = 0.0
            self.loops["glass_" + key] = pt
            self.region(pt, ("mat", "glass_cab", .002), not mid)
            e = sh.shift(pt, .004, not mid)
            sh.wall(self.skin, pt, e, -.0022, -.010, "gasket", not mid)

    def headlight(self):
        """E6 系の頬の前照灯のくぼみ。中の部品とカバーガラスは details.headlight が作る"""
        h, sh = S.HEADLIGHT, self.sh
        q = sh.near(spline_corner(h["outline"], .03))
        self.loops["headlight"] = q
        b = sh.shift(q, .008)
        self.region(q, "void")
        self.region(b, ("mat", "glass_lamp", .002))
        sh.wall(self.skin, q, b, 0, -.004, "gasket")
        sh.ring(self.skin, q, b, -.004, "gasket")

    def under_nose(self):
        """鼻の下: 排障器を納める暗い口。面を少し奥へ下げ、材質を変える"""
        d0, d1 = S.PLOW["d"][0] - .28, S.PLOW["d"][1] + .10
        y = np.concatenate([np.linspace(0, S.PLOW["y"] - .22, 16), np.full(1, S.PLOW["y"] - .16)])
        f = [(d0 + .30 * (v / S.PLOW["y"]) ** 2, v) for v in y] + [(d1, S.PLOW["y"] - .16)]
        q = np.array([(d, self.bottom(d, v)) for d, v in f])
        q[0, 1] = 1.0
        loop = np.vstack([q, [(d1, 1.0)]])
        self.region(loop, "void", False)
        self.sh.wall(self.skin, q, self.sh.shift(q, .01, False), 0, -.10, "white" if "white" in S.PAINTS else "under", False)
        a = np.stack([X_(q[:, 0]), self.sh.pos(q)[:, 1], self.sh.pos(q)[:, 2] + .10], 1)
        self.skin.quads(a * [1, 0, 1], a, [0, 0, -1], None, "under_dark")
        self.loops["mouth"] = q

    def bottom(self, d, y):
        """底の面で、中心から y の位置の q"""
        r, _ = self.sh._row(d)
        k = np.where(r[:, 0] >= y)[0]
        return self.sh.q[k[-1]] if len(k) else .8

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
        """乗務員扉と、両脇の握り棒の細長いくぼみ"""
        self.door(S.CREW_DOOR, S.CREW_WIN, .008)
        for x0, x1, z0, z1 in S.CREW_SLOTS:
            self.box_hole(self.split(self.rr(x0, x1, z0, z1, .020, 4, .12)), .055, "gap")
        if S.CREW_STEP:                                                    # 足掛け: 明るいくぼみの中に踏み板 2 段
            x0, x1, z0, z1 = S.CREW_STEP
            self.box_hole(self.rr(*S.CREW_STEP, .020, 4, .12), .130, "alu")
            y = self.sh.pos(self.sh.side([(.5 * (x0 + x1), z1 - .05)]))[0, 1]
            for z in (z1 - .030, z0 + .020):
                box(self.skin, (X_(.5 * (x0 + x1)), y - .062, z), EYE, (.5 * (x1 - x0) - .004, .056, .010), "louver", .002)

    def side_parts(self):
        st, f = S.STYLE, .014
        if S.HEAD:
            self.crew_door()
        for q in st["doors"]:
            self.door(q["box"], q["win"], .008, q["leaf"], q["frame"])
        for x0, x1, z0, z1, r in S.WINDOWS:
            self.pane(self.rr(x0, x1, z0, z1, r, 9, .12), "glass_side", .014, .012)
        for c in st["dest"]:
            self.pane(self.rr(c - S.DEST_W / 2 - f, c + S.DEST_W / 2 + f, S.DEST_Z[0] - f, S.DEST_Z[1] + f, .022, 5), "led", f, .002, reveal=0, lip=.001)
        for c in st["leds"]:
            self.pane(self.rr(c - S.LED_W / 2 - .008, c + S.LED_W / 2 + .008, S.LED_Z[0] - .008, S.LED_Z[1] + .008, .018, 5), "led_small", .008, .002, reveal=0, lip=.001)
        for x0, x1 in st["covers"]:
            self.groove(self.rr(x0, x1, *S.COVER_Z, .040, 5), .004, .005, "seam", closed=True)

    def gaps(self):
        """車体と床下カバーのすき間 [(d0, d1, z0, z1)]"""
        return [(S.GROOVE_D if S.HEAD else S.D0, S.D_END, *S.GROOVE_Z)]

    def skirt(self):
        """床下カバー: 車体とのすき間、縦の継ぎ目、吸気口、点検ふた"""
        sh = self.sh
        for g in self.gaps():
            self.slot(*g, .030)
        top = lambda x: sh.side([(x, S.GROOVE_Z[0] - .004)])[0, 1]
        low = lambda x: sh.side([(x, S.FLANGE_Z[1] + .008)])[0, 1]
        for x in self.S["seams"] + ([S.GROOVE_D] if S.HEAD else []):
            self.groove(np.stack([np.full(12, x), np.linspace(top(x), low(x), 12)], 1), .006, .012)
        for x0, x1 in self.S["louvers"]:
            self.louver(x0, x1, *S.LOUVER_Z)
        for x0, x1 in self.S["hatches"]:
            self.groove(self.rr(x0, x1, .50, .76, .012, 3), .005, .006, closed=True)

        # 裾の丸みに沿う横の線。継ぎ目や吸気口のあいだを大きな三角形がまたがないようにする
        lou = self.S["louvers"]
        e = sorted([S.GROOVE_D if S.HEAD else S.D0, S.D_END] + self.S["seams"])
        for z in np.arange(S.FLANGE_Z[1] + .028, S.GROOVE_Z[0] - .02, .042):
            for a, b in zip(e[:-1], e[1:]):
                cut = [(a, b)]
                for x0, x1 in (lou if S.LOUVER_Z[0] - .015 < z < S.LOUVER_Z[1] + .015 else []):
                    if a < x0 < b:
                        cut = [(a, x0), (x1, b)]
                for p, q in cut:
                    if q - p > .06:
                        d = np.linspace(p + .015, q - .015, max(2, int((q - p) / .6) + 2))
                        self.patch.line(self.clip(sh.uv(sh.side(np.stack([d, d * 0 + z], 1)))))

    def louver(self, x0, x1, z0, z1, n=9):
        """横長の羽根が並ぶ吸気口"""
        sh = self.sh
        loop = self.rr(x0, x1, z0, z1, .012, 2, .25)
        self.region(loop, "void")
        sh.wall(self.skin, loop, sh.shift(loop, .004), 0, -.07, "under")
        self.fill(self.skin, sh.pos(loop, -.07), sh.nor(loop).mean(0), "under_dark")
        g = np.linspace(z0 + .004, z1 - .004, n + 1)
        x = [x0 + .006, x1 - .006]
        skin = "white" if S.HOOD != "red" else S.HOOD
        for a, b in zip(g[:-1], g[1:]):                                    # 羽根は車体と同じ色。外の面が広く、すき間は細い [写真]
            h = b - a
            q = [sh.side([(v, z) for v in x]) for z in (a + .06 * h, a + .72 * h)]
            A, B = (sh.pos(p, -.003) for p in q)
            self.skin.quads(A, B, unit(sh.nor(q[0])), sh.tex(q[0]), skin)
            C, D = (sh.pos(sh.side([(v, z) for v in x]), -.045) for z in (a - .20 * h, a + .50 * h))
            self.skin.quads(A, C, [0, .3, -1], None, "louver")
            self.skin.quads(B, D, [0, .2, 1], sh.tex(q[1]), skin)
        for v in np.linspace(x0, x1, max(2, round((x1 - x0) / .38)) + 1)[1:-1]:       # 縦の桟
            p = sh.side([(v, z) for z in np.linspace(z0, z1, 7)])
            for e, n_ in ((-.007, [1, 0, 0]), (.007, [-1, 0, 0])):
                self.skin.quads(sh.pos(p, -.002) + [e, 0, 0], sh.pos(p, -.05) + [e, 0, 0], np.array(n_) * -1 * np.sign(e) * np.sign(n_[0]) * -1, None, skin)
            self.skin.quads(sh.pos(p, -.002) - [.007, 0, 0], sh.pos(p, -.002) + [.007, 0, 0], sh.nor(p), sh.tex(p), skin)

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
            sh.wall(self.skin, c, sh.shift(c, .01, False), 0, -.03, "under", False)
            for d, q0 in ((d0, c[0, 1]), (d1, c[-1, 1])):
                ln = np.stack([np.full(6, d), np.linspace(q0, 1, 6)], 1)
                self.skin.quads(sh.pos(ln), sh.pos(ln, -.03), [1 if d == d1 else -1, 0, 0], None, "under")
            self.wells.append((d0, d1, c))

    def floor(self):
        """床下の平らな底と、スカート下端の縁"""
        a = S.PLOW["d"][1] + .12 if S.HEAD else S.D0
        d = self.rows(a, S.D_END)
        q = self.sh.side(np.stack([d, d * 0 + S.FLANGE_Z[1]], 1))
        self.region(np.vstack([q, [(S.D_END, 1.0), (a, 1.0)]]), ("mat", "under", 0.0))

    # ---- まとめ --------------------------------------------------------------------
    def build(self):
        sh = self.sh
        self.paint_lines()
        self.floor()
        self.skirt()
        self.arches()
        self.side_parts()
        if S.HEAD:
            self.windscreen()
            self.cover_seam()
            self.under_nose()
            if S.HEADLIGHT:
                self.headlight()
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
