#!/usr/bin/env python3
"""全線（大宮の南〜新潟の先）の下り本線の平面線形を、OpenStreetMap の線路中心に合わせて求める。結果は alignment.json。

  python3 tools/joetsu/fit.py

越後湯沢〜浦佐（s = MID）は line.py の fit_main の値のまま動かさず、その両端の姿勢から南と北へ延ばす。
1. 点列をならして曲率を見積もり、向きが変わる所を曲線の候補にする  2. 曲線の表（中心・長さ・緩和曲線長・曲率）を最小二乗で合わせる
3. 半径を新幹線の基準の値に丸めて、もう一度合わせる
"""
import json
import os

import numpy as np
from scipy.optimize import least_squares
from scipy.sparse import lil_matrix
from scipy.spatial import cKDTree

import align
import geo
import trace

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "alignment.json")
MID = (-900.0, 30800.0)
RADII = [1000, 1200, 1500, 2000, 2500, 3000, 3500, 4000, 5000, 6000, 7000, 8000, 10000, 12000, 15000, 20000, 25000, 30000]


def down():
    """下り本線の点列（大宮の南 → 新潟の先）と、way ごとの区間・タグ。"""
    omiya = trace.path((74398.8, 115000.0), (73784.8, 113692.0), ban=ban_main(), name="新幹線")
    a = trace.path((73784.8, 113692.0), (22000.0, -108480.2))
    out, tags, s = None, [], 0.0
    for p in (omiya, a):
        xy, t, seg = trace.polyline(p)
        if out is None:
            out = xy
        else:
            d = np.hypot(*(xy[0] - out[-1]))
            s += d
            out = np.r_[out, xy[1:] if d < .01 else xy]
        tags += [(u + s, v + s, w, g) for u, v, w, g in seg]
        s += t[-1]
    return out, tags


def ban_main():
    """大宮駅で、いちばん西の線（上越下り）だけを通すために使わない way。"""
    R = trace.rail()
    out = set()
    for w, e in R.ways.items():
        p = R.xy(w)
        if e["tags"].get("name") == "東北新幹線" and p[:, 1].min() < 114100 and p[:, 1].max() > 113300:
            out.add(w)
    return out


def candidates(P, lam=1e5, low=3.5e-5, turn_min=.016):
    """曲線の候補 [(始め, 終わり, 向きの変わる量, 曲率)]。曲率が続けて同じ側に大きい所。"""
    t, k, _ = align.smooth_curvature(P, 25, lam=lam)
    C, i = [], 0
    while i < len(t):
        if abs(k[i]) < low:
            i += 1
            continue
        j = i
        while j + 1 < len(t) and k[j + 1] * k[i] > 0 and abs(k[j + 1]) > low:
            j += 1
        turn = k[i:j + 1].sum() * 25
        if abs(turn) > turn_min:
            C.append((t[i], t[j], turn, np.sign(turn) * max(np.percentile(abs(k[i:j + 1]), 75), 4e-5)))
        i = j + 1
    return C


# 曲線の候補の直し。(線, 消す範囲 |s|, 入れる候補 [(始め, 終わり, 向きの変わる量, 曲率)])。OSM の点列の乱れと、きつい曲線の続く所
EDIT = [("south", (41200, 44400), [(41350, 42800, -.26, -.18e-3), (42950, 43300, -.19, -.667e-3), (43600, 44350, .40, .667e-3)]),      # 中山トンネル（出水をよけた迂回の S 字、半径 1,500 m）[資]
        ("south", (151700, 153000), [(152000, 152350, .33, 1e-3), (152500, 152700, .2, 1e-3)]),                                        # 大宮駅の南
        ("north", (47000, 51500), [(47600, 50300, .56, .2e-3)]), ("north", (52500, 56500), [(53500, 54400, -.026, -4e-5)]),              # 妙見トンネルの前後（点列に小さな折れが続く）
        ("north", (101300, 102000), []),
        ("north", (116200, 118000), [(116450, 117120, .33, .5e-3), (117450, 117820, .2, .6e-3)])]                                       # 新潟駅の入口
