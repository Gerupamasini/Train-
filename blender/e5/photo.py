"""先頭形状の写真計測（E5 系・E6 系共通。numpy / scipy だけで動く。bpy は使わない）。

  python3 blender/e5/photo.py            今の shape.json で、写真ごとの誤差を表示する
  python3 blender/e5/photo.py --solve    解き直して shape.json を書き直す（E6 系は blender/e6/photo.py）

写真 (photos.json) から読み取った線に合うように、hull.py の曲面の係数、塗り分け・カバーの継ぎ目・前面窓の線、
写真ごとのカメラ（焦点距離、向き、位置）を同時に最小二乗で決める。

座標: d = 先端からの距離（後ろが正）、y = 左、z = レール上面から [m]。カメラの x は -d。
線の種類:
  S       輪郭（視線が曲面に接する）
  O       手前の輪郭（天蓋、筒、すその唇など。奥にも車体が続いているところ）。視線の上で最初の山
  BL      白い部分の上端（高さ z を d の関数とする）。筒では緑との境、車体では帯の下端
  BU      帯の上端
  H       前頭カバーの継ぎ目、H2 = その後ろの細い継ぎ目（断面のまわりの角度 → d）
  R       上体の肩の稜線（上を向いた面と横を向いた面の境）
  W       前面窓の外周（(y, z) 平面の閉曲線）
  joint   車両の連結面（d と側面が分かっている縦の線）。前後の縮尺を決める
  pitch   客室窓の列（間隔 = 座席の間隔）。前後の縮尺を決める
  edge    ホームの縁（高さ 1.25 m、中心から 1.76 m）。上下と左右の縮尺を決める
"""
import json
import multiprocessing as mp
import os
import sys

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hull                             # noqa: E402

PLATFORM = (1.76, 1.25)
NC = 7
_W = None


def _init(*a):
    global _W
    _W = a


def _column(i):
    """曲面の係数 1 つについての微分"""
    p, x, f0 = _W
    y = x.copy()
    y[i] += 1e-4
    return (p.flat(p.residual(y)) - f0) / 1e-4


