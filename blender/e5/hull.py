"""E5 系・E6 系の先頭車の外板の形を式で表す（numpy / scipy だけで動く。bpy は使わない）。

座標: d = 先端からの距離（後ろ向きが正）、y = 左が正、z = レール上面から上 [m]。

断面は 3 つの立体を、滑らかな最大値でつないだもの:
  筒   … 鼻先から運転台の下まで続く、つぶれた卵形の筒（緑・赤の「くちばし」）。上半分と下半分で丸みの指数が違う。
  車体 … 筒の両脇から白い張り出しとして現れ、後ろへ行くほど高く広がって、客室の箱形の断面になる。
  天蓋 … 前面窓を載せた運転台のふくらみ。中心の高さ Zc から |y|^pc で落ちる山。
筒と車体のつなぎ目が、側面の S 字の谷になる。鼻の下の排障器はこの面に含めず、details.py で別に作る。

各係数は d の滑らかな関数で、節点 (knots) と値 (coef) は形式ごとの shape.json にある。値は写真から最小二乗で決めた（photo.py）。
"""
import json
import os

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator

SQ = {"WA", "TA", "BA", "zA"}                   # 先端で急に変わる係数。sqrt(d) を変数にして補間する
QU, QL = 2.25, 2.2                              # 車体の肩・裾の丸みの指数（2 = 円弧）
BODY_BOTTOM = .200                              # スカートの下端


