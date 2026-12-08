"""Surface mapping, outlines and opening cutters (Lun: windows, doors, hatches).

Every opening is described in a 2-D parameter space and mapped onto an
analytic surface:
  side openings      (s, z)  -> y on the hull (or cab) side
  plane openings     (u, v)  -> a point on a flat windscreen pane
For each opening a cutter solid is built (from slightly outside the skin to a
given depth inside it) and, where glazed, a glass patch just below the skin.
"""
import math

import bmesh
import numpy as np
from mathutils import Vector

import hull as H
from geom import P
import mk

# ---------------------------------------------------------------------------
# side mapping on a lofted section surface
# ---------------------------------------------------------------------------

_cache = {}


def _hull_half(s):
    key = ("hull", round(s, 4))
    h = _cache.get(key)
    if h is None:
        h = np.array(H.half_section(H.params(s), 40, 90, 70))
        _cache[key] = h
    return h


def crossing_y(h, z):
    """Outermost half-width of a half-section polyline at height z."""
    y, zz = h[:, 0], h[:, 1]
    best = 0.0
    for i in range(len(h) - 1):
        z0, z1 = zz[i], zz[i + 1]
        if (z0 - z) * (z1 - z) <= 0 and abs(z1 - z0) > 1e-12:
            t = (z - z0) / (z1 - z0)
            best = max(best, y[i] + (y[i + 1] - y[i]) * t)
    return best


def make_side_point(half_fn):
    """Returns side_point(s, z, sign, off) on the surface given by the
    half-section function half_fn(s) -> array of (y, z)."""
    def side_y(s, z):
        return crossing_y(half_fn(s), z)

    def side_point(s, z, sign, off=0.0):
        y = side_y(s, z)
        d = 0.01
        dy_dz = (side_y(s, z + d) - side_y(s, z - d)) / (2 * d)
        dy_ds = (side_y(s + d, z) - side_y(s - d, z)) / (2 * d)
        n = Vector((-dy_ds, 1.0, -dy_dz)).normalized()
        p = Vector((s, y, z)) + n * off
        return P(p.x, sign * p.y, p.z)
    return side_point


hull_side_point = make_side_point(_hull_half)


def side_mapper(sign, fn=hull_side_point):
    return lambda s, z, off: fn(s, z, sign, off)


def plane_mapper(origin, eu, ev, normal):
    """Map (u, v) in a plane (origin + u*eu + v*ev, Blender frame) with an
    outward normal."""
    o, eu, ev, nn = Vector(origin), Vector(eu), Vector(ev), Vector(normal).normalized()
    return lambda u, v, off: o + eu * u + ev * v + nn * off


# ---------------------------------------------------------------------------
# outlines in parameter space
# ---------------------------------------------------------------------------

