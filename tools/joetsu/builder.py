"""線を組み立てる道具（Build）。route.py と layout.py が使う。

s はすべて、越後湯沢駅の中心を 0 とする下り線の距離（m、新潟の向きが正）。横の位置 d は下り線から右（東）へ m。
"""
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import least_squares
from scipy.spatial import cKDTree

import align
import fit
import geo
import trace
import whole
from line import PVI, SPACING, Line, chain, cut_segs, fit_line, grades, osm_down, parallel, profile_xy, ramp, scaled

A = whole.table()
P0_, SEGS, S0, S1 = whole.mainline()
RAIL = trace.rail()
JOIN = -139000.0                                 # ここから北は、上り線が下り線の 4.3 m 右を通る。南は東北新幹線をはさんで離れている
MAIN = dict(kind="slab", speed=275)              # [資] 2023 年から大宮〜新潟の最高速度は 275 km/h
ZONES = [(S0, -150400, 130), (-150400, -147500, 240), (-44700, -42600, 160)]   # [資] 中山トンネルの曲線 160 km/h。大宮の構内と南は [推]
CENTER = dict(大宮=-151249, 熊谷=-114726, 本庄早稲田=-93535, 高崎=-73997, 上毛高原=-32178, 長岡=62658, 燕三条=86147, 新潟=118178)
# 線路が 3 本以上並ぶ範囲（駅と、北陸・東北新幹線との並び）。高架橋の幅と架線柱（門形）を、線路の並びから決めて書き出す
ZONE = [(S0, -142700), (-115160, -114060), (-93930, -93140), (-74860, -69500), (-32640, -31780), (62190, 63280), (85560, 86560), (117300, S1)]
# ホームの上屋の範囲。電線を吊る梁は、駅のモデルが持つ
ROOF = dict(大宮=(-151480, -151050), 熊谷=(-114880, -114470), 本庄早稲田=(-93775, -93322), 高崎=(-74125, -73723), 上毛高原=(-32400, -31972), 長岡=(62422, 62868), 燕三条=(85846, 86284), 新潟=(118010, 118437))

# ホーム: 駅 → [(始め, 終わり, 左の縁, 右の縁)]。距離は駅の中心から。縁は線路の名前（その線路の側）か、下り線からの右への距離
PLATFORM = dict(
    大宮=[(-207, 207, "D", "KD"), (-207, 207, "LD", "M4"), (-207, 207, "KU", "Us")],
    熊谷=[(-206, 206, -13.6, "K1"), (-206, 206, "K2", "K3")],
    本庄早稲田=[(-206, 206, -14.2, "H1"), (-206, 206, "H2", 17.8)],
    高崎=[(-206, 206, "A0", "A1"), (-206, 206, "B1", "B0")],
    上毛高原=[(-206, 206, -13.4, "J1"), (-206, 206, "J2", 18.6)],
    長岡=[(-206, 206, -13.8, "N1"), (-206, 206, "N2", 17.8)],
    燕三条=[(-206, 206, -12.2, "T1"), (-206, 206, "T2", "T3")],
    新潟=[(-206, 206, "I1", "D"), (-206, 206, "U", "I4")],
)
EDGE = 1.76                                      # 線路の中心からホームの縁まで


def zone_beams(za, zb):
    n = max(1, round((zb - za) / 48))
    return [min(max(za + (zb - za) * i / n, S0 + .5), S1 - .5) for i in range(n + 1)]


def beams():
    """駅の上屋の範囲にある、電線の支持点（駅のモデルが梁か吊り金具を作る）。"""
    return {k: [round(s, 2) for z in ZONE for s in zone_beams(*z) if a - 2 <= s <= b + 2] for k, (a, b) in ROOF.items()}


def pvi_all():
    """南（profile.py）＋越後湯沢〜浦佐＋北（profile.py）の縦断の折れ点。"""
    south, north = A["pvi"]["south"], A["pvi"]["north"]
    a, b = (next(i for i, q in enumerate(PVI) if q[0] == s) for s in (-520, 28850))
    return [tuple(q) for q in south[:-1] if q[0] < -1500] + PVI[a:b + 1] + [tuple(q) for q in north[1:]]


def table(PV, s):
    return float(np.interp(s, *np.array(PV).T))


