"""先頭形状の写真計測（numpy / scipy だけで動く。bpy は使わない）。

  python3 blender/n700a/photo.py            photos.json の解で、写真ごとの誤差を表示する
  python3 blender/n700a/photo.py --solve    もう一度解き直して photos.json と shape.json を書き直す（約 1 分）
  python3 blender/n700a/photo.py --holdout [写真 ...]    一つ抜き検証。写真を 1 枚ずつ外して解き直し、
                                                        外した写真とのずれと、曲面の動きを表示する（全部で 15〜30 分）

9 枚の写真（photos.json。P01〜P12 と、真横の S1）で読み取った点と線（photos.json）に合うように、次の未知数を同時に最小二乗で決める。
  - hull.py の曲面の係数と、補正の格子点の値
  - 白と灰色の境の高さ、連結器カバーの継ぎ目 2 本、青帯の上端・下端の高さ
  - 写真ごとのカメラ（焦点距離、向き、位置、樽形の歪み）と、前照灯・窓・扉などの角の位置
真横の写真 S1 は列車を流し撮りした合成画像で、横は正投影・縦は透視なので、別の式で扱う。

座標: d = 先端からの距離（後ろが正）、y = 左、z = レール上面から [m]。カメラの x は -d。
線の種類:
  S = 輪郭（曲面が視線に接する。box があるときは、その d の範囲だけで接する所を探す）
  R = 車体に映った空と、その下の暗い景色との境（反射の向きの仰角が、写真ごとに一定）
      （仰角は 5° ほどしかそろわない。外れ値に強い重みなので、面の向きの目安として効く程度）
  G = 白と灰色の境   H1 / H2 = 外側・内側の継ぎ目   M = 中心の稜線（y = 0）   BU / BL = 青帯の上端・下端
"""
import json
import multiprocessing as mp
import os
import sys

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.spatial.transform import Rotation

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hull                             # noqa: E402
from hull import CA, CD, KN, Hull       # noqa: E402

FILE = os.path.join(HERE, "photos.json")
OUT = os.environ.get("N700A_SHAPE_OUT", HERE)     # 書き出し先（試しに解くときに変える）
PH = json.load(open(FILE, encoding="utf-8"))
CAMS = [k for k in PH["photos"] if k != "S1"]
NAMES, CTR, OFF = PH["names"], set(PH["centre"]), set(PH["off_skin"])
GK, BU, BL = (np.array(PH[k]) for k in ("grey_knots", "band_top_knots", "band_bottom_knots"))
START = {k: np.array(v) for k, v in PH["start"].items()}
CURVES = [(n, c["type"], c["photo"], np.array(c["pts"], float), c.get("box"), c.get("weight", 1.)) for n, c in PH["curves"].items()]
HALF = 1.68                             # 車体の半幅（公表の全幅 3,360 mm）

# 未知数の並び: 曲面、補正、灰色の境、継ぎ目 2 本、帯、S1、カメラ 8 個ずつ、点
FIX = {("W", 0), ("Hu", 0), ("Hl", 0), ("cu", 0), ("cl", 0), ("cu", len(KN["cu"]) - 1), ("cl", len(KN["cl"]) - 1)}
COEF = [(k, i) for k in KN for i in range(len(KN[k])) if (k, i) not in FIX]
nS, nA, nD, nG = len(COEF), len(CA), len(CD) - 1, len(GK)
iK = nS
iG = iK + nD * nA
iH = iG + nG
iB = iH + 8
iR = iB + len(BU) + len(BL)
RIM = np.array(PH.get("rim", [])).reshape(-1, 3)                 # 前面窓の外周。写真 7 枚の輪郭から三角測量した点
RP = sorted({c[2] for c in CURVES if c[1] == "R"})                 # 反射の境を読んだ写真
iL = iR + len(RP)
iC = iL + 7
iP = iC + 8 * len(CAMS)
iX = iP + 3 * len(NAMES)
SOFT = ("prior", "eq", "skin", "ctr", "datum", "scale", "rough", "flow", "fair", "rim")   # 写真の線・点ではない条件


