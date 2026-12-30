"""駅ごとの配線。横の位置は下り線から右（東）へ m、駅の中の距離は CENTER からの m。

越後湯沢〜浦佐以外の駅の副本線の位置は、OpenStreetMap の線路と空中写真（ホーム上家の輪郭）を、下り線に沿って展開した図から読んだ値。
"""
import numpy as np

import align
import geo
import osm
import trace
from line import F, Line, R, chain, cut_segs, fit_line, grades, profile, profile_xy, scaled
from builder import CENTER, RAIL, S0, S1, SPACING, ground, lateral, table

NEAR = dict(pitch=14, lam=6e3)
own = lambda l: [(0, l.L, "deck", 1)]              # 高架橋も専用モデル（越後湯沢・浦佐）
deck = lambda l: [(0, l.L, "viaduct", 1)]
earth = lambda l: [(0, l.L, "earth", 1)]


def _path(xy, end, name):
    """点列 xy の先を、name の本線をたどって end まで延ばす。"""
    q = trace.polyline(trace.path(tuple(xy[-1]), end, name=name))[0]
    i = int(np.argmin(np.hypot(*(q - xy[-1]).T)))
    return np.r_[xy, q[i + 1:]]


def omiya(B):
    """大宮: 島式ホーム 3 面 6 線。西から 上越下り（D）・東北下り（KD）・中線 2 本（LD, M4）・東北上り（KU）・上越上り（Us）。"""
    c, D, U = CENTER["大宮"], B.D, B.U
    pt = lambda s, d: B.pt(c + s, d)
    J = -139000.0
    ch = lambda ways, a: chain(ways, np.array(a, float), RAIL)
    # 上り線（南の端 → 大宮 → JOIN）
    a0 = pt(S0 - c, 4.4)
    p = _path(ch([144526155, 1484423256, 358689553, 358689549, 178123587], a0), B.pt(J + 600, 5), "上越新幹線")
    p = B.remap(p[np.argmin(np.hypot(*(p - a0).T)):])
    e = U.at(0)
    i = int(np.argmin(np.hypot(*(p - [e["x"], e["z"]]).T)))
    p = np.r_[p[:i - 10], [[e["x"], e["z"]]]]
    st = (*p[0], D.at(0)["th"])
    seg = fit_line(p, st, (e["x"], e["z"], e["th"]), 45, 6e4, "大宮 上り線", iters=16)
    gr = _follow(B, st, seg, B.PV, e["y"])
    Us = B.add("Us", Line(st, seg, *gr, kind="slab", speed=240, zones=None), b=(U, "a", -1))
    # 東北新幹線の下り・上り。分かれたあとは 2 km ほどで終わる
    N = [(-146300, table(B.PV, -146300)), (-144800, 18.6), (-143000, 18.2), (-141500, 19.0)]
    PV = [q for q in B.PV if q[0] < -146400] + N
    kd = B.remap(ch([178123598, 672492345, 898407478, 360140938, 360140952, 358689560, 358689568], pt(-601, 0)))
    KD = B.add("KD", B.branch(kd, D, pt(-601, 0), "大宮 17番線・東北下り", B.beside(PV), pitch=30, lam=3e4, speed=240, rv=15000), a=(D, "大宮 17番線・東北下りa", 1))
    ku = B.remap(ch([360140942, 672492346, 898407477, 328353336, 360140951, 358689558, 178123601], pt(-640, 9.6)))
    KU = B.add("KU", B.branch(ku, Us, pt(-640, 9.6), "大宮 14番線・東北上り", B.beside(PV), pitch=30, lam=3e4, speed=240, rv=15000), a=(Us, "大宮 14番線・東北上りa", 1))
    LD = B.add("LD", B.branch(B.remap(ch([358689563, 360140937, 672492344], pt(-716, 7.2))), Us, pt(-716, 7.2), "大宮 16番線", None, end=pt(363, 8.3), base_end=KD, **NEAR),
               a=(Us, "大宮 16番線a", 1), b=(KD, "大宮 16番線b", -1), structure=deck)
    B.add("LX", B.cross(KD, pt(-522, 2.9), LD, pt(-446, 9.7), "大宮 17番線と引上線"), a=(KD, "大宮 17番線と引上線a", 1), b=(LD, "大宮 17番線と引上線b", -1), structure=deck)
    B.add("M4", B.branch(B.remap(ch([358689562, 672492342], pt(-496, 15.3))), KU, pt(-496, 15.3), "大宮 15番線", None, end=pt(375, 19.6), base_end=KU, **NEAR),
          a=(KU, "大宮 15番線a", 1), b=(KU, "大宮 15番線b", -1), structure=deck)
    for k, (P, a, Q, b) in dict(o1=(D, 444, KD, 514), o2=(KD, 446, D, 514), o3=(KU, 445, Us, 514), o4=(Us, 445, KU, 514),
                                o5=(D, 640, KD, 761), o6=(KD, 640, D, 761), o7=(KU, 659, Us, 780), o8=(Us, 659, KU, 780)).items():
        off = {id(D): 0, id(KD): 4.5, id(KU): 9.5, id(Us): 14.0}
        n = f"大宮 渡り線 {k}"
        B.add(k, B.cross(P, pt(a, off[id(P)] + (2 if a < 500 and P in (KU, Us) else 0)), Q, pt(b, off[id(Q)]), n), a=(P, n + "a", 1), b=(Q, n + "b", -1), structure=deck)


