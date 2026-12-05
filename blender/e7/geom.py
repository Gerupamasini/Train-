"""E7 body surface as pure geometry (numpy, no Blender).

The outer skin is a loft of cross-sections along X.  Each section (the +Y
half, mirrored for -Y) runs through five feature lines that follow the
design / livery lines of the real car:

    top centre  ->  roof shoulder / beak edge  ->  waist (widest, vertical
    tangent)  ->  lower crease (side bottom edge, nose-fairing lip)  ->
    bottom centre

joined by cubic Hermite segments (tangent directions fixed per feature, so
the section is G1-smooth), with a small fillet at the crease.  The feature
lines are monotone cubic (PCHIP) interpolations of the tables in spec.py,
so the surface is smooth along X as well, and they converge at the nose
tip.  The section parameter s = arc length from the top centre (signed:
+ on the +Y side) is the V texture coordinate: livery bands are drawn in
(x, s) space relative to the same feature lines (see livery.py).
"""
import math

import numpy as np

from e7 import spec as S

# points per section segment (+Y half): roof, upper side/flank, lower side,
# crease fillet, underside
N_A, N_B, N_C, N_F, N_D = 26, 30, 22, 6, 16
FILLET = 0.035


# ---------------------------------------------------------------------------
# monotone cubic interpolation
# ---------------------------------------------------------------------------

class Pchip:
    """Fritsch-Carlson monotone cubic through (xs, ys); constant outside."""

    def __init__(self, xs, ys):
        self.x = np.asarray(xs, float)
        self.y = np.asarray(ys, float)
        h = np.diff(self.x)
        d = np.diff(self.y) / h
        m = np.zeros_like(self.y)
        for k in range(1, len(self.x) - 1):
            if d[k - 1] * d[k] > 0:
                w1, w2 = 2 * h[k] + h[k - 1], h[k] + 2 * h[k - 1]
                m[k] = (w1 + w2) / (w1 / d[k - 1] + w2 / d[k])
        m[0] = self._end(h[0], h[1] if len(h) > 1 else h[0], d[0], d[1] if len(d) > 1 else d[0])
        m[-1] = self._end(h[-1], h[-2] if len(h) > 1 else h[-1], d[-1], d[-2] if len(d) > 1 else d[-1])
        self.m, self.h = m, h

    @staticmethod
    def _end(h0, h1, d0, d1):
        m = ((2 * h0 + h1) * d0 - h0 * d1) / (h0 + h1)
        if np.sign(m) != np.sign(d0):
            return 0.0
        if np.sign(d0) != np.sign(d1) and abs(m) > abs(3 * d0):
            return 3 * d0
        return m

    def __call__(self, x):
        x = float(x)
        if x <= self.x[0]:
            return float(self.y[0])
        if x >= self.x[-1]:
            return float(self.y[-1])
        k = int(np.searchsorted(self.x, x) - 1)
        h = self.h[k]
        t = (x - self.x[k]) / h
        h00, h10 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t
        h01, h11 = -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
        return float(h00 * self.y[k] + h10 * h * self.m[k] + h01 * self.y[k + 1] + h11 * h * self.m[k + 1])


def _pc(tab, i):
    return Pchip([r[0] for r in tab], [r[i] for r in tab])


TOP_Z = _pc(S.TOP, 1)
SH_Y, SH_Z = _pc(S.SH, 1), _pc(S.SH, 2)
W_Y, W_Z = _pc(S.WAIST, 1), _pc(S.WAIST, 2)
C_Y, C_Z = _pc(S.CREASE, 1), _pc(S.CREASE, 2)
B_Z = _pc(S.BOTTOM, 1)


def features(x):
    """Feature points of the section at x: dict of (y, z)."""
    return {"top": (0.0, TOP_Z(x)), "sh": (SH_Y(x), SH_Z(x)), "waist": (W_Y(x), W_Z(x)),
            "crease": (C_Y(x), C_Z(x)), "bottom": (0.0, B_Z(x))}


# ---------------------------------------------------------------------------
# sections
# ---------------------------------------------------------------------------

def _unit(v, fallback):
    n = math.hypot(*v)
    return (v[0] / n, v[1] / n) if n > 1e-9 else fallback


