"""座席。横 1 列（通路の両側）を 1 つのメッシュにし、材質も 1 つ（textures.seat_atlas）にまとめる。

  up3   2 階の自由席用 3+3 列（1〜3 号車）: 3 人分が一体の背もたれ、3 枚の座面、通路側だけの六角形のひじ掛け [写真]
        座席幅は窓側・通路側 430 mm、中央 450 mm、列の間隔 980 mm [公]。リクライニングしない。回転するときも、ひじ掛けは台座に残る
  up    2 階の普通席 2+3 列、low 1 階・平屋の普通席: 1 席ずつの背もたれ、灰色のひじ掛け [写真]
  green グリーン席 2+2 列
原点は通路の中心（y = 0）・床の上・座席の回転軸。+X を向く。寸法は推定。
"""
import math

import numpy as np

import textures as T
from mesh import Soup, rrect, unit

UP = np.array([0, 0, 1.0])
TH = np.radians([-90, -48, 0, 48, 90])


def pad(s, c, ax, size, mat, r=.06, e=.03, taper=0.0, n=3):
    """丸い縁のクッション。ax = (厚み, 幅, 高さ) の軸、size = (厚み, 幅, 高さ)、taper = 上端の幅の減り"""
    c, ax = np.asarray(c, float), unit(ax)
    t, w, h = size
    o = rrect(-w / 2, w / 2, -h / 2, h / 2, r, n)
    m = unit(np.roll(o, -1, 0) - np.roll(o, 1, 0))
    m = np.stack([m[:, 1], -m[:, 0]], 1)
    m *= np.sign(np.sum(m * o, 1).mean())
    e = min(e, t / 2)

    def ring(a):
        p = o * (1 - e * (1 - math.cos(a)) / np.array([w / 2, h / 2]))
        p = p * np.stack([1 - taper * np.clip(p[:, 1] / h + .1, 0, 1) ** 2, 1 + 0 * p[:, 1]], 1)
        k = (t / 2 - e) * np.sign(a) + e * math.sin(a)
        nr = np.stack([np.full(len(o), math.sin(a)), m[:, 0] * math.cos(a), m[:, 1] * math.cos(a)], 1)
        far = e * (math.pi / 2 - a) + (t - 2 * e) * (a < 0) + (t / 2 - e) * (a == 0)      # 上面の縁からの道のり
        return c + k * ax[0] + p[:, :1] * ax[1] + p[:, 1:] * ax[2], unit(nr @ ax), T.seat_uv(mat, o * (1 - e / np.array([w / 2, h / 2])) + m * far)
    R = [ring(a) for a in TH]
    i, j = np.arange(len(o)), (np.arange(len(o)) + 1) % len(o)
    for (A, na, ta), (B, nb, tb) in zip(R[:-1], R[1:]):
        s.add(np.stack([A[i], A[j], B[j]], 1), np.stack([na[i], na[j], nb[j]], 1), np.stack([ta[i], ta[j], tb[j]], 1), "seat")
        s.add(np.stack([A[i], B[j], B[i]], 1), np.stack([na[i], nb[j], nb[i]], 1), np.stack([ta[i], tb[j], tb[i]], 1), "seat")
    for (P, _, t), g in ((R[0], -1), (R[-1], 1)):
        s.polygon(P, ax[0] * g, t, "seat")


def block(s, c, half, mat, ax=np.eye(3)):
    """面取りのない箱"""
    c, h = np.asarray(c, float), np.asarray(half, float)
    for i in range(3):
        j, k = (i + 1) % 3, (i + 2) % 3
        for g in (-1, 1):
            o, u, v = c + ax[i] * h[i] * g, ax[j] * h[j], ax[k] * h[k]
            q = np.array([o - u - v, o + u - v, o + u + v, o - u + v])
            s.add(q[[[0, 1, 2], [0, 2, 3]]], ax[i] * g, T.seat_uv(mat, np.zeros((2, 3, 2))), "seat")


def panel(s, y, t, pts, mat, off=(0, 0)):
    """x-z 平面の多角形を y 方向に厚み t だけ伸ばした側板"""
    p = np.asarray(pts, float)
    P = np.stack([p[:, 0], p[:, 0] * 0 + y, p[:, 1]], 1)
    uv = T.seat_uv(mat, p - p.mean(0) + off)
    for g in (-1, 1):
        s.polygon(P + [0, g * t / 2, 0], [0, g, 0], uv, "seat")
    c = P.mean(0)
    for i in range(len(p)):
        j = (i + 1) % len(p)
        n = unit(np.array([p[j, 1] - p[i, 1], 0, -(p[j, 0] - p[i, 0])]))
        n = n * np.sign(n @ (.5 * (P[i] + P[j]) - c))
        s.quads(P[[i, j]] - [0, t / 2, 0], P[[i, j]] + [0, t / 2, 0], n, uv[[i, j]], "seat")


