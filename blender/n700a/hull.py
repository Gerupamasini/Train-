"""N700A 先頭車（783 形）の外板の形を式で表す（numpy / scipy だけで動く。bpy は使わない）。

座標（このモジュールの中）:
  d = 先端からの距離（後ろ向きが正）, y = 左が正, z = レール上面から上 [m]

断面は 2 つの面の合成に、細かな補正を足したもの:
  船体   … 先端の「くさび」〜左右の翼（前照灯の肩）〜箱形の車体。最大幅 W、その高さ zw、
            上半分は「甲板＋丸い肩」、下半分は「丸い裾＋底」。先端では平面形が浅い V 字で、
            中心線に折れ目（稜線）が通る。稜線の強さは cu（上）と cl（下）。
  天蓋   … 中央の胴と運転台のふくらみ。中心の高さ Zc から |y|^p で落ちる山。
  補正   … (d, 断面のまわりの角度 ψ) の格子点の値 C を双 3 次スプラインでつないだ、外向きの小さなずれ [m]。
  裾板   … 前台車の手前で、丸くすぼまる船体の下側から外へ張り出すスカートの板（SKIRT）。
船体と天蓋を滑らかな最大値でつなぐと、間に凹んだ谷ができる（エアロ・ダブルウィングの形）。

各係数は d の滑らかな関数で、節点の値は写真から最小二乗で決めた（photo.py → shape.json）。
"""
import json
import os

import numpy as np
from scipy.interpolate import CubicSpline, RectBivariateSpline

# 係数の節点（先端からの距離 m）。先端付近は変化が急なので sqrt(d) を変数にして補間する
KN = {
    "W":  [0, .03, .12, .3, .6, 1.0, 1.6, 2.3, 3.2, 4.5, 6.0, 7.5, 9.0, 10.6],   # 最大幅の半分
    "zw": [0, .3, 1.0, 2.0, 3.5, 5.5, 8.0, 10.6],                                # 最大幅の高さ
    "Hu": [0, .03, .12, .3, .6, 1.0, 1.6, 2.3, 3.0, 3.8, 4.6, 5.4, 6.2, 7.0, 7.8, 8.6, 9.5, 10.6],   # zw から甲板まで
    "Hl": [0, .03, .12, .3, .6, 1.0, 1.6, 2.3, 3.2, 5.0, 10.6],                  # zw から底まで
    "fy": [0, 1.0, 1.7, 2.4, 3.2, 4.0, 5.0, 6.0, 7.0, 8.2, 10.6],                # 肩の丸みの横幅 [m]（W で頭打ち）
    "fz": [0, 1.0, 1.7, 2.4, 3.2, 4.0, 5.0, 6.0, 7.0, 8.2, 10.6],                # 肩の丸みの高さ [m]（Hu で頭打ち）
    "cr": [0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.5, 8.0, 10.6],                          # 甲板の反り（中心から縁までの下がり）
    "ln": [0, 1.0, 2.0, 3.0, 4.0, 5.5, 7.0, 8.5, 10.6],                          # 側面上部の内倒れ
    "gy": [0, .5, 1.0, 1.6, 2.4, 3.4, 5.0, 10.6],                                # 裾の丸みの横幅 [m]
    "gz": [0, .5, 1.0, 1.6, 2.4, 3.4, 5.0, 10.6],                                # 裾の丸みの高さ [m]
    "cu": [0, .03, .12, .3, .6, 1.0, 1.6, 2.4, 3.4],                             # 上面の稜線の強さ（これより後ろは 0）
    "cl": [0, .03, .12, .3, .6, 1.0, 1.6, 2.4],                                  # 下面の稜線の強さ
    "Zc": [2.0, 2.6, 3.2, 3.8, 4.4, 5.0, 5.6, 6.4, 7.2, 8.0, 9.0, 10.6],         # 天蓋の中心の高さ
    "ac": [2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 10.6],                             # 天蓋の落ち方
    "pc": [2.0, 4.0, 6.0, 10.6],                                                 # 天蓋の指数
    "kv": [2.0, 4.0, 7.0, 10.6],                                                 # 谷の丸みの大きさ
}
SQ = {"W", "zw", "Hu", "Hl", "fy", "fz", "cr", "ln", "gy", "gz", "cu", "cl"}     # sqrt(d) で補間する係数
END = 10.6          # これより後ろは断面が一定（屋根の後端の盛り上がりを除く）
QU, QL = 2.25, 2.2  # 肩・裾の丸みの指数（2 = 円弧。少し大きくして曲率を滑らかにする）
# 補正の格子: 先端からの距離と、断面のまわりの角度（0 = 真上、π/2 = 横、π = 真下）
CD = np.array([0, .15, .4, .8, 1.3, 1.9, 2.6, 3.3, 4.0, 4.7, 5.4, 6.1, 6.8, 7.5, 8.3, 9.3, 10.6])
CA = np.linspace(0, np.pi, 13)
ZD, ZV = [0, .6, 2, 4, 6, 8, 10.6], [.74, .85, .98, 1.3, 1.65, 1.85, 1.95]       # ψ を測る中心の高さ
FADE = (.30, .95, 7.6, 9.6)                    # 補正が効き始める sqrt(d) と、効かなくなる d（後ろの断面は補正のない式どおり）
# 裾板: d, 船体との折れ目の半幅 y と高さ z, 折れ目から下への内倒れ dy/dz, 下縁の高さ（真横の写真と P02・P06 の三角測量）
SKIRT = np.array([(2.40, 1.06, .20, .62, .330), (2.55, 1.205, .305, .60, .300), (2.68, 1.355, .420, .56, .272), (2.84, 1.476, .560, .47, .240),
                  (3.01, 1.526, .665, .37, .215), (3.18, 1.547, .720, .29, .197), (3.45, 1.562, .740, .20, .178), (3.97, 1.572, .720, .13, .171),
                  (4.25, 1.574, .700, .12, .178), (4.70, 1.576, .690, .12, .215), (5.60, 1.574, .680, .15, .260), (6.60, 1.540, .620, .25, .300)])
