"""高架橋: 線路の中心線から床版の形を作り、柱を実際の地面まで下ろす。

床版は、同じ高さで並ぶ線路の中心線を左右に広げて合わせた多角形（分岐の広がりも、そのまま形になる）。
柱は 10 m ごとに床版を横切る線の上に並べる。下を別の線路（ガーラ湯沢支線）が通る所では、柱をその外側に出して
横梁でまたぐ 2 層の構造にする。
"""
import numpy as np
from scipy.spatial import cKDTree
from shapely import ops
from shapely.geometry import LineString, Polygon

import spec as S
from data import LINES, Frame, ground
from lib.civil import Model, polygons
from materials import TILE


class Deck:
    def __init__(self, name):
        _, ref, self.cuts, self.tracks = next(q for q in S.DECKS if q[0] == name)
        self.name, self.ref = name, LINES[ref]
        shapes, P, Z = [], [], []
        for k, a, b in self.tracks:
            L = LINES[k]
            a, b = max(a, L.l[0]), min(b, L.l[-1])
            _, p, z, _ = L.pts(a, b, 2.0)
            shapes.append(LineString(p).simplify(.004).buffer(S.DECK["edge"], cap_style="flat", join_style="mitre"))
            P.append(p)
            Z.append(z)
        self.ends = [(LINES[k], max(a, LINES[k].l[0]), min(b, LINES[k].l[-1])) for k, a, b in self.tracks]
        if name == "yz":                                  # 駅の中は、上屋の壁まで床を広げる
            import yuzawa
            shapes.append(yuzawa.outline_world())
        if name == "ur":
            import urasa
            shapes.append(urasa.outline_world())
        u = ops.unary_union(shapes).buffer(.05, join_style="mitre").buffer(-.05, join_style="mitre")
        self.shape = Polygon(max(polygons(u), key=lambda g: g.area).exterior).simplify(.01) if name != "gl" else ops.unary_union([Polygon(g.exterior) for g in polygons(u)]).simplify(.01)
        self.P, self.Z = np.concatenate(P), np.concatenate(Z)
        self.tree = cKDTree(self.P)

    def level(self, xy, dz=0.0):
        """床版の上面の標高（いちばん近い線路に合わせる）+ dz。"""
        _, i = self.tree.query(np.asarray(xy)[:, :2])
        return self.Z[i] - S.FORM + dz

    def strip(self, a, b, half=60.0):
        """基準の線の距離 a〜b の帯。"""
        l = np.linspace(a, b, max(2, int((b - a) / 10) + 1))
        return Polygon(np.r_[self.ref.offset(l, -half), self.ref.offset(l, half)[::-1]])

    def chunks(self):
        return [(f"{self.name}{i:02d}", a, b) for i, (a, b) in enumerate(zip(self.cuts, self.cuts[1:]))]


def _cut_edges(deck, a, b):
    """区切りの線の上にある辺か（ふたをしない辺）。"""
    q = [(deck.ref.at(l)[:2], deck.ref.at(l)[3]) for l in (a, b)]

    def f(p0, p1):
        out = np.zeros(len(p0), bool)
        for (X, Y), th in q:
            t = np.array([np.cos(th), np.sin(th)])
            on = lambda p: np.abs((p - [X, Y]) @ t) < .03
            out |= on(p0) & on(p1)
        return out
    return f


def _crossings(shape, ref, l, half=60.0):
    """線の距離 l の横断線が図形を横切る区間 [(左端, 右端)]（右が正）。"""
    c = LineString([ref.offset(l, -half), ref.offset(l, half)]).intersection(shape)
    out = []
    for g in getattr(c, "geoms", [c]):
        if g.length > 1:
            o = ref.project(np.array(g.coords))[1]
            out.append((min(o), max(o)))
    return sorted(out)


def lower_tracks(deck, l, z):
    """横断線の下を通る別の線路の位置（右への距離, レール面の標高）。"""
    out = []
    X, Y, _, th = deck.ref.at(l)
    for k in ("G1", "G2"):
        if deck.name != "yz":
            break
        L = LINES[k]
        i = np.argmin((L.X - X) ** 2 + (L.Y - Y) ** 2)
        for t in np.linspace(L.l[max(i - 6, 0)], L.l[min(i + 6, len(L.l) - 1)], 121):
            x, y, zz, _ = L.at(t)
            if abs((x - X) * np.cos(th) + (y - Y) * np.sin(th)) < .6 and t > 797:
                out.append(((x - X) * np.sin(th) - (y - Y) * np.cos(th), zz))
                break
    return out