KNOWN = [("south", 42900, 44400, 1500)]                   # 半径のわかっている曲線（中山トンネル、制限 160 km/h）[資]


GX, GW = np.polynomial.legendre.leggauss(8)


def curve(pi, a, b, k, l):
    """2 本の接線（向き a, b、交点 pi）に接する、緩和曲線つきの円曲線。返り値 (接線長, 全長, 点列の関数)"""
    d = b - a
    R = 1 / abs(k)
    l = min(l, abs(d) * R * .98)                       # 円曲線の部分が負にならないように
    f = l / (2 * R)
    u = l * (GX + 1) / 2
    xe, ye = (np.cos(u * u / (2 * R * l)) * GW).sum() * l / 2, (np.sin(u * u / (2 * R * l)) * GW).sum() * l / 2
    q, p = xe - R * np.sin(f), ye - R * (1 - np.cos(f))
    T = (R + p) * np.tan(abs(d) / 2) + q
    return T, R * abs(d) + l, l


def solve(P, w, start, C, fixed=None, rounds=2):
    """接線（向きと位置）と曲線（半径・緩和曲線長）を、点列 P に合わせる。返り値 [(L, k0, k1)], 曲線の表, ずれ"""
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    n = len(C)
    cut = [0.0] + [(C[i][1] + C[i + 1][0]) / 2 for i in range(n - 1)] + [L[-1]]
    # 接線のはじめの値: 曲線の間の点に、直線を当てる
    tan = [(start[0], start[1], start[2])]
    ends = [(C[i][1], C[i + 1][0] if i + 1 < n else L[-1]) for i in range(n)]
    for i, (a, b) in enumerate(ends):
        m = (L >= a) & (L <= b)
        if m.sum() < 4:
            c = (a + b) / 2
            m = (L >= c - 100) & (L <= c + 100)
        q = P[m]
        o = q.mean(0)
        v = np.linalg.svd(q - o)[2][0]
        v = v * np.sign(v @ (q[-1] - q[0]))
        th = np.arctan2(v[1], v[0])
        tan.append((o[0], o[1], th))
    th = np.unwrap([q[2] for q in tan])
    B = np.array([[q[0], q[1], h] for q, h in zip(tan, th)])       # 接線の基準点と向き
    k0 = np.array([np.sign(B[i + 1, 2] - B[i, 2]) * abs(C[i][3]) for i in range(n)]) if fixed is None else np.asarray(fixed)

    def unpack(v):
        T = B.copy()
        T[1:, 0] -= np.sin(B[1:, 2]) * v[0:n]
        T[1:, 1] += np.cos(B[1:, 2]) * v[0:n]
        T[1:, 2] += v[n:2 * n]
        l = v[2 * n:3 * n]
        k = k0 if fixed is not None else np.sign(k0) * np.exp(v[3 * n:4 * n])
        return T, np.clip(np.abs(l), 60, 600), k

    def chain(v):
        """曲線ごとの (始点の姿勢, 区間, 直線の長さ)"""
        T, l, k = unpack(v)
        out, prev = [], None
        for i in range(n):
            a, b = T[i], T[i + 1]
            ua, ub = np.array([np.cos(a[2]), np.sin(a[2])]), np.array([np.cos(b[2]), np.sin(b[2])])
            det = ua[0] * -ub[1] + ub[0] * ua[1]
            r = b[:2] - a[:2]
            s = (r[0] * -ub[1] + ub[0] * r[1]) / det
            pi = a[:2] + ua * s
            d = b[2] - a[2]
            kk = np.sign(d) * abs(k[i])
            Tn, tot, li = curve(pi, a[2], b[2], kk, l[i])
            out.append(((*(pi - ua * Tn), a[2]), [(li, 0, kk), (max(tot - 2 * li, 1e-6), kk, kk), (li, kk, 0)], pi + ub * Tn, ub, ua))
        return out, T

    def res(v, full=False):
        ch, T = chain(v)
        d = np.zeros(len(P))
        gap = np.zeros(n + 1)
        for i in range(n):
            m = (L >= cut[i]) & (L <= cut[i + 1])
            p, segs, q, ub, ua = ch[i]
            tot = sum(s[0] for s in segs)
            W = align.walk(p, segs, 20)
            Q = P[m]
            u = (Q - p[:2]) @ ua
            r = (Q - q) @ ub
            _, idx = cKDTree(np.c_[W[1], W[2]]).query(Q)
            th_ = W[3][idx]
            dx = Q - np.c_[W[1], W[2]][idx]
            t = dx[:, 0] * np.cos(th_) + dx[:, 1] * np.sin(th_)
            kk = np.interp(W[0][idx], np.cumsum([0, segs[0][0], segs[1][0], segs[2][0]]), [0, segs[1][1], segs[1][1], 0])
            e = -dx[:, 0] * np.sin(th_) + dx[:, 1] * np.cos(th_) - kk * t * t / 2
            e = np.where(u < 0, -(Q - p[:2])[:, 0] * ua[1] + (Q - p[:2])[:, 1] * ua[0], e)
            e = np.where(r > 0, -(Q - q)[:, 0] * ub[1] + (Q - q)[:, 1] * ub[0], e)
            d[m] = e
            s0 = np.array(start[:2]) if i == 0 else ch[i - 1][2]
            gap[i] = min((np.array(p[:2]) - s0) @ ua - 1, 0)
        if full:
            return d, ch, gap
        return np.r_[d * w, gap * .5, (np.abs(v[2 * n:3 * n]) - 300) / 300]

    x0 = np.r_[np.zeros(2 * n), np.full(n, 300.0), [] if fixed is not None else np.log(np.abs(k0))]
    sc = np.r_[np.full(n, 1.0), np.full(n, 1e-3), np.full(n, 60.0), [] if fixed is not None else np.full(n, .1)]
    # 各残差は、前後の接線とその曲線の値だけで決まる
    m = len(P) + 2 * n + 1
    S = lil_matrix((m, len(x0)), dtype=int)
    for i in range(n):
        r = np.where((L >= cut[i]) & (L <= cut[i + 1]))[0]
        r = np.r_[r, len(P) + i, len(P) + min(i + 1, n), len(P) + n + 1 + i]
        cols = [j for j in (i - 1, i) if j >= 0]
        cols = cols + [n + j for j in cols] + [2 * n + i] + ([] if fixed is not None else [3 * n + i])
        S[np.ix_(r, cols)] = 1
        if i:                                          # gap は 1 つ前の曲線にもよる
            c2 = [j for j in (i - 2, i - 1) if j >= 0]
            S[len(P) + i, c2 + [n + j for j in c2] + [2 * n + i - 1] + ([] if fixed is not None else [3 * n + i - 1])] = 1
    q = least_squares(res, x0, x_scale=sc, jac_sparsity=S, max_nfev=40, loss="soft_l1", f_scale=2.0)
    d, ch, gap = res(q.x, True)
    # 並べて 1 本の線形にする
    segs, tab, s, at = [], [], 0.0, np.array(start[:2])
    for i in range(n):
        p, g, e, ub, ua = ch[i]
        G = float((np.array(p[:2]) - at) @ ua)
        segs.append((G, 0.0, 0.0))
        segs += g
        tot = sum(x[0] for x in g)
        tab.append((s + G + tot / 2, tot, g[0][0], g[1][1] * 1e3))
        s += G + tot
        at = e
    segs.append((float((P[-1] - at) @ ch[-1][3]), 0.0, 0.0))
    return segs, tab, d, L, gap