def lateral(u, h, phi, R0):
    """分岐器から u (m) 進んだところの、もとの線からの離れ（h で平行になる）。円曲線 → 角度 phi の直線 → 反対の円曲線。"""
    phi = min(phi, (abs(h) / R0) ** .5)
    a, y = R0 * phi, R0 * phi ** 2 / 2
    t = max((abs(h) - 2 * y) / phi, 0)
    u = np.asarray(u, float)
    v = np.where(u < a, u ** 2 / 2 / R0, np.where(u < a + t, y + (u - a) * phi, abs(h) - np.clip(2 * a + t - u, 0, None) ** 2 / 2 / R0))
    return np.sign(h) * np.where(u <= 0, 0, v), 2 * a + t


class Build:
    def __init__(self):
        PV = self.PV = pvi_all()
        self.runs = A["runs"]
        g, y0 = grades(PV, S0, S1)
        self.D = Line(P0_, SEGS, g, y0, pair=lambda a, b: int(a + S0 >= JOIN - 1), zones=[(a - S0, b - S0, v) for a, b, v in ZONES], **MAIN)
        self.D.mark(JOIN - S0, "上り線と並ぶ")
        self._up()
        self._osm()
        self.lines = {"D": self.D, "U": self.U}      # {名前: 線}。名前は Blender のスクリプトでも使う
        self.ends = {"D": {}, "U": {}}               # 端のつなぎ先 {名前: {"a": (相手の線, 印, 側)}}

    def add(self, key, line, a=None, b=None, structure=None, **opt):
        """線を登録する。a・b: 始点・終点をつなぐ相手 (線, 印, 側)。"""
        self.lines[key] = line
        self.ends[key] = {k: v for k, v in (("a", a), ("b", b)) if v}
        if structure is not None:
            line.opt["structure"] = structure(line) if callable(structure) else structure
        line.opt.update(opt)
        return line

    def ab(self, base, name):
        """base の途中から分かれて戻る線の、両端のつなぎ先。"""
        return dict(a=(base, name + "a", 1), b=(base, name + "b", -1))

    def _up(self):
        """上り線（JOIN から北）。縦断は、下り線の同じ地点と同じ高さになるように、区間ごとの長さの比で移す。"""
        D = self.D
        segs, gr = cut_segs(D.segs, JOIN - S0, D.L), cut_segs(D.gr, JOIN - S0, D.L)
        p = D.at(JOIN - S0)
        us = parallel((p["x"], p["z"], p["th"]), segs, SPACING)
        cum = lambda l: np.r_[0, np.cumsum([q[0] for q in l])]
        to_u = lambda s: np.interp(s, cum(segs), cum(us))
        cut = np.unique(np.round(np.r_[cum(gr), cum(segs)], 6))
        cut = cut[np.r_[True, np.diff(cut) > .5]]
        cut[-1] = D.L - (JOIN - S0)
        e, gu = cum(gr), []
        for a, b in zip(cut[:-1], cut[1:]):
            i = min(int(np.searchsorted(e, (a + b) / 2)) - 1, len(gr) - 1)
            l, g0, g1 = gr[i]
            n = float(to_u(b) - to_u(a))
            gu.append((n, *(float((g0 + (g1 - g0) * (q - e[i]) / l) * (b - a) / n) for q in (a, b))))
        self.U = Line((p["x"] - np.sin(p["th"]) * SPACING, p["z"] + np.cos(p["th"]) * SPACING, p["th"]), us, gu, p["y"], pair=-1, **MAIN)
        print(f"本線の長さ 下り {D.L:.1f} 上り（{JOIN:.0f} から） {self.U.L:.1f}")

    # ---- 座標 ----
    def _osm(self):
        """OSM の下り線を基準に、横のずれを保ったまま、合わせた線形の上へ点列を移すための表。越後湯沢〜浦佐は、作ったときの表のまま。"""
        op, os_ = osm_down()
        ok = (os_ > -1800) & (os_ < 32000)
        P, _ = fit.down()
        D = self.D
        _, at = align.dist(P[:, 0], P[:, 1], D.S, D.X, D.Z, D.T)
        at = np.maximum.accumulate(at) + np.arange(len(at)) * 1e-6
        self.refs = [(os_[ok], op[ok], lambda s: s - S0), (at, P, lambda s: s)]

    def remap(self, xy):
        D = self.D
        Q, _ = align.resample(np.asarray(xy, float), 5)
        mid = align.dist(Q[:, 0], Q[:, 1], D.S, D.X, D.Z, D.T)[1] + S0
        oS, oP, to = self.refs[0 if (mid.min() > -1400 and mid.max() < 31000) else 1]
        a, b = oS[0], oS[-1]
        if oS is self.refs[1][0]:
            a, b = max(a, mid.min() - S0 - 600), min(b, mid.max() - S0 + 600)
        S = np.arange(a, b, 5.0)
        X, Z = np.interp(S, oS, oP[:, 0]), np.interp(S, oS, oP[:, 1])
        T = np.arctan2(np.gradient(Z), np.gradient(X))
        d, s = align.dist(Q[:, 0], Q[:, 1], S, X, Z, T)
        s2 = np.clip(to(s), 0, D.L)
        mx, mz, mt = np.interp(s2, D.S, D.X), np.interp(s2, D.S, D.Z), np.interp(s2, D.S, D.T)
        V = np.c_[mx - np.sin(mt) * d, mz + np.cos(mt) * d]
        w = np.clip((90 - np.abs(d)) / 60, 0, 1)[:, None]
        return Q * (1 - w) + V * w

    def pt(self, s, d):
        q = self.D.at(s - S0)
        return q["x"] - np.sin(q["th"]) * d, q["z"] + np.cos(q["th"]) * d

    def us(self, s):
        """下り線の距離 s の真横の、上り線の距離。"""
        return self.U.near(*self.pt(s, SPACING))[0]

    def offsets(self, tab):
        """本線からの横のずれ（表 [(s, 右へ m)] か、(s の列, ずれの列)）を点列にする。"""
        if isinstance(tab, tuple):
            s, d = tab
        else:
            t = np.array(tab, float)
            t = t if t[0, 0] < t[-1, 0] else t[::-1]
            s = np.arange(t[0, 0], t[-1, 0] + .1, 4.0)
            d = PchipInterpolator(*t.T)(s)
            if tab[0][0] > tab[-1][0]:
                s, d = s[::-1], d[::-1]
        x, z, th = (np.interp(s - S0, self.D.S, v) for v in (self.D.X, self.D.Z, self.D.T))
        return np.c_[x - np.sin(th) * d, z + np.cos(th) * d]

    def spine(self, tab, tail=None):
        """offsets の点列に、OSM の線 tail を続ける。"""
        q = self.offsets(tab)
        if tail is None:
            return q
        r = self.remap(tail)
        i = np.argmin(np.hypot(*(r - q[-1]).T))
        return np.r_[q, r[i + 3:]]

    # ---- 線の作り方 ----
    pose = staticmethod(lambda line, s: (lambda q: (q["x"], q["z"], q["th"]))(line.at(s)))

    def loop(self, xy, base, sa, sb, name, **k):
        """本線 base の sa から分かれて sb に戻る線。"""
        base.mark(sa, name + "a"), base.mark(sb, name + "b")
        seg = fit_line(xy, self.pose(base, sa), self.pose(base, sb), k.pop("pitch", 20), k.pop("lam", 3e4), name, soft=k.pop("soft", 0))
        gr, y = scaled(base, sa, sb, sum(s[0] for s in seg))
        return Line(self.pose(base, sa), seg, gr, y, kind="slab", turnout=True, speed=k.pop("speed", 80), **k)

    def siding(self, base, s0, s1, d0, d1, name, phi=.06, R0=850, **k):
        """線 base（下り線から d0）の s0 で分かれ、d1 で平行に走り、s1 で戻る副本線。"""
        s = np.arange(s0, s1 + .1, 4.0)
        a, _ = lateral(s - s0, d1 - d0, phi, R0)
        b, _ = lateral(s1 - s, d1 - d0, phi, R0)
        d = d0 + np.where(s < (s0 + s1) / 2, a, b)
        near = lambda q: base.near(*self.pt(q, d0))[0]
        return self.loop(self.offsets((s, d)), base, near(s0), near(s1), name, **{**dict(pitch=14, lam=6e3), **k})

    def branch(self, xy, base, a, name, pvi=None, end=None, base_end=None, **k):
        """線 base の途中 a から分かれる線。xy: OSM の way の番号か、点列。end があれば base_end の線の途中につなぐ。pvi: 縦断の折れ点（線の距離）。関数なら (始点, segs) → 折れ点。"""
        sa = base.mark(base.near(*a)[0], name + "a")
        if isinstance(xy, list):
            xy = self.remap(chain(xy, np.array(a)))
        e = (xy[-1][0], xy[-1][1], None)
        if end is not None:
            sb = base_end.mark(base_end.near(*end)[0], name + "b")
            e = self.pose(base_end, sb)
        p = self.pose(base, sa)
        seg = fit_line(xy, p, e, k.pop("pitch", 20), k.pop("lam", 3e4), name, soft=k.pop("soft", 130))
        L = sum(s[0] for s in seg)
        q = base.at(sa)
        if callable(pvi):
            pvi = pvi(p, seg)
        if pvi:
            gr, y = grades([(0, q["y"])] + [(min(s, L), v) for s, v in pvi if 1 < s < L - 1] + [(L, float(np.interp(L, *np.array(pvi).T)))], 0, L, k.pop("rv", 5000))
        else:
            r = base_end.at(sb)
            gr, y = ramp(L, q["y"], q["g"], r["y"], r["g"]), q["y"]
        return Line(p, seg, gr, y, **{**dict(kind="slab", turnout=True, speed=70), **k})

    def spur(self, xy, base, a, name, pvi, **k):
        """線 base の途中から、うしろ向き（起点の向き）に分かれる線。"""
        sa = base.mark(base.near(*a)[0], name + "a")
        q = base.at(sa)
        if isinstance(xy, list):
            xy = self.remap(chain(xy, np.array(a)))
        st = (q["x"], q["z"], q["th"] + np.pi)
        seg = fit_line(xy, st, (*xy[-1], None), k.pop("pitch", 20), k.pop("lam", 1e4), name)
        L = sum(s[0] for s in seg)
        gr, y = grades([(0, q["y"])] + [(s, v) for s, v in pvi if s < L] + [(L, pvi[-1][1])], 0, L, 3000)
        return Line(st, seg, gr, y, **{**dict(kind="slab", turnout=True, speed=45), **k})

    def cross(self, A_, a, B_, b, name, speed=60):
        """渡り線。両端の姿勢を曲率の折れ線でつなぐ（曲がりをいちばん小さくする）。"""
        sa, sb = A_.mark(A_.near(*a)[0], name + "a"), B_.mark(B_.near(*b)[0], name + "b")
        p, q = self.pose(A_, sa), self.pose(B_, sb)
        L0 = np.hypot(p[0] - q[0], p[1] - q[1])
        n = 8

        def seg(v):
            return [((L0 + v[-1]) / n, v[i] * 1e-3, v[i + 1] * 1e-3) for i in range(n)]

        def res(v):
            W = align.walk(p, seg(v), 10)
            return np.r_[1e3 * (W[1][-1] - q[0]), 1e3 * (W[2][-1] - q[1]), 1e4 * np.sin(W[3][-1] - q[2]), v[:-1] * .1, np.diff(v[:-1]) * .1]

        s = seg(least_squares(res, np.zeros(n + 2), x_scale=1.0).x)
        km = max(max(abs(a_), abs(b_)) for _, a_, b_ in s)
        L = sum(x[0] for x in s)
        ya, yb = A_.at(sa), B_.at(sb)
        print(f"{name}: 長さ {L:.1f}  最小半径 {1 / km:.0f}  高さの差 {yb['y'] - ya['y']:.2f}")
        return Line(p, s, ramp(L, ya["y"], ya["g"], yb["y"], yb["g"]), ya["y"], kind="slab", turnout=True, speed=speed)

    def beside(self, s_list):
        """branch の pvi に渡す関数: 下り線の距離 s の真横に来る、その線の距離で折れ点を表す。s_list: [(s, 高さ)]"""
        def f(p, seg):
            W = align.walk(p, seg, 10)
            out = []
            for s, y in s_list:
                q = self.D.at(np.clip(s, S0 + 1, S1 - 1) - S0)
                u = (W[1] - q["x"]) * np.cos(q["th"]) + (W[2] - q["z"]) * np.sin(q["th"])
                v = np.abs((W[2] - q["z"]) * np.cos(q["th"]) - (W[1] - q["x"]) * np.sin(q["th"]))
                i = int(np.argmin(np.abs(u) + (v > 900) * 1e6))
                out.append((float(W[0][i]), y))
            return out
        return f


