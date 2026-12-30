#!/usr/bin/env python3
"""全線の縦断（レール面の標高）を、標高データと構造物の区間から推定する。結果は alignment.json の "pvi"。

  python3 tools/joetsu/profile.py

公開されている縦断面図は見つからなかったので、次の条件を満たす、勾配の折れ点ができるだけ少ない線を線形計画で求める。
  - トンネルの中は、土かぶりが 9 m 以上。坑口のすぐ外では、地面より下がりすぎない（この 2 つで坑口の高さがほぼ決まる）
  - 高架橋は、地面から 6 m 以上。交差する道路・鉄道・堤防の上に、桁と建築限界の高さを取る。ふだんは地面から 9.5 m に近づける
  - 地平の区間（本庄早稲田・上毛高原の保守基地）は、標高データに写った路盤の高さ
  - 駅は水平。最急勾配は 15‰。いちばん高い所は大清水トンネルの中の 583.6 m
  - 越後湯沢〜浦佐は、line.py の値のまま
"""
import json
import os

import numpy as np
import scipy.sparse as sp
from scipy.optimize import linprog
from scipy.spatial import cKDTree

import align
import fit
import geo
import whole

F = .634
STEP = 25.0
G = .015
# 駅: (名前, 下り線の距離, ホームのある範囲の半分, 地面からレール面までの高さ)。高さは駅の写真で、階の数と造りから見積もった値
STATIONS = [("大宮", -151249, 260, 13.0), ("熊谷", -114726, 260, 12.5), ("本庄早稲田", -93535, 230, None), ("高崎", -73997, 260, 12.5), ("上毛高原", -32178, 260, None),
            ("長岡", 62658, 260, 12.5), ("燕三条", 86147, 260, 12.5), ("新潟", 118178, 250, 11.5)]
SUMMIT = (-23391, -900, 583.6)


def corridor():
    """線路に沿った地面の高さ (n, 横の点)。10 m おき。"""
    path = os.path.join(geo.CACHE, "corridor.npz")
    p, segs, S0, S1 = whole.mainline()
    W = align.walk(p, segs, 10)
    s = np.arange(np.ceil(S0 / 10) * 10, S1, 10.)
    O = np.array([-45, -30, -22, -16, -11, -8, -5, -2, 0, 2, 5, 8, 11, 16, 22, 30, 45.])
    if os.path.exists(path):
        d = np.load(path)
        if len(d["s"]) == len(s) and abs(d["s"][0] - s[0]) < 1e-6 and d["key"] == round(float(W[1].sum()), 1):
            return d["s"], d["H"], O, W, S0
    from concurrent.futures import ThreadPoolExecutor
    x, z, th = (np.interp(s - S0, W[0], q) for q in W[1:])
    X, Z = x[:, None] - np.sin(th)[:, None] * (O + 2.15), z[:, None] + np.cos(th)[:, None] * (O + 2.15)
    with ThreadPoolExecutor(12) as ex:
        H = np.concatenate(list(ex.map(lambda i: geo.elevation(X[i:i + 40], Z[i:i + 40]), range(0, len(s), 40))))
    np.savez(path, s=s, H=H, key=round(float(W[1].sum()), 1))
    return s, H, O, W, S0


def runs(W, S0):
    """OSM のタグから、構造の区間 [(始め, 終わり, 種類, 名前)]。種類: T トンネル、B 橋・高架橋、E 地平"""
    P, tags = fit.down()
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    _, at = align.dist(P[:, 0], P[:, 1], *W)
    f = lambda u: float(np.interp(u, L, at + S0))
    out = []
    for u, v, w, g in tags:
        k = "T" if g.get("tunnel") == "yes" else "B" if g.get("bridge") else "E"
        n = g.get("tunnel:name") or ""
        if out and out[-1][2] == k and (k != "T" or out[-1][3] == n or not n or not out[-1][3]):
            out[-1][1] = f(v)
            out[-1][3] = out[-1][3] or n
        else:
            out.append([f(u), f(v), k, n])
    out[0][0], out[-1][1] = S0, S0 + W[0][-1]
    return out


