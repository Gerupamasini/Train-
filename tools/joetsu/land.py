#!/usr/bin/env python3
"""地形・土地利用・空中写真のデータを作り、site/sim/routes/joetsu/ に書く。

  python3 tools/joetsu/land.py height     標高（height.bin.gz）
  python3 tools/joetsu/land.py cover      土地利用（cover.bin.gz）。先に photo を作っておく
  python3 tools/joetsu/land.py photo      空中写真のタイル（photo/<大きさ>/<i>_<j>.webp）
  python3 tools/joetsu/land.py index      land.json（一覧）。最後に作る

世界座標の正方形タイルに切って持つ。i = floor(x / 大きさ)、j = floor(z / 大きさ)。
標高: 国土地理院 基盤地図情報（1 m・5 m・10 m メッシュ）、写真: 全国最新写真（シームレス）、土地利用: ESA WorldCover 2021。
"""
import gzip
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo          # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "site", "sim", "routes", "joetsu")
TRACKS = json.load(open(os.path.join(ROOT, "blender", "joetsu", "data", "tracks.json")))
AREA = (-8192, 20480, -36864, 8192)              # 全体の範囲 x0, x1, z0, z1
N = 128                                          # 標高タイル 1 枚の格子の数
# 標高の段: 大きさ (m)、格子の間隔、線路からの距離、元の DEM
LEVELS = [dict(size=8192, step=64, dem=2), dict(size=1024, step=8, dem=1), dict(size=256, step=2, dem=0)]
# 写真。遠くは撮影時期の違う写真の継ぎ目が目立つので使わず、土地利用から色を作る（site/sim/js/land-view.js）
PHOTOS = [dict(size=1024, px=512, zoom=16), dict(size=256, px=512, zoom=18)]
COARSE, FINE = 24, 4                             # 土地利用の格子 (m): 全体と、写真のある範囲


def track_points(names, rng=None):
    out = []
    for k in names:
        a = np.array(TRACKS["lines"][k])
        if rng and k in ("D", "U"):
            s = a[:, 0] + TRACKS["S0"]
            a = a[np.any([(s >= u) & (s <= v) for u, v in rng], axis=0)]
        out.append(a[:, 1:3])
    return np.concatenate(out)


OPEN = [(-520, 1760), (6120, 6390), (10380, 10620), (11150, 11520), (13880, 14070), (25150, 30800)]
YZ = ["G1", "G2", "W1", "E1", "m1", "m2", "m3"]


def cover_tiles(size, pts, reach):
    """点からの距離が reach 以内にかかるタイル。"""
    got = set()
    q = np.unique(np.round(pts / 20) * 20, axis=0)
    r = int(np.ceil(reach / size))
    for x, z in q:
        i, j = int(np.floor(x / size)), int(np.floor(z / size))
        for a in range(i - r, i + r + 1):
            for b in range(j - r, j + r + 1):
                dx = max(a * size - x, 0, x - (a + 1) * size)
                dz = max(b * size - z, 0, z - (b + 1) * size)
                if dx * dx + dz * dz < reach * reach:
                    got.add((a, b))
    return sorted(got)


def grid_all(size):
    x0, x1, z0, z1 = AREA
    return [(i, j) for i in range(int(np.floor(x0 / size)), int(np.ceil(x1 / size))) for j in range(int(np.floor(z0 / size)), int(np.ceil(z1 / size)))]


def sets(photo=False):
    local, open_, near = track_points(["Dn", "Un"]), track_points(["D"], OPEN), track_points(["D"], [(-520, 1760), (28700, 30600)])
    both = np.concatenate([local, open_, track_points(YZ + ["Sp"])])
    if photo:
        town = np.concatenate([near, track_points(YZ)])
        wide = sorted(set(cover_tiles(1024, both, 420)) | set(cover_tiles(1024, town, 1300)))
        return [wide, cover_tiles(256, town, 150)]
    return [grid_all(8192), cover_tiles(1024, both, 900), cover_tiles(256, np.concatenate([open_, track_points(YZ + ["Sp"])]), 130)]


# 建物を取り除ききれずに盛り上がっている場所をならす: 多角形の中を、縁の低いほうの高さにする
PATCH = [
    [(-931, -1692), (-878, -1698), (-835, -1566), (-888, -1552)],     # ガーラ湯沢駅の駅舎（線路とホームの上に建つ）
]


