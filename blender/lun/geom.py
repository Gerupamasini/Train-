"""Geometry helpers for the Lun build: interpolation, lofting, airfoils.

Aircraft frame used by the tables in spec.py:
  s = station in metres from the nose (aft positive)
  y = lateral in metres (+ = port / left wing)
  z = height in metres above the forebody keel at the main step
Blender frame: X = y, Y = s - S0 (nose towards -Y), Z = z.
"""
import math

import bmesh
import numpy as np
from mathutils import Vector

S0 = 36.0   # Blender Y = s - S0; origin near the wing centre


def P(s, y, z):
    return Vector((y, s - S0, z))


# ---------------------------------------------------------------------------
# monotone cubic interpolation (PCHIP) – no scipy in the bpy environment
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
        x = np.asarray(x, float)
        sc = x.ndim == 0
        x = np.atleast_1d(x)
        xc = np.clip(x, self.x[0], self.x[-1])
        k = np.clip(np.searchsorted(self.x, xc) - 1, 0, len(self.x) - 2)
        h = self.x[k + 1] - self.x[k]
        t = (xc - self.x[k]) / h
        y0, y1, m0, m1 = self.y[k], self.y[k + 1], self.m[k], self.m[k + 1]
        h00 = 2 * t ** 3 - 3 * t ** 2 + 1
        h10 = t ** 3 - 2 * t ** 2 + t
        h01 = -2 * t ** 3 + 3 * t ** 2
        h11 = t ** 3 - t ** 2
        r = h00 * y0 + h10 * h * m0 + h01 * y1 + h11 * h * m1
        # linear extrapolation outside the table
        lo = x < self.x[0]
        hi = x > self.x[-1]
        r[lo] = self.y[0] + self.m[0] * (x[lo] - self.x[0])
        r[hi] = self.y[-1] + self.m[-1] * (x[hi] - self.x[-1])
        return float(r[0]) if sc else r


def table(pts):
    xs, ys = zip(*pts)
    return Pchip(xs, ys)


class Lin:
    """Piecewise linear table (straight planform edges)."""

    def __init__(self, pts):
        xs, ys = zip(*sorted(pts))
        self.x = np.asarray(xs, float)
        self.y = np.asarray(ys, float)

    def __call__(self, x):
        r = np.interp(x, self.x, self.y)
        return float(r) if np.ndim(r) == 0 else r


def lin(pts):
    return Lin(pts)


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(e0, e1, x):
    t = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------------------
# lofting
# ---------------------------------------------------------------------------


def loft(bm, rings, closed_u=False, cap0=False, cap1=False, uv=None, uv_layer=None):
    """rings: list of lists of Vector (same length). Faces between successive
    rings. Returns the vertex grid. uv: optional list of lists of (u,v)."""
    grid = [[bm.verts.new(p) for p in r] for r in rings]
    nu = len(rings[0])
    faces = []
    for i in range(len(grid) - 1):
        a, b = grid[i], grid[i + 1]
        rng = range(nu) if closed_u else range(nu - 1)
        for j in rng:
            k = (j + 1) % nu
            f = bm.faces.new((a[j], a[k], b[k], b[j]))
            faces.append((f, i, j))
    if uv is not None and uv_layer is not None:
        for f, i, j in faces:
            k = (j + 1) % nu
            coords = [uv[i][j], uv[i][k], uv[i + 1][k], uv[i + 1][j]]
            if closed_u and k == 0:
                coords[1] = (coords[1][0] + (1.0 if coords[1][0] < coords[0][0] else 0.0), coords[1][1])
                coords[2] = (coords[2][0] + (1.0 if coords[2][0] < coords[3][0] else 0.0), coords[2][1])
            for loop, c in zip(f.loops, coords):
                loop[uv_layer].uv = c
    if cap0:
        bm.faces.new(list(reversed(grid[0])))
    if cap1:
        bm.faces.new(grid[-1])
    return grid


def resample_polyline(pts, n):
    """Resample a 2D/3D polyline to n points evenly spaced by arc length."""
    a = np.asarray(pts, float)
    seg = np.linalg.norm(np.diff(a, axis=0), axis=1)
    L = np.concatenate([[0], np.cumsum(seg)])
    t = np.linspace(0, L[-1], n)
    out = np.empty((n, a.shape[1]))
    for d in range(a.shape[1]):
        out[:, d] = np.interp(t, L, a[:, d])
    return out, L[-1]


# ---------------------------------------------------------------------------
# airfoil
# ---------------------------------------------------------------------------


def naca4_thickness(x, t):
    return 5 * t * (0.2969 * np.sqrt(x) - 0.1260 * x - 0.3516 * x ** 2 + 0.2843 * x ** 3 - 0.1036 * x ** 4)


def airfoil(n=48, t=0.15, camber=0.03, cam_pos=0.35, te_thick=0.004):
    """Closed airfoil loop (x 0..1 along chord, z), starting at the trailing
    edge upper side, round the leading edge, back along the lower side.
    Cosine spacing; finite trailing edge thickness te_thick (fraction)."""
    beta = np.linspace(0, math.pi, n)
    x = 0.5 * (1 - np.cos(beta))          # 0 .. 1
    yt = naca4_thickness(x, t)
    yt = yt + te_thick * 0.5 * x           # open trailing edge a little
    m, p = camber, cam_pos
    yc = np.where(x < p, m / p ** 2 * (2 * p * x - x ** 2), m / (1 - p) ** 2 * ((1 - 2 * p) + 2 * p * x - x ** 2))
    dyc = np.where(x < p, 2 * m / p ** 2 * (p - x), 2 * m / (1 - p) ** 2 * (p - x))
    th = np.arctan(dyc)
    xu, zu = x - yt * np.sin(th), yc + yt * np.cos(th)
    xl, zl = x + yt * np.sin(th), yc - yt * np.cos(th)
    up = list(zip(xu[::-1], zu[::-1]))      # TE -> LE
    lo = list(zip(xl[1:], zl[1:]))          # LE -> TE
    return up + lo


def symmetric_airfoil(n=40, t=0.10, te_thick=0.004):
    return airfoil(n, t, camber=0.0, cam_pos=0.4, te_thick=te_thick)


# ---------------------------------------------------------------------------
# misc shapes
# ---------------------------------------------------------------------------


def superellipse_quarter(a, b, n, k, start=0.0, end=math.pi / 2):
    """k points on the quarter superellipse |x/a|^n + |y/b|^n = 1 from angle
    start to end (0 = +x axis)."""
    out = []
    for i in range(k):
        th = start + (end - start) * i / (k - 1)
        c, s_ = math.cos(th), math.sin(th)
        x = a * math.copysign(abs(c) ** (2.0 / n), c)
        y = b * math.copysign(abs(s_) ** (2.0 / n), s_)
        out.append((x, y))
    return out


def ellipse_loop(a, b, k, n=2.0):
    out = []
    for i in range(k):
        th = 2 * math.pi * i / k
        c, s_ = math.cos(th), math.sin(th)
        out.append((a * math.copysign(abs(c) ** (2.0 / n), c), b * math.copysign(abs(s_) ** (2.0 / n), s_)))
    return out


def bm_solidify_check(bm):
    """Return number of non-manifold edges (for print checks)."""
    return sum(1 for e in bm.edges if not e.is_manifold)


def recalc(bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