ground = lambda x, z: float(geo.elevation(np.array([x]), np.array([z]))[0])


# ---- 並んで走る線路 ----
class Near:
    """線路の点（2.5 m おき）から、近くのほかの線を探す。"""

    def __init__(self, B):
        self.B, self.pts = B, {}
        P, own = [], []
        for i, (k, l) in enumerate(B.lines.items()):
            if l.opt.get("kind") == "narrow":
                continue
            s = np.arange(0, l.L + .01, 2.5)
            x, z, t = (np.interp(s, l.S, v) for v in (l.X, l.Z, l.T))
            y = np.interp(s, *profile_xy(l.gr, l.y0))
            self.pts[k] = np.c_[s, x, z, y, t]
            own += [(k, j) for j in range(len(s))]
            P.append(np.c_[x, z])
        self.own, self.tree = own, cKDTree(np.concatenate(P))

    def around(self, x, z, th, y, r=17.0, skip=None, dy=1.5):
        """真横にあるほかの線 [(右へ m, 線, 距離, 高さの差)]"""
        best = {}
        for i in self.tree.query_ball_point((x, z), r):
            k, j = self.own[i]
            if k == skip:
                continue
            q = self.pts[k][j]
            u = (q[1] - x) * np.cos(th) + (q[2] - z) * np.sin(th)
            if abs(u) > 1.5 or abs(q[3] - y) > dy:
                continue
            if k not in best or abs(u) < best[k][0]:
                best[k] = (abs(u), (q[2] - z) * np.cos(th) - (q[1] - x) * np.sin(th), q[0], q[3] - y)
        return sorted((v[1], k, v[2], v[3]) for k, v in best.items())