def shape(x):
    c = {k: np.zeros(len(KN[k])) for k in KN}
    for v, (k, i) in zip(x[:nS], COEF):
        c[k][i] = v
    return Hull(c, np.r_[np.zeros((1, nA)), x[iK:iG].reshape(nD, nA)])


def cam(x, k):
    if k == "S1":
        return x[iL:iL + 7]
    i = iC + 8 * CAMS.index(k)
    return x[i:i + 8]


def F(h, p):
    return h.inside(p[..., 0], p[..., 1], p[..., 2])


# ---- カメラ ---------------------------------------------------------------------
def rays(k, c, uv):
    """画素 → 視線の始点・向き (d, y, z) と、1 m が何画素かを出すための係数"""
    n = len(uv)
    if k == "S1":
        s, t0, K, zc, D, v0, q2 = c
        m = (v0 - uv[:, 1]) / K
        m = m + q2 * m ** 2 + 2 * q2 * q2 * m ** 3
        return np.c_[(uv[:, 0] - t0) * s, np.full(n, D + HALF), np.full(n, zc)], np.c_[np.zeros(n), -np.ones(n), m], K
    w, h = PH["photos"][k]["size"]
    R = Rotation.from_rotvec(c[1:4]).as_matrix()
    p = (uv - [w / 2, h / 2]) / np.exp(c[0])
    p = p * (1 + c[7] * (p * p).sum(1))[:, None]
    q = np.c_[p, np.ones(n)] @ R
    return np.repeat(c[4:7][None], n, 0) * [-1, 1, 1], q * [-1, 1, 1], np.exp(c[0])


def project(c, size, X):
    """点 (d, y, z) → 画素"""
    R = Rotation.from_rotvec(c[1:4]).as_matrix()
    q = (np.asarray(X, float) * [-1, 1, 1] - c[4:7]) @ R.T
    p = q[:, :2] / q[:, 2:]
    r2 = (p * p).sum(1)[:, None]
    return np.exp(c[0]) * p * (1 - c[7] * r2 + 3 * (c[7] * r2) ** 2) + np.array(size) / 2


def side_project(c, X):
    s, t0, K, zc, D, v0, q2 = c
    m = (X[:, 2] - zc) / (D + HALF - X[:, 1])
    return np.c_[t0 + X[:, 0] / s, v0 - K * (m - q2 * m * m)]


def pixels(x, k, X):
    return side_project(cam(x, k), X) if k == "S1" else project(cam(x, k), PH["photos"][k]["size"], X)


def clip(o, r, lo, hi):
    q = np.where(abs(r) < 1e-9, 1e-9, r)
    a, b = (np.array(lo) - o) / q, (np.array(hi) - o) / q
    return np.minimum(a, b).max(1), np.maximum(a, b).min(1)


def grad(h, X, e=1e-3):
    return np.stack([F(h, X + e * v) - F(h, X - e * v) for v in np.eye(3)], -1) / (2 * e)


def march(x):
    """視線ごとに、曲面に最も近い点（輪郭）または最初に当たる点を求める"""
    h, st = shape(x), {}
    for n, typ, k, p, box, _ in CURVES:
        o, r, _ = rays(k, cam(x, k), p)
        lo, hi = (-.4, -1.95, .05), (box or [0, 26.])[1]
        t0, t1 = clip(o, r, (box[0] if box else -.4, *lo[1:]), (hi, 1.95, 3.85))
        t1 = np.maximum(t1, t0 + 1e-3)
        N = 160 if typ == "S" else 200
        T = t0[:, None] + (t1 - t0)[:, None] * np.linspace(0, 1, N)[None]
        V = F(h, o[:, None] + r[:, None] * T[..., None])
        i = np.arange(len(p))
        if typ == "S":
            j = V.argmax(1)
            if box:                     # 手前の面だけを見る: 近い側から最初の山
                up = np.c_[V[:, 1:] < V[:, :-1], np.ones(len(p), bool)] & (V > -.25)
                j = np.where(up.any(1), up.argmax(1), j)
            w, t = (t1 - t0) / (N - 1), T[i, j]
            for _ in range(3):
                TT = t[:, None] + w[:, None] * np.linspace(-1, 1, 13)[None]
                t = TT[i, F(h, o[:, None] + r[:, None] * TT[..., None]).argmax(1)]
                w = w / 6
            G = np.linalg.norm(grad(h, o + r * t[:, None]), axis=1)
            st[n] = (t, np.clip(G, .3, 6))
        else:
            pos = V > 0
            j = pos.argmax(1)
            ok = pos.any(1) & (j > 0)
            a, b = T[i, np.maximum(j - 1, 0)], T[i, j]
            for _ in range(26):
                m = .5 * (a + b)
                s = F(h, o + r * m[:, None]) > 0
                a, b = np.where(s, a, m), np.where(s, m, b)
            st[n] = (np.where(ok, b, np.nan), ok)
    return st