def _hermite(p0, p1, t0, t1, n, k0=1.0, k1=1.0, endpoint=False):
    L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    m0 = (t0[0] * L * k0, t0[1] * L * k0)
    m1 = (t1[0] * L * k1, t1[1] * L * k1)
    out = []
    for i in range(n + (1 if endpoint else 0)):
        t = i / n
        h00, h10 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t
        h01, h11 = -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
        out.append((h00 * p0[0] + h10 * m0[0] + h01 * p1[0] + h11 * m1[0],
                    h00 * p0[1] + h10 * m0[1] + h01 * p1[1] + h11 * m1[1]))
    return out


def section(x):
    """+Y half section at x from the top centre to the bottom centre:
    (points (n, 2) array [y, z], index of each feature point)."""
    F = features(x)
    top, sh, wa, cr, bo = F["top"], F["sh"], F["waist"], F["crease"], F["bottom"]
    # tangent at the shoulder: bisector of the chords to its neighbours
    c1 = _unit((sh[0] - top[0], sh[1] - top[1]), (1.0, 0.0))
    c2 = _unit((wa[0] - sh[0], wa[1] - sh[1]), (0.0, -1.0))
    t_sh = _unit((c1[0] + c2[0], c1[1] + c2[1]), (1.0, 0.0))
    # crease: in along the lower side, out towards the bottom centre
    t_in = _unit((cr[0] - wa[0] - S.TUCK * 0.3, cr[1] - wa[1]), (0.0, -1.0))
    t_out = _unit((bo[0] - cr[0], (bo[1] - cr[1]) * 1.0 - 0.25 * max(0.0, cr[0])), (-1.0, 0.0))
    f = min(FILLET, 0.3 * math.hypot(cr[0] - wa[0], cr[1] - wa[1]) + 1e-6, 0.3 * cr[0] + 1e-6)
    c0 = (cr[0] - t_in[0] * f, cr[1] - t_in[1] * f)
    c1 = (cr[0] + t_out[0] * f, cr[1] + t_out[1] * f)
    pts = []
    idx = {"top": 0}
    pts += _hermite(top, sh, (1.0, 0.0), t_sh, N_A, 1.0, 0.45)
    idx["sh"] = len(pts)
    pts += _hermite(sh, wa, t_sh, (0.0, -1.0), N_B, 0.9, 0.9)
    idx["waist"] = len(pts)
    pts += _hermite(wa, c0, (0.0, -1.0), t_in, N_C, 0.8, 0.8)
    idx["crease"] = len(pts) + N_F // 2
    for i in range(N_F):                              # quadratic fillet c0 -> cr -> c1
        t = i / N_F
        pts.append(((1 - t) ** 2 * c0[0] + 2 * t * (1 - t) * cr[0] + t * t * c1[0],
                    (1 - t) ** 2 * c0[1] + 2 * t * (1 - t) * cr[1] + t * t * c1[1]))
    pts += _hermite(c1, bo, t_out, (-1.0, 0.0), N_D, 0.9, 1.1, endpoint=True)
    idx["bottom"] = len(pts) - 1
    a = np.array(pts)
    a[:, 0] = np.maximum(a[:, 0], 0.0)
    a[0, 0] = a[-1, 0] = 0.0
    return a, idx


N_HALF = N_A + N_B + N_C + N_F + N_D + 1


def arclen(a):
    """Cumulative arc length along a section (from the top centre)."""
    d = np.hypot(np.diff(a[:, 0]), np.diff(a[:, 1]))
    return np.concatenate([[0.0], np.cumsum(d)])


def s_at_z(x, z, segs=("sh", "waist", "crease")):
    """Arc length s where the +Y half section at x reaches height z, first
    crossing going down from the top."""
    a, idx = section(x)
    s = arclen(a)
    zs = a[:, 1]
    for i in range(len(zs) - 1):
        if (zs[i] - z) * (zs[i + 1] - z) <= 0 and zs[i] != zs[i + 1]:
            t = (zs[i] - z) / (zs[i] - zs[i + 1])
            return s[i] + t * (s[i + 1] - s[i])
    return None


def point_at_s(x, s_val):
    """(y, z) of the +Y half section at x at arc length s."""
    a, _ = section(x)
    s = arclen(a)
    s_val = min(max(s_val, 0.0), s[-1])
    return float(np.interp(s_val, s, a[:, 0])), float(np.interp(s_val, s, a[:, 1]))


