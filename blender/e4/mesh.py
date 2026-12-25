"""Mesh building in numpy: triangles cut exactly along paint borders and
openings, analytic normals, one Blender mesh per object.

`Soup` collects triangles with corner normals, UVs and materials and writes
them as one object.  `Patch` triangulates a parametric surface with a
constrained Delaunay triangulation, so that every border drawn on it (paint,
door, window, panel gap) is a chain of mesh edges - nothing is a texture and
no booleans are needed.

Taken over from blender/e7/mesh.py of the E7 model (PR #13 of this repository).
"""
import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt, tessellate_polygon


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


class Soup:
    """Triangles: positions, corner normals, UVs, material names."""

    def __init__(self):
        self.P, self.N, self.T, self.M = [], [], [], []

    def add(self, pos, nor, uv, mat):
        """pos, nor (n, 3, 3), uv (n, 3, 2), mat: name or array of names."""
        pos = np.asarray(pos, float).reshape(-1, 3, 3)
        if not len(pos):
            return self
        fn = np.cross(pos[:, 1] - pos[:, 0], pos[:, 2] - pos[:, 0])
        ok = np.linalg.norm(fn, axis=1) > 1e-10
        nor = np.broadcast_to(np.asarray(nor, float), pos.shape)
        flip = np.einsum("ij,ij->i", fn, nor.mean(1)) < 0
        idx = np.where(flip[:, None], [0, 2, 1], [0, 1, 2])
        r = np.arange(len(pos))[:, None]
        uv = np.zeros((len(pos), 3, 2)) if uv is None else np.asarray(uv, float)
        m = np.full(len(pos), mat, dtype=object) if isinstance(mat, str) else np.asarray(mat, dtype=object)
        self.P.append(pos[r, idx][ok])
        self.N.append(unit(nor[r, idx][ok]))
        self.T.append(uv[r, idx][ok])
        self.M.append(m[ok])
        return self

    def quads(self, A, B, nor, uv=None, mat="gap", closed=False):
        """Strip between two point rows A, B (n, 3); nor per point (n, 3) or
        None for the geometric normal (smooth along the strip)."""
        A, B = np.asarray(A, float), np.asarray(B, float)
        if closed:
            A, B = np.vstack([A, A[:1]]), np.vstack([B, B[:1]])
            if nor is not None and np.ndim(nor) == 2:
                nor = np.vstack([nor, nor[:1]])
            if uv is not None:
                uv = np.vstack([uv, uv[:1]])
        if nor is None:
            tan = np.gradient(A, axis=0)
            if closed:
                tan[0] = tan[-1] = (A[1] - A[-2])
            nor = unit(np.cross(tan, B - A))
        nor = np.broadcast_to(nor, A.shape)
        uv = np.zeros((len(A), 2)) if uv is None else uv
        i, j = np.arange(len(A) - 1), np.arange(1, len(A))
        self.add(np.stack([A[i], A[j], B[j]], 1), np.stack([nor[i], nor[j], nor[j]], 1), np.stack([uv[i], uv[j], uv[j]], 1), mat)
        self.add(np.stack([A[i], B[j], B[i]], 1), np.stack([nor[i], nor[j], nor[i]], 1), np.stack([uv[i], uv[j], uv[i]], 1), mat)
        return self

    def polygon(self, pts, nor, uv=None, mat="gap"):
        """Planar (or nearly planar) polygon."""
        pts = np.asarray(pts, float)
        tri = tessellate_polygon([[Vector(p) for p in pts]])
        t = np.array(tri)
        self.add(pts[t], np.asarray(nor, float), None if uv is None else uv[t], mat)
        return self

    def merge(self, o):
        self.P += o.P
        self.N += o.N
        self.T += o.T
        self.M += o.M
        return self

    def mirrored(self):
        """Copy mirrored to the other side of the car (y -> -y)."""
        o = Soup()
        f = np.array([1.0, -1.0, 1.0])
        for p, n, t, m in zip(self.P, self.N, self.T, self.M):
            o.P.append((p * f)[:, ::-1])
            o.N.append((n * f)[:, ::-1])
            o.T.append(t[:, ::-1].copy())
            o.M.append(m)
        return o

    def pick(self, ok):
        """材質名が ok(名前) を満たす三角形だけの写し"""
        s = Soup()
        for p, n, t, m in zip(self.P, self.N, self.T, self.M):
            k = np.array([ok(a) for a in m], bool)
            if k.any():
                s.P.append(p[k]), s.N.append(n[k]), s.T.append(t[k]), s.M.append(m[k])
        return s

    def moved(self, v):
        """Copy shifted by v."""
        o = Soup()
        o.P, o.N, o.T, o.M = [p + np.asarray(v, float) for p in self.P], list(self.N), list(self.T), list(self.M)
        return o

    def cut_x(self, x):
        """Split by triangle centroid: (part with x > x0, the rest)."""
        a, b = Soup(), Soup()
        for p, n, t, m in zip(self.P, self.N, self.T, self.M):
            k = p[..., 0].mean(1) > x
            for o, q in ((a, k), (b, ~k)):
                if q.any():
                    o.P.append(p[q]); o.N.append(n[q]); o.T.append(t[q]); o.M.append(m[q])
        return a, b

    def count(self):
        return sum(len(p) for p in self.P)

    def to_object(self, name, coll, mats, only=None):
        """One mesh object.  mats: role -> material."""
        P, N, T = (np.concatenate(a) for a in (self.P, self.N, self.T))
        M = np.concatenate(self.M)
        if only is not None:
            k = np.isin(M, list(only))
            P, N, T, M = P[k], N[k], T[k], M[k]
        roles = sorted(set(M))
        flat = np.round(P.reshape(-1, 3), 6)
        verts, inv = np.unique(flat, axis=0, return_inverse=True)
        inv = inv.reshape(-1, 3)
        ok = (inv[:, 0] != inv[:, 1]) & (inv[:, 1] != inv[:, 2]) & (inv[:, 0] != inv[:, 2])
        inv, N, T, M = inv[ok], N[ok], T[ok], M[ok]
        n = len(inv)
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(verts))
        me.vertices.foreach_set("co", verts.astype(np.float32).ravel())
        me.loops.add(3 * n)
        me.loops.foreach_set("vertex_index", inv.astype(np.int32).ravel())
        me.polygons.add(n)
        me.polygons.foreach_set("loop_start", np.arange(0, 3 * n, 3, dtype=np.int32))
        ix = {r: i for i, r in enumerate(roles)}
        for r in roles:
            me.materials.append(mats[r])
        me.polygons.foreach_set("material_index", np.array([ix[m] for m in M], dtype=np.int32))
        me.polygons.foreach_set("use_smooth", np.ones(n, dtype=bool))
        me.uv_layers.new(name="UVMap")
        me.uv_layers[0].uv.foreach_set("vector", T.astype(np.float32).ravel())
        me.update(calc_edges=True)
        me.normals_split_custom_set(N.reshape(-1, 3).astype(np.float32))
        me.update()
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        return ob


