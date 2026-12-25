#!/usr/bin/env python3
"""街並みの元データを作る: 建物の輪郭・種類・高さ・屋根の色。

  python3 tools/joetsu/town.py

輪郭と種類は国土地理院のベクトルタイル（experimental_bvmap、2500 レベル）、階数は OpenStreetMap、屋根の色は空中写真から拾う。
出力: blender/joetsu/data/town.json  [[種類, 階数か 0, [r, g, b], [x, z, x, z, ...]], ...]（世界座標、10 cm 単位の整数）
"""
import json
import os
import sys

import mapbox_vector_tile
import numpy as np
from shapely import STRtree, contains_xy
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import geo          # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
DATA = os.path.join(ROOT, "blender", "joetsu", "data")
URL = "https://cyberjapandata.gsi.go.jp/xyz/experimental_bvmap/{z}/{x}/{y}.pbf"
Z = 16
# 本線・ガーラ湯沢線から何 m までを作るか: (線, はじめ, おわり, 幅)
AREA = [("D", -700, 1500, 850), ("G1", 300, 2250, 650), ("D", 1560, 1720, 300), ("D", 6140, 6360, 350), ("D", 10400, 11500, 350), ("D", 13880, 14080, 350), ("D", 25100, 30850, 620)]


def area():
    T = json.load(open(os.path.join(DATA, "tracks.json")))
    out = []
    for k, a, b, w in AREA:
        q = np.array(T["lines"][k])
        l = q[:, 0] + (T["S0"] if k == "D" else 0)
        i = (l >= a) & (l <= b)
        out.append(LineString(q[i][:, 1:3]).buffer(w, cap_style="flat" if len(out) else "round"))
    return unary_union(out)


def tile(x, y):
    p = geo.fetch(URL.format(z=Z, x=x, y=y), os.path.join(geo.CACHE, "bv", str(Z), str(x), f"{y}.pbf"))
    if not p:
        return []
    d = mapbox_vector_tile.decode(open(p, "rb").read()).get("building")
    if not d:
        return []
    n, e = 2 ** Z, d["extent"]
    out = []
    for f in d["features"]:
        g = f["geometry"]
        for c in [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"] if g["type"] == "MultiPolygon" else []:
            q = np.array(c[0], float)                      # 復号した座標は上が正
            lon = (x + q[:, 0] / e) / n * 360 - 180
            lat = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * (y + 1 - q[:, 1] / e) / n))))
            X, Y = geo.world(lat, lon)
            out.append((f["properties"]["ftCode"], Polygon(np.c_[X, Y]).buffer(0)))
    return out


def footprints(A):
    x0, z0, x1, z1 = A.bounds
    la, lo = geo.latlon(np.array([x0, x1, x0, x1]), np.array([z0, z0, z1, z1]))
    px, py = geo.pixel(la, lo, Z)
    todo = []
    for x in range(int(px.min() // 256), int(px.max() // 256) + 1):
        for y in range(int(py.min() // 256), int(py.max() // 256) + 1):
            lon = np.array([x, x + 1, x + 1, x]) / 2 ** Z * 360 - 180
            lat = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * np.array([y, y, y + 1, y + 1]) / 2 ** Z))))
            if A.intersects(Polygon(np.c_[geo.world(lat, lon)])):
                todo.append((x, y))
    with geo.ThreadPoolExecutor(8) as ex:
        got = [q for l in ex.map(lambda t: tile(*t), todo) for q in l]
    print(f"タイル {len(todo)}  建物 {len(got)}")
    # タイルの境目で切れた建物をつなぐ（タイルは少しずつ重なっているので、同じ種類で重なるものは 1 つ）
    out = []
    for code in sorted({c for c, _ in got}):
        u = unary_union([g.buffer(.08, join_style="mitre") for c, g in got if c == code])
        out += [(code, g.buffer(-.08, join_style="mitre")) for g in getattr(u, "geoms", [u])]
    return [(c, p) for c, g in out for p in getattr(g, "geoms", [g]) if p.area > 14 and A.intersects(p.centroid)]


def levels():
    """OpenStreetMap の階数・高さ: (輪郭, 階数)"""
    out = []
    for e in json.load(open(os.path.join(geo.CACHE, "osm", "bld.json")))["elements"]:
        t = e.get("tags", {})
        n = t.get("building:levels") or (float(t["height"].split()[0]) / 3.2 if t.get("height") else None)
        g = e.get("geometry")
        if n and g and len(g) > 3:
            try:
                out.append((Polygon(np.c_[geo.world(np.array([q["lat"] for q in g]), np.array([q["lon"] for q in g]))]).buffer(0), float(n), t.get("name")))
            except ValueError:
                pass
    return out


def main():
    A = area()
    B = footprints(A)
    L = levels()
    T = STRtree([g for g, _, _ in L])
    rows = []
    # 屋根の色: 輪郭の内側の点の中央値
    pts, own = [], []
    for i, (c, g) in enumerate(B):
        q = g.buffer(-1.2)
        q = g if q.is_empty else q
        x0, z0, x1, z1 = q.bounds
        r = np.random.default_rng(i)
        p = np.c_[r.uniform(x0, x1, 40), r.uniform(z0, z1, 40)]
        p = p[contains_xy(q, p[:, 0], p[:, 1])][:14]
        p = p if len(p) else np.array([[g.centroid.x, g.centroid.y]])
        pts.append(p)
        own.append(np.full(len(p), i))
    P, own = np.concatenate(pts), np.concatenate(own)
    col = np.concatenate([geo.balance(np.asarray(geo.photo(P[k:k + 20000, :1], P[k:k + 20000, 1:], 17), float), P[k:k + 20000, 1:]).reshape(-1, 3).clip(0, 255) for k in range(0, len(P), 20000)])
    for i, (c, g) in enumerate(B):
        n = 0
        for j in T.query(g):
            if L[j][0].intersection(g).area > .4 * g.area:
                n = max(n, L[j][1])
        q = np.array(g.simplify(.25).exterior.coords)[:-1]
        rows.append([c, round(n), np.median(col[own == i], 0).round().astype(int).tolist(), np.round(q * 10).astype(int).ravel().tolist()])
    json.dump(rows, open(os.path.join(DATA, "town.json"), "w"), separators=(",", ":"))
    import collections
    print(len(rows), collections.Counter(r[0] for r in rows), os.path.getsize(os.path.join(DATA, "town.json")) // 1000, "kB")


if __name__ == "__main__":
    main()