RISE = (21.9, 23.5, .10)    # 屋根が 3,500 mm から 3,600 mm に上がる区間（公表値と側面写真）


def _cap(x):
    """0〜∞ を 0〜1 に滑らかに頭打ちにする（小さい値はそのまま）"""
    x = np.maximum(x, .03)
    return x / (1 + x ** 6) ** (1 / 6)


def _step(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


class Hull:
    def __init__(self, coef, corr=None, skirt=False):
        """skirt = 裾板も足す（写真計測では、船体だけを解くので足さない）"""
        self.sk = [CubicSpline(SKIRT[:, 0], v) for v in SKIRT.T[1:]] if skirt else None
        self.c = {k: np.asarray(v, float) for k, v in coef.items()}
        self.f = {}
        for k, kn in KN.items():
            x = np.sqrt(kn) if k in SQ else np.asarray(kn, float)
            v = self.c[k]
            if k in ("W", "Hu", "Hl", "cu", "cl"):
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
        d = np.clip(d, 0.0, END)
        if k in SQ:
            v = self.f[k](np.sqrt(np.minimum(d, KN[k][-1])))
            return np.maximum(v, 0) if k in ("cu", "cl") else v
        kn = KN[k]
        x = np.clip(d, kn[0], kn[-1])
        v = self.f[k](x)
        if k == "Zc":            # 天蓋は前方では船体の下に隠れる
            t = np.maximum(kn[0] - d, 0)
            v = v - t * float(self.f[k](kn[0], 1)) - .55 * t * t
        return v

    def params(self, d):
        q = {k: self.par(k, d) for k in KN}
        up = RISE[2] * _step((np.asarray(d) - RISE[0]) / (RISE[1] - RISE[0]))
        q["Hu"], q["Zc"] = q["Hu"] + up, q["Zc"] + up
        return q

    # ---- 断面の内側・外側（正 = 内側、おおよその距離 m） ----
    def side(self, q, z):
        """側面の半幅（甲板・底の丸みを含まない）"""
        t = np.clip((z - q["zw"]) / np.maximum(q["Hu"], 1e-4), 0, 1.3)
        return q["W"] - q["ln"] * t * t

    def deck(self, q, y):
        """甲板の高さ（肩の丸みを含まない）。cu は中心線の折れ目"""
        t = np.abs(y) / np.maximum(q["W"], 1e-4)
        return q["zw"] + q["Hu"] - q["cr"] * t * t - q["cu"] * t

    def canopy(self, q, y):
        t = np.abs(y) / np.maximum(q["W"], 1e-4)
        return q["Zc"] - q["ac"] * (np.sqrt(y * y + 1e-4) - 1e-2) ** q["pc"] - q["cu"] * t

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
        return self.g.ev(r, np.arctan2(np.abs(y), z - self.zp(d))) * _step(t) * (1 - _step((d - FADE[2]) / (FADE[3] - FADE[2])))

    def skirt(self, d, y, z):
        """裾板（正 = 内側）。下の角は半径 9 cm ほどの丸み"""
        d = np.asarray(d, float)
        e = np.clip(d, SKIRT[0, 0], SKIRT[-1, 0])
        yc, zc, k, zb = (f(e) for f in self.sk)
        ds = (yc + k * np.minimum(z - zc, .1) - 4 * np.maximum(z - zc, 0) ** 2 - y) / np.sqrt(1 + k * k)
        dt = z - zb - .30 * np.maximum(1.05 - y, 0)
        r = .09
        a, b = np.maximum(r - ds, 0), np.maximum(r - dt, 0)
        v = np.where(a + b > 0, r - np.hypot(a, b), np.minimum(ds, dt))
        return v - 2 * np.abs(d - e)

    def inside(self, d, y, z, q=None):
        """正 = 車体の内側。境界の近くでは、おおよその距離 [m]"""
        q = q or self.params(d)
        y = np.abs(y)
        up = z >= q["zw"]
        W = np.maximum(q["W"], 1e-4)
        H = np.maximum(np.where(up, self.top(q, y) - q["zw"], q["Hl"] - q["cl"] * y / W), 1e-4)       # この y での、zw から上面・底までの高さ
        ry = W * _cap(np.where(up, q["fy"], q["gy"]) / W)
        rz = H * _cap(np.where(up, q["fz"], q["gz"]) / H)
        n = np.where(up, QU, QL)
        ds = self.side(q, z) - y
        dt = H - np.abs(z - q["zw"])
        a = np.maximum(1 - ds / ry, 0) ** n
        b = np.maximum(1 - dt / rz, 0) ** n
        g = (a + b) ** (1 / n)
        r = np.where(a + b > 0, (a * ry + b * rz) / np.maximum(a + b, 1e-12), np.minimum(ry, rz))
        s = (1 - g) * r
        if self.g is not None:
            s = s + self.corr(d, y, z)
        if self.sk:
            t = self.skirt(d, y, z)
            h = np.maximum(.03 - np.abs(s - t), 0) / .03                       # 折れ目を少しだけ丸める
            s = np.maximum(s, t) + h ** 3 * .03 / 6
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


def load(path=None, skirt=True):
    path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "shape.json")
    with open(path) as f:
        j = json.load(f)
    return Hull(j["coef"], j["corr"], skirt)
