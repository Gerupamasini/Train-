"""E4 系先頭車の外板の形を式で表す（numpy だけで動く。bpy は使わない）。

座標（このモジュールの中）:
  d = 先端からの距離（後ろ向きが正）, y = 左が正, z = レール上面から上 [m]

断面は 2 つの面の合成:
  船体   … くちばし〜箱形の車体。最大幅 W、その高さ zw、上半分は「平らな甲板＋丸い肩」、
            下半分は「裾＋丸い底」。肩の丸みを断面いっぱいまで大きくすると楕円になるので、
            先端の丸い断面から後ろの箱形の断面まで同じ式でつながる。
  天蓋   … 運転台のふくらみ（キャノピー）。中心の高さ Zc から |y|^p で落ちる山。
2 つを滑らかな最大値でつなぐと、間に凹んだ谷ができる。

各係数は d の滑らかな関数で、節点の値は写真から最小二乗で決めた（photo.py → shape.json）。
"""
import json
import os

import numpy as np
from scipy.interpolate import CubicSpline

# 係数の節点（先端からの距離 m）。先端付近は丸いので sqrt(d) を変数にして補間する
KN = {
    "W":  [0, .03, .12, .3, .6, 1.0, 1.6, 2.3, 3.0, 4.0, 5.0, 6.5, 8.5, 11.0],   # 最大幅の半分
    "zw": [0, .3, 1.0, 2.0, 3.0, 5.0, 8.0, 11.0],                                # 最大幅の高さ
    "Hu": [0, .03, .12, .3, .6, 1.0, 1.6, 2.3, 3.0, 3.6, 4.2, 5.0, 5.8, 6.6, 7.4, 8.2, 9.0, 9.8, 11.0],  # zw から甲板まで
    "Hl": [0, .03, .12, .3, .6, 1.0, 1.6, 2.3, 3.2, 11.0],                       # zw から底まで
    "fy": [0, 1.0, 1.7, 2.3, 2.9, 3.5, 4.5, 6.0, 8.0, 11.0],                     # 肩の丸みの横幅 [m]（W で頭打ち）
    "fz": [0, 1.0, 1.7, 2.3, 2.9, 3.5, 4.5, 6.0, 8.0, 11.0],                     # 肩の丸みの高さ [m]（Hu で頭打ち）
    "cr": [0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.5, 8.0, 9.5, 11.0],                     # 甲板の反り（中心から縁までの下がり）
    "ln": [0, 1.0, 2.0, 3.0, 4.0, 5.5, 7.0, 9.0, 11.0],                          # 側面上部の内倒れ
    "gy": [0, .5, 1.0, 1.5, 2.0, 2.6, 3.4, 5.0, 11.0],                           # 裾の丸みの横幅 [m]
    "gz": [0, .5, 1.0, 1.5, 2.0, 2.6, 3.4, 5.0, 11.0],                           # 裾の丸みの高さ [m]
    "Zc": [2.6, 3.2, 3.6, 4.0, 4.5, 5.0, 5.6, 6.4, 7.2, 8.0, 9.0, 10.0, 11.0],   # 天蓋の中心の高さ
    "ac": [2.6, 4.0, 5.0, 6.0, 7.0, 8.0, 9.5, 11.0],                             # 天蓋の落ち方
    "pc": [2.6, 4.5, 6.5, 11.0],                                                 # 天蓋の指数
    "kv": [2.6, 5.0, 8.0, 11.0],                                                 # 谷の丸みの大きさ
}
# 局所のふくらみ・くぼみ [量 m, 中心 d, 幅 d, 中心 |y|, 幅 y]
#   bl: 前照灯のふくらみ（フェンダーの先端）、sc: その手前のくぼみ
BUMPS = ("bl", "sc")
# 細かい起伏: (d, |y|) の等間隔の 3 次 B スプライン。係数は曲面を外へ動かす量 [m]
#   gr: 前照灯から前面窓の後ろまで、gl: 前照灯のまわりだけの、もっと細かい格子
RELIEF = {"gr": ((2.10, .35, 12), (0.0, .25, 7)), "gl": ((2.20, .15, 10), (.75, .15, 7))}     # 最初の節、間隔、個数
SQ = {"W", "zw", "Hu", "Hl", "fy", "fz", "cr", "ln", "gy", "gz"}   # sqrt(d) で補間する係数
END = 11.0          # これより後ろは断面が一定
QU, QL = 2.25, 2.2  # 肩・裾の丸みの指数（2 = 円弧。少し大きくして曲率を滑らかにする）


