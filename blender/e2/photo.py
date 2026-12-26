"""先頭形状の写真計測（numpy / scipy だけで動く。bpy は使わない）。

  python3 blender/e2/photo.py            photos.json の解で、写真ごとの誤差を表示する
  python3 blender/e2/photo.py --solve    もう一度解き直して photos.json と shape.json を書き直す（約 2 分）
  python3 blender/e2/photo.py --holdout [写真 ...]    一つ抜き検証。写真を 1 枚ずつ外して解き直し、
                                                     外した写真とのずれと、曲面の動きを表示する

11 枚の写真（photos.json）で読み取った点と線に合うように、次の未知数を同時に最小二乗で決める。
  - hull.py の曲面の係数と、補正の格子点の値
  - 帯の上端・下端の高さ、前頭カバーの継ぎ目、前面窓の外周
  - 扉・客室窓・台車の前後位置
  - 写真ごとのカメラ（焦点距離、向き、位置、樽形の歪み、画像中心のずれ）と、窓柱などの点の位置

座標: d = 先端からの距離（後ろが正）、y = 左、z = レール上面から [m]。カメラの x は -d。
線の種類:
  S = 輪郭（曲面が視線に接する。box があるときは、その d の範囲だけで接する所を探す）
  E = 屋根の黒い長方形の縁。縁の位置（plane = ["y", 0.71] や ["d", 8.05]）が分かっているので、視線がその鉛直面を通る点を、曲面が通るべき点とする
  T = 鼻先の輪郭（読み取った縁の接線の向きに、投影した曲面のいちばん外側の点を比べる）
  BU / BL = 帯の上端・下端（高さ z を d の関数とする）
  H1 / H2 / H3 = 前頭カバーの継ぎ目（(y, z) 平面の閉曲線。中心からの距離を角度の関数とする）。
       H1 は東京寄りの E223 形、H2 は J 編成の E224 形（E3 系と併結するため、カバーが中央で割れる）、H3 は N 編成の E224 形
  W = 前面窓の外周（同上。縦を 2 倍にして測る）
  K1〜K4 = 架線の影。まっすぐな電線の影は、太陽と電線を含む 1 つの平面で車体を切った線になる。その平面も未知数にする。
       輪郭に現れない、前面窓の横から乗務員扉までの肩の形は、この線で決まる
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
from hull import CA, CD, END, KN, Hull, _root  # noqa: E402

FILE = os.environ.get("E2_PHOTOS", os.path.join(HERE, "photos.json"))
OUT = os.environ.get("E2_SHAPE_OUT", HERE)        # 書き出し先（試しに解くときに変える）
PH = json.load(open(FILE, encoding="utf-8"))
CAMS = list(PH["photos"])
BOGIE = 25.7 - 17.5 - 3.75               # 先端から台車中心（全長 25,700、台車中心間 17,500、連結面から台車中心 3,750 mm）
# 客室窓の 1 枚目の前縁。写真だけでは先頭部の前後の縮尺が決まらない（3 % 伸ばしても残差が変わらない）ので、公表の全長と、
# 側面から撮った中間車の車端の寸法（連結面から窓 5.65 m と 3.67 m）から決める: 25.70 - 5.65 - 10 x .98 - .35 = 9.90、25.70 - 3.67 - 12 x .98 - .35 = 9.92
WINDOW = 9.91
HALF, TOP, REAR = 1.69, 3.70, 25.46                  # 車体の半幅・屋根の高さ（公表の全幅 3,380 mm、全高 3,700 mm）
BK = np.array([0, .04, .15, .4, .75, 1.2, 1.7, 2.3, 3.0, 3.9, 4.8, 5.8, 7.2, 9.2])   # 帯の高さの節点 d。sqrt(d) で補間
HK = np.radians([0, 20, 40, 58, 72, 84, 96, 108, 122, 140, 160, 180])               # 継ぎ目の角度の節点（真上から）
WK = np.radians([0, 18, 34, 48, 60, 72, 84, 94, 104, 114, 124, 134, 146, 162, 180])   # 前面窓の角度の節点（真上から）
HG = ["H1", "H2", "H3"]                  # 継ぎ目の群
HC, WC = (1.22, 1.), (3.05, 2.)         # 継ぎ目・前面窓の中心の高さと、縦の倍率（(y, 倍率×(z−中心)) 平面で測る）
KG = sorted({c["type"] for c in PH["curves"] if c["type"][0] == "K"})                 # 影の群。1 つにつき未知数 4 個
DN = ["bogie", "win223", "win224", "ywin"]                                       # 台車中心、客室窓の 1 枚目の中心（E223 / E224）、窓の所の半幅
PITCH, WHEELS = .98, (1.25, 16.25, 18.75)                                         # 窓の間隔（座席の間隔）、台車中心からの車軸の位置
CURVES = [(f"{c['type']}{i}", c["type"], c["photo"], np.array(c["pts"], float), np.array(c["nrm"], float), c.get("box"), c.get("weight", 1.)) for i, c in enumerate(PH["curves"])]
PLANE = {f"{c['type']}{i}": c["plane"] for i, c in enumerate(PH["curves"]) if "plane" in c}
NAMES = sorted({a.split(".")[0] for v in PH["points"].values() for a in v})
CTR, OFF = {"JT", "JB"}, {"WP", "JT", "JB"}                                 # 中心線の点、外板から離れた点
EDGE = np.array(PH["skirt_edge"])          # 台車の開口の前縁（P02 と P03 の左右で三角測量した点。左右の差は 1〜3 cm）
UPRIGHT = [("CF", "GFt", "GFb"), ("CR", "GRt", "GRb"), ("PF", "PFt", "PFb"), ("PR", "PRt", "PRb")]      # 乗務員扉の握り棒の溝と客用扉の縁は鉛直（d が同じ）
ONBAND = {"CF": "BU", "CR": "BU", "PF": "BU", "PR": "BU", "EE": "BU"}  # 帯の線の上にある点

# 未知数の並び: 曲面、補正、帯 2 本、継ぎ目、前面窓、前後位置、カメラ 10 個ずつ、点
FIX = {("W", 0), ("Hu", 0), ("Hl", 0)}
COEF = [(k, i) for k in KN for i in range(len(KN[k])) if (k, i) not in FIX]
nS, nA, nD, nB = len(COEF), len(CA), len(CD) - 1, len(BK)
iK = nS
iB = iK + nD * nA
iH = iB + 2 * nB
iW = iH + len(HG) * len(HK)
iD = iW + len(WK)
iC = iD + len(DN)
NC = 14                                 # カメラ 10 個（ln 焦点距離、向き 3、位置 3、歪み、画像中心 2）と、前方の線路の曲がり 4 個
iP = iC + NC * len(CAMS)
iX = iP + 3 * len(NAMES)
iE = iX + 4 * len(KG)                   # 影の平面（法線の角度、電線の横の傾き、位置、電線のたるみ）
SOFT = ("prior", "eq", "wire", "skin", "rough", "flow", "fair", "lens", "line")             # 写真の線・点ではない条件


def shape(x):
    c = {k: np.zeros(len(KN[k])) for k in KN}
    for v, (k, i) in zip(x[:nS], COEF):
        c[k][i] = v
    return Hull(c, np.r_[np.zeros((1, nA)), x[iK:iB].reshape(nD, nA)])


def cam(x, k):
    i = iC + NC * CAMS.index(k)
    return x[i:i + NC]


def F(h, p):
    return h.inside(p[..., 0], p[..., 1], p[..., 2])


# ---- カメラ ---------------------------------------------------------------------
def rays(k, c, uv):
    """画素 → 視線の始点・向き (d, y, z)"""
    w, h = PH["photos"][k]["size"]
    R = Rotation.from_rotvec(c[1:4]).as_matrix()
    p = (uv - [w / 2, h / 2] - c[8:10] * w) / np.exp(c[0])
    p = p * (1 + c[7] * (p * p).sum(1))[:, None]
    q = np.c_[p, np.ones(len(uv))] @ R
    return np.repeat(c[4:7][None], len(uv), 0) * [-1, 1, 1], q * [-1, 1, 1], np.exp(c[0])


def pixels(x, k, X):
    """点 (d, y, z) → 画素"""
    c, size = cam(x, k), PH["photos"][k]["size"]
    R = Rotation.from_rotvec(c[1:4]).as_matrix()
    q = (np.asarray(X, float) * [-1, 1, 1] - c[4:7]) @ R.T
    p = q[:, :2] / q[:, 2:]
    r2 = (p * p).sum(1)[:, None]
    return np.exp(c[0]) * p * (1 - c[7] * r2 + 3 * (c[7] * r2) ** 2) + np.array(size) / 2 + c[8:10] * size[0]


def clip(o, r, lo, hi):
    q = np.where(abs(r) < 1e-9, 1e-9, r)
    a, b = (np.array(lo) - o) / q, (np.array(hi) - o) / q
    return np.minimum(a, b).max(1), np.maximum(a, b).min(1)


def grad(h, X, e=1e-3):
    return np.stack([F(h, X + e * v) - F(h, X - e * v) for v in np.eye(3)], -1) / (2 * e)


# ---- 面の上の線。G = 0 が線、G は長さの単位 [m] ------------------------------------------
def band(x, typ):
    i = iB + nB * (typ == "BL")
    f = CubicSpline(np.sqrt(BK), x[i:i + nB], bc_type=("natural", (1, 0.)))
    return lambda d: f(np.sqrt(np.clip(d, 0, BK[-1])))


def loop(x, typ):
    """閉曲線の半径（角度 0〜π の関数。左右対称）"""
    k, i = (WK, iW) if typ == "W" else (HK, iH + len(HK) * HG.index(typ))
    return CubicSpline(k, x[i:i + len(k)], bc_type=((1, 0.), (1, 0.)))


def plane(x, typ, X):
    """影の平面からの距離。電線は線路とほぼ平行で、たるみの分だけ上下に放物線になる"""
    t, a, e, s = x[(i := iX + 4 * KG.index(typ)):i + 4]
    u = X[:, 0] - 4.
    return np.cos(t) * X[:, 1] + np.sin(t) * (X[:, 2] - s * u * u) + a * u - e


def wire(x):
    """電線の傾き（車体に対して 2 %。たるんだちょう架線の影 K3 は 5 %）と、たるみの許容値。
    ちょう架線の曲がりは、重さ 4 kg/m ÷ 張力 24.5 kN から 1/2 × .0017 = .0008 [1/m]。トロリ線はほぼ 0。
    P01・P02 は、断面が一定の客室部分まで影が続くので、傾きもたるみもほぼ写真から決まる"""
    v = x[iX:iE].reshape(-1, 4)
    return np.r_[v[:, 1] / [.05 if g == "K3" else .02 for g in KG], (v[:, 3] - .0008) / .0006]


def G(x, typ, X):
    if typ in KG:
        return plane(x, typ, X)
    if typ in ("BU", "BL"):
        return X[:, 2] - band(x, typ)(X[:, 0])
    c, m = WC if typ == "W" else HC
    y, z = np.abs(X[:, 1]), (X[:, 2] - c) * m
    return np.hypot(y, z) - loop(x, typ)(np.arctan2(y, z))


def newton(h, o, r, t, it=1):
    """視線と面の交点を、近くの t から詰める"""
    L = np.linalg.norm(r, axis=1)
    e = 2e-4 / L
    for _ in range(it):
        a, b = F(h, o + r * (t + e)[:, None]), F(h, o + r * (t - e)[:, None])
        g = (a - b) / (2 * e)
        t = t - np.clip(.5 * (a + b) / np.where(abs(g) < .02 * L, .02 * L * np.sign(g + 1e-12), g), -.05 / L, .05 / L)
    return t


TU, TA = np.linspace(.02, 1.05, 38) ** 2, np.radians(np.linspace(0, 180, 46))         # 鼻先の網目（距離、断面のまわりの角度）


def nose(h):
    """鼻先の面の上の点 (d, y, z)。左右両側"""
    D, A = (a.ravel() for a in np.meshgrid(TU, TA, indexing="ij"))
    q = h.params(D)
    zc, sy, sz = q["zw"], np.sin(A), np.cos(A)
    r = _root(lambda t: h.inside(D, t * sy, zc + t * sz, q), np.zeros(D.size), np.full(D.size, 2.5), 22)
    X = np.c_[D, r * sy, zc + r * sz]
    return np.r_[X, X * [1, -1, 1]]


def onto(h, X):
    """点を勾配の向きに動かして、面の上に載せる"""
    g = grad(h, X)
    return X - g * (F(h, X) / np.maximum((g * g).sum(1), 1e-6))[:, None]


def peak(h, o, r, t, w):
    """視線の上で、F が最大になる t を、t ± w の中で詰める"""
    i = np.arange(len(t))
    for _ in range(3):
        TT = t[:, None] + w[:, None] * np.linspace(-1, 1, 9)[None]
        t = TT[i, F(h, o[:, None] + r[:, None] * TT[..., None]).argmax(1)]
        w = w / 4
    return t


def march(x):
    """線ごとに、読み取り点を画像の上で線に直角に動かして、モデルの線に載る位置（足）を求める。
    戻り値: 線ごとの (足での t, 1/傾き [画素/m], 当たったか, 足までの画素, 重み)。
    誤差はこの足のまわりで線形化するので、t と傾きを固定しても微分が正しくなる"""
    h, st = shape(x), {}
    N = nose(h)
    for n, typ, k, p, nr, box, _ in CURVES:
        c = cam(x, k)
        if typ == "E":
            continue
        if typ == "T":
            q = pixels(x, k, N)
            u = nr * np.sign(((p - q.mean(0)) * nr).sum(1))[:, None]            # 外向きの法線
            st[n] = (N[(q @ u.T).argmax(0)], u)
            continue
        o, r, f = rays(k, c, p)
        lo, hi = (-.4, -1.95, .05), (box or [0, REAR])[1]
        t0, t1 = clip(o, r, (box[0] if box else -.4, *lo[1:]), (hi, 1.95, 3.95))
        t0 = np.maximum(t0, .3)
        t1 = np.maximum(t1, t0 + 1e-3)
        T = t0[:, None] + (t1 - t0)[:, None] * np.linspace(0, 1, 160)[None]
        V = F(h, o[:, None] + r[:, None] * T[..., None])
        w = (t1 - t0) / 159
        i, m = np.arange(len(p)), None
        if typ == "S":
            t, ok = peak(h, o, r, T[i, V.argmax(1)], w), np.ones(len(p), bool)

            def value(d, t):
                o, r, _ = rays(k, c, p + d[:, None] * nr)
                t = peak(h, o, r, t, w * .5)
                return F(h, o + r * t[:, None]), t
        else:
            j = (V > 0).argmax(1)
            ok = (V > 0).any(1) & (j > 0)
            a, b = T[i, np.maximum(j - 1, 0)], T[i, j]
            for _ in range(16):
                u = .5 * (a + b)
                q = F(h, o + r * u[:, None]) > 0
                a, b = np.where(q, a, u), np.where(q, u, b)
            t = np.where(ok, b, 1.)
            if not ok.all():                        # 面から外れた視線は、最も近づく所を使う
                u = ~ok
                t[u] = peak(h, o[u], r[u], T[u, V[u].argmax(1)], w[u])

            def value(d, t):
                o, r, _ = rays(k, c, p + d[:, None] * nr)
                t = newton(h, o, r, t, 2)
                X = o + r * t[:, None]
                return np.where(np.abs(F(h, X)) < .01, G(x, typ, X), np.nan), t
        m, d, s = t / f, np.zeros(len(p)), None      # m = 1 画素が何 m か（視線に直角な面で）
        for q in range(3):
            (v, tt), (v1, _), (v2, _) = value(d, t), value(d + .6, t), value(d - .6, t)
            g = (v1 - v2) / 1.2
            g = np.where(np.isfinite(g), g, m)
            g = np.where(g < 0, -1, 1) * np.clip(np.abs(g), .3 * m, 8 * m)
            if q == 2:
                break
            e = np.where(np.isfinite(v) & ok, np.clip(-v / g, -12, 12), 0)
            d, t = d + e, np.where(np.isfinite(v), tt, t)
        o, r, _ = rays(k, c, p + d[:, None] * nr)
        t = peak(h, o, r, t, w * .5) if typ == "S" else np.where(ok, newton(h, o, r, t, 2), t)
        u = np.ones(len(p))
        if typ != "S":                              # 面をかすめる視線は交点が飛びやすいので、重みを滑らかに 0 にする
            q = grad(h, o + r * t[:, None])
            q = np.abs((q * r).sum(1)) / np.linalg.norm(q, axis=1) / np.linalg.norm(r, axis=1)
            u = np.where(ok, np.clip((q - .06) / .14, 0, 1), 0)
        st[n] = (t, 1 / g, ok, d, u * u * (3 - 2 * u))
    return st


# ---- 誤差 -----------------------------------------------------------------------
def residual(x, st, only=None):
    """[(名前, 誤差)]。写真の線と点は画素、そのほかは許容値で割った値"""
    h, out = shape(x), []
    for n, typ, k, p, _, _, wt in CURVES:
        if typ == "T" and only in (None, "shape", k):
            X, u = st[n]
            out.append((n, ((pixels(x, k, onto(h, X)) - p) * u).sum(1) * PH["photos"][k]["weight"] * wt))
        if typ == "E" and only in (None, "shape", k):
            (a, v), (o, r, f) = PLANE[n], rays(k, cam(x, k), p)
            j = "dy".index(a)
            t = (v - o[:, j]) / r[:, j]
            out.append((n, F(h, o + r * t[:, None]) * f / t * PH["photos"][k]["weight"] * wt))
    use = [c for c in CURVES if c[1] not in "TE"]
    use = [c for c in use if only is None or (only != "P" and (only == "shape" or (only == "line" and c[1] != "S" and c[1] not in KG) or (only == "wire" and c[1] in KG) or only == c[2]))]
    ray = {k: rays(k, cam(x, k), np.concatenate([c[3] + st[c[0]][3][:, None] * c[4] for c in use if c[2] == k])) for k in {c[2] for c in use}}
    pos, B = dict.fromkeys(ray, 0), []
    for n, typ, k, p, *_ in use:
        i = slice(pos[k], pos[k] + len(p))
        pos[k] = i.stop
        B.append((ray[k][0][i], ray[k][1][i], ray[k][2]))
    if use:
        o, r = (np.concatenate([b[i] for b in B]) for i in (0, 1))
        t, sl, hits, d, u = (np.concatenate([st[c[0]][i] for c in use]) for i in range(5))
        m = hits & ~np.concatenate([np.full(len(c[3]), c[1] == "S") for c in use])
        t = t.copy()
        t[m] = newton(h, o[m], r[m], t[m])
        X = o + r * t[:, None]
        v0 = F(h, X)
    j = 0
    for (n, typ, k, p, _, _, wt), (_, _, f) in zip(use, B):
        i = slice(j, j + len(p))
        j = i.stop
        w = PH["photos"][k]["weight"] * wt
        out.append((n, ((v0[i] if typ == "S" else G(x, typ, X[i])) * sl[i] - d[i]) * u[i] * w))
        if typ != "S":
            out.append(("miss" + n, np.where(hits[i], 0, v0[i] * f / t[i]) * w))         # 面から外れた分
    if only == "wire":
        return [*out, ("wire", wire(x))]
    if only == "line":
        out.append(("line", lines(x)))
        out.append(("eq", points_eq(h, x)))
        return out
    P, D = x[iP:iX].reshape(-1, 3), dict(zip(DN, x[iD:iC]))
    for k in CAMS:
        if only not in (None, "P", k):
            continue
        ph, f = PH["photos"][k], PH["photos"][k]["weight"] * PH["photos"][k].get("points", 1.)
        obs = PH["points"].get(k, {})
        if obs:
            X = P[[NAMES.index(a.split(".")[0]) for a in obs]].copy()
            X[:, 1] *= [{"R": -1, "C": 0}.get(a.split(".")[1], 1) for a in obs]
            w = np.array([PH["point_weight"].get(a.split(".")[0], 1.) for a in obs])
            out.append(("pt" + k, ((pixels(x, k, X) - np.array(list(obs.values()), float)) * w[:, None] * f).ravel()))
        for i, (car, side, us) in enumerate(PH["windows"].get(k, [])):
            u = np.array(us, float)
            X = np.c_[D[car] + PITCH * np.arange(len(u)), np.full(len(u), side * D["ywin"]), np.full(len(u), 2.35)]
            out.append((f"win{k}", (pixels(x, k, X)[:, 0] - u) * f))
        w = PH["wheels"].get(k)
        if w:
            X = np.array([[D["bogie"] + WHEELS[i], w["side"] * .80, 0.] for i, _ in w["obs"]])
            out.append(("whl" + k, ((pixels(x, k, X) - np.array([p for _, p in w["obs"]], float)) * f * .6).ravel()))
        c = cam(x, k)
        if k in PH["rails"]:
            out.append(("rail" + k, rails(x, k) * f * .5))
            out.append(("lens_rail" + k, c[10:14] / [.08, .3, 1., 1.]))
        out.append(("lens" + k, np.r_[(c[0] - np.log(ph["f"][0] * ph["size"][0])) / ph["f"][1], c[7] / ph.get("k1", .05), c[8:10] / ph.get("pp", .004)]))
    if only in CAMS:
        return out
    out.append(("skin", F(h, P) * np.array([0 if n in OFF else 200. for n in NAMES])))
    out.append(("eq", points_eq(h, x)))
    if only == "P":
        return out
    out.append(("line", lines(x)))
    out.append(("wire", wire(x)))
    out.append(("prior", prior(h, x)))
    out.append(("rough", rough(h.C)))
    out.append(("flow", flow(h)))
    out.append(("fair", fair(h)))
    return out


def rails(x, k):
    """列車の前のレール（高さ 0、中心の間隔 1.5 m）と読み取り点の、横のずれ [画素]。線路の曲がりは s = 前方への距離の 3 次式"""
    c, e = cam(x, k), []
    s = np.linspace(-15, min(80., .7 * abs(c[4])), 160)
    u = s / 10
    y = c[10] + c[11] * u + c[12] * u ** 2 + c[13] * u ** 3
    for y0, uv in PH["rails"][k]:
        q = pixels(x, k, np.c_[-s, y + y0, np.zeros(len(s))])
        for p in np.array(uv, float):
            i = int(np.clip(((q - p) ** 2).sum(1).argmin(), 1, len(s) - 2))
            t = (q[i + 1] - q[i - 1]) / np.linalg.norm(q[i + 1] - q[i - 1])
            e.append((p - q[i])[0] * t[1] - (p - q[i])[1] * t[0])
    return np.array(e)


def points_eq(h, x):
    """点どうしの条件: 中心線の上、帯の上、扉の縁が鉛直"""
    P, e = dict(zip(NAMES, x[iP:iX].reshape(-1, 3))), []
    for n, p in P.items():
        if n in CTR:
            e.append(p[1] / .003)
        if n in ONBAND:
            e.append((p[2] - band(x, ONBAND[n])(p[0])) / .003)
    e += [(P[b][0] - P[g[0]][0]) / .005 for g in UPRIGHT for b in g[1:]]
    D = dict(zip(DN, x[iD:iC]))
    e.append(F(h, np.array([15., D["ywin"], 2.35])) / .003)
    e += [(D["bogie"] - BOGIE) / .008, (D["win223"] - WINDOW) / .01, (D["win224"] - WINDOW) / .01]
    return np.concatenate([np.array(e, float), F(h, EDGE) / .006])


def lines(x):
    """面の上の線が滑らかに変わる条件"""
    q = lambda k, v, s: np.diff(np.diff(v) / np.diff(k)) * (k[-1] - k[0]) / len(k) / s
    s, H = np.sqrt(BK), x[iH:iW].reshape(len(HG), -1)
    return np.concatenate([q(s, x[iB:iB + nB], .25), q(s, x[iB + nB:iH], .25), np.diff(x[iB:iB + 3]) / .03, np.diff(x[iB + nB:iB + nB + 3]) / .03, *[q(HK, h, .5) for h in H], (H[0] - H[2]) / .05, (H[1] - H[2]) / .05, q(WK, x[iW:iD], .5),
                           (x[iB:iB + nB] - x[iB + nB:iH] - .1)[1:] / .05])


def rough(C):
    """補正は小さく、滑らかに"""
    u = np.sqrt(CD) * 5
    a = np.diff(np.diff(C, axis=0) / np.diff(u)[:, None], axis=0)
    E = np.c_[C[:, 1:2], C, C[:, -2:-1]]
    s = .06 * np.minimum(CD[1:, None] / 1.0, 1) ** 1.2                           # 先端では小さく
    return np.concatenate([(C[1:] / s).ravel(), (a / .06).ravel(), (np.diff(E, 2, axis=1)[1:] / s / .6).ravel()])


FLOW = .010     # その許容値 [m]
FD, FZ = np.meshgrid(np.arange(2.4, 9.6, .5), np.arange(.5, 2.8, .2), indexing="ij")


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


FAIR = (.010, .024)     # 前後方向・まわり方向の許容値 [m]
RD, RA = np.meshgrid(np.arange(.6, 12.4, .4), np.radians(np.arange(0, 121, 7.5)), indexing="ij")


# 前面窓の横の谷（影の線で決まる）と、客室の屋根が始まる d = 7.4〜7.9 m の短い坂（黒い長方形の縁とドームの縁で決まる）は、はっきり曲がるので、そこだけゆるめる
VALLEY = 1 + 2.5 * np.exp(-((RD[:, :1] - 4.4) / 1.3) ** 2) + 5 * np.exp(-((RD[:, :1] - 7.6) / .9) ** 2)


def radius(h, D, A):
    """中心 zp(d) から角度 A の向きに測った、曲面までの距離"""
    d, sy, sz, zc = D.ravel(), np.sin(A).ravel(), np.cos(A).ravel(), h.zp(np.minimum(D.ravel(), hull.ZD[-1]))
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
    a = np.diff(R, 3, axis=0) / FAIR[0] / VALLEY[1:-2] ** .5
    b = np.diff(np.c_[R[:, 2:0:-1], R], 3, axis=1) / FAIR[1] / VALLEY
    w = np.clip((7.6 - RD[:, :1]) / 2, 0, 1)                                     # 箱形の車体には肩の角がある
    return np.concatenate([a.ravel(), (b * w).ravel()])


TOL = .003      # 全高の許容値 [m]


def prior(h, x):
    """公表寸法（全幅 3.38 m、全高 3.70 m）と、係数が d に対して滑らかに変わる条件"""
    c, e = h.c, np.array([END, 13.])
    T = lambda y, z: F(h, np.stack([e, e * 0 + y, e * 0 + z], 1))
    pr = [*(T(0, TOP) / TOL), *(T(HALF, c["zw"][-1]) / .0005), (c["zw"][-1] - 1.35) / .25, (c["ln"][-1] - .08) / .06, (c["cr"][-1] - .12) / .06]
    lam = dict(W=.05, zw=.05, Hu=.06, Hl=.05, fy=.08, fz=.08, cr=.03, ln=.02, gy=.12, gz=.12, Zc=.08, ac=.3, pc=.4, kv=.08)
    for k in KN:
        xk = np.sqrt(KN[k]) if k in hull.SQ else np.array(KN[k], float)
        ramp = 1 + 4 * np.exp(-((np.array(KN[k][1:-1]) - 7.6) / .7) ** 2)            # 客室の屋根が始まる短い坂
        pr += list(np.diff(np.diff(c[k]) / np.diff(xk) * (xk[-1] - xk[0]) / len(xk)) / lam[k] / ramp * .5)
    for k, sg in PH["prior_width"].items():
        pr += list((c[k] - np.array(PH["start"][k])) / sg)
    for k in ("fy", "fz", "gy", "gz"):
        pr += list(np.maximum(.08 - c[k], 0) / .01)
    ridge = .15 * np.exp(-((np.array(KN["cr"]) - 7.2) / 2.) ** 4)                    # ドームの脇では、肩が稜線になって甲板より高く立つ（反りが負）
    pr += list(np.maximum(-np.r_[c["cr"] + ridge, c["ln"], c["ac"], c["kv"] - .05], 0) / .005)
    pr += [(c["zw"][0] - c["zw"][1]) / .05]
    dd = np.arange(6., 11.5, .5)
    pr += list(np.maximum(F(h, np.stack([dd, 0 * dd, 0 * dd + TOP], 1)), 0) / TOL)     # 全高 3.70 m を超えない
    dd, yy, zz = (v.ravel() for v in np.meshgrid(np.arange(7.5, 11.6, .5), [0, .5, .8, 1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.55, 1.6], np.arange(3.1, 3.71, .05), indexing="ij"))
    a, b = (F(h, np.stack([v, yy, zz], 1)) for v in (dd, 0 * dd + END))
    e = (a - b) * np.exp(-(b / .04) ** 2)                                        # 客室は一定断面の形材（d = 10 m から）。その前の肩は、この断面の外へ出ない
    pr += list(np.where(dd < 9.9, np.maximum(e, 0) / .0015, e / .003))
    pr += list(np.minimum(np.r_[np.diff(c["Hu"][:10]), np.diff(c["Hl"])], 0) / .01)
    pr += list(np.minimum(np.diff(c["W"]), 0) / .004)                            # 幅は後ろへ向かって狭くならない
    dd, zz = np.meshgrid([4.0, 4.3, 4.6, 4.9, 5.3, 6.0, 6.8, 7.6, 8.4], [.6, .8, .9, 1.0, 1.1, 1.2, 1.3, 1.4, 1.6])
    pr += list(np.maximum(F(h, np.stack([dd, dd * 0 + HALF, zz], -1).reshape(-1, 3)), 0) / .001)   # 全幅 3.38 m を超えない
    dd, zt = np.array([.05, .08, .12, .16, .21, .27, .33, .4, .48, .57, .67, .78, .9]), 1.5
    q = h.params(dd)
    for _ in range(2):
        zt = h.top(q, 0 * dd) + h.corr(dd, 0 * dd, zt)
    pr += list(np.maximum(np.diff(np.diff(zt) / np.diff(dd)), 0) / .05)               # 鼻先の上面の縦断面はへこまない
    q = h.params(np.array([2.1, 2.7, 3.8, 5.6, 9.2]))                                # 床下（写真の外）の底の高さ
    pr += list((q["zw"] - q["Hl"] - [-.05, -.02, .10, .20, .20]) / [.04, .04, .06, .05, .05])      # 前の 3 点は、スカートの縁（z = .19）で切る
    return np.array(pr)


# ---- 最小二乗（Levenberg–Marquardt、外れ値に強い重み） ------------------------------------
def kind(j):
    if j < iB:
        return "shape"
    if j < iD:
        return "line"
    if j < iC:
        return "P"
    if j < iP:
        return CAMS[(j - iC) // NC]
    return "P" if j < iX else "wire"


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


def steps(n):
    hs = np.full(n, 1e-4)
    for i in range(len(CAMS)):
        j = iC + NC * i
        hs[j + 1:j + 4], hs[j + 4:j + 8] = 1e-5, 1e-3
    return hs


def total(L):
    """最小にする値: 条件は二乗、写真の線・点は外れ値に強い重み"""
    return sum(np.sum(e * e if n in SOFT or n.startswith("lens") else 8 * (np.sqrt(1 + e * e / 4) - 1)) for n, e in L)


def solve(x, pool, it=15, mu=1e-3, tol=2e-3, free=None):
    vec = lambda L: np.concatenate([e for _, e in L])
    hs = steps(len(x))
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
    """写真 k の線と点をすべて外して解き、その曲面のまま k のカメラ（と、k に写る影の平面）だけを合わせる。
    元の解のすぐ近くには浅い谷があり、そこから始めると動かないことがある（P11）。そこで係数を 2 mm と 10 mm ほど
    ずらした 2 つの出発点から解き、値の小さいほうを採る。
    戻り値: k の輪郭・帯・継ぎ目・窓・影のずれ [画素]、倍率、曲面の動き [mm]（先端から 0.6〜12.2 m の中央値、95 %、最大）"""
    global CURVES
    x0, ph, everything = np.array(PH["solution"]), PH["photos"][k], CURVES
    w0 = ph["weight"]
    ph["weight"] = 0.
    keep = sys.stdout
    with open(os.devnull, "w") as sys.stdout:
        rng, best = np.random.default_rng(1), (np.inf, None)
        for sd in (.002, .010):
            y = x0.copy()
            y[:iC] += rng.normal(0, sd, iC)
            y = solve(y, Serial, it=12, mu=1e-2, tol=1e-4)
            best = min(best, (total(residual(y, march(y))), y), key=lambda b: b[0])
        x = best[1]
    sys.stdout = keep
    ph["weight"] = w0
    CURVES = [c for c in CURVES if c[2] == k]
    i0 = iC + NC * CAMS.index(k)
    js = np.r_[i0:i0 + NC, [iX + 4 * i + j for i, g in enumerate(KG) for j in range(4) if any(c[1] == g for c in CURVES)]].astype(int)
    vec = lambda y, st: np.concatenate([*(e for _, e in residual(y, st, k)), wire(y)])
    rob = lambda r: np.sum(8 * (np.sqrt(1 + r * r / 4) - 1))
    x[js] = x0[js]
    hs, mu, st = steps(len(x))[js], 1e-3, march(x)
    r = vec(x, st)
    for _ in range(20):
        J = np.zeros((len(r), len(js)))
        for j in range(len(js)):
            y = x.copy()
            y[js[j]] += hs[j]
            J[:, j] = (vec(y, st) - r) / hs[j]
        w = (1 + r * r / 4) ** -.25
        A, g = (J * w[:, None]).T @ (J * w[:, None]), (J * w[:, None]).T @ (r * w)
        for _ in range(8):
            y = x.copy()
            y[js] -= np.linalg.solve(A + mu * np.diag(np.diag(A) + 1e-12), g)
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
    rms = lambda ts: float(np.sqrt(np.mean(np.concatenate(v) ** 2))) / w0 if (v := [R[c[0]] / c[6] for c in CURVES if c[1] in ts]) else float("nan")
    c = cam(x, k)
    ppm = np.exp(c[0]) / np.linalg.norm(c[4:7] - [-1.5, 0, 1.2])
    move = abs(radius(shape(x), RD, RA) - radius(shape(x0), RD, RA)) * 1000
    e = rms(("S", "T", "E")), rms(("BU", "BL")), rms(HG), rms(("W",)), rms(KG)
    CURVES = everything
    return k, *e, ppm, *np.percentile(move, [50, 95]), float(move.max())


# ---- 表示と保存 ------------------------------------------------------------------
def report(x):
    """写真ごとの誤差（二乗平均）[画素] を表示する"""
    R = residual(x, march(x))
    typ = {c[0]: (c[1], c[2], c[6]) for c in CURVES}
    rms = lambda v: float(np.sqrt(np.mean(np.concatenate(v) ** 2))) if v else float("nan")
    out = {}
    print("  写真   輪郭    帯  継ぎ目  前面窓    影     点  客室窓   車輪  レール   [画素、二乗平均]   倍率 [画素/m]   焦点距離/幅   カメラ d, y, z [m]")
    for k in CAMS:
        w = PH["photos"][k]["weight"]
        g = lambda ts: rms([e / w / typ[n][2] for n, e in R if n in typ and typ[n][1] == k and typ[n][0] in ts])
        q = lambda s, f=1.: rms([e / w / f for n, e in R if n == s + k])
        c = cam(x, k)
        ppm = np.exp(c[0]) / np.linalg.norm(c[4:7] - [-1.5, 0, 1.2])
        out[k] = (g(("S", "T", "E")), g(("BU", "BL")), g(HG), g(("W",)), g(KG), q("pt"), q("win"), q("whl", .6), q("rail", .5), ppm)
        print(f"  {k:4s}" + "".join(f"{v:7.2f}" for v in out[k][:9]) + f"{ppm:18.0f}{np.exp(c[0]) / PH['photos'][k]['size'][0]:12.2f}     {-c[4]:.1f}, {c[5]:.1f}, {c[6]:.1f}")
    return out


def meet(h, k, x, uv):
    """画素の視線が最初に曲面に当たる点 (d, y, z)"""
    o, r, _ = rays(k, cam(x, k), np.asarray(uv, float))
    t0, t1 = clip(o, r, (-.4, -1.95, -.3), (26., 1.95, 3.95))
    T = t0[:, None] + (t1 - t0)[:, None] * np.linspace(0, 1, 1200)[None]
    V = F(h, o[:, None] + r[:, None] * T[..., None])
    j, i = np.maximum((V > 0).argmax(1), 1), np.arange(len(o))
    X = o + r * (T[i, j - 1] - _root(lambda u: -F(h, o + r * (T[i, j - 1] + u * (T[i, j] - T[i, j - 1]))[:, None]), 0 * t0, 0 * t0 + 1) * (T[i, j - 1] - T[i, j]))[:, None]
    return X[(V > 0).any(1)]


def own_band(x):
    """E223 形だけの帯の高さ。先端の 2 m では塗り分けが車によって 1〜3 cm 違う（E223 形は E224 形より平らに回り込む）
    ので、共通の解からの差を、E223 形の写真だけから求める。写真ごとの重みは同じにする"""
    h, out, n = shape(x), [], int(np.searchsorted(BK, 2.3)) + 1
    s = np.sqrt(BK[:n])
    for typ in ("BU", "BL"):
        A, b = [], []
        for k in CAMS:
            q = [c[3] for c in CURVES if c[1] == typ and c[2] == k]
            if not q or not PH["photos"][k]["car"].startswith("E223"):
                continue
            X = meet(h, k, x, np.concatenate(q))
            X = X[X[:, 0] < BK[n - 1]]
            e = X[:, 2] - band(x, typ)(X[:, 0])
            M = np.stack([np.interp(np.sqrt(np.maximum(X[:, 0], 0)), s, v) for v in np.eye(n)], 1)
            w = 1 / np.sqrt(len(e)) / np.maximum(np.abs(e) / .02, 1) ** .5
            A.append(M * w[:, None])
            b.append(e * w)
        D = np.diff(np.diff(np.eye(n), axis=0) / np.diff(s)[:, None], axis=0) * .12                # 滑らかに
        A += [D, np.eye(n)[-1:] * 100, np.eye(n) * .1]                                            # 2.3 m で共通の解につなぐ
        v = np.linalg.lstsq(np.vstack(A), np.concatenate([*b, np.zeros(len(D) + 1 + n)]), rcond=None)[0]
        i = iB + nB * (typ == "BL")
        out.append(x[i:i + nB] + np.r_[v, np.zeros(nB - n)])
    return out


def write(x):
    own = own_band(x)
    h, r = shape(x), lambda a: [round(float(v), 4) for v in a]
    P = x[iP:iX].reshape(-1, 3)
    json.dump(dict(_comment="photo.py が写真の読み取り点から最小二乗で求めた値。座標は hull.py と同じ（d=先端からの距離, y=左, z=レール上面から, m）",
                   coef={k: r(v) for k, v in h.c.items()}, corr=[r(v) for v in h.C], band_d=r(BK), band_top=r(x[iB:iB + nB]), band_bottom=r(x[iB + nB:iH]), band_top_e223=r(own[0]), band_bottom_e223=r(own[1]),
                   cover_centre=HC, cover_angle=r(HK), cover_radius=r(x[iH:iH + len(HK)]), cover_radius_split=r(x[iH + len(HK):iH + 2 * len(HK)]), cover_radius_n=r(x[iH + 2 * len(HK):iW]), window_centre=WC, window_angle=r(WK), window_radius=r(x[iW:iD]),
                   along=dict(zip(DN, r(x[iD:iC]))), points={n: r(p) for n, p in zip(NAMES, P)}),
              open(os.path.join(OUT, "shape.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    s = open(FILE, encoding="utf-8").read()
    i = s.index('"solution":')
    open(os.path.join(OUT, "photos.json"), "w", encoding="utf-8").write(s[:i] + '"solution":' + json.dumps([float("%.9g" % v) for v in x], separators=(",", ":")) + "}\n")


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    X = np.array(PH["solution"])
    if "--holdout" in sys.argv:
        ks = [a for a in sys.argv if a in PH["photos"]] or CAMS
        print("外した写真  輪郭    帯  継ぎ目  前面窓    影 [画素]  倍率 [画素/m]   曲面の動き [mm] 中央値   95 %    最大", flush=True)
        with mp.Pool(min(4, os.cpu_count() or 1), maxtasksperchild=1) as pool:
            for k, *e, ppm, a, b, c in pool.imap(holdout, ks, chunksize=1):
                print(f"  {k:6s}" + "".join(f"{v:8.2f}" for v in e) + f"{ppm:14.0f}" + " " * 19 + "".join(f"{v:9.1f}" for v in (a, b, c)), flush=True)
        sys.exit()
    if "--solve" in sys.argv:
        with mp.Pool(min(4, os.cpu_count() or 1)) as pool:
            X = solve(X, pool)
        write(X)
    report(X)
