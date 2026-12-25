"""印刷キット用の立体: 外板の曲面から一定の深さだけ内側の閉じた立体、柱、溝、足し引き。

外板 (surf.Shell) を 1/87 にして、断面の輪を x 方向につないだ閉じた立体にする。内側の面は、
外板の点群への最短距離がちょうど指定の厚みになる位置を求めるので、斜めの面でも肉厚がそろう。
足し引きは Blender のブーリアン（Manifold）で行う。
"""

import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from scipy.spatial import cKDTree

import kit_spec as Q
import spec as S
from lib import bl
from mesh import offset_loop, unit
from surf import Shell

K = Q.K
COLL = "Kit"
_n = [0]


def coll():
    return bl.collection(COLL)


def mesh(verts, faces, name="s"):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(map(int, f)) for f in faces])
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll().objects.link(ob)
    return ob


# ---- 足し引き -------------------------------------------------------------------
def dup(o):
    return bl.duplicate(o, o.name + "_c")


def _bool(a, bs, op):
    bs = [b for b in bs if b is not None]
    if op == "UNION":                               # 1 つずつ足す（同じ集まりの中の重なりも正しく溶かす）
        for b in bs:
            bl.boolean(a, [b], op)
    elif bs:
        for b in bs:
            bl.boolean(a, [b], op)
    return a


def cut(a, *bs):
    return _bool(a, bs, "DIFFERENCE")


def add(a, *bs):
    return _bool(a, bs, "UNION")


def common(a, *bs):
    return _bool(a, bs, "INTERSECT")


def mirrored(o, name=None):
    """左右を入れ替えた複製"""
    c = dup(o)
    bm = bmesh.new()
    bm.from_mesh(c.data)
    for v in bm.verts:
        v.co.y = -v.co.y
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(c.data)
    bm.free()
    if name:
        c.name = c.data.name = name
    return c


def both(o):
    """左右両側"""
    return add(o, mirrored(o))


# ---- 基本形状 -------------------------------------------------------------------
def box(x0, x1, y0, y1, z0, z1):
    x0, x1, y0, y1, z0, z1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), min(z0, z1), max(z0, z1)
    v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    return mesh(v, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])


def cyl(c, axis, r, t0, t1, r1=None, seg=40):
    """点 c を通る軸に沿って t0〜t1 の円柱（r1 があれば円すい台）"""
    c, w = np.asarray(c, float), unit(axis)
    a = unit(np.cross(w, [0.3, 0.2, 1.0] if abs(w[2]) < .9 else [1.0, 0, 0]))
    b = np.cross(w, a)
    th = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    e = np.cos(th)[:, None] * a + np.sin(th)[:, None] * b
    v = np.vstack([c + w * t0 + e * r, c + w * t1 + e * (r if r1 is None else r1)])
    f = [tuple(range(seg - 1, -1, -1)), tuple(range(seg, 2 * seg))]
    f += [(i, (i + 1) % seg, seg + (i + 1) % seg, seg + i) for i in range(seg)]
    return mesh(v, f)


def revolve(c, axis, prof, seg=64):
    """回転体。prof = [(半径, 軸方向)]。両端の半径は 0 か、ふたをする"""
    c, w = np.asarray(c, float), unit(axis)
    a = unit(np.cross(w, [0.3, 0.2, 1.0] if abs(w[2]) < .9 else [1.0, 0, 0]))
    b = np.cross(w, a)
    th = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    e = np.cos(th)[:, None] * a + np.sin(th)[:, None] * b
    v = np.vstack([c + w * t + e * r for r, t in prof])
    n = len(prof)
    f = [tuple(range(seg - 1, -1, -1)), tuple(range((n - 1) * seg, n * seg))]
    f += [(k * seg + i, k * seg + (i + 1) % seg, (k + 1) * seg + (i + 1) % seg, (k + 1) * seg + i) for k in range(n - 1) for i in range(seg)]
    return fix(mesh(v, f))


def fix(o):
    """面の向きを外向きにそろえる"""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bm.calc_volume(signed=True) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    return o


def prism(poly, plane, t0, t1):
    """多角形の柱。plane: 'XZ'（y 方向へ伸ばす）、'XY'（z 方向）、'YZ'（x 方向）、または (原点, U, V, A)"""
    p = np.asarray(poly, float)
    ax = {"XZ": ([1, 0, 0], [0, 0, 1], [0, 1, 0]), "XY": ([1, 0, 0], [0, 1, 0], [0, 0, 1]), "YZ": ([0, 1, 0], [0, 0, 1], [1, 0, 0])}
    O, U, V, A = (np.zeros(3), *ax[plane]) if isinstance(plane, str) else plane
    U, V, A = (np.asarray(q, float) for q in (U, V, A))
    b = O + p[:, :1] * U + p[:, 1:] * V
    n = len(p)
    v = np.vstack([b + A * t0, b + A * t1])
    f = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return fix(mesh(v, f))


