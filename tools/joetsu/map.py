#!/usr/bin/env python3
"""ミニマップと全体マップの下地を作る: 起伏と土地利用の図、ほかの鉄道・高速道路、地名、線路の下の地面の高さ。

  python3 tools/joetsu/map.py

出力: site/sim/routes/joetsu/map_wide.webp（本州中部。240 m/画素）、map.webp（沿線。60 m/画素）、map.json
  map.json: images [{file, x, z, mpp}] 粗い順。図の左上の座標と 1 画素の長さ (m)
            lines [{t: 種類 (rail / express / road), n: 名前, p: [x, z, dx, dz, ...]}]（10 m 単位）
            places [{t: 種類 (peak / water / station), n, x, z, h}]、tunnels [{n, a: [x, z], b: [x, z]}]
            ground {step, p: [x, z, h, ...]}（下り線に沿った自然の地面。1 m 単位、h は 0.1 m 単位）
"""
import json
import os
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, zoom
from scipy.spatial import cKDTree
from shapely.geometry import LineString, MultiLineString, Point, box
from shapely.ops import linemerge, unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo          # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "site", "sim", "routes", "joetsu")
X0, X1, Z0, Z1, MPP = -34000, 94000, -123000, 129000, 60
WIDE = (-250000, 320000, -175000, 180000, 240)
COVER = "/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_%s_Map.tif"
# 山の位置と標高は地理院地図の値。標高は DEM と 60 m 以内で合うことを、作るときに確かめる
PEAKS = [("谷川岳", 36.8372, 138.9302, 1977), ("榛名山", 36.4767, 138.8511, 1449), ("赤城山", 36.5603, 139.1933, 1828), ("苗場山", 36.8458, 138.6903, 2145),
         ("越後駒ヶ岳", 37.1236, 139.0753, 2003), ("弥彦山", 37.7047, 138.8089, 634), ("武尊山", 36.8053, 139.1326, 2158), ("巻機山", 36.9789, 138.9642, 1967), ("守門岳", 37.3978, 139.1364, 1537)]
WATER = [("日本海", 37.93, 138.72), ("信濃川", 37.5520, 138.8790), ("阿賀野川", 37.8300, 139.1450), ("利根川", 36.2180, 139.3400), ("荒川", 36.1080, 139.4300)]
SKIP = ("側線", "貨物")
# 土地の色: 森・草地・田畑・市街地・裸地・水面・湿地（WorldCover の分類）
COLOR = {10: (58, 84, 62), 20: (84, 102, 74), 30: (98, 112, 80), 40: (118, 124, 92), 50: (126, 122, 118), 60: (122, 116, 104), 80: (44, 78, 106), 90: (84, 108, 92)}
SEA = (30, 58, 84)


def wide_cover():
    """本州中部の土地利用。WorldCover の縮小版（約 160 m 間隔）をつなぐ。(配列, 西端, 北端, 1 画素の度)"""
    p, n = os.path.join(geo.CACHE, "worldcover_wide.npy"), 2250
    if not os.path.exists(p):
        import rasterio

        def part(k):
            try:
                with rasterio.open(COVER % f"N{33 + 3 * k[0]}E{135 + 3 * k[1]}") as f:
                    return f.read(1, out_shape=(n, n))
            except rasterio.errors.RasterioIOError:          # 陸のない区画はファイルがない
                return np.zeros((n, n), np.uint8)
        with geo.ThreadPoolExecutor(6) as ex:
            t = list(ex.map(part, [(a, b) for a in (1, 0) for b in range(3)]))
        np.save(p, np.vstack([np.hstack(t[:3]), np.hstack(t[3:])]))
    return np.load(p), 135.0, 39.0, 3 / n