# ---- 誤差 -----------------------------------------------------------------------
def seam(q, y, z):
    """継ぎ目の d（z と |y| の式）"""
    return q[0] + q[1] * (z - 1.2) + q[2] * (z - 1.2) ** 2 + q[3] * y * y


def grey(x):
    return CubicSpline(np.sqrt(GK), x[iG:iG + nG], bc_type=("natural", (1, 0.)))


def band(x, typ):
    k, i = (BU, iB) if typ == "BU" else (BL, iB + len(BU))
    f = CubicSpline(k, x[i:i + len(k)], bc_type=("not-a-knot", (1, 0.)))
    return lambda d: f(np.clip(d, k[0] - .3, k[-1]))


def residual(x, st, only=None):
    """[(名前, 誤差)]。写真の線と点は画素、そのほかは許容値で割った値"""
    h, gr, out = shape(x), grey(x), []
    use = [c for c in CURVES if only is None or (only != "P" and (only == "shape" or (only == "line" and c[1] not in "SM") or only == c[2]))]
    # 全部の線の視線をつないで、曲面の計算を一度で済ませる
    ray = {k: rays(k, cam(x, k), np.concatenate([c[3] for c in use if c[2] == k])) for k in {c[2] for c in use}}
    pos, B = dict.fromkeys(ray, 0), []
    for n, typ, k, p, _, wt in use:
        i = slice(pos[k], pos[k] + len(p))
        pos[k] = i.stop
        B.append((ray[k][0][i], ray[k][1][i], ray[k][2]))
    if use:
        o, r = (np.concatenate([b[i] for b in B]) for i in (0, 1))
        t, ok = (np.concatenate([st[c[0]][i] for c in use]) for i in (0, 1))
        sil = np.concatenate([np.full(len(c[3]), c[1] == "S") for c in use])
        t = np.where(sil | (ok > 0), t, 1.)
        L = np.linalg.norm(r, axis=1)
        X, m = o + r * t[:, None], ~sil
        eps, v0 = (2e-4 / L[m])[:, None], F(h, X)
        g = (F(h, X[m] + r[m] * eps) - F(h, X[m] - r[m] * eps)) / (2 * eps[:, 0])
        t[m] -= v0[m] / np.where(abs(g) < .02 * L[m], .02 * L[m] * np.sign(g + 1e-12), g)
        X[m] = o[m] + r[m] * t[m, None]
    j = 0
    for (n, typ, k, p, _, wt), (_, _, f) in zip(use, B):
        i = slice(j, j + len(p))
        j = i.stop
        Y, ppm = X[i], f / t[i]
        if typ == "S":
            e = v0[i] / ok[i] * ppm
        elif typ == "M":
            e = Y[:, 1] * ppm
        elif typ == "G":
            e = (Y[:, 2] - gr(np.sqrt(np.clip(Y[:, 0], 0, GK[-1])))) * ppm
        elif typ == "R":
            N, v = grad(h, Y), r[i] / L[i, None]
            N = N / np.linalg.norm(N, axis=1)[:, None]
            e = (np.degrees(np.arcsin(np.clip((v - 2 * (v * N).sum(1)[:, None] * N)[:, 2], -1, 1))) - x[iR + RP.index(k)]) / 1.2
        elif typ in ("BU", "BL"):
            e = (Y[:, 2] - band(x, typ)(Y[:, 0])) * ppm
        else:
            e = (Y[:, 0] - seam(x[iH + 4 * (typ == "H2"):], Y[:, 1], Y[:, 2])) * np.minimum(ppm, 300) * .7
        if typ != "S":
            e = np.where(ok[i] > 0, e, 0)
        out.append((n, e * PH["photos"][k]["weight"] * wt))
    if only == "line":
        return out
    # 前照灯・窓・扉などの角
    P, ix = x[iP:iX].reshape(-1, 3), {n: i for i, n in enumerate(NAMES)}

    def pt(key):
        n, s = key.split(".")
        q = P[ix[n]].copy()
        q[1] = {"R": -q[1], "C": 0}.get(s, q[1])
        return q
    PW = PH["point_weight"]
    for k in [*CAMS, "S1"]:
        if only not in (None, "P", k):
            continue
        obs, ph = PH["points"][k], PH["photos"][k]
        w = np.array([PW.get(a.split(".")[0], 1.) for a in obs]) * ph["weight"] * ph.get("points", 1.)
        out.append(("pt" + k, ((pixels(x, k, np.array([pt(a) for a in obs])) - np.array(list(obs.values()), float)) * w[:, None]).ravel()))
        c = cam(x, k)
        if k != "S1":
            out.append(("lens" + k, np.array([c[7] / .06])))
    # レール（高さ 0）
    for n, (k, y0, uv) in PH["rails"].items():
        if only in (None, k):
            A = pixels(x, k, np.array([[2., y0, 0], [9., y0, 0]]))
            t = (A[1] - A[0]) / np.linalg.norm(A[1] - A[0])
            w = np.array(uv, float) - A[0]
            out.append(("rail" + n, (w[:, 0] * t[1] - w[:, 1] * t[0]) * .35 * PH["photos"][k].get("points", 1.)))
    if only in (None, "S1"):
        c = cam(x, "S1")
        out.append(("scale", np.array([(c[0] - PH["side_scale"]) / 2e-5, (c[1] - 119.7) / .3, c[6] / .15, (c[4] - 40) / 30])))
    if only in CAMS or only == "S1":
        return out
    # 角の点は曲面の上、扉の窓の上下は同じ d
    Q = P.copy()
    for n in CTR:
        Q[ix[n], 1] = 0
    out.append(("skin", F(h, Q) * np.array([0 if n in OFF else 150. for n in NAMES])))
    out.append(("ctr", np.array([P[ix[n], 1] for n in sorted(CTR, key=NAMES.index)]) * 100))
    eq = [(P[ix[a + "t"]][0] - P[ix[a + "b"]][0]) / .01 for a in ("CW", "PW")]
    for n, i in (("OG", 0), ("IG", 4), ("SO", 0), ("SI", 4)):
        q = P[ix[n]]
        eq.append((q[0] - seam(x[iH + i:], q[1], q[2])) / .02)
        if n[1] == "G":
            eq.append((q[2] - gr(np.sqrt(max(q[0], 0)))) / .005)
    eq.append((P[ix["C0"]][2] - gr(0)) / .005)
    out.append(("eq", np.array(eq)))
    if only == "P":
        return out
    out.append(("prior", prior(h, x)))
    out.append(("rough", rough(h.C)))
    out.append(("flow", flow(h)))
    out.append(("fair", fair(h)))
    if len(RIM):
        out.append(("rim", F(h, RIM) / .012))                                 # 前面窓の縁（3 次元）は曲面の上
    return out


