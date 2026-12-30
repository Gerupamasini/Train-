"""8 駅の組み立て（大宮・熊谷・本庄早稲田・高崎・上毛高原・長岡・燕三条・新潟）。寸法は stations_spec.py。

直線の線路の座標（x 前、y 左 = −o、z レール面から）で作り、最後に下り線の実際の曲がりに沿わせる。
高架橋の床版と柱はシミュレーターの部品（blender/wayside）が受け持ち、ここではホーム・上屋・側壁・1 階の外壁・駅ビルを作る。
"""
import numpy as np
from shapely.geometry import Polygon, box

import parts as P
import spec as S
from data import LINES, Frame, T
from lib.civil import Model
from materials import TILE, sign2_uv
from stations_spec import BASE, STATIONS

TOP, EDGE = 1.25, 1.76
D = LINES["D"]


def frame(key):
    return Frame("D", float(T["center"][STATIONS[key]["name"]]))


class Station:
    def __init__(self, key, lod):
        self.q, self.lod, self.m, self.F = STATIONS[key], lod, Model(TILE), frame(key)
        self.key, self.c = key, float(T["center"][self.q["name"]])
        x = np.linspace(-15, 15, 4)
        lo = [self.F.ground(x, x * 0 - o) for o in (self.q["base"]["left"] - 4, self.q["base"]["right"] + 4)]
        self.G = [float(np.median(v)) for v in lo]              # 地面の高さ（左、右）
        self._off = {}

    def off(self, k):
        """線 k の、下り線から右への距離とレール面の高さの差（x の関数）。"""
        if k not in self._off:
            L = LINES[k]
            l = np.linspace(L.l[0], L.l[-1], max(2, int((L.l[-1] - L.l[0]) / 5)))
            X, Y, z, _ = L.at(l)
            X0, Y0, _, _ = D.at(self.c)
            i = np.hypot(X - X0, Y - Y0) < 420
            if i.sum() < 2:                                      # この駅を通らない線（大宮の上越上り線）
                self._off[k] = None, None, (1e9, -1e9)
                return self._off[k]
            s, o = D.project(np.c_[X, Y][i])
            j = np.argsort(s)
            s, o, dz = s[j] - self.c, o[j], z[i][j] - D.at(s[j])[2]
            self._off[k] = (lambda x: np.interp(x, s, o)), (lambda x: np.interp(x, s, dz)), (s[0], s[-1])
        return self._off[k]

    def edge(self, e, side):
        """ホームの縁の右への距離（x の関数）。e: 線の名前か数。side: 線路から見たホームの側"""
        if isinstance(e, str):
            f = self.off(e)[0]
            return lambda x: f(x) + side * EDGE
        return lambda x: np.full(np.shape(x), float(e))

    # ---- ホーム ----

    def platform(self, a, b, left, right):
        m, lod, q = self.m, self.lod, self.q
        cut = [x + d for x in q["stairs"] for d in (0, 9.0)] + [x + d for x in q["waiting"] for d in (0, 12.0)]
        x = np.unique(np.r_[np.linspace(a, b, 42 if not lod else 14), [v for v in cut if a < v < b]])
        fl, fr = self.edge(left, 1), self.edge(right, -1)
        L, R = fl(x), fr(x)
        k = R - L > 1.2
        x, L, R = x[k], L[k], R[k]
        strip = lambda u, v: Polygon(np.r_[np.c_[x, -u], np.c_[x, -v][::-1]]).buffer(0)
        g = strip(L, R)
        mid = lambda v: float((fl(v) + fr(v)) / 2) + (0 if isinstance(left, str) and isinstance(right, str) else (-.6 if isinstance(right, str) else .6))
        holes = [(v, v + 9.0, mid(v + 4.5)) for v in q["stairs"] if x[0] + 12 < v < x[-1] - 20]
        for u, v, c in holes:
            g = g.difference(box(u, -c - 1.5, v, -c + 1.5))
        m.solid(g, -1.0, TOP, "asphalt", "concrete")
        lane = lambda mat, u, v, z: m.solid(strip(u, v), z - .01, z, mat)
        inner = []
        for f, e, s in ((L, left, 1), (R, right, -1)):
            if isinstance(e, str):
                lane("concrete", *sorted((f, f + s * .8), key=lambda q: q[0]), TOP + .004)
                lane("tactile", *sorted((f + s * .8, f + s * 1.1), key=lambda q: q[0]), TOP + .006)
                inner.append((e, s))
        for u, v, c in holes:
            n = 5 if lod else 20
            for i in range(n):
                w, z = v - (v - u) * (i + 1) / n, TOP - 5.4 * (i + 1) / n
                m.box("concrete2", (w, -c - 1.5, z - .3), (w + (v - u) / n, -c + 1.5, z), "y0 y1 b x1")
            for yy, s in ((-c - 1.5, 1), (-c + 1.5, -1)):
                w = np.array([(u, yy, -5), (v, yy, -5), (v, yy, TOP), (u, yy, TOP)], float)
                m.quads("wall", [w[::-s]])
            for c0, c1 in (((u - .12, -c - 1.62), (v, -c - 1.5)), ((u - .12, -c + 1.5), (v, -c + 1.62)), ((u - .12, -c - 1.5), (u, -c + 1.5))):
                m.box("alu", (*c0, TOP), (*c1, TOP + 1.1), "b")
        for v in q["waiting"]:                                   # ガラス張りの待合室
            if not x[0] + 4 < v < x[-1] - 16:
                continue
            c = mid(v + 6)
            w = [(v, -c - 1.7), (v + 12, -c - 1.7), (v + 12, -c + 1.7), (v, -c + 1.7)]
            for i in range(4):
                P.facade(m, w[i], w[(i + 1) % 4], [(TOP, TOP + .8, "alu"), (TOP + .8, TOP + 2.4, "glass", dict(win=(2.0, 1))), (TOP + 2.4, TOP + 2.8, "alu")], lod, 0)
            P.slab(m, "roofwhite", w, TOP + 2.8, TOP + 2.95, "alu")
        if lod:
            return
        uv = sign2_uv()
        for e, s in inner:
            f = fl if s > 0 else fr
            y = lambda v, d: -(float(f(v)) + s * d)
            for v in np.arange(x[0] + 6, x[-1] - 8, 6.25):        # 固定柵（扉の所をあける）
                p, r = (v, y(v, 1.5)), (v + 3.3, y(v + 3.3, 1.5))
                for z in (1.05, .6, .15):
                    m.beam("white", (*p, TOP + z), (*r, TOP + z), .04, .04, caps=False)
                t = np.linspace(0, 1, 6)[:, None]
                w = np.array(p) * (1 - t) + np.array(r) * t
                m.beam("white", np.c_[w, np.full(6, TOP)], np.c_[w, np.full(6, TOP + 1.05)], .03, .03, caps=False)
            for v in np.arange(x[0] + 22, x[-1] - 20, 52.0):
                for dx, k, w, h, zc in ((0, "led", 3.6, .62, 3.3), (18, "nb_" + self.key, 2.9, .88, 3.2)):
                    u, c = v + dx, y(v + dx, 2.7)
                    m.box("black", (u - .09, c - w / 2 - .04, TOP + zc - h / 2 - .04), (u + .09, c + w / 2 + .04, TOP + zc + h / 2 + .04))
                    for d in (-1, 1):
                        m.sign("signs2", (u + d * .1, c, TOP + zc), w, h, (0, d, 0), uv[k]).tube("frame", (u, c + d * w * .42, TOP + zc), (u, c + d * w * .42, 6.7), .03, 5)
        for v in np.arange(x[0] + 12, x[-1] - 12, 26.0):          # ベンチと自動販売機
            if any(u - 5 < v < w + 2 for u, w, _ in holes) or any(u - 5 < v < u + 13 for u in q["waiting"]):
                continue
            c = -mid(v)
            m.box("bench", (v, c - .25, TOP + .4), (v + 3, c + .25, TOP + .46)).box("galv", (v + .4, c - .2, TOP), (v + .6, c + .2, TOP + .4), "b").box("galv", (v + 2.4, c - .2, TOP), (v + 2.6, c + .2, TOP + .4), "b")
            for i in range(2):                                     # 自動販売機 2 台
                u = v + 6 + i * 1.1
                m.box(("red", "white", "blue")[(int(v) + i) % 3], (u, c - .38, TOP), (u + 1.0, c + .38, TOP + 1.83), "b")
                for s in (-1, 1):
                    m.box("glassdark", (u + .08, c + s * .38 - .01, TOP + .95), (u + .92, c + s * .38 + .01, TOP + 1.72)).box("dark", (u + .15, c + s * .38 - .012, TOP + .25), (u + .85, c + s * .38 + .012, TOP + .45))

    # ---- 壁と屋根 ----

    def wall(self, x, o, rows, ztop, side, pitch=9.0):
        """x 方向の側壁。side: 外の向き（−1 左、1 右）。rows: [(下端, 上端か None, 材質, 窓割り)]"""
        n = max(1, round((x[1] - x[0]) / (pitch if not self.lod else 3 * pitch)))
        u = np.linspace(*x, n + 1)
        for a, b in zip(u, u[1:]):
            p, q = ((a, -o), (b, -o)) if side > 0 else ((b, -o), (a, -o))
            r = []
            for z0, z1, mat, *w in rows:
                z1 = ztop if z1 is None else min(z1, ztop)
                if z1 - z0 > .05:
                    r.append((z0, z1, mat, dict(win=w[0]) if w else dict(inner="wall")))
            P.facade(self.m, p, q, r, self.lod, 0)
        if not self.lod:
            m, y = self.m, -o - side * .04
            z0, z1 = rows[0][0], min(ztop, rows[-1][1] or ztop)
            m.beam("concrete2", np.c_[u, np.full(len(u), y), np.full(len(u), z0)], np.c_[u, np.full(len(u), y), np.full(len(u), z1)], .32, .12, caps=False)
            m.box("alu", (x[0], y - .12, z1), (x[1], y + .12, z1 + .14))

    def lights(self, x, o, z):
        v = np.arange(x[0] + 2, x[1] - 3, 5.0)
        self.m.box("lamp", np.c_[v, np.full(len(v), -o - .07), np.full(len(v), z - .07)], np.c_[v + 2.5, np.full(len(v), -o + .07), np.full(len(v), z)], "t")

    def surface(self, x, prof, mat, t=.16, light=None):
        """屋根面: prof [(右への距離, 高さ)] を x 方向に伸ばす。上は mat、下は暗い色。"""
        m = self.m
        n = max(1, round((x[1] - x[0]) / (9.0 if not self.lod else 27.0)))
        u = np.linspace(*x, n + 1)
        for i, ((o0, z0), (o1, z1)) in enumerate(zip(prof, prof[1:])):
            for a, b in zip(u, u[1:]):
                q = np.array([(a, -o1, z1), (b, -o1, z1), (b, -o0, z0), (a, -o0, z0)])
                glass = light == i
                m.quads("glass" if glass else mat, [q])
                m.quads("glass" if glass else "roofwhite", [q[::-1] - [0, 0, t]])
        for (o, z), s in ((prof[0], -1), (prof[-1], 1)):          # 軒先
            m.box(mat, (x[0], -o - .06, z - .55), (x[1], -o + .06, z + .06))
        return u

    def ends(self, x, prof, zlow, mat):
        """妻面の幕板。"""
        c = [(-o, z) for o, z in prof]
        for v, s in ((x[0], 1), (x[1], -1)):
            self.m.prism(mat, [(c[-1][0], zlow), (c[0][0], zlow), *c], "yz", v, v + s * .16)

    def canopy(self, q):
        """ホームごとの上屋: 中央がわずかに低い（雨水を集める）屋根と、1 列の柱。"""
        m, (o0, o1), (ze, zc), x = self.m, q["o"], q["z"], q["x"]
        c = (o0 + o1) / 2
        self.surface(x, [(o0, ze), (c, zc), (o1, ze)], q["mat"])
        u = np.arange(x[0] + 4.5, x[1] - 1, 9.0)
        for v in u:
            m.box("frame", (v - .2, -c - .2, TOP), (v + .2, -c + .2, zc - .2), "b t")
            if not self.lod:
                for a, za, b, zb in ((c, zc - .45, o0 + .3, ze - .35), (c, zc - .45, o1 - .3, ze - .35)):
                    m.beam("frame", (v, -a, za), (v, -b, zb), .2, .42, caps=False)
        if not self.lod:
            for o in np.linspace(o0 + .8, o1 - .8, 6):
                z = np.interp(o, [o0, c, o1], [ze, zc, ze]) - .24
                m.beam("frame", (x[0] + .1, -o, z), (x[1] - .1, -o, z), .1, .16, caps=False)
            for o in (c - 1.7, c + 1.7):
                self.lights(x, o, zc - .45)
        for k, s, o in (("left", -1, o0 + .1), ("right", 1, o1 - .1)):
            if q.get(k):
                self.wall(x, o, q[k], ze - .3, s)

    def full(self, q):
        """線路もホームもおおう大屋根。"""
        m, x, prof = self.m, q["x"], q["prof"]
        O, Z = np.array(prof).T
        u = self.surface(x, prof, q["mat"], light=q.get("light"))
        self.ends(x, prof, 7.0, "wall")
        zr = lambda o: float(np.interp(o, O, Z))
        for v in np.r_[x[0] + .4, u[1:-1], x[1] - .4]:
            for o in (O[0] + .35, *q["cols"], O[-1] - .35):
                edge = o in (O[0] + .35, O[-1] - .35)
                m.box("frame", (v - .22, -o - .22, -1.0 if edge else TOP), (v + .22, -o + .22, zr(o) - .6), "b t")
                if not self.lod and not edge:
                    for s in (-1, 1):
                        m.beam("frame", (v, -o, 7.6), (v, -o - s * 2.4, zr(o + s * 2.4) - .7), .16, .22, caps=False)
            for (a, za), (b, zb) in zip(prof, prof[1:]):
                m.beam("frame", (v, -a, za - .5), (v, -b, zb - .5), .22, .62, caps=False)
        if not self.lod:
            for o in np.arange(O[0] + 1.6, O[-1] - 1, 2.6):
                m.beam("frame", (x[0] + .3, -o, zr(o) - .26), (x[1] - .3, -o, zr(o) - .26), .1, .18, caps=False)
            for o in q["cols"]:
                for d in (-2.3, 2.3):
                    self.lights(x, o + d, 7.2)
        self.wall(x, O[0], q["left"], Z[0] - .1, -1)
        self.wall(x, O[-1], q["right"], Z[-1] - .1, 1)

    def deck(self, q):
        """大宮: 線路とホームの上をおおう、屋上駐車場の床。"""
        m, x, (o0, o1), z, t = self.m, q["x"], q["o"], q["z"], q["t"]
        n = 10 if self.lod else 40
        u = np.linspace(*x, n + 1)
        for a, b in zip(u, u[1:]):
            m.box("concrete2", (a, -o1, z), (b, -o0, z + t), "t x0 x1").quads("asphalt", [[(a, -o1, z + t), (b, -o1, z + t), (b, -o0, z + t), (a, -o0, z + t)]])
        for o in (o0, o1):
            m.box("panel", (x[0], -o - .12, z - .6), (x[1], -o + .12, z + t + 1.3))
        for v in x:
            m.box("panel", (v - .12, -o1, z - .6), (v + .12, -o0, z + t + 1.3))
        for v in np.arange(x[0] + 5, x[1], 10.0):
            for c in q["cols"]:
                m.box("concrete", (v - .4, -c - .4, TOP), (v + .4, -c + .4, z), "b t")
            for o in (o0 + .6, o1 - .6):
                m.box("concrete", (v - .4, -o - .4, -1.0), (v + .4, -o + .4, z), "b t")
            if not self.lod:
                m.box("concrete2", (v - .3, -o1 + .5, z - .8), (v + .3, -o0 - .5, z), "t")
        if not self.lod:                                         # 駐車ますの白線と、とまっている車
            r = np.random.default_rng(151)
            for o in np.arange(o0 + 3, o1 - 7, 13.0):
                for v in np.arange(x[0] + 6, x[1] - 6, 2.6):
                    m.box("white", (v - .06, -o - 5.0, z + t), (v + .06, -o, z + t + .012), "b x0 x1 y0 y1")
                    if r.random() < .45:
                        c = ("white", "dark", "galv", "red", "blue", "alu")[int(r.integers(6))]
                        m.box(c, (v + .42, -o - 4.7, z + t + .3), (v + 2.18, -o - .3, z + t + .95), "b").box("glassdark", (v + .52, -o - 3.9, z + t + .95), (v + 2.08, -o - 1.5, z + t + 1.45), "b")
            for c in q["cols"]:
                for d in (-2.4, 2.4):
                    self.lights(x, c + d, z - .9)
        self.wall(x, o0, q["left"], z - .4, -1, 10.0)
        self.wall(x, o1, q["right"], z - .4, 1, 10.0)

    def beams(self):
        """電線の支え: 上屋の梁か、線路をまたぐ梁から下げた吊り金具。"""
        m, names = self.m, ["D", "U", *[e for _, _, *l in T["platform"][self.q["name"]] for e in l if isinstance(e, str)]]
        for s in T["beams"][self.q["name"]]:
            v = s - self.c
            tr = sorted({round(float(self.off(k)[0](v)), 2) for k in names if self.off(k)[2][0] - 1 <= v <= self.off(k)[2][1] + 1})
            top = None
            for q in self.q["roofs"]:
                if q["kind"] != "canopy" and q["x"][0] <= v <= q["x"][1]:
                    top = (lambda o, q=q: q["z"]) if q["kind"] == "deck" else (lambda o, q=q: float(np.interp(o, *np.array(q["prof"]).T)) - .7)
            if top is None:                                      # 上屋の上をまたぐ梁
                far = [e for _, _, *l in T["platform"][self.q["name"]] for e in l if not isinstance(e, str)]
                a, b = min([tr[0] - 3.4, *far]), max([tr[-1] + 3.4, *far])      # 柱は、外側のホームの裏の壁ぎわに立てる
                for z in (7.75, 8.45):
                    m.beam("galv", (v, -a, z), (v, -b, z), .12, .12)
                for o in (a, b):
                    m.box("galv", (v - .16, -o - .16, -1.0), (v + .16, -o + .16, 8.5), "b")
                n = max(2, int((b - a) / 1.4))
                w = np.linspace(a, b, n + 1)
                if not self.lod:
                    m.beam("galv", np.c_[np.full(n, v), -w[:-1], np.where(np.arange(n) % 2, 7.75, 8.45)], np.c_[np.full(n, v), -w[1:], np.where(np.arange(n) % 2, 8.45, 7.75)], .06, .06, caps=False)
                top = lambda o: 7.75
            for o in tr:
                m.tube("galv", (v, -o - .9, 5.7), (v, -o - .9, top(o)), .05, 6)
                m.tube("galv", (v, -o - .9, 5.95), (v, -o, 5.95), .03, 5)
                if not self.lod:
                    m.tube("insul", (v, -o - .9, 6.25), (v, -o - .9, 6.65), .09, 8).tube("galv", (v, -o - .9, 5.75), (v, -o + .5, 5.1), .025, 5)

    # ---- 1 階と駅ビル ----

    def rows(self, name, g, ztop):
        out = []
        for a, b, mat, *w in BASE[name]:
            z0, z1 = g + a - (1.5 if a == 0 else 0), ztop if b is None else min(g + b, ztop)
            if z1 - z0 > .05:
                out.append((z0, z1, mat, dict(win=w[0]) if w else {}))
        return out

    def base(self):
        """高架下のコンコースの外壁と、出入口のひさし・駅名。"""
        m, q, uv = self.m, self.q["base"], sign2_uv()
        x0, x1 = q["x"]
        n = max(1, round((x1 - x0) / 10))
        u = np.linspace(x0, x1, n + 1)
        for o, s, g in ((q["left"], -1, self.G[0]), (q["right"], 1, self.G[1])):
            if -g < 4:
                continue
            for a, b in zip(u, u[1:]):
                p, r = ((a, -o), (b, -o)) if s > 0 else ((b, -o), (a, -o))
                P.facade(m, p, r, self.rows(q["rows"], g, -1.0), self.lod, 0 if self.lod else 2.5)
                m.box("concrete", (a - .35, -o - .35, g - 1.5), (a + .35, -o + .35, -1.0), "b t")
            for a in np.arange(x0 + 30, x1 - 20, 55.0):           # 出入口のひさし
                y0, y1 = sorted((-o, -o - s * 4.0))
                m.box("dark", (a, y0, g + 3.4), (a + 14, y1, g + 3.8))
                for v in (a + .5, a + 13.5):
                    m.box("alu", (v - .1, -o - s * 3.7 - .1, g - 1), (v + .1, -o - s * 3.7 + .1, g + 3.4), "b t")
        for x_, s in ((x0, -1), (x1, 1)):                        # 両端のふさぎ
            g = min(self.G)
            y0, y1 = -q["right"], -q["left"]
            p, r = ((x_, y0), (x_, y1)) if s > 0 else ((x_, y1), (x_, y0))
            m.quads("wall", [[(*p, g - 1.5), (*r, g - 1.5), (*r, -1.0), (*p, -1.0)]])
        x, s = q["sign"]
        o, g = (q["left"], self.G[0]) if s < 0 else (q["right"], self.G[1])
        if -g > 6:
            m.sign("signs2", (x, -o - s * .16, min(-1.9, g + 5.9)), 13.0, 1.43, (s, 0, 0), uv["st_" + self.key])

    def block(self, q):
        """線路の横の駅ビル。"""
        m, (x0, x1), (o0, o1), g, uv = self.m, q["x"], q["o"], self.G[1], sign2_uv()
        z1 = g + q["z"]
        c = [(x0, -o1), (x1, -o1), (x1, -o0), (x0, -o0)]
        for i in range(4):
            P.facade(m, c[i], c[(i + 1) % 4], self.rows(q["rows"], g, z1), self.lod, 2.8)
        P.slab(m, "roofgray", c, z1, z1 + .3, "alu")
        for a, b in ((.3, .4), (.62, .7)):
            if x1 - x0 > 40:
                xa, xb = x0 + (x1 - x0) * a, x0 + (x1 - x0) * b
                m.box("concrete", (xa, -o0 - 12, z1), (xb, -o0 - 4, z1 + 3.2), "b")
        x, k = q["sign"]
        if k == "x":                                             # 線路と平行な面（外側）
            m.sign("signs2", (x, -o1 - .12, z1 - 2.2), 16.0, 1.76, (1, 0, 0), uv["st_" + self.key])
        else:                                                    # 端の面
            m.sign("signs2", ((x0 + x1) / 2, -o1 - .12, z1 - 1.6), 12.0, 1.32, (1, 0, 0), uv["st_" + self.key])

    def shed(self, q):
        """新潟: 在来線ホームの白い大屋根（かまぼこ形）。"""
        m, x, (o0, o1), (ze, zc) = self.m, q["x"], q["o"], q["z"]
        o = np.linspace(o0, o1, 11 if not self.lod else 7)
        t = (o - o0) / (o1 - o0) * 2 - 1
        prof = list(zip(o, ze + (zc - ze) * (1 - t ** 2)))
        self.surface(x, prof, "roofwhite")
        for v in np.arange(x[0], x[1] + 1, 8.5):
            for (a, za), (b, zb) in zip(prof, prof[1:]):
                m.beam("white", (v, -a, za - .3), (v, -b, zb - .3), .2, .4, caps=False)
            for a in (o0 + .3, o1 - .3):
                m.box("white", (v - .2, -a - .2, -1.0), (v + .2, -a + .2, ze), "b t")
        self.wall(x, o0, [(-1.2, 1.0, "concrete"), (1.0, 5.6, "glass", (2.4, 2)), (5.6, None, "wall")], ze - .1, -1, 8.5)
        m.box("concrete2", (x[0] - 60, -o1, -1.6), (x[1] + 60, -o0, -.75))      # 床版と、島式ホーム 2 面
        for a, b in ((o0 + 1.0, o0 + 6.6), (o1 - 9.0, o1 - 2.8)):
            m.box("asphalt", (x[0] - 55, -b, -.75), (x[1] + 55, -a, .55), "b")
        for w in np.arange(x[0] - 55, x[1] + 60, 12.0):
            for a in (o0 + 1.5, (o0 + o1) / 2, o1 - 1.5):
                m.box("concrete", (w - .45, -a - .45, self.G[0] - 1), (w + .45, -a + .45, -1.6), "b t")

    # ---- 組み立て ----

    def build(self):
        q = self.q
        for a in T["platform"][q["name"]]:
            self.platform(*a)
        if q.get("annex"):
            a, b = q["annex"]
            x = q["roofs"][0]["x"]
            self.m.box("asphalt", (x[0], -b, -1.0), (x[1], -a, TOP), "b")
            self.wall((x[0] + 20, x[1] - 20), b - .6, [(TOP, TOP + 1.0, "wall"), (TOP + 1.0, TOP + 2.8, "glass", (2.2, 1)), (TOP + 2.8, 6.8, "wall")], 6.8, 1)
        for r in q["roofs"]:
            getattr(self, r["kind"])(r)
        for x, o, rows in q.get("walls", ()):
            self.wall(x, o, rows, 6.0, -1 if o < 0 else 1)
        self.beams()
        self.base()
        for b in q.get("blocks", ()):
            self.block(b)
        if q.get("shed"):
            self.shed(q["shed"])
        self.bend()
        return self.m, self.F.item()

    def bend(self):
        """直線の座標から、下り線の実際の線形と縦断へ。"""
        F, m = self.F, self.m
        for k, l in m.tri.items():
            out = []
            for p, uv, n in l:
                X, Y, z, th = D.at(self.c + p[..., 0])
                w = np.stack([X - np.sin(th) * p[..., 1], Y + np.cos(th) * p[..., 1]], -1) - F.o
                q = np.stack([w[..., 0] * F.c + w[..., 1] * F.s, -w[..., 0] * F.s + w[..., 1] * F.c, p[..., 2] + z - F.z], -1)
                if n is not None:
                    a = th - F.th
                    n = np.stack([n[..., 0] * np.cos(a) - n[..., 1] * np.sin(a), n[..., 0] * np.sin(a) + n[..., 1] * np.cos(a), n[..., 2]], -1)
                out.append((q, uv, n))
            m.tri[k] = out


def build(key, lod=0):
    return Station(key, lod).build()