def _follow(B, st, seg, PV, y1):
    """線 (st, seg) の縦断を、下り線の真横の高さに合わせる。終点の高さは y1 にそろえる。"""
    L = sum(s[0] for s in seg)
    q = B.beside([(s, y) for s, y in PV if S0 < s < -139000.0 - 50])(st, seg)
    q = [(0.0, PV[0][1])] + [(a, y) for a, y in q if 5 < a < L - 5] + [(L, y1)]
    return grades(q, 0, L)


def plain(B):
    """副本線だけの駅。(名前, 線, 分かれる所, 戻る所, もとの位置, ホームの位置)"""
    T = [("熊谷", "K1", "D", -306, 384, 0, -5.0), ("熊谷", "K2", "U", -306, 438, SPACING, 8.8), ("熊谷", "K3", "K2", -272, 372, 8.8, 22.0),
         ("本庄早稲田", "H1", "D", -332, 334, 0, -5.7), ("本庄早稲田", "H2", "U", -340, 340, SPACING, 9.9),
         ("高崎", "A1", "D", -350, 622, 0, -4.4), ("高崎", "A0", "A1", -280, 474, -4.4, -17.9),
         ("上毛高原", "J1", "D", -405, 352, 0, -4.9), ("上毛高原", "J2", "U", -372, 340, SPACING, 9.3),
         ("長岡", "N1", "D", -416, 370, 0, -5.6), ("長岡", "N2", "U", -416, 358, SPACING, 9.9),
         ("燕三条", "T1", "D", -475, 300, 0, -5.9), ("燕三条", "T2", "U", -480, 356, SPACING, 9.9), ("燕三条", "T3", "T2", -440, 262, 9.9, 20.4)]
    steep = dict(K3=(.095, 420), A0=(.095, 420), T3=(.085, 500), J1=(.045, 1200), T1=(.045, 1200))
    for st, k, base, a, b, d0, d1 in T:
        c, P, n = CENTER[st], B.lines[base], f"{st} {k}"
        phi, R0 = steep.get(k, (.06, 850))
        B.add(k, B.siding(P, c + a, c + b, d0, d1, n, phi, R0, speed=60 if k in steep and phi > .06 else 80), **B.ab(P, n), structure=earth if st in ("本庄早稲田",) else deck)
    x = lambda k, st, P, a, Q, b, da, db: B.add(k, B.cross(P, B.pt(CENTER[st] + a, da), Q, B.pt(CENTER[st] + b, db), f"{st} {k}"), a=(P, f"{st} {k}a", 1), b=(Q, f"{st} {k}b", -1), structure=deck)
    x("kx", "熊谷", B.U, 545, B.D, 626, SPACING, 0)
    x("nx", "長岡", B.D, 464, B.U, 570, 0, SPACING)
    B.lines["J1"].opt["structure"] = _jomo(B.lines["J1"], B)
    B.lines["J2"].opt["structure"] = _jomo(B.lines["J2"], B)
    # 上毛高原の保守基地 [OSM]
    c = CENTER["上毛高原"]
    y = table(B.PV, c - 500)
    Y1 = B.add("Y1", B.spur(B.offsets([(c - 292, -4.9), (c - 340, -6.0), (c - 400, -7.9), (c - 480, -8.4), (c - 806, -8.2)]), B.lines["J1"], B.pt(c - 292, -4.9), "上毛高原 保守基地 1", [(60, y), (900, y)], pitch=16, lam=6e3, kind="standard", speed=25),
               a=(B.lines["J1"], "上毛高原 保守基地 1a", -1), structure=earth)
    B.add("Y2", _tail(B, Y1, B.offsets([(c - 380, -7.3), (c - 420, -9.9), (c - 460, -12.2), (c - 500, -12.6), (c - 800, -12.8)]), "上毛高原 保守基地 2", y),
          a=(Y1, "上毛高原 保守基地 2a", 1), structure=earth)


