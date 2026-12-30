#!/usr/bin/env python3
"""地形・土地利用・空中写真のデータを作り、site/sim/routes/joetsu/ に書く。

  python3 tools/joetsu/land.py               枚数だけ数える
  python3 tools/joetsu/land.py tone          写真の色かぶりを、町の中の灰色から測る（CACHE/tone.json）
  python3 tools/joetsu/land.py photo [段] [new]  空中写真のタイル（photo/<大きさ>/<i>_<j>.webp）
  python3 tools/joetsu/land.py far           広い範囲の粗い標高・土地利用（land/f_<i>_<j>.bin.gz）
  python3 tools/joetsu/land.py near          線路のまわりの細かい標高・土地利用（land/n_<i>_<j>.bin.gz）。先に photo を作っておく
  python3 tools/joetsu/land.py index         land.json（一覧）。最後に作る

世界座標の正方形タイルに切って持つ。i = floor(x / 大きさ)、j = floor(z / 大きさ)。標高と土地利用は、いくつかのタイルをまとめたシートにして、
シミュレーターが走りながら順に読む（site/sim/js/terrain.js）。シートの中身: 見出しの長さ（4 バイト）、見出し（JSON）、タイルの並び。
標高: 国土地理院 基盤地図情報（1 m・5 m・10 m メッシュ）、写真: 全国最新写真（シームレス）、土地利用: ESA WorldCover 2021。
"""
import gzip
import json
import os
import struct
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo          # noqa: E402
from geo import worldcover      # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "site", "sim", "routes", "joetsu")
TRACKS = json.load(open(os.path.join(ROOT, "blender", "joetsu", "data", "tracks.json")))
N = 128                                          # 標高タイル 1 枚の格子の数
# 標高の段: 大きさ (m)、格子の間隔、元の DEM、高さの単位 (1 / m)
LEVELS = [dict(size=8192, step=64, dem=2, unit=10), dict(size=1024, step=8, dem=1, unit=10), dict(size=256, step=2, dem=0, unit=20)]
FAR, SHEET = 8192, 4096                          # 粗いシートと細かいシートの大きさ (m)
FAR_REACH = 13000                                # 粗いデータを持つ、線路からの距離
COARSE, FINE = 32, 4                             # 土地利用の格子 (m): 粗いシートと、写真のある範囲
# 写真。遠くは撮影時期の違う写真の継ぎ目が目立つので使わず、土地利用から色を作る（site/sim/js/land-view.js）
PHOTOS = [dict(size=1024, px=512, zoom=16, q=62), dict(size=512, px=512, zoom=17, q=58), dict(size=256, px=512, zoom=18, q=62)]
OLD = (-1800, 31500)                             # はじめに作った越後湯沢〜浦佐の範囲（下り線の距離）
STATIONS = {k: v for k, v in TRACKS["center"].items()}


def line(k, step=40.0):
    """線 k の点 [(線での距離, x, z)]。"""
    a = np.array(TRACKS["lines"][k])[:, :3]
    s = np.arange(a[0, 0], a[-1, 0], step)
    return np.c_[s, np.interp(s, a[:, 0], a[:, 1]), np.interp(s, a[:, 0], a[:, 2])]


def down(rng, step=40.0):
    """下り線のうち、下り線の距離が範囲 [(始め, 終わり)] に入る点。"""
    q = line("D", step)
    s = q[:, 0] + TRACKS["base"]["D"]
    return q[np.any([(s >= u) & (s <= v) for u, v in rng], axis=0), 1:]


def ways(names):
    return np.concatenate([line(k)[:, 1:] for k in names])


def structure():
    b = TRACKS["base"]["D"]
    return [(q[0] + b, q[1] + b, q[2]) for q in TRACKS["structure"]["D"]]


def ranges():
    """下り線の範囲: 明かり区間、盛土・切土、坑口。"""
    st = structure()
    open_ = [(a - 60, b + 60) for a, b, k in st if k != "tunnel"]
    earth = [(a - 40, b + 40) for a, b, k in st if k == "earth"]
    mouth = [(p - 90, p + 90) for a, b, k in st if k == "tunnel" for p in (a, b)]
    return open_, earth, mouth


OPEN = [(-520, 1760), (6120, 6390), (10380, 10620), (11150, 11520), (13880, 14070), (25150, 30800)]
YZ = ["G1", "G2", "W1", "E1", "m1", "m2", "m3"]
SIDE = ["KD", "KU", "Us", "B1", "HD", "Dy", "Uy"]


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


_sets = None