def _cap(x):
    """0〜∞ を 0〜1 に滑らかに頭打ちにする（小さい値はそのまま）"""
    x = np.maximum(x, .03)
    return x / (1 + x ** 6) ** (1 / 6)


class Hull:
    def __init__(self, coef):
        self.c = {k: np.asarray(v, float) for k, v in coef.items()}
        self.f = {}
        for k, kn in KN.items():
            x = np.sqrt(kn) if k in SQ else np.asarray(kn, float)
            v = self.c[k]
            if k in ("W", "Hu", "Hl"):
                self.f[k] = CubicSpline(x, v, bc_type=("not-a-knot", (1, 0.0)))
            else:
                self.f[k] = CubicSpline(x, v, bc_type=("natural", (1, 0.0)) if k not in SQ else ((1, 0.0), (1, 0.0)))

    def par(self, k, d):
        d = np.clip(d, 0.0, END)
        if k in SQ:
            return self.f[k](np.sqrt(d))
        kn = KN[k]
        x = np.clip(d, kn[0], kn[-1])
        v = self.f[k](x)
        if k == "Zc":            # 天蓋は前方では船体の下に隠れる
            t = np.maximum(kn[0] - d, 0)
            v = v - t * float(self.f[k](kn[0], 1)) - .55 * t * t
        return v

    def params(self, d):
        return {k: self.par(k, d) for k in KN}

    def relief(self, d, y):
        """細かい起伏の量 [m]。y は |y|"""
        out = 0.0
        for k, grid in RELIEF.items():
            if k not in self.c:
                continue
            nd, ny = grid[0][2], grid[1][2]
            C = np.zeros((nd + 6, ny + 6))                         # 格子の外は 0
            C[3:3 + nd, 3:3 + ny] = np.reshape(self.c[k], (nd, ny))
            if grid[1][0] == 0:
                C[:, :3] = C[:, 6:3:-1]                            # 左右対称
            w = []
            for v, (v0, h, n) in zip((d, y), grid):
                t = np.clip((v - v0) / h, -2, n + 1 - 1e-9)
                i = np.floor(t).astype(int)
                f = t - i
                w.append((i + 2, ((1 - f) ** 3 / 6, (3 * f ** 3 - 6 * f * f + 4) / 6, (-3 * f ** 3 + 3 * f * f + 3 * f + 1) / 6, f ** 3 / 6)))
            (i, a), (j, b) = w
            for p in range(4):
                for q in range(4):
                    out = out + a[p] * b[q] * C[i + p, j + q]
        return out

    # ---- 断面の内側・外側（正 = 内側、おおよその距離 m） ----
    def side(self, q, z):
        """側面の半幅（甲板・底の丸みを含まない）"""
        t = np.clip((z - q["zw"]) / np.maximum(q["Hu"], 1e-4), 0, 1.3)
        return q["W"] - q["ln"] * t * t

    def deck(self, q, y):
        """甲板の高さ（肩の丸みを含まない）"""
        t = y / np.maximum(q["W"], 1e-4)
        return q["zw"] + q["Hu"] - q["cr"] * t * t

    def canopy(self, q, y):
        return q["Zc"] - q["ac"] * (np.sqrt(y * y + 1e-4) - 1e-2) ** q["pc"]

    def top(self, q, y):
        """上面の高さ = 甲板と天蓋の滑らかな最大値（差が kv 以内のところを丸くつなぐ）"""
        a, b = self.deck(q, y), self.canopy(q, y)
        k = np.maximum(q["kv"], 1e-3)
        h = np.maximum(k - np.abs(a - b), 0) / k
        return np.maximum(a, b) + h ** 3 * k / 6

    def inside(self, d, y, z, q=None):
        """正 = 車体の内側。境界の近くでは、おおよその距離 [m]"""
        q = q or self.params(d)
        y = np.abs(y)
        up = z >= q["zw"]
        W = np.maximum(q["W"], 1e-4)
        H = np.maximum(np.where(up, q["Hu"], q["Hl"]), 1e-4)
        ry = W * _cap(np.where(up, q["fy"], q["gy"]) / W)
        rz = H * _cap(np.where(up, q["fz"], q["gz"]) / H)
        n = np.where(up, QU, QL)
        ds = self.side(q, z) - y
        dt = np.where(up, self.top(q, y) - z, z - (q["zw"] - q["Hl"]))
        a = np.maximum(1 - ds / ry, 0) ** n
        b = np.maximum(1 - dt / rz, 0) ** n
        g = (a + b) ** (1 / n)
        r = np.where(a + b > 0, (a * ry + b * rz) / np.maximum(a + b, 1e-12), np.minimum(ry, rz))
        s = (1 - g) * r
        u = np.clip((z - q["zw"]) / .45, 0, 1)
        u = u * u * (3 - 2 * u)
        for k in BUMPS:
            if k in self.c:
                am, d0, sd, y0, sy = self.c[k]
                s = s + am * u * np.exp(-((d - d0) / sd) ** 2 - ((y - y0) / sy) ** 2)
        if "gr" in self.c:
            s, d, y, u = np.broadcast_arrays(s, d, y, u)
            m = (np.abs(s) < .25) & (u > 0) & (d > 1.4) & (d < 6.65)
            if m.any():
                s = s.copy()
                s[m] += u[m] * self.relief(d[m], y[m])
        return np.where(d < 0, np.minimum(s, d), s)

    # ---- 断面の曲線 ----
    def section(self, d, n=97, zbot=None):
        """距離 d の右回りの半断面 [(y, z)]。中心の上端から中心の下端まで、弧長で等分"""
        return section(self, d, n)


