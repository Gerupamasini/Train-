"""E5 系・E6 系の先頭車の外板の形を式で表す（numpy / scipy だけで動く。bpy は使わない）。

座標: d = 先端からの距離（後ろ向きが正）、y = 左が正、z = レール上面から上 [m]。

断面は 5 つの立体を、滑らかな最大値でつないだもの:
  筒     … 鼻先から運転台の下まで続く「くちばし」。上半分と下半分で丸みが違い、両脇はレモンのように少しとがる。
  すそ   … 筒の下の、前へ突き出した唇。中央に切り欠きがあり、後ろで張り出しにつながる。
  張り出し … 筒の両脇から白く現れ、すぐ全幅まで広がって床下カバーへ続く低い箱。
  上体   … 運転台の両脇で低く細く始まり、後ろへ行くほど広く高くなって客室の断面になる箱。
  天蓋   … 前面窓を載せた運転台のふくらみ。中心の高さ Zc から |y|^pc で落ちる山。
筒と張り出しのつなぎ目が側面の S 字の谷に、張り出しと上体のつなぎ目がその後ろの浅い段になる。
すその奥の排障器はこの面に含めず、details.py で別に作る。

各係数は d の滑らかな関数で、節点 (knots) と値 (coef) は形式ごとの shape.json にある。値は写真から最小二乗で決めた（photo.py）。
"""
import json
import os

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator

SQ = {"WA", "TA", "BA", "zA"}                   # 先端で急に変わる係数。sqrt(d) を変数にして補間する
MONO = {"Wb", "Bb", "Tb", "Ws", "Bs"}
QU, QL = 2.25, 2.2                              # 車体の肩・裾の丸みの指数（2 = 円弧）
EDGE = .045                                     # 筒の両脇の丸み [m]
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