def rough(C):
    """補正は小さく、滑らかに"""
    u = np.sqrt(CD) * 5
    a = np.diff(np.diff(C, axis=0) / np.diff(u)[:, None], axis=0)
    E = np.c_[C[:, 1:2], C, C[:, -2:-1]]
    s = .07 * np.minimum(CD[1:, None] / 1.0, 1) ** 1.2                           # 先端では小さく
    return np.concatenate([(C[1:] / s).ravel(), (a / .08).ravel(), (np.diff(E, 2, axis=1)[1:] / s / .6).ravel()])


FLOW = .012     # その許容値 [m]
FD, FZ = np.meshgrid(np.arange(3.5, 10.6, .5), np.array([.5, .7, .9, 1.1, 1.3, 1.5, 1.7, 1.9, 2.1, 2.3, 2.5]), indexing="ij")


def flow(h):
    """側面が前後方向に波打たない（同じ高さで見た半幅の、0.5 m おきの 3 階差分を小さく）。横が開いた所だけ見る"""
    a, b = np.full(FD.size, .3), np.full(FD.size, 2.)
    q = h.params(FD.ravel())
    f = lambda y: h.inside(FD.ravel(), y, FZ.ravel(), q)
    ok = (f(a) > 0) & (FZ.ravel() < q["zw"] + q["Hu"] - .5 * q["fz"])
    for _ in range(9):
        m = .5 * (a + b)
        s = f(m) > 0
        a, b = np.where(s, m, a), np.where(s, b, m)
    for _ in range(2):                                                          # 割線法で仕上げ
        m = .5 * (a + b)
        m = m + f(m) * 1e-3 / np.maximum(f(m - 5e-4) - f(m + 5e-4), 1e-4)
        a = b = m
    Y, w = m.reshape(FD.shape), ok.reshape(FD.shape)
    w = w[:-3] & w[1:-2] & w[2:-1] & w[3:]
    return (np.diff(Y, 3, axis=0) * w / FLOW).ravel()