def patch(x, z, h):
    for poly in PATCH:
        p = np.array(poly, float)
        x0, z0 = p.min(0) - 5
        x1, z1 = p.max(0) + 5
        m = (x > x0) & (x < x1) & (z > z0) & (z < z1)
        if not m.any():
            continue
        inside = np.zeros(m.sum(), bool)
        a, b = x[m], z[m]
        for (u, v), (s, t) in zip(p, np.roll(p, -1, axis=0)):
            c = (v > b) != (t > b)
            with np.errstate(divide="ignore", invalid="ignore"):
                inside ^= c & (a < (s - u) * (b - v) / (t - v) + u)
        k = h[m]
        k[inside] = np.minimum(k[inside], 349.8)
        h[m] = k
    return h


def heights():
    index, blobs, at = [], [], 0
    for L, tiles in zip(LEVELS, sets()):
        g = np.arange(N + 1) * L["step"]
        keys = [(i, j) for i, j in tiles]

        def one(k):
            x, z = np.meshgrid(k[0] * L["size"] + g, k[1] * L["size"] + g)
            h = geo.elevation(x.astype(float), z.astype(float), L["dem"])
            return patch(x, z, np.nan_to_num(h, nan=0.0))

        with ThreadPoolExecutor(4) as ex:
            res = list(ex.map(one, keys))
        ent = []
        for k, h in zip(keys, res):
            q = np.round(h * 20).astype(np.int32)    # 5 cm 単位
            base = int(q.min())
            q -= base
            # 横→縦の差分にすると、gzip でよく縮む
            d = q.copy()
            d[:, 1:] -= q[:, :-1]
            e = d.copy()
            e[1:, 0] -= d[:-1, 0]
            assert np.abs(e).max() < 32768
            b = e.astype("<i2")
            blobs.append(np.r_[b.ravel().view(np.uint8)[0::2], b.ravel().view(np.uint8)[1::2]].tobytes())   # 下位バイトと上位バイトを分ける
            ent.append([k[0], k[1], base])
        index.append(dict(size=L["size"], step=L["step"], tiles=ent))
        print("標高", L, len(ent), "枚", flush=True)
    raw = b"".join(blobs)
    p = os.path.join(OUT, "height.bin.gz")
    open(p, "wb").write(gzip.compress(raw, 9, mtime=0))
    json.dump(index, open(os.path.join(OUT, "height.json"), "w"), separators=(",", ":"))
    print(p, f"{len(raw) / 1e6:.1f} MB → {os.path.getsize(p) / 1e6:.1f} MB")


def worldcover(x, z):
    """ESA WorldCover 2021 の種類（10 樹木 30 草地 40 耕地 50 市街地 60 裸地 80 水面）。"""
    d = np.load(os.path.join(geo.CACHE, "worldcover.npz"))
    a, t = d["a"], d["t"]
    lat, lon = geo.latlon(x, z)
    i = np.clip(((lon - t[2]) / t[0]).astype(int), 0, a.shape[1] - 1)
    j = np.clip(((lat - t[5]) / t[4]).astype(int), 0, a.shape[0] - 1)
    return a[j, i]


def pack(wc, forest):
    kind = np.zeros(wc.shape, np.uint8)
    for v, k in ((40, 1), (80, 2), (50, 3), (60, 3)):
        kind[wc == v] = k
    return (kind << 4) | np.round(np.clip(forest, 0, 1) * 15).astype(np.uint8)


