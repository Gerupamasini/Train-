"""平面線形の計算: 曲率が直線的に変わる区間（直線・緩和曲線・円曲線）の並びを、点列に合わせる。

座標は x = 東、z = 南。方位 th は x 軸から z 軸の向き（site/sim/js/curve.js と同じ）で、曲率が正なら右カーブ。
"""
import numpy as np
from scipy.optimize import least_squares

GX, GW = np.polynomial.legendre.leggauss(6)


def walk(start, segs, step=10.0):
    """segs [(L, k0, k1)] をたどり、折れ線 (s, x, z, th) を返す。"""
    x, z, th = start
    S, X, Z, T = [0.0], [x], [z], [th]
    s = 0.0
    for L, k0, k1 in segs:
        n = max(1, int(np.ceil(L / step)))
        u = np.linspace(0, L, n + 1)
        c = (k1 - k0) / L if L > 0 else 0
        a, b = u[:-1], u[1:]
        m, h = (a + b) / 2, (b - a) / 2
        q = m[:, None] + h[:, None] * GX
        t = th + k0 * q + c * q * q / 2
        dx, dz = (np.cos(t) * GW).sum(1) * h, (np.sin(t) * GW).sum(1) * h
        X.extend(x + np.cumsum(dx)); Z.extend(z + np.cumsum(dz))
        T.extend(th + k0 * b + c * b * b / 2); S.extend(s + b)
        x, z, th, s = X[-1], Z[-1], T[-1], S[-1]
    return np.array(S), np.array(X), np.array(Z), np.array(T)


def resample(xy, step):
    xy = np.asarray(xy, float)
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
    keep = np.r_[True, np.diff(d) > 1e-6]
    xy, d = xy[keep], d[keep]
    n = max(2, int(round(d[-1] / step)) + 1)
    t = np.linspace(0, d[-1], n)
    return np.c_[np.interp(t, d, xy[:, 0]), np.interp(t, d, xy[:, 1])], t


def dist(px, pz, S, X, Z, T, near=None, it=3):
    """点から折れ線への符号つき横距離（右が正）と、いちばん近い s。near: およその s（点列が線路と同じ順に並ぶとき）。"""
    px, pz = np.asarray(px, float), np.asarray(pz, float)
    if near is None:
        near = np.empty(len(px))
        for a in range(0, len(px), 512):
            d2 = (px[a:a + 512, None] - X) ** 2 + (pz[a:a + 512, None] - Z) ** 2
            near[a:a + 512] = S[d2.argmin(1)]
    at = near
    for _ in range(it):
        x, z, th = np.interp(at, S, X), np.interp(at, S, Z), np.interp(at, S, T)
        at = np.clip(at + (px - x) * np.cos(th) + (pz - z) * np.sin(th), S[0], S[-1])
    x, z, th = np.interp(at, S, X), np.interp(at, S, Z), np.interp(at, S, T)
    return -(px - x) * np.sin(th) + (pz - z) * np.cos(th), at


def curves(a, b, C):
    """曲線の表 [(中心, 全長, 緩和曲線長, 曲率 1/km)] から、a〜b の区間 [(L, k0, k1)] を作る。間は直線。"""
    out, pos = [], a
    for m, L, l, k in C:
        l, k = abs(l), k * 1e-3
        L = max(L, 2 * l + 1)
        q, e = m - L / 2, m + L / 2
        if q > pos:
            out.append((min(q, b) - pos, 0.0, 0.0))
            pos = min(q, b)
        for u, v, k0, k1 in ((q, q + l, 0, k), (q + l, e - l, k, k), (e - l, e, k, 0)):
            u2, v2 = max(u, pos), min(v, b)
            if v2 - u2 < 1e-6:
                continue
            f = lambda x: k0 + (k1 - k0) * (x - u) / (v - u)
            out.append((v2 - u2, f(u2), f(v2)))
            pos = v2
    if pos < b:
        out.append((b - pos, 0.0, 0.0))
    return out