def _tail(B, base, xy, name, y, **k):
    """うしろ向きの線 base の途中から、同じ向きに分かれて行き止まりになる線。"""
    return B.branch(xy, base, tuple(xy[0]), name, [(1, y), (5000, y)], **{**dict(pitch=16, lam=6e3, soft=30, kind="standard", speed=25), **k})


def _jomo(l, B):
    """上毛高原の副本線: 駅は高架、南の端は地平。"""
    a = float(l.near(*B.pt(-32412, -4))[0])
    return [(0, a, "earth", 1), (a, l.L, "viaduct", 1)]


def takasaki(B):
    """高崎: 島式ホーム 2 面 4 線と通過線。北へ 3.4 km は、北陸新幹線の上り線が並んで走る。"""
    c, D, U = CENTER["高崎"], B.D, B.U
    pt = lambda s, d: B.pt(c + s, d)
    # 北陸新幹線 上り: 高崎 13番線から、上越新幹線を上でまたいで西へ
    s = np.arange(c - 350, c + 940, 4.0)
    o = SPACING + lateral(s - (c - 350), 8.8 - SPACING, .06, 850)[0] + np.interp(s - c, [560, 930], [0, 1.1])
    tail = chain([170648724, 170648716, 170648728], np.array(pt(964, 10.1)), RAIL)
    tail = tail[tail[:, 0] > 15300]
    xy = np.r_[B.offsets((s, o)), B.remap(tail)[3:]]
    up = [(q, table(B.PV, q)) for q in (-74260, -71900)] + [(-70900, table(B.PV, -71900) + 11.5), (-70250, table(B.PV, -70250) + 8.6), (-69700, table(B.PV, -69700) + 9.0), (-68700, 131.0)]
    B1 = B.add("B1", B.branch(xy, U, pt(-350, SPACING), "高崎 13番線・北陸上り", B.beside(up), pitch=20, lam=8e3, speed=240, rv=8000), a=(U, "高崎 13番線・北陸上りa", 1))
    B1.opt["zones"] = [(0, 1000, 80)]
    n = "高崎 14番線"
    B.add("B0", B.siding(B1, c - 283, c + 474, 8.8, 22.0, n, .095, 420, speed=60), **B.ab(B1, n), structure=deck)
    # 北陸新幹線 下り: 38番分岐器（長さ 134.8 m、分岐側 160 km/h）[資]
    hd = chain([1365857801, 160707914], np.array([17578.0, 64841.0]), RAIL)
    hd = B.remap(hd[hd[:, 0] > 15300])
    B.add("HD", _hokuriku(B, hd), a=(D, "北陸下りa", 1))
    x = lambda k, P, a, da, Q, b, db: B.add(k, B.cross(P, pt(a, da), Q, pt(b, db), f"高崎 {k}"), a=(P, f"高崎 {k}a", 1), b=(Q, f"高崎 {k}b", -1), structure=deck)
    x("t1", U, -508, SPACING, D, -433, 0)
    x("t2", B1, 530, 8.8, U, 622, SPACING)
    x("t3", D, 723, 0, U, 823, SPACING)
    x("t4", U, 861, SPACING, B1, 964, 10.0)
    # 留置線
    y = table(B.PV, c)
    G1 = B.add("V1", B.spur(B.offsets([(c - 214, 14.9), (c - 250, 14.6), (c - 300, 14.6), (c - 450, 14.0), (c - 701, 12.8)]), B.lines["B0"], pt(-214, 14.9), "高崎 留置線 1", [(10, y), (900, y)], **NEAR), a=(B.lines["B0"], "高崎 留置線 1a", -1), structure=deck)
    G2 = B.add("V2", _tail(B, G1, B.offsets([(c - 288, 14.6), (c - 320, 16.8), (c - 350, 18.7), (c - 400, 19.0), (c - 550, 17.9), (c - 701, 17.2)]), "高崎 留置線 2", y, kind="slab"), a=(G1, "高崎 留置線 2a", 1), structure=deck)
    B.add("V3", _tail(B, G2, B.offsets([(c - 358, 18.8), (c - 385, 21.6), (c - 415, 23.8), (c - 450, 23.9), (c - 701, 23.5)]), "高崎 留置線 3", y, kind="slab"), a=(G2, "高崎 留置線 3a", 1), structure=deck)