FAIR = (.014, .030)     # 前後方向・まわり方向の許容値 [m]
RD, RA = np.meshgrid(np.arange(1.0, 10.7, .4), np.radians(np.arange(0, 121, 7.5)), indexing="ij")


def radius(h, D, A):
    """中心 zp(d) から角度 A の向きに測った、曲面までの距離"""
    d, sy, sz, zc = D.ravel(), np.sin(A).ravel(), np.cos(A).ravel(), h.zp(D.ravel())
    q = h.params(d)
    f = lambda r: h.inside(d, r * sy, zc + r * sz, q)
    a, b = np.full(d.size, .05), np.full(d.size, 2.6)
    for _ in range(10):
        m = .5 * (a + b)
        s = f(m) > 0
        a, b = np.where(s, m, a), np.where(s, b, m)
    m = .5 * (a + b)
    for _ in range(3):
        m = m + np.clip(f(m) * 1e-3 / np.maximum(f(m - 5e-4) - f(m + 5e-4), 2e-4), -.005, .005)
    return m.reshape(D.shape)


def fair(h):
    """面が細かく波打たない（中心から測った半径の 3 階差分を、前後方向とまわり方向で小さく）。
    写真の線が通らない所で、補正がでこぼこを作るのを防ぐ"""
    R = radius(h, RD, RA)
    a = np.diff(R, 3, axis=0) / FAIR[0]
    b = np.diff(np.c_[R[:, 2:0:-1], R], 3, axis=1) / FAIR[1]
    w = np.clip((9.4 - RD[:, :1]) / 2, 0, 1) * np.clip((RD[:, :1] - 1.6) / 1, 0, 1)      # 箱形の車体と鼻先の稜線には角がある
    return np.concatenate([a.ravel(), (b * w).ravel()])


