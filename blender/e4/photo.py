"""先頭形状の写真計測（numpy / scipy だけで動く。bpy は使わない）。

  python3 blender/e4/photo.py            photos.json の解で、写真ごとの誤差を表示する
  python3 blender/e4/photo.py --solve    もう一度解き直して photos.json と shape.json を書き直す（約 10 秒）

11 枚の写真で読み取った点と線（photos.json）に合うように、次の未知数を同時に最小二乗で決める。
  - hull.py の曲面の係数
  - 帯の上端・下端の高さ、連結器カバーの継ぎ目
  - 写真ごとのカメラ（焦点距離、向き、位置、樽形の歪み）と、窓や扉の角の位置
真横の写真 S1 は車両を流し撮りした合成画像で、横は正投影・縦は透視なので、別の式で扱う。

座標: d = 先端からの距離（後ろが正）、y = 左、z = レール上面から [m]。カメラの x は -d。
線の種類:
  S = 輪郭（曲面が視線に接する）   V = 天蓋と船体の谷   BU / BL = 帯の上端・下端
  H = 連結器カバーの継ぎ目         N = 真横の写真の陰影の境（面の上向き成分が一定）
  R = 蛍光灯の映り込み（反射の向き）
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
CURVES = [(n, c["type"], c["photo"], np.array(c["pts"], float)) for n, c in PH["curves"].items()]

# 未知数の並び: 曲面、帯の上端・下端、継ぎ目、S1、カメラ 8 個ずつ、点、陰影の値
FIX = {("W", 0), ("Hu", 0), ("Hl", 0)}
COEF = [(k, i) for k in [*KN, "bl", "sc"] for i in range(5 if k in ("bl", "sc") else len(KN[k])) if (k, i) not in FIX]
nS, nB = len(COEF), len(BK)
iB, iH = nS, nS + 2 * nB
iL = iH + 3
iC = iL + 7
iP = iC + 8 * len(CAMS)
iX = iP + 3 * len(NAMES)
SOFT = ("prior", "eq", "skin", "ctr", "datum", "scale")            # 写真の点ではない条件


def shape(x):
    c = {k: np.zeros(len(KN[k])) for k in KN}
    c["bl"], c["sc"] = np.zeros(5), np.zeros(5)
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


# ---- 誤差 -----------------------------------------------------------------------
def residual(x, st, only=None):
    """[(名前, 誤差)]。写真の線と点は画素、そのほかは許容値で割った値"""
    h, out = shape(x), []
    bu = CubicSpline(BK, x[iB:iB + nB], bc_type=("natural", (1, 0.)))
    bl = CubicSpline(BK, x[iB + nB:iB + 2 * nB], bc_type=("natural", (1, 0.)))
    H = x[iH:iH + 3]
    for n, typ, k, p in CURVES:
        if only is not None and (only == "P" or (only != "shape" and only != k)):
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
        out.append(("pt" + k, (project(c, PH["photos"][k]["size"], np.array([pt(a) for a in obs])) - np.array(list(obs.values()), float)).ravel()))
        out.append(("lens" + k, np.array([c[7] / .06])))
    if only in CAMS:
        return out
    c = cam(x, "S1")
    obs = {a: v for a, v in PH["side_points"].items() if a.split(".")[0] in ix}
    out.append(("ptS1", ((side_project(c, np.array([pt(a) for a in obs])) - np.array(list(obs.values()), float)) * 2.5).ravel()))
    # レールと車輪の高さ、横の縮尺（台車中心間 17.5 m = 新幹線の標準値）
    a = side_project(c, np.array([[0, .753, 0], [0, -.753, 0], [5.63, .85, .455]]))[:, 1] - [257.5, 243.9, 241.5]
    out.append(("datum", a * [1.5, .4, .3]))
    out.append(("scale", np.array([(c[0] - .0217) / .00008, (c[1] - 11.6) / .5, c[6] / .15])))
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
    q = h.params(np.array([3.0, 4, 5, 6.5, 8, 11]))
    pr += list((q["zw"] - q["Hl"] - .26) / .02)                                  # 床の高さ
    for k in ("bl", "sc"):
        pr += list((c[k] - START[k]) / np.array([.008, .05, .005, .005, .002]))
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


def solve(x, pool, it=15, mu=1e-3, tol=2e-3):
    vec = lambda L: np.concatenate([e for _, e in L])
    hs = np.full(len(x), 1e-4)
    for i in range(len(CAMS)):
        hs[iC + 8 * i + 1:iC + 8 * i + 4], hs[iC + 8 * i + 4:iC + 8 * i + 8] = 1e-5, 1e-3
    hs[iL:iL + 7] = [1e-7, 1e-3, 1e-1, 1e-3, 1e-2, 1e-2, 1e-3]
    st, L = _trial(x)
    r, off, o = vec(L), {}, 0
    for n, e in L:
        off[n] = o
        o += len(e)
    soft = np.concatenate([np.full(len(e), n in SOFT or n.startswith("lens")) for n, e in L])
    cost = lambda r: np.sum(np.where(soft, r * r, 8 * (np.sqrt(1 + r * r / 4) - 1)))
    c0 = cost(r)
    for q in range(it):
        J = np.zeros((len(r), len(x)))
        for block in pool.imap_unordered(_columns, [(x, st, range(i, len(x), 16), hs, r, off) for i in range(16)]):
            for j, cj in block:
                for o, e in cj:
                    J[o:o + len(e), j] = e
        w = np.where(soft, 1., (1 + r * r / 4) ** -.25)
        Jw, rw = J * w[:, None], r * w
        A, g = Jw.T @ Jw, Jw.T @ rw
        D = np.diag(np.diag(A) + 1e-9)
        cand = [mu * f for f in (.1, 1, 10, 100)]
        while True:
            xs = [x - np.linalg.solve(A + D * m, g) for m in cand]
            T = pool.map(_trial, xs)
            cs = [cost(vec(t[1])) if t else np.inf for t in T]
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


# ---- 表示と保存 ------------------------------------------------------------------
def report(x):
    """写真ごとの誤差 [画素] を表示し、輪郭の二乗平均を返す"""
    R = residual(x, march(x))
    typ = {n: (t, k) for n, t, k, _ in CURVES}
    rms = lambda v: float(np.sqrt(np.mean(np.concatenate(v) ** 2))) if v else float("nan")
    out = {}
    print("  写真   輪郭   帯    継ぎ目  窓・扉の角   [画素、二乗平均]   倍率 [画素/m]")
    for k in [*CAMS, "S1"]:
        w = PH["photos"][k]["weight"]
        g = lambda ts: [e / w for n, e in R if n in typ and typ[n][1] == k and typ[n][0] in ts]
        p = [e / (2.5 if k == "S1" else 1) for n, e in R if n == "pt" + k]
        c = cam(x, k)
        ppm = 1 / c[0] if k == "S1" else np.exp(c[0]) / np.linalg.norm(c[4:7] - [-1.5, 0, 1.2])
        out[k] = (rms(g("S")), rms(g(("BU", "BL"))), rms([2 * e for e in g("H")]), rms(p), ppm)
        print(f"  {k:4s}" + "".join(f"{v:7.2f}" for v in out[k][:4]) + f"{ppm:12.0f}")
    return out


def write(x):
    h, r = shape(x), lambda a: [round(float(v), 4) for v in a]
    json.dump(dict(_comment="photo.py が写真の読み取り点から最小二乗で求めた値。座標は hull.py と同じ（d=先端からの距離, y=左, z=レール上面から, m）",
                   coef={k: r(v) for k, v in h.c.items()}, band_d=r(BK), band_top=r(x[iB:iB + nB]), band_bottom=r(x[iB + nB:iB + 2 * nB]), cover_seam=r(x[iH:iH + 3])),
              open(os.path.join(HERE, "shape.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    s = open(FILE, encoding="utf-8").read()
    i = s.index('"solution":')
    open(FILE, "w", encoding="utf-8").write(s[:i] + '"solution":' + json.dumps([float("%.9g" % v) for v in x], separators=(",", ":")) + "}")


if __name__ == "__main__":
    X = np.array(PH["solution"])
    if "--solve" in sys.argv:
        os.environ.setdefault("OMP_NUM_THREADS", "1")
        with mp.Pool(min(4, os.cpu_count() or 1)) as pool:
            X = solve(X, pool)
        write(X)
    report(X)
