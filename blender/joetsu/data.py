"""線路の中心線（data/tracks.json。tools/joetsu/route.py が作る）と地面の高さ。

世界座標（シミュレーター）は x 東・y 上・z 南。Blender では (x, -z, y) に置く。ここの平面座標 (X, Y) はすべて Blender の向き。
"""
import json
import os

import numpy as np
from scipy.spatial import cKDTree

from lib.terrain import Terrain

HERE = os.path.dirname(os.path.abspath(__file__))
T = json.load(open(os.path.join(HERE, "data", "tracks.json")))
BASE = T["base"]                                           # 本線の始まりの距離
_terrain = None


def ground(X, Y):
    """地面の標高 (m)。"""
    global _terrain
    _terrain = _terrain or Terrain("joetsu")
    return _terrain.height(X, -np.asarray(Y, float))


class Line:
    """軌道の中心線。l: 線路に沿った距離。本線 D・U は、越後湯沢駅の中心を 0 とする距離 s を使う。"""

    def __init__(self, name):
        a = np.array(T["lines"][name], float)
        self.name = name
        self.l = a[:, 0] + BASE.get(name, 0)
        self.X, self.Y, self.z, self.th = a[:, 1], -a[:, 2], a[:, 3], -np.unwrap(a[:, 4])

    def at(self, l):
        """(X, Y, レール面の標高, 進む向き（反時計回り）)"""
        return [np.interp(l, self.l, q) for q in (self.X, self.Y, self.z, self.th)]

    def pts(self, l0, l1, step=5.0):
        l = np.linspace(l0, l1, max(2, int(np.ceil((l1 - l0) / step)) + 1))
        X, Y, z, th = self.at(l)
        return l, np.stack([X, Y], 1), z, th

    def offset(self, l, o):
        """中心線から右へ o の点 (X, Y)。"""
        X, Y, _, th = self.at(l)
        return np.stack([X + np.sin(th) * o, Y - np.cos(th) * o], -1)

    def project(self, P):
        """点 (n, 2) → (l, 右への距離)。"""
        if not hasattr(self, "_t"):
            self._l = np.arange(self.l[0], self.l[-1] + .5, 1.0)
            X, Y, _, th = self.at(self._l)
            self._p, self._h = np.stack([X, Y], 1), th
            self._t = cKDTree(self._p)
        P = np.atleast_2d(P)
        _, i = self._t.query(P)
        d, th = P - self._p[i], self._h[i]
        return self._l[i] + d[:, 0] * np.cos(th) + d[:, 1] * np.sin(th), d[:, 0] * np.sin(th) - d[:, 1] * np.cos(th)


LINES = {k: Line(k) for k in T["lines"]}


class Frame:
    """駅などの局所座標: 原点は本線の距離 s の点、x = 進む向き、y = 左、z = レール面からの高さ。"""

    def __init__(self, line, l, z=None):
        X, Y, zr, th = LINES[line].at(l)
        self.o, self.th, self.z = np.array([X, Y]), float(th), float(zr if z is None else z)
        self.c, self.s = np.cos(self.th), np.sin(self.th)

    def world(self, x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        return self.o[0] + x * self.c - y * self.s, self.o[1] + x * self.s + y * self.c

    def local(self, P):
        d = np.atleast_2d(P) - self.o
        return np.stack([d[:, 0] * self.c + d[:, 1] * self.s, -d[:, 0] * self.s + d[:, 1] * self.c], 1)

    def ground(self, x, y):
        """局所座標の点の地面の高さ（レール面から）。"""
        return ground(*self.world(x, y)) - self.z

    def item(self):
        """シミュレーターに置く位置と向き（site/sim/routes/joetsu/scenery.json）。"""
        return dict(x=round(float(self.o[0]), 3), y=round(self.z, 3), z=round(float(-self.o[1]), 3), yaw=round(self.th, 6))