def rrect(a0, a1, b0, b1, r, n=40):
    r = min(r, 0.5 * (a1 - a0) - 1e-4, 0.5 * (b1 - b0) - 1e-4)
    r = max(r, 0.004)
    corners = [(a1 - r, b0 + r, -90), (a1 - r, b1 - r, 0), (a0 + r, b1 - r, 90), (a0 + r, b0 + r, 180)]
    k = max(3, n // 4)
    pts = []
    for ca, cb, st in corners:
        for i in range(k):
            t = math.radians(st + 90 * i / (k - 1))
            pts.append((ca + r * math.cos(t), cb + r * math.sin(t)))
    return pts


def rpoly(pts, r, n=5):
    """Closed polygon with filleted corners."""
    a = [np.asarray(p, float) for p in pts]
    out = []
    m = len(a)
    for i in range(m):
        p0, p1, p2 = a[i - 1], a[i], a[(i + 1) % m]
        u, v = p0 - p1, p2 - p1
        lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        u, v = u / lu, v / lv
        ang = math.acos(max(-1.0, min(1.0, float(u @ v))))
        d = min(r / max(math.tan(ang / 2), 1e-6), 0.45 * lu, 0.45 * lv)
        q0, q2 = p1 + u * d, p1 + v * d
        for k in range(n + 1):
            t = k / n
            q = (1 - t) ** 2 * q0 + 2 * t * (1 - t) * p1 + t * t * q2
            out.append((float(q[0]), float(q[1])))
    return out


def circle(a, b, r, n=28):
    return [(a + r * math.cos(2 * math.pi * i / n), b + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def offset_outline(pts, d):
    """Offset a closed polygon by d (positive = outward)."""
    a = np.asarray(pts, float)
    n = len(a)
    area = 0.5 * np.sum(a[:, 0] * np.roll(a[:, 1], -1) - np.roll(a[:, 0], -1) * a[:, 1])
    sgn = 1.0 if area > 0 else -1.0
    out = []
    for i in range(n):
        p0, p1, p2 = a[i - 1], a[i], a[(i + 1) % n]
        t = (p2 - p0)
        L = np.hypot(*t)
        nrm = np.array([t[1], -t[0]]) / max(L, 1e-12) * sgn
        out.append(tuple(p1 + nrm * d))
    return out


# ---------------------------------------------------------------------------
# solids from mapped patches
# ---------------------------------------------------------------------------

RHOS = (1.0, 0.72, 0.45, 0.2)


def _patch(bm, outline, mapper, off, flip=False):
    c = np.mean(np.asarray(outline), axis=0)
    rings = []
    for rho in RHOS:
        ring = []
        for (a, b) in outline:
            pa, pb = c[0] + rho * (a - c[0]), c[1] + rho * (b - c[1])
            ring.append(bm.verts.new(mapper(pa, pb, off)))
        rings.append(ring)
    cv = bm.verts.new(mapper(c[0], c[1], off))
    n = len(outline)
    faces = []
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            q = (r0[i], r0[j], r1[j], r1[i])
            faces.append(bm.faces.new(q if not flip else q[::-1]))
    last = rings[-1]
    for i in range(n):
        j = (i + 1) % n
        tri = (last[i], last[j], cv)
        faces.append(bm.faces.new(tri if not flip else tri[::-1]))
    return rings[0], faces


def opening_cutter(name, coll, outline, mapper, depth, out=0.08, mat_bottom=None):
    """Closed solid from `out` outside the skin to `depth` inside.  Its walls
    take no material (they keep the target's), its bottom takes mat_bottom."""
    bm = bmesh.new()
    top, _ = _patch(bm, outline, mapper, out)
    bot, fb = _patch(bm, outline, mapper, -depth, flip=True)
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((top[i], bot[i], bot[j], top[j]))
    for f in fb:
        f.material_index = 1
    ob = mk.to_object(name, bm, coll)
    ob.data.materials.append(None)
    ob.data.materials.append(mat_bottom)
    return ob


def band_cutter(name, coll, outline, mapper, width, depth, out=0.05):
    """Groove cutter following an outline (door and panel seams)."""
    o = offset_outline(outline, width / 2)
    i_ = offset_outline(outline, -width / 2)
    bm = bmesh.new()
    n = len(outline)
    vo_t = [bm.verts.new(mapper(a, b, out)) for a, b in o]
    vi_t = [bm.verts.new(mapper(a, b, out)) for a, b in i_]
    vo_b = [bm.verts.new(mapper(a, b, -depth)) for a, b in o]
    vi_b = [bm.verts.new(mapper(a, b, -depth)) for a, b in i_]
    for k in range(n):
        j = (k + 1) % n
        bm.faces.new((vo_t[k], vo_t[j], vi_t[j], vi_t[k]))
        bm.faces.new((vo_b[k], vi_b[k], vi_b[j], vo_b[j]))
        bm.faces.new((vo_t[k], vo_b[k], vo_b[j], vo_t[j]))
        bm.faces.new((vi_t[k], vi_t[j], vi_b[j], vi_b[k]))
    return mk.to_object(name, bm, coll)


def raised_patch(name, coll, outline, mapper, height, mat, inset=0.0):
    """Thin raised plate following the surface (doublers, door leaves)."""
    bm = bmesh.new()
    ol = offset_outline(outline, -inset) if inset else outline
    top, _ = _patch(bm, ol, mapper, height)
    bot, _ = _patch(bm, ol, mapper, -0.03, flip=True)
    n = len(ol)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((top[i], bot[i], bot[j], top[j]))
    return mk.to_object(name, bm, coll, mat, 50.0)


def glass_patch(name, coll, outline, mapper, inset, mat, thick=0.012):
    """Glass pane just inside the skin (closed thin solid)."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    top, _ = _patch(bm, outline, mapper, -inset)
    bot, _ = _patch(bm, outline, mapper, -inset - thick, flip=True)
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((top[i], bot[i], bot[j], top[j]))
    for f in bm.faces:
        for lp in f.loops:
            lp[uvl].uv = (0.5, 0.5)
    return mk.to_object(name, bm, coll, mat, 80.0)


def frame_bars(name, coll, segs, mapper, width, height, mat):
    """Window mullions: thin bars along parameter-space segments, standing
    `height` proud of the glass (inside the opening)."""
    bm = bmesh.new()
    for (a0, b0), (a1, b1) in segs:
        d = np.array([a1 - a0, b1 - b0], float)
        L = np.hypot(*d)
        if L < 1e-6:
            continue
        nrm = np.array([-d[1], d[0]]) / L * width / 2
        quad = [(a0 + nrm[0], b0 + nrm[1]), (a1 + nrm[0], b1 + nrm[1]),
                (a1 - nrm[0], b1 - nrm[1]), (a0 - nrm[0], b0 - nrm[1])]
        top = [bm.verts.new(mapper(a, b, height[1])) for a, b in quad]
        bot = [bm.verts.new(mapper(a, b, height[0])) for a, b in quad]
        bm.faces.new(top)
        bm.faces.new(list(reversed(bot)))
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((top[i], bot[i], bot[j], top[j]))
    return mk.to_object(name, bm, coll, mat, 30.0)
