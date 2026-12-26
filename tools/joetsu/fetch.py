#!/usr/bin/env python3
"""OpenStreetMap（線路・建物）と ESA WorldCover（土地利用）を CACHE に取る。国土地理院のタイルは geo.py が使うときに取る。

  python3 tools/joetsu/fetch.py

必要なもの: pip install numpy scipy pillow pyproj shapely rasterio
"""
import json
import os
import sys
import urllib.parse
import urllib.request

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo          # noqa: E402

API = os.environ.get("OVERPASS") or "https://maps.mail.ru/osm/tools/overpass/api/interpreter"
QUERY = {
    # 線路（ホーム・駅も）。節点の座標つき
    "rail": "[out:json][timeout:180][bbox:36.72,138.70,37.32,139.05];(way[railway];node[railway~\"station|halt|stop\"];);out body;>;out skel qt;",
    "bld": "[out:json][timeout:180][bbox:36.90,138.76,37.19,138.96];(way[building];relation[building];);out geom;",
}
COVER = "/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N36E138_Map.tif"


def osm(name):
    p = os.path.join(geo.CACHE, "osm", name + ".json")
    if os.path.exists(p):
        return
    os.makedirs(os.path.dirname(p), exist_ok=True)
    q = urllib.request.Request(API, urllib.parse.urlencode({"data": QUERY[name]}).encode(), {"User-Agent": geo.UA})
    b = urllib.request.urlopen(q, timeout=240).read()
    json.loads(b)
    open(p, "wb").write(b)
    print(p, len(b))


def worldcover():
    p = os.path.join(geo.CACHE, "worldcover.npz")
    if os.path.exists(p):
        return
    import rasterio
    from rasterio.windows import from_bounds
    with rasterio.open(COVER) as f:
        w = from_bounds(138.70, 36.85, 139.06, 37.29, f.transform).round_offsets().round_lengths()
        np.savez_compressed(p, a=f.read(1, window=w), t=np.array(f.window_transform(w)[:6]))
    print(p)


if __name__ == "__main__":
    osm("rail"), osm("bld"), worldcover()