def prior(h, x):
    """公表寸法（全幅 3.36 m、先頭側の車体高 3.50 m）と、係数が d に対して滑らかに変わる条件"""
    c, e = h.c, np.array([10.6, 13.])
    T = lambda y, z: F(h, np.stack([e, e * 0 + y, e * 0 + z], 1))
    pr = [*(T(0, 3.5) / .004), *(T(HALF, c["zw"][-1]) / .002), (c["zw"][-1] - 1.55) / .2, (c["ln"][-1] - .06) / .05, (c["cr"][-1] - .12) / .04]
    lam = dict(W=.03, zw=.04, Hu=.06, Hl=.05, fy=.08, fz=.08, cr=.03, ln=.02, gy=.15, gz=.15, cu=.05, cl=.05, Zc=.08, ac=.3, pc=.4, kv=.08)
    for k in KN:
        xk = np.sqrt(KN[k]) if k in hull.SQ else np.array(KN[k], float)
        pr += list(np.diff(np.diff(c[k]) / np.diff(xk) * (xk[-1] - xk[0]) / len(xk)) / lam[k] * .5)
    for k, sg in PH["prior_width"].items():
        pr += list((c[k] - START[k]) / sg)
    for k in ("fy", "fz", "gy", "gz"):
        pr += list(np.maximum(.08 - c[k], 0) / .01)
    for k in ("cu", "cl", "cr"):
        pr += list(np.maximum(-c[k], 0) / .005)
    pr += list(np.minimum(np.diff(c["W"]), 0) / .004)                            # 幅は後ろへ向かって狭くならない
    dd, zz = np.meshgrid([6.5, 7.2, 8., 8.8, 9.6], [.7, .9, 1.1, 1.3, 1.5])
    pr += list(np.maximum(F(h, np.stack([dd, dd * 0 + HALF + .002, zz], -1).reshape(-1, 3)), 0) / .004)   # 全幅 3.36 m を超えない
    pr += list(np.diff(np.diff(x[iG:iG + nG]) / np.diff(np.sqrt(GK))) / .15)
    for k, a in ((BU, x[iB:iB + len(BU)]), (BL, x[iB + len(BU):iR])):
        pr += list(np.diff(np.diff(a) / np.diff(k)) / .15)
    pr += list(x[[iH + 2, iH + 3, iH + 6, iH + 7]] / .1)
    q = h.params(np.array([4., 6., 8., 10.6]))                                   # 床下（写真の外）の底の高さ
    pr += list((q["zw"] - q["Hl"] - .22) / .02)
    return np.array(pr)