def frame(P, a):
    """点群 P の中心を通り、方向 a に垂直な面の (原点, U, V, A) と、面の上の座標"""
    a = unit(a)
    u = unit(np.cross([0, 1.0, 0] if abs(a[1]) < .9 else [0, 0, 1.0], a))
    v = np.cross(a, u)
    o = P.mean(0)
    return (o, u, v, a), np.stack([(P - o) @ u, (P - o) @ v], 1)


def grow(poly, w):
    """多角形を w だけ外へ広げる（負 = 内へ縮める）"""
    return offset_loop(poly, -w)


def sweep(P, N, w, up, down, closed=False):
    """面の上の線 P（法線 N）に沿う角棒。幅 w、面より up 上から down 下まで"""
    P, N = np.asarray(P, float), unit(N)
    if closed:
        T = unit(np.roll(P, -1, 0) - np.roll(P, 1, 0))
    else:
        T = unit(np.gradient(P, axis=0))
    s = unit(np.cross(N, T)) * w / 2
    r = np.stack([P - s - N * down, P + s - N * down, P + s + N * up, P - s + N * up], 1)
    m = len(P)
    f = [] if closed else [(3, 2, 1, 0), tuple(4 * (m - 1) + i for i in range(4))]
    for i in range(m if closed else m - 1):
        j = (i + 1) % m
        f += [(4 * i + k, 4 * i + (k + 1) % 4, 4 * j + (k + 1) % 4, 4 * j + k) for k in range(4)]
    return fix(mesh(r.reshape(-1, 3), f))


# ---- 車体の曲面 -------------------------------------------------------------------
class Form:
    """1/87 の外板。d は先端からの距離 [mm]"""
    FLAT = Q.MM(11.0)                               # これより後ろは断面が同じ

    def __init__(self, nh=130):
        self.sh = Shell()
        sh, n = self.sh, nh
        keep = sh.d <= 11.0 + 1e-9
        G, N = sh.G[keep], sh.N[keep]
        ext = [(G[-1] - [k * .017, 0, 0], N[-1]) for k in range(1, 26)]
        P = np.concatenate([G.reshape(-1, 3)] + [e[0] for e in ext])
        self.nn = np.concatenate([N.reshape(-1, 3)] + [e[1] for e in ext])
        self.pp = self.to_mm(P)
        self.tree = cKDTree(self.pp)
        self.q = np.linspace(0, 1, n)
        self.cache = {}

    @staticmethod
    def to_mm(P):
        return (np.asarray(P, float) - [S.X_TIP, 0, 0]) * K

    # ---- 面の上の点 ----
    def pos(self, pt, off=0.0):
        """(d [m], q) → 模型の座標。off = 内側への深さ [mm]"""
        return self.to_mm(self.sh.pos(pt)) - self.sh.nor(pt) * off

    def nor(self, pt):
        return self.sh.nor(pt)

    def depth(self, P):
        """外板からの深さ [mm]（内側が正）"""
        P = np.array(P, float).reshape(-1, 3)
        P[:, 1] = np.abs(P[:, 1])
        P[:, 0] = np.maximum(P[:, 0], -(self.FLAT + 2.0))
        _, i = self.tree.query(P, workers=-1)
        return -np.einsum("ij,ij->i", P - self.pp[i], self.nn[i])

    def near(self, P):
        """(外板からの深さ, いちばん近い点の外向き法線)。y >= 0 の側だけ"""
        _, i = self.tree.query(P, workers=-1)
        return -np.einsum("ij,ij->i", P - self.pp[i], self.nn[i]), self.nn[i]

    # ---- 断面の輪 ----
    def rings(self, ds, off):
        """距離 ds の断面の輪 (len, 2n-2, 3)。off = 深さ（数か、点と d を受け取る関数）"""
        ds = np.asarray(ds, float)
        d = np.repeat(ds[:, None], len(self.q), 1)
        O = self.pos(np.stack([np.minimum(d, Q.END + 1) / K, np.broadcast_to(self.q, d.shape)], -1))
        O[..., 0] = -d
        O[:, 0, 1] = O[:, -1, 1] = 0.0
        if callable(off) or off != 0:
            cz = .5 * (O[:, :1, 2] + O[:, -1:, 2])
            v = O[..., 1:] - np.stack([0 * cz, cz], -1)
            R = np.linalg.norm(v, axis=-1)
            e = v / R[..., None]
            lo, hi = np.zeros(R.shape), R + 3.0
            for _ in range(22):
                m = .5 * (lo + hi)
                P = np.stack([O[..., 0], e[..., 0] * m, cz + e[..., 1] * m], -1)
                o = off(P) if callable(off) else off
                k = self.depth(P).reshape(R.shape) > o
                lo, hi = np.where(k, m, lo), np.where(k, hi, m)
            O = np.stack([O[..., 0], e[..., 0] * lo, cz + e[..., 1] * lo], -1)
            O[:, 0, 1] = O[:, -1, 1] = 0.0
        return np.concatenate([O, O[:, -2:0:-1] * [1, -1, 1]], 1)

    def loft(self, R, tip=None):
        """輪をつないで閉じる。tip があれば先頭を 1 点にまとめる"""
        m, n = R.shape[:2]
        V = [R.reshape(-1, 3)]
        F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(m - 1) for j in range(n)]
        nv = m * n
        for i, c in ((0, tip), (m - 1, None)):
            c = R[i].mean(0) if c is None else c
            V.append(np.asarray(c, float)[None])
            F += [(nv, i * n + (j + 1) % n, i * n + j) if i == 0 else (nv, i * n + j, i * n + (j + 1) % n) for j in range(n)]
            nv += 1
        return fix(mesh(np.vstack(V), F))

    def stations(self, d0, d1, step, extra=()):
        a = [d0, d1] + [e for e in extra if d0 < e < d1]
        e = min(d1, self.FLAT)
        if d0 < e:
            a += list(np.linspace(d0, e, max(2, int((e - d0) / step) + 1)))
        a = np.unique(np.round(a, 4))
        return a[np.r_[True, np.diff(a) > .02]]

    def outer(self, d1=None):
        """外板そのものの立体"""
        near = np.linspace(.12, 1, 40) ** 2 * 14.0
        ds = np.concatenate([near, self.stations(14.4, d1 or Q.END, .62)])
        tip = self.pos(np.array([[0.0, 0.0]]))[0] * [1, 0, 1]
        return self.loft(self.rings(ds, 0.0), tip)

    def inner(self, off, d0=9.0, d1=None, step=1.2, extra=()):
        """外板から off だけ内側の立体（d0 より前は平らに切る）"""
        key = (off, d0, d1, step, tuple(extra))
        if key not in self.cache:
            self.cache[key] = self.rings(self.stations(d0, d1 or Q.END + 20, step, extra), off)
        return self.loft(self.cache[key])

    # ---- 側面・上面の線 ----
    def side(self, dz):
        """側面の点 (d, z) [実車 m] → (位置, 法線)"""
        pt = self.sh.side(np.asarray(dz, float))
        return self.pos(pt), self.nor(pt)

    def top(self, dy):
        pt = self.sh.top(np.asarray(dy, float))
        return self.pos(pt), self.nor(pt)