def knots_fit(start, end, xy, pitch=40.0, lam=2e4, step=6.0, soft=0.0, iters=8):
    """始点の姿勢（と終点の位置・向き）を守り、曲率の折れ点を等間隔に置いて点列に合わせる。返り値 (segs, 残差, 終点の姿勢)。

    曲率のわずかな変化 dk(u) による横のずれは ∫(s-u) dk(u) du なので、線形の最小二乗を数回くり返せば解ける。
    """
    P, t = resample(xy, step)
    L = t[-1]
    n = max(3, int(round(L / pitch)))
    k = np.zeros(n + 1)
    if L > 3000:                                 # 長い線は、点列の向きから求めた曲率で始める
        a, b, _ = smooth_curvature(P, 12, lam=2e2)
        k = np.interp(np.linspace(0, L, n + 1), a, b)
    w = np.ones(len(P))
    if soft:                                     # 分岐器の近くは OSM の折れ線が粗いので、重みを下げる
        w = np.clip(np.minimum(t, L - t) / soft, .15, 1)
    hat = lambda s, h: _double(s, n, h)          # 各折れ点の三角形の曲率による横のずれ
    D2, D1 = np.diff(np.eye(n + 1), 2, axis=0) * lam, np.diff(np.eye(n + 1), axis=0) * lam * .05
    for _ in range(iters):
        h = L / n
        segs = [(h, k[i], k[i + 1]) for i in range(n)]
        S, X, Z, T = walk(start, segs, step)
        d, at = dist(P[:, 0], P[:, 1], S, X, Z, T, near=t * L / t[-1], it=8)
        A, _ = hat(at[1:-1], h)
        rows, rhs = [A * w[1:-1, None], D2, D1], [d[1:-1] * w[1:-1], -D2 @ k, -D1 @ k]
        if end is not None:
            ex, ez = end[0] - X[-1], end[1] - Z[-1]
            lat, lon = -ex * np.sin(T[-1]) + ez * np.cos(T[-1]), ex * np.cos(T[-1]) + ez * np.sin(T[-1])
            A2, B2 = hat(np.array([L]), h)
            rows.append(A2 * 1e4), rhs.append([lat * 1e4])
            if len(end) > 2 and end[2] is not None:
                rows.append(B2 * 1e6), rhs.append([np.sin(end[2] - T[-1]) * 1e6])
            L += lon
        k = k + np.linalg.lstsq(np.vstack(rows), np.concatenate(rhs), rcond=None)[0]
    h = L / n
    segs = [(h, float(k[i]), float(k[i + 1])) for i in range(n)]
    S, X, Z, T = walk(start, segs, step)
    d, _ = dist(P[:, 0], P[:, 1], S, X, Z, T, near=t * L / t[-1])
    return segs, d, (X[-1], Z[-1], T[-1])


def _double(s, n, h):
    """節点 i（位置 i*h、幅 h の三角形）の曲率が、s での横のずれと向きに与える量。"""
    u = np.asarray(s)[:, None] / h - np.arange(n + 1)[None]
    p = lambda x, m: np.where(x > 0, x, 0) ** m
    # 三角形 = 斜面の組み合わせ: r(u+1) - 2 r(u) + r(u-1)。始点より前の部分は切る（i = 0 は右半分だけ）
    a, b = (p(u + 1, 3) - 2 * p(u, 3) + p(u - 1, 3)) / 6 * h * h, (p(u + 1, 2) - 2 * p(u, 2) + p(u - 1, 2)) / 2 * h
    v = np.asarray(s) / h
    a[:, 0] = (v ** 2 / 2 - v ** 3 / 6 + p(v - 1, 3) / 6) * h * h
    b[:, 0] = (v - v ** 2 / 2 + p(v - 1, 2) / 2) * h
    return a, b


def smooth_curvature(xy, step=25.0, lam=1.0, sig=1.0):
    """点列の向きをならして曲率を見積もる（線形の下ごしらえ用）。"""
    P, t = resample(xy, step)
    n = len(P)
    import scipy.sparse as sp
    from scipy.sparse.linalg import spsolve
    D3 = sp.diags([-1., 3., -3., 1.], [0, 1, 2, 3], shape=(n - 3, n))
    A = sp.eye(n) + lam * (D3.T @ D3)
    Q = np.c_[spsolve(A.tocsc(), P[:, 0]), spsolve(A.tocsc(), P[:, 1])]
    d1, d2 = np.gradient(Q, t, axis=0), np.gradient(np.gradient(Q, t, axis=0), t, axis=0)
    k = (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / np.hypot(*d1.T) ** 3
    return t, k, Q
