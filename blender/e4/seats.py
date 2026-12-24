"""座席。横 1 列（通路の両側）を 1 つのメッシュにし、材質も 1 つ（textures.seat_atlas）にまとめる。

  up3   2 階の自由席用 3+3 列: リクライニングも中間のひじ掛けもない一体の長いす、六角形の側板 [写真]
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
        return c + k * ax[0] + p[:, :1] * ax[1] + p[:, 1:] * ax[2], unit(nr @ ax), T.seat_uv(mat, p + .4 * k)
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
HEX = [(-.150, .150), (.180, .150), (.285, .375), (.205, .605), (-.200, .605), (-.290, .375)]


def bench(s, n):
    """3+3 列の長いす。壁側の端が y = 0、-y へ並ぶ。幅を返す"""
    W, END = .410, .045
    ax, at = frame(9)
    L = 2 * END + n * W
    h = .80
    mid = -L / 2
    pad(s, at(0, mid, h / 2), ax, (.125, n * W - .006, h), "seat_up", .075, .045, .02)
    for i in range(n):
        y = -(END + W * (i + .5))
        pad(s, (.075, y, .385), CUSHION, (.150, W - .008, .50), "seat_up", .05, .045)
        pad(s, at(0, y, h - .095), ax, (.134, .215, .205), "cover_white", .012, .050)
        pad(s, at(-.068, y, .43), ax, (.020, W - .07, .23), "table", .025, .008, n=2)
        block(s, at(-.066, y, .20), (.008, W / 2 - .045, .09), "net", ax)
    for y in (-END / 2, -L + END / 2):
        panel(s, y, .038, HEX, "arm_grey")
        panel(s, y, .044, [(x * .84 + .012, .375 + (z - .375) * .84) for x, z in HEX], "seat_up")
        pad(s, (.004, y, .625), FLAT, (.045, .052, .47), "arm_black", .022, .018, n=2)
    block(s, (.0, mid, .275), (.17, L / 2 - .06, .030), "leg")
    for y in (-.36, -L + .36):
        block(s, (.0, y, .13), (.10, .035, .13), "leg")
    return L


def single(s, n, cloth, green=False):
    """1 席ずつの背もたれの座席。壁側の端が y = 0、-y へ並ぶ。幅を返す"""
    W, ARM = (.470, .066) if green else (.436, .040)
    side, arm = ("seat_side", "seat_side") if green else ("arm_grey", "arm_grey")
    h, lean = (.80, 13) if green else (.76, 11)
    for i in range(n):
        ax, at = frame(5 if n == 3 and i == 1 else lean)               # 3 人掛けの中央は背もたれが立っている
        y = -(ARM + W / 2 + i * (W + ARM))
        pad(s, (.075, y, .385), CUSHION, (.150, W - .006, .50), cloth, .05, .045)
        pad(s, at(0, y, h / 2), ax, (.120, W - .004, h), cloth, .085, .045, .10)
        if green:                                                     # 頭の両脇の張り出し
            for g in (-1, 1):
                pad(s, at(.055, y + g * (W / 2 - .045), h - .20), ax, (.085, .075, .30), cloth, .035, .035, n=2)
        pad(s, at(0, y, h - .135), ax, (.130, .285, .285), "cover_yellow" if green else "cover_white", .012, .050)
        pad(s, at(-.066, y, .40), ax, (.020, W - .06, .24), side if green else "table", .025, .008, n=2)
        block(s, at(-.066, y, .165), (.010, W / 2 - .055, .10), "net", ax)
    for i in range(n + 1):
        y = -(ARM / 2 + i * (W + ARM))
        end = i in (0, n)
        pad(s, (.055, y, .610), FLAT, (.040, ARM + (.012 if end else 0), .43), arm, .022, .018, n=2)
        if green:
            pad(s, (.02, y, .420), np.array([[0, 1.0, 0], [1, 0, 0], UP]), (ARM - .012, .40, .34), side, .06, .014, n=2)
        elif end:                                                     # 背から脚へ回る灰色の枠
            panel(s, y, .034, [(-.235, .600), (-.165, .600), (-.120, .330), (-.060, .215), (.115, .185), (.115, .145), (-.120, .150), (-.200, .270)], arm)
        else:
            block(s, (-.10, y, .49), (.030, .013, .11), arm)
    L = ARM + n * (W + ARM)
    block(s, (.03, -L / 2, .275), (.17, L / 2 - .05, .030), "leg")
    for y in ([-.34, -L + .34] if n == 3 else [-.26, -L + .26]):
        block(s, (.03, y, .13), (.055, .045, .13), "leg")
    block(s, (.03, -L / 2, .018), (.20, .16, .014), "seat_side")
    return L


KINDS = {"up3": lambda s, n: bench(s, n), "up": lambda s, n: single(s, n, "seat_up"), "low": lambda s, n: single(s, n, "seat_ord"),
         "green": lambda s, n: single(s, n, "seat_green", True)}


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
