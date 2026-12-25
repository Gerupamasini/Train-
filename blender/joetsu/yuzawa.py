"""越後湯沢駅（新幹線）: 高架の上のホーム 2 面、屋根と壁で囲んだ上屋、西口。

局所座標: 原点は下り本線の駅中心（s = 0）、x = 新潟方、y = 左（西）、z = レール面から。
寸法は、西口・東口の写真からカメラの位置を逆算して測った値と、空中写真・地図の輪郭（models/joetsu/REFERENCES.md）。
"""
import numpy as np
from shapely.geometry import Polygon, box

import parts as P
import spec as S
from data import Frame
from lib.civil import Model
from materials import TILE, sign_uv

F = Frame("D", 0.0)
X0, X1 = S.STATION
PANEL = 2.21                                              # [写] 壁のパネルの幅。柱は 2 枚ごと
GRID = 54.03                                              # [写] パネルの継ぎ目の位置（1 枚の端の x）
# 壁の位置（y）: [資] 地図の輪郭。x → y
WEST = ([-256, -26, 23, 184], [19.2, 21.6, 21.9, 19.9])
EAST = ([-256, -30, 10, 93, 184], [-20.6, -25.2, -26.3, -25.0, -21.2])
# ホームの縁（y）[資] 地図の輪郭と線路の位置
P_W = dict(inner=([-253, 183], [6.62, 6.62]), outer=([-252, -237, -32, 28, 183], [12.5, 13.4, 15.0, 15.8, 13.6]))
P_E = dict(inner=([-253, 1, 182], [-11.0, -11.0, -11.0]), outer=([-253, -238, -37, 16, 180, 182], [-16.3, -16.9, -20.3, -19.9, -17.4, -17.1]))
TOP = 1.25                                                # [資] 新幹線ホームの高さ
# 壁の高さの割り付け [写]
Z = dict(cope=12.1, r2=10.6, r1=9.0, red1=8.95, red0=7.85, lv1=6.6, lv0=5.5, w0=.3, lv2=-.7, low=-4.6)
ROWS = (.3, 2.05, 3.7, 5.5)                                # 窓の横桟
SOLID = [(-60.9, -47.6), (40.8, 54.03), (142.45, 155.7), (-162.6, -149.3)]   # [写] 窓のない区間。ほかは窓
STAIRS = [(-66, -54), (-14, -2), (46, 58)]                 # 階段・エスカレーターの開口（推定）
PLAZA = 360.7 - F.z                                        # [資] 西口広場の高さ（標高データ）


def west(x):
    return np.interp(x, *WEST)


def east(x):
    return np.interp(x, *EAST)


def outline():
    x = np.r_[X0, -200, -150, -100, -60, -26, 23, 60, 93, 140, X1]
    return Polygon(np.r_[np.c_[x, west(x)], np.c_[x, east(x)][::-1]])


def outline_world():
    c = np.array(outline().exterior.coords)
    return Polygon(np.stack(F.world(c[:, 0], c[:, 1]), 1))


def grid():
    """パネルの継ぎ目の x。"""
    k0, k1 = np.ceil((X0 - GRID) / PANEL), np.floor((X1 - GRID) / PANEL)
    x = GRID + np.arange(k0, k1 + 1) * PANEL
    return np.r_[X0, x[(x > X0 + .4) & (x < X1 - .4)], X1]


def solid_at(x):
    return any(a - .05 < x < b + .05 for a, b in SOLID) or x < -251 or x > X1 - .3


# ---- 壁 ---------------------------------------------------------------------