def _zones(s):
    return next((i for i, (a, b) in enumerate(ZONE) if a <= s <= b), None)


def _chain(B, k, s):
    """線 k の距離 s の、下り線での距離。"""
    if k == "D":
        return s + S0
    if k == "U":
        return s + B.ubase
    l = B.lines[k]
    return B.D.near(np.interp(s, l.S, l.X), np.interp(s, l.S, l.Z))[0] + S0


def widths(B):
    """高架橋の床版の、線路の中心から左右の端まで。隣の線路と床版がつながる側は、その線路との中央まで（高欄なし）。

    line.opt["deck"] = [(距離, 左, 右)]。-1 は高欄のある端。隣り合う点の間は直線でつなぐ。"""
    N = B.near_ = Near(B)
    B.ubase = JOIN + (B.D.near(B.U.X[-1], B.U.Z[-1])[0] + S0 - JOIN - B.U.L) / 2
    for k, l in B.lines.items():
        st = l.opt.get("structure") or []
        if l.opt.get("kind") == "narrow" or not any(q[2] == "viaduct" for q in st):
            continue
        s = np.unique(np.r_[np.arange(0, l.L, 5.0), l.L])
        if k in "DU":                                    # 本線は、線路の並ぶ範囲だけ
            q = s + (S0 if k == "D" else B.ubase)
            s = s[np.any([(q >= a - 60) & (q <= b + 60) for a, b in ZONE], axis=0)]
        E = np.full((len(s), 2), np.nan)
        touch = np.zeros(len(s), bool)
        for i, u in enumerate(s):
            p = l.at(u)
            for d, *_ in N.around(p["x"], p["z"], p["th"], p["y"], skip=k):
                if abs(d) < .06:
                    touch[i] = True
                    continue
                j = int(d > 0)
                if np.isnan(E[i, j]) or abs(d) / 2 < E[i, j]:
                    E[i, j] = abs(d) / 2
        far = 8.2
        E[E > far] = np.nan
        for c, l_ in PLATFORM.items():                   # 外側に線路のないホームの下: ホームの幅まで広げる
            for a, b, *edge in l_:
                for side, me, out in ((0, edge[1], edge[0]), (1, edge[0], edge[1])):
                    if me != k or isinstance(out, str):
                        continue
                    for i, u in enumerate(s):
                        p = l.at(u)
                        q, o = B.D.near(p["x"], p["z"])[:2]
                        if a - 3 <= q + S0 - CENTER[c] <= b + 3:
                            E[i, side] = min(far, abs(out - o) + .25)
        for i in np.where(touch)[0]:                     # 分かれ目: 近い方の、分かれたあとの側に合わせる
            for step in (1, -1):
                j = i + step
                while 0 <= j < len(s) and touch[j]:
                    j += step
                if 0 <= j < len(s) and abs(s[j] - s[i]) < 60:
                    for c in (0, 1):
                        if E[j, c] < .35:
                            E[i, c] = 0
        E = np.where(np.isnan(E), -1, E)
        out = []
        for i in range(len(s)):
            if 0 < i < len(s) - 1 and s[i + 1] - s[i] < 6 and s[i] - s[i - 1] < 6:
                a = out[-1]
                f = (s[i] - a[0]) / (s[i + 1] - a[0])
                g = [((E[i, c] < 0) == (E[i + 1, c] < 0) == (a[1 + c] < 0)) and abs(a[1 + c] + (E[i + 1, c] - a[1 + c]) * f - E[i, c]) < .04 for c in (0, 1)]
                if all(g) and s[i] - a[0] < 400:
                    continue
            out.append((float(s[i]), float(E[i, 0]), float(E[i, 1])))
        if k in "DU":                                    # 範囲と範囲の間は、ふつうの複線
            plain = (-1.0, SPACING / 2) if k == "D" else (SPACING / 2, -1.0)
            res = out[:1]
            for q in out[1:]:
                if q[0] - res[-1][0] > 405:
                    res += [(res[-1][0] + 1, *plain), (q[0] - 1, *plain)]
                res.append(q)
            out = res
        l.opt["deck"] = out