# OSM では 1 本のトンネルになっているが、地形図に描かれた短い明かり区間
GAPS = [(-24372, -24290), (-22712, -22665)]                # 月夜野〜第一湯原、第二湯原〜大清水（谷川を渡る）
NAMES = [(-30000, "月夜野トンネル"), (-24000, "第一湯原トンネル"), (-23000, "第二湯原トンネル"), (-10000, "大清水トンネル"), (-60000, "榛名トンネル")]


NEWER = ("首都圏中央連絡自動車道", "長岡東バイパス")         # 新幹線よりあとにできた道路


def split_gaps(R):
    out = []
    for q, r in zip(R, R[1:]):                             # 滝谷トンネルの北口（長さ 2,673 m [資]。OSM では 110 m 北にずれている）
        if q[3] == "滝谷トンネル":
            q[1] = r[0] = q[0] + 2673.0
    for a, b, k, n in R:
        cut = [q for q in GAPS if k == "T" and a < q[0] and q[1] < b]
        p = a
        for u, v in cut:
            out += [[p, u, k, n], [u, v, "B", ""]]
            p = v
        out.append([p, b, k, n])
    for q in out:
        for s, n in NAMES:
            if q[2] == "T" and q[0] < s < q[1]:
                q[3] = n
    return out


def crossings(W, S0):
    """交差する鉄道と幹線道路 [(s, 種類, 橋の上か)]。"""
    n = len(W[0])
    tree = cKDTree(np.c_[W[1], W[2]])
    out = []
    for name, kind in (("jr0", "rail"), ("jr1", "rail"), ("jr2", "rail"), ("motor", "road")):
        for e in json.load(open(os.path.join(geo.CACHE, "osm", name + ".json")))["elements"]:
            g = e.get("geometry")
            if not g:
                continue
            t = e.get("tags", {})
            x, z = geo.world(np.array([q["lat"] for q in g]), np.array([q["lon"] for q in g]))
            p = np.c_[x, z]
            d, i = tree.query(p)
            if d.min() > 1500:
                continue
            th = W[3][i]
            o = -(p[:, 0] - W[1][i]) * np.sin(th) + (p[:, 1] - W[2][i]) * np.cos(th)
            for j in np.where((o[:-1] * o[1:] < 0) & (d[:-1] < 600) & (d[1:] < 600))[0]:
                u = o[j] / (o[j] - o[j + 1])
                q = p[j] + (p[j + 1] - p[j]) * u
                k = tree.query(q)[1]
                if 0 < k < n - 1:
                    out.append((float(W[0][k] + S0), kind if kind == "rail" else t.get("highway"), "bridge" in t, t.get("name") or t.get("ref") or "", int(t.get("layer", "0") or 0) if str(t.get("layer", "0")).lstrip("-").isdigit() else 0, t.get("tunnel")))
    return sorted(out)


def solve(sk, lo, hi, tg, w, fixed, flat, lam, rounds=5):
    """折れ線 y(sk)。lo ≤ y ≤ hi（破ると大きな罰）、|勾配| ≤ G、fixed: {番号: 高さ}、flat: 勾配 0 の区間の番号。"""
    n = len(sk)
    h = np.diff(sk)
    D1 = sp.diags([-1 / h, 1 / h], [0, 1], shape=(n - 1, n)).tocsr()
    D2 = (D1[1:] - D1[:-1]) * 1000
    I = sp.eye(n).tocsr()
    # 変数: y (n), e (n: 目標との差), v (n: 罰), c (n-2: 折れ)
    m = n - 2
    wt = np.ones(m)
    A = sp.bmat([[I, -I, None, None], [-I, -I, None, None], [-I, None, -I, None], [I, None, -I, None], [D2, None, None, -sp.eye(m)], [-D2, None, None, -sp.eye(m)],
                 [D1, sp.csr_matrix((n - 1, n)), None, None], [-D1, sp.csr_matrix((n - 1, n)), None, None]]).tocsr()
    g = np.full(n - 1, G)
    g[flat] = 0
    b = np.r_[tg, -tg, -np.maximum(lo, -1e4), np.minimum(hi, 1e4), np.zeros(2 * m), g, g]
    bd = [(None, None)] * n + [(0, None)] * (2 * n + m)
    for i, y in fixed.items():
        bd[i] = (y, y)
    y = None
    for r in range(rounds):
        c = np.r_[np.zeros(n), w, np.full(n, 40.0), lam * wt]
        q = linprog(c, A_ub=A, b_ub=b, bounds=bd, method="highs")
        assert q.status == 0, q.message
        y = q.x[:n]
        k = np.abs(D2 @ y)
        near = np.convolve(k, np.ones(9), "same")          # 近くに折れがある所へまとめる
        wt = .35 + .65 * .6 / (near + .6)
        print(f"   {r}: 折れ点 {(k > .05).sum()}  罰 {q.x[2 * n:3 * n].sum():.1f}  平均の差 {np.average(np.abs(y - tg), weights=w + 1e-9):.2f}")
    v = q.x[2 * n:3 * n]
    i = np.where(v > .3)[0]
    for g in np.split(i, np.where(np.diff(i) > 4)[0] + 1) if len(i) else []:
        j = g[np.argmax(v[g])]
        print(f"   破れ {sk[g[0]]:.0f}〜{sk[g[-1]]:.0f}: {v[j]:.1f} m（下限 {lo[j]:.1f} 上限 {hi[j]:.1f} 値 {y[j]:.1f}）")
    return y