def inside(poly, q):
    """Points q (n, 2) inside the closed polygon poly (m, 2)."""
    poly = np.asarray(poly, float)
    lo, hi = poly.min(0), poly.max(0)
    out = np.zeros(len(q), bool)
    k = np.where(((q >= lo) & (q <= hi)).all(1))[0]
    if not len(k):
        return out
    x, y = q[k, 0], q[k, 1]
    a, b = poly, np.roll(poly, -1, 0)
    c = np.zeros(len(k), bool)
    for (x0, y0), (x1, y1) in zip(a, b):
        if y0 == y1:
            continue
        c ^= ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
    out[k] = c
    return out


def resample(pts, step, closed=False, keep=20.0):
    """Points along a polyline at most `step` apart; corners stay."""
    pts = np.asarray(pts, float)
    if closed:
        pts = np.vstack([pts, pts[:1]])
    out = [pts[0]]
    for a, b in zip(pts[:-1], pts[1:]):
        n = max(1, int(np.ceil(np.linalg.norm(b - a) / step - 1e-6)))
        out += [a + (b - a) * i / n for i in range(1, n + 1)]
    out = np.array(out)
    return out[:-1] if closed else out


def round_corners(pts, r, n=6):
    """Closed polygon with circular-ish corners (quadratic arcs); r scalar or
    one radius per corner."""
    pts = np.asarray(pts, float)
    r = np.broadcast_to(r, len(pts))
    out = []
    for i, p in enumerate(pts):
        a, b = pts[i - 1] - p, pts[(i + 1) % len(pts)] - p
        la, lb = np.linalg.norm(a), np.linalg.norm(b)
        half = 0.5 * np.arccos(np.clip(a @ b / la / lb, -1, 1))
        d = min(r[i] / max(np.tan(half), 1e-3), 0.48 * la, 0.48 * lb)
        A, B = p + a / la * d, p + b / lb * d
        R = d * np.tan(half)
        c = p + unit(a / la + b / lb) * (R / np.sin(half))
        a0 = np.arctan2(*(A - c)[::-1])
        da = np.arctan2(*(B - c)[::-1]) - a0
        da = (da + np.pi) % (2 * np.pi) - np.pi
        s = a0 + da * np.linspace(0, 1, n + 1)
        out += [c + R * np.array([np.cos(q), np.sin(q)]) for q in s]
    return np.array(out)