# ---- 検査 -----------------------------------------------------------------------
def stats(o):
    """(体積 cm3, 開いた辺・重なった辺の数, 部品のかたまりの数, 三角形の数)"""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bad = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    vol = bm.calc_volume(signed=True) / 1000
    seen, parts = set(), 0
    bm.verts.ensure_lookup_table()
    for v in bm.verts:
        if v.index in seen:
            continue
        parts += 1
        st = [v]
        seen.add(v.index)
        while st:
            a = st.pop()
            for e in a.link_edges:
                b = e.other_vert(a)
                if b.index not in seen:
                    seen.add(b.index)
                    st.append(b)
    tri = sum(len(f.verts) - 2 for f in bm.faces)
    bm.free()
    return vol, bad, parts, tri


def _cancel(bm):
    """同じ 3 点を持つ面が 2 枚重なっているところ（厚みのないひだ）を消す"""
    seen = {}
    for f in bm.faces:
        seen.setdefault(frozenset(v.index for v in f.verts), []).append(f)
    dead = [f for g in seen.values() if len(g) > 1 for f in (g if len(g) % 2 == 0 else g[1:])]
    if dead:
        bmesh.ops.delete(bm, geom=dead, context="FACES")


def tidy(o, name=None):
    """印刷用に整える: 三角形にし、ごく短い辺・つぶれた面・厚みのないひだを消す。

    消したせいで閉じた立体でなくなるときは、許す長さを小さくしてやり直す。
    """
    for dist in (2e-3, 1e-3, 3e-4, 1e-4, 1e-5, 0.0):
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        if dist:
            bmesh.ops.dissolve_degenerate(bm, dist=dist, edges=bm.edges)
            bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
        bm.verts.index_update()
        _cancel(bm)
        ok = all(len(e.link_faces) == 2 for e in bm.edges)
        if ok or dist == 0.0:
            bm.to_mesh(o.data)
            bm.free()
            break
        bm.free()
    if name:
        o.name = o.data.name = name
    return o


def bvh(o):
    me = o.data
    me.calc_loop_triangles()
    v = [Vector(q.co) for q in me.vertices]
    return BVHTree.FromPolygons(v, [tuple(t.vertices) for t in me.loop_triangles], epsilon=0.0)


def tri_arrays(o):
    me = o.data
    me.calc_loop_triangles()
    v = np.empty(3 * len(me.vertices), np.float32)
    me.vertices.foreach_get("co", v)
    t = np.empty(3 * len(me.loop_triangles), np.int32)
    me.loop_triangles.foreach_get("vertices", t)
    return v.reshape(-1, 3).astype(float), t.reshape(-1, 3)