def wall(m, side, lod=0):
    """側面の壁。side: +1 西、-1 東"""
    f = west if side > 0 else east
    x = grid()
    y = f(x)
    a, b = np.c_[x[:-1], y[:-1]], np.c_[x[1:], y[1:]]
    if side < 0:
        a, b = b, a

    def band(mat, z0, z1, k=None, out=0.0, inner=None):
        """外を向いた面。out: 外へ出す量"""
        k = np.ones(len(a), bool) if k is None else k
        o = np.array([0, side * out])
        p, q = a[k] + o, b[k] + o
        if len(p):
            m.quads(mat, np.stack([np.c_[q, np.full(len(q), z0)], np.c_[p, np.full(len(p), z0)], np.c_[p, np.full(len(p), z1)], np.c_[q, np.full(len(q), z1)]], 1))
            if inner:                                       # 内側の面
                p, q = p - 2 * o - [0, side * .12], q - 2 * o - [0, side * .12]
                m.quads(inner, np.stack([np.c_[p, np.full(len(p), z0)], np.c_[q, np.full(len(q), z0)], np.c_[q, np.full(len(q), z1)], np.c_[p, np.full(len(p), z1)]], 1))
    mid = (x[:-1] + x[1:]) / 2
    sol = np.array([solid_at(v) for v in mid])
    band("panel", Z["red1"], Z["cope"], inner="louvre")
    band("red", Z["red0"], Z["red1"], out=.004, inner="louvre")
    band("panel", Z["lv1"], Z["red0"], inner="louvre")
    band("louvre", Z["lv0"], Z["lv1"], out=-.05, inner="louvre")
    band("panel", Z["w0"], Z["lv0"], sol, inner="louvre")
    band("glass", Z["w0"], Z["lv0"], ~sol, out=-.06)
    band("louvre", Z["lv2"], Z["w0"], out=-.05, inner="louvre")
    low = np.ones(len(mid), bool) if side < 0 else (mid < -24.5) | (mid > 25.5)
    band("panel", Z["low"], Z["lv2"], low)
    # 笠木
    t = [np.c_[x, y]]
    p, q = np.c_[x[:-1], y[:-1], np.full(len(mid), Z["cope"] + .05)], np.c_[x[1:], y[1:], np.full(len(mid), Z["cope"] + .05)]
    m.beam("alu", p, q, .34, .14, caps=False)
    if lod:
        return
    # 目地（パネルの継ぎ目の細い影）
    o = np.array([0, side * .006, 0])
    for z in (Z["r2"], Z["red1"], Z["red0"], Z["lv1"]):
        m.beam("dark", p * [1, 1, 0] + [0, 0, z] + o, q * [1, 1, 0] + [0, 0, z] + o, .012, .022, caps=False)
    j = np.c_[x[1:-1], y[1:-1], np.zeros(len(x) - 2)]
    m.beam("dark", j + [0, 0, Z["lv1"]] + o, j + [0, 0, Z["cope"]] + o, .012, .022, up=(1, 0, 0), caps=False)
    for z in (-2.0, -3.3):
        m.beam("dark", p[low] * [1, 1, 0] + [0, 0, z] + o, q[low] * [1, 1, 0] + [0, 0, z] + o, .012, .02, caps=False)
    jl = j[(j[:, 0] < -24.5) | (j[:, 0] > 25.5)] if side > 0 else j
    m.beam("dark", jl + [0, 0, Z["low"]] + o, jl + [0, 0, Z["lv2"]] + o, .012, .02, up=(1, 0, 0), caps=False)
    for z in (1.6, 2.9, 4.2):
        m.beam("dark", p[sol] * [1, 1, 0] + [0, 0, z] + o, q[sol] * [1, 1, 0] + [0, 0, z] + o, .012, .02, caps=False)
    # ルーバーの羽根と仕切り
    for z0, z1 in ((Z["lv0"], Z["lv1"]), (Z["lv2"], Z["w0"])):
        for z in np.arange(z0 + .08, z1, .155):
            m.beam("louvre", p * [1, 1, 0] + [0, 0, z], q * [1, 1, 0] + [0, 0, z], .08, .035, caps=False)
        m.beam("panel", j + [0, 0, z0], j + [0, 0, z1], .07, .06, up=(1, 0, 0), caps=False)
    # 窓の枠（アルミ）
    w = ~sol
    e = np.zeros(len(x), bool)
    e[:-1] |= w
    e[1:] |= w
    v = np.c_[x, y, np.zeros(len(x))][e]
    m.beam("alu", v + [0, 0, Z["w0"]], v + [0, 0, Z["lv0"]], .10, .07, up=(1, 0, 0), caps=False)
    for z, h in zip(ROWS, (.09, .07, .07, .15)):
        m.beam("alu", p[w] * [1, 1, 0] + [0, 0, z], q[w] * [1, 1, 0] + [0, 0, z], .10, h, caps=False)
    # 下段の 2 枚に 1 枚は、中央に縦桟の入った引き違い窓
    k = np.where(w)[0][2::6]
    c = np.c_[(x[k] + x[k + 1]) / 2, (y[k] + y[k + 1]) / 2, np.zeros(len(k))]
    m.beam("alu", c + [0, 0, ROWS[0]], c + [0, 0, ROWS[1]], .06, .05, up=(1, 0, 0), caps=False)


