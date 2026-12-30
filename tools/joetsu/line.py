"""線形・縦断・線路網の部品（route.py が使う）。

平面: 上越新幹線の下り線は、OpenStreetMap の線路中心に直線・緩和曲線・円曲線の並びを合わせたもの（alignment.json。fit.py が作る）。上り線は、
      大宮の北で東北新幹線と分かれたあとは、その 4.3 m 右。駅の副本線・支線・上越線は、OpenStreetMap の線路中心に曲率の折れ線を合わせる。
縦断: 工事誌の縦断面図（塩沢トンネル）と、標高データに写った坑口・掘割・交差する線路の高さから決めた折れ線（PVI。全線は profile.py が作る）。
      根拠は models/joetsu/REFERENCES.md。
"""
import hashlib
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


def chain(ways, first=None, rail=None):
    """way を順につないだ折れ線。向きは自動でそろえる。"""
    p = [(rail or R).xy(w) for w in ways]
    out = p[0]
    gap = [min(np.hypot(*(e - q)) for q in (p[1][0], p[1][-1])) for e in (out[0], out[-1])] if len(p) > 1 else [0, 0]
    if abs(gap[0] - gap[1]) > 5 or first is None:       # 次の way につながる端を後ろにする
        out = out[::-1] if gap[0] < gap[1] else out
    elif np.hypot(*(out[0] - first)) > np.hypot(*(out[-1] - first)):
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
        self.signals = []                        # 自動運転の列車が、先の線路が空くのを待つ所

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
            for k in ("turnout", "pair", "speed"):
                if e.get(k):
                    d[k] = e[k]
            if e.get("zones"):
                d["zones"] = [[r(a, 2), r(b, 2), v] for a, b, v in e["zones"]]
            if e.get("deck"):
                d["deck"] = [[r(a, 1), r(b, 2), r(c, 2)] for a, b, c in e["deck"]]
            if e.get("sup"):
                d["sup"] = [[r(a, 1), k] for a, k in e["sup"]]
            if e.get("spans"):
                d["spans"] = [[r(a, 1), r(b, 1), [r(v, 1) for v in l]] for a, b, l in e["spans"]]
            if e.get("structure"):
                d["structure"] = [[r(a, 2), r(b, 2), *t] for a, b, *t in e["structure"]]
            edges.append(d)
        return dict(v=1, seq=self.seq, nodes=nodes, edges=edges, stations=self.stations, signals=self.signals)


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


def parallel(start, segs, d, block=20):
    """右へ d の間隔を保つ線形。緩和曲線は平行に移すと緩和曲線でなくなるので、各区間の長さを合わせて間隔のずれを消す。
    長い線では、block 区間ずつ順に解き、残ったずれを次のまとまりで消す。"""
    p, out, q, worst, moved = start, [], (start[0] - np.sin(start[2]) * d, start[1] + np.cos(start[2]) * d, start[2]), 0.0, 0.0
    for i in range(0, len(segs), block):
        part = segs[i:i + block]
        n, e, m = _parallel(p, part, d, q)
        out += n
        worst, moved = max(worst, e), max(moved, m)
        p, q = (tuple(float(v[-1]) for v in align.walk(o, s, 25)[1:]) for o, s in ((p, part), (q, n)))
    print(f"上り線: 間隔 {d} m からのずれ 最大 {worst:.3f} m、長さの直し 最大 {moved:.1f} m")
    return out


