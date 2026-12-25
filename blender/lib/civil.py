"""駅・高架橋・建物などの大きな建造物を、numpy で組み立てる道具。

`Model` … 箱・梁・管・押し出した多角形などを材質の名前ごとに集め、材質 1 つにつき 1 メッシュのオブジェクトにする。
           UV は実寸で、面の向きから自動で付ける（垂直な面は 横 = 水平方向、縦 = 高さ）。
座標は Blender と同じ（z が上）。単位はメートル。
"""
import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

from lib.soup import Soup, unit

BOX = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1], [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]]) * .5
FACE = {"b": (0, 3, 2, 1), "t": (4, 5, 6, 7), "y0": (0, 1, 5, 4), "x1": (1, 2, 6, 5), "y1": (2, 3, 7, 6), "x0": (3, 0, 4, 7)}


def rot2(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s], [s, c]])


class Model:
    def __init__(self, tile=None):
        """tile: 材質名 → テクスチャ 1 枚の実寸 (m)。省略した材質は 1 m。"""
        self.tri = {}                                     # 材質 → [位置 (n, 3, 3)], [UV or None], [法線 or None]
        self.tile = tile or {}

    # ---- 三角形 ----

    def add(self, mat, pos, uv=None, nor=None):
        pos = np.asarray(pos, float).reshape(-1, 3, 3)
        if len(pos):
            self.tri.setdefault(mat, []).append((pos, None if uv is None else np.asarray(uv, float).reshape(-1, 3, 2), None if nor is None else np.asarray(nor, float).reshape(-1, 3, 3)))
        return self

    def quads(self, mat, q, uv=None):
        """四角形 (n, 4, 3)。外から見て反時計回り。"""
        q = np.asarray(q, float).reshape(-1, 4, 3)
        t = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
        if uv is not None:
            uv = np.broadcast_to(np.asarray(uv, float), (len(q), 4, 2))
            uv = np.concatenate([uv[:, [0, 1, 2]], uv[:, [0, 2, 3]]])
        return self.add(mat, t, uv)

    # ---- 立体 ----

    def box(self, mat, a, b, skip=""):
        """軸に平行な箱。a, b は向かい合う角（配列なら箱をいくつも）。skip: 省く面（b t x0 x1 y0 y1 を空白区切り）"""
        a, b = np.atleast_2d(np.asarray(a, float)), np.atleast_2d(np.asarray(b, float))
        a, b = np.broadcast_arrays(a, b)
        lo, hi = np.minimum(a, b), np.maximum(a, b)
        v = (lo + hi)[:, None] / 2 + BOX[None] * (hi - lo)[:, None]
        for k, f in FACE.items():
            if k not in skip.split():
                self.quads(mat, v[:, list(f)])
        return self

    def obox(self, mat, c, size, yaw=0.0, skip=""):
        """向きのある箱。c: 中心 (n, 3)、size: (長さ, 幅, 高さ)、yaw: 長さの向き（x 軸から反時計回り）"""
        c = np.atleast_2d(np.asarray(c, float))
        size, yaw = np.broadcast_to(np.asarray(size, float), c.shape), np.broadcast_to(yaw, len(c))
        p = BOX[None] * size[:, None]
        co, si = np.cos(yaw)[:, None], np.sin(yaw)[:, None]
        v = np.stack([p[..., 0] * co - p[..., 1] * si, p[..., 0] * si + p[..., 1] * co, p[..., 2]], -1) + c[:, None]
        for k, f in FACE.items():
            if k not in skip.split():
                self.quads(mat, v[:, list(f)])
        return self

    def beam(self, mat, p, q, w, h, up=(0, 0, 1), caps=True):
        """p から q への角材。w: 幅、h: せい（up の向き）。p, q は (n, 3) でもよい"""
        p, q = np.atleast_2d(np.asarray(p, float)), np.atleast_2d(np.asarray(q, float))
        p, q = np.broadcast_arrays(p, q)
        d = unit(q - p)
        u = np.broadcast_to(np.asarray(up, float), d.shape)
        u = np.where((np.abs(np.einsum("ij,ij->i", u, d)) > .999)[:, None], [[1., 0, 0]], u)
        s = unit(np.cross(d, u))
        u = np.cross(s, d)
        s, u = s * np.reshape(w, (-1, 1)) / 2, u * np.reshape(h, (-1, 1)) / 2
        r = [p - s - u, p + s - u, p + s + u, p - s + u]
        t = [v + q - p for v in r]
        for i in range(4):
            j = (i + 1) % 4
            self.quads(mat, np.stack([r[j], r[i], t[i], t[j]], 1))
        if caps:
            self.quads(mat, np.stack(r, 1)).quads(mat, np.stack(t[::-1], 1))
        return self

    def tube(self, mat, p, q, r, n=6, r2=None, caps=False):
        """p から q への丸棒（なめらかな法線）。"""
        p, q = np.atleast_2d(np.asarray(p, float)), np.atleast_2d(np.asarray(q, float))
        p, q = np.broadcast_arrays(p, q)
        d = unit(q - p)
        u = np.where((np.abs(d[:, 2:]) > .9), [[1., 0, 0]], [[0, 0, 1.]])
        a = unit(np.cross(d, u))
        b = np.cross(d, a)
        t = np.arange(n + 1) * 2 * np.pi / n
        ring = a[:, None] * np.cos(t)[None, :, None] + b[:, None] * np.sin(t)[None, :, None]
        r2 = r if r2 is None else r2
        A, B = p[:, None] + ring * np.reshape(r, (-1, 1, 1)), q[:, None] + ring * np.reshape(r2, (-1, 1, 1))
        L = np.linalg.norm(q - p, axis=1)
        for i in range(n):
            qd = np.stack([A[:, i], A[:, i + 1], B[:, i + 1], B[:, i]], 1)
            nr = np.stack([ring[:, i], ring[:, i + 1], ring[:, i + 1], ring[:, i]], 1)
            rr = np.broadcast_to(np.reshape(r, (-1,)), len(p))
            uv = np.stack([np.stack([rr * t[i], 0 * L], -1), np.stack([rr * t[i + 1], 0 * L], -1), np.stack([rr * t[i + 1], L], -1), np.stack([rr * t[i], L], -1)], 1)
            for k in ([0, 1, 2], [0, 2, 3]):
                self.add(mat, qd[:, k], uv[:, k], nr[:, k])
            if caps:
                self.add(mat, np.stack([p, A[:, i + 1], A[:, i]], 1)).add(mat, np.stack([q, B[:, i], B[:, i + 1]], 1))
        return self

    def poly(self, mat, loops, z=0.0, up=True, uv=None):
        """平らな多角形。loops: [外周, 穴...]（各 (n, 2)）。z は数か、(n, 2) → 高さ の関数"""
        loops = [np.asarray(l, float) for l in loops]
        t = np.array(tessellate_polygon([[Vector((x, y, 0)) for x, y in l] for l in loops]))
        if not len(t):
            return self
        p = np.concatenate(loops)
        p = np.c_[p, z(p) if callable(z) else np.full(len(p), float(z))]
        tri = p[t]
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])[:, 2]
        flip = (n < 0) == up
        tri[flip] = tri[flip][:, ::-1]
        return self.add(mat, tri[np.abs(n) > 1e-9])

    def solid(self, shape, z0, z1, top=None, side=None, bottom=None, skip=None):
        """shapely の図形を縦に押し出す。z0, z1: 数か関数。top / side / bottom: 材質（None なら作らない）。
        skip(a, b): 側面を作らない辺（True の配列）"""
        for g in polygons(shape):
            loops = [np.array(g.exterior.coords)[:-1]] + [np.array(r.coords)[:-1] for r in g.interiors]
            if top:
                self.poly(top, loops, z1, True)
            if bottom:
                self.poly(bottom, loops, z0, False)
            if not side:
                continue
            for i, l in enumerate(loops):
                ccw = np.sum(l[:, 0] * np.roll(l[:, 1], -1) - np.roll(l[:, 0], -1) * l[:, 1]) > 0
                if ccw != (i == 0):
                    l = l[::-1]
                a, b = l, np.roll(l, -1, 0)
                k = np.linalg.norm(b - a, axis=1) > 1e-6
                if skip is not None:
                    k &= ~skip(a, b)
                a, b = a[k], b[k]
                f = lambda z, p: z(p) if callable(z) else np.full(len(p), float(z))
                self.quads(side, np.stack([np.c_[a, f(z0, a)], np.c_[b, f(z0, b)], np.c_[b, f(z1, b)], np.c_[a, f(z1, a)]], 1))
        return self

    def prism(self, mat, pts, plane, d0, d1, caps=True, sides=None):
        """2 次元の輪郭 pts を押し出す。plane "yz" なら x 方向、"xz" なら y 方向、"xy" なら z 方向。sides: 辺ごとの材質（None の辺は作らない）"""
        pts = np.asarray(pts, float)
        ax = {"yz": (1, 2, 0), "xz": (0, 2, 1), "xy": (0, 1, 2)}[plane]
        hand = {"yz": 1, "xz": -1, "xy": 1}[plane]
        area = np.sum(pts[:, 0] * np.roll(pts[:, 1], -1) - np.roll(pts[:, 0], -1) * pts[:, 1])
        order = np.arange(len(pts))
        if (area > 0) != (hand > 0):
            pts, order = pts[::-1], order[::-1]
        n = len(pts)

        def P(d):
            o = np.zeros((n, 3))
            o[:, ax[0]], o[:, ax[1]], o[:, ax[2]] = pts[:, 0], pts[:, 1], d
            return o
        a, b = P(min(d0, d1)), P(max(d0, d1))
        for i in range(n):
            j = (i + 1) % n
            # 辺の番号は、もとの並びで「i 番目の点から始まる辺」
            e = order[i] if order[0] < order[-1] or n < 2 else order[j]
            m = mat if sides is None else sides[e]
            if m:
                self.quads(m, [a[i], a[j], b[j], b[i]])
        if caps:
            t = np.array(tessellate_polygon([[Vector((*p, 0)) for p in pts]]))
            for q, s in ((a, -1), (b, 1)):
                tri = q[t]
                nn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])[:, ax[2]]
                f = nn * s < 0
                tri[f] = tri[f][:, ::-1]
                self.add(caps if isinstance(caps, str) else mat, tri)
        return self

    def sweep(self, mat, prof, path, right, up=(0, 0, 1), closed=False, mats=None):
        """断面 prof [(右への距離, 高さ)] を、中心線 path (n, 3)・右向きの単位ベクトル right (n, 3) に沿って掃く。進む向きを見て時計回りに並べると表が外。"""
        prof, path, right = np.asarray(prof, float), np.asarray(path, float), np.asarray(right, float)
        up = np.broadcast_to(np.asarray(up, float), path.shape)
        P = path[:, None] + right[:, None] * prof[None, :, :1] + up[:, None] * prof[None, :, 1:]
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
        m = len(prof) if closed else len(prof) - 1
        v = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([prof, prof[:1]]), axis=0), axis=1))]
        for i in range(m):
            j = (i + 1) % len(prof)
            k = mat if mats is None else mats[i]
            if not k:
                continue
            q = np.stack([P[:-1, i], P[1:, i], P[1:, j], P[:-1, j]], 1)[:, ::-1]
            o = np.full(len(s) - 1, 1.0)
            uv = np.stack([np.stack([s[:-1], o * v[i]], -1), np.stack([s[1:], o * v[i]], -1), np.stack([s[1:], o * v[i + 1]], -1), np.stack([s[:-1], o * v[i + 1]], -1)], 1)[:, ::-1]
            self.quads(k, q, uv)
        return self

    def sign(self, mat, c, w, h, right, uv=(0, 0, 1, 1), up=(0, 0, 1)):
        """絵を貼る板。c: 中心、right: 見る人から見て右の向き。uv: 画像の中の範囲 (u0, v0, u1, v1)（v は下が 0）。UV は実寸にしない"""
        c, r, u = np.asarray(c, float), unit(np.asarray(right, float)) * w / 2, np.asarray(up, float) * h / 2
        u0, v0, u1, v1 = uv
        t = self.tile.get(mat, 1.0)
        return self.quads(mat, [c - r - u, c + r - u, c + r + u, c - r + u], np.array([[(u0, v0), (u1, v0), (u1, v1), (u0, v1)]]) * t)

    # ---- まとめ ----

    def merge(self, o, move=(0, 0, 0), yaw=0.0):
        R = np.eye(3)
        R[:2, :2] = rot2(yaw)
        for m, l in o.tri.items():
            for p, uv, n in l:
                self.add(m, p @ R.T + np.asarray(move, float), uv, None if n is None else n @ R.T)
        return self

    def count(self):
        return sum(len(p) for l in self.tri.values() for p, _, _ in l)

    def finish(self, name, coll, mats):
        """材質ごとのメッシュを作り、空オブジェクト name の子にする。"""
        root = bpy.data.objects.new(name, None)
        coll.objects.link(root)
        for m in sorted(self.tri):
            P = np.concatenate([p for p, _, _ in self.tri[m]])
            fn = unit(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]))
            t = np.cross([0, 0, 1.], fn)
            flat = np.linalg.norm(t, axis=1) < .35          # ほぼ水平な面は x, y をそのまま使う
            t = np.where(flat[:, None], [[1., 0, 0]], unit(t))
            w = np.where(flat[:, None], [[0, 1., 0]], np.cross(fn, t))
            auto = np.stack([np.einsum("nij,nj->ni", P, t), np.einsum("nij,nj->ni", P, w)], -1)
            i, U, N = 0, auto, np.repeat(fn[:, None], 3, 1)
            for p, uv, n in self.tri[m]:
                if uv is not None:
                    U[i:i + len(p)] = uv
                if n is not None:
                    N[i:i + len(p)] = n
                i += len(p)
            s = Soup()
            s.add(P, N, U / self.tile.get(m, 1.0), m)
            if s.count():
                s.to_object(f"{name}_{m}", coll, mats).parent = root
        return root


def polygons(g):
    if g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g] if g.area > 1e-4 else []
    return [q for p in getattr(g, "geoms", []) for q in polygons(p)]