def sets():
    """{h: 標高の 3 段, photo: 写真の 3 段} のタイル。"""
    global _sets
    if _sets:
        return _sets
    open_, earth, mouth = ranges()
    new = lambda l: [(a, b) for a, b in l if b < OLD[0] or a > OLD[1]]
    local, old = ways(["Dn", "Un"]), down(OPEN)
    both = np.concatenate([local, old, ways(YZ + ["Sp"])])
    town = np.concatenate([down([(-520, 1760), (28700, 30600)]), ways(YZ)])
    far_, side = down(new(open_)), ways(SIDE)
    st = down([(c - 330, c + 330) for c in STATIONS.values()])
    u = lambda *q: sorted(set().union(*map(set, q)))
    h = [cover_tiles(FAR, np.concatenate([down([(-1e6, 1e6)], 400.0), side]), FAR_REACH),
         u(cover_tiles(1024, both, 900), cover_tiles(1024, far_, 1100), cover_tiles(1024, side, 700)),
         u(cover_tiles(256, np.concatenate([old, ways(YZ + ["Sp"])]), 130), cover_tiles(256, down(new(earth + mouth)), 110))]
    photo = [u(cover_tiles(1024, both, 420), cover_tiles(1024, town, 1300), cover_tiles(1024, far_, 1000), cover_tiles(1024, side, 600)),
             cover_tiles(512, np.concatenate([far_, side]), 150),
             u(cover_tiles(256, town, 150), cover_tiles(256, st, 130))]
    _sets = dict(h=h, photo=photo)
    return _sets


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




def tile(level, i, j):
    """標高タイル 1 枚: (いちばん低い所, 差分のバイト列)"""
    L = LEVELS[level]
    g = np.arange(N + 1) * L["step"]
    x, z = np.meshgrid(i * L["size"] + g, j * L["size"] + g)
    h = geo.elevation(x.astype(float), z.astype(float), L["dem"])
    q = np.round(patch(x, z, np.nan_to_num(h, nan=0.0)) * L["unit"]).astype(np.int32)
    base = int(q.min())
    q -= base
    # 横→縦の差分にすると、gzip でよく縮む
    d = q.copy()
    d[:, 1:] -= q[:, :-1]
    e = d.copy()
    e[1:, 0] -= d[:-1, 0]
    assert np.abs(e).max() < 32768
    b = e.astype("<i2").ravel().view(np.uint8)
    return base, np.r_[b[0::2], b[1::2]].tobytes()   # 下位バイトと上位バイトを分ける


def write(name, head, blobs):
    h = json.dumps(head, separators=(",", ":")).encode()
    p = os.path.join(OUT, "land", name + ".bin.gz")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "wb").write(gzip.compress(struct.pack("<I", len(h)) + h + b"".join(blobs), 9, mtime=0))
    return os.path.getsize(p)


def pack(wc, forest):
    kind = np.zeros(wc.shape, np.uint8)
    for v, k in ((40, 1), (80, 2), (50, 3), (60, 3)):
        kind[wc == v] = k
    return (kind << 4) | np.round(np.clip(forest, 0, 1) * 15).astype(np.uint8)


def far_sheet(k):
    i, j = k
    x, z = geo.grid(i * FAR, (i + 1) * FAR, j * FAR, (j + 1) * FAR, COARSE)
    f = np.mean([worldcover(x + a, z + b) == 10 for a in (-11, 0, 11) for b in (-11, 0, 11)], axis=0)
    base, b = tile(0, i, j)
    return write(f"f_{i}_{j}", dict(h=[[0, i, j, base]], c=[[i, j]]), [b, pack(worldcover(x, z), f).tobytes()])


def fine_cover(i, j):
    """写真のある範囲の土地利用。樹木の区分の中で、写真でも暗い緑（樹冠）のところだけに木を植える。道路・屋根・駐車場・芝を外す。"""
    from scipy.ndimage import gaussian_filter
    n = PHOTOS[0]["size"]
    x, z = geo.grid(i * n, (i + 1) * n, j * n, (j + 1) * n, FINE)
    wc = worldcover(x, z)
    im = np.asarray(Image.open(os.path.join(OUT, "photo", str(n), f"{i}_{j}.webp")).convert("RGB").resize(x.shape[::-1], Image.BOX), float)
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    lum = (r + g + b) / 3
    tree = gaussian_filter((wc == 10).astype(float), 1.5)
    green = np.clip((2 * g - r - b + 4) / 12, 0, 1) * np.clip((112 - lum) / 24, 0, 1)
    return pack(wc, gaussian_filter(np.clip(tree * 1.6 - .3, 0, 1) * green, .8)).tobytes()