def wires(B):
    """線路の並ぶ範囲の、電線の支持点と門形架線柱。line.opt["sup"] = [(距離, 種類)]: 0 梁（駅の上屋など。ここでは描かない）、1 左の柱、2 右の柱、3 門形からの吊り。"""
    N, D, G = B.near_, B.D, []
    sup = {k: [] for k in N.pts}
    for za, zb in ZONE:
        for s in zone_beams(za, zb):
            p = D.at(s - S0)
            hit = N.around(p["x"], p["z"], p["th"], p["y"], r=66, dy=14)
            roof = any(a - 2 <= s <= b + 2 for a, b in ROOF.values())
            groups = []
            for d, k, u, dy in sorted(hit):              # hit には下り線自身も入る
                g = next((g for g in groups if abs(g[-1][3] - dy) < 1.5 and d - g[-1][0] < 16.5), None)
                g.append((d, k, u, dy)) if g else groups.append([(d, k, u, dy)])
            for g in groups:
                q = [v for j, v in enumerate(g) if j == 0 or v[0] - g[j - 1][0] > 1.2]    # 分岐器の上で重なる線は 1 本と数える
                kind = 0 if roof else 3
                if not roof and len(q) == 1 or len(q) == 2 and q[1][0] - q[0][0] < 5.6 and not roof:
                    for j, v in enumerate(q):
                        for w in g:
                            if abs(w[0] - v[0]) <= 1.2:
                                sup[w[1]].append((w[2], (1 if j == 0 else 2) if w is v else 0))
                    continue
                for v in g:
                    sup[v[1]].append((v[2], kind if v in q else 0))
                if roof:
                    continue
                m = (q[0][0] + q[-1][0]) / 2
                x, z = p["x"] - np.sin(p["th"]) * m, p["z"] + np.cos(p["th"]) * m
                gap = [((a[0] + b[0]) / 2 - m) for a, b in zip(q, q[1:]) if b[0] - a[0] > 8.5]    # 広い間には中間の柱
                y = p["y"] + float(np.interp(m, [v[0] for v in q], [v[3] for v in q]))
                G.append([round(float(v), 3) for v in (x, y, z, p["th"], q[0][0] - m - 3.05, q[-1][0] - m + 3.05)] + [[round(float(v), 2) for v in gap]])
    for k, v in sup.items():
        l = B.lines[k]
        q = sorted(v)
        q = [a for i, a in enumerate(q) if (i == 0 or a[0] - q[i - 1][0] > 12) and 1 < a[0] < l.L - 1]
        if q:
            l.opt["sup"] = [(float(a), int(b)) for a, b in q]
    return G