# ---------------------------------------------------------------------------
# atlas coordinate along the car
# ---------------------------------------------------------------------------
# The texture atlas runs along x (u = xi(x)).  Over the last metre of the
# nose the skin turns to face forward and its feature lines get steep, so
# a texel column there would cover centimetres of the front face: xi(x)
# stretches that part in proportion to the 3D arc length of the steepest
# feature line, using WARP_EXTRA metres of spare atlas length ahead of the
# tip (in front of the rear end wall region, body.END_U0).
X_WARP = 12.4
WARP_EXTRA = 0.44
_WARP = {}


def _warp():
    if not _WARP:
        n = 6001
        t = np.linspace(0.0, 1.0, n)
        xs = S.X_TIP - (S.X_TIP - X_WARP) * (1.0 - t) ** 3     # dense towards the tip
        g = np.ones(n - 1)
        dx = np.diff(xs)
        for k in ("top", "sh", "waist", "crease", "bottom"):
            a = np.array([(x,) + tuple(features(x)[k]) for x in xs])
            g = np.maximum(g, np.linalg.norm(np.diff(a, axis=0), axis=1) / dx)
        ex = np.concatenate([[0.0], np.cumsum((g - 1.0) * dx)])
        _WARP["x"], _WARP["xi"] = xs, xs + WARP_EXTRA * ex / ex[-1]
    return _WARP["x"], _WARP["xi"]


def xi(x):
    """Atlas coordinate (metres) of the station x (scalar or array)."""
    xs, xw = _warp()
    r = np.where(np.asarray(x) < X_WARP, x, np.interp(x, xs, xw))
    return float(r) if np.ndim(r) == 0 else r


def x_of_xi(v):
    """Inverse of xi (atlas coordinates beyond the tip give X_TIP)."""
    xs, xw = _warp()
    r = np.where(np.asarray(v) < X_WARP, v, np.interp(v, xw, xs))
    return float(r) if np.ndim(r) == 0 else r


# ---------------------------------------------------------------------------
# stations and the closed outer skin
# ---------------------------------------------------------------------------

def stations():
    """X positions of the sections: rounded rear end, coarse constant body,
    fine nose (clustered towards the tip)."""
    r = S.END_R
    xs = [S.X_END + r * (1 - math.sin(math.radians(a))) for a in (90, 75, 60, 45, 30, 15)]
    x0 = S.X_END + r
    xb = 2.6                                   # constant section up to here
    n = int(math.ceil((xb - x0) / 0.5))
    xs += [x0 + (xb - x0) * i / n for i in range(n)]
    # nose: 0.05 m spacing, then cosine clustering over the last 1.2 m
    x1 = S.X_TIP - 1.2
    n = int(math.ceil((x1 - xb) / 0.05))
    xs += [xb + (x1 - xb) * i / n for i in range(n)]
    m = 70
    xs += [x1 + 1.2 * math.sin(0.5 * math.pi * i / m) for i in range(m)]
    return xs


def end_shrink(x):
    """Inward offset of the section near the rounded rear end."""
    r = S.END_R
    d = x - S.X_END
    if d >= r:
        return 0.0
    return r - math.sqrt(max(0.0, r * r - (r - d) ** 2))


