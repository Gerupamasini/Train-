"""車体の外板: 塗り分け、客用扉、窓、乗務員扉、点検ふた、ルーバー。

曲面 (shell.Shell) の展開面に境目をすべて線として引いてから三角形に分けるので、塗り分けも窓も
三角形の辺になる（画像にも boolean にも頼らない）。左側の座標で片側ずつ作り、右側は鏡像にする。
"""
import numpy as np

import shell as H
import spec as S
from lib.shapes import box, disc, tube
from lib.soup import Patch, Soup, inside, offset_loop, resample, rrect, unit

GLASS = ("glass_side", "glass_cab", "glass_frost")


class Skin:
    def __init__(self, car, side, variant, lite=False):
        self.car, self.side, self.variant, self.lite = car, side, variant, lite
        self.head = car != "M"
        self.sh = H.Shell(self.head)
        self.w = S.side(car, side)
        self.p1 = S.P0 + S.LENGTH - S.BODY_END
        self.p0 = 0.0 if self.head else S.P0 + S.BODY_END
        k = 2.0 if lite else 1.0
        ps = np.arange(self.p0 + .5, self.p1 - .2, .75)
        if self.head:
            ps = np.r_[np.linspace(0, S.U1, int(18 / k)), np.linspace(S.U1, S.U2, int(13 / k))[1:], np.linspace(S.U2, S.P0 + S.D_BLEND, int(16 / k))[1:], np.arange(S.P0 + S.D_BLEND + .7, self.p1 - .2, .75)]
        ps = np.r_[self.p0, ps, self.p1]
        zs = np.r_[np.linspace(S.Z_BOT, S.Z_TUCK, 5 if lite else 9), np.linspace(S.Z_TUCK, 3.28, 4 if lite else 8)[1:]]
        v0 = H.v_of(3.28)
        vs = np.r_[H.v_of(zs), v0 + (H.VMAX - v0) * np.r_[np.linspace(0, .22, 5 if lite else 9)[1:], np.linspace(.22, 1, int(18 / k))[1:]]]
        self.patch = Patch(np.unique(np.round(ps, 6)), np.unique(np.round(vs, 6)), .012 * k, rows_from=S.P0 + S.D_BLEND if self.head else self.p0)
        self.regs, self.skin, self.glass = [], Soup(), Soup()
        self.zones = [(r, np.array(q, float)) for r, q in S.zones(variant, car, side)]
        roof = S.ROOF_EDGE + [(0, 3.66), (40, 3.66), (40, 3.335)] if self.head else [(0, 3.335), (0, 3.66), (40, 3.66), (40, 3.335)]
        self.roof = self.curve(roof)

    # ---- 塗り分け -----------------------------------------------------------------
    def paint(self, pz):
        """点 (p, z) の色の役割"""
        pz = np.asarray(pz, float).reshape(-1, 2)
        out = np.full(len(pz), "base", dtype=object)
        for role, q in self.zones:
            out[inside(q, pz)] = role
        return out

    def _zone_lines(self):
        for q in [resample(q, .12 if self.head else .6, True) for _r, q in self.zones] + [self.roof]:
            a = q
            b = np.roll(a, -1, 0)
            e = lambda t: (t[:, 0] <= self.p0 + 1e-6) | (t[:, 0] >= self.p1 - 1e-6) | (t[:, 1] >= S.Z_TOP) | (t[:, 1] <= S.Z_BOT)
            # 範囲の中に入っている連なりだけを引く
            c = self.clip(a)
            out = e(a) & e(b)
            run = []
            n = len(a)
            st = int(np.argmax(out)) + 1 if out.any() else 0
            for i in range(st, st + n + (0 if out.any() else 1)):
                i %= n
                if not run:
                    run = [c[i]]
                if out[i]:
                    if len(run) > 1:
                        self.patch.line(np.array(run))
                    run = []
                else:
                    run.append(c[(i + 1) % n])
            if len(run) > 1:
                self.patch.line(np.array(run))

    def curve(self, q):
        """屋根の境目を、断面に沿った長さで細かく分ける（高さで分けると、平らな屋根の上で粗くなる）"""
        q = np.asarray(q, float)
        a = resample(np.stack([q[:, 0], H.v_of(np.minimum(q[:, 1], S.Z_TOP))], 1), .05, True)
        return np.stack([a[:, 0], H.z_of(a[:, 1]) + 1e-6 * (a[:, 1] > H.VMAX - 1e-6)], 1)

    # ---- 下請け -------------------------------------------------------------------
    def clip(self, pz):
        pz = np.array(pz, float)
        return np.stack([np.clip(pz[:, 0], self.p0, self.p1), H.v_of(np.clip(pz[:, 1], S.Z_BOT, S.Z_TOP))], 1)

    def border(self, pz, closed=True):
        uv = self.clip(pz)
        self.patch.line(uv, closed)
        return uv

    def region(self, pz, what):
        """what: "void" = 穴、("mat", 材質, 深さ)、("paint", 深さ)"""
        self.regs.append((self.border(pz), what))

    def strip(self, a, da, b, db, mat, sg=1, closed=True):
        """線 a（深さ da）と線 b（深さ db）の間の面。sg = 1: くぼみの壁、-1: 出っ張りの外側"""
        a, b = np.asarray(a, float), np.asarray(b, float)
        A, B, N = self.sh.at(a, da), self.sh.at(b, db), self.sh.normal(a)
        i = (np.arange(len(a)) + 1) % len(a) if closed else np.minimum(np.arange(len(a)) + 1, len(a) - 1)
        j = np.arange(len(a)) - 1 if closed else np.maximum(np.arange(len(a)) - 1, 0)
        t = unit(A[i] - A[j])
        area = np.sum(a[:, 0] * np.roll(a[:, 1], -1) - np.roll(a[:, 0], -1) * a[:, 1]) if closed else 1
        inw = np.cross(N, t) * (-1 if area > 0 else 1)
        d = B - A
        if np.abs(d).max() < 1e-9:
            return
        n = unit(np.cross(t, np.where(np.linalg.norm(d, axis=1, keepdims=True) < 1e-9, N, d)))
        ref = N * 1.0 + inw * sg * (1.0 if np.allclose(a, b) else .2)
        n *= np.sign(np.einsum("ij,ij->i", n, ref))[:, None]
        T = H.tex(self.car, a[:, 0], H.v_of(a[:, 1]))
        if mat == "paint":
            q = .5 * (a + np.roll(a, -1, 0)) if closed else .5 * (a[1:] + a[:-1])
            mat = self.paint(q)
        self.skin.quads(A, B, n, T, mat, closed)

    def groove(self, pz, w=.006, depth=.006, mat="gap", closed=False):
        """線に沿った継ぎ目（細い溝）"""
        pz = np.asarray(pz, float)
        if closed:
            a, b = offset_loop(pz, -w / 2), offset_loop(pz, w / 2)
            self.regs.append((self.border(a), ("mat", mat, 0.0)))
            self.regs.append((self.border(b), "keep"))
            return
        t = unit(np.gradient(pz, axis=0))
        n = np.stack([-t[:, 1], t[:, 0]], 1) * w / 2
        self.region(np.vstack([pz + n, (pz - n)[::-1]]), ("mat", mat, 0.0 if self.lite else depth))

    def rr(self, a, b, z0, z1, r, n=6, step=.25):
        return self.split(resample(rrect(a, b, z0, z1, r, 3 if self.lite else n), step, True))

    def split(self, lp):
        """塗り分けの高さで点を足す（開口の壁の色が、外板の境目とそろう）"""
        for z in sorted({round(p[1], 4) for _r, q in self.zones for p in q}):
            a, b = lp[:, 1] - z, np.roll(lp[:, 1], -1) - z
            k = np.where(a * b < -1e-9)[0]
            if len(k):
                f = (a[k] / (a[k] - b[k]))[:, None]
                lp = np.insert(lp, k + 1, lp[k] * (1 - f) + np.roll(lp, -1, 0)[k] * f, 0)
        return lp

    def pane(self, loop, gmat, rubber=.022, depth=.010, lip=.004, base=0.0, reveal=.10, rmat="lining"):
        """黒い H ゴムで留めた窓"""
        a, b = loop, offset_loop(loop, rubber)
        self.region(a, "void")
        self.regs.append((self.border(b), ("mat", gmat, base if self.lite else base + depth)))
        if self.lite:
            self.strip(a, base, b, base, "gasket")
            return
        m = offset_loop(loop, rubber * .5)
        self.strip(a, base, a, base - lip * .6, "gasket", -1)
        self.strip(a, base - lip * .6, m, base - lip, "gasket")
        self.strip(m, base - lip, b, base - lip * .4, "gasket")
        self.strip(b, base - lip * .4, b, base + depth, "gasket")
        if reveal:
            self.strip(b, base + depth + .002, b, base + reveal, rmat)

    # ---- 客用扉 -------------------------------------------------------------------
    def door(self, d):
        """両開き扉。55 mm 奥まっている"""
        h, z0, z1 = S.DOOR
        c, dp = d + S.P0, .055
        if self.lite:
            lp = self.rr(c - h, c + h, z0, z1, .01)
            self.region(lp, ("paint", dp))
            self.strip(lp, 0, lp, dp, "paint")
        else:
            top = rrect(c - h, c + h, z0, z1, .06, 5)[12:]    # 上の角だけ丸い
            lp = self.split(resample(np.vstack([[(c - h, z0), (c + h, z0)], top]), .2, True))
            fl = offset_loop(lp, -.012)                       # 開口のふちの折り返し
            self.region(fl, "void")
            self.strip(fl, 0, lp, -.006, "paint")
            self.strip(lp, -.006, lp, dp, "paint")
            self.regs.append((self.border(lp), ("paint", dp)))
            self.groove(np.array([(c, z) for z in np.r_[z0 + .004, np.linspace(z0 + .1, z1 - .1, 9), z1 - .004]]), .014, dp + .003, "gasket")
        a, b, w0, w1, r = S.DOOR_WIN
        for s in (-1, 1):
            q = sorted((c + s * a, c + s * b))
            self.pane(self.rr(*q, w0, w1, r), "glass_side", .018, .008, .003, dp, .034, "steel")
        self.sill(d, h, z0)
        if self.lite:
            return
        for s in (-1, 1):                                     # 半自動扉の引手
            f = lambda z, o: self.sh.at((c + s * .052, z), dp - o)
            tube(self.skin, [f(2.115, .0), f(2.118, .026), f(2.135, .032), f(2.265, .032), f(2.282, .026), f(2.285, .0)], .008, "brass", 6)
            for z in (2.10, 2.30):
                disc(self.skin, f(z, 0), self.sh.normal((c, z)), .010, "brass", 8, .003)

    def sill(self, c, h, z, out=.028):
        """くつずり（ステンレスの踏み板）"""
        y = H.half(z)
        box(self.skin, (10 - c, y + out / 2 - .012, z - .012), np.eye(3), (h + .025, out / 2 + .012, .011), "steel", .003)

    # ---- 窓 -----------------------------------------------------------------------
    def unit_window(self, c, w):
        """2 段式ユニット窓: 外枠の板、上下の障子（アルミ）。c = 中心の d"""
        z0, z1 = S.Z_WIN
        fr, p = .042, c + S.P0
        o = self.rr(p - w / 2 - fr, p + w / 2 + fr, z0 - fr, z1 + fr + .01, .012, 2)
        i = self.rr(p - w / 2, p + w / 2, z0 - .012, z1, .006, 2)
        zm = .5 * (z0 + z1) + .005
        y = S.HALF
        G = self.glass
        if self.lite:
            self.region(i, ("mat", "glass_side", .02))
            self.strip(i, 0, i, .02, "paint")
            box(self.skin, (10 - c, y - .010, zm), np.eye(3), (w / 2, .008, .016), "alu")
            return
        up = -.005
        self.region(o, ("paint", up))
        self.strip(o, 0, o, up, "paint", -1)
        self.regs.append((self.border(i), "void"))
        self.strip(i, up, i, .034, "paint")
        self.strip(i, .034, i, .100, "lining")
        for z in (z0 - .03, .5 * (z0 + z1), z1 + .03):        # 枠を留めるねじ
            for s in (-1, 1):
                disc(self.skin, (10 - c + s * (w / 2 + .022), y + .005, z), [0, 1, 0], .006, "bolt", 6, .0015)

        def sash(a, b, dy, st):
            """障子 1 枚。a, b = 上下の端、dy = 外板からの深さ、st = 框の幅（左右, 下, 上）"""
            s, lo, hi = st
            Y = y - dy
            for s_ in (-1, 1):
                box(self.skin, (10 - c + s_ * (w / 2 - s / 2), Y, .5 * (a + b)), np.eye(3), (s / 2, .011, (b - a) / 2), "alu", .002)
            box(self.skin, (10 - c, Y, a + lo / 2), np.eye(3), (w / 2 - s, .011, lo / 2), "alu", .002)
            box(self.skin, (10 - c, Y, b - hi / 2), np.eye(3), (w / 2 - s, .011, hi / 2), "alu", .002)
            q = np.array([(10 - c - w / 2 + s, Y, a + lo), (10 - c + w / 2 - s, Y, a + lo), (10 - c + w / 2 - s, Y, b - hi), (10 - c - w / 2 + s, Y, b - hi)])
            G.polygon(q, [0, 1, 0], None, "glass_side")
        sash(zm - .02, z1, .020, (.024, .030, .022))
        sash(z0 - .012, zm + .02, .046, (.024, .046, .026))
        # 下段の開け閉めのつまみ（外からも見える錠）
        for s in (-1, 1):
            box(self.skin, (10 - c + s * (w / 2 - .012), y - .012, zm - .05), np.eye(3), (.010, .010, .032), "alu", .003)

    def louver(self, a, b, ribs=True):
        """雪切室の外気取り入れ口（縦の筋の入った板）"""
        z0, z1 = 2.20, 3.07
        o = self.rr(a, b, z0, z1, .01, 2)
        if self.lite:
            self.groove(o, .008, closed=True)
            return
        self.region(o, ("paint", -.008))
        self.strip(o, 0, o, -.008, "paint", -1)
        y = S.HALF + .008
        n = int((b - a - .06) / .034)
        col = self.paint([(.5 * (a + b), .5 * (z0 + z1))])[0]
        for i in range(n):
            x = 10 - (a - S.P0 + .03 + (i + .5) * (b - a - .06) / n)
            box(self.skin, (x, y + .003, .5 * (z0 + z1)), np.eye(3), (.009, .006, (z1 - z0) / 2 - .05), col, .004)
        for z in (z0 + .025, z1 - .025):
            for x in (a + .025, .5 * (a + b), b - .025):
                disc(self.skin, (10 - x + S.P0, y, z), [0, 1, 0], .008, "bolt", 6, .003)

    # ---- 組み立て -------------------------------------------------------------------
    def build(self):
        P0, w = S.P0, self.w
        self._zone_lines()
        for d in S.DOORS:
            self.door(d)
        for d, wd in w["pocket"]:
            self.pane(self.rr(P0 + d - wd / 2, P0 + d + wd / 2, *S.Z_POCKET, .085), "glass_side")
        for d, wd in w["unit"]:
            self.unit_window(d, wd)
        for a, b in w["louver"]:
            self.louver(P0 + a, P0 + b)
        a = S.DEST
        self.pane(self.rr(P0 + w["dest"] - a[0] / 2, P0 + w["dest"] + a[0] / 2, a[1], a[2], .04), "dest_side", .020, .008, .004, 0, 0)
        if w["wc"]:
            q = w["wc"]
            self.pane(self.rr(P0 + q[0], P0 + q[1], q[2], q[3], .05), "glass_frost")
        if self.head:
            self.cab()
        if not self.lite:
            self.panels()
        self.finish()
        return self

    def cab(self):
        """前面窓、貫通路の穴、乗務員扉、乗務員室の小窓"""
        a, b, z0, z1 = S.FW
        lp = resample(np.vstack([rrect(a, b, z0, z1, .10, 7)[:8], rrect(a, b, z0, z1, .055, 6)[7:21], rrect(a, b, z0, z1, .10, 7)[24:]]), .05 if not self.lite else .12, True)
        self.pane(lp, "glass_cab", .024, .010, .006, 0, .08, "cab_wall")
        q0, q1 = S.FW_POST
        if self.lite:
            self.region([(q0, z0 + .024), (q1, z0 + .024), (q1, z1 - .024), (q0, z1 - .024)], ("mat", "alu", -.002))
        else:                                                # 縦の桟は、ガラスの上にかぶさる押さえ金
            zz = np.linspace(z0 + .02, z1 - .02, 5)
            for p0, p1, d0, d1, m in ((q0 - .010, q0, .010, -.004, "gasket"), (q0, q0 + .008, -.004, -.012, "alu"), (q0 + .008, q1 - .008, -.012, -.012, "alu"), (q1 - .008, q1, -.012, -.004, "alu"), (q1, q1 + .010, -.004, .010, "gasket")):
                A, B = [self.sh.at(np.stack([np.full(5, p), zz], 1), d) for p, d in ((p0, d0), (p1, d1))]
                n = np.cross(B - A, [0, 0, 1.0])
                N = self.sh.normal(np.stack([np.full(5, p0), zz], 1))
                n = unit(n * np.sign(np.einsum("ij,ij->i", n, N))[:, None])
                self.skin.quads(A, B, n, None, m)
        f = S.FLEAF
        self.region([(0, 1.20), (f["half"] + .03, 1.20), (f["half"] + .03, f["z1"] + .03), (0, f["z1"] + .03)], "void")
        n = [(0, 1.0), (.335, 1.0), (.335, 1.10), (.325, 1.135), (.295, 1.150), (0, 1.150)]     # 連結器の上の切り欠き
        self.region(n, "void")
        if not self.lite:
            self.strip(n[1:], 0, n[1:], .05, "gap", closed=False)
        c0, c1 = self.w["crew"]
        P0 = S.P0
        lp = self.rr(P0 + c0, P0 + c1, 1.265, 3.125, .03, 4)
        if self.lite:
            self.groove(lp, .008, closed=True)
        else:
            self.region(offset_loop(lp, -.010), "void")
            self.strip(offset_loop(lp, -.010), 0, lp, -.004, "paint")
            self.strip(lp, -.004, lp, .022, "paint")
            self.regs.append((self.border(lp), ("paint", .022)))
        m = .5 * (c0 + c1) + P0
        self.pane(self.rr(m - .165, m + .165, 2.20, 3.02, .035), "glass_side", .020, .008, .003, .022 if not self.lite else 0, .06, "cab_wall")
        if self.w["cabwin"]:
            a, b = self.w["cabwin"]
            self.pane(self.rr(P0 + a, P0 + b, 2.565, 3.13, .03), "glass_side", .018, rmat="cab_wall", reveal=.08)
        if not self.lite:                                    # 乗務員扉の下の足掛け穴
            r = self.rr(m - .10, m + .06, 1.315, 1.415, .008, 2)
            self.region(r, "void")
            self.strip(r, .022, r, .09, "steel_dark")
            self.skin.polygon(self.sh.at(r, .09), self.sh.normal(r).mean(0), None, "gap")
            self.sill(m - P0, .27, 1.262)

    def panels(self):
        """扉の両脇の点検ふた、縦長の小さなふた"""
        P0 = S.P0
        c0 = self.w["crew"][1] if self.head else 0
        own = [(d + s * 1.16 - .28, d + s * 1.16 + .28, 1.155, 1.390) for d in S.DOORS for s in (-1, 1)] + [(12.58, 12.70, 1.22, 1.50)]
        for a, b, z0, z1 in own:
            if a < c0 + .06 and self.head:
                a = c0 + .10
                if b - a < .2:
                    continue
            self.groove(self.rr(P0 + a, P0 + b, z0, z1, .018, 3, .2), .0045, closed=True)
            for x in (a + .022, b - .022):
                for z in (z0 + .022, z1 - .022):
                    disc(self.skin, self.sh.at((x + P0, z)), self.sh.normal((x + P0, z)), .008, "bolt", 6, .0025)

    def finish(self):
        uv, tri = self.patch.triangulate()
        q = uv[tri]
        c = q.mean(1)
        z = H.z_of(c[:, 1])
        n = len(tri)
        mat, dep, live = np.full(n, "", object), np.zeros(n), np.ones(n, bool)
        for lp, what in self.regs:
            k = inside(lp, c)
            if what == "void":
                live[k] = False
            elif what == "keep":
                live[k], mat[k], dep[k] = True, "", 0.0
            elif what[0] == "mat":
                live[k], mat[k], dep[k] = True, what[1], what[2]
            else:
                live[k], mat[k], dep[k] = True, "", what[1]
        pz = np.stack([c[:, 0], z], 1)
        rf = inside(self.clip(self.roof), c) & (z > 3.3)
        col = self.paint(pz)
        col[rf] = "roof"
        m = np.where(mat == "", col, mat)
        P = self.sh.base(q[..., 0], q[..., 1])
        N = self.sh.nor(q[..., 0], q[..., 1])
        P = P - N * dep[:, None, None]
        T = H.tex(self.car, q[..., 0], q[..., 1])
        T = self.sign_uv(T, m, P)
        g = np.isin(m, GLASS)
        for soup, k in ((self.skin, live & ~g), (self.glass, live & g)):
            soup.add(P[k], N[k], T[k], m[k])

    def sign_uv(self, T, m, P):
        """側面の行先表示は、板いっぱいに画像を貼る（右側は鏡像にするので左右を入れ替える）"""
        k = m == "dest_side"
        if k.any():
            w, z0, z1 = S.DEST
            s = (10 - P[k][..., 0] - self.w["dest"]) / (w - .04) + .5
            if self.side == "R":
                s = 1 - s
            T[k] = np.stack([s, .5 * (P[k][..., 2] - z0 - .02) / (z1 - z0 - .04)], -1)     # 画像の下半分
        return T