def rrect(x0, x1, z0, z1, r, n=6):
    return round_corners([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], r, n)


def offset_loop(pts, d):
    """Closed polygon moved inwards by d (same number of points)."""
    p = np.asarray(pts, float)
    e = unit(np.roll(p, -1, 0) - p)
    keep = np.linalg.norm(np.roll(p, -1, 0) - p, axis=1) > 1e-9
    area = 0.5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1])
    s = 1.0 if area > 0 else -1.0
    e = np.where(keep[:, None], e, np.roll(e, 1, 0))
    n1 = np.stack([-e[:, 1], e[:, 0]], 1) * s
    n0 = np.roll(n1, 1, 0)
    m = unit(n0 + n1)
    c = np.maximum(np.einsum("ij,ij->i", m, n1), 0.35)
    return p + m * (d / c)[:, None]


class Patch:
    """Constrained triangulation of the rectangle [u0, u1] x [v0, v1]."""

    def __init__(self, us, vs, gap=0.012):
        self.us, self.vs, self.gap = np.asarray(us, float), np.asarray(vs, float), gap
        self.lines = []

    def line(self, uv, closed=False):
        self.lines.append((np.asarray(uv, float), closed))
        return self

    def triangulate(self, pos=None, tol=.003):
        """(points, triangles). With pos (surface point of uv), edges that stray more than tol from the
        surface are split at their middle until none is left (at most 9 rounds)."""
        self.extra = np.zeros((0, 2))
        uv, tri = self._cdt()
        for _ in range(9 if pos else 0):
            e = np.unique(np.sort(np.vstack([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), 1), axis=0)
            P, m = pos(uv), .5 * (uv[e[:, 0]] + uv[e[:, 1]])
            k = np.linalg.norm(pos(m) - .5 * (P[e[:, 0]] + P[e[:, 1]]), axis=1) > tol
            if not k.any():
                break
            self.extra = np.vstack([self.extra, m[k]])
            uv, tri = self._cdt()
        return uv, tri

    def _cdt(self):
        us, vs, gap = self.us, self.vs, self.gap
        V, E = [], []

        def chain(q, closed):
            i0 = len(V)
            V.extend(map(tuple, q))
            n = len(q)
            E.extend((i0 + i, i0 + i + 1) for i in range(n - 1))
            if closed:
                E.append((i0 + n - 1, i0))
        seg_a, seg_b = [], []
        for q, closed in self.lines:
            chain(q, closed)
            seg_a.append(q if closed else q[:-1])
            seg_b.append(np.roll(q, -1, 0) if closed else q[1:])
        gu, gv = np.meshgrid(us, vs, indexing="ij")
        g = np.stack([gu.ravel(), gv.ravel()], 1)
        edge = ((np.abs(g[:, 0] - us[0]) < 1e-9) | (np.abs(g[:, 0] - us[-1]) < 1e-9) |
                (np.abs(g[:, 1] - vs[0]) < 1e-9) | (np.abs(g[:, 1] - vs[-1]) < 1e-9))
        if seg_a:                                        # drop grid points next to a border
            A, B = np.concatenate(seg_a), np.concatenate(seg_b)
            near = np.zeros(len(g), bool)
            order = np.argsort(g[:, 0])
            gs = g[order, 0]
            for a, b in zip(A, B):
                lo, hi = min(a[0], b[0]) - gap, max(a[0], b[0]) + gap
                k = order[np.searchsorted(gs, lo):np.searchsorted(gs, hi)]
                if not len(k):
                    continue
                d = b - a
                s = np.clip(((g[k] - a) @ d) / max(d @ d, 1e-18), 0, 1)
                near[k[np.linalg.norm(g[k] - a - s[:, None] * d, axis=1) < gap]] = True
            g = g[edge | ~near]
        V.extend(map(tuple, g))
        V.extend(map(tuple, self.extra))
        r = delaunay_2d_cdt([Vector(v) for v in V], E, [], 0, 1e-6, False)
        uv = np.array([tuple(v) for v in r[0]])
        tri = np.array([f for f in r[2]])
        return uv, tri
