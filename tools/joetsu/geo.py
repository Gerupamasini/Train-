"""座標変換と、国土地理院タイルの取得。

世界座標（シミュレーターと同じ）: 平面直角座標系 第 VIII 系（EPSG:6676）で、越後湯沢駅を原点とする。
  x = 東 (m)、z = 南 (m)、y = 標高 T.P. (m)

タイルは CACHE（環境変数 JOETSU_CACHE、省略時は ~/.cache/joetsu）に保存し、同じものは二度取りに行かない。
"""
import json
import math
import os
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image
from pyproj import Transformer

CACHE = os.environ.get("JOETSU_CACHE") or os.path.expanduser("~/.cache/joetsu")
ORIGIN = (36.9359, 138.8094)            # 越後湯沢駅（新幹線ホームの中ほど）
_FWD = Transformer.from_crs("EPSG:4326", "EPSG:6676", always_xy=True)
_INV = Transformer.from_crs("EPSG:6676", "EPSG:4326", always_xy=True)
E0, N0 = _FWD.transform(ORIGIN[1], ORIGIN[0])
UA = "joetsu-route-builder/1.0"


def world(lat, lon):
    """緯度経度 → (x, z)。配列でもよい。"""
    e, n = _FWD.transform(lon, lat)
    return np.asarray(e) - E0, N0 - np.asarray(n)


def latlon(x, z):
    lon, lat = _INV.transform(np.asarray(x) + E0, N0 - np.asarray(z))
    return lat, lon


def pixel(lat, lon, zoom):
    """メルカトルの画素座標（タイル 256 px）。"""
    n = 256 * 2 ** zoom
    px = (np.asarray(lon) + 180) / 360 * n
    py = (1 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2 * n
    return px, py


def fetch(url, path):
    """1 つ取得する。ない (404) ときは None。"""
    if os.path.exists(path):
        return path if os.path.getsize(path) else None
    os.makedirs(os.path.dirname(path), exist_ok=True)
    for k in range(5):
        try:
            b = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30).read()
            break
        except urllib.error.HTTPError as e:
            if e.code == 404:
                b = b""
                break
            time.sleep(1 + 2 * k)
        except OSError:
            time.sleep(1 + 2 * k)
    else:
        raise RuntimeError(f"取得できません: {url}")
    part = f"{path}.{os.getpid()}.{threading.get_ident()}.part"  # 同じタイルを同時に取っても壊れないようにする
    with open(part, "wb") as f:
        f.write(b)
    os.replace(part, path)
    return path if b else None


def tiles(layer, ext, zoom, keys, workers=12):
    """[(x, y)] のタイルをまとめて取り、{(x, y): パス} を返す。"""
    def one(k):
        p = os.path.join(CACHE, layer, str(zoom), str(k[0]), f"{k[1]}.{ext}")
        return k, fetch(f"https://cyberjapandata.gsi.go.jp/xyz/{layer}/{zoom}/{k[0]}/{k[1]}.{ext}", p)
    with ThreadPoolExecutor(workers) as ex:
        return {k: p for k, p in ex.map(one, sorted(set(keys))) if p}


