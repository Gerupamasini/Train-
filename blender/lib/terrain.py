"""シミュレーターの路線データ（site/sim/routes/<id>/）の標高を、Blender のスクリプトから読む。site/sim/js/terrain.js と同じ計算の簡略版。"""
import gzip
import json
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
N, M = 128, 129


class Terrain:
    def __init__(self, route):
        d = os.path.join(ROOT, "site", "sim", "routes", route)
        idx = json.load(open(os.path.join(d, "land.json")))["height"]
        raw = np.frombuffer(gzip.open(os.path.join(d, "height.bin.gz")).read(), np.uint8)
        at, self.levels = 0, []
        for L in idx:
            tiles = {}
            for i, j, base in L["tiles"]:
                b = raw[at:at + 2 * M * M]
                at += 2 * M * M
                e = (b[:M * M].astype(np.int32) | (b[M * M:].astype(np.int32) << 8))
                e = np.where(e >= 32768, e - 65536, e).reshape(M, M)
                e[:, 0] = np.cumsum(e[:, 0])
                tiles[i, j] = (np.cumsum(e, axis=1) + base) / 20.0
            self.levels.append((L["size"], L["step"], tiles))

    def height(self, x, z):
        """世界座標（x 東、z 南）の点の標高 (m)。"""
        x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
        out = np.zeros(x.shape)
        for size, step, tiles in self.levels:           # 粗い段から順に、細かい段で上書きする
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