# ---- 骨組みと屋根 -------------------------------------------------------------

RIDGE = (1.0, -9.5)                                        # [写] 屋根の中央の一段高い帯（y）
ROOF = dict(eave=10.9, ridge=12.0, top=12.75)


def roof_z(x, y):
    """屋根の上面の高さ。"""
    w, e = west(x), east(x)
    a = ROOF["eave"] + (ROOF["ridge"] - ROOF["eave"]) * np.clip((w - y) / (w - RIDGE[0]), 0, 1)
    b = ROOF["eave"] + (ROOF["ridge"] - ROOF["eave"]) * np.clip((y - e) / (RIDGE[1] - e), 0, 1)
    return np.where(y > RIDGE[0], a, np.where(y < RIDGE[1], b, ROOF["ridge"]))


def roof(m, lod=0):
    x = np.linspace(X0, X1, 23)
    strip = lambda mat, ya, yb, za, zb, up: m.quads(mat, np.stack([np.c_[x[:-1], ya[:-1], za[:-1]], np.c_[x[1:], ya[1:], za[1:]], np.c_[x[1:], yb[1:], zb[1:]], np.c_[x[:-1], yb[:-1], zb[:-1]]], 1)[:, ::(-1 if up else 1)])
    w, e, o = west(x), east(x), np.ones(len(x))
    for ya, yb, za, zb in ((w, o * RIDGE[0], ROOF["eave"], ROOF["ridge"]), (o * RIDGE[0], o * RIDGE[1], ROOF["top"], ROOF["top"]), (o * RIDGE[1], e, ROOF["ridge"], ROOF["eave"])):
        strip("roofwhite", ya, yb, o * za, o * zb, True)
        strip("louvre", ya, yb, o * za - .22, o * zb - .22, False)
    for y, s in ((RIDGE[0], 1), (RIDGE[1], -1)):          # 段差の立ち上がり
        q = np.array([[X0, y, ROOF["ridge"] - .2], [X1, y, ROOF["ridge"] - .2], [X1, y, ROOF["top"] + .08], [X0, y, ROOF["top"] + .08]])
        m.quads("roofwhite", [q[::-s]])
    # 中央に並ぶ換気の口 [写] x = -175〜110、2 列
    for x_ in np.arange(-175, 110, 2.21 if not lod else 1e9):
        for y in (-3.6, -5.2):
            m.box("alu", (x_ - .75, y - .6, ROOF["top"]), (x_ + .75, y + .6, ROOF["top"] + .42), "b")
            m.box("louvre", (x_ - .60, y - .45, ROOF["top"] + .42), (x_ + .60, y + .45, ROOF["top"] + .43), "b x0 x1 y0 y1")
    if lod:
        m.box("alu", (-175, -5.8, ROOF["top"]), (110, -3.0, ROOF["top"] + .42), "b")
    # 妻面の幕板と縁
    for x_, s in ((X0, -1), (X1, 1)):
        w, e = float(west(x_)), float(east(x_))
        p = [(e, 7.0), (w, 7.0), (w, Z["cope"]), (RIDGE[0], ROOF["top"] + .4), (RIDGE[1], ROOF["top"] + .4), (e, Z["cope"])]
        m.prism("panel", p, "yz", x_, x_ - s * .16)
        for u, v in zip(p[2:], p[3:]):
            m.beam("alu", (x_, *u), (x_, *v), .3, .14)
        m.prism("red", [(e - .01, Z["red0"]), (w + .01, Z["red0"]), (w + .01, Z["red1"]), (e - .01, Z["red1"])], "yz", x_ + s * .004, x_ - s * .16, caps=True)