def mid():
    """line.py の fit_main が決めた、いまの区間の始点と曲線の表。"""
    import contextlib
    import io
    import line
    with contextlib.redirect_stdout(io.StringIO()):
        start, C, t0 = line.fit_main()
    W = align.walk(start, align.curves(t0, 34480.0, C), 5)
    pose = lambda s: tuple(float(np.interp(s - t0, W[0], q)) for q in W[1:])
    return start, C, t0, pose


if __name__ == "__main__":
    import sys
    start, C0, t0, pose = mid()
    P, tags = down()
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    print(f"下り線 OSM の長さ {L[-1]:.0f}")
    xy, t = align.resample(P, 25)
    tun = np.zeros(len(t), bool)
    for a, b, _, g in tags:
        if g.get("tunnel") == "yes":
            tun |= (t >= a + 30) & (t <= b - 30)
    out = dict(mid=MID)
    for name, s, sign in (("south", MID[0], -1), ("north", MID[1], 1)):
        x, z, th = pose(s)
        i = int(np.argmin(np.hypot(*(xy - [x, z]).T)))
        Q = xy[i::sign] if sign > 0 else xy[i::-1]
        wq = np.where(tun[i::sign] if sign > 0 else tun[i::-1], .06, .6)
        p = (x, z, th if sign > 0 else th + np.pi)
        # 継ぎ目では OSM と合わせた線形が少しずれているので、そのずれを 3 km かけて消す
        off = np.array([x, z]) - Q[0]
        q = np.r_[[0], np.cumsum(np.hypot(*np.diff(Q, axis=0).T))]
        f = np.clip(1 - q / 3000, 0, 1) ** 2
        Q = Q + off * f[:, None]
        C, o = candidates(Q), abs(s)
        for q, (a, b), new in EDIT:
            if q == name:
                C = sorted([c for c in C if not a < (c[0] + c[1]) / 2 + o < b] + [(u - o, v - o, r, k) for u, v, r, k in new])
        segs, tab, d, LL, gap = solve(Q, wq, p, C)
        snap = [np.sign(c[3]) / RADII[int(np.argmin([abs(np.log(1e3 / abs(c[3]) / r)) for r in RADII]))] for c in tab]
        snap = [np.sign(k) / next((r for n, a, b, r in KNOWN if n == name and a < c[0] + o < b), abs(1 / k)) for k, c in zip(snap, tab)]
        segs, tab, d, LL, gap = solve(Q, wq, p, C, fixed=snap)
        o = wq > .5                                    # 明かり区間
        print(f"{name}: 曲線 {len(tab)}  明かり rms {np.sqrt((d[o] ** 2).mean()):.2f} 最大 {abs(d[o]).max():.1f} / トンネル 最大 {abs(d[~o]).max():.1f} / 重なり {gap.min():.1f}")
        for m, l, e, k in tab:
            r = (LL > m - l / 2 - 200) & (LL < m + l / 2 + 200)
            print(f"  s {s + sign * m:9.0f} 長さ {l:5.0f} 緩和 {abs(e):4.0f} R {1e3 / k:7.0f}  角 {k * (l - e) * .0573:6.1f}°  ずれ 最大 {abs(d[r]).max() if r.any() else 0:.1f}")
        # ずれの大きい所
        big = np.where((abs(d) > 5) & o)[0]
        if len(big):
            g = np.split(big, np.where(np.diff(big) > 8)[0] + 1)
            print("  5 m を超える所:", " ".join(f"{s + sign * LL[q[0]]:.0f}〜{s + sign * LL[q[-1]]:.0f}({d[q][np.argmax(abs(d[q]))]:.0f})" for q in g))
        out[name] = dict(segs=segs, pose=p)
        W = align.walk(p, segs, 25)
        np.savez(os.path.join(geo.CACHE, f"fit_{name}.npz"), d=d, w=wq, L=LL, Q=Q, W=np.array(W))
    out["start"], out["t0"], out["C"] = start, t0, C0.tolist()
    json.dump(out, open(OUT, "w"), indent=0)