def offset_section(a, d):
    """Offset the half section inward by d (normal of the polyline)."""
    if d <= 0:
        return a.copy()
    t = np.gradient(a, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    nrm = np.stack([-t[:, 1], t[:, 0]], 1)    # outward for this (top -> bottom) orientation
    out = a - nrm * d
    out[0, 0] = out[-1, 0] = 0.0
    out[:, 0] = np.maximum(out[:, 0], 0.0)
    return out


def full_ring(a):
    """Closed ring (+Y half then the mirrored -Y half), without duplicating
    the centre points: returns (ring (m, 2), signed arc length (m,))."""
    s = arclen(a)
    left = a
    right = a[-2:0:-1].copy()
    right[:, 0] *= -1
    ring = np.concatenate([left, right])
    ss = np.concatenate([s, -s[-2:0:-1]])
    return ring, ss


def outer_grid():
    """Rings of the outer skin: list of (x, ring (m, 2), s (m,)) and the
    tip point."""
    out = []
    for x in stations():
        a, _ = section(x)
        a = offset_section(a, end_shrink(x))
        ring, ss = full_ring(a)
        out.append((x, ring, ss))
    return out


# ---------------------------------------------------------------------------
# surface evaluation in (x, s) and patches on the skin
# ---------------------------------------------------------------------------

_SEC = {}


def _sec(x):
    k = round(x, 5)
    r = _SEC.get(k)
    if r is None:
        a, idx = section(x)
        a = offset_section(a, end_shrink(x))
        r = _SEC[k] = (a, arclen(a), idx)
        if len(_SEC) > 20000:
            _SEC.clear()
    return r


def feature_s(x, name):
    """Arc length of a feature point ('sh', 'waist', 'crease', 'bottom')."""
    a, s, idx = _sec(x)
    return float(s[idx[name]])


def point(x, s):
    """Skin point at (x, signed arc length s)."""
    a, ss, _ = _sec(x)
    sv = min(abs(s), ss[-1])
    y = float(np.interp(sv, ss, a[:, 0]))
    z = float(np.interp(sv, ss, a[:, 1]))
    return np.array([x, y if s >= 0 else -y, z])


def normal(x, s, h=0.004):
    """Outward unit normal of the skin at (x, s)."""
    p = point(x, s)
    dx = point(x + h, s) - point(x - h, s)
    ds = point(x, s + h) - point(x, s - h)
    n = np.cross(dx, ds)
    nn = np.linalg.norm(n)
    if nn < 1e-12:
        return np.array([1.0, 0.0, 0.0])
    n /= nn
    c = np.array([x, 0.0, 2.0])
    if np.dot(n, p - c) < 0:
        n = -n
    return n


def s_of_z(x, z, side=1):
    """Arc length (signed by side) where the section at x passes height z
    on its outer side (between the shoulder and the crease)."""
    a, ss, idx = _sec(x)
    i0, i1 = idx["sh"], idx["crease"]
    zs = a[i0:i1 + 1, 1]
    for i in range(len(zs) - 1):
        if (zs[i] - z) * (zs[i + 1] - z) <= 0 and zs[i] != zs[i + 1]:
            t = (zs[i] - z) / (zs[i] - zs[i + 1])
            return side * float(ss[i0 + i] + t * (ss[i0 + i + 1] - ss[i0 + i]))
    return side * float(ss[i0] if z > zs[0] else ss[i1])


def canopy_s(x):
    """Arc length of the lower edge of the dark canopy at x (side
    projection table spec.CANOPY), or 0 outside it."""
    xs = [p[0] for p in S.CANOPY]
    if x <= xs[0] or x >= xs[-1]:
        return 0.0
    z = float(np.interp(x, xs, [p[1] for p in S.CANOPY]))
    zt = TOP_Z(x)
    if z >= zt - 1e-3:
        return 0.0
    a, ss, idx = _sec(x)
    zs = a[:idx["waist"] + 1, 1]
    for i in range(len(zs) - 1):
        if (zs[i] - z) * (zs[i + 1] - z) <= 0 and zs[i] != zs[i + 1]:
            t = (zs[i] - z) / (zs[i] - zs[i + 1])
            return float(ss[i] + t * (ss[i + 1] - ss[i]))
    return 0.0


def rounded_limits(x, x0, x1, lo, hi, r):
    """(lo, hi) of a rounded rectangle [x0, x1] x [lo, hi] with corner radius
    r at x (lo/hi shrink towards each other near the ends)."""
    d = min(x - x0, x1 - x)
    if r <= 0 or d >= r:
        return lo, hi
    e = r - math.sqrt(max(0.0, r * r - (r - d) ** 2))
    return lo + e, hi - e


def patch_grid(x0, x1, lim, nx, ns, offset=0.0, xs=None):
    """Grid of skin points (nx+1, ns+1, 3) over x in [x0, x1] and s between
    lim(x) = (s_lo, s_hi), moved `offset` along the normal (+ out)."""
    if xs is None:
        xs = [x0 + (x1 - x0) * (0.5 - 0.5 * math.cos(math.pi * i / nx)) for i in range(nx + 1)]
    g = np.zeros((len(xs), ns + 1, 3))
    for i, x in enumerate(xs):
        lo, hi = lim(x)
        for j in range(ns + 1):
            s = lo + (hi - lo) * j / ns
            p = point(x, s)
            if offset:
                p = p + normal(x, s) * offset
            g[i, j] = p
    return g