def _step(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def _cap(x):
    """0〜∞ を 0〜1 に滑らかに頭打ちにする"""
    x = np.maximum(x, .03)
    return x / (1 + x ** 6) ** (1 / 6)


def smax(a, b, k):
    k = np.maximum(k, 1e-3)
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.maximum(a, b) + h ** 3 * k / 6


class Hull:
    def __init__(self, knots, coef, end, panel):
        self.k, self.c, self.end, self.panel, self.f = knots, coef, end, panel, {}
        for n, kn in knots.items():
            v = np.asarray(coef[n], float)
            if len(kn) == 1:
                self.f[n] = lambda x, v=v: np.full(np.shape(x), v[0])
            elif n in SQ:
                self.f[n] = CubicSpline(np.sqrt(kn), v, bc_type=("not-a-knot", (1, 0.0)))
            else:
                self.f[n] = PchipInterpolator(kn, v) if n in ("Wb", "Bb") else CubicSpline(kn, v, bc_type=("natural", (1, 0.0)))

    def par(self, n, d):
        kn = self.k[n]
        x = np.clip(d, kn[0], kn[-1])
        v = self.f[n](np.sqrt(x) if n in SQ and len(kn) > 1 else x)
        if n == "Zc":                                       # 天蓋は前方では筒の下に隠れる
            t = np.maximum(kn[0] - d, 0)
            v = v - .30 * t - .5 * t * t
        return v

    def params(self, d):
        return {n: self.par(n, d) for n in self.k}

    def tube(self, q, y, z):
        """筒の内側（正 = 内側、中心から放射状に測った距離）"""
        dz = z - q["zA"]
        up = dz >= 0
        W = np.maximum(q["WA"], 1e-4)
        H = np.maximum(np.where(up, q["TA"] - q["zA"], q["zA"] - q["BA"]), 1e-4)
        n = np.where(up, q["nu"], q["nl"])
        g = ((y / W) ** n + (np.abs(dz) / H) ** n) ** (1 / n)
        r = np.hypot(y, dz)
        g = np.maximum(g, 1e-3)
        s = r * (1 / g - 1)
        return np.where(r < 1e-3, np.minimum(W, H), np.minimum(s, np.minimum(W, H)))

    def body(self, d, q, y, z):
        """車体の内側"""
        zw, W = q["zb"], np.maximum(q["Wb"], 1e-3)
        up = z >= zw
        t = np.clip((z - zw) / np.maximum(q["Tb"] - zw, 1e-2), 0, 1.3)
        side = W - q["ln"] * t * t
        top = q["Tb"] - q["cr"] * (y / W) ** 2 - zw
        H = np.maximum(np.where(up, top, zw - q["Bb"]), 1e-2)
        ry = W * _cap(np.where(up, q["fy"], q["gy"]) / W)
        rz = H * _cap(np.where(up, q["fz"], q["gz"]) / H)
        n = np.where(up, QU, QL)
        ds, dt = side - y, H - np.abs(z - zw)
        a, b = np.maximum(1 - ds / ry, 0) ** n, np.maximum(1 - dt / rz, 0) ** n
        r = np.where(a + b > 0, (a * ry + b * rz) / np.maximum(a + b, 1e-12), np.minimum(ry, rz))
        s = (1 - (a + b) ** (1 / n)) * r
        z0, k, e, d0, d1 = self.panel                       # 床下カバー: 折れる高さ、内倒れ、折れ目の丸み、効き始める d と効ききる d
        u, f = z0 - z, _step((np.minimum(d, self.end) - d0) / (d1 - d0))
        p = W - y - k * f * .5 * (u + np.sqrt(u * u + e * e))
        return -smax(-s, -p, .04 * f * np.clip(u / .1, 0, 1))

    def inside(self, d, y, z, q=None):
        """正 = 車体の内側。境界の近くでは、おおよその距離 [m]"""
        d, y, z = np.broadcast_arrays(np.asarray(d, float), np.abs(y), z)
        q = q or self.params(np.clip(d, 0, self.end))
        s = self.tube(q, y, z)
        b = self.body(d, q, y, z) - .8 * np.maximum(self.k["Wb"][0] + .9 - d, 0) ** 2      # 車体は筒の途中から現れる
        s = smax(s, b, q["kb"])
        c = q["Zc"] - q["ac"] * (np.sqrt(y * y + 1e-4) - 1e-2) ** q["pc"] - z
        c = np.minimum(np.minimum(c, z - q["zA"]) * .8, np.maximum(q["Wb"], q["WA"]) - .12 - y)     # 天蓋は上面だけに効き、車体の幅から出ない
        s = smax(s, c, q["kc"])
        return np.where(d < 0, np.minimum(s, d), s)

    def centre(self, d):
        """断面を放射状に求める中心の高さ"""
        return self.par("zA", np.clip(d, 0, self.end)) + .55 * _step(np.asarray(d, float) / self.end)


def _root(f, a, b, it=32):
    """f(a) > 0 > f(b) となる区間を二分法で詰める（ベクトル）"""
    a, b = np.array(a, float), np.array(b, float)
    for _ in range(it):
        m = .5 * (a + b)
        s = f(m) > 0
        a, b = np.where(s, m, a), np.where(s, b, m)
    return .5 * (a + b)


def section(h, d, n=97, rays=361):
    """左半分の断面 [(y, z)]。中心の上端から中心の下端まで、弧長で等分"""
    d = np.atleast_1d(np.asarray(d, float))
    th = np.linspace(0, np.pi, rays)
    D = np.repeat(d[:, None], rays, 1)
    q = {k: np.repeat(v[:, None], rays, 1) for k, v in h.params(np.clip(d, 0, h.end)).items()}
    cz = h.centre(d)[:, None]
    sx, sz = np.sin(th)[None], np.cos(th)[None]
    r = _root(lambda t: h.inside(D, t * sx, cz + t * sz, q), np.zeros(D.shape), np.full(D.shape, 4.0))
    Y, Z = r * sx, cz + r * sz
    s = np.concatenate([np.zeros((len(d), 1)), np.cumsum(np.hypot(np.diff(Y), np.diff(Z)), 1)], 1)
    out = np.empty((len(d), n, 2))
    for i in range(len(d)):
        t = np.linspace(0, s[i, -1], n)
        out[i, :, 0], out[i, :, 1] = np.interp(t, s[i], Y[i]), np.interp(t, s[i], Z[i])
    return out


def shape():
    """選ばれている形式の shape.json"""
    import spec
    with open(os.path.join(os.path.dirname(os.path.abspath(spec.__file__)), "shape.json"), encoding="utf-8") as f:
        return json.load(f)


def load(j=None):
    j = j or shape()
    return Hull({k: np.array(v, float) for k, v in j["knots"].items()}, j["coef"], j["end"], j["panel"])
