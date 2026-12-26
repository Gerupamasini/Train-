"""OpenStreetMap のデータ（Overpass API の JSON）を読む。取得は fetch.py。"""
import json
import os

import numpy as np

import geo

RAIL = os.path.join(geo.CACHE, "osm", "rail.json")


class Rail:
    def __init__(self, path=RAIL):
        d = json.load(open(path, encoding="utf-8"))["elements"]
        self.nodes = {e["id"]: e for e in d if e["type"] == "node"}
        ids = list(self.nodes)
        x, z = geo.world(np.array([self.nodes[i]["lat"] for i in ids]), np.array([self.nodes[i]["lon"] for i in ids]))
        self.pos = {i: (float(a), float(b)) for i, a, b in zip(ids, x, z)}
        self.ways = {e["id"]: e for e in d if e["type"] == "way"}

    def xy(self, way):
        return np.array([self.pos[n] for n in self.ways[way]["nodes"]])


def follow(R, way, rev, z_end):
    """在来線（1067 mm）の本線を、向きの変わり方がいちばん小さい線を選びながら z_end までたどる。返り値 (way の並び, 点列, 橋の両端)。"""
    W = {i: w for i, w in R.ways.items() if w["tags"].get("railway") == "rail" and w["tags"].get("gauge") != "1435" and w["tags"].get("highspeed") != "yes"}
    at = {}
    for i, w in W.items():
        for j, n in enumerate(w["nodes"]):
            at.setdefault(n, []).append((i, j))
    n = W[way]["nodes"][::-1] if rev else W[way]["nodes"]
    pts, ids, br = [R.pos[q] for q in n], [way], []
    while pts[-1][1] > z_end:
        cur, a, b = n[-1], pts[-2], pts[-1]
        h, best = np.arctan2(b[1] - a[1], b[0] - a[0]), None
        for i, j in at[cur]:
            q = W[i]["nodes"]
            for d in (1, -1):
                if i == ids[-1] or not 0 <= j + d < len(q):
                    continue
                u, v = R.pos[q[j]], R.pos[q[j + d]]
                t = abs((np.arctan2(v[1] - u[1], v[0] - u[0]) - h + np.pi) % (2 * np.pi) - np.pi) + .3 * ("service" in W[i]["tags"])
                if best is None or t < best[0]:
                    best = (t, i, j, d)
        if best is None or best[0] > .6:
            break
        _, i, j, d = best
        q = W[i]["nodes"]
        n = q[j:] if d > 0 else q[:j + 1][::-1]
        ids.append(i)
        if "bridge" in W[i]["tags"]:
            br.append((R.pos[n[0]], R.pos[n[-1]]))
        pts += [R.pos[k] for k in n[1:]]
    return ids, np.array(pts), br