def _hokuriku(B, hd):
    D, name = B.D, "北陸下り"
    sa = D.mark(-70640 - S0, name + "a")
    q = D.at(sa)
    p = (q["x"], q["z"], q["th"])
    # 分かれる所から、OSM の線がはっきり離れる所までを、なめらかにつなぐ
    s = np.arange(-70640, -70130, 8.0)
    o = -np.interp(s, [-70640, -70600, -70500, -70300, -70100], [0, .15, 1.6, 6.8, 14.5])
    a = B.offsets((s, o))
    i = int(np.argmin(np.hypot(*(hd - a[-1]).T)))
    r = hd if hd[0, 1] > hd[-1, 1] else hd[::-1]
    i = int(np.argmin(np.hypot(*(r - a[-1]).T)))
    xy = np.r_[a, r[i + 4:]]
    seg = fit_line(xy, p, (*xy[-1], None), 25, 1e4, name)
    L = sum(v[0] for v in seg)
    g = grades([(0, q["y"]), (400, q["y"] + 1.8), (1300, 122.0), (max(L, 1301), 122.0 + (L - 1300) * .004)], 0, L, 8000)
    return Line(p, seg, *g, kind="slab", turnout=lambda a, b: False, speed=160)


def niigata(B):
    """新潟: 島式ホーム 2 面 4 線。その先は、車両基地（新潟新幹線車両センター）への高架の線。"""
    c, D, U = CENTER["新潟"], B.D, B.U
    pt = lambda s, d: B.pt(c + s, d)
    x = lambda k, P, a, da, Q, b, db: B.add(k, B.cross(P, pt(a, da), Q, pt(b, db), f"新潟 {k}"), a=(P, f"新潟 {k}a", 1), b=(Q, f"新潟 {k}b", -1), structure=deck)
    x("g1", D, -818, 0, U, -734, SPACING)
    x("g2", U, -818, SPACING, D, -734, 0)
    y = table(B.PV, S1)
    for k, L, ways in (("Dy", D, [321341254, 321341255]), ("Uy", U, [926211650, 328143723])):
        e = L.at(L.L)
        q = chain(ways, np.array([e["x"], e["z"]]), RAIL)
        q = q[np.hypot(q[:, 0] - e["x"], q[:, 1] - e["z"]) > 60]
        q = np.r_[[[e["x"] + np.cos(e["th"]) * t, e["z"] + np.sin(e["th"]) * t] for t in np.arange(0, 30, 6)], q]
        seg = fit_line(q, (e["x"], e["z"], e["th"]), (*q[-1], None), 40, 1e4, f"新潟 車両基地への線 {k}")
        n = sum(s[0] for s in seg)
        B.add(k, Line((e["x"], e["z"], e["th"]), seg, *grades([(0, y), (n, y)], 0, n), kind="slab", speed=70, pair=1 if k == "Dy" else -1), a=(L, "b", 1))
    for k, L, d0, d1, Y, ways in (("I1", D, 0, -11.1, "Dy", [328143714]), ("I4", U, SPACING, 17.1, "Uy", [328143716])):
        s = np.arange(c - 322, c + 236, 4.0)
        o = d0 + lateral(s - (c - 322), d1 - d0, .095, 420)[0]
        t = c + 200
        o = np.where(s > t, o - np.sign(d1) * .0005 * (s - t) ** 2, o)
        V = B.lines[Y]
        f = V.at(150)
        xy = B.offsets((s, o))
        a, b = xy[-1], np.array([f["x"], f["z"]])
        xy = np.r_[xy, a + (b - a) * np.linspace(0, 1, 12)[2:, None]]
        n = f"新潟 {k}"
        B.add(k, B.branch(xy, L, pt(-322, d0), n, None, end=(f["x"], f["z"]), base_end=V, pitch=16, lam=6e3, soft=40, speed=60), a=(L, n + "a", 1), b=(V, n + "b", -1), structure=deck)