def _root(f, a, b, it=46):
    """f(a) > 0 > f(b) となる区間を二分法で詰める（ベクトル）"""
    a, b = np.array(a, float), np.array(b, float)
    for _ in range(it):
        m = .5 * (a + b)
        s = f(m) > 0
        a, b = np.where(s, m, a), np.where(s, b, m)
    return .5 * (a + b)


def section(h, d, n=97, rays=361):
    """断面を中の点から放射状に求め、弧長で並べ直す"""
    d = np.atleast_1d(np.asarray(d, float))
    th = np.linspace(0, np.pi, rays)
    D = np.repeat(d[:, None], rays, 1)
    q = {k: np.repeat(v[:, None], rays, 1) for k, v in h.params(d).items()}
    cz = q["zw"] + .25 * (q["Hu"] - q["Hl"])
    sx, sz = np.sin(th)[None], np.cos(th)[None]
    r = _root(lambda t: h.inside(D, t * sx, cz + t * sz, q), np.zeros(D.shape), np.full(D.shape, 5.0))
    Y, Z = r * sx, cz + r * sz
    s = np.concatenate([np.zeros((len(d), 1)), np.cumsum(np.hypot(np.diff(Y), np.diff(Z)), 1)], 1)
    out = np.empty((len(d), n, 2))
    for i in range(len(d)):
        t = np.linspace(0, s[i, -1], n)
        out[i, :, 0] = np.interp(t, s[i], Y[i])
        out[i, :, 1] = np.interp(t, s[i], Z[i])
    return out


def load(path=None):
    path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "shape.json")
    with open(path) as f:
        return Hull(json.load(f)["coef"])
