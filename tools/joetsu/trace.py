"""OpenStreetMap の新幹線の線路を、曲がり角を作らずに端から端までたどる。

節点と向きの組を頂点とするグラフの最短経路（渡り線・副本線は遠回り扱い）。
"""
import heapq
import os

import numpy as np

import geo
import osm

RAIL = os.path.join(geo.CACHE, "osm", "shinkansen.json")
_R = None


def rail():
    global _R
    _R = _R or osm.Rail(RAIL)
    return _R


def cost(tags):
    k = 1.0
    if "service" in tags:
        k = 3.0
    return k


def path(start, end, ban=(), name="上越新幹線"):
    """start・end: (x, z)。name の線の、いちばん近い節点から節点まで。返り値 [(way, 節点の並び)]。ban: 使わない way。"""
    R = rail()
    at = {}
    for w, e in R.ways.items():
        if w in ban:
            continue
        for a, b in zip(e["nodes"], e["nodes"][1:]):
            at.setdefault(a, []).append((b, w))
            at.setdefault(b, []).append((a, w))
    P = R.pos
    def near(q):
        """q を通る線（駅の側線や渡り線を除く）の、いちばん近い節点。"""
        best = (1e18, None)
        for w, e in R.ways.items():
            if w in ban or "service" in e["tags"] or name not in e["tags"].get("name", name):
                continue
            p = np.array([P[n] for n in e["nodes"]])
            d = p[1:] - p[:-1]
            u = np.clip(((q - p[:-1]) * d).sum(1) / np.maximum((d * d).sum(1), 1e-9), 0, 1)
            r = np.hypot(*(p[:-1] + d * u[:, None] - q).T)
            i = int(r.argmin())
            if r[i] < best[0]:
                best = (r[i], e["nodes"][i + int(u[i] > .5)])
        return best[1]

    s, t = near(start), near(end)
    head = lambda a, b: np.arctan2(P[b][1] - P[a][1], P[b][0] - P[a][0])
    best, prev, q = {}, {}, []
    for b, w in at[s]:
        heapq.heappush(q, (0.0, (s, b, w), None))
    goal = None
    while q:
        c, k, p = heapq.heappop(q)
        if k in best:
            continue
        best[k], prev[k] = c, p
        a, b, w = k
        if b == t:
            goal = k
            break
        L = np.hypot(P[b][0] - P[a][0], P[b][1] - P[a][1])
        h = head(a, b)
        for n, w2 in at[b]:
            if n == a:
                continue
            d = abs((head(b, n) - h + np.pi) % (2 * np.pi) - np.pi)
            if d > (.35 if w2 != w else 1.5):     # 同じ way の中の急な折れは、地図の誤り（polyline で取り除く）
                continue
            k2 = (b, n, w2)
            if k2 not in best:
                heapq.heappush(q, (c + L * cost(R.ways[w]["tags"]) + 30 * d, k2, k))
    if goal is None:
        raise ValueError("つながっていません")
    seq = []
    while goal:
        seq.append(goal)
        goal = prev[goal]
    out = []
    for a, b, w in seq[::-1]:
        if out and out[-1][0] == w:
            out[-1][1].append(b)
        else:
            out.append((w, [a, b]))
    return out


def polyline(p):
    """path の返り値 → (点列, 距離, [(始め, 終わり, tags)])"""
    R = rail()
    n = [p[0][1][0]] + [k for _, q in p for k in q[1:]]
    xy = np.array([R.pos[k] for k in n])
    for _ in range(4):                                  # 急に折れる点（地図の誤り）は、前後を結ぶ線の上へ移す
        d = np.diff(xy, axis=0)
        h = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
        i = int(np.argmax(np.abs(np.diff(h)))) + 1
        if abs(h[i] - h[i - 1]) < .3:
            break
        c = [j for j in (i - 1, i, i + 1) if 0 < j < len(xy) - 1]
        off = [abs(np.cross(np.r_[xy[j + 1] - xy[j - 1], 0], np.r_[xy[j] - xy[j - 1], 0])[2]) / max(np.hypot(*(xy[j + 1] - xy[j - 1])), 1) for j in c]
        j = c[int(np.argmax(off))]
        xy[j] = (xy[j - 1] + xy[j + 1]) / 2
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
    out, i = [], 0
    for w, q in p:
        j = i + len(q) - 1
        out.append((s[i], s[j], w, R.ways[w]["tags"]))
        i = j
    return xy, s, out