def frames(m, lod=0):
    """鉄骨のラーメン: 壁の柱はパネル 2 枚ごと、内側の柱はその倍。"""
    x = grid()[1:-1]
    k = np.round((x - GRID) / PANEL).astype(int)
    xs = x[k % 2 == 0]
    z = -S.FORM
    for f, s in ((west, 1), (east, -1)):                  # 壁ぎわの柱
        y = f(xs) - s * .38
        m.box("frame", np.c_[xs - .17, y - .2, np.full(len(xs), z)], np.c_[xs + .17, y + .2, roof_z(xs, y) - .3], "b t")
    rows = [(None, -13.35 + 0, None)]
    xi = x[k % 4 == 0]
    w_out, e_out = np.interp(xi, *P_W["outer"]), np.interp(xi, *P_E["outer"])
    inner = [(2.42, .34, z, "frame"), (-6.77, .34, z, "frame"), (w_out - 2.7, .50, TOP, "white"), (e_out + 2.7, .50, TOP, "white")]
    for y, d, z0, mat in inner:
        y = np.broadcast_to(y, xi.shape)
        ztop = roof_z(xi, y) - .55
        keep = np.ones(len(xi), bool)
        if mat == "white":
            keep = np.array([not any(a - 1 < v < b + 1 for a, b in STAIRS) for v in xi])
        m.box(mat, np.c_[xi - d / 2, y - d / 2, np.full(len(xi), z0)][keep], np.c_[xi + d / 2, y + d / 2, ztop][keep], "b t")
        if mat == "white" and not lod:                     # 根巻き
            m.box("frame", np.c_[xi - d / 2 - .05, y - d / 2 - .05, np.full(len(xi), z0)][keep], np.c_[xi + d / 2 + .05, y + d / 2 + .05, np.full(len(xi), z0 + .9)][keep], "b")
        if not lod:                                        # 柱の上の斜めの受け
            for s in (-1, 1):
                A = np.c_[xi, y, ztop - 1.9][keep]
                yb = (y + s * 2.4)[keep]
                m.beam("frame", A, np.c_[xi[keep], yb, roof_z(xi[keep], yb) - .55], .16, .22, caps=False)
    # 大梁（屋根の勾配に沿う）と、つなぎ梁
    for v in xs:
        w, e = float(west(v)) - .3, float(east(v)) + .3
        pts = [(w, ROOF["eave"]), (RIDGE[0], ROOF["ridge"]), (RIDGE[1], ROOF["ridge"]), (e, ROOF["eave"])]
        for p, q in zip(pts, pts[1:]):
            h = .55 if round((v - GRID) / PANEL) % 4 == 0 else .34
            m.beam("frame", (v, p[0], p[1] - .25 - h / 2), (v, q[0], q[1] - .25 - h / 2), .20, h, caps=False)
    if lod:
        return
    ys = [18.4, 14.5, 10.6, 6.5, 2.42, -2.2, -6.77, -10.8, -14.7, -18.6]
    X = np.linspace(X0 + .3, X1 - .3, 23)
    for y in ys:
        zz = roof_z(X, np.full(len(X), y)) - .36
        P = np.c_[X, np.full(len(X), y), zz]
        m.beam("frame", P[:-1], P[1:], .12, .20, caps=False)


# ---- ホーム ------------------------------------------------------------------