def columns(deck, l):
    """横断線 l の柱の位置（右への距離）のリスト（床版の区間ごと）と、下の線路。"""
    B, res = S.BENT, []
    X, Y, zr, _ = deck.ref.at(l)
    low = lower_tracks(deck, l, zr)
    for o0, o1 in _crossings(deck.shape, deck.ref, l):
        w = o1 - o0
        n = max(2, int(np.ceil((w - 2 * B["inset"]) / B["span"])) + 1)
        c = list(np.linspace(o0 + B["inset"], o1 - B["inset"], n))
        if low:                                            # 下の線路の建築限界（中心から 2.6 m）と床版をよける
            lo, hi = min(o for o, _ in low), max(o for o, _ in low)
            if hi - lo < 8:                                # 2 線とも真下: 門形でまたぐ
                c = [min(c[0], lo - S.DECK["edge"] - .75), max(c[-1], hi + S.DECK["edge"] + .75)]
            else:
                for o, _ in low:
                    c = [q if abs(q - o) > S.DECK["edge"] + .55 else o + np.sign(q - o or 1) * (S.DECK["edge"] + .55) for q in c]
        res.append(sorted(c))
    return res, low


def bents(deck, a, b):
    n = max(1, round((b - a) / S.BENT["pitch"]))
    return a + (np.arange(n) + .5) * (b - a) / n