def frame(lean):
    """背もたれの軸と、背もたれの上の点を求める関数 at(前, 横, 上)"""
    k = math.radians(lean)
    fw, up = np.array([math.cos(k), 0, math.sin(k)]), np.array([-math.sin(k), 0, math.cos(k)])
    return np.array([fw, [0, 1.0, 0], up]), lambda f, y, u: np.array([-.17, 0, .40]) + fw * f + up * u + [0, y, 0]


A2 = math.radians(5)
CUSHION = np.array([[-math.sin(A2), 0, math.cos(A2)], [0, 1.0, 0], [math.cos(A2), 0, math.sin(A2)]])
FLAT = np.array([UP, [0, 1.0, 0], [1.0, 0, 0]])
# ---- 3+3 列 -------------------------------------------------------------------------
# 真横から写した写真を、列の間隔 (984 mm) を物差しにして測った値。x は前が正、z は床から
HEX = [(-.215, .570), (.175, .570), (.272, .385), (.232, .180), (-.225, .180), (-.272, .385)]     # ひじ掛けの外形
B_FRONT = [(.055, .385), (.028, .470), (-.022, .570), (-.082, .680), (-.150, .800), (-.198, .880), (-.232, .960), (-.262, 1.030), (-.296, 1.085)]   # 背もたれの前面（枕の所が前へ出る）
B_REAR = [(-.372, 1.112), (-.402, 1.085), (-.392, 1.020), (-.340, .860), (-.262, .620), (-.236, .600)]                                              # 上の角から後ろの下端まで


def outline(pts, step):
    """点を通る折れ線を、角をならして等間隔にする。(点, 法線, 長さ)。前から上を回って後ろへたどり、法線は外向き"""
    p = np.asarray(pts, float)
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    g = np.linspace(0, t[-1], 400)
    q = np.stack([np.interp(g, t, p[:, k]) for k in (0, 1)], 1)
    w = np.hanning(25) / np.hanning(25).sum()
    q = np.stack([np.convolve(np.pad(q[:, k], 12, mode="reflect", reflect_type="odd"), w, "valid") for k in (0, 1)], 1)
    u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    turn = np.r_[0, np.cumsum(np.abs(np.diff(np.unwrap(np.arctan2(*np.gradient(q, axis=0).T[::-1])))))]
    f = u / step + turn / .30                              # 曲がりのきつい所は細かく
    g = np.interp(np.linspace(0, f[-1], int(np.ceil(f[-1])) + 1), f, u)
    q = np.stack([np.interp(g, u, q[:, k]) for k in (0, 1)], 1)
    d = unit(np.gradient(q, axis=0))
    return q, np.stack([d[:, 1], -d[:, 0]], 1), g