def near_sheets():
    """{(i, j): {h: [(段, i, j)], c: [(i, j)]}}"""
    s, out = sets(), {}
    for l in (1, 2):
        n = SHEET // LEVELS[l]["size"]
        for i, j in s["h"][l]:
            out.setdefault((i // n, j // n), dict(h=[], c=[]))["h"].append((l, i, j))
    n = SHEET // PHOTOS[0]["size"]
    for i, j in s["photo"][0]:
        out.setdefault((i // n, j // n), dict(h=[], c=[]))["c"].append((i, j))
    return out


def near_sheet(q):
    (i, j), s = q
    head, blobs = dict(h=[], c=[]), []
    for l, a, b in s["h"]:
        base, d = tile(l, a, b)
        head["h"].append([l, a, b, base])
        blobs.append(d)
    for a, b in s["c"]:
        head["c"].append([a, b])
        blobs.append(fine_cover(a, b))
    return write(f"n_{i}_{j}", head, blobs)


def run(name, f, items, n=4):
    size, done = 0, 0
    with ProcessPoolExecutor(n) as ex:
        for s in ex.map(f, items, chunksize=2):
            size, done = size + s, done + 1
            if done % 50 == 0:
                print(f"   {name} {done}/{len(items)}  {size / 1e6:.1f} MB", flush=True)
    print(name, len(items), "枚", f"{size / 1e6:.1f} MB", flush=True)


def index():
    s = sets()
    d = dict(h=[dict(size=L["size"], step=L["step"], unit=L["unit"], tiles=[list(k) for k in q]) for L, q in zip(LEVELS, s["h"])],
             cover=[dict(size=FAR, step=COARSE), dict(size=PHOTOS[0]["size"], step=FINE)],
             far=dict(size=FAR, tiles=[list(k) for k in s["h"][0]]), near=dict(size=SHEET, tiles=[list(k) for k in sorted(near_sheets())]),
             photo=[dict(size=P["size"], tiles=[list(k) for k in q]) for P, q in zip(PHOTOS, s["photo"])])
    json.dump(d, open(os.path.join(OUT, "land.json"), "w"), separators=(",", ":"))
    print("land.json", os.path.getsize(os.path.join(OUT, "land.json")))


# ---- 写真の色 ----
def tone_one(k):
    """写真 1 枚の中の、町の灰色（舗装・屋根）の平均の色と画素の数。"""
    n = PHOTOS[0]["size"]
    x, z = geo.grid(k[0] * n, (k[0] + 1) * n, k[1] * n, (k[1] + 1) * n, 8)
    im = geo.photo(x, z, 16)
    wc = worldcover(x, z)
    m = (wc == 50) | (wc == 60)
    lum = im.mean(-1)
    m &= (lum > 60) & (lum < 215) & (im.max(-1) - im.min(-1) < 60)
    return [*map(int, k), int(m.sum()), *([float(v) for v in im[m].mean(0)] if m.any() else [0, 0, 0])]


def tone():
    with ProcessPoolExecutor(4) as ex:
        r = list(ex.map(tone_one, sets()["photo"][0], chunksize=4))
    json.dump(r, open(os.path.join(geo.CACHE, "tone.json"), "w"))
    print("色", len(r))


_tone = None


def balance(im, x, z):
    """撮影日の違う写真の色かぶりを直す。越後湯沢〜浦佐は geo.balance の値、ほかはまわりの町の灰色が、決まった明るさの灰色になる倍率。"""
    global _tone
    cx, cz = float(np.mean(x)), float(np.mean(z))
    if -31000 < cz < 3000:
        return geo.balance(im, z)
    if _tone is None:
        _tone = np.array(json.load(open(os.path.join(geo.CACHE, "tone.json"))), float)
    n = PHOTOS[0]["size"]
    d2 = ((_tone[:, 0] + .5) * n - cx) ** 2 + ((_tone[:, 1] + .5) * n - cz) ** 2
    w = _tone[:, 2] * np.exp(-d2 / 2 / 1700 ** 2) + 1e-9
    c = (_tone[:, 3:] * w[:, None]).sum(0) / w.sum()
    return im * np.clip(np.array([121, 120, 115]) / np.maximum(c, 1), .72, 1.45)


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


def photo_one(q):
    n, k = q
    P = PHOTOS[n]
    x, z = geo.grid(k[0] * P["size"], (k[0] + 1) * P["size"], k[1] * P["size"], (k[1] + 1) * P["size"], P["size"] / P["px"])
    im = Image.fromarray(summer(balance(geo.photo(x, z, P["zoom"]).astype(float), x, z), x, z).clip(0, 255).astype(np.uint8))
    f = os.path.join(OUT, "photo", str(P["size"]), f"{k[0]}_{k[1]}.webp")
    os.makedirs(os.path.dirname(f), exist_ok=True)
    im.save(f, quality=P["q"], method=6)
    return os.path.getsize(f)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        s = sets()
        print("標高", [len(q) for q in s["h"]], "写真", [len(q) for q in s["photo"]], "シート", len(near_sheets()))
    if "tone" in a:
        tone()
    if "photo" in a:                             # new をつけると、まだない分だけ
        for n in [int(v) for v in a if v.isdigit()] or range(len(PHOTOS)):
            d = os.path.join(OUT, "photo", str(PHOTOS[n]["size"]))
            run(f"写真 {PHOTOS[n]['size']}", photo_one, [(n, k) for k in sets()["photo"][n] if "new" not in a or not os.path.exists(os.path.join(d, f"{k[0]}_{k[1]}.webp"))])
    if "far" in a:
        run("粗いシート", far_sheet, sets()["h"][0])
    if "near" in a:
        run("細かいシート", near_sheet, sorted(near_sheets().items()))
    if "index" in a:
        index()