# ---- 最小二乗（Levenberg–Marquardt、外れ値に強い重み） ------------------------------------
def kind(j):
    if j < iG:
        return "shape"
    if j < iL:
        return None if j >= iG and j < iB else "line"
    if j < iC:
        return "S1"
    if j < iP:
        return CAMS[(j - iC) // 8]
    return "P"


def _columns(a):
    x, st, js, hs, r0, off = a
    res = []
    for j in js:
        y = x.copy()
        y[j] += hs[j]
        res.append((j, [(off[n], (e - r0[off[n]:off[n] + len(e)]) / hs[j]) for n, e in residual(y, st, kind(j))]))
    return res


def _trial(x):
    try:
        s = march(x)
        return s, residual(x, s)
    except (ValueError, FloatingPointError, np.linalg.LinAlgError):
        return None


def solve(x, pool, it=15, mu=1e-3, tol=2e-3, free=None):
    vec = lambda L: np.concatenate([e for _, e in L])
    hs = np.full(len(x), 1e-4)
    for i in range(len(CAMS)):
        hs[iC + 8 * i + 1:iC + 8 * i + 4], hs[iC + 8 * i + 4:iC + 8 * i + 8] = 1e-5, 1e-3
    hs[iR:iL] = 1e-3
    hs[iL:iL + 7] = [1e-7, 1e-3, 1e-1, 1e-3, 1e-2, 1e-2, 1e-3]
    js = np.arange(len(x)) if free is None else np.asarray(free)
    st, L = _trial(x)
    r, off, o = vec(L), {}, 0
    for n, e in L:
        off[n] = o
        o += len(e)
    soft = np.concatenate([np.full(len(e), n in SOFT or n.startswith("lens")) for n, e in L])
    cost = lambda r: np.sum(np.where(soft, r * r, 8 * (np.sqrt(1 + r * r / 4) - 1)))
    c0 = cost(r)
    print(f"  始め: {c0:.0f}", flush=True)
    slow = 0
    for q in range(it):
        J = np.zeros((len(r), len(x)))
        for block in pool.imap_unordered(_columns, [(x, st, js[i::24], hs, r, off) for i in range(24)]):
            for j, cj in block:
                for o, e in cj:
                    J[o:o + len(e), j] = e
        J = J[:, js]
        w = np.where(soft, 1., (1 + r * r / 4) ** -.25)
        Jw, rw = J * w[:, None], r * w
        A, g = Jw.T @ Jw, Jw.T @ rw
        D = np.diag(np.diag(A) + 1e-9)
        cand = [mu * f for f in (.1, 1, 10, 100)]
        while True:
            xs = []
            for m in cand:
                y = x.copy()
                y[js] -= np.linalg.solve(A + D * m, g)
                xs.append(y)
            T = pool.map(_trial, xs)
            cs = [cost(vec(t[1])) if t and np.isfinite(vec(t[1])).all() else np.inf for t in T]
            b = int(np.argmin(cs))
            if cs[b] < c0 or cand[0] > 1e8:
                break
            cand = [c * 1e3 for c in cand]
        if cs[b] >= c0:
            break
        gain = (c0 - cs[b]) / c0
        x, (st, L), c0, mu = xs[b], T[b], cs[b], max(cand[b], 1e-8)
        r = vec(L)
        print(f"  {q}: {c0:.1f}", flush=True)
        slow = slow + 1 if gain < tol else 0
        if slow == 3:                               # 歩幅が小さく抑えられただけのことがあるので、3 回続いたら終わる
            break
    return x


# ---- 一つ抜き検証 ----------------------------------------------------------------
class Serial:
    """mp.Pool の代わりに、その場で計算する（検証は写真ごとに並列にするため）"""
    imap_unordered = map = staticmethod(lambda f, a: [f(v) for v in a])


def holdout(k):
    """写真 k の線と点をすべて外して解き、その曲面のまま k のカメラだけを合わせる。
    前面窓の縁の三角測量（RIM）は k も使って求めた点なので、検証では使わない。
    戻り値: k の輪郭・灰色の境・継ぎ目のずれ [画素]、倍率、曲面の動き [mm]（先端から 1〜10 m の中央値、95 %、最大）"""
    global CURVES, RIM
    x0, ph, everything = np.array(PH["solution"]), PH["photos"][k], (CURVES, RIM)
    w0, RIM = ph["weight"], RIM[:0]
    ph["weight"], ph["points"] = 0., 0.
    keep = sys.stdout
    with open(os.devnull, "w") as sys.stdout:
        x = solve(x0, Serial, it=14, tol=1e-5)
    sys.stdout = keep
    ph["weight"], ph["points"] = w0, 1.
    CURVES = [c for c in CURVES if c[2] == k]
    seen = {a.split(".")[0] for j, v in PH["points"].items() if j != k for a in v}         # ほかの写真にも写っている点だけを使う
    pts = PH["points"][k]
    PH["points"][k] = {a: v for a, v in pts.items() if a.split(".")[0] in seen}
    i0, m = (iL, 7) if k == "S1" else (iC + 8 * CAMS.index(k), 8)
    hs = [1e-7, 1e-3, 1e-1, 1e-3, 1e-2, 1e-2, 1e-3] if k == "S1" else [1e-4, 1e-5, 1e-5, 1e-5, 1e-3, 1e-3, 1e-3, 1e-3]
    vec = lambda y, st: np.concatenate([e for _, e in residual(y, st, k)])
    rob = lambda r: np.sum(8 * (np.sqrt(1 + r * r / 4) - 1))
    x[i0:i0 + m] = x0[i0:i0 + m]
    mu, st = 1e-3, march(x)
    r = vec(x, st)
    for _ in range(20):
        J = np.zeros((len(r), m))
        for j in range(m):
            y = x.copy()
            y[i0 + j] += hs[j]
            J[:, j] = (vec(y, st) - r) / hs[j]
        w = (1 + r * r / 4) ** -.25
        A, g = (J * w[:, None]).T @ (J * w[:, None]), (J * w[:, None]).T @ (r * w)
        for _ in range(8):
            y = x.copy()
            y[i0:i0 + m] -= np.linalg.solve(A + mu * np.diag(np.diag(A) + 1e-12), g)
            sy = march(y)
            ry = vec(y, sy)
            if rob(ry) < rob(r):
                break
            mu *= 10
        else:
            break
        done = rob(r) - rob(ry) < 1e-3 * rob(r)
        x, st, r, mu = y, sy, ry, mu * .1
        if done:
            break
    R = dict(residual(x, st, k))
    rms = lambda ts, f=1.: float(np.sqrt(np.mean(np.concatenate(v) ** 2))) * f / w0 if (v := [R[c[0]] / c[5] for c in CURVES if c[1] in ts]) else float("nan")
    c = cam(x, k)
    ppm = 1 / c[0] if k == "S1" else np.exp(c[0]) / np.linalg.norm(c[4:7] - [-1.5, 0, 1.2])
    move = abs(radius(shape(x), RD, RA) - radius(shape(x0), RD, RA)) * 1000
    e = rms("S"), rms("G"), rms(("H1", "H2"), 1 / .7)
    PH["points"][k], (CURVES, RIM) = pts, everything
    return k, *e, ppm, *np.percentile(move, [50, 95]), float(move.max())


# ---- 表示と保存 ------------------------------------------------------------------
def report(x):
    """写真ごとの誤差 [画素] を表示し、輪郭の二乗平均を返す"""
    R = residual(x, march(x))
    typ = {n: (t, k, w) for n, t, k, _, _, w in CURVES}
    rms = lambda v: float(np.sqrt(np.mean(np.concatenate(v) ** 2))) if v else float("nan")
    out = {}
    print("  写真   輪郭  灰の境  継ぎ目  稜線    帯   反射[°]  角の点   [画素、二乗平均]   倍率 [画素/m]")
    for k in [*CAMS, "S1"]:
        w = PH["photos"][k]["weight"]
        g = lambda ts, f=1.: rms([e / w / typ[n][2] * f for n, e in R if n in typ and typ[n][1] == k and typ[n][0] in ts])
        X = x[iP:iX].reshape(-1, 3)
        p = []
        for a, v in PH["points"][k].items():
            n, s = a.split(".")
            q = X[NAMES.index(n)] * [1, {"R": -1, "C": 0}.get(s, 1), 1]
            p.append(pixels(x, k, q[None])[0] - v)
        c = cam(x, k)
        ppm = 1 / c[0] if k == "S1" else np.exp(c[0]) / np.linalg.norm(c[4:7] - [-1.5, 0, 1.2])
        out[k] = (g("S"), g("G"), g(("H1", "H2"), 1 / .7), g("M"), g(("BU", "BL")), g("R", 1.2), rms(p), ppm)
        print(f"  {k:4s}" + "".join(f"{v:7.2f}" for v in out[k][:7]) + f"{ppm:12.0f}")
    return out


def write(x):
    h, r = shape(x), lambda a: [round(float(v), 4) for v in a]
    P = x[iP:iX].reshape(-1, 3)
    json.dump(dict(_comment="photo.py が写真の読み取り点から最小二乗で求めた値。座標は hull.py と同じ（d=先端からの距離, y=左, z=レール上面から, m）",
                   coef={k: r(v) for k, v in h.c.items()}, corr=[r(v) for v in h.C], grey_d=r(GK), grey_z=r(x[iG:iG + nG]),
                   seam_outer=r(x[iH:iH + 4]), seam_inner=r(x[iH + 4:iH + 8]), band_top_d=r(BU), band_top=r(x[iB:iB + len(BU)]), band_bottom_d=r(BL), band_bottom=r(x[iB + len(BU):iR]), points={n: r(p) for n, p in zip(NAMES, P)}),
              open(os.path.join(OUT, "shape.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    s = open(FILE, encoding="utf-8").read()
    i = s.index('"solution":')
    open(os.path.join(OUT, "photos.json"), "w", encoding="utf-8").write(s[:i] + '"solution":' + json.dumps([float("%.9g" % v) for v in x], separators=(",", ":")) + "}\n")


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    X = np.array(PH["solution"])
    if "--holdout" in sys.argv:
        ks = [a for a in sys.argv if a in PH["photos"]] or [*CAMS, "S1"]
        print("外した写真  輪郭  灰の境  継ぎ目 [画素]  倍率 [画素/m]   曲面の動き [mm] 中央値   95 %    最大", flush=True)
        with mp.Pool(min(4, os.cpu_count() or 1), maxtasksperchild=1) as pool:
            for k, s, g, c, ppm, *mv in pool.imap(holdout, ks, chunksize=1):
                print(f"  {k:6s}{s:9.2f}{g:8.2f}{c:8.2f}{ppm:14.0f}" + " " * 19 + "".join(f"{v:9.1f}" for v in mv), flush=True)
        sys.exit()
    if "--solve" in sys.argv:
        with mp.Pool(min(4, os.cpu_count() or 1)) as pool:
            X = solve(X, pool)
        write(X)
    report(X)
