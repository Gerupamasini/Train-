"""シミュレーターの路線データ（site/sim/routes/<id>/）の標高を、Blender のスクリプトから読む。site/sim/js/terrain.js と同じ計算の簡略版。"""
import gzip
import json
import os
import struct

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
N, M = 128, 129


class Terrain:
    """標高のシート（land/<名前>.bin.gz）を、必要になった場所の分だけ読む。"""

    def __init__(self, route):
        self.dir = os.path.join(ROOT, "site", "sim", "routes", route)
        idx = json.load(open(os.path.join(self.dir, "land.json")))
        self.levels = [(L["size"], L["step"], {}, L["unit"]) for L in idx["h"]]
        self.sheets = [(idx[k]["size"], pre, {tuple(q) for q in idx[k]["tiles"]}) for k, pre in (("far", "f"), ("near", "n"))]
        self.got = set()

    def _load(self, name):
        b = gzip.open(os.path.join(self.dir, "land", name + ".bin.gz")).read()
        n = struct.unpack("<I", b[:4])[0]
        head, raw, at = json.loads(b[4:4 + n]), np.frombuffer(b, np.uint8), 4 + n
        for l, i, j, base in head["h"]:
            q = raw[at:at + 2 * M * M]
            at += 2 * M * M
            e = (q[:M * M].astype(np.int32) | (q[M * M:].astype(np.int32) << 8))
            e = np.where(e >= 32768, e - 65536, e).reshape(M, M)
            e[:, 0] = np.cumsum(e[:, 0])
            self.levels[l][2][i, j] = (np.cumsum(e, axis=1) + base) / self.levels[l][3]

    def height(self, x, z):
        """世界座標（x 東、z 南）の点の標高 (m)。"""
        x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
        out = np.zeros(x.shape)
        for size, pre, has in self.sheets:
            I, J = np.floor(x / size).astype(int), np.floor(z / size).astype(int)
            for k in set(zip(I.ravel().tolist(), J.ravel().tolist())) & has:
                if (pre, k) not in self.got:
                    self.got.add((pre, k))
                    self._load(f"{pre}_{k[0]}_{k[1]}")
        for size, step, tiles, _ in self.levels:           # 粗い段から順に、細かい段で上書きする
            I, J = np.floor(x / size).astype(int), np.floor(z / size).astype(int)
            for k in set(zip(I.ravel().tolist(), J.ravel().tolist())):
                q = tiles.get(k)
                if q is None:
                    continue
                m = (I == k[0]) & (J == k[1])
                u, v = (x[m] - k[0] * size) / step, (z[m] - k[1] * size) / step
                a, b = np.minimum(u.astype(int), N - 1), np.minimum(v.astype(int), N - 1)
                fx, fz = u - a, v - b
                out[m] = (q[b, a] * (1 - fx) + q[b, a + 1] * fx) * (1 - fz) + (q[b + 1, a] * (1 - fx) + q[b + 1, a + 1] * fx) * fz
        return out