def deck_mesh(m, deck, a, b, o, lod=0, wall_free=None):
    """床版・高欄・柱を、基準の線の a〜b について作る。o: 原点 (X, Y, Z)。wall_free: 高欄を作らない範囲（多角形）"""
    D, B = S.DECK, S.BENT
    o = np.asarray(o, float)
    cut = _cut_edges(deck, a, b)
    loc = lambda g: g                                     # 多角形は世界座標のまま作り、最後にまとめて動かす
    t = Model(TILE)
    area = deck.shape.intersection(deck.strip(a, b))
    lv = lambda dz: (lambda xy: deck.level(xy, dz))
    dens = lambda g: g.segmentize(5.0)                    # 縦断の折れに沿うように細かくする
    t.solid(dens(area), lv(-D["slab"]), lv(0), "concrete2", "concrete", "concrete2", cut)
    ring = area.difference(deck.shape.buffer(-D["parapet_t"], join_style="mitre"))
    if wall_free is not None:
        ring = ring.difference(wall_free)
    # 線路の続く端（高さの違う床版につながる所）には高欄を作らない
    for L, l0, l1 in deck.ends:
        for e in (l0, l1):
            c = LineString([L.offset(e, -S.DECK["edge"] + .35), L.offset(e, S.DECK["edge"] - .35)]).buffer(.4, cap_style="flat")
            ring = ring.difference(c)
    t.solid(dens(ring), lv(-D["tip"] - .1), lv(D["parapet_h"]), "concrete", "concrete", None, cut)
    if not lod:                                           # 高欄の内側の通路（ケーブルを通す溝のふた）
        inner = deck.shape.buffer(-D["parapet_t"], join_style="mitre")
        walk = area.intersection(inner).difference(deck.shape.buffer(-D["parapet_t"] - D["walk_w"], join_style="mitre"))
        if wall_free is not None:
            walk = walk.difference(wall_free)
        t.solid(dens(walk), lv(0), lv(D["walk"]), "concrete", "concrete", None, cut)
        rail(t, deck, ring, lv(D["parapet_h"]))
    # 柱・横梁・縦梁
    prev = None
    ls = bents(deck, a, b)
    for l in np.r_[ls[0] - (ls[1] - ls[0]) if len(ls) > 1 else ls[0] - 10, ls, ls[-1] + 10]:
        res, low = columns(deck, l)
        cols = [c for q in res for c in q]
        if not cols:                                       # 床版の端の外
            prev = None
            continue
        th = float(deck.ref.at(l)[3])
        X, Y = np.array([deck.ref.offset(l, c) for c in cols]).reshape(-1, 2).T
        ov = np.array([[deck.ref.offset(l, c)[0], deck.ref.offset(l, c)[1]] for c in cols])
        z = deck.level(ov) - D["slab"]
        cur = (cols, ov, z)
        inside = a < l < b
        if inside:
            g = ground(X, Y) - .6
            tall = z - g
            w = np.where(tall > B["tall"], B["col_tall"], B["col"])
            if low and max(p for p, _ in low) - min(p for p, _ in low) < 8:
                w = np.maximum(w, 1.25)
            up = tall > 1.2                                # 坑口のそばなど、地面が床版に届く所には柱がない
            t.obox("concrete", np.c_[X, Y, (z + g) / 2][up], np.c_[w, w, z - g][up], th, "t b")
            if not lod:
                t.obox("concrete2", np.c_[X, Y, g + .45][up], np.c_[w * 0 + 2.4, w * 0 + 2.4, w * 0 + 1.0][up], th, "b")
            for q, (o0, o1) in zip(res, _crossings(deck.shape, deck.ref, l)):
                e0, e1 = min(o0 + .7, q[0] - .5), max(o1 - .7, q[-1] + .5)
                deep = B["cap_h"] + (.5 if low else 0)
                c = deck.ref.offset(l, (e0 + e1) / 2)
                zc = float(deck.level(c[None])[0]) - D["slab"]
                t.obox("concrete", (*c, zc - deep / 2), (B["cap_w"] + (.35 if low else 0), e1 - e0, deep), th, "t")
                # 高い所は、途中に横のつなぎ梁
                k = [i for i, x in enumerate(cols) if q[0] - .01 <= x <= q[-1] + .01]
                h = min(tall[i] for i in k)
                nt = int(h // B["tie"]) if not low else 0
                for j in range(nt):
                    zt = zc - deep - (h - deep) * (j + 1) / (nt + 1)
                    c = deck.ref.offset(l, (q[0] + q[-1]) / 2)
                    t.obox("concrete", (*c, zt), (.7, q[-1] - q[0], .9), th)
        if prev is not None and (inside or a < l_prev < b):
            for i, c in enumerate(cols):                  # 縦梁: 前の列のいちばん近い柱とつなぐ
                j = int(np.argmin([abs(c - p) for p in prev[0]]))
                if abs(c - prev[0][j]) > 4:
                    continue
                p, q = np.r_[prev[1][j], prev[2][j] - B["beam_h"] / 2], np.r_[ov[i], z[i] - B["beam_h"] / 2]
                u0, u1 = np.clip((np.array([a, b]) - l_prev) / (l - l_prev), 0, 1)
                t.beam("concrete", p + (q - p) * u0, p + (q - p) * u1, B["beam_w"], B["beam_h"], caps=False)
        prev, l_prev = cur, l
    m.merge(t, -o)
    return m


def rail(t, deck, ring, top):
    """高欄の上の手すり。"""
    for g in polygons(ring):
        for r in [g.exterior]:
            c = np.array(r.segmentize(5.0).coords)
            inner = Polygon(r).buffer(-S.DECK["parapet_t"] / 2 + .002)
            for h in polygons(inner):
                q = np.array(h.exterior.coords)
                d = np.linalg.norm(np.diff(q, axis=0), axis=1)
                k = d > 1.0
                a, b = q[:-1][k], q[1:][k]
                za, zb = top(a) + .42, top(b) + .42
                # 細い輪の両側に線が出るので、外側（床版の縁に近いほう）だけ残す
                mid = (a + b) / 2
                t.tube("galv", np.c_[a, za], np.c_[b, zb], .024, 4)
                n = np.maximum(1, (d[k] / 2.5).astype(int))
                P = np.concatenate([np.c_[x + (y - x) * np.linspace(0, 1, m + 1)[:-1, None], u + (v - u) * np.linspace(0, 1, m + 1)[:-1]] for x, y, u, v, m in zip(a, b, za, zb, n)]) if len(a) else np.zeros((0, 3))
                if len(P):
                    t.tube("galv", P - [0, 0, .42], P, .02, 4)


def gantries(m, deck, a, b, o, lod=0):
    """門形の架線柱: 高欄の内側に立つ鋼管柱と、線路を横切るトラスの梁、線路ごとのつり下げ金具。"""
    spans = [(max(a, u), min(b, v)) for u, v in S.GANTRY.get(deck.name, []) if min(b, v) - max(a, u) > 5]
    t = Model(TILE)
    for u0, v0 in S.GANTRY.get(deck.name, []):
        n = max(1, round((v0 - u0) / 40))
        for l in u0 + (np.arange(n) + .5) * (v0 - u0) / n:
            if not (a <= l < b):
                continue
            for o0, o1 in _crossings(deck.shape, deck.ref, l):
                p0, p1 = o0 + .55, o1 - .55
                X, Y, zr, th = deck.ref.at(l)
                w = lambda c, z: np.r_[deck.ref.offset(l, c), zr + z]
                for c in (p0, p1):
                    t.tube("galv", w(c, -S.FORM), w(c, 8.2), .17, 6 if lod else 12)
                truss(t, w(p0, 6.9), w(p1, 6.9), .8, lod)
                for k, l0, l1 in deck.tracks:
                    L = LINES[k]
                    d = (L.X - X) ** 2 + (L.Y - Y) ** 2
                    i = int(np.argmin(d))
                    q = L.project([[X, Y]])[0][0] if d[i] < 900 else None
                    if q is None or not (max(l0, L.l[0]) + 1 < q < min(l1, L.l[-1]) - 1):
                        continue
                    c = float(deck.ref.project([L.at(q)[:2]])[1][0])
                    if p0 < c < p1:
                        hanger(t, w, c, 1 if c < (p0 + p1) / 2 else -1, lod)
    m.merge(t, -np.asarray(o, float))
    return spans


def masts(m, deck, a, b, o, lod=0):
    """ガーラ湯沢支線: 本線の外側を下りる間は外側に単独の柱、本線の真下では床版からのつり下げ。"""
    if deck.name != "gl":
        return
    t = Model(TILE)
    for k, s in (("G1", -1), ("G2", 1)):
        L = LINES[k]
        for l in np.arange(815, 1690, 50.0):
            u = deck.ref.project([L.at(l)[:2]])[0][0]
            if not (a <= u < b):
                continue
            z, th = float(L.at(l)[2]), 0
            w = lambda c, h: np.r_[L.offset(l, c), z + h]
            if l < 1210:
                t.tube("galv", w(s * 2.75, -S.FORM), w(s * 2.75, 7.6), .16, 6 if lod else 12)
                t.beam("galv", w(s * 2.75, 6.1), w(s * 1.5, 6.1), .06, .06)
                hanger(t, w, 0.0, s, lod, top=6.1)
            else:
                main = LINES["D"]
                X, Y = L.at(l)[:2]
                zd = float(main.at(main.project([[X, Y]])[0][0])[2]) - S.FORM - S.DECK["slab"]
                hanger(t, w, 0.0, s, lod, top=zd - z)
    m.merge(t, -np.asarray(o, float))


def truss(t, p, q, h, lod=0, mat="galv"):
    p, q = np.asarray(p, float), np.asarray(q, float)
    up = np.array([0, 0, h])
    if lod:
        t.beam(mat, p, q, .1, .1).beam(mat, p + up, q + up, .1, .1)
        return
    side = np.cross((q - p) / np.linalg.norm(q - p), [0, 0, 1.]) * .16
    for s in (-1, 1):
        for z in (0, 1):
            t.beam(mat, p + s * side + z * up, q + s * side + z * up, .075, .075)
    n = max(2, int(np.linalg.norm(q - p) / 1.1))
    k = np.linspace(0, 1, n + 1)[:, None]
    A = p + (q - p) * k
    e = np.arange(n) % 2
    for s in (-1, 1):
        t.beam(mat, A[:-1] + s * side + up * e[:, None], A[1:] + s * side + up * (1 - e)[:, None], .045, .045, caps=False)


def hanger(t, w, c, side, lod=0, top=6.9, mat="galv"):
    """梁から下げた可動ブラケット。side: 支えの側（+1 右）"""
    y = c + side * 1.5
    t.tube(mat, w(y, top), w(y, 5.2), .05, 6)
    t.tube("insul", w(y - side * .05, 6.05), w(y - side * .45, 6.05), .055, 6).tube("insul", w(y - side * .05, 5.35), w(y - side * .4, 5.5), .055, 6)
    t.tube(mat, w(y - side * .45, 6.05), w(c, 6.02), .025, 5).tube(mat, w(y - side * .4, 5.5), w(c + side * .15, 6.0), .028, 5)
    if not lod:
        t.tube(mat, w(y - side * .55, 5.55), w(c, 5.03), .014, 4)


GROUND = {n: (a, b) for n, a, b in S.SHELTERS if n not in {d[0] for d in S.DECKS}}


def build(key, lod=0):
    """床版の 1 区画。(Model, シミュレーターに置く位置)"""
    name = key.rstrip("0123456789")
    if name in GROUND:                                    # 地上のスノーシェルター
        import shelter
        a, b = GROUND[name]
        X, Y, z, _ = LINES["D"].at((a + b) / 2)
        m = Model(TILE)
        shelter.add(m, LINES["D"], a, b, np.array([X, Y, z]), lod)
        return m, dict(x=round(float(X), 3), y=round(float(z), 3), z=round(float(-Y), 3))
    deck = Deck(name)
    _, a, b = next(q for q in deck.chunks() if q[0] == key)
    X, Y, z, _ = deck.ref.at((a + b) / 2)
    o = np.array([X, Y, z])
    m = Model(TILE)
    free = None
    if name == "yz":
        import yuzawa
        free = yuzawa.outline_world().buffer(.6, join_style="mitre")
    if name == "ur":
        import urasa
        free = urasa.outline_world().buffer(.6, join_style="mitre")
    if any(n == name for n, _, _ in S.SHELTERS):
        free = deck.shape.buffer(1)                       # シェルターの壁が高欄を兼ねる
    deck_mesh(m, deck, a, b, o, lod, free)
    gantries(m, deck, a, b, o, lod)
    masts(m, deck, a, b, o, lod)
    if any(n == name for n, _, _ in S.SHELTERS):
        import shelter
        shelter.add(m, deck.ref, a, b, o, lod)
    return m, dict(x=round(float(X), 3), y=round(float(z), 3), z=round(float(-Y), 3))


def keys():
    return [k for d in S.DECKS for k, _, _ in Deck(d[0]).chunks()] + [f"{n}00" for n in GROUND]