def yuzawa(B):
    """越後湯沢・ガーラ湯沢。ホームの縁（OSM のホームの輪郭）から 1.76 m 外が軌道中心。"""
    D, U, pt = B.D, B.U, B.pt
    ws = lambda s: s - S0
    W1 = B.add("W1", B.loop(B.spine([(-425, 0), (-405, -.35), (-370, -2.4), (-335, -4.4), (-300, -4.84), (0, -4.84), (190, -4.64), (290, -4.84), (330, -4.5), (370, -2.6), (408, -.4), (430, 0)]), D, ws(-425), ws(430), "12番線", **NEAR), **B.ab(D, "12番線"), structure=own)
    E1 = B.add("E1", B.loop(B.spine([(-425, 4.3), (-405, 4.65), (-370, 6.7), (-335, 8.7), (-300, 9.24), (0, 9.16), (190, 9.24), (290, 9.24), (330, 8.8), (370, 6.9), (408, 4.7), (430, 4.3)]), U, B.us(-425), B.us(430), "13番線", **NEAR), **B.ab(U, "13番線"), structure=own)
    GALA = [(797, 367.6), (1552, 352.5), (2045, 350.38), (3000, 350.38)]
    g1 = B.spine([(-356, -3.4), (-335, -5.6), (-310, -8.7), (-280, -12.0), (-250, -14.2), (-140, -16.2), (-32, -17.0), (28, -17.56), (110, -16.4), (183, -15.36), (230, -13.2), (270, -11.4), (330, -10.6)], chain([401799150, 396229666, 396229668]))
    g2 = B.spine([(-356, 7.6), (-335, 9.9), (-310, 12.9), (-280, 16.2), (-250, 18.1), (-140, 20.4), (-37, 22.06), (16, 21.7), (100, 20.4), (182, 18.86), (230, 17.0), (270, 16.0), (320, 15.8)], chain([24399141, 566898622, 566898619], np.array((-136, -201))))
    n1, n2 = "11番線・ガーラ湯沢 西線", "14番線・ガーラ湯沢 東線"
    G1 = B.add("G1", B.branch(g1, W1, pt(-356, -3.4), n1, GALA, **NEAR), a=(W1, n1 + "a", 1), turnout=lambda a, b: b < 800)
    G2 = B.add("G2", B.branch(g2, E1, pt(-356, 7.6), n2, GALA, **NEAR), a=(E1, n2 + "a", 1), turnout=lambda a, b: b < 800)
    # 両渡り線（シーサスクロッシング）
    for k, P, a, Q, b, n in (("x1", G1, pt(236, -13), W1, pt(372, -2.5), "渡り 11→本線"), ("x2", W1, pt(236, -4.8), G1, pt(372, -10.2), "渡り 12→ガーラ"), ("x3", G2, pt(236, 16.8), E1, pt(372, 6.8), "渡り 14→本線"),
                             ("x4", E1, pt(236, 9.2), G2, pt(372, 17), "渡り 13→ガーラ"), ("x5", G1, (-790, -1249), G2, (-816, -1319), "第二湯元トンネル内の渡り 1"), ("x6", G2, (-795, -1247), G1, (-812, -1320), "第二湯元トンネル内の渡り 2")):
        B.add(k, B.cross(P, a, Q, b, n), a=(P, n + "a", 1), b=(Q, n + "b", -1), structure=own if k < "x5" else lambda l: [(0, l.L, "box")])
    for l, z0, z1 in ((G1, -1206, -1322), (G2, -1207, -1322)):
        a, b = (float(l.S[np.argmin(abs(l.Z - z) + 1e6 * (l.S < 1000))]) for z in (z0, z1))
        l.opt["structure"] = [(0, 1700, "deck", 1), (1700, a, "deck"), (a, b, "box"), (b, l.L, "earth")]
        print(f"   第二湯元トンネル {a:.0f}–{b:.0f}  RL {l.y(a):.2f} → {l.y(b):.2f}")
    # 保守基地線（ガーラ湯沢）
    yard = dict(kind="standard", speed=25, pitch=16, lam=6e3)
    m1 = B.add("m1", B.branch([566898609], G2, (-813, -1323), "保守基地 1", [(3000, 350.38)], **yard), a=(G2, "保守基地 1a", 1), structure=lambda l: [(0, l.L, "earth")])
    B.add("m2", B.branch([566898616], m1, (-825, -1419), "保守基地 2", [(3000, 350.38)], **yard), a=(m1, "保守基地 2a", 1), structure=lambda l: [(0, l.L, "earth")])
    B.add("m3", B.branch([566898613], m1, (-829, -1453), "保守基地 3", [(3000, 350.38)], **yard), a=(m1, "保守基地 3a", 1), structure=lambda l: [(0, l.L, "earth")])