class Problem:
    def __init__(self, folder):
        self.dir = folder
        self.S = json.load(open(os.path.join(folder, "shape.json"), encoding="utf-8"))
        self.ph = json.load(open(os.path.join(folder, "photos.json"), encoding="utf-8"))["photos"]
        S = self.S
        self.names = list(S["knots"])
        self.half = S.get("half", 1.65)                   # 側面の、窓の高さでの半幅
        self.slices, x, i = {}, [], 0
        for n in self.names:
            self.slices["c:" + n] = slice(i, i + len(S["coef"][n]))
            x += S["coef"][n]
            i = len(x)
        for n, L in S["lines"].items():
            self.slices["l:" + n] = slice(i, i + len(L["v"]))
            x += L["v"]
            i = len(x)
        self.nshape = i
        self.cams = list(self.ph)
        for k in self.cams:
            self.slices["cam:" + k] = slice(i, i + NC)
            x += S["cams"][k]
            i += NC
        self.x0 = np.array(x, float)
        self.stiff = 1.0                                    # 滑らかさの条件の重み。はじめは強くして、だんだん弱める
        self.obs = []                                       # (写真, 種類, 点)
        for k, p in self.ph.items():
            for t, q in p["curves"].items():
                for a in q:
                    self.obs.append((k, t, np.array(a, float)))

    def hull(self, x):
        S = self.S
        return hull.Hull({k: np.array(v, float) for k, v in S["knots"].items()}, {n: x[self.slices["c:" + n]] for n in self.names}, S["end"], S["panel"])

    def line(self, x, n):
        L, v = self.S["lines"][n], x[self.slices["l:" + n]]
        if n in ("W", "H", "H2"):
            return CubicSpline(np.radians(L["k"]), v, bc_type=((1, 0.), (1, 0.)))
        f = PchipInterpolator(L["k"], v)
        return lambda d: f(np.clip(d, L["k"][0], L["k"][-1]))

    # ---- カメラ ----
    def rays(self, x, k, uv):
        c, (w, h) = x[self.slices["cam:" + k]], self.ph[k]["size"]
        R = Rotation.from_rotvec(c[1:4]).as_matrix()
        p = (uv - [w / 2, h / 2]) / np.exp(c[0])
        q = np.c_[p, np.ones(len(uv))] @ R
        return c[4:7] * [-1, 1, 1], q * [-1, 1, 1], np.exp(c[0])

    def pixels(self, x, k, X):
        c, size = x[self.slices["cam:" + k]], self.ph[k]["size"]
        R = Rotation.from_rotvec(c[1:4]).as_matrix()
        q = (np.asarray(X, float) * [-1, 1, 1] - c[4:7]) @ R.T
        return np.exp(c[0]) * q[:, :2] / q[:, 2:] + np.array(size) / 2

    def trace(self, x, h, k, uv, n=150):
        """視線に沿った曲面の値。(始点, 向き, T, 値)"""
        o, r, f = self.rays(x, k, uv)
        q = np.where(abs(r) < 1e-9, 1e-9, r)
        lo, hi = np.array([-.3, -1.95, .1]), np.array([40, 1.95, 4.0])
        hi = np.where((abs(r[:, :1]) > .94 * np.linalg.norm(r, axis=1)[:, None]) * [1, 0, 0], self.S["end"] + 1, hi)       # 前から見た写真は、先頭部だけを細かく調べる
        a, b = (lo - o) / q, (hi - o) / q
        t0, t1 = np.maximum(np.minimum(a, b).max(1), .3), np.maximum(a, b).min(1)
        t1 = np.maximum(t1, t0 + .05)
        T = t0[:, None] + (t1 - t0)[:, None] * np.linspace(0, 1, n)[None]
        X = o + r[:, None] * T[..., None]
        return o, r, f, T, h.inside(X[..., 0], X[..., 1], X[..., 2])

    def residual(self, x, only=None):
        h, out = self.hull(x), []
        for k in self.cams:
            if only not in (None, k):
                continue
            w = self.ph[k].get("weight", 1.0)
            obs = [(t, a) for kk, t, a in self.obs if kk == k]
            uv = np.concatenate([a for _, a in obs])
            o, r, f, T, V = self.trace(x, h, k, uv)
            i = np.arange(len(uv))
            # 輪郭: 視線の上の最大値を 0 にする
            j = V.argmax(1)
            O = np.concatenate([np.full(len(a), t == "O") for t, a in obs])
            if O.any():                                      # 最初の、はっきりした山
                U = V[O]
                m = np.maximum.accumulate(U, 1)
                e = (m - U > .012) & (m > -.30)
                e = np.where(e.any(1), e.argmax(1), U.shape[1] - 1)
                j[O] = np.where(np.arange(U.shape[1])[None] <= e[:, None], U, -9).argmax(1)
            j = np.clip(j, 1, V.shape[1] - 2)
            a, b, c = V[i, j - 1], V[i, j], V[i, j + 1]
            s = np.clip(.5 * (a - c) / np.minimum(a - 2 * b + c, -1e-9), -1, 1)
            dt = T[:, 1] - T[:, 0]
            peak, tp = b - .25 * (a - c) * s, T[i, j] + s * dt
            # 面の上の線: 最初の交点
            hit = V > 0
            ok = hit.any(1) & (peak > 0)
            j = np.maximum(hit.argmax(1), 1)
            lo, hi = T[i, j - 1], T[i, j]
            for _ in range(14):
                m = .5 * (lo + hi)
                X = o + r * m[:, None]
                q = h.inside(X[:, 0], X[:, 1], X[:, 2]) > 0
                lo, hi = np.where(q, lo, m), np.where(q, m, hi)
            t = np.where(ok, hi, tp)
            X = o + r * t[:, None]
            p0, S0 = 0, h.k["Wu"][0]
            for typ, a in obs:
                e = slice(p0, p0 + len(a))
                p0 = e.stop
                if typ in ("S", "O"):
                    out.append((k, typ, peak[e] * f / tp[e] * w))
                    continue
                if typ == "R":
                    Q = o + r[e][:, None] * T[e][..., None]
                    Y, Z = h.ridge(np.clip(Q[..., 0], S0, None))
                    e2 = np.where((Q[..., 0] > S0) & (Q[..., 0] < 14.5), np.hypot(np.abs(Q[..., 1]) - Y, Q[..., 2] - Z), 9.0)
                    m = e2.argmin(1)
                    n = np.arange(len(m))
                    tm = T[e][n, m]
                    out.append((k, "R", np.clip(np.r_[np.abs(Q[n, m, 1]) - Y[n, m], Q[n, m, 2] - Z[n, m]], -.5, .5) * np.r_[f / tm, f / tm] * .5 * w))
                    continue
                P, scale = X[e], f / t[e]
                y, z, d = np.abs(P[:, 1]), P[:, 2], P[:, 0]
                if typ in ("BL", "BU"):
                    L = self.line(x, typ)
                    g = z - L(d)
                    sl = np.abs(L(d + .05) - L(d - .05)) / .1
                    g = g / np.sqrt(1 + sl * sl)
                elif typ == "W":
                    c, m = self.S["lines"]["W"]["centre"]
                    g = np.hypot(y, (z - c) * m) - self.line(x, "W")(np.arctan2(y, (z - c) * m))
                else:
                    g = (d - self.line(x, typ)(np.arctan2(y, z - self.S["lines"][typ]["centre"]))) * .5
                out.append((k, typ, np.where(ok[e], g, 0) * scale * w))
                out.append((k, "miss", np.where(ok[e], 0, -peak[e]) * scale * w))
            for d, s, l in self.ph[k].get("joint", []):
                q = self.pixels(x, k, np.array([[d, s * self.half, z] for z in (1.3, 2.7)]))
                a, b = np.array(l, float)
                n = np.array([-(b - a)[1], (b - a)[0]]) / np.linalg.norm(b - a)
                out.append((k, "joint", (q - a) @ n * w))
            for sd, step, l in self.ph[k].get("pitch", []):      # 窓の列: 側面 の上で、間隔が座席の間隔と同じ
                n, uv = np.array(l, float)[:, 0], np.array(l, float)[:, 1:]
                o, r, f = self.rays(x, k, uv)
                t = (sd * self.half - o[1]) / r[:, 1]
                d = o[0] + r[:, 0] * t
                g = d - step * n
                out.append((k, "pitch", np.clip((g - g.mean()) * f / np.abs(t) * np.abs(r[:, 1]) / np.linalg.norm(r, axis=1), -200, 200) * 2 * w))
            if "edge" in self.ph[k]:
                s, l = self.ph[k]["edge"]
                o, r, f = self.rays(x, k, np.array(l, float))
                t = (PLATFORM[1] - o[2]) / r[:, 2]
                out.append((k, "edge", np.clip((o[1] + r[:, 1] * t - s * PLATFORM[0]) * f / np.abs(t), -300, 300) * w * .7))
            c = x[self.slices["cam:" + k]]
            foc = self.ph[k]["f"]
            out.append((k, "lens", np.array([(c[0] - np.log(foc[0] * self.ph[k]["size"][0])) / (foc[1] / foc[0]), c[1:4] @ c[1:4] * 0])))
        if only is None:
            out.append(("", "prior", self.prior(x, h) * self.stiff))
        return out

    def prior(self, x, h):
        S, e = self.S, []
        for n in self.names:
            v, kn = x[self.slices["c:" + n]], np.array(S["knots"][n], float)
            if len(kn) > 2:
                u = np.sqrt(kn) if n in hull.SQ else kn
                u = u / u[-1] * len(u)
                e.append(np.diff(np.diff(v) / np.diff(u)) / S["sigma"].get(n, .08))
            e.append((v - np.array(S["start"][n])) / S["loose"].get(n, .5))
        for n, L in S["lines"].items():
            v = x[self.slices["l:" + n]]
            e.append(np.diff(v, 2) / L.get("sigma", .3))
        for n, i, v, s in S["fix"]:
            e.append(np.array([(x[self.slices["c:" + n]][i] - v) / s]))
        # 上体は後ろへ向かって太く高くなる一方。屋根の傾きは窓の上から後ろへゆるくなる
        d = np.linspace(0, S["end"], 60)
        for n in ("Wu", "Tu", "TA"):
            e.append(np.maximum(-np.diff(h.par(n, d)), 0) / .003)
        for n in ("Wb", "WA", "Wu"):                         # 全幅（公表値）を超えない
            e.append(np.maximum(h.par(n, d) - S["coef"]["Wb"][-1], 0) / .003)
        d = np.linspace(S["crest"], S["end"], 30)
        e.append(np.maximum(np.diff(h.par("Tu", d), 2), 0) / .0008)
        # くちばしは、上から見ても横から見てもふくらんだ形（へこまない）
        d = np.linspace(0, 1.7, 26)[:, None] ** 2 + .01
        for n, s in (("WA", 1), ("TA", 1), ("BA", -1)):
            v = h.par(n, d[:, 0]) * s
            e.append(np.maximum(np.diff(np.diff(v) / np.diff(d[:, 0])), 0) / .01)
        return np.concatenate(e)

    def flat(self, r):
        return np.concatenate([a for *_, a in r])

    def jac(self, x):
        """カメラの列は、その写真の誤差だけを計算する"""
        r0 = self.residual(x)
        f0 = self.flat(r0)
        J = np.zeros((len(f0), len(x)))
        with mp.get_context("fork").Pool(4, _init, (self, x, f0)) as pool:
            J[:, :self.nshape] = np.stack(pool.map(_column, range(self.nshape), 4), 1)
        p = 0
        for k in self.cams:
            b = self.residual(x, k)
            n = len(self.flat(b))
            f = self.flat(b)
            s = self.slices["cam:" + k]
            for i in range(s.start, s.stop):
                e = 1e-6 if i - s.start in (1, 2, 3) else 1e-4 if i == s.start else 1e-3
                y = x.copy()
                y[i] += e
                J[p:p + n, i] = (self.flat(self.residual(y, k)) - f) / e
            p += n
        return J

    def cameras(self, x, k, tries):
        """曲面を固定して、1 枚のカメラだけを合わせる"""
        s, best = self.slices["cam:" + k], None

        def f(c):
            y = x.copy()
            y[s] = c
            return self.flat(self.residual(y, k))
        for c0 in tries:
            r = least_squares(f, c0, x_scale=[.1, .02, .02, .02, 1, .3, .3], loss="soft_l1", f_scale=15, max_nfev=60)
            if best is None or r.cost < best.cost:
                best = r
        y = x.copy()
        y[s] = best.x
        return y, best.cost

    def save(self, x):
        S = self.S
        for n in self.names:
            S["coef"][n] = [round(float(v), 5) for v in x[self.slices["c:" + n]]]
        for n, L in S["lines"].items():
            L["v"] = [round(float(v), 5) for v in x[self.slices["l:" + n]]]
        for k in self.cams:
            S["cams"][k] = [round(float(v), 7) for v in x[self.slices["cam:" + k]]]
        with open(os.path.join(self.dir, "shape.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(S, ensure_ascii=False).replace('], "', '],\n "'))

    def report(self, x):
        tab = {}
        for k, t, a in self.residual(x):
            if k:
                tab.setdefault(k, {}).setdefault(t, []).append(a / self.ph[k].get("weight", 1.0))
        kinds = ["S", "O", "R", "BL", "BU", "H", "H2", "W", "miss", "joint", "edge", "pitch"]
        print("写真  " + "".join(f"{t:>8s}" for t in kinds) + "   [画素, 二乗平均]   倍率 [画素/m]")
        rows = {}
        for k, v in tab.items():
            c = x[self.slices["cam:" + k]]
            m = np.exp(c[0]) / max(np.linalg.norm(c[4:7] - [-5, 0, 2]), 1)
            rows[k] = {t: float(np.sqrt(np.mean(np.concatenate(v[t]) ** 2))) for t in kinds if t in v}
            rows[k] = (rows[k], m)
            print(f"{k:5s} " + "".join(f"{rows[k][0][t]:8.2f}" if t in rows[k][0] else "       -" for t in kinds) + f"   {m:6.0f}")
        return rows


def look(cam, tgt, f):
    """初期のカメラ [ln f, 回転, 位置]。cam, tgt は (d, y, z)"""
    a, b = np.array(cam, float) * [-1, 1, 1], np.array(tgt, float) * [-1, 1, 1]
    z = (b - a) / np.linalg.norm(b - a)
    x = np.cross(z, [0, 0, 1.0])
    x /= np.linalg.norm(x)
    return np.r_[np.log(f), Rotation.from_matrix(np.stack([x, np.cross(z, x), z])).as_rotvec(), a]


def solve(p, x, rounds=12, scale=4.0, log=True):
    f = p.flat(p.residual(x))
    lam, cost = 1.0, None

    n = len(p.residual(x)[-1][2])

    def rho(f):
        return np.r_[scale ** 2 * 2 * (np.sqrt(1 + (f[:-n] / scale) ** 2) - 1), f[-n:] ** 2]     # 条件の側には外れ値の扱いをしない
    cost = rho(f).sum()
    for it in range(rounds):
        J = p.jac(x)
        w = (1 + (f / scale) ** 2) ** -.25                  # 外れ値の重みを下げる
        w[-n:] = 1
        A, b = J * w[:, None], f * w
        H, g = A.T @ A, A.T @ b
        D = np.sqrt(np.diag(H)) + 1e-9
        old = cost
        for _ in range(8):
            dx = -np.linalg.solve(H / np.outer(D, D) + lam * 1e-3 * np.eye(len(x)), g / D) / D
            y = x + dx
            fy = p.flat(p.residual(y))
            c = rho(fy).sum()
            if np.isfinite(c) and c < cost:
                x, f, cost, lam = y, fy, c, lam * .3
                break
            lam *= 6
        if log:
            print(f"  {it}: {cost:.1f}  lam {lam:.2g}", flush=True)
        if old - cost < 1e-3 * cost:
            break
    return x


STAGES = ((60, 5, 40), (30, 6, 15), (15, 8, 6), (8, 5, 5))        # (外れ値とみなす大きさ [画素], 回数, 滑らかさの重み)。粗い段から順に


def main(argv, folder=HERE):
    p = Problem(folder)
    x = p.x0
    if "--solve" in argv:
        for scale, rounds, p.stiff in STAGES:
            x = solve(p, x, rounds, scale)
        p.save(x)
    return p.report(x)


if __name__ == "__main__":
    main(sys.argv[1:])