def cover():
    from scipy.ndimage import gaussian_filter
    x0, x1, z0, z1 = AREA
    x, z = geo.grid(x0, x1, z0, z1, COARSE)
    f = np.mean([worldcover(x + a, z + b) == 10 for a in (-8, 0, 8) for b in (-8, 0, 8)], axis=0)
    c = pack(worldcover(x, z), f)
    out = [c.tobytes()]
    meta = dict(x0=x0, z0=z0, step=COARSE, w=c.shape[1], h=c.shape[0], size=PHOTOS[0]["size"], fine=FINE, tiles=[])
    n = PHOTOS[0]["size"]
    for i, j in sets(True)[0]:
        x, z = geo.grid(i * n, (i + 1) * n, j * n, (j + 1) * n, FINE)
        wc = worldcover(x, z)
        im = np.asarray(Image.open(os.path.join(OUT, "photo", str(n), f"{i}_{j}.webp")).convert("RGB").resize(x.shape[::-1], Image.BOX), float)
        r, g, b = im[..., 0], im[..., 1], im[..., 2]
        lum = (r + g + b) / 3
        # 樹木の区分の中で、写真でも暗い緑（樹冠）のところだけに木を植える。道路・屋根・駐車場・芝を外す
        tree = gaussian_filter((wc == 10).astype(float), 1.5)
        green = np.clip((2 * g - r - b + 4) / 12, 0, 1) * np.clip((112 - lum) / 24, 0, 1)
        out.append(pack(wc, gaussian_filter(np.clip(tree * 1.6 - .3, 0, 1) * green, .8)).tobytes())
        meta["tiles"].append([i, j])
    raw = b"".join(out)
    p = os.path.join(OUT, "cover.bin.gz")
    open(p, "wb").write(gzip.compress(raw, 9, mtime=0))
    json.dump(meta, open(os.path.join(OUT, "cover.json"), "w"), separators=(",", ":"))
    print(p, f"{len(raw) / 1e6:.1f} MB → {os.path.getsize(p) / 1e6:.1f} MB", len(meta["tiles"]))


def index():
    s = sets(True)
    d = dict(height=json.load(open(os.path.join(OUT, "height.json"))), cover=json.load(open(os.path.join(OUT, "cover.json"))),
             photo=[dict(size=P["size"], tiles=[list(k) for k in q]) for P, q in zip(PHOTOS, s)])
    json.dump(d, open(os.path.join(OUT, "land.json"), "w"), separators=(",", ":"))
    for f in ("height.json", "cover.json"):
        os.remove(os.path.join(OUT, f))


def summer(im, x, z):
    """撮影時期の違う写真の色を、夏にそろえる: 樹木は明るさだけ残して同じ緑に、刈り取り後の田は緑に寄せる。"""
    from scipy.ndimage import gaussian_filter as blur
    wc = worldcover(x, z)
    lum = im @ np.array([.3, .59, .11])
    r = 24
    out = im
    for kind, tint, target, amount in ((10, (.80, 1.09, .62), 62, .8), (40, (.93, 1.08, .66), 104, .55)):
        m = (wc == kind).astype(float)
        if m.mean() < .002:
            continue
        w = blur(m, 2)
        mean = blur(lum * m, r) / np.maximum(blur(m, r), 1e-3)
        flat = lum * (target / np.maximum(mean, 20)) ** .75
        if kind == 40:                           # 緑の田・白い道路や屋根はそのまま、黄土色だけを直す
            tan = np.clip((im[..., 0] - im[..., 1] + 6) / 14, 0, 1) * np.clip((im[..., 0] - im[..., 2] - 12) / 20, 0, 1)
            w = w * tan
            amount = .8
        else:                                    # 林の中の道や建物を残す
            w = w * np.clip((150 - lum) / 40, 0, 1)
        k = (np.clip(w, 0, 1) * amount)[..., None]
        out = out * (1 - k) + flat[..., None] * np.array(tint) * k
    return out


def photos(which=None):
    for n, (P, tiles) in enumerate(zip(PHOTOS, sets(True))):
        if which is not None and n not in which:
            continue
        d = os.path.join(OUT, "photo", str(P["size"]))
        os.makedirs(d, exist_ok=True)

        def one(k):
            x, z = geo.grid(k[0] * P["size"], (k[0] + 1) * P["size"], k[1] * P["size"], (k[1] + 1) * P["size"], P["size"] / P["px"])
            im = Image.fromarray(summer(geo.balance(geo.photo(x, z, P["zoom"]).astype(float), z), x, z).clip(0, 255).astype(np.uint8))
            f = os.path.join(d, f"{k[0]}_{k[1]}.webp")
            im.save(f, quality=68, method=6)
            return os.path.getsize(f)

        with ThreadPoolExecutor(4) as ex:
            sz = list(ex.map(one, tiles))
        print("写真", P, len(sz), "枚", f"{sum(sz) / 1e6:.1f} MB", flush=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        s, p = sets(), sets(True)
        print("標高", [len(q) for q in s], "写真", [len(q) for q in p])
    if "height" in a:
        heights()
    if "photo" in a:
        photos([int(v) for v in a if v.isdigit()] or None)
    if "cover" in a:
        cover()
    if "index" in a:
        index()