def urasa(B):
    """浦佐: 相対式ホーム 2 面、通過線 2 本。"""
    D, U = B.D, B.U
    Wu = B.add("Wu", B.loop(B.spine([(29330, 0), (29352, -.4), (29390, -2.8), (29425, -5.0), (29460, -5.6), (29940, -5.6), (29975, -4.9), (30010, -2.7), (30048, -.4), (30070, 0)]), D, 29330 - S0, 30070 - S0, "浦佐 11番線", **NEAR), **B.ab(D, "浦佐 11番線"), structure=own)
    B.add("Eu", B.loop(B.spine([(29330, 4.3), (29352, 4.7), (29390, 7.1), (29425, 9.3), (29460, 9.9), (29940, 9.9), (29975, 9.2), (30010, 7.0), (30048, 4.7), (30070, 4.3)]), U, B.us(29330), B.us(30070), "浦佐 12番線", **NEAR), **B.ab(U, "浦佐 12番線"), structure=own)
    yd = ground(9880, -24454) + F
    Sp = B.add("Sp", B.spur([401841272, 401841236, 401841226], Wu, (9949, -25431), "浦佐 保守基地線", [(300, 130.3), (985, yd), (3000, yd)]), a=(Wu, "浦佐 保守基地線a", -1))
    sp = next(s for s in np.arange(300, Sp.L, 5) if (lambda q: q["y"] - ground(q["x"], q["z"]))(Sp.at(s)) < 2.2)
    Sp.opt["structure"] = [(0, 250, "deck", 1), (250, sp, "deck"), (sp, Sp.L, "earth")]
    yard = dict(kind="standard", speed=25, pitch=18, lam=6e3)
    B.add("s1", B.branch([401841271], Sp, (9858, -24263), "浦佐 保守基地 2", [(3000, yd)], **yard), a=(Sp, "浦佐 保守基地 2a", 1), structure=lambda l: [(0, l.L, "earth")])
    B.add("s2", B.branch([401841274], Sp, (9861, -24305), "浦佐 保守基地 3", [(3000, yd)], **yard), a=(Sp, "浦佐 保守基地 3a", 1), structure=lambda l: [(0, l.L, "earth")])


NARROW = dict(kind="narrow", speed=100)


def surface(start_way, rev, z_end, name, **k):
    """在来線: OSM の本線をたどり、標高データの路盤の高さに縦断を合わせる。橋の way の上は標高を使わない。"""
    ids, xy, br = osm.follow(R, start_way, rev, z_end)
    P, t = align.resample(xy, 12)
    th = np.arctan2(*(P[3] - P[0])[::-1])
    seg = fit_line(P, (P[0, 0], P[0, 1], th), (P[-1, 0], P[-1, 1], None), 30, 2.0e4, name)
    W = align.walk((P[0, 0], P[0, 1], th), seg, 5)
    S = np.arange(0, W[0][-1], 4.0)
    x, z, tt = (np.interp(S, W[0], v) for v in W[1:])
    h = np.median([geo.elevation(x - np.sin(tt) * o, z + np.cos(tt) * o) for o in (-1.2, -.4, .4, 1.2)], axis=0) + .607
    st, w = [], np.ones(len(S))
    for a, b in br:                                  # 橋の両端の座標 → 距離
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


def joetsu(B):
    """上越線（在来線）越後湯沢〜浦佐と、越後湯沢の副本線。"""
    Dn = B.add("Dn", surface(401799187, False, -27300, "上越線 下り", pair=0))
    Un = B.add("Un", surface(401799183, True, -27300, "上越線 上り", pair=0))

    def side(key, ways, base, a, b, name, rev=False):
        """副本線。両端を本線につなぐ（b が None なら行き止まり）。高さは本線に合わせる。"""
        sa = base.mark(base.near(*a)[0], name + "a")
        xy = chain(ways, np.array(a))
        e = (*xy[-1], None)
        if b:
            sb = base.mark(base.near(*b)[0], name + "b")
            e = B.pose(base, sb)
        p = B.pose(base, sa)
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
        l = Line(p, seg, gr, y, **{**NARROW, "turnout": True, "speed": 45, "structure": [(0, L, "earth")]})
        B.add(key, l, a=(base, name + "a", -1 if rev else 1), b=(base, name + "b", -1) if b else None)

    side("n2", [401799209, 24399193, 401799203, 974008724], Dn, (219, 155), (-72, -132), "上越線 2番線")
    side("n3", [974008727, 401799218, 401799207, 401799201, 401799222], Un, (219, 143), (-117, -203), "上越線 3番線")
    side("n0", [401799217], Dn, (-36, -90), None, "ほくほく線 0番線", rev=True)
