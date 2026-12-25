#!/usr/bin/env python3
"""路線データ（線形・縦断・配線・構造物・駅）を作り、site/sim/routes/joetsu/route.json に書く。

  python3 tools/joetsu/route.py

平面: 上越新幹線の下り線は、OpenStreetMap の線路中心に直線・緩和曲線・円曲線の並びを合わせたもの。上り線はその 4.3 m 右。
      駅の副本線・ガーラ湯沢支線・上越線は、OpenStreetMap の線路中心に曲率の折れ線を合わせる。
縦断: 工事誌の縦断面図（塩沢トンネル）と、標高データに写った坑口・掘割の高さから決めた折れ線（PVI）。根拠は models/joetsu/REFERENCES.md。
"""
import json
import os
import sys

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align       # noqa: E402
import geo         # noqa: E402
import osm         # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "site", "sim", "routes", "joetsu")
DATA = os.path.join(ROOT, "blender", "joetsu", "data")  # Blender のスクリプトが読むデータ
R = osm.Rail()
SPACING = 4.3                                    # 軌道中心間隔 [資料]
F = .634                                         # レール面から施工基面まで（blender/track と同じ）
LEAD = 2210.0                                    # chain() の始点から越後湯沢駅中心までの距離


def chain(ways, first=None):
    """way を順につないだ折れ線。向きは自動でそろえる。"""
    p = [R.xy(w) for w in ways]
    out = p[0]
    if first is not None:
        if np.hypot(*(out[0] - first)) > np.hypot(*(out[-1] - first)):
            out = out[::-1]
    elif len(p) > 1 and min(np.hypot(*(out[0] - q)) for q in (p[1][0], p[1][-1])) < min(np.hypot(*(out[-1] - q)) for q in (p[1][0], p[1][-1])):
        out = out[::-1]
    for q in p[1:]:
        if np.hypot(*(q[0] - out[-1])) > np.hypot(*(q[-1] - out[-1])):
            q = q[::-1]
        out = np.r_[out, q[1:]]
    return out


# ---- 本線の平面線形 ---------------------------------------------------------
DOWN = [613110771, 973956396, 401799176, 401799168, 401799173, 401799163, 513300919, 513300918, 401841284, 464278652, 464278651, 401841249, 401841273, 401841264,
        401841233, 401841252, 401841225, 613110780, 613110783, 401841254, 974135669, 401841232, 974135668, 401841282, 401841267]
OPEN = [(-455, 1442), (1576, 1693), (6176, 6327), (10431, 10570), (11070, 11473), (13942, 14020), (25210, 30724)]   # 明かり区間（下り線の距離）
# はじめの値: 中心、全長、緩和曲線長、曲率 (1/km)。長いトンネルの中のゆるい折れは、測線のずれをならすための小さな曲線
CURVES = [(-1534, 1189, 196, -.12), (1092, 913, 307, .25), (2200, 600, 200, .02), (4691, 4124, 387, .25), (7600, 800, 250, .01), (11000, 500, 200, -.01), (11700, 600, 200, -.02),
          (16750, 500, 200, -.04), (17300, 500, 200, .05), (19500, 2148, 300, .125), (27395, 2990, 346, -.25), (32192, 2650, 400, -.25)]
FIXED = {1: .25, 3: .25, 9: .125, 10: -.25, 11: -.25}   # 半径 4,000 m・8,000 m（基準の最小曲線半径は 4,000 m）[資料]
S0, S1 = -1500.0, 31700.0                        # シミュレーターに入れる本線の範囲


