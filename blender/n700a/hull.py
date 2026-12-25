"""N700A 先頭車（783 形）の外板の形を式で表す（numpy / scipy だけで動く。bpy は使わない）。

座標（このモジュールの中）:
  d = 先端からの距離（後ろ向きが正）, y = 左が正, z = レール上面から上 [m]

エアロ・ダブルウィングの面は、はっきりした折れの線で区切られている。断面はその折れを頂点とする折れ線で表し、
頂点を決めた幅で丸め、辺を少しふくらませて作る（頂点が d とともになめらかに動いて、稜線と谷になる）:

      O ─ 甲板 ─ A          O  中心線の上端。前では V 字の稜線
                  ＼ 壁      A  肩の稜線。扉の上から S 字に下りて、ノーズの中央のふくらみの縁になる
                    B        B  谷。壁の裾と翼の上面の境。前では A と一緒になって消える
                     ＼ 翼   C  翼の肩（ここから下が側面）
                       C     D  裾の角（ここから下が底）
                       │     E  中心線の下端。前では V 字の稜線
      E ─ 底 ─── D

  天蓋   … 運転台のふくらみ。中心の高さ zK から |y|^pK で落ちる山（KH 下で半幅 hK）を、甲板と幅 kK で滑らかにつなぐ。
  裾板   … 前台車の手前で、丸くすぼまる船体の下側から外へ張り出すスカートの板（SKIRT）。

どの量も d の滑らかな関数（sqrt(d) を変数にした 3 次スプライン）で、節点の値は写真から最小二乗で決めた（photo.py → shape.json）。
"""
import json
import os

import numpy as np
from scipy.interpolate import CubicSpline, RectBivariateSpline

# 係数の節点（先端からの距離 m）
_T = [0, .03, .12, .3, .6]
_R = [1.0, 1.6, 2.3, 3.0, 3.8, 4.6, 5.4, 6.2, 7.0, 7.8, 8.6, 9.5, 10.6]
_L = [0, .3, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.6]
KN = {
    "zO": _T + [1.0, 1.6, 2.3, 3.0, 3.8, 5.0, 6.5, 8.0, 9.2, 10.6],                 # 甲板の中心の高さ（天蓋の下では見えない）
    "zE": _T + [1.0, 1.6, 2.3, 3.2, 5.0, 10.6],                                    # 底の中心の高さ
    "yA": [0, .3, .6] + _R, "zA": _T + _R,                                         # 肩の稜線（yA, yB は yC に対する割合）
    "yB": [0, .3, .6] + _R, "zB": _T + _R,                                         # 谷
    "yC": _T + [1.0, 1.6, 2.3, 3.2, 4.4, 5.8, 7.2, 8.6, 10.6], "zC": _T + [1.0, 1.6, 2.3, 3.2, 4.4, 5.8, 7.2, 8.6, 10.6],   # 翼の肩
    "yD": [0, .3, .6, 1.0, 1.6, 2.4, 3.4, 5.0, 10.6], "zD": _T + [1.0, 1.6, 2.4, 3.4, 5.0, 10.6],                            # 裾の角（yD は yC に対する割合）
    "wO": [0, 1.0, 2.0, 3.0, 4.0, 5.0], "wE": [0, 1.0, 2.0, 3.0, 5.0],             # 丸めの幅 [m]: 中心の稜線（上・下）
    "wA": _L, "wB": _L, "wC": [0, .3, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 7.8, 8.6, 9.5, 10.6], "wD": [0, .3, 1.0, 2.0, 3.0, 5.0, 10.6],         # 丸めの幅 [m]
    "bO": _L, "bA": _L, "bB": _L, "bC": _L, "bD": [0, .3, 1.0, 2.0, 3.0, 5.0, 10.6],   # 辺のふくらみ（弦の長さに対する高さの割合、外が正）
    "zK": [2.0, 2.6, 3.2, 3.8, 4.4, 5.0, 5.6, 6.4, 7.2, 8.0, 9.0, 10.6],           # 天蓋の中心の高さ
    "hK": [2.0, 3.0, 3.7, 4.3, 4.9, 5.5, 6.1, 6.8, 7.6, 8.6, 10.6],                               # 天蓋の半幅（中心から KH 下がった所）
    "pK": [2.0, 3.5, 4.5, 5.5, 6.5, 8.0, 10.6],                                                   # 天蓋の指数
    "kK": [2.0, 4.0, 5.5, 7.0, 10.6],                                              # 天蓋の裾の丸みの大きさ
}
KH = .6             # 天蓋の半幅を測る深さ [m]
END = 10.6          # これより後ろは断面が一定（屋根の後端の盛り上がりを除く）
ZD, ZV = [0, .6, 2, 4, 6, 8, 10.6], [.74, .85, .98, 1.3, 1.62, 1.75, 1.8]     # 断面のまわりの角度を測る中心の高さ
SKIRT = np.array([(2.40, 1.06, .20, .62, .330), (2.55, 1.205, .305, .60, .300), (2.68, 1.355, .420, .56, .272), (2.84, 1.476, .560, .47, .240),
                  (3.01, 1.526, .665, .37, .215), (3.18, 1.547, .720, .29, .197), (3.45, 1.562, .740, .20, .178), (3.97, 1.572, .720, .13, .171),
                  (4.25, 1.574, .700, .12, .178), (4.70, 1.576, .690, .12, .215), (5.60, 1.574, .680, .15, .260), (6.60, 1.540, .620, .25, .300)])