def pvis(sk, y, tol=.06):
    """折れ線から、勾配の折れ点を取り出す。近い折れ点はまとめる。"""
    g = np.diff(y) / np.diff(sk) * 1000
    k = np.diff(g)
    i = np.where(np.abs(k) > tol)[0]
    groups = np.split(i, np.where(np.diff(i) > 6)[0] + 1) if len(i) else []
    out = [(sk[0], y[0])]
    for q in groups:
        # 前後の勾配の線の交点
        a, b = q[0], q[-1] + 1
        g0, g1 = g[a] / 1000, g[b] / 1000
        s0, y0, s1, y1 = sk[a + 1], y[a + 1], sk[b], y[b]
        if a + 1 == b or abs(g1 - g0) < 1e-5:
            out.append(((s0 + s1) / 2, (y0 + y1) / 2))
        else:
            s = (y1 - g1 * s1 - y0 + g0 * s0) / (g0 - g1)
            s = min(max(s, s0 - 100), s1 + 100)
            out.append((s, y0 + g0 * (s - s0)))
    out.append((sk[-1], y[-1]))
    return [(float(a), float(b)) for a, b in out]


if __name__ == "__main__":
    import line
    s, H, O, W, S0 = corridor()
    S1 = S0 + W[0][-1]
    R = split_gaps(runs(W, S0))
    X = crossings(W, S0)
    kind = np.array(["B"] * len(s))
    port = np.full(len(s), 1e9)                            # いちばん近い坑口までの距離
    for a, b, k, _ in R:
        kind[(s >= a) & (s <= b)] = k
        if k == "T":
            for q in (a, b):
                port = np.minimum(port, np.abs(s - q))
    c = H[:, 8]
    mid = np.median(H[:, 5:12], 1)
    smooth = mid.copy()                                    # 同じ構造の区間の中だけでならす
    for a, b, k, _ in R:
        i = np.where((s >= a) & (s <= b))[0]
        for j in i:
            smooth[j] = np.median(mid[max(i[0], j - 30):min(i[-1], j + 30) + 1])
    lo, hi = np.full(len(s), -1e4), np.full(len(s), 1e4)
    B, T, E = kind == "B", kind == "T", kind == "E"
    lo[B] = np.where(port[B] > 70, np.maximum(np.maximum(smooth[B] + 6.2, mid[B] + 4.5), H[B][:, 5:12].max(1) + 4.0), mid[B])
    n_ = B & (port < 220)                                  # 坑口のすぐ外は、切土から高架へ移るところ
    lo[n_] = np.minimum(lo[n_], mid[n_] + np.interp(port[n_], [0, 80, 220], [-5.0, .5, 6.0]))
    hi[T] = np.where(port[T] > 60, H[T][:, 6:11].min(1) - np.interp(port[T], [60, 400], [6.5, 7.6]), H[T][:, 8] - np.interp(port[T], [0, 60], [-1.0, 6.5]))
    tg, w = smooth + 9.5, np.where(B, .012, 0.0)
    lo[E], hi[E] = mid[E] + F - .4, mid[E] + F + .4
    tun_e = E & ((port < 330) | ((s > -33026) & (s < -31600)))   # 坑口の前の切土などは、ゆるい条件にする
    lo[tun_e], hi[tun_e] = mid[tun_e] - np.interp(port[tun_e], [0, 150], [14, 3]), mid[tun_e] + 9
    for a, b, k, _ in R:                                   # 沢を渡る短い明かり区間は、低くてよい
        if k == "B" and b - a < 250:
            q = (s >= a) & (s <= b)
            lo[q] = np.minimum(lo[q], np.min(mid[q]) + 3.0)
    yard = (s > -32980) & (s < -32440)                     # 上毛高原の保守基地と同じ高さの所
    lo[yard], hi[yard] = mid[yard] + F - .3, mid[yard] + F + .3
    print("交差:")
    for q, k, br, name, layer, tn in X:
        i = int(np.argmin(np.abs(s - q)))
        if kind[i] != "B" or tn == "yes" or q < -151800 or name in NEWER:   # 大宮駅の南で並んで走る埼京線は、交差ではない
            continue
        need = mid[i] + (8.6 if k == "rail" else 7.6) + (6.5 if br else 0)
        a = np.abs(s - q) < 12
        lo[a] = np.maximum(lo[a], need)
        if br:
            print(f"   {q:8.0f} {k} {'橋' if br else ''} {name} {layer} 地面 {mid[i]:.1f} → RL ≥ {need:.1f}")
    q = (s > -144700) & (s < -142900)                      # 大宮の北: 東北新幹線を上でまたぐ（相手のレール面 18.3 m + 建築限界と桁）
    lo[q] = np.maximum(lo[q], 26.6)
    sk = np.r_[np.arange(S0, S1, STEP), S1]
    idx = np.clip(np.searchsorted(s, sk), 0, len(s) - 1)
    pool = lambda v, f: np.array([f(v[max(0, i - 1):i + 2]) for i in idx])
    LO, HI, TG, WT = pool(lo, np.max), pool(hi, np.min), pool(tg, np.median), pool(w, np.median)
    flat_s = np.zeros(len(sk) - 1, bool)
    m = (sk[:-1] + sk[1:]) / 2
    for name, at, half, up in STATIONS:
        flat_s |= np.abs(m - at) < half
        if up:
            q = np.abs(sk - at) < half
            g = np.median(mid[np.abs(s - at) < 200])
            TG[q], WT[q] = g + up, .5
            LO[q] = np.maximum(LO[q], g + up - 1.0)
            print(f"{name}: 地面 {g:.1f} レール面 {g + up:.1f}")
    out = []
    for a, b in ((S0, fit.MID[0]), (fit.MID[1], S1)):
        q = (sk >= a - 1e-6) & (sk <= b + 1e-6)
        k = np.r_[a, sk[q][(sk[q] > a + 1) & (sk[q] < b - 1)], b]
        J = np.interp(k, sk, np.arange(len(sk))).round().astype(int)
        gr, y0 = line.grades(line.PVI, *fit.MID)
        yy = np.interp([0, fit.MID[1] - fit.MID[0]], *line.profile_xy(gr, y0))
        fixed = {}
        if b == fit.MID[0]:
            g = gr[0][1]
            fixed = {len(k) - 1: yy[0], len(k) - 2: yy[0] - g * (k[-1] - k[-2])}
            # 大清水トンネルの頂上
            HI[J] = np.where(k > -24000, np.minimum(HI[J], SUMMIT[2]), HI[J])
            t = int(np.argmin(abs(k - (-16500))))
            LO[J[t]] = SUMMIT[2] - .1
        else:
            fixed = {0: yy[1], 1: yy[1] + gr[-1][2] * (k[1] - k[0])}
        fl = np.zeros(len(k) - 1, bool)
        km = (k[:-1] + k[1:]) / 2
        for name, at, half, up in STATIONS:
            fl |= np.abs(km - at) < half
        y = solve(k, LO[J], HI[J], TG[J], WT[J], fixed, fl, lam=.9)
        out.append((k, y))
    pv = [pvis(*q) for q in out]
    A = whole.table()
    A["pvi"] = dict(south=pv[0], north=pv[1])
    A["runs"] = R
    json.dump(A, open(fit.OUT, "w"), indent=0, ensure_ascii=False)
    for q in pv:
        print(len(q), "点")
        for (a, u), (b, v) in zip(q, q[1:]):
            print(f"   {a:9.0f} {u:7.1f}  {(v - u) / (b - a) * 1000:6.1f}‰  {b - a:6.0f} m")