def _parallel(start, segs, d, s0):
    S, X, Z, T = align.walk(start, segs, 25)
    tx, tz = X - np.sin(T) * d, Z + np.cos(T) * d
    first = offset_segs(segs, d)
    a, b = np.array([q[1:] for q in first]).T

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
        w = .004 * np.maximum(1, 25 / np.abs(n0))    # 長さをむやみに変えない重み（短い区間ほど動かさない）
        n = n + np.linalg.lstsq(np.r_[J, np.diag(w)], np.r_[-r, (n0 - n) * w], rcond=None)[0]
    return list(zip(n, a, b)), float(np.abs(off(n)).max()), float(np.abs(n - n0).max())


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
    st, zones, deck, sup = opt.pop("structure", None), opt.pop("zones", None) or [], opt.pop("deck", None) or [], opt.pop("sup", None) or []
    spans = opt.pop("spans", None) or []
    for (na, a), (nb, b) in zip(cuts[:-1], cuts[1:]):
        ia, ib = ids[na], ids[nb]
        sa = ia[1] if na == "a" else 1
        sb = ib[1] if nb == "b" else -1
        q = [(max(u, a) - a, min(v, b) - a, *t) for u, v, *t in st if v > a + .01 and u < b - .01] if st else None
        o = {k: v(a, b) if callable(v) else v for k, v in opt.items()}
        o["zones"] = [(max(u, a) - a, min(v, b) - a, k) for u, v, k in zones if v > a + .01 and u < b - .01]
        o["sup"] = [(s - a, k) for s, k in sup if a < s < b]
        o["deck"] = widths(deck, a, b)
        o["spans"] = [(max(u, a) - a, min(v, b) - a, [w - a for w in l if a <= w < b]) for u, v, l in spans if v > a + .01 and u < b - .01]
        e = net.edge(ia[0], sa, ib[0], sb, cut_segs(line.segs, a, b), cut_segs(line.gr, a, b), **{**o, "structure": q, "turnout": bool(o.get("turnout"))})
        out.append((a, b, e))
    line.ids = {k: v[0] for k, v in ids.items()}
    line.edges = out
    return out


def widths(deck, a, b):
    """床版の幅の表 [(距離, 左, 右)] から a〜b を切り出す。"""
    q = [v for v in deck if a <= v[0] <= b]
    if len(q) < 2 and not (deck and deck[0][0] <= a and deck[-1][0] >= b):
        return None

    def at(s):
        i = next(i for i in range(1, len(deck)) if deck[i][0] >= s)
        p, n = deck[i - 1], deck[i]
        u = (s - p[0]) / max(n[0] - p[0], 1e-9)
        return tuple((p[j] if u < .5 else n[j]) if p[j] < 0 or n[j] < 0 else p[j] + (n[j] - p[j]) * u for j in (1, 2))

    out = [(v[0] - a, v[1], v[2]) for v in q]
    if deck[0][0] < a and (not out or out[0][0] > .01):
        out.insert(0, (0.0, *at(a)))
    if deck[-1][0] > b and out[-1][0] < b - a - .01:
        out.append((b - a, *at(b)))
    return out


def edge_at(line, s):
    for a, b, e in line.edges:
        if a <= s <= b:
            return e, s - a
    raise ValueError(s)


def fit_line(xy, start, end, pitch, lam, name, soft=0.0, iters=8):
    """点列 xy に合わせた線形。同じ入力の答えは、キャッシュ（geo.CACHE）に取っておく。"""
    key = hashlib.sha1(repr([np.round(xy, 5).tolist(), [v if v is None else round(float(v), 8) for v in (*start, *end)], pitch, lam, soft, iters]).encode()).hexdigest()
    path = os.path.join(geo.CACHE, "fit", key + ".json")
    if os.path.exists(path):
        segs, d, e = json.load(open(path))
        d = np.array(d)
    else:
        segs, d, e = align.knots_fit(start, end, xy, pitch=pitch, lam=lam, soft=soft, iters=iters)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        json.dump([segs, d.tolist(), [float(v) for v in e]], open(path, "w"))
    km = max(max(abs(a), abs(b)) for _, a, b in segs)
    miss = np.hypot(e[0] - end[0], e[1] - end[1]) if end is not None else 0
    print(f"{name}: 長さ {sum(s[0] for s in segs):7.1f}  最小半径 {1 / max(km, 1e-9):7.0f}  ずれ rms {np.sqrt((d ** 2).mean()):.2f} 最大 {abs(d).max():.2f}（{np.argmax(abs(d)) * 6} m）  終点 {miss:.4f}", flush=True)
    return segs


def scaled(line, a, b, L):
    """本線の a〜b の縦断を、長さ L の線に写す（両端の高さは変わらない）。"""
    f = L / (b - a)
    return [(l * f, g0 / f, g1 / f) for l, g0, g1 in cut_segs(line.gr, a, b)], line.y(a)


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


