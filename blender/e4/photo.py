"""先頭形状の写真計測（numpy / scipy だけで動く。bpy は使わない）。

  python3 blender/e4/photo.py            photos.json の解で、写真ごとの誤差を表示する
  python3 blender/e4/photo.py --solve    もう一度解き直して photos.json と shape.json を書き直す（1 反復 約 45 秒）
  python3 blender/e4/photo.py --holdout [写真 ...]    一つ抜き検証。写真を 1 枚ずつ外して解き直し、
                                                      外した写真とのずれと、曲面の動きを表示する（約 3 分）

14 枚の写真で読み取った点と線（photos.json）に合うように、次の未知数を同時に最小二乗で決める。
  - hull.py の曲面の係数
  - 帯の上端・下端の高さ、連結器カバーの継ぎ目
  - 写真ごとのカメラ（焦点距離、向き、位置、樽形の歪み）と、窓や扉の角の位置
真横の写真 S1 は車両を流し撮りした合成画像で、横は正投影・縦は透視なので、別の式で扱う。

座標: d = 先端からの距離（後ろが正）、y = 左、z = レール上面から [m]。カメラの x は -d。
線の種類:
  S = 輪郭（曲面が視線に接する）   V = 天蓋と船体の谷   BU / BL = 帯の上端・下端
  H = 連結器カバーの継ぎ目         N = 真横の写真の陰影の境（面の上向き成分が一定）
  R = 蛍光灯の映り込み（反射の向き）
  LL / LR = 左・右の前照灯の輪郭   W = 前面窓の輪郭
前照灯と窓の輪郭は、左右対称で全写真に共通の線（曲面の上の閉じた線）を 1 本ずつ未知数にして、写真に投影した線と比べる。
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
import hull                     # noqa: E402
from hull import KN, Hull       # noqa: E402

FILE = os.path.join(HERE, "photos.json")
PH = json.load(open(FILE, encoding="utf-8"))
CAMS = [k for k in PH["photos"] if k != "S1"]
NAMES, CTR = PH["names"], set(PH["centre"])
BK = np.array(PH["band_knots"])
START = {k: np.array(v) for k, v in PH["start"].items()}
FLAT = ("LL", "LR", "W")          # 曲面に載せた輪郭を写真に投影して比べる線
CURVES = [(n, c["type"], c["photo"], np.array(c["pts"], float)) for n, c in PH["curves"].items()]

# 未知数の並び: 曲面、帯の上端・下端、継ぎ目、S1、カメラ 8 個ずつ、点、陰影の値
FIX = {("W", 0), ("Hu", 0), ("Hl", 0)}
NG = {k: (a[2], b[2]) for k, (a, b) in hull.RELIEF.items()}
COEF = [(k, i) for k in [*KN, "bl", "sc", *NG] for i in range(5 if k in ("bl", "sc") else NG[k][0] * NG[k][1] if k in NG else len(KN[k])) if (k, i) not in FIX]
nS, nB = len(COEF), len(BK)
iB, iH = nS, nS + 2 * nB
iL = iH + 3
iC = iL + 7
iP = iC + 8 * len(CAMS)
iX = iP + 3 * len(NAMES)
iR = iX + 4
RING = {n: np.array(v, float) for n, v in PH["rings"].items()}     # もとにする輪郭の節 (d, s)。節ごとに法線方向へ動かす量が未知数
AXIS = {"lamp": (.75, 1.6, .75), "screen": (0., 2.2, .9)}          # s を測る中心 (|y|, z) と半径。s = 半径 × 真上からの角度
iRe = {n: iR + sum(len(RING[m]) for m in list(RING)[:i]) for i, n in enumerate(RING)}
OPEN = {"screen"}                                                  # 中央の線で左右の半分をつなぐ輪郭
SOFT = ("prior", "eq", "skin", "ctr", "datum", "scale", "ring")    # 写真の点ではない条件


def shape(x):
    c = {k: np.zeros(len(KN[k])) for k in KN}
    c.update(bl=np.zeros(5), sc=np.zeros(5), **{k: np.zeros(a * b) for k, (a, b) in NG.items()})
    for v, (k, i) in zip(x[:nS], COEF):
        c[k][i] = v
    return Hull(c)


def cam(x, k):
    if k == "S1":
        return x[iL:iL + 7]
    i = iC + 8 * CAMS.index(k)
    return x[i:i + 8]


def F(h, p):
    return h.inside(p[..., 0], p[..., 1], p[..., 2])


def grad(h, X, e=1e-3):
    g = np.stack([F(h, X + e * np.eye(3)[i]) - F(h, X - e * np.eye(3)[i]) for i in range(3)], -1)
    return -g / (np.linalg.norm(g, axis=1, keepdims=True) + 1e-12)


# ---- カメラ ---------------------------------------------------------------------
def rays(k, c, uv):
    """画素 → 視線の始点・向き (d, y, z) と、1 m が何画素かを出すための係数"""
    n = len(uv)
    if k == "S1":
        s, t0, K, zc, D, v0, q2 = c
        m = (v0 - uv[:, 1]) / K
        m = m + q2 * (m + .2) ** 2
        return np.c_[(uv[:, 0] - t0) * s, np.full(n, D + 1.69), np.full(n, zc)], np.c_[np.zeros(n), -np.ones(n), m], K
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
    m = (X[:, 2] - zc) / (D + 1.69 - X[:, 1])
    m = m - q2 * (m + .2) ** 2 + 2 * q2 * q2 * (m + .2) ** 3
    return np.c_[t0 + X[:, 0] / s, v0 - K * m]


def clip(o, r, lo=(-.4, -1.95, .3), hi=(24., 1.95, 4.75)):
    q = np.where(abs(r) < 1e-9, 1e-9, r)
    a, b = (np.array(lo) - o) / q, (np.array(hi) - o) / q
    return np.minimum(a, b).max(1), np.maximum(a, b).min(1)


def march(x):
    """視線ごとに、曲面に最も近い点（輪郭）または最初に当たる点を求める"""
    h, st = shape(x), {}
    for n, typ, k, p in CURVES:
        if typ in FLAT:
            continue
        o, r, _ = rays(k, cam(x, k), p)
        t0, t1 = clip(o, r)
        N = 220 if typ == "S" else 260
        T = t0[:, None] + (t1 - t0)[:, None] * np.linspace(0, 1, N)[None]
        V = F(h, o[:, None] + r[:, None] * T[..., None])
        i = np.arange(len(p))
        if typ == "S":
            w, t = (t1 - t0) / (N - 1), T[i, V.argmax(1)]
            for _ in range(3):
                TT = t[:, None] + w[:, None] * np.linspace(-1, 1, 13)[None]
                t = TT[i, F(h, o[:, None] + r[:, None] * TT[..., None]).argmax(1)]
                w = w / 6
            st[n] = t
        else:
            pos = V > 0
            j = pos.argmax(1)
            ok = pos.any(1) & (j > 0)
            a, b = T[i, np.maximum(j - 1, 0)], T[i, j]
            for _ in range(30):
                m = .5 * (a + b)
                s = F(h, o + r * m[:, None]) > 0
                a, b = np.where(s, a, m), np.where(s, m, b)
            st[n] = (np.where(ok, b, np.nan), ok)
    return st


# ---- 前照灯・前面窓の輪郭 ------------------------------------------------------------
FACE = np.array([[.868, .423, .261], [.279, -.849, .448]])         # 前照灯のカバーに垂直に見る向きの、横と縦の軸 (d, |y|, z)


def ring(x, name, n=160):
    """輪郭 [(d, s)]。lamp は閉じた線、screen は中央から中央までの線"""
    P, e = RING[name], x[iRe[name]:iRe[name] + len(RING[name])]
    if name in OPEN:
        T = np.gradient(P, axis=0)
        T[[0, -1]] = [[0, 1], [0, -1]]
    else:
        T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    Q = P + e[:, None] * np.c_[T[:, 1], -T[:, 0]]
    if name not in OPEN:
        Q, P = np.vstack([Q, Q[:1]]), np.vstack([P, P[:1]])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    bc = ((1, (0., 1.)), (1, (0., -1.))) if name in OPEN else "periodic"
    return CubicSpline(s, Q, bc_type=bc)(np.linspace(0, s[-1], n))


def lift(h, p, name):
    """輪郭の (d, s) を曲面に載せて (d, |y|, z) にする。断面の中心から角度 s / 半径 の向きに外へ進み、曲面に当たる点"""
    y0, z0, R = AXIS[name]
    d, sn, cs = p[:, 0], np.sin(p[:, 1] / R), np.cos(p[:, 1] / R)
    q = h.params(d)
    a, b = np.zeros(len(d)), np.full(len(d), 2.6)
    for _ in range(40):
        m = .5 * (a + b)
        s = h.inside(d, y0 + m * sn, z0 + m * cs, q) > 0
        a, b = np.where(s, m, a), np.where(s, b, m)
    m = .5 * (a + b)
    return np.c_[d, y0 + m * sn, z0 + m * cs]


def off(p, L):
    """点 p から閉じた折れ線 L までの距離（外側が正）"""
    A, B = L, np.roll(L, -1, 0)
    u = B - A
    v = p[:, None] - A[None]
    t = np.clip((v * u).sum(2) / np.maximum((u * u).sum(1), 1e-12), 0, 1)
    w = v - t[..., None] * u
    j = (w * w).sum(2).argmin(1)
    i = np.arange(len(p))
    n = np.c_[u[:, 1], -u[:, 0]]
    n = (n + np.roll(n, 1, 0) * 0) / np.maximum(np.linalg.norm(u, axis=1), 1e-12)[:, None]
    area = np.sum(A[:, 0] * B[:, 1] - A[:, 1] * B[:, 0])
    return (w[i, j] * n[j]).sum(1) * np.sign(area)


def outline(R, typ):
    """写真に投影する閉じた線 (d, y, z)"""
    if typ == "W":
        a = R["screen"]
        return np.vstack([a, a[-2:0:-1] * [1, -1, 1]])
    return R["lamp"] * [1, 1 if typ == "LL" else -1, 1]


# ---- 誤差 -----------------------------------------------------------------------
def residual(x, st, only=None):
    """[(名前, 誤差)]。写真の線と点は画素、そのほかは許容値で割った値"""
    h, out = shape(x), []
    bu = CubicSpline(BK, x[iB:iB + nB], bc_type=("natural", (1, 0.)))
    bl = CubicSpline(BK, x[iB + nB:iB + 2 * nB], bc_type=("natural", (1, 0.)))
    H, R = x[iH:iH + 3], None
    for n, typ, k, p in CURVES:
        if only is not None and (only == "P" or (only not in ("shape", "ring", k)) or (only == "ring" and typ not in FLAT)):
            continue
        if typ in FLAT:
            R = R or {q: lift(h, ring(x, q), q) for q in RING}
            out.append((n, off(p, project(cam(x, k), PH["photos"][k]["size"], outline(R, typ))) * PH["photos"][k]["weight"]))
            continue
        o, r, f = rays(k, cam(x, k), p)
        if typ == "S":
            e = F(h, o + r * st[n][:, None]) * (f / st[n])
        else:
            t, ok = st[n]
            t = np.where(ok, t, 1.)
            X = o + r * t[:, None]
            L = np.linalg.norm(r, axis=1)
            eps = 2e-4 / L
            g = (F(h, X + r * eps[:, None]) - F(h, X - r * eps[:, None])) / (2 * eps)
            t = t - F(h, X) / np.where(abs(g) < .02 * L, .02 * L * np.sign(g + 1e-12), g)
            X, ppm = o + r * t[:, None], f / t
            if typ == "V":
                q, y = h.params(X[:, 0]), abs(X[:, 1])
                e = (h.deck(q, y) - h.canopy(q, y)) / .03
            elif typ == "N":
                e = (grad(h, X)[:, 2] - x[iX + int(n[1]) - 1]) / .05
            elif typ == "R":
                N, d = grad(h, X), r / L[:, None]
                m = d - 2 * (d * N).sum(1)[:, None] * N
                a = np.arctan2(m[:, 2], m[:, 1]) - np.arctan2(x[iX + 3] - X[:, 2], x[iX + 2] - X[:, 1])
                e = np.arctan2(np.sin(a), np.cos(a)) / .08
            elif typ in ("BU", "BL"):
                e = (X[:, 2] - (bu if typ == "BU" else bl)(np.clip(X[:, 0], 0, 12))) * ppm
            else:
                z = X[:, 2] - 1.2
                e = (X[:, 0] - (H[0] + H[1] * z + H[2] * z ** 2)) * np.minimum(ppm, 300) * .5
            e = np.where(ok, e, 0)
        out.append((n, e * PH["photos"][k]["weight"]))
    # 窓や扉の角
    P, ix = x[iP:iX].reshape(-1, 3), {n: i for i, n in enumerate(NAMES)}

    def pt(key):
        n, s = key.split(".")
        q = P[ix[n]].copy()
        q[1] = {"R": -q[1], "C": 0}.get(s, q[1])
        return q
    for k in CAMS:
        if only not in (None, "P", k):
            continue
        obs = {a: v for a, v in PH["points"][k].items() if a.split(".")[0] in ix}
        c = cam(x, k)
        out.append(("pt" + k, (project(c, PH["photos"][k]["size"], np.array([pt(a) for a in obs])) - np.array(list(obs.values()), float)).ravel() * PH["photos"][k].get("points", 1.)))
        out.append(("lens" + k, np.array([c[7] / .06])))
    if only in CAMS:
        return out
    if only in (None, "ring"):                   # 輪郭は滑らかで、もとの線から大きく離れない
        for n in RING:
            e = x[iRe[n]:iRe[n] + len(RING[n])]
            e2 = np.diff(e, 2) if n in OPEN else e - .5 * (np.roll(e, 1) + np.roll(e, -1))
            out.append(("ring" if n == "lamp" else "ring" + n, np.r_[e2 / .008, e / .15]))
    if only in (None, "ring", "shape"):          # 前照灯の輪郭は、面に垂直に見てどこもへこまない（上から写した P14 で分かる）
        p = lift(h, ring(x, "lamp", 65), "lamp")[:-1] @ FACE.T
        a, b = p - np.roll(p, 1, 0), np.roll(p, -1, 0) - p
        turn = (a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / (np.hypot(*a.T) * np.hypot(*b.T) * np.hypot(*(a + b).T) / 2)
        out.append(("ringconvex", np.minimum(turn - .3, 0) / .25))
    if only == "ring":
        return out
    c = cam(x, "S1")
    obs = {a: v for a, v in PH["side_points"].items() if a.split(".")[0] in ix}
    out.append(("ptS1", ((side_project(c, np.array([pt(a) for a in obs])) - np.array(list(obs.values()), float)) * 2.5).ravel() * PH["photos"]["S1"].get("points", 1.)))
    # レールと車輪の高さ。横の縮尺は 1 画素 21.80 mm: 先端から連結面まで 1179 画素 = 公表の全長 25.70 m。
    # 台車中心間（804 画素 = 17.5 m）、軸距（114.5 画素 = 2.5 m）とも合う
    a = side_project(c, np.array([[0, .753, 0], [0, -.753, 0], [5.63, .85, .455]]))[:, 1] - [257.5, 243.9, 241.5]
    out.append(("datum", a * [1.5, .4, .3]))
    out.append(("scale", np.array([(c[0] - .02180) / .00001, (c[1] - 11.8) / .3, c[6] / .15])))
    # 角の点は曲面の上、扉の前後の縁は垂直
    Q = P.copy()
    for n in CTR:
        Q[ix[n], 1] = 0
    out.append(("skin", F(h, Q) * np.array([0 if n == "WP" else 60. if n in ("WBC", "WTC", "WRT", "HI") else 150. for n in NAMES])))
    out.append(("ctr", np.array([P[ix[n], 1] for n in sorted(CTR, key=NAMES.index)]) * 10))
    eq = [(P[ix[q + a]][0] - P[ix[q + b]][0]) / .01 for q in ("CD", "PD", "W1", "W2", "CW", "LD") for a, b in (("tf", "bf"), ("tr", "br"))]
    eq.append((P[ix["HU"]][0] - (H[0] + H[1] * (P[ix["HU"]][2] - 1.2))) / .01)
    out.append(("eq", np.array(eq)))
    out.append(("prior", prior(h, x)))
    return out


def prior(h, x):
    """公表寸法（全幅 3.38 m、全高 4.485 m）と、係数が d に対して滑らかに変わる条件"""
    c = h.c
    pr = [*((c["W"][-3:] - 1.69) / .0025), (c["zw"][-1] - 1.4) / .1, (c["Hu"][-1] + c["zw"][-1] - 4.485) / .002, (c["ln"][-1] - .05) / .03, (c["cr"][-1] - .1) / .02]
    lam = dict(W=.012, zw=.02, Hu=.03, Hl=.03, fy=.06, fz=.06, cr=.02, ln=.01, gy=.15, gz=.15, Zc=.06, ac=.08, pc=.1, kv=.05)
    for k in KN:
        xk = np.sqrt(KN[k]) if k in hull.SQ else np.array(KN[k], float)
        pr += list(np.diff(np.diff(c[k]) / np.diff(xk) * (xk[-1] - xk[0]) / len(xk)) / lam[k] * .5)
    wide = .25 * np.array([2, 1.5, 1.2, 1, 1, .8, .6, .5, .4, .3])
    for k, sg in dict(ac=.3, kv=.08, pc=.15, gy=.25, gz=.2, Hl=.12, fy=wide, fz=wide, cr=.05, ln=.03, zw=.12).items():
        m = {"kv": np.array([.5, .45, .45, .45]), "pc": 2.1}.get(k, START[k])
        pr += list((c[k] - m) / sg)
    for a in (x[iB:iB + nB], x[iB + nB:iB + 2 * nB]):
        pr += list(np.diff(np.diff(a) / np.diff(BK)) / .1)
    for k in ("fy", "fz", "gy", "gz"):
        pr += list(np.maximum(.08 - c[k], 0) / .01)
    pr += list(np.maximum(.36 - c["fy"][4:8], 0) / .012)
    pr += list(np.diff(np.diff(c["W"][6:]) / np.diff(KN["W"][6:])) / .015)
    pr += list(np.maximum(h.params(np.arange(2.5, 9, .25))["W"] - 1.690, 0) / .001)       # 先頭部も公表の全幅を超えない
    q = h.params(np.array([3.0, 4, 5, 6.5, 8, 11]))
    pr += list((q["zw"] - q["Hl"] - .26) / .02)                                  # 床の高さ
    for k in ("bl", "sc"):
        pr += list((c[k] - START[k]) / np.array([.008, .05, .005, .005, .002]))
    for k, size, rough in (("gr", .03, .012), ("gl", .05, .02)):                 # 起伏は小さく、滑らかに
        g = np.pad(c[k].reshape(NG[k]), ((2, 2), (0 if k == "gr" else 2, 0)))
        pr += [*(c[k] / size), *(np.diff(g, 2, axis=0) / rough).ravel(), *(np.diff(np.c_[g[:, 1], g] if k == "gr" else g, 2, axis=1) / rough).ravel()]
    ds = np.array([4.6, 6.5, 9., 11.])                                           # 裾のすぼまり（右側面の写真）
    for y, z in ((1.505, .30), (1.55, .42), (1.625, .65)):
        pr += list(F(h, np.stack([ds, ds * 0 + y, ds * 0 + z], 1)) / .012)
    q = h.params(np.array([.45, .55, .61]))                                      # 連結器カバーの底（右前の写真）
    pr += list(((q["zw"] - q["Hl"]) - np.array([.680, .671, .667])) / .004)
    return np.array(pr)


# ---- 最小二乗（Levenberg–Marquardt、外れ値に強い重み） ------------------------------------
def kind(j):
    if j < iL:
        return "shape"
    if j < iC:
        return "S1"
    if j < iP:
        return CAMS[(j - iC) // 8]
    if j < iX:
        return "P"
    if j >= iR:
        return "ring"
    return "S1" if j < iX + 2 else "P12"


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


def vec(L):
    return np.concatenate([e for _, e in L])


def is_soft(L):
    """外れ値の重みをつけない行（写真の点ではない条件）"""
    return np.concatenate([np.full(len(e), n in SOFT or n.startswith(("lens", "ring"))) for n, e in L])


def cost(r, soft):
    return np.sum(np.where(soft, r * r, 8 * (np.sqrt(1 + r * r / 4) - 1)))


def jacobian(x, st, L, pool):
    hs = np.full(len(x), 1e-4)
    for i in range(len(CAMS)):
        hs[iC + 8 * i + 1:iC + 8 * i + 4], hs[iC + 8 * i + 4:iC + 8 * i + 8] = 1e-5, 1e-3
    hs[iL:iL + 7] = [1e-7, 1e-3, 1e-1, 1e-3, 1e-2, 1e-2, 1e-3]
    r, off, o = vec(L), {}, 0
    for n, e in L:
        off[n] = o
        o += len(e)
    J = np.zeros((len(r), len(x)))
    for block in pool.imap_unordered(_columns, [(x, st, range(i, len(x), 16), hs, r, off) for i in range(16)]):
        for j, cj in block:
            for o, e in cj:
                J[o:o + len(e), j] = e
    return J


def solve(x, pool, it=15, mu=1e-3, tol=2e-3, J0=None):
    """J0 を渡すと、微分を計算し直さずに使い回す"""
    st, L = _trial(x)
    r, soft = vec(L), is_soft(L)
    c0 = cost(r, soft)
    for q in range(it):
        J = jacobian(x, st, L, pool) if J0 is None else J0
        w = np.where(soft, 1., (1 + r * r / 4) ** -.25)
        Jw, rw = J * w[:, None], r * w
        A, g = Jw.T @ Jw, Jw.T @ rw
        D = np.diag(np.diag(A) + 1e-9)
        cand = [mu * f for f in (.1, 1, 10, 100)]
        while True:
            xs = [x - np.linalg.solve(A + D * m, g) for m in cand]
            T = pool.map(_trial, xs)
            cs = [cost(vec(t[1]), soft) if t else np.inf for t in T]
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
        if gain < tol:
            break
    return x


# ---- 一つ抜き検証 ----------------------------------------------------------------
JAC = None      # 全部の写真で解いたところでの微分。写真を外しても解は少ししか動かないので、全写真の検証で使い回す


class Serial:
    """Pool の代わり。写真ごとに 1 プロセスを使うので、その中では並列にしない"""
    map = staticmethod(lambda f, a: [f(q) for q in a])
    imap_unordered = staticmethod(lambda f, a: [f(q) for q in a])


def without(k):
    """写真 k の線と点の重みを 0 にして解き直す"""
    ph, x0 = PH["photos"][k], np.array(PH["solution"])
    w0, ph["weight"], ph["points"] = ph["weight"], 0., 0.
    J, L = JAC.copy(), residual(x0, march(x0))
    gone, o = {n for n, _, p, _ in CURVES if p == k} | {"pt" + k}, 0
    for n, e in L:
        if n in gone:
            J[o:o + len(e)] = 0
        o += len(e)
    with open(os.devnull, "w") as null:
        keep, sys.stdout = sys.stdout, null
        x = solve(x0, Serial, it=40, tol=1e-4, J0=J)
        sys.stdout = keep
    ph["weight"], ph["points"] = w0, 1.
    return x


def skin(h, d, n=48):
    """断面 d ごとに、中から外へたどって曲面上の点を求める（左半分）"""
    q = h.params(d)
    a = np.linspace(-.47, .5, n) * np.pi
    D, A = [v.ravel() for v in np.meshgrid(d, a, indexing="ij")]
    zc = np.repeat(q["zw"], n)
    P = lambda t: np.stack([D, t * np.cos(A), zc + t * np.sin(A)], 1)
    lo, hi = np.zeros(len(D)), np.full(len(D), 4.)
    for _ in range(40):
        m = .5 * (lo + hi)
        s = F(h, P(m)) > 0
        lo, hi = np.where(s, m, lo), np.where(s, hi, m)
    return P(lo)


def holdout(k):
    """写真 k の線と点をすべて外して解き、その曲面のまま k のカメラだけを合わせる。
    戻り値: 輪郭・帯・継ぎ目・前照灯・前面窓のずれ [画素]、倍率、曲面の動き [mm]（先端 8 m の中央値、95 %、最大、先端 2 m の 95 %、最大、
    先端 2 m のうち高さ 1.1 m より上の 95 %）"""
    global CURVES
    x0, all_curves, w0 = np.array(PH["solution"]), CURVES, PH["photos"][k]["weight"]
    x = without(k)
    # カメラだけを合わせる。ほかの写真にも写っている点だけを使う
    CURVES = [c for c in all_curves if c[2] == k]
    base = lambda a: a.split(".")[0]
    src = {**PH["points"], "S1": PH["side_points"]}
    seen = {base(a) for j in src if j != k for a in src[j]}
    pts = {a: v for a, v in src[k].items() if base(a) in seen}
    if k == "S1":
        PH["side_points"] = pts
    else:
        PH["points"][k] = pts
    i0, m = (iL, 7) if k == "S1" else (iC + 8 * CAMS.index(k), 8)
    hs = [1e-7, 1e-3, 1e-1, 1e-3, 1e-2, 1e-2, 1e-3] if k == "S1" else [1e-4, 1e-5, 1e-5, 1e-5, 1e-3, 1e-3, 1e-3, 1e-3]
    mine = {n for n, *_ in CURVES} | {"pt" + k, "lens" + k} | ({"datum", "scale"} if k == "S1" else set())
    err = lambda y, st: np.concatenate([e for n, e in residual(y, st, k) if n in mine])
    rob = lambda r: np.sum(8 * (np.sqrt(1 + r * r / 4) - 1))
    x[i0:i0 + m] = x0[i0:i0 + m]
    mu, st = 1e-3, march(x)
    r = err(x, st)
    for _ in range(25):
        J = np.zeros((len(r), m))
        for j in range(m):
            y = x.copy()
            y[i0 + j] += hs[j]
            J[:, j] = (err(y, st) - r) / hs[j]
        w = (1 + r * r / 4) ** -.25
        A, g = (J * w[:, None]).T @ (J * w[:, None]), (J * w[:, None]).T @ (r * w)
        for _ in range(8):
            y = x.copy()
            y[i0:i0 + m] -= np.linalg.solve(A + mu * np.diag(np.diag(A)), g)
            sy = march(y)
            ry = err(y, sy)
            if rob(ry) < rob(r):
                break
            mu *= 10
        else:
            break
        done = rob(r) - rob(ry) < 1e-4 * rob(r)
        x, st, r, mu = y, sy, ry, mu * .1
        if done:
            break
    R = dict(residual(x, st, k))
    rms = lambda ts, f=1.: float(np.sqrt(np.mean(np.concatenate(v) ** 2))) * f / w0 if (v := [R[n] for n, t, *_ in CURVES if t in ts]) else float("nan")
    c = cam(x, k)
    ppm = 1 / c[0] if k == "S1" else np.exp(c[0]) / np.linalg.norm(c[4:7] - [-1.5, 0, 1.2])
    a, b = shape(x0), shape(x)
    X = skin(a, np.linspace(.1, 8., 80))
    e = 1e-3
    G = np.linalg.norm(np.stack([F(b, X + e * v) - F(b, X - e * v) for v in np.eye(3)], -1) / (2 * e), axis=1)
    move = abs(F(b, X)) / np.maximum(G, .2) * 1000
    tip = move[X[:, 0] < 2.0]
    return k, rms("S"), rms(("BU", "BL")), rms("H", 2.), rms(("LL", "LR")), rms(("W",)), ppm, *np.percentile(move, [50, 95]), float(move.max()), float(np.percentile(tip, 95)), float(tip.max()), float(np.percentile(move[(X[:, 0] < 2.0) & (X[:, 2] > 1.1)], 95))


# ---- 表示と保存 ------------------------------------------------------------------
def report(x):
    """写真ごとの誤差 [画素] を表示し、輪郭の二乗平均を返す"""
    R = residual(x, march(x))
    typ = {n: (t, k) for n, t, k, _ in CURVES}
    rms = lambda v: float(np.sqrt(np.mean(np.concatenate(v) ** 2))) if v else float("nan")
    out = {}
    print("  写真   輪郭   帯    継ぎ目  窓・扉の角  前照灯  前面窓   [画素、二乗平均]   倍率 [画素/m]")
    for k in [*CAMS, "S1"]:
        w = PH["photos"][k]["weight"]
        g = lambda ts: [e / w for n, e in R if n in typ and typ[n][1] == k and typ[n][0] in ts]
        p = [e / (2.5 if k == "S1" else 1) for n, e in R if n == "pt" + k]
        c = cam(x, k)
        ppm = 1 / c[0] if k == "S1" else np.exp(c[0]) / np.linalg.norm(c[4:7] - [-1.5, 0, 1.2])
        out[k] = (rms(g("S")), rms(g(("BU", "BL"))), rms([2 * e for e in g("H")]), rms(p), rms(g(("LL", "LR"))), rms(g("W")), ppm)
        print(f"  {k:4s}" + "".join(f"{v:7.2f}" for v in out[k][:6]) + f"{ppm:12.0f}")
    return out


def even(p, n=170, w=(.11, .012), corner=(5.46, 5.58)):
    """前面窓の線の、読み取りのゆらぎ（数 mm）をならして n 点にする: 元の線からのずれと、曲がり方の変化（3 階の差分）の和を最小にする。
    w = ならす長さ [m]。後ろの端の角 (d が corner より後ろ) は短くして残す"""
    t = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    m = 300
    g = np.linspace(0, t[-1], m)
    q = np.stack([np.interp(g, t, p[:, k]) for k in (0, 1)], 1)
    q = np.r_[q[:0:-1] * [1, -1], q, q[-2::-1] * [1, -1]]                          # 左右対称に延ばす
    f = np.clip((q[:, 0] - corner[0]) / (corner[1] - corner[0]), 0, 1)
    a = (w[0] + (w[1] - w[0]) * f * f * (3 - 2 * f)) / (g[1] - g[0])
    D = np.diff(np.eye(len(q)), 3, axis=0) * (a[1:-2] ** 3)[:, None]
    out = np.linalg.solve(np.eye(len(q)) + D.T @ D, q)[m - 1:2 * m - 1]
    out[[0, -1], 1] = 0
    return np.stack([np.interp(np.linspace(0, t[-1], n), g, out[:, k]) for k in (0, 1)], 1)


def write(x):
    h, r = shape(x), lambda a: [round(float(v), 4) for v in a]
    json.dump(dict(_comment="photo.py が写真の読み取り点から最小二乗で求めた値。座標は hull.py と同じ（d=先端からの距離, y=左, z=レール上面から, m）",
                   coef={k: r(v) for k, v in h.c.items()}, band_d=r(BK), band_top=r(x[iB:iB + nB]), band_bottom=r(x[iB + nB:iB + 2 * nB]), cover_seam=r(x[iH:iH + 3]),
                        lamp=[r(p) for p in lift(h, ring(x, "lamp", 49), "lamp")[:-1]], screen=[r(p) for p in lift(h, even(ring(x, "screen", 1200)), "screen")]),
              open(os.path.join(HERE, "shape.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    s = open(FILE, encoding="utf-8").read()
    i = s.index('"solution":')
    open(FILE, "w", encoding="utf-8").write(s[:i] + '"solution":' + json.dumps([float("%.9g" % v) for v in x], separators=(",", ":")) + "}")


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    X = np.array(PH["solution"])
    if "--holdout" in sys.argv:
        ks = [a for a in sys.argv if a in PH["photos"]] or [*CAMS, "S1"]
        print("外した写真  輪郭   帯   継ぎ目 前照灯 前面窓 [画素]  倍率 [画素/m]  輪郭 [mm]   曲面の動き 先端 8 m [mm] 中央値  95 %   最大 | 先端 2 m 95 %  最大  上側 95 %", flush=True)
        with mp.Pool(min(4, os.cpu_count() or 1)) as pool:
            st = march(X)
            JAC = jacobian(X, st, residual(X, st), pool)
        with mp.Pool(min(4, os.cpu_count() or 1), maxtasksperchild=1) as pool:
            for k, s, b, c, lp, wn, ppm, *mv in pool.imap(holdout, ks, chunksize=1):
                print(f"  {k:6s}{s:9.2f}{b:7.2f}{c:7.2f}{lp:7.2f}{wn:7.2f}{ppm:14.0f}{1000 * s / ppm:12.1f}" + " " * 24 + "".join(f"{v:8.1f}" for v in mv), flush=True)
        sys.exit()
    if "--solve" in sys.argv:
        with mp.Pool(min(4, os.cpu_count() or 1)) as pool:
            X = solve(X, pool)
        write(X)
    report(X)