def image(file, X0, X1, Z0, Z1, MPP, level, cover, spread, quality):
    w, h = (X1 - X0) // MPP, (Z1 - Z0) // MPP
    x, z = np.meshgrid(X0 + (np.arange(w) + .5) * MPP, Z0 + (np.arange(h) + .5) * MPP)
    lat, lon = geo.latlon(x, z)
    px, py = geo.pixel(lat, lon, level)
    img, fx, fy = geo._mosaic("dem_png", "png", level, px, py, geo._dem_png, np.nan)
    ok = np.isfinite(img)
    H = geo._bilinear(np.where(ok, img, 0), fx, fy)
    sea = geo._bilinear((~ok).astype(float), fx, fy)
    # 土地利用: 1 画素あたり 9 点の分類を拾って、色を平均する
    lut = np.zeros((256, 3))
    for k, c in COLOR.items():
        lut[k] = c
    lut[[0, 70, 95, 100]] = COLOR[30]
    rgb = np.zeros((h, w, 3))
    for a in (-spread, 0, spread):
        for b in (-spread, 0, spread):
            rgb += lut[cover(x + a, z + b)] / 9
    # 陰影: 北西からの光。細かい起伏と大きな起伏を重ねる
    shade = 0
    for s, k in ((.8, .5), (4, .5)):
        gz, gx = np.gradient(gaussian_filter(H, s) * (1.6 if s < 1 else 2.6) * (MPP / 60) ** .5, MPP)
        n = np.stack([-gx, -gz, np.ones_like(gx)], -1)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        shade = shade + k * (n @ (np.array([-.55, -.55, .63]) / .9998))
    rgb *= (.42 + .92 * np.clip(shade, 0, 1.2))[..., None]
    t = np.clip((H - 900) / 1200, 0, 1)[..., None]           # 高い山は明るく
    rgb = rgb * (1 - .32 * t) + np.array((168, 170, 164)) * .32 * t * (.42 + .92 * np.clip(shade, 0, 1.2))[..., None]
    e = np.clip((sea - .35) / .3, 0, 1)[..., None]
    rgb = rgb * (1 - e) + np.array(SEA) * e
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).save(os.path.join(OUT, file), quality=quality, method=6)
    return H, dict(file=file, x=X0, z=Z0, mpp=MPP)


def ways(name, keep):
    """OSM の線を名前ごとにまとめる。"""
    E = json.load(open(os.path.join(geo.CACHE, "osm", name + ".json")))["elements"]
    node = {e["id"]: (e["lat"], e["lon"]) for e in E if e["type"] == "node"}
    out = {}
    for e in E:
        t = e.get("tags", {})
        n = keep(t) if e["type"] == "way" else None
        if n is None:
            continue
        g = [(p["lat"], p["lon"]) for p in e["geometry"]] if e.get("geometry") else [node[i] for i in e["nodes"] if i in node]
        if len(g) > 1:
            out.setdefault(n, []).append(np.c_[geo.world(*np.array(g).T)])
    return out


def simple(parts, tol):
    """つないで間引く。並んだ複線の片方（すでに描いた線から tol·1.5 以内）は省く。"""
    m = linemerge([LineString(p) for p in parts]) if len(parts) > 1 else LineString(parts[0])
    L = sorted(m.geoms if isinstance(m, MultiLineString) else [m], key=lambda q: -q.length)
    done, out = None, []
    for q in L:
        q = q.intersection(box(X0, Z0, X1, Z1)).simplify(tol)
        if done is not None:
            q = q.difference(done)
        for g in getattr(q, "geoms", [q]):
            if g.geom_type == "LineString" and g.length > 4 * tol:
                out.append(np.array(g.coords))
        if q.length:
            b = q.buffer(tol * 1.5, cap_style="flat")
            done = b if done is None else unary_union([done, b])
    return out


def rail(t):
    if t.get("railway") != "rail" or t.get("service") or not t.get("name") or t["name"].endswith("トンネル") or "上越新幹線" in t["name"] or any(k in t["name"] for k in SKIP):
        return None
    n = t["name"].removeprefix("JR")
    return {"伊勢崎線": "東武伊勢崎線", "信越線": "信越本線"}.get(n, n)


def road(n):
    """高速道路の名前。トンネルや橋だけの名前は、名なしの線にする"""
    n = n.split(";")[0]
    return "" if n.endswith(("トンネル", "橋", "ランプ")) else n