def platform(m, P, sgn, lod=0):
    """島式ホーム 1 面。sgn: +1 西（11・12 番線）、-1 東（13・14 番線）"""
    xa, xb = max(P["inner"][0][0], P["outer"][0][0]), min(P["inner"][0][-1], P["outer"][0][-1])
    x = np.unique(np.r_[np.linspace(xa, xb, 34), [v for v in P["outer"][0] if xa < v < xb], [v for q in STAIRS for v in q]])
    yi, yo = np.interp(x, *P["inner"]), np.interp(x, *P["outer"])
    holes = []
    for a, b in STAIRS:
        c = (np.interp((a + b) / 2, *P["inner"]) + np.interp((a + b) / 2, *P["outer"])) / 2
        holes.append((a, b, c - 1.65, c + 1.65))
    cut = lambda g: [g := g.difference(box(a, y0, b, y1)) for a, b, y0, y1 in holes][-1]
    d = lambda o: np.where(True, yi + sgn * o, 0)         # 内側の縁から o
    e = lambda o: yo - sgn * o                             # 外側の縁から o

    def lane(mat, u, v, z=TOP):
        m.solid(Polygon(np.r_[np.c_[x, u], np.c_[x, v][::-1]]), z - .01, z, mat)
    body = Polygon(np.r_[np.c_[x, d(.10)], np.c_[x, e(.10)][::-1]])
    m.solid(cut(body), -S.FORM, TOP - .25, None, "concrete")
    lip = Polygon(np.r_[np.c_[x, d(0)], np.c_[x, e(0)][::-1]])
    m.solid(cut(lip), TOP - .25, TOP, None, "concrete", "concrete2")
    for f in (d, e):
        lane("concrete", f(0), f(.80))
        lane("tactile", f(.80), f(1.10))
    m.solid(cut(Polygon(np.r_[np.c_[x, d(1.10)], np.c_[x, e(1.10)][::-1]])), TOP - .01, TOP, "asphalt")
    if not lod:
        for f in (d, e):
            lane("white", f(.05), f(.13), TOP + .004)
            # 乗車位置の印: 扉ごとに白い線
            for v in np.arange(xa + 14, xb - 10, 12.5):
                yy = [float(np.interp(v, x, f(q))) for q in (1.25, 3.2)]
                for dv in (0, 1.6):
                    m.box("white", (v + dv, min(yy), TOP), (v + dv + .07, max(yy), TOP + .005), "b x0 x1 y0 y1")
    # 階段・エスカレーターの口
    for a, b, y0, y1 in holes:
        depth = PLAZA + .3
        n = 24
        for i in range(n):                                 # 下り口は新潟方の端から
            z = TOP - (TOP - depth) * (i + 1) / n * .75
            u = b - (b - a) * (i + 1) / n
            m.box("pave" if i % 2 else "concrete2", (u, y0, z - .3), (u + (b - a) / n, y1, z), "y0 y1 x1" if not lod else "y0 y1 b x1")
        m.box("dark", (a, y0, depth), (b, y1, depth + .01), "b x0 x1 y0 y1")
        for yy, s in ((y0, 1), (y1, -1)):                  # 穴の内側の壁
            q = np.array([(a, yy, depth), (b, yy, depth), (b, yy, TOP), (a, yy, TOP)], float)
            m.quads("wall", [q[::-s]])
        q = np.array([(a, y0, depth), (a, y1, depth), (a, y1, TOP), (a, y0, TOP)], float)
        m.quads("wall", [q])
        t = .12                                            # 囲い
        for c0, c1 in (((a - t, y0 - t), (b, y0)), ((a - t, y1), (b, y1 + t)), ((a - t, y0), (a, y1))):
            m.box("wall", (*c0, TOP), (*c1, TOP + 1.05), "b")
            m.box("alu", (c0[0] - .02, c0[1] - .02, TOP + 1.05), (c1[0] + .02, c1[1] + .02, TOP + 1.10), "b")
        if not lod:
            _, uv = sign_uv()
            for yy in ((y0 * 2 + y1) / 3, (y0 + 2 * y1) / 3):   # 手すり
                m.tube("alu", (b, yy, TOP + .9), (a + 1, yy, TOP + .9 - (TOP - depth) * .7), .03, 6)
            m.sign("signs", (b + .3, (y0 + y1) / 2, TOP + 3.0), 3.4, .36, (0, 1, 0), uv["exit"])
            m.sign("signs", (b + .24, (y0 + y1) / 2, TOP + 3.0), 3.4, .36, (0, -1, 0), uv["exit"])
            m.box("black", (b + .245, (y0 + y1) / 2 - 1.72, TOP + 2.8), (b + .295, (y0 + y1) / 2 + 1.72, TOP + 3.2))
    if not lod:
        furniture(m, P, sgn, xa, xb)