RISE = (21.9, 23.5, .10)    # 屋根が 3,500 mm から 3,600 mm に上がる区間（公表値と側面写真）



def _step(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


# ---- 角の丸め: なめらかな山形 15/16 (1 - x^2)^2 で折れ線をぼかす（曲率まで連続につながる） ----
def _soft(x):
    """折れの両側を均す重み（0 → 1）"""
    x = np.clip(x, -1, 1)
    return .5 + .9375 * x * (1 - x * x * (2 / 3 - .2 * x * x))


def _ramp(x, w):
    """max(x, 0) を幅 ±w でぼかしたもの"""
    w = np.maximum(w, 1e-6)
    t = np.clip(x / w, -1, 1)
    u = t * t
    return w * (.15625 + .5 * t + .9375 * u * (.5 - u * (1 / 6 - u / 30))) + np.maximum(x - w, 0)


def _para(x, w):
    """max(x, 0)^2 / 2 を幅 ±w でぼかしたもの"""
    w = np.maximum(w, 1e-6)
    t = np.clip(x / w, -1, 1)
    u = t * t
    p = 1 / 28 + .15625 * t + .25 * u + .9375 * t * u * (1 / 6 - u * (1 / 30 - u / 210)) - _soft(t) / 14
    return np.where(x > w, .5 * x * x, w * w * p)


class Hull:
    def __init__(self, coef, skirt=False, grid=(300, 721)):
        """skirt = 裾板も足す（写真計測では、船体だけを解くので足さない）。grid = inside() で使う表の細かさ"""
        self.c = {k: np.asarray(v, float) for k, v in coef.items()}
        self.f = {}
        for k, kn in KN.items():
            tip = k[0] == "z" and k != "zK" or k == "yC"                      # 先端で 0 から sqrt(d) に比例して立ち上がる量
            self.f[k] = CubicSpline(np.sqrt(kn), self.c[k], bc_type=("not-a-knot" if tip else "natural", (1, 0.)))
        self.sk = [CubicSpline(SKIRT[:, 0], v) for v in SKIRT.T[1:]] if skirt else None
        self.zp = CubicSpline(ZD, ZV, bc_type=("natural", (1, 0.0)))
        self.grid, self._t = grid, None

    def par(self, k, d):
        d = np.clip(d, 0., END)
        kn = KN[k]
        v = self.f[k](np.sqrt(np.clip(d, kn[0], kn[-1])))
        if k == "zK":            # 天蓋は前方では船体の下に隠れる
            t = np.maximum(kn[0] - d, 0)
            v = v - t * float(self.f[k](np.sqrt(kn[0]), 1) / (2 * np.sqrt(kn[0]))) - .55 * t * t
        return v

    # ---- 断面 -----------------------------------------------------------------
    def polygon(self, d):
        """頂点 O, A, B, C, D, E (n, 6, 2)、丸めの幅 (n, 6)、辺のふくらみ (n, 5)、頂点までの長さ (n, 6)"""
        q = {k: self.par(k, d) for k in KN if k[1] != "K"}
        W, o = np.maximum(q["yC"], 1e-4), np.zeros(len(d))
        V = np.stack([np.stack([o, q["yA"] * W, q["yB"] * W, W, q["yD"] * W, o], 1), np.stack([q["zO"], q["zA"], q["zB"], q["zC"], q["zD"], q["zE"]], 1)], 2)
        L = np.maximum(np.linalg.norm(np.diff(V, axis=1), axis=2), 1e-4)
        s = np.concatenate([o[:, None], np.cumsum(L, 1)], 1)
        w = np.maximum(np.stack([q["wO"], q["wA"], q["wB"], q["wC"], q["wD"], q["wE"]], 1), 1e-4)
        m = np.minimum(s, s[:, -1:] - s)
        m[:, 0] = m[:, -1] = s[:, -1]
        x = w / (.92 * m)                                                       # 丸めが中心線を越えない
        return V, w / (1 + x ** 6) ** (1 / 6), np.stack([q["b" + a] for a in "OABCD"], 1), s

    def curve(self, d, n=300, at=None):
        """船体の断面の曲線 (len(d), n, 2)。中心の上端から下端まで。at = 頂点からの長さで決めた位置だけを求める"""
        V, w, b, s = self.polygon(d)
        L = np.diff(s, axis=1)
        T = np.diff(V, axis=1) / L[..., None]
        N = np.stack([-T[..., 1], T[..., 0]], 2)                                # 外向き（O → A → … と進む向きの左）
        k = 4 * b[..., None] * N
        a, e = T + k, T - k                                                     # 辺の始めと終わりの向き
        x = np.linspace(0, 1, n)[None] * s[:, -1:] if at is None else at(s)
        P = V[:, :1] + x[..., None] * (a[:, 0] * [1, -1])[:, None]
        J = np.concatenate([a[:, :1] * [0, 2], a[:, 1:] - e[:, :-1], e[:, -1:] * [0, -2]], 1)
        R = _ramp(x[..., None] - s[:, None], w[:, None])                        # (m, n, 6)
        P = P + np.einsum("mnk,mkc->mnc", R, J)
        p0 = w.copy()
        p0[:, 0] = p0[:, -1] = 1e-6
        Q = _para(x[..., None] - s[:, None], p0[:, None])
        return P + np.einsum("mnk,mkc->mnc", Q[..., :-1] - Q[..., 1:], -2 * k / L[..., None])

    def feature(self, k, d):
        """折れの線 A, B, C、壁の中央 W、天蓋の裾 K の点 (y, z)"""
        d = np.asarray(d, float)
        if k == "K":                                                            # 天蓋が甲板に沈む所（丸める前の交線）
            t = np.linspace(0, 1, 60)
            P = self.curve(d, at=lambda s: s[:, 1:2] * t)
            g = self.canopy(d, P[..., 0]) - P[..., 1]
            j = np.minimum(59 - np.argmax(g[:, ::-1] > 0, 1), 58)
            i = np.arange(len(d))
            f = np.clip(g[i, j] / np.where(g[i, j] - g[i, j + 1] > 1e-9, g[i, j] - g[i, j + 1], 1), 0, 1)[:, None]
            return np.where((g > 0).any(1)[:, None], P[i, j] * (1 - f) + P[i, j + 1] * f, P[:, 0])
        i = {"A": (1, 1), "B": (2, 2), "C": (3, 3), "D": (4, 4), "W": (1, 2)}[k]
        return self.curve(d, at=lambda s: .5 * (s[:, i[0]] + s[:, i[1]])[:, None])[:, 0]

    def canopy(self, d, y):
        """天蓋の高さ。y は (len(d), n)"""
        z, a, p = (self.par(k, d)[:, None] for k in ("zK", "hK", "pK"))
        return z - KH * ((np.sqrt(y * y + 1e-4) - 1e-2) / np.maximum(a, .2)) ** np.maximum(p, 1.2)

    def radius(self, d, psi, n=1200):
        """断面の中の点 (0, zp) から角度 psi（0 = 真上、π = 真下）の向きに測った、曲面までの距離 (len(d), len(psi))"""
        d = np.asarray(d, float)
        e, cz = np.clip(d, 1e-7, END), self.zp(np.clip(d, 0, END))
        P = self.curve(e, n)
        y = np.linspace(0, 1.75, 200) * np.maximum(self.par("hK", e), .2)[:, None]
        K = self.canopy(e, y) - cz[:, None]
        a = self.curve(e, at=lambda s: s[:, 1:2])[:, 0]
        cut = 1 - _step((psi - np.arctan2(a[:, 0], a[:, 1] - cz)[:, None] + .15) / .30)     # 天蓋は肩の稜線まで
        R, C = np.empty((len(d), len(psi))), np.empty((len(d), len(psi)))
        for i in range(len(d)):
            a, b = P[i, :, 0], P[i, :, 1] - cz[i]
            t = np.maximum.accumulate(np.arctan2(np.maximum(a, 0), b))
            t[-1] = np.pi
            R[i] = np.interp(psi, t, np.hypot(a, b))
            t, r = np.maximum.accumulate(np.arctan2(y[i], K[i])), np.hypot(y[i], K[i])
            C[i] = np.interp(psi, t, r) if K[i, 0] > 0 else -9.           # 断面の中心より下にあるうちは無いものとする
        k = np.maximum(self.par("kK", e), .02)[:, None]
        h = np.maximum(k - np.abs(R - C), 0) / k
        R = R + cut * (np.maximum(C - R, 0) + h ** 3 * k / 6)
        if self.sk:
            i = (d > SKIRT[0, 0] - .2) & (d < SKIRT[-1, 0] + .2)
            if i.any():
                t = self._skirt_radius(d[i], psi)
                h = np.maximum(.03 - np.abs(R[i] - t), 0) / .03                # 折れ目を少しだけ丸める
                R[i] = np.maximum(R[i], t) + h ** 3 * .03 / 6
        up = self.rise(d)
        if (up > 0).any():                                                     # 連結面側で屋根が 10 cm 高くなる
            for i in np.where(up > 0)[0]:
                a, b = R[i] * np.sin(psi), cz[i] + R[i] * np.cos(psi)
                b = b + up[i] * _step((b - 1.9) / 1.) - cz[i]
                R[i] = np.interp(psi, np.arctan2(a, b), np.hypot(a, b))
        return R

    @staticmethod
    def rise(d):
        return RISE[2] * _step((np.asarray(d, float) - RISE[0]) / (RISE[1] - RISE[0]))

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

    def _skirt_radius(self, d, psi):
        cz = self.zp(d)[:, None]
        D = np.repeat(d[:, None], len(psi), 1)
        a, b = np.zeros(D.shape), np.full(D.shape, 3.)
        for _ in range(26):
            m = .5 * (a + b)
            s = self.skirt(D, m * np.sin(psi), cz + m * np.cos(psi)) > 0
            a, b = np.where(s, m, a), np.where(s, b, m)
        return a

    # ---- 内側・外側（正 = 内側、おおよその距離 m） ----
    def inside(self, d, y, z):
        d, y, z = np.broadcast_arrays(np.asarray(d, float), np.abs(y), np.asarray(z, float))
        if self._t is None:
            u, t = np.linspace(0, np.sqrt(END), self.grid[0]), np.linspace(0, np.pi, self.grid[1])
            R = self.radius(u * u, t, int(1.4 * self.grid[1]))
            R[0] = 0.
            g = np.gradient(R, t, axis=1)
            c = R / np.sqrt(R * R + g * g + 1e-12)                              # 半径の差 → 面までの距離
            c[0] = c[1]                                                         # 先端は 1 点につぶれている
            self._t = RectBivariateSpline(u, t, R), RectBivariateSpline(u, t, c, kx=1, ky=1)
        up = self.rise(d)
        if (up > 0).any():
            b = z
            for _ in range(4):
                b = z - up * _step((b - 1.9) / 1.)
            z = b
        e = np.clip(d, 0, END)
        x, t = z - self.zp(e), np.sqrt(e)
        a = np.arctan2(y, x)
        s = (self._t[0].ev(t, a) - np.hypot(y, x)) * self._t[1].ev(t, a)
        return np.where(d < 0, np.minimum(s, d), s)


def section(h, d, n=97, rays=1441):
    """距離 d の左半分の断面 [(y, z)]。中心の上端から中心の下端まで、弧長で等分"""
    d = np.atleast_1d(np.asarray(d, float))
    th = np.linspace(0, np.pi, rays)
    R, cz = h.radius(d, th, 2 * rays), h.zp(np.clip(d, 0, END))[:, None]
    Y, Z = R * np.sin(th), cz + R * np.cos(th)
    s = np.concatenate([np.zeros((len(d), 1)), np.cumsum(np.hypot(np.diff(Y), np.diff(Z)), 1)], 1)
    out = np.empty((len(d), n, 2))
    for i in range(len(d)):
        t = np.linspace(0, s[i, -1], n)
        out[i, :, 0] = np.interp(t, s[i], Y[i])
        out[i, :, 1] = np.interp(t, s[i], Z[i])
    out[:, [0, -1], 0] = 0.
    return out


def load(path=None, skirt=True, grid=(300, 721)):
    path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "shape.json")
    with open(path) as f:
        j = json.load(f)
    return Hull(j["coef"], skirt, grid)