def _sup(u, w, a, b):
    """u^a + w^b = 1 の曲線まで、中心から何倍すれば届くか"""
    u, w = np.maximum(u, 1e-6), np.maximum(w, 1e-6)
    t = 1 / np.maximum(np.hypot(u, w), 1e-6)
    for _ in range(7):
        p, q = (u * t) ** a, (w * t) ** b
        t = t * np.exp(np.clip(-np.log(p + q) * (p + q) / (a * p + b * q), -.7, .7))
    return t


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
                self.f[n] = PchipInterpolator(kn, v) if n in MONO else CubicSpline(kn, v, bc_type=("natural", (1, 0.0)))

    def par(self, n, d):
        kn = self.k[n]
        x = np.clip(d, kn[0], kn[-1])
        v = self.f[n](np.sqrt(x) if n in SQ and len(kn) > 1 else x)
        if n in ("Zc", "Tu"):                               # 天蓋と上体は、前方では筒の下に隠れる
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
        h = np.sqrt(dz * dz + EDGE ** 2) - EDGE                # 両脇のとがりは、ごく小さく丸める
        t = _sup(y / W, h / (np.sqrt(H * H + EDGE ** 2) - EDGE), np.where(up, q["nu"], q["nl"]), np.where(up, q["mu"], q["ml"]))
        r = np.hypot(y, dz)
        m = np.minimum(W, H)
        return np.where(r < 1e-3, m, np.minimum(r * (t - 1), m))

    @staticmethod
    def box(y, z, W, T, B, zw, ln, cr, r, n):
        """角の丸い箱の内側。W = 高さ zw での半幅、T / B = 上端 / 下端、ln = 上へ行くほど内へ倒れる量、cr = 屋根の丸み、r = (肩の横, 肩の縦, 裾の横, 裾の縦) の丸み"""
        up = z >= zw
        t = np.clip((z - zw) / np.maximum(T - zw, 1e-2), 0, 1.3)
        side = W - ln * t * t
        H = np.maximum(np.where(up, T - cr * (y / np.maximum(W, 1e-2)) ** 2 - zw, zw - B), 1e-2)
        W = np.maximum(W, 1e-3)
        ry = W * _cap(np.where(up, r[0], r[2]) / W)
        rz = H * _cap(np.where(up, r[1], r[3]) / H)
        n = np.where(up, n[0], n[1])
        ds, dt = side - y, H - np.abs(z - zw)
        a, b = np.maximum(1 - ds / ry, 0) ** n, np.maximum(1 - dt / rz, 0) ** n
        r = np.where(a + b > 0, (a * ry + b * rz) / np.maximum(a + b, 1e-12), np.minimum(ry, rz))
        return (1 - (a + b) ** (1 / n)) * r

    def inside(self, d, y, z, q=None):
        """正 = 車体の内側。境界の近くでは、おおよその距離 [m]"""
        d, y, z = np.broadcast_arrays(np.asarray(d, float), np.abs(y), z)
        q = q or self.params(np.clip(d, 0, self.end))
        s = self.tube(q, y, z)
        # すそ
        nw = q["wn"]
        B = q["Bs"] + q["hn"] * np.exp(-(y / nw) ** 4) * (1 - _step((d - q["dn"]) / .8)) + .05 * y ** 4 * (1 - _step((d - 1.8) / 2))
        w = q["Ws"] - .45 * smax(.55 - z, -.25, .35) - .8 * np.maximum(z - .80, 0) ** 2      # 下へ行くほど細い。上は筒の中へ消える
        t = -smax(y - w, (q["ds"] + .62 * y * y - d) * .8, .32)
        g = np.minimum(z - B, q["zA"] - .15 - z)
        s = smax(s, -smax(-t, -g, q["kw"]), q["ks"])
        # 張り出し
        lo = self.box(y, z, q["Wb"], q["Tb"], q["Bb"], q["zb"], q["lb"], .05, (q["ry"], q["rz"], q["gy"], q["gz"]), (q["nf"], q["ng"]))
        s = smax(s, lo - 1.2 * np.maximum(self.k["Wb"][0] + .5 - d, 0) ** 2, q["kb"])
        # 上体
        hi = self.box(y, z, q["Wu"], q["Tu"], q["Bb"], q["zb"], q["ln"], q["cr"], (q["fy"], q["fz"], .3, .5), (QU, QL))
        s = smax(s, hi - .8 * np.maximum(self.k["Wu"][0] + .4 - d, 0) ** 2, q["ku"])
        # 天蓋。上面だけに効き、車体の幅から出ない
        c = q["Zc"] - q["ac"] * (np.sqrt(y * y + 1e-4) - 1e-2) ** q["pc"] - z
        c = np.minimum(np.minimum(c, z - q["zA"]) * .8, np.maximum(q["Wu"], q["WA"]) - .12 - y)
        s = smax(s, c, q["kc"])
        # 全幅（公表値）で頭打ちにする。重なった箱の境のふくらみを取る
        s = -smax(-s, y - self.c["Wb"][-1], .02)
        # 床下カバー: 折れる高さ、内倒れ、折れ目の丸み、効き始める d と効ききる d
        z0, k, e, d0, d1 = self.panel
        u, f = z0 - z, _step((np.minimum(d, self.end) - d0) / (d1 - d0))
        p = np.maximum(q["Wb"], q["Wu"]) - y - k * f * .5 * (u + np.sqrt(u * u + e * e))
        s = np.where(f > 0, -smax(-s, -p, .04 * f * np.clip(u / .1, 0, 1)), s)
        return np.where(d < 0, np.minimum(s, d), s)

    def ridge(self, d):
        """上体の肩の稜線 (|y|, z)。角の丸みの真ん中"""
        W, T, zb, ln, cr, ry, rz = (self.par(n, d) for n in ("Wu", "Tu", "zb", "ln", "cr", "fy", "fz"))
        c = 1 - .5 ** (1 / QU)
        return W - ln - ry * c, T - cr * .8 - np.minimum(rz, T - zb) * c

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