def furniture(m, P, sgn, xa, xb):
    _, uv = sign_uv()
    mid = lambda x: (np.interp(x, *P["inner"]) + np.interp(x, *P["outer"])) / 2
    out = lambda x: np.interp(x, *P["outer"])
    # 待合室と売店（ガラス張りの箱）
    for x, L, key in ((-120, 9.0, "ykiosk"), (24, 11.0, "ykiosk"), (104, 9.0, "ykiosk")):
        y, w = float(mid(x)), 2.9
        a, b = (x - L / 2, y - w / 2), (x + L / 2, y + w / 2)
        m.box("wall", (*a, TOP), (*b, TOP + .75), "b")
        m.box("wall", (*a, TOP + 2.35), (*b, TOP + 2.95), "b")
        m.box("glass", (a[0] + .04, a[1] + .04, TOP + .75), (b[0] - .04, b[1] - .04, TOP + 2.35), "b t")
        for u in np.linspace(a[0], b[0], int(L / 1.5) + 1):
            for v in (a[1], b[1]):
                m.box("alu", (u - .04, v - .04, TOP), (u + .04, v + .04, TOP + 2.4), "b t")
        for s in (-1, 1):
            m.sign("signs", (x, y + s * (w / 2 + .01), TOP + 2.65), 4.6, .46, (-s, 0, 0), uv[key])
        m.box("lamp", (x - L / 2 + 1, y - .1, TOP + 2.33), (x + L / 2 - 1, y + .1, TOP + 2.35), "t")
        m.box("bench", (x - L / 2 + .6, y - .25, TOP + .4), (x + L / 2 - .6, y + .25, TOP + .46))
    for x in np.arange(xa + 22, xb - 10, 26.0):           # ベンチ
        if any(a - 3 < x < b + 3 for a, b in STAIRS) or min(abs(x + 120), abs(x - 24), abs(x - 104)) < 8:
            continue
        y = float(mid(x))
        for s in (-1, 1):
            m.box("bench", (x - 1.0, y + s * .08, TOP + .40), (x + 1.0, y + s * .50, TOP + .45)).box("bench", (x - 1.0, y + s * .04, TOP + .45), (x + 1.0, y + s * .08, TOP + .85))
        m.box("galv", [(x - .8, y - .4, TOP), (x + .74, y - .4, TOP)], [(x - .74, y + .4, TOP + .4), (x + .8, y + .4, TOP + .4)])
    for x in np.arange(-226, 178, 56.0):                   # つり下げの発車案内と駅名標
        y = float(mid(x))
        for dx, key, w, h, zc in ((0, "led", 5.2, .89, 3.35), (18, "nb_yuzawa", 2.9, .88, 3.2)):
            u = x + dx
            m.box("black", (u - .09, y - w / 2 - .04, TOP + zc - h / 2 - .04), (u + .09, y + w / 2 + .04, TOP + zc + h / 2 + .04))
            for s in (-1, 1):
                m.sign("signs", (u + s * .1, y, TOP + zc), w, h, (0, s, 0), uv[key])
                m.tube("frame", (u, y + s * w * .42, TOP + zc + h / 2), (u, y + s * w * .42, 10.8), .03, 5)
    # 外側の線路に沿った柵（扉の位置をあける）[写]
    for x in np.arange(xa + 6, xb - 8, 6.25):
        for s0, L in ((0, 3.3),):
            u, v = np.array([x + s0, x + s0 + L]), out(np.array([x + s0, x + s0 + L])) - sgn * 1.55
            for z in (1.05, .62, .2):
                m.tube("white", (u[0], v[0], TOP + z), (u[1], v[1], TOP + z), .022, 5)
            k = np.linspace(0, 1, 12)[:, None]
            A = np.array([u[0], v[0], TOP]) + k * [u[1] - u[0], v[1] - v[0], 0]
            m.tube("white", A, A + [0, 0, 1.05], .013, 4)
            m.tube("white", A[[0, -1]], A[[0, -1]] + [0, 0, 1.08], .035, 6)
    # 壁に掛かった広告板と駅名標 [写]
    wall_y = west if sgn > 0 else east
    for i, x in enumerate(np.arange(-236, 176, 17.68)):
        y = float(wall_y(x)) - sgn * .66
        key, w, h = ("nb_yuzawa", 2.9, .88) if i % 4 == 0 else ("ad", 4.4, 1.38)
        m.box("frame", (x - w / 2 - .06, min(y, y + sgn * .1), 3.2 - h / 2 - .06), (x + w / 2 + .06, max(y, y + sgn * .1), 3.2 + h / 2 + .06))
        m.sign("signs", (x, y - sgn * .01, 3.2), w, h, (sgn, 0, 0), uv[key])


def lamps(m, lod=0):
    """蛍光灯の列。"""
    for y, z, step, L in ((8.7, 7.4, 4.42, 2.5), (-13.4, 7.4, 4.42, 2.5), (12.4, 7.4, 4.42, 2.5), (-17.2, 7.4, 4.42, 2.5), (2.42, 8.6, 8.84, 2.5), (-6.77, 8.6, 8.84, 2.5)):
        x = np.arange(X0 + 6, X1 - 5, step)
        m.box("lamp", np.c_[x, np.full(len(x), y - .06), np.full(len(x), z)], np.c_[x + L, np.full(len(x), y + .06), np.full(len(x), z + .06)], "t")
        if not lod:
            m.box("white", np.c_[x, np.full(len(x), y - .11), np.full(len(x), z + .06)], np.c_[x + L, np.full(len(x), y + .11), np.full(len(x), z + .13)])
            for dx in (.3, L - .3):
                p = np.c_[x + dx, np.full(len(x), y), np.full(len(x), z + .13)]
                m.tube("frame", p, np.c_[p[:, :2], roof_z(p[:, 0], p[:, 1]) - .3], .016, 4)