def _need(px, py, pad=1):
    a = np.unique(np.stack([np.floor((px + d) / 256).astype(int).ravel() * 1_000_000 + np.floor((py + e) / 256).astype(int).ravel()
                            for d in (-pad, pad) for e in (-pad, pad)]))
    return [(int(v // 1_000_000), int(v % 1_000_000)) for v in a]


def _mosaic(layer, ext, zoom, px, py, read, fill):
    keys = _need(px, py)
    got = tiles(layer, ext, zoom, keys)
    x0, y0 = min(k[0] for k in keys), min(k[1] for k in keys)
    x1, y1 = max(k[0] for k in keys), max(k[1] for k in keys)
    first = None
    for k, p in got.items():
        a = read(p)
        if first is None:
            first = np.full(((y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256) + a.shape[2:], fill, a.dtype)
        first[(k[1] - y0) * 256:(k[1] - y0 + 1) * 256, (k[0] - x0) * 256:(k[0] - x0 + 1) * 256] = a
    return first, px - x0 * 256 - .5, py - y0 * 256 - .5


def _bilinear(img, fx, fy):
    h, w = img.shape[:2]
    ix, iy = np.clip(np.floor(fx).astype(int), 0, w - 2), np.clip(np.floor(fy).astype(int), 0, h - 2)
    u, v = np.clip(fx - ix, 0, 1), np.clip(fy - iy, 0, 1)
    if img.ndim == 3:
        u, v = u[..., None], v[..., None]
    return (img[iy, ix] * (1 - u) + img[iy, ix + 1] * u) * (1 - v) + (img[iy + 1, ix] * (1 - u) + img[iy + 1, ix + 1] * u) * v


def _dem_png(p):
    a = np.asarray(Image.open(p).convert("RGB")).astype(np.int64)
    v = a[..., 0] * 65536 + a[..., 1] * 256 + a[..., 2]
    h = np.where(v < 2 ** 23, v * .01, (v - 2 ** 24) * .01).astype(np.float32)
    h[v == 2 ** 23] = np.nan
    return h


DEMS = (("dem1a_png", 17), ("dem5a_png", 15), ("dem_png", 14))


def elevation(x, z, fine=0):
    """世界座標の配列に対する標高。fine: 使い始める DEM（0: 1 m、1: 5 m、2: 10 m）。欠けは粗いほうで埋める。"""
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    lat, lon = latlon(x, z)
    out = np.full(x.shape, np.nan, np.float32)
    for layer, zoom in DEMS[fine:]:
        bad = np.isnan(out)
        if not bad.any():
            break
        px, py = pixel(lat[bad], lon[bad], zoom)
        img, fx, fy = _mosaic(layer, "png", zoom, px, py, _dem_png, np.nan)
        if img is not None:
            out[bad] = _bilinear(img, fx, fy)
    return out


def photo(x, z, zoom=18):
    """全国最新写真（シームレス）の色 (…, 3) 0〜255。"""
    lat, lon = latlon(x, z)
    px, py = pixel(lat, lon, zoom)
    img, fx, fy = _mosaic("seamlessphoto", "jpg", zoom, px, py, lambda p: np.asarray(Image.open(p).convert("RGB")).astype(np.float32), 0)
    return _bilinear(img, fx, fy)


_wc = None


def worldcover(x, z):
    """ESA WorldCover 2021 の種類（10 樹木 30 草地 40 耕地 50 市街地 60 裸地 80 水面）。"""
    global _wc
    if _wc is None:
        _wc = np.load(os.path.join(CACHE, "worldcover.npy"), mmap_mode="r"), json.load(open(os.path.join(CACHE, "worldcover.json")))
    a, t = _wc
    lat, lon = latlon(x, z)
    i = np.clip(((lon - t[2]) / t[0]).astype(int), 0, a.shape[1] - 1)
    j = np.clip(((lat - t[5]) / t[4]).astype(int), 0, a.shape[0] - 1)
    return a[j, i]


def balance(im, z):
    """撮影日の違う写真の色かぶりを直す。町の中の灰色（舗装・屋根）が灰色になる倍率を、南の湯沢と北の浦佐で別々に測った値。"""
    k = np.clip((-15000 - np.asarray(z, float)) / 5500, 0, 1)[..., None]
    return im * ((1 - k) * np.array([1.03, .955, 1.00]) + k * np.array([.925, 1.11, 1.12]))


def grid(x0, x1, z0, z1, step):
    """画像の並び（行 = z、列 = x）の格子の中心。"""
    xs = np.arange(x0 + step / 2, x1, step)
    zs = np.arange(z0 + step / 2, z1, step)
    return np.meshgrid(xs, zs)
