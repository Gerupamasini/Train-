"""E2 系 0 番台 先頭車（E223 形）の外板の形を式で表す（numpy / scipy だけで動く。bpy は使わない）。

座標（このモジュールの中）:
  d = 先端からの距離（後ろ向きが正）, y = 左が正, z = レール上面から上 [m]

断面は次の面の合成:
  船体   … 丸い鼻先〜左右の張り出し（青い頬）〜箱形の車体。最大幅 W、その高さ zw、
            上半分は「甲板＋丸い肩」、下半分は「丸い裾＋底」。
  天蓋   … 鼻先から運転台へ続く中央の胴と、運転台のふくらみ。中心の高さ Zc から |y|^p で落ちる山。
  床下カバー … 台車から後ろの、車体側面から内側へ約 18° 傾いた平らな面。最小値でつなぐ（PANEL）。
            傾きは、側面写真の縦の継ぎ目（実物では d が一定）が画面で傾いて写る量から求めた。
  補正   … (d, 断面のまわりの角度 ψ) の格子点の値 C を双 3 次スプラインでつないだ、外向きの小さなずれ [m]。
船体と天蓋を滑らかな最大値でつなぐと、前面窓の両脇に凹んだ谷ができる。
鼻の下の排障器（スノープラウ）はこの面に含めず、details.py で別に作る。

各係数は d の滑らかな関数で、節点の値は写真から最小二乗で決めた（photo.py → shape.json）。
"""
import functools
import json
import os

import numpy as np
from scipy.interpolate import CubicSpline, RectBivariateSpline

# 係数の節点（先端からの距離 m）。先端付近は変化が急なので sqrt(d) を変数にして補間する
KN = {
    "W":  [0, .03, .12, .3, .6, 1.0, 1.5, 2.2, 3.0, 4.0, 5.3, 6.8, 9.2],         # 最大幅の半分
    "zw": [0, .3, 1.0, 1.9, 3.1, 4.7, 6.5, 9.2],                                 # 最大幅の高さ
    "Hu": [0, .03, .12, .3, .6, 1.0, 1.5, 2.1, 2.8, 3.5, 4.2, 4.9, 5.6, 6.3, 6.9, 7.4, 7.9, 8.7, 9.6, 10.6, 11.8],   # zw から甲板まで
    "Hl": [0, .03, .12, .3, .6, 1.0, 1.5, 2.2, 3.0, 4.6, 9.2],                   # zw から底まで
    "fy": [0, .9, 1.6, 2.2, 2.9, 3.7, 4.6, 5.5, 6.4, 7.4, 8.6, 10.0, 11.8],             # 肩の丸みの横幅 [m]（W で頭打ち）
    "fz": [0, .9, 1.6, 2.2, 2.9, 3.7, 4.6, 5.5, 6.4, 7.4, 8.6, 10.0, 11.8],             # 肩の丸みの高さ [m]（Hu で頭打ち）
    "cr": [0, .9, 1.8, 2.7, 3.6, 4.5, 5.6, 6.7, 7.3, 7.9, 8.7, 9.9, 11.8],               # 甲板の反り（中心から縁までの下がり）
    "ln": [0, .9, 1.8, 2.7, 3.6, 4.7, 5.8, 7.1, 9.2],                            # 側面上部の内倒れ
    "gy": [0, .5, 1.0, 1.5, 2.2, 3.1, 4.6, 9.2],                                 # 裾の丸みの横幅 [m]
    "gz": [0, .5, 1.0, 1.5, 2.2, 3.1, 4.6, 9.2],                                 # 裾の丸みの高さ [m]
    "Zc": [1.2, 1.8, 2.4, 2.95, 3.5, 4.0, 4.5, 5.1, 5.8, 6.8, 7.8, 8.8, 10.2],        # 天蓋の中心の高さ
    "ac": [1.2, 2.1, 3.0, 4.0, 4.9, 6.0, 7.6, 10.2],                              # 天蓋の落ち方
    "pc": [1.2, 3.0, 4.9, 10.2],                                                 # 天蓋の指数
    "kv": [1.2, 3.0, 5.4, 10.2],                                                 # 谷の丸みの大きさ
}
SQ = {"W", "zw", "Hu", "Hl", "fy", "fz", "cr", "ln", "gy", "gz"}                 # sqrt(d) で補間する係数
END = 11.8          # これより後ろは断面が一定（側面は 9.2 m から一定で、屋根だけが運転台のふくらみの後ろで変わる）
QU, QL = 2.25, 2.2  # 肩・裾の丸みの指数（2 = 円弧。少し大きくして曲率を滑らかにする）
# 補正の格子: 先端からの距離と、断面のまわりの角度（0 = 真上、π/2 = 横、π = 真下）
CD = np.array([0, .15, .4, .8, 1.2, 1.7, 2.3, 2.9, 3.5, 4.1, 4.7, 5.4, 6.1, 6.8, 7.35, 7.95, 9.2])
CA = np.linspace(0, np.pi, 13)
ZD, ZV = [0, .6, 1.8, 3.6, 5.4, 9.2], [1.0, 1.1, 1.25, 1.6, 1.85, 1.95]                # ψ を測る中心の高さ
FADE = (.18, .70, 6.8, 8.9)                    # 補正が効き始める sqrt(d) と、効かなくなる d（後ろの断面は補正のない式どおり）