def brackets(m):
    """上屋の中の架線の支え: 線路のわきの柱から出す。"""
    from data import LINES
    x = np.arange(GRID - 4 * 4.42 * 17, X1 - 8, 4 * 8.84)
    for k, col, s in (("D", 2.42, 1), ("U", -6.77, -1), ("W1", 2.42, -1), ("E1", -6.77, 1), ("G1", west, 1), ("G2", east, -1)):
        for v in x[x > X0 + 8]:
            L = LINES[k]
            l = L.project([F.world(v, col(v) if callable(col) else col)])[0][0]
            y = float(F.local([L.at(l)[:2]])[0][1])
            c = (float(col(v)) - s * .6) if callable(col) else col
            d = np.sign(c - y)
            m.tube("insul", (v, c - d * .15, 6.0), (v, c - d * .55, 6.0), .055, 6).tube("insul", (v, c - d * .15, 5.3), (v, c - d * .5, 5.45), .055, 6)
            m.tube("galv", (v, c - d * .55, 6.0), (v, y - d * .1, 5.98), .025, 5).tube("galv", (v, c - d * .5, 5.45), (v, y + d * .2, 5.98), .028, 5)
            m.tube("galv", (v, c - d * .7, 5.55), (v, y, 5.03), .014, 4)


# ---- 西口 --------------------------------------------------------------------


def west_gate(m, lod=0):
    """[写] 西口のひさし（黒い幕板に白い文字）と、その下の出入口。広場は 2 階（コンコース）と同じ高さ。"""
    _, uv = sign_uv()
    xa, xb, yo, zt, zb = -24.5, 25.0, 27.7, -1.8, -3.6
    yw = float(west(0))
    m.box("dark", (xa, yo - .35, zb), (xb, yo, zt), "")
    m.box("dark", (xa, yw, zb), (xa + .35, yo - .35, zt), "y0").box("dark", (xb - .35, yw, zb), (xb, yo - .35, zt), "y0")
    m.box("roofred", (xa + .35, yw, zt - .5), (xb - .35, yo - .35, zt - .35), "")
    m.box("beige", (xa + .35, yw, zb + .02), (xb - .35, yo - .35, zb + .12))
    if not lod:                                            # 幕板の横すじ
        for z in np.arange(zb + .3, zt, .3):
            m.box("black", (xa - .004, yo - .3, z), (xb + .004, yo + .004, z + .02))
    m.sign("signs", (2.6, yo + .02, -2.72), 15.4, 1.1, (-1, 0, 0), uv["west"])
    for x in (9.0, -2.5, -13.8, 20.5):                     # [写] 柱
        m.box("dark", (x - .45, yo - 1.0, PLAZA - .3), (x + .45, yo - .45, zb + .02), "b t")
    # 出入口: 奥まったガラス戸とコンコースの明かり
    fl = PLAZA + .12
    m.box("pave", (xa, 8, fl - .4), (xb, yo + 1.2, fl), "b")
    m.box("wall", (xa, 8.0, fl), (xb, 8.2, zb + .5), "b")
    m.box("panel", (xa - .01, 8, fl - .5), (xa + .15, yw, zb + .6), "b").box("panel", (xb - .15, 8, fl - .5), (xb + .01, yw, zb + .6), "b")
    m.box("black", (xa, 8, zb + .3), (xb, yw, zb + .34))
    y = yw - 1.0
    for a, b in ((-24.3, -16), (-12.5, 8), (12, 24.8)):
        m.box("glass", (a, y, fl), (b, y + .02, fl + 2.6), "b t x0 x1")
        for u in np.linspace(a, b, int((b - a) / 1.7) + 1):
            m.box("dark", (u - .04, y - .04, fl), (u + .04, y + .06, fl + 2.75), "b")
        m.box("dark", (a, y - .05, fl + 2.6), (b, y + .07, fl + 2.75))
    m.box("wall", (xa, y - .05, fl + 2.75), (xb, y + .05, zb + .1))
    m.box("panel", [(-16, y - .1, fl), (8, y - .1, fl)], [(-12.5, y + .1, fl + 2.75), (12, y + .1, fl + 2.75)], "b")
    for x in np.arange(xa + 3, xb - 2, 5.5):
        for yy in (12, 16, yo - 3):
            m.box("lamp", (x, yy, zb + (.0 if yy > yw else .28)), (x + 2.4, yy + .12, zb + (.03 if yy > yw else .31)), "t")
    m.sign("signs", (0, 8.22, fl + 2.7), 7.0, .7, (-1, 0, 0), uv["exit"])
    for x in np.arange(-8, 9, 1.0):                        # 自動改札
        m.box("alu", (x, 11, fl), (x + .28, 12.7, fl + 1.0), "b")
        m.box("green", (x + .02, 11.05, fl + 1.0), (x + .26, 12.65, fl + 1.02), "b")