def back3(s, ws):
    """3 人分が一体の背もたれ。ws = 座席の幅。縫い目のところが浅くくぼむ"""
    C, N, g = outline(B_FRONT + B_REAR, .075)
    L, e = sum(ws) - .020, .026                               # 背もたれは座面より少し狭い [写真]
    seam = np.cumsum([0, *ws]) - .010
    seam[0], seam[-1] = 0, L
    a = np.radians([0, 25, 50, 70, 90])
    ys = [np.stack([e * (1 - np.sin(a)), e * (1 - np.cos(a))], 1)]                       # (端からの距離, 断面を縮める量)
    k = np.interp(C[:, 1], [.42, .60, 1.02, 1.09], [0, 1, 1, .3]) * (N[:, 0] > .3)       # くぼみは前面だけ
    top = int(np.argmax(C[:, 1]))

    def ring(y, inset):
        d = np.abs(y - seam[1:-1]).min() if len(ws) > 1 else 1
        return np.stack([C[:, 0], C[:, 0] * 0 - y, C[:, 1]], 1) - np.stack([N[:, 0], N[:, 0] * 0, N[:, 1]], 1) * (inset + .016 * k * math.exp(-(d / .030) ** 2))[:, None]
    for i in range(len(ws)):
        y = np.unique(np.round(np.r_[seam[i], seam[i] + [.012, .030, .060], np.linspace(seam[i] + .06, seam[i + 1] - .06, 3), seam[i + 1] - [.060, .030, .012], seam[i + 1]], 5))
        st = [(q, 0.0) for q in y]
        if i == 0:
            st = [(c, b) for c, b in ys[0][::-1]] + [q for q in st if q[0] > e + .004]
        if i == len(ws) - 1:
            st = [q for q in st if q[0] < L - e - .004] + [(L - c, b) for c, b in ys[0]]
        R = np.array([ring(*q) for q in st])
        n = unit(np.cross(np.gradient(R, axis=1), np.gradient(R, axis=0)))
        n *= np.sign(np.sum(n[len(st) // 2] * np.stack([N[:, 0], N[:, 0] * 0, N[:, 1]], 1)))
        if i == 0:
            n[0] = [0, 1, 0]
        if i == len(ws) - 1:
            n[-1] = [0, -1, 0]
        yc = np.array([q[0] for q in st]) - .5 * (seam[i] + seam[i + 1])
        for lo, hi in ((0, top), (top, len(C) - 1)):                                      # 前面と後ろ側で、柄の原点を分ける
            uv = T.seat_uv("seat_up", np.stack(np.meshgrid(yc, g - .5 * (g[lo] + g[hi]), indexing="ij"), -1))
            for m in range(len(st) - 1):
                strip(s, R[m:m + 2, lo:hi + 1], n[m:m + 2, lo:hi + 1], uv[m:m + 2, lo:hi + 1])
        for end, m, sg in ((i == 0, 0, 1.0), (i == len(ws) - 1, -1, -1.0)):               # 側面
            if end:
                q = R[m][:, [0, 2]]
                s.polygon(R[m], [0, sg, 0], T.seat_uv("seat_up", (q - q.mean(0)) * [1, 1]), "seat")
        # 白いカバー: 前へ 20 cm 垂れ、上を回って後ろの角まで
        c = .5 * (seam[i] + seam[i + 1])
        q = np.linspace(g[top] - .235, g[top] + .075, 12)
        P = np.stack([np.interp(q, g, C[:, 0]), np.interp(q, g, C[:, 1])], 1)
        M = unit(np.stack([np.interp(q, g, N[:, 0]), np.interp(q, g, N[:, 1])], 1))
        hw = np.r_[.112, .127, np.full(10, .132)]                                         # 下の角の丸み
        P = P + M * .0045
        A, B = (np.stack([P[:, 0], -c + sg * hw, P[:, 1]], 1) for sg in (1, -1))
        nn = np.stack([M[:, 0], M[:, 0] * 0, M[:, 1]], 1)
        strip(s, np.array([A, B]), np.array([nn, nn]), T.seat_uv("cover_white", np.zeros((2, 12, 2))))
        drop = -nn * .0045
        for E, sg in ((A, 1.0), (B, -1.0)):
            strip(s, np.array([E, E + drop]), np.broadcast_to([0, sg, 0], (2, 12, 3)), T.seat_uv("cover_white", np.zeros((2, 12, 2))))
        for m, v in ((0, [0, 0, -1.0]), (11, [-1.0, 0, 0])):
            E = np.array([A[m], B[m]])
            strip(s, np.array([E, E + drop[m]]), np.broadcast_to(v, (2, 2, 3)), T.seat_uv("cover_white", np.zeros((2, 2, 2))))


def strip(s, P, N, uv):
    """2 列の点 P[2, n] の間を張る（法線と画像の位置は点ごと）"""
    i, j = np.arange(P.shape[1] - 1), np.arange(1, P.shape[1])
    for t in (((0, i), (0, j), (1, j)), ((0, i), (1, j), (1, i))):
        s.add(*(np.stack([V[a, b] for a, b in t], 1) for V in (P, N, uv)), "seat")


def bench(s, n, holder=0):
    """3+3 列の座席。壁側の端が y = 0、-y へ並ぶ。通路側のひじ掛けまでの幅を返す。
    holder = ひじ掛けにカップホルダーを付ける向き（1 = 前、-1 = 後ろ。車端の 2 人掛けの隣の列だけ）"""
    ws = (.430, .450, .430) if n == 3 else (.4475, .4475)             # [公]
    W, GAP, ARM = sum(ws), .010, .052
    back3(s, ws)
    lean = math.atan2(.402 - .262, 1.085 - .620)                      # 背もたれの後ろの面の傾き
    ax = np.array([[-math.cos(lean), 0, -math.sin(lean)], [0, 1.0, 0], [-math.sin(lean), 0, math.cos(lean)]])
    rear = lambda z, y, o: np.array([np.interp(z, [.620, .860, 1.020], [-.262, -.340, -.392]), y, z]) + ax[0] * o
    y0 = 0.0
    for i, w in enumerate(ws):
        y = -(y0 + w / 2)
        r = [.03, .03, .03, .03]                                      # 座面の角 (−y 後ろ, +y 後ろ, +y 前, −y 前)
        if i == 0:
            r[2] = .13                                                # 回転するとき当たらないように、両端の前の角は大きく丸い
        if i == n - 1:
            r[3] = .10
        pad(s, (.110, y, .350), CUSHION, (.150, w - .004, .430), "seat_up", r, .045, n=5)
        pad(s, rear(.832, y, .006), ax, (.020, .356, .225), "table", .022, .007, n=2)
        block(s, rear(.905, y, .0170), (.0012, .120, .006), "arm_black", ax)              # 注意書きの帯
        pad(s, rear(.962, y, .004), ax, (.014, .044, .044), "arm_black", .021, .005, n=3)
        block(s, rear(.665, y, .010), (.005, .165, .060), "net", ax)
        for g in (-1, 1):                                             # テーブルの腕
            block(s, rear(.665, y + g * .172, .014), (.008, .006, .066), "leg", ax)
        y0 += w
    # 後ろの下の金属板、座面の下の梁、脚
    block(s, (-.238, -W / 2, .490), (.022, W / 2 - .012, .105), "table")
    block(s, (-.030, -W / 2, .285), (.170, W / 2 - .060, .035), "leg")
    for y in ((.430, W - .170) if n == 3 else (.250, W - .170)):
        block(s, (-.010, -y, .125), (.160, .030, .125), "leg")
        block(s, (-.010, -y, .008), (.175, .042, .008), "arm_black")
    # 通路側のひじ掛け: 灰色の六角形の枠にモケットを張り、上の 3 辺に黒いパッド
    y = -(W + GAP + ARM / 2)
    H = np.array(HEX)
    panel(s, y, .034, HEX, "arm_grey")
    c = np.array([0, .378])
    panel(s, y, .040, [c + (q - c) * [.895, .925] + [.002, .006] for q in H], "seat_up")
    top3 = H[[5, 0, 1, 2]]
    m = unit(np.diff(top3, axis=0))
    m = np.stack([-m[:, 1], m[:, 0]], 1)
    o = np.array([top3[0] + m[0] * .024, *[top3[i] + (m[i - 1] + m[i]) / (1 + m[i - 1] @ m[i]) * .024 for i in (1, 2)], top3[3] + m[2] * .024])
    for i in range(3):                                                # パッドの断面は角を落とした箱
        A, B, a, b = top3[i], top3[i + 1], o[i], o[i + 1]
        n2 = np.array([m[i][0], 0, m[i][1]])
        P = lambda q, v: np.array([q[0], y + v, q[1]])
        hw, ch = ARM / 2, .010
        a1, b1 = A + (a - A) * .58, B + (b - B) * .58
        z2 = np.zeros((2, 2))
        for sg in (-1, 1):
            for (p, q, v), (p1, q1, v1), nn in (((A, B, hw), (a1, b1, hw), [0, sg, 0]), ((a1, b1, hw), (a, b, hw - ch), unit(n2 + [0, sg, 0]))):
                s.quads([P(p, sg * v), P(q, sg * v)], [P(p1, sg * v1), P(q1, sg * v1)], nn, T.seat_uv("arm_black", z2), "seat")
        s.quads([P(a, -hw + ch), P(b, -hw + ch)], [P(a, hw - ch), P(b, hw - ch)], n2, T.seat_uv("arm_black", z2), "seat")
    for q, r, d in ((top3[0], o[0], -1), (top3[3], o[3], 1)):         # パッドの両端
        s.quads([[q[0], y - ARM / 2, q[1]], [q[0], y + ARM / 2, q[1]]], [[r[0], y - ARM / 2, r[1]], [r[0], y + ARM / 2, r[1]]], [.3 * d, 0, -1], T.seat_uv("arm_black", np.zeros((2, 2))), "seat")
    block(s, (-.010, y, .095), (.170, ARM / 2 - .004, .095), "leg")   # ひじ掛けの台座と、回転させるときに踏む金具
    block(s, (.085, y - ARM / 2 - .004, .085), (.011, .008, .040), "brass")
    if holder:                                                        # 針金のカップホルダー（2 段）
        g = holder
        q = np.array([.268 * g, y, .285])
        block(s, q, (.016, .017, .078), "arm_black")
        for z, l, w in ((.045, .105, .080), (-.050, .090, .066)):
            y1 = y - .028
            P = [(q[0], y1), (q[0] + g * l, y1), (q[0] + g * (l + .012), y1 + .014), (q[0] + g * (l + .012), y1 + w - .014), (q[0] + g * l, y1 + w), (q[0] + g * .010, y1 + w)]
            for a, b in zip(P[:-1], P[1:]):
                a, b = np.array([*a, q[2] + z]), np.array([*b, q[2] + z])
                d = unit(b - a)
                block(s, .5 * (a + b), (np.linalg.norm(b - a) / 2 + .002, .0025, .0025), "wire", np.array([d, np.cross(UP, d), UP]))
    return W + GAP + ARM


def single(s, n, cloth, green=False):
    """1 席ずつの背もたれの座席。壁側の端が y = 0、-y へ並ぶ。幅を返す"""
    ARM = .066 if green else .040
    ws = (.470,) * n if green else (.430, .450, .430)[:n] if n == 3 else (.430,) * n     # 普通席は窓側・通路側 430、中央 450 mm [公]
    side, arm = ("seat_side", "seat_side") if green else ("arm_grey", "arm_grey")
    h, lean = (.80, 13) if green else (.76, 11)
    for i in range(n):
        ax, at = frame(5 if n == 3 and i == 1 else lean)               # 3 人掛けの中央は背もたれが立っている
        W = ws[i]
        y = -(ARM * (i + 1) + sum(ws[:i]) + W / 2)
        pad(s, (.075, y, .385), CUSHION, (.150, W - .006, .50), cloth, .05, .045)
        pad(s, at(0, y, h / 2), ax, (.120, W - .004, h), cloth, .085, .045, .10)
        if green:                                                     # 頭の両脇の張り出し
            for g in (-1, 1):
                pad(s, at(.055, y + g * (W / 2 - .045), h - .20), ax, (.085, .075, .30), cloth, .035, .035, n=2)
        pad(s, at(0, y, h - .135), ax, (.130, .285, .285), "cover_yellow" if green else "cover_white", .012, .050)
        pad(s, at(-.066, y, .40), ax, (.020, W - .06, .24), side if green else "table", .025, .008, n=2)
        block(s, at(-.066, y, .165), (.010, W / 2 - .055, .10), "net", ax)
    for i in range(n + 1):
        y = -(ARM / 2 + i * ARM + sum(ws[:i]))
        end = i in (0, n)
        pad(s, (.055, y, .610), FLAT, (.040, ARM + (.012 if end else 0), .43), arm, .022, .018, n=2)
        if green:
            pad(s, (.02, y, .420), np.array([[0, 1.0, 0], [1, 0, 0], UP]), (ARM - .012, .40, .34), side, .06, .014, n=2)
        elif end:                                                     # 背から脚へ回る灰色の枠
            panel(s, y, .034, [(-.235, .600), (-.165, .600), (-.120, .330), (-.060, .215), (.115, .185), (.115, .145), (-.120, .150), (-.200, .270)], arm)
        else:
            block(s, (-.10, y, .49), (.030, .013, .11), arm)
    L = ARM * (n + 1) + sum(ws)
    block(s, (.03, -L / 2, .275), (.17, L / 2 - .05, .030), "leg")
    for y in ([-.34, -L + .34] if n == 3 else [-.26, -L + .26]):
        block(s, (.03, y, .13), (.055, .045, .13), "leg")
    block(s, (.03, -L / 2, .018), (.20, .16, .014), "seat_side")
    return L


KINDS = {"up3": lambda s, n: bench(s, n), "up3F": lambda s, n: bench(s, n, 1 if n == 3 else 0), "up3R": lambda s, n: bench(s, n, -1 if n == 3 else 0),
         "up": lambda s, n: single(s, n, "seat_up"), "low": lambda s, n: single(s, n, "seat_ord"),
         "green": lambda s, n: single(s, n, "seat_green", True)}


def width(n):
    """普通席 2+3 列の n 人掛けの幅（ひじ掛けの外側まで）"""
    return .040 * (n + 1) + .430 * n + (.020 if n == 3 else 0)


def row(kind, nl, nr, yw):
    """通路の左に nl 席、右に nr 席の 1 列。yw = 壁までの半幅。(soup, 通路の幅)"""
    out, w = Soup(), []
    for n, g in ((nl, 1), (nr, -1)):
        s = Soup()
        if not n:                                          # 片側だけの列
            w.append(0.0)
            continue
        w.append(KINDS[kind](s, n))
        s = s.moved([0, yw, 0])                            # 壁側の端を左の壁に当てる
        out.merge(s if g > 0 else s.mirrored())
    return out, 2 * yw - w[0] - w[1]
