"""Geometry helpers for the Mk 45 build: millimetre points, explicit polygon
meshes, plates laid on a facet, monotone interpolation and lofting."""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from lib import bl

MM = 0.001


def V(p):
    """Millimetre tuple -> Blender Vector in metres."""
    return Vector((p[0] * MM, p[1] * MM, p[2] * MM))


def flip_y(p):
    return (p[0], -p[1], p[2])


# ---------------------------------------------------------------------------
# meshes
# ---------------------------------------------------------------------------

def poly_mesh(name, coll, verts, faces, mat=None, smooth=None, recalc=True):
    """Mesh from a vertex list (Vectors, metres) and faces (index tuples)."""
    bm = bmesh.new()
    bv = [bm.verts.new(v) for v in verts]
    for f in faces:
        bm.faces.new([bv[i] for i in f])
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = bl.from_bm(name, bm, coll, mat)
    if smooth is None:
        ob.data.shade_flat()
    else:
        bl.shade(ob, smooth)
    return ob


def loft_mesh(name, coll, rings, mat=None, cap0=True, cap1=True, smooth=30.0):
    """Closed loft through rings (lists of Vectors, equal length, closed loops)."""
    bm = bmesh.new()
    grid = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(rings[0])
    for a, b in zip(grid[:-1], grid[1:]):
        for j in range(n):
            k = (j + 1) % n
            bm.faces.new((a[j], a[k], b[k], b[j]))
    if cap0:
        bm.faces.new(list(reversed(grid[0])))
    if cap1:
        bm.faces.new(grid[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bl.from_bm(name, bm, coll, mat, smooth)


def revolve_x(name, coll, prof, mat=None, seg=48, smooth=40.0, center=(0, 0, 0)):
    """Solid of revolution around the X axis. prof: [(x, r)] open profile
    from the axis back to the axis (r = 0 at both ends) or closed loop."""
    pts = [(max(r, 0.0), x) for x, r in prof]
    return bl.revolve(name, coll, pts, center, axis="X", seg=seg, mat=mat, smooth=smooth)


class Frame:
    """Orthonormal frame on a facet: u along the facet (horizontal), v up the
    facet, n outward."""

    def __init__(self, origin, u, n):
        self.o = Vector(origin)
        self.n = Vector(n).normalized()
        u = Vector(u)
        u = (u - self.n * u.dot(self.n)).normalized()
        v = self.n.cross(u).normalized()
        if v.z < 0:                 # keep v pointing up the facet
            u = -u
            v = -v
        self.u = u
        self.v = v

    def P(self, a, b, c=0.0):
        return self.o + self.u * a + self.v * b + self.n * c

    def matrix(self):
        m = Matrix((self.u, self.v, self.n)).transposed().to_4x4()
        m.translation = self.o
        return m


def plane_normal(a, b, c):
    return (Vector(b) - Vector(a)).cross(Vector(c) - Vector(a)).normalized()


def plate(name, coll, frame, poly, c0, c1, mat=None, smooth=None, bevel=0.0):
    """Polygon [(a, b)] in the frame's (u, v), extruded along n from c0 to c1."""
    bm = bmesh.new()
    v0 = [bm.verts.new(frame.P(a, b, c0)) for a, b in poly]
    v1 = [bm.verts.new(frame.P(a, b, c1)) for a, b in poly]
    n = len(poly)
    bm.faces.new(v0[::-1])
    bm.faces.new(v1)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v0[i], v0[j], v1[j], v1[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0:
        bl.bevel_bm(bm, bevel, 1, angle_deg=30.0)
    ob = bl.from_bm(name, bm, coll, mat)
    if smooth is None:
        ob.data.shade_flat()
    else:
        bl.shade(ob, smooth)
    return ob


def rect(a0, a1, b0, b1):
    return [(a0, b0), (a1, b0), (a1, b1), (a0, b1)]


# ---------------------------------------------------------------------------
# monotone cubic interpolation (PCHIP)
# ---------------------------------------------------------------------------

class Pchip:
    def __init__(self, xs, ys):
        xs = np.asarray(xs, float)
        ys = np.asarray(ys, float)
        o = np.argsort(xs)
        self.x = xs[o]
        self.y = ys[o]
        n = len(self.x)
        h = np.diff(self.x)
        d = np.diff(self.y) / h
        m = np.zeros(n)
        if n == 2:
            m[:] = d[0]
        else:
            for k in range(1, n - 1):
                if d[k - 1] * d[k] <= 0:
                    m[k] = 0.0
                else:
                    w1 = 2 * h[k] + h[k - 1]
                    w2 = h[k] + 2 * h[k - 1]
                    m[k] = (w1 + w2) / (w1 / d[k - 1] + w2 / d[k])
            m[0] = self._end(h[0], h[1], d[0], d[1])
            m[-1] = self._end(h[-1], h[-2], d[-1], d[-2])
        self.m = m

    @staticmethod
    def _end(h0, h1, d0, d1):
        v = ((2 * h0 + h1) * d0 - h0 * d1) / (h0 + h1)
        if np.sign(v) != np.sign(d0):
            v = 0.0
        elif np.sign(d0) != np.sign(d1) and abs(v) > abs(3 * d0):
            v = 3 * d0
        return v

    def __call__(self, x):
        x = np.clip(np.asarray(x, float), self.x[0], self.x[-1])
        k = np.clip(np.searchsorted(self.x, x) - 1, 0, len(self.x) - 2)
        h = self.x[k + 1] - self.x[k]
        t = (x - self.x[k]) / h
        y0, y1 = self.y[k], self.y[k + 1]
        m0, m1 = self.m[k] * h, self.m[k + 1] * h
        t2, t3 = t * t, t * t * t
        return ((2 * t3 - 3 * t2 + 1) * y0 + (t3 - 2 * t2 + t) * m0
                + (-2 * t3 + 3 * t2) * y1 + (t3 - t2) * m1)


def link_child(child, parent):
    bpy.context.view_layer.update()
    mw = child.matrix_world.copy()
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()
    child.matrix_world = mw