PANEL = (.70, .33, .05, 3.4, 5.6)              # 床下カバーの面: 折れる高さ z、内倒れ（18°）、折れ目の丸み、効き始める d と効ききる d


def _cap(x):
    """0〜∞ を 0〜1 に滑らかに頭打ちにする（小さい値はそのまま）"""
    x = np.maximum(x, .03)
    return x / (1 + x ** 6) ** (1 / 6)


ROUND = (.05, 1.10)                             # 鼻先では断面を丸みだけの楕円に近い形にする（中央や側面に平らな帯を残さない）。効ききる d と、消える d


def _step(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


class Hull:
    def __init__(self, coef, corr=None):
        self.c = {k: np.asarray(v, float) for k, v in coef.items()}
        self.f = {}
        for k, kn in KN.items():
            x = np.sqrt(kn) if k in SQ else np.asarray(kn, float)
            v = self.c[k]
            if k in ("W", "Hu", "Hl"):
                self.f[k] = CubicSpline(x, v, bc_type=("not-a-knot", (1, 0.0)))
            else:
                self.f[k] = CubicSpline(x, v, bc_type=("natural", (1, 0.0)) if k not in SQ else ((1, 0.0), (1, 0.0)))
        self.C, self.g = None, None
        if corr is not None:
            self.C = np.asarray(corr, float)
            a = np.r_[-CA[3:0:-1], CA, 2 * np.pi - CA[-2:-5:-1]]                 # ψ = 0, π で左右対称につなぐ
            v = np.c_[self.C[:, 3:0:-1], self.C, self.C[:, -2:-5:-1]]
            self.g = RectBivariateSpline(np.sqrt(CD), a, v, kx=3, ky=3)
        self.zp = CubicSpline(ZD, ZV, bc_type=("natural", (1, 0.0)))

    def par(self, k, d):
        d = np.clip(d, 0.0, KN[k][-1])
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

    # ---- 断面の内側・外側（正 = 内側、おおよその距離 m） ----
    def side(self, q, z):
        """側面の半幅（甲板・底の丸みを含まない）"""
        t = np.clip((z - q["zw"]) / np.maximum(q["Hu"], 1e-4), 0, 1.3)
        return q["W"] - q["ln"] * t * t

    def deck(self, q, y):
        """甲板の高さ（肩の丸みを含まない）"""
        t = np.abs(y) / np.maximum(q["W"], 1e-4)
        return q["zw"] + q["Hu"] - q["cr"] * t * t

    def canopy(self, q, y):
        return q["Zc"] - q["ac"] * (np.sqrt(y * y + 1e-4) - 1e-2) ** q["pc"]

    def top(self, q, y):
        """上面の高さ = 甲板と天蓋の滑らかな最大値（差が kv 以内のところを丸くつなぐ）"""
        a, b = self.deck(q, y), self.canopy(q, y)
        k = np.maximum(q["kv"], 1e-3)
        h = np.maximum(k - np.abs(a - b), 0) / k
        return np.maximum(a, b) + h ** 3 * k / 6

    def corr(self, d, y, z):
        """補正（外向きのずれ m）"""
        d = np.clip(d, 0, END)
        d, y, z = np.broadcast_arrays(d, y, z)
        r = np.sqrt(d)
        t = np.clip((r - FADE[0]) / (FADE[1] - FADE[0]), 0, 1)               # 鼻先では補正を使わない（細かいしわになる）
        return self.g.ev(r, np.arctan2(np.abs(y), z - self.zp(np.minimum(d, ZD[-1])))) * _step(t) * (1 - _step((d - FADE[2]) / (FADE[3] - FADE[2])))

    def inside(self, d, y, z, q=None):
        """正 = 車体の内側。境界の近くでは、おおよその距離 [m]"""
        q = q or self.params(d)
        y = np.abs(y)
        up = z >= q["zw"]
        W = np.maximum(q["W"], 1e-4)
        H = np.maximum(np.where(up, self.top(q, y) - q["zw"], q["Hl"]), 1e-4)       # この y での、zw から上面・底までの高さ
        w = 1 - _step((d - ROUND[0]) / (ROUND[1] - ROUND[0]))
        ry, rz = (v + (e - v) * w for v, e in ((W * _cap(np.where(up, q["fy"], q["gy"]) / W), W), (H * _cap(np.where(up, q["fz"], q["gz"]) / H), H)))
        n = np.where(up, QU, QL)
        ds = self.side(q, z) - y
        dt = H - np.abs(z - q["zw"])
        a = np.maximum(1 - ds / ry, 0) ** n
        b = np.maximum(1 - dt / rz, 0) ** n
        g = (a + b) ** (1 / n)
        r = np.where(a + b > 0, (a * ry + b * rz) / np.maximum(a + b, 1e-12), np.minimum(ry, rz))
        s = (1 - g) * r
        c = self.corr(d, y, z) if self.g is not None else 0.0
        z0, k, e, d0, d1 = PANEL
        u, t = z0 - z, _step((np.clip(d, 0, END) - d0) / (d1 - d0))
        s, p = s + c, W - y + c - k * t * .5 * (u + np.sqrt(u * u + e * e))                          # 折れ目は双曲線で丸める
        m = np.maximum(.04 * t * np.clip(u / .1, 0, 1), 1e-6)                                        # 裾の丸みとのつなぎ目も丸める
        s = np.minimum(s, p) - np.maximum(m - np.abs(s - p), 0) ** 3 / (6 * m * m)
        return np.where(d < 0, np.minimum(s, d), s)

    def section(self, d, n=97, zbot=None):
        """距離 d の左半分の断面 [(y, z)]。中心の上端から中心の下端まで、弧長で等分"""
        return section(self, d, n)


def _root(f, a, b, it=32):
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


def _shape(path=None):
    with open(path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "shape.json")) as f:
        return json.load(f)


def load(path=None):
    j = _shape(path)
    return Hull(j["coef"], j["corr"])


@functools.lru_cache
def _band(first, low):
    s = _shape()
    return CubicSpline(np.sqrt(s["band_d"]), s[("band_bottom" if low else "band_top") + ("_e223" if first else "")], bc_type=("natural", (1, 0.0))), s["band_d"][-1]


def band(d, first, low=False):
    """帯の上端（low なら下端）の高さ。first = E223 形。先端の 2 m では E223 形と E224 形で少し違う"""
    f, end = _band(bool(first), bool(low))
    return f(np.sqrt(np.clip(d, 0, end)))