def lower_walls(m, lod=0):
    """高架下: 駅の中央部だけ壁で囲む（店舗・事務室）。ほかは柱が見える。"""
    for side, f, a, b in ((1, west, -96.0, -24.5), (1, west, 25.0, 72.0), (-1, east, -110.0, 72.0)):
        x = np.linspace(a, b, max(2, int((b - a) / 8.84) + 1))
        y = f(x) - side * .25
        g = F.ground(x, y) - .5
        p, q = np.c_[x[:-1], y[:-1]], np.c_[x[1:], y[1:]]
        z = np.full(len(p), Z["low"])
        A = np.stack([np.c_[q, g[1:]], np.c_[p, g[:-1]], np.c_[p, z], np.c_[q, z]], 1)
        m.quads("wall" if side > 0 else "concrete", A if side > 0 else A[:, ::-1])
        # 2 階・1 階の窓
        for zc, h in ((-5.55, 1.3), (-10.6, 1.5)):
            for i in range(len(p)):
                c = (p[i] + q[i]) / 2
                if zc - h < max(g[i], g[i + 1]) + 1.6:
                    continue
                L = 6.2
                m.box("glassdark", (c[0] - L / 2, c[1] - .05, zc - h / 2), (c[0] + L / 2, c[1] + .05, zc + h / 2), "b t x0 x1")
                if not lod:
                    for u in np.linspace(c[0] - L / 2, c[0] + L / 2, 5):
                        m.box("alu", (u - .035, c[1] - .09, zc - h / 2), (u + .035, c[1] + .09, zc + h / 2), "b t")
                    m.box("alu", [(c[0] - L / 2, c[1] - .1, zc - h / 2 - .06), (c[0] - L / 2, c[1] - .1, zc + h / 2)], [(c[0] + L / 2, c[1] + .1, zc - h / 2), (c[0] + L / 2, c[1] + .1, zc + h / 2 + .06)])
        for x_, s in ((a, -1), (b, 1)):                    # 端の壁
            yy = np.linspace(float(f(x_)), side * 4.0, 6)
            gg = F.ground(np.full(6, x_), yy) - .5
            A = np.stack([np.c_[np.full(5, x_), yy[:-1], gg[:-1]], np.c_[np.full(5, x_), yy[1:], gg[1:]], np.c_[np.full(5, x_), yy[1:], np.full(5, -1.6)], np.c_[np.full(5, x_), yy[:-1], np.full(5, -1.6)]], 1)
            n = np.cross(A[0, 1] - A[0, 0], A[0, 2] - A[0, 0])[0]
            m.quads("concrete", A if n * s > 0 else A[:, ::-1])


def yard(m, lod=0):
    """高架下と、線路との間の空き地の舗装。空中写真では上屋の屋根が斜めに写り込んでいるので、上から舗装で覆う。"""
    P.paving(m, "road", box(X0 - 4, -35.0, X1 + 60, 22.5), F, 4.0 if not lod else 12.0, .12 if not lod else .4)


def build(lod=0):
    m = Model(TILE)
    yard(m, lod)
    for s in (1, -1):
        wall(m, s, lod)
    roof(m, lod)
    frames(m, lod)
    platform(m, P_W, 1, lod)
    platform(m, P_E, -1, lod)
    lamps(m, lod)
    west_gate(m, lod)
    lower_walls(m, lod)
    if not lod:
        brackets(m)
    return m, F.item()