def osm_down():
    """下り線の折れ線と、その距離（越後湯沢駅中心を 0）。"""
    p = chain(DOWN)
    d = np.hypot(*np.diff(p, axis=0).T)
    s = np.r_[0, np.cumsum(d)]
    x0 = np.argmin(np.hypot(p[:, 0] - 0, p[:, 1] - 0) + 1e9 * (np.arange(len(p)) < 0))
    # 駅の中心 = 原点にいちばん近い点
    i = x0
    best = None
    for j in (i - 1, i):
        a, b = p[j], p[j + 1]
        t = np.clip(-(a @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
        q = np.hypot(*(a + t * (b - a)))
        if best is None or q < best[0]:
            best = (q, s[j] + t * d[j])
    return p, s - best[1]


def fit_main():
    p, sp = osm_down()
    t = np.arange(-3000, 34500, 20.0)
    P = np.c_[np.interp(t, sp, p[:, 0]), np.interp(t, sp, p[:, 1])]
    w = np.full(len(t), .03)
    for i, (a, b) in enumerate(OPEN):
        w[(t >= a) & (t <= b)] = 1.0 if i in (0, 6) else 2.5
    C = np.array(CURVES, float)
    free = [i for i in range(len(C)) if i not in FIXED]
    for i, k in FIXED.items():
        C[i, 3] = k
    th0 = np.arctan2(*(P[4] - P[0])[::-1])

    def table(p_):
        c = C.copy()
        n = len(C)
        c[:, :3] = p_[3:3 + 3 * n].reshape(n, 3)
        c[free, 3] = p_[3 + 3 * n:]
        return c

    def res(p_, full=False):
        c = table(p_)
        W = align.walk((P[0, 0] + p_[0], P[0, 1] + p_[1], th0 + p_[2]), align.curves(t[0], t[-1], c), 25)
        d, _ = align.dist(P[:, 0], P[:, 1], *W, near=t)
        if full:
            return d, W
        return np.r_[d * w, (c[:, 2] - C[:, 2]) / 300, (c[:, 1] - C[:, 1]) / 2000, (c[:, 0] - C[:, 0]) / 2000]

    x0 = np.r_[0, 0, 0, C[:, :3].ravel(), C[free, 3]]
    sc = np.r_[1, 1, 1e-4, np.full(3 * len(C), 50), np.full(len(free), .01)]
    q = least_squares(res, x0, x_scale=sc, max_nfev=70, loss="soft_l1")
    d, W = res(q.x, True)
    c = table(q.x)
    print("本線: 曲線表")
    for m, L, l, k in c:
        print(f"   {m - L / 2:8.0f} – {m + L / 2:8.0f}  緩和 {abs(l):4.0f}  R {1000 / k:9.0f}")
    for a, b in OPEN:
        m = (t >= a) & (t <= b)
        print(f"   明かり {a:6d}–{b:6d}: OSM とのずれ rms {np.sqrt((d[m] ** 2).mean()):.2f} m 最大 {abs(d[m]).max():.2f} m")
    start = (P[0, 0] + q.x[0], P[0, 1] + q.x[1], th0 + q.x[2])
    return start, c, t[0]


# ---- 縦断。(下り線の距離, レール面の標高)。根拠は REFERENCES.md。工事誌の値は施工基面高なので、レール面は F だけ高い ----
PVI = [(-3000, 397.36), (-520, 367.6), (740, 367.6), (1700, 356.1), (4370, 348.1), (10105, 279.3), (10600, 279.2), (11480, 283.0), (14003, 273.2 + F),
       (17640, 258.7 + F), (20320, 226.5 + F), (21120, 220.1 + F), (25220, 170.9 + F), (28850, 130.3), (30900, 130.3), (34500, 119.5)]
RV = 15000.0                                     # 縦曲線の半径 [資料]


def grades(pvi, s0, s1, rv=RV):
    """折れ線の縦断を縦曲線でならし、[(L, g0, g1)] と始点の高さにする。"""
    p = np.array(pvi, float)
    g = np.diff(p[:, 1]) / np.diff(p[:, 0])
    ev = []                                      # (s, 勾配)
    for i in range(1, len(p) - 1):
        h = min(abs(g[i] - g[i - 1]) * rv / 2, .45 * min(p[i, 0] - p[i - 1, 0], p[i + 1, 0] - p[i, 0]))
        if h < 1e-6:
            continue
        ev += [(p[i, 0] - h, g[i - 1]), (p[i, 0] + h, g[i])]
    S = [p[0, 0]] + [e[0] for e in ev] + [p[-1, 0]]
    Gs = [g[0]] + [e[1] for e in ev] + [g[-1]]
    f = lambda s: float(np.interp(s, S, Gs))
    cut = [s0] + [s for s in S if s0 + 1e-6 < s < s1 - 1e-6] + [s1]
    out = [(b - a, f(a), f(b)) for a, b in zip(cut[:-1], cut[1:])]
    # 始点の高さ: 折れ線の始点から積分する
    c2 = [S[0]] + [s for s in S[1:-1] if s < s0] + [s0]
    y0 = p[0, 1] + sum((b - a) * (f(a) + f(b)) / 2 for a, b in zip(c2[:-1], c2[1:]))
    return out, y0


# ---- 線路網 -----------------------------------------------------------------
class Net:
    """site/sim/js/network.js の Network と同じ形のデータを組み立てる。"""

    def __init__(self):
        self.nodes, self.edges, self.stations, self.seq = {}, {}, [], 1

    def _id(self, p):
        self.seq += 1
        return f"{p}{self.seq - 1}"

    def node(self, x, z, th, y, g):
        i = self._id("n")
        self.nodes[i] = dict(id=i, x=x, y=y, z=z, th=th, g=g, sw={})
        return i

    def edge(self, a, sa, b, sb, segs, gr, **k):
        i = self._id("e")
        self.edges[i] = dict(id=i, a=a, b=b, sa=sa, sb=sb, segs=segs, grades=gr, **k)
        for n, s in ((a, sa), (b, sb)):
            self.nodes[n]["sw"].setdefault(str(s), i)
        return i

    def json(self):
        r = lambda v, d: round(float(v), d)
        nodes = [[n["id"], r(n["x"], 4), r(n["y"], 4), r(n["z"], 4), r(n["th"], 9), r(n["g"], 8), n["sw"]] for n in self.nodes.values()]
        edges = []
        for e in self.edges.values():
            d = dict(id=e["id"], a=e["a"], b=e["b"], bs=e["sb"], kind=e["kind"], segs=[[r(L, 4), r(k0, 11), r(k1, 11)] for L, k0, k1 in e["segs"]],
                     grades=[[r(L, 4), r(g0, 8), r(g1, 8)] for L, g0, g1 in e["grades"]])
            d["as"] = e["sa"]
            for k in ("turnout", "pair", "speed", "nomast"):
                if e.get(k):
                    d[k] = e[k]
            if e.get("structure"):
                d["structure"] = [[r(a, 2), r(b, 2), *t] for a, b, *t in e["structure"]]
            edges.append(d)
        return dict(v=1, seq=self.seq, nodes=nodes, edges=edges, stations=self.stations)


def cut_segs(segs, a, b):
    """[(L, v0, v1)]（v は直線的に変わる）から a〜b を切り出す。"""
    out, s = [], 0.0
    for L, v0, v1 in segs:
        u, v = max(a - s, 0.0), min(b - s, L)
        if v - u > 1e-6:
            out.append((v - u, v0 + (v1 - v0) * u / L, v0 + (v1 - v0) * v / L))
        s += L
    return out


def offset_segs(segs, d):
    """右へ d ずらした線形。"""
    out = []
    for L, k0, k1 in segs:
        a, b = k0 / (1 - k0 * d), k1 / (1 - k1 * d)
        n = L * (1 - (k0 + k1) / 2 * d)
        if abs(a + b) > 1e-9:                    # 緩和曲線でも、向きの変わる量が元の線とぴったり同じになる長さにする
            n = (k0 + k1) * L / (a + b)
        out.append((n, a, b))
    return out


def parallel(start, segs, d):
    """右へ d の間隔を保つ線形。緩和曲線は平行に移すと緩和曲線でなくなるので、各区間の長さを合わせて間隔のずれを消す。"""
    S, X, Z, T = align.walk(start, segs, 25)
    tx, tz = X - np.sin(T) * d, Z + np.cos(T) * d
    first = offset_segs(segs, d)
    a, b = np.array([q[1:] for q in first]).T
    s0 = (tx[0], tz[0], start[2])

    def off(n):
        """目標の線からの横のずれ (m)。"""
        _, x, z, h = align.walk(s0, list(zip(n, a, b)), 25)
        i = np.clip(cKDTree(np.c_[x, z]).query(np.c_[tx, tz])[1], 1, len(x) - 2)
        e, f = tx - x[i], tz - z[i]
        u, v = e * np.cos(h[i]) + f * np.sin(h[i]), -e * np.sin(h[i]) + f * np.cos(h[i])
        k = (h[i + 1] - h[i - 1]) / np.maximum(np.hypot(x[i + 1] - x[i - 1], z[i + 1] - z[i - 1]), 1e-6)
        return v - k * u * u / 2

    n0 = n = np.array([q[0] for q in first])
    for _ in range(4):
        r = off(n)
        J = np.stack([(off(n + .5 * (np.arange(len(n)) == j)) - r) / .5 for j in range(len(n))], 1)
        w = .004                                 # 長さをむやみに変えない重み
        n = n + np.linalg.lstsq(np.r_[J, np.eye(len(n)) * w], np.r_[-r, (n0 - n) * w], rcond=None)[0]
    e = off(n)
    print(f"上り線: 間隔 {d} m からのずれ 最大 {np.abs(off(n0)).max():.3f} → {np.abs(e).max():.3f} m、長さの直し 最大 {np.abs(n - n0).max():.1f} m")
    return list(zip(n, a, b))


class Line:
    """始点・平面・縦断を持つ 1 本の線。切り分けて Net の線路にする。"""

    def __init__(self, start, segs, gr, y0, **opt):
        self.start, self.segs, self.gr, self.y0, self.opt = start, segs, gr, y0, opt
        self.S, self.X, self.Z, self.T = align.walk(start, segs, 5)
        self.L = self.S[-1]
        self.marks = {}

    def at(self, s):
        """位置・向き・高さ・勾配。"""
        i = int(np.clip(np.searchsorted(self.S, s) - 1, 0, len(self.S) - 2))
        a = self.S[i]
        W = align.walk((self.X[i], self.Z[i], self.T[i]), cut_segs(self.segs, a, max(s, a + 1e-6)), 5)
        y, t, g = self.y0, 0.0, self.gr[0][1]
        for L, g0, g1 in self.gr:
            u = min(s - t, L)
            if u <= 0:
                break
            g = g0 + (g1 - g0) * u / L
            y += (g0 + g) / 2 * u
            t += L
        return dict(x=float(W[1][-1]), z=float(W[2][-1]), th=float(W[3][-1]), y=float(y), g=float(g))

    def y(self, s):
        return self.at(float(s))["y"]

    def near(self, x, z):
        d, s = align.dist([x], [z], self.S, self.X, self.Z, self.T)
        return float(s[0]), float(d[0])

    def mark(self, s, name):
        """分岐器などの節点を置く位置。"""
        self.marks[name] = s
        return s


def lay(net, line, nodes=None, **opt):
    """線を marks で切って線路網に入れる。nodes: {name: 既存の節点} で始点・終点（'a', 'b'）を差し替える。返り値 [(s0, s1, edge)]"""
    nodes = nodes or {}
    opt = {**line.opt, **opt}
    cuts = [("a", 0.0)] + sorted(line.marks.items(), key=lambda q: q[1]) + [("b", line.L)]
    ids = {}
    for name, s in cuts:
        if name in nodes:
            ids[name] = nodes[name]
        else:
            p = line.at(s)
            ids[name] = (net.node(p["x"], p["z"], p["th"], p["y"], p["g"]), -1 if name == "b" else 1)
    out = []
    st = opt.pop("structure", None)
    for (na, a), (nb, b) in zip(cuts[:-1], cuts[1:]):
        ia, ib = ids[na], ids[nb]
        sa = ia[1] if na == "a" else 1
        sb = ib[1] if nb == "b" else -1
        q = [(max(u, a) - a, min(v, b) - a, *t) for u, v, *t in st if v > a + .01 and u < b - .01] if st else None
        turn = opt.get("turnout")
        if callable(turn):
            turn = turn(a, b)
        e = net.edge(ia[0], sa, ib[0], sb, cut_segs(line.segs, a, b), cut_segs(line.gr, a, b), **{**opt, "structure": q, "turnout": bool(turn)})
        out.append((a, b, e))
    line.ids = {k: v[0] for k, v in ids.items()}
    line.edges = out
    return out


def edge_at(line, s):
    for a, b, e in line.edges:
        if a <= s <= b:
            return e, s - a
    raise ValueError(s)


def fit_line(xy, start, end, pitch, lam, name, soft=0.0):
    segs, d, e = align.knots_fit(start, end, xy, pitch=pitch, lam=lam, soft=soft)
    km = max(max(abs(a), abs(b)) for _, a, b in segs)
    miss = np.hypot(e[0] - end[0], e[1] - end[1]) if end is not None else 0
    print(f"{name}: 長さ {sum(s[0] for s in segs):7.1f}  最小半径 {1 / max(km, 1e-9):7.0f}  ずれ rms {np.sqrt((d ** 2).mean()):.2f} 最大 {abs(d).max():.2f}（{np.argmax(abs(d)) * 6} m）  終点 {miss:.4f}", flush=True)
    return segs


def scaled(line, a, b, L):
    """本線の a〜b の縦断を、長さ L の線に写す（両端の高さは変わらない）。"""
    f = L / (b - a)
    return [(l * f, g0 / f, g1 / f) for l, g0, g1 in cut_segs(line.gr, a, b)], line.y(a)


def teardrop(p, R0, turn=1, ease=60.0, gap=SPACING):
    """終端の姿勢 p から出て、右へ gap（turn の側）ずれた逆向きの姿勢に戻る折り返し線。
    左右対称の形: 緩和 → 反対へ a → 大きく m 回る → 反対へ a → 緩和。a だけが未知で、横のずれから決まる。"""
    u = turn / R0

    def segs(a):
        m = np.pi * R0 + 2 * a + ease               # 反対向きに曲がった分も戻す
        return [(ease, 0, -u), (a, -u, -u), (2 * ease, -u, u), (m, u, u), (2 * ease, u, -u), (a, -u, -u), (ease, -u, 0)]

    def off(a):
        W = align.walk(p, segs(a), 10)
        lat = -(W[1][-1] - p[0]) * np.sin(p[2]) + (W[2][-1] - p[1]) * np.cos(p[2])
        return lat - gap * turn, (W[1][-1], W[2][-1], W[3][-1])

    lo, hi = 0.2 * R0, 1.5 * R0
    f0 = off(lo)[0]
    for _ in range(60):
        m = (lo + hi) / 2
        if off(m)[0] * f0 > 0:
            lo = m
        else:
            hi = m
    return segs(lo), off(lo)[1]


def ramp(L, y0, g0, y1, g1):
    """高さと勾配をつなぐ縦断（3 次に相当する、勾配の折れ線）。"""
    m = (2 * (y1 - y0) / L) - (g0 + g1) / 2      # 中央の勾配
    return [(L / 2, g0, m), (L / 2, m, g1)]


def profile_xy(gr, y0):
    """縦断の折れ線 (s, y)。"""
    S, Y = [0.0], [y0]
    s, y = 0.0, y0
    for L, g0, g1 in gr:
        for u in np.linspace(0, L, max(2, int(L / 5) + 1))[1:]:
            g = g0 + (g1 - g0) * u / L
            S.append(s + u), Y.append(y + (g0 + g) / 2 * u)
        s, y = s + L, y + (g0 + g1) / 2 * L
    return np.array(S), np.array(Y)


def profile(S, h, w, L, pitch=60.0, lam=30.0):
    """地面の高さ h（重み w）に、勾配の折れ線を合わせる。外れ値（こ線橋など）は反復で重みを下げる。"""
    n = int(round(L / pitch))
    p = L / n
    # 未知数: 始点の高さと、各折れ点の勾配
    u = np.asarray(S)[:, None] / p - np.arange(n + 1)[None]
    r2 = lambda x: np.where(x > 0, x, 0) ** 2 / 2
    A = (r2(u + 1) - 2 * r2(u) + r2(u - 1)) * p
    v = np.asarray(S) / p
    A[:, 0] = (v - v ** 2 / 2 + r2(v - 1)) * p
    A = np.c_[np.ones(len(S)), A]
    D = np.zeros((n, n + 2))
    D[np.arange(n), np.arange(n) + 1], D[np.arange(n), np.arange(n) + 2] = -1, 1
    D *= lam * p / 10
    q = w.copy()
    for _ in range(8):
        M = A * q[:, None]
        x = np.linalg.lstsq(np.vstack([M, D]), np.r_[h * q, np.zeros(n)], rcond=None)[0]
        e = h - A @ x
        q = w / np.sqrt(1 + (e / .25) ** 2)
    g = x[1:]
    return [(p, float(g[i]), float(g[i + 1])) for i in range(n)], float(x[0])


if __name__ == "__main__":
    net = Net()
    start, C, t0 = fit_main()
    full = align.curves(t0, 34480.0, C)
    W = align.walk(start, cut_segs(full, 0, S0 - t0), 10)
    g, y0 = grades(PVI, S0, S1)
    MAIN = dict(kind="slab", speed=275)
    D = Line((W[1][-1], W[2][-1], W[3][-1]), cut_segs(full, S0 - t0, S1 - t0), g, y0, pair=1, **MAIN)
    p = D.at(0)
    off = lambda q, d: (q["x"] - np.sin(q["th"]) * d, q["z"] + np.cos(q["th"]) * d, q["th"])
    us = parallel(D.start, D.segs, SPACING)
    # 縦断は、下り線の同じ地点と同じ高さになるように、区間ごとの長さの比で移す
    to_u = lambda s: np.interp(s, np.r_[0, np.cumsum([q[0] for q in D.segs])], np.r_[0, np.cumsum([q[0] for q in us])])
    cut = np.unique(np.round(np.r_[0, np.cumsum([q[0] for q in D.gr]), np.cumsum([q[0] for q in D.segs])], 6))
    cut = cut[np.r_[True, np.diff(cut) > .5]]
    cut[-1] = D.L
    e = np.r_[0, np.cumsum([q[0] for q in D.gr])]
    gu = []
    for a, b in zip(cut[:-1], cut[1:]):
        l, g0, g1 = D.gr[(i := min(int(np.searchsorted(e, (a + b) / 2)) - 1, len(D.gr) - 1))]
        n = float(to_u(b) - to_u(a))
        gu.append((n, *(float((g0 + (g1 - g0) * (q - e[i]) / l) * (b - a) / n) for q in (a, b))))
    U = Line(off(p, SPACING), us, gu, y0, pair=-1, **MAIN)
    print(f"本線の長さ 下り {D.L:.1f} 上り {U.L:.1f}")
    # OSM の下り線からの横のずれを保ったまま、合わせた線形の上へ移す
    op, os_ = osm_down()
    ok = (os_ > S0 - 300) & (os_ < S1 + 300)
    oS, oX, oZ = os_[ok], op[ok, 0], op[ok, 1]
    oT = np.arctan2(np.gradient(oZ), np.gradient(oX))

    def remap(xy):
        P, _ = align.resample(np.asarray(xy), 5)
        S, X, Z = np.arange(oS[0], oS[-1], 5.0), None, None
        X, Z = np.interp(S, oS, oX), np.interp(S, oS, oZ)
        T = np.arctan2(np.gradient(Z), np.gradient(X))
        d, s = align.dist(P[:, 0], P[:, 1], S, X, Z, T)
        s2 = np.clip(s - S0, 0, D.L)
        mx, mz, mt = np.interp(s2, D.S, D.X), np.interp(s2, D.S, D.Z), np.interp(s2, D.S, D.T)
        Q = np.c_[mx - np.sin(mt) * d, mz + np.cos(mt) * d]
        w = np.clip((90 - np.abs(d)) / 60, 0, 1)[:, None]
        return P * (1 - w) + Q * w

    def on(line, xy, name=None):
        s, d = line.near(*remap([xy, (xy[0] + .1, xy[1] + .1)])[0])
        assert abs(d) < 4, (name, d)
        return line.mark(s, name) if name else s

    def pt(s, d):
        q = D.at(s - S0)
        return q["x"] - np.sin(q["th"]) * d, q["z"] + np.cos(q["th"]) * d

    pose = lambda line, s: (lambda q: (q["x"], q["z"], q["th"]))(line.at(s))

    def spine(tab, tail=None):
        """本線からの横のずれの表 [(下り線の距離, 右へ m)] を、なめらかな点列にする。tail: そのあとに続ける OSM の線。"""
        from scipy.interpolate import PchipInterpolator
        tab = np.array(tab, float)
        s = np.arange(tab[0, 0], tab[-1, 0] + .1, 4.0)
        d = PchipInterpolator(*tab.T)(s)
        x, z, th = (np.interp(s - S0, D.S, v) for v in (D.X, D.Z, D.T))
        q = np.c_[x - np.sin(th) * d, z + np.cos(th) * d]
        if tail is None:
            return q
        r = remap(tail)
        i = np.argmin(np.hypot(*(r - q[-1]).T))
        return np.r_[q, r[i + 3:]]

    def loop(xy, base, sa, sb, name, **k):
        """本線 base の sa から分かれて sb に戻る線。"""
        base.mark(sa, name + "a"), base.mark(sb, name + "b")
        seg = fit_line(xy, pose(base, sa), pose(base, sb), k.pop("pitch", 20), k.pop("lam", 3e4), name, soft=k.pop("soft", 0))
        gr, y = scaled(base, sa, sb, sum(s[0] for s in seg))
        return Line(pose(base, sa), seg, gr, y, kind="slab", turnout=True, speed=k.pop("speed", 80), **k)

    # ---- 越後湯沢。ホームの縁（OSM のホームの輪郭）から 1.76 m 外が軌道中心 ----
    ws, us_ = (lambda s: s - S0), (lambda s: U.near(*pose(D, s - S0)[:2])[0])
    near = dict(pitch=14, lam=6e3)
    W1 = loop(spine([(-425, 0), (-405, -.35), (-370, -2.4), (-335, -4.4), (-300, -4.84), (0, -4.84), (190, -4.64), (290, -4.84), (330, -4.5), (370, -2.6), (408, -.4), (430, 0)]), D, ws(-425), ws(430), "12番線", **near)
    E1 = loop(spine([(-425, 4.3), (-405, 4.65), (-370, 6.7), (-335, 8.7), (-300, 9.24), (0, 9.16), (190, 9.24), (290, 9.24), (330, 8.8), (370, 6.9), (408, 4.7), (430, 4.3)]), U, us_(-425), us_(430), "13番線", **near)

    def branch(ways, base, a, name, pvi, end=None, base_end=None, **k):
        """線 base の途中 a から分かれる線。end があれば base_end の線の途中につなぐ。ways: OSM の way の番号か、点列。"""
        sa = base.mark(base.near(*a)[0], name + "a")
        xy = remap(chain(ways, np.array(a))) if isinstance(ways, list) else ways
        e = (xy[-1][0], xy[-1][1], None)
        if end is not None:
            sb = base_end.mark(base_end.near(*end)[0], name + "b")
            e = pose(base_end, sb)
        seg = fit_line(xy, pose(base, sa), e, k.pop("pitch", 20), k.pop("lam", 3e4), name, soft=k.pop("soft", 130))
        L = sum(s[0] for s in seg)
        q = base.at(sa)
        if pvi:
            gr, y = grades([(0, q["y"])] + [(min(s, L), v) for s, v in pvi if s < L] + [(L, pvi[-1][1])], 0, L, k.pop("rv", 5000))
        elif end is not None:
            r = base_end.at(sb)
            gr, y = ramp(L, q["y"], q["g"], r["y"], r["g"]), q["y"]
        return Line(pose(base, sa), seg, gr, y, **{**dict(kind="slab", turnout=True, speed=70), **k})

    GALA = [(797, 367.6), (1552, 352.5), (2045, 350.38), (3000, 350.38)]
    g1 = spine([(-356, -3.4), (-335, -5.6), (-310, -8.7), (-280, -12.0), (-250, -14.2), (-140, -16.2), (-32, -17.0), (28, -17.56), (110, -16.4), (183, -15.36), (230, -13.2), (270, -11.4), (330, -10.6)], chain([401799150, 396229666, 396229668]))
    g2 = spine([(-356, 7.6), (-335, 9.9), (-310, 12.9), (-280, 16.2), (-250, 18.1), (-140, 20.4), (-37, 22.06), (16, 21.7), (100, 20.4), (182, 18.86), (230, 17.0), (270, 16.0), (320, 15.8)], chain([24399141, 566898622, 566898619], np.array((-136, -201))))
    G1 = branch(g1, W1, pt(-356, -3.4), "11番線・ガーラ湯沢 西線", GALA, **near)
    G2 = branch(g2, E1, pt(-356, 7.6), "14番線・ガーラ湯沢 東線", GALA, **near)
    def cross(A, a, B, b, name):
        """渡り線。両端の姿勢を曲率の折れ線でつなぐ（曲がりをいちばん小さくする）。"""
        sa, sb = A.mark(A.near(*a)[0], name + "a"), B.mark(B.near(*b)[0], name + "b")
        p, q = pose(A, sa), pose(B, sb)
        L0 = np.hypot(p[0] - q[0], p[1] - q[1])
        n = 8

        def seg(v):
            return [((L0 + v[-1]) / n, v[i] * 1e-3, v[i + 1] * 1e-3) for i in range(n)]

        def res(v):
            W = align.walk(p, seg(v), 10)
            return np.r_[1e3 * (W[1][-1] - q[0]), 1e3 * (W[2][-1] - q[1]), 1e4 * np.sin(W[3][-1] - q[2]), v[:-1] * .1, np.diff(v[:-1]) * .1]

        r = least_squares(res, np.zeros(n + 2), x_scale=1.0)
        s = seg(r.x)
        km = max(max(abs(a_), abs(b_)) for _, a_, b_ in s)
        L = sum(x[0] for x in s)
        ya, yb = A.at(sa), B.at(sb)
        print(f"{name}: 長さ {L:.1f}  最小半径 {1 / km:.0f}  高さの差 {yb['y'] - ya['y']:.2f}")
        return Line(p, s, ramp(L, ya["y"], ya["g"], yb["y"], yb["g"]), ya["y"], kind="slab", turnout=True, speed=60)

    # 両渡り線（シーサスクロッシング）
    x1 = cross(G1, pt(236, -13), W1, pt(372, -2.5), "渡り 11→本線")
    x2 = cross(W1, pt(236, -4.8), G1, pt(372, -10.2), "渡り 12→ガーラ")
    x3 = cross(G2, pt(236, 16.8), E1, pt(372, 6.8), "渡り 14→本線")
    x4 = cross(E1, pt(236, 9.2), G2, pt(372, 17), "渡り 13→ガーラ")
    x5 = cross(G1, (-790, -1249), G2, (-816, -1319), "第二湯元トンネル内の渡り 1")
    x6 = cross(G2, (-795, -1247), G1, (-812, -1320), "第二湯元トンネル内の渡り 2")
    # 保守基地線（ガーラ湯沢）
    yard = dict(kind="standard", speed=25, pitch=16, lam=6e3)
    m1 = branch([566898609], G2, (-813, -1323), "保守基地 1", [(3000, 350.38)], **yard)
    m2 = branch([566898616], m1, (-825, -1419), "保守基地 2", [(3000, 350.38)], **yard)
    m3 = branch([566898613], m1, (-829, -1453), "保守基地 3", [(3000, 350.38)], **yard)

    # ---- 浦佐。相対式ホーム 2 面、通過線 2 本 ----
    P0, P1 = 29510, 29930
    Wu = loop(spine([(29330, 0), (29352, -.4), (29390, -2.8), (29425, -5.0), (29460, -5.6), (29940, -5.6), (29975, -4.9), (30010, -2.7), (30048, -.4), (30070, 0)]), D, ws(29330), ws(30070), "浦佐 11番線", **near)
    Eu = loop(spine([(29330, 4.3), (29352, 4.7), (29390, 7.1), (29425, 9.3), (29460, 9.9), (29940, 9.9), (29975, 9.2), (30010, 7.0), (30048, 4.7), (30070, 4.3)]), U, us_(29330), us_(30070), "浦佐 12番線", **near)

    def spur(ways, base, a, name, pvi, **k):
        """線 base の途中から、うしろ向き（起点の向き）に分かれる線。"""
        sa = base.mark(base.near(*a)[0], name + "a")
        q = base.at(sa)
        xy = remap(chain(ways, np.array(a)))
        st = (q["x"], q["z"], q["th"] + np.pi)
        seg = fit_line(xy, st, (*xy[-1], None), k.pop("pitch", 20), k.pop("lam", 1e4), name)
        L = sum(s[0] for s in seg)
        gr, y = grades([(0, q["y"])] + [(s, v) for s, v in pvi if s < L] + [(L, pvi[-1][1])], 0, L, 3000)
        return Line(st, seg, gr, y, **{**dict(kind="slab", turnout=True, speed=45), **k})

    ground = lambda x, z: float(geo.elevation(np.array([x]), np.array([z]))[0])
    yd = ground(9880, -24454) + F
    Sp = spur([401841272, 401841236, 401841226], Wu, (9949, -25431), "浦佐 保守基地線", [(300, 130.3), (985, yd), (3000, yd)])
    yard["pitch"] = 18
    s1 = branch([401841271], Sp, (9858, -24263), "浦佐 保守基地 2", [(3000, yd)], **yard)
    s2 = branch([401841274], Sp, (9861, -24305), "浦佐 保守基地 3", [(3000, yd)], **yard)

    # ---- トンネルの奥の折り返し線（架空） ----
    da, ua, db, ub = D.at(0), U.at(0), D.at(D.L), U.at(U.L)
    (na, ea), (nb, eb) = teardrop((da["x"], da["z"], da["th"] + np.pi), 420, -1), teardrop((db["x"], db["z"], db["th"]), 420, 1)
    print("折り返し線の終点のずれ", np.round([ea[0] - ua["x"], ea[1] - ua["z"], eb[0] - ub["x"], eb[1] - ub["z"]], 3))
    LS = sum(s[0] for s in na)
    La = Line((da["x"], da["z"], da["th"] + np.pi), na, ramp(LS, da["y"], -da["g"], ua["y"], ua["g"]), da["y"], kind="slab", speed=110)
    LN = sum(s[0] for s in nb)
    Lb = Line((db["x"], db["z"], db["th"]), nb, ramp(LN, db["y"], db["g"], ub["y"], -ub["g"]), db["y"], kind="slab", speed=110)
    print(f"折り返し線: 南 {LS:.0f} m（始点 {da['y']:.1f} 終点 {ua['y']:.1f}） 北 {LN:.0f} m（{db['y']:.1f} {ub['y']:.1f}）")

    # ---- 上越線（在来線） ----
    NARROW = dict(kind="narrow", speed=100)

    def surface(start_way, rev, z_end, name, **k):
        """OSM の本線をたどり、標高データの路盤の高さに縦断を合わせる。橋の way の上は標高を使わない。"""
        ids, xy, br = osm.follow(R, start_way, rev, z_end)
        P, t = align.resample(xy, 12)
        i0, i1 = np.argmin(abs(t - 2 * 0)), len(P) - 1
        th = np.arctan2(*(P[3] - P[0])[::-1])
        seg = fit_line(P, (P[0, 0], P[0, 1], th), (P[-1, 0], P[-1, 1], None), 30, 2.0e4, name)
        W = align.walk((P[0, 0], P[0, 1], th), seg, 5)
        S = np.arange(0, W[0][-1], 4.0)
        x, z, tt = (np.interp(S, W[0], v) for v in W[1:])
        h = np.median([geo.elevation(x - np.sin(tt) * o, z + np.cos(tt) * o) for o in (-1.2, -.4, .4, 1.2)], axis=0) + .607
        st, w = [], np.ones(len(S))
        for a, b in br:                          # 橋の両端の座標 → 距離
            sa, sb = (align.dist([q[0]], [q[1]], *W)[1][0] for q in (a, b))
            w[(S > sa - 6) & (S < sb + 6)] = 0
            st.append((sa - 1, sb + 1))
        gr, y = profile(S, h, w, W[0][-1])
        rl = np.interp(S, *profile_xy(gr, y))
        print(f"   縦断: 路盤との差 rms {np.sqrt((((rl - h) * w) ** 2).sum() / w.sum()):.2f} m、最急 {max(abs(g[1]) for g in gr) * 1000:.0f}‰、橋 {len(st)}")
        types, pos = [], 0.0
        for a, b in sorted(st):
            if a - pos > 3:
                types.append((pos, a, "earth"))
            types.append((max(a, pos), b, "viaduct"))
            pos = b
        types.append((pos, W[0][-1], "earth"))
        return Line((P[0, 0], P[0, 1], th), seg, gr, y, structure=types, **{**NARROW, **k})

    Dn = surface(401799187, False, -27300, "上越線 下り", pair=0)
    Un = surface(401799183, True, -27300, "上越線 上り", pair=0)

    def side_track(ways, base, a, b, name, rev=False, **k):
        """上越線の副本線。両端を本線につなぐ（b が None なら行き止まり）。高さは本線に合わせる。"""
        sa = base.mark(base.near(*a)[0], name + "a")
        xy = chain(ways, np.array(a))
        e = (*xy[-1], None)
        if b:
            sb = base.mark(base.near(*b)[0], name + "b")
            e = pose(base, sb)
        p = pose(base, sa)
        if rev:
            p = (p[0], p[1], p[2] + np.pi)
        seg = fit_line(xy, p, e, 12, 1.5e3, name)
        L = sum(s[0] for s in seg)
        if b:
            gr, y = scaled(base, sa, sb, L)
        elif rev:
            c = cut_segs(base.gr, max(0, sa - L), sa)
            gr, y = [(l, -g1, -g0) for l, g0, g1 in c[::-1]], base.y(sa)
        else:
            gr, y = cut_segs(base.gr, sa, sa + L), base.y(sa)
        return Line(p, seg, gr, y, **{**NARROW, "turnout": True, "speed": 45, "structure": [(0, L, "earth")], **k})

    n2 = side_track([401799209, 24399193, 401799203, 974008724], Dn, (219, 155), (-72, -132), "上越線 2番線")
    n3 = side_track([974008727, 401799218, 401799207, 401799201, 401799222], Un, (219, 143), (-117, -203), "上越線 3番線")
    n0 = side_track([401799217], Dn, (-36, -90), None, "ほくほく線 0番線", rev=True)

    # ---- 構造物の区間 ----
    TUN = [(S0, -455, "tunnel"), (-455, 1446, "deck"), (1446, 1576, "tunnel"), (1576, 1700, "deck"), (1700, 6172, "tunnel"), (6172, 6332, "deck"), (6332, 10442, "tunnel"), (10442, 10564, "deck"),
           (10564, 11200, "tunnel"), (11200, 11272, "deck"), (11272, 11415, "tunnel"), (11415, 11462, "deck"), (11462, 13942, "tunnel"), (13942, 14010, "earth"), (14010, 25216, "tunnel"), (25216, 30724, "deck"),
           (30724, S1, "tunnel")]
    # 架線柱を専用モデル（門形・上屋・シェルター）が持つ区間に、印の 1 を付ける。blender/joetsu/spec.py の GANTRY に合わせる
    BARE = [(-455, 520), (1576, 1700), (6172, 6332), (10442, 10564), (11200, 11272), (11415, 11462), (13942, 14010), (29215, 30200)]
    TUN = [(max(a, u), min(b, v), k, *f) for a, b, k in TUN
           for u, v, *f in [q for p, q0 in zip([S0, *[b for _, b in BARE]], [*BARE, (S1, S1)]) for q in ((p, q0[0]), (*q0, 1))] if min(b, v) - max(a, u) > .01]
    D.opt["structure"] = [(a - S0, b - S0, *k) for a, b, *k in TUN]
    # 上り線の境目は、下り線の真横の位置
    conv = lambda s: 0.0 if s == S0 else U.L if s == S1 else us_(s)
    U.opt["structure"] = [(conv(a), conv(b), *k) for a, b, *k in TUN]
    for l in (W1, E1, x1, x2, x3, x4, Wu, Eu):
        l.opt["structure"] = [(0, l.L, "deck", 1)]
    for l, z0, z1 in ((G1, -1206, -1322), (G2, -1207, -1322)):
        a, b = (float(l.S[np.argmin(abs(l.Z - z) + 1e6 * (l.S < 1000))]) for z in (z0, z1))
        l.opt["structure"] = [(0, 1700, "deck", 1), (1700, a, "deck"), (a, b, "box"), (b, l.L, "earth")]
        print(f"   第二湯元トンネル {a:.0f}–{b:.0f}  RL {l.y(a):.2f} → {l.y(b):.2f}")
    for l in (x5, x6):
        l.opt["structure"] = [(0, l.L, "box")]
    for l in (m1, m2, m3, s1, s2):
        l.opt["structure"] = [(0, l.L, "earth")]
    sp = next(s for s in np.arange(300, Sp.L, 5) if (lambda q: q["y"] - ground(q["x"], q["z"]))(Sp.at(s)) < 2.2)
    Sp.opt["structure"] = [(0, 250, "deck", 1), (250, sp, "deck"), (sp, Sp.L, "earth")]
    La.opt["structure"], Lb.opt["structure"] = [(0, La.L, "tunnel")], [(0, Lb.L, "tunnel")]

    # ---- 線路網に入れる ----
    lay(net, D), lay(net, U)
    n = lambda line, name, side: (line.ids[name], side)
    lay(net, W1, {"a": n(D, "12番線a", 1), "b": n(D, "12番線b", -1)})
    lay(net, E1, {"a": n(U, "13番線a", 1), "b": n(U, "13番線b", -1)})
    lay(net, G1, {"a": n(W1, "11番線・ガーラ湯沢 西線a", 1)}, turnout=lambda a, b: b < 800)
    lay(net, G2, {"a": n(E1, "14番線・ガーラ湯沢 東線a", 1)}, turnout=lambda a, b: b < 800)
    for l, A, B, name in ((x1, G1, W1, "渡り 11→本線"), (x2, W1, G1, "渡り 12→ガーラ"), (x3, G2, E1, "渡り 14→本線"), (x4, E1, G2, "渡り 13→ガーラ"),
                          (x5, G1, G2, "第二湯元トンネル内の渡り 1"), (x6, G2, G1, "第二湯元トンネル内の渡り 2")):
        lay(net, l, {"a": n(A, name + "a", 1), "b": n(B, name + "b", -1)})
    lay(net, m1, {"a": n(G2, "保守基地 1a", 1)})
    lay(net, m2, {"a": n(m1, "保守基地 2a", 1)}), lay(net, m3, {"a": n(m1, "保守基地 3a", 1)})
    lay(net, Wu, {"a": n(D, "浦佐 11番線a", 1), "b": n(D, "浦佐 11番線b", -1)})
    lay(net, Eu, {"a": n(U, "浦佐 12番線a", 1), "b": n(U, "浦佐 12番線b", -1)})
    lay(net, Sp, {"a": n(Wu, "浦佐 保守基地線a", -1)})
    lay(net, s1, {"a": n(Sp, "浦佐 保守基地 2a", 1)}), lay(net, s2, {"a": n(Sp, "浦佐 保守基地 3a", 1)})
    lay(net, La, {"a": n(D, "a", -1), "b": n(U, "a", -1)}), lay(net, Lb, {"a": n(D, "b", 1), "b": n(U, "b", 1)})
    lay(net, Dn), lay(net, Un)
    lay(net, n2, {"a": n(Dn, "上越線 2番線a", 1), "b": n(Dn, "上越線 2番線b", -1)})
    lay(net, n3, {"a": n(Un, "上越線 3番線a", 1), "b": n(Un, "上越線 3番線b", -1)})
    lay(net, n0, {"a": n(Dn, "ほくほく線 0番線a", -1)})

    # ---- 分岐器のはじめの向き: 停車する列車がホームに入る向き ----
    def throw(base, name, side, line, last=False):
        net.nodes[base.ids[name]]["sw"][str(side)] = line.edges[-1 if last else 0][2]
    throw(D, "12番線a", 1, W1), throw(D, "12番線b", -1, W1, True), throw(U, "13番線a", 1, E1), throw(U, "13番線b", -1, E1, True)
    throw(D, "浦佐 11番線a", 1, Wu), throw(D, "浦佐 11番線b", -1, Wu, True), throw(U, "浦佐 12番線a", 1, Eu), throw(U, "浦佐 12番線b", -1, Eu, True)

    # ---- 駅 ----
    def station(line, p, name, length, side, **k):
        """p: 下り線の距離、または (x, z)。side: 線路の向きから見たホームの側。"""
        x, z = pt(p, 0) if np.isscalar(p) else p
        s = line.near(x, z)[0]
        e, u = edge_at(line, s)
        net.stations.append(dict(id=net._id("s"), edge=e, s=round(u, 2), len=length, side=side, name=name, **k))
        return e, u

    yz = [station(l, -34, "越後湯沢", 420, s, own=True) for l, s in ((G1, 1), (W1, -1), (E1, 1), (G2, -1))]
    gl = [station(l, (-888, -1601), "ガーラ湯沢", 300, s, own=True) for l, s in ((G1, 1), (G2, -1))]
    ur = [station(l, (P0 + P1) / 2, "浦佐", 420, s, own=True) for l, s in ((Wu, -1), (Eu, 1))]
    local = [("石打", (-493, -5916), 90), ("大沢", None, 80), ("上越国際スキー場前", None, 80), ("塩沢", (3417, -11725), 120), ("六日町", (5864, -14580), 150), ("五日町", None, 120)]
    yn = [station(Dn, (14, -28), "越後湯沢", 150, 1, own=True), station(n2, (22, -28), "越後湯沢", 150, -1, own=True), station(n3, (28, -36), "越後湯沢", 140, 1, own=True), station(Un, (10, -72), "越後湯沢", 140, -1, own=True)]
    for name, c, L in local:
        if c is None:
            continue
        station(Dn, c, name, L, -1), station(Un, c, name, L, 1)
    un = [station(Dn, (9990, -25705), "浦佐", 170, -1), station(Un, (10010, -25705), "浦佐", 170, 1)]

    data = dict(
        v=1, id="joetsu", name="上越新幹線 越後湯沢〜浦佐・ガーラ湯沢", origin=dict(lat=geo.ORIGIN[0], lon=geo.ORIGIN[1], crs="EPSG:6676"), net=net.json(),
        trains=[dict(model="e4", variant="toki", units=8, edge=yz[1][0], s=round(yz[1][1], 2), dir=1, auto=True),
                dict(model="e4", variant="yamabuki", units=8, edge=gl[1][0], s=round(gl[1][1], 2), dir=-1, auto=False),
                dict(model="e4", variant="yamabuki", units=8, edge=ur[1][0], s=round(ur[1][1], 2), dir=-1, auto=True),
                dict(model="kiha101", variant="kiha100", units=2, edge=yn[0][0], s=round(yn[0][1], 2), dir=1, auto=True, shuttle=True)])
    os.makedirs(OUT, exist_ok=True), os.makedirs(DATA, exist_ok=True)
    path = os.path.join(OUT, "route.json")
    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(path, f"{os.path.getsize(path) / 1e3:.0f} kB  節点 {len(net.nodes)} 線路 {len(net.edges)} 駅 {len(net.stations)}")
    lines = dict(D=D, U=U, W1=W1, E1=E1, G1=G1, G2=G2, x1=x1, x2=x2, x3=x3, x4=x4, x5=x5, x6=x6, m1=m1, m2=m2, m3=m3, Wu=Wu, Eu=Eu, Sp=Sp, s1=s1, s2=s2, Dn=Dn, Un=Un, n2=n2, n3=n3, n0=n0)
    # Blender のスクリプト用に、線路の中心の点列（10 m おき）を書いておく
    tr = {}
    for k, l in lines.items():
        s = np.unique(np.r_[np.arange(0, l.L, 5 if l.L < 4000 else 10), l.L])
        x, z, th = (np.interp(s, l.S, v) for v in (l.X, l.Z, l.T))
        ys = np.interp(s, *profile_xy(l.gr, l.y0))
        tr[k] = [[round(float(v), 3) for v in q] for q in zip(s, x, z, ys, th)]
    json.dump(dict(S0=S0, spacing=SPACING, lines=tr, structure={k: l.opt.get("structure") for k, l in lines.items()}), open(os.path.join(DATA, "tracks.json"), "w"), separators=(",", ":"))