def main():
    T = json.load(open(os.path.join(ROOT, "blender", "joetsu", "data", "tracks.json")))
    A = json.load(open(os.path.join(ROOT, "tools", "joetsu", "alignment.json")))
    D = np.array(T["lines"]["D"])
    s, dx, dz = D[:, 0] + T["base"]["D"], D[:, 1], D[:, 2]
    at = lambda v: [int(round(float(np.interp(v, s, dx)))), int(round(float(np.interp(v, s, dz))))]
    C, west, north, deg = wide_cover()

    def cover(x, z):
        lat, lon = geo.latlon(x, z)
        return C[np.clip(((north - lat) / deg).astype(int), 0, C.shape[0] - 1), np.clip(((lon - west) / deg).astype(int), 0, C.shape[1] - 1)]
    _, wide = image("map_wide.webp", *WIDE, 9, cover, 80, 72)
    H, im = image("map.webp", X0, X1, Z0, Z1, MPP, 11, geo.worldcover, 20, 80)
    lines = []
    for src, kind, keep in (("jr0", "rail", rail), ("jr1", "rail", rail), ("jr2", "rail", rail), ("shinkansen", "express", rail),
                            ("motor", "road", lambda t: road(t.get("name", "")) if t.get("highway") == "motorway" else None)):
        for n, p in ways(src, keep).items():
            for g in simple(p, 40.0):
                q = np.round(g / 10).astype(int)
                lines.append(dict(t=kind, n=n, p=np.r_[q[:1], np.diff(q, axis=0)].ravel().tolist()))
    places = []
    for n, lat, lon, h in PEAKS:
        x, z = map(float, geo.world(lat, lon))
        i, j, r = int((z - Z0) / MPP), int((x - X0) / MPP), 14
        w = H[max(0, i - r):i + r + 1, max(0, j - r):j + r + 1]
        if not w.size or abs(w.max() - h) > 60:
            raise SystemExit(f"{n}: DEM の最高 {w.max() if w.size else None} m と標高 {h} m が合いません")
        k = np.unravel_index(w.argmax(), w.shape)
        places.append(dict(t="peak", n=n, x=int(X0 + (max(0, j - r) + k[1] + .5) * MPP), z=int(Z0 + (max(0, i - r) + k[0] + .5) * MPP), h=h))
    for n, lat, lon in WATER:
        x, z = map(float, geo.world(lat, lon))
        places.append(dict(t="water", n=n, x=round(x), z=round(z)))
    # 在来線の駅: 沿線 9 km まで
    tree, seen = cKDTree(np.c_[dx, dz]), []
    for e in json.load(open(os.path.join(geo.CACHE, "osm", "stations.json")))["elements"]:
        t = e.get("tags", {})
        if t.get("railway") not in ("station", "halt") or not t.get("name") or t.get("station") in ("subway", "monorail"):
            continue
        p = [float(v) for v in geo.world(e["lat"], e["lon"])]
        n = t["name"].removesuffix("駅")
        if tree.query(p)[0] > 9000 or any(m == n and np.hypot(p[0] - q[0], p[1] - q[1]) < 1500 for m, q in seen):
            continue
        seen.append((n, p))
        places.append(dict(t="station", n=n, x=round(p[0]), z=round(p[1])))
    tunnels = [dict(n=n, a=at(a), b=at(b), l=round(b - a)) for a, b, k, n in A["runs"] if k == "T" and n and b - a > 900]
    g = np.arange(s[0], s[-1], 100.0)
    x, z = np.interp(g, s, dx), np.interp(g, s, dz)
    h = geo.elevation(x, z, 1)
    ground = dict(step=100, p=np.c_[np.round(x), np.round(z), np.round(np.nan_to_num(h) * 10)].astype(int).ravel().tolist())
    p = os.path.join(OUT, "map.json")
    json.dump(dict(images=[wide, im], lines=lines, places=places, tunnels=tunnels, ground=ground), open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(p, os.path.getsize(p) // 1000, "kB  線", len(lines), "駅", len(seen), "トンネル", [(t["n"], t["l"]) for t in tunnels], [os.path.getsize(os.path.join(OUT, f)) // 1000 for f in ("map.webp", "map_wide.webp")], "kB")


if __name__ == "__main__":
    main()
