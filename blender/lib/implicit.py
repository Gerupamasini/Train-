"""Solids given by (approximate) signed distance functions, and meshing them.

A shape is a numpy function  sdf(P) -> d  for points P of shape (N, 3):
d < 0 inside, d > 0 outside, |d| ~ distance to the surface near it.  Shapes
are built from measured profiles (tables in the model's spec.py) combined
with `round_max` (intersection with a fillet of a given radius), so every
radius and every profile stays a separate, adjustable number.

`star_grid` turns a shape that is star-shaped about a centre point into a
structured quad grid: rays from the centre, samples spread evenly by arc
length and curvature along each meridian (the surface is found by marching
and bisection, so the result lies on the zero level set to ~0.1 mm).
`project` puts detail parts onto the surface, `strip` builds raised bands,
frames and rails that follow a path on it.
"""
import math

import bmesh
import numpy as np
from mathutils import Vector


# ---------------------------------------------------------------------------
# operators
# ---------------------------------------------------------------------------

def round_max(a, b, r):
    """Intersection of two solids; the convex edge between them is rounded
    with radius r (r may be an array).  Exact for exact distance functions."""
    r = np.asarray(r, float)
    ua = np.maximum(a + r, 0.0)
    ub = np.maximum(b + r, 0.0)
    out = np.minimum(-r, np.maximum(a, b)) + np.sqrt(ua * ua + ub * ub)
    return np.where(r > 1e-9, out, np.maximum(a, b))


def round_max_n(a, b, r, n):
    """round_max with an L^n rounding: n = 2 is the circular fillet, n = 1 a
    straight chamfer between the two tangent points, values in between give
    a chamfer with rounded ends (a superellipse quarter)."""
    r = np.asarray(r, float)
    ua = np.maximum(a + r, 0.0)
    ub = np.maximum(b + r, 0.0)
    return np.minimum(-r, np.maximum(a, b)) + (ua ** n + ub ** n) ** (1.0 / n)


def round_min(a, b, r):
    """Union with a concave fillet of radius r."""
    r = np.asarray(r, float)
    ua = np.maximum(r - a, 0.0)
    ub = np.maximum(r - b, 0.0)
    out = np.maximum(r, np.minimum(a, b)) - np.sqrt(ua * ua + ub * ub)
    return np.where(r > 1e-9, out, np.minimum(a, b))


def grad(fn, P, h=5e-4):
    P = np.asarray(P, float)
    g = np.empty_like(P)
    for k in range(3):
        e = np.zeros(3)
        e[k] = h
        g[:, k] = (fn(P + e) - fn(P - e)) / (2 * h)
    return g


def normalized(fn, h=5e-4):
    """F / |grad F|: first-order distance estimate of an implicit function."""
    def f(P):
        v = fn(P)
        g = np.linalg.norm(grad(fn, P, h), axis=1)
        return v / np.maximum(g, 1e-6)
    return f


def normals(fn, P, h=5e-4):
    g = grad(fn, P, h)
    return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-12)


# ---------------------------------------------------------------------------
# ray casting
# ---------------------------------------------------------------------------

def raycast(fn, c, D, rmax=20.0, safety=0.6, min_step=0.003, iters=24, chunk=200000):
    """Distance t along each unit ray c + t*D from an inside point c to the
    first point where fn changes sign.  Returns t (N,)."""
    D = np.asarray(D, float)
    out = np.empty(len(D))
    for a in range(0, len(D), chunk):
        out[a:a + chunk] = _raycast(fn, np.asarray(c, float), D[a:a + chunk], rmax, safety, min_step, iters)
    return out


def _raycast(fn, c, D, rmax, safety, min_step, iters):
    n = len(D)
    t = np.zeros(n)
    lo = np.zeros(n)
    hi = np.full(n, rmax)
    act = np.arange(n)
    for _ in range(4000):
        if act.size == 0:
            break
        d = fn(c + D[act] * t[act, None])
        o = d > 0
        hi[act[o]] = t[act[o]]
        ii = act[~o]
        lo[ii] = t[ii]
        t[ii] = t[ii] + np.maximum(-d[~o] * safety, min_step)
        far = t[ii] > rmax
        act = ii[~far]
    for _ in range(iters):
        m = 0.5 * (lo + hi)
        o = fn(c + D * m[:, None]) > 0
        hi = np.where(o, m, hi)
        lo = np.where(o, lo, m)
    return 0.5 * (lo + hi)


def project(fn, c, targets, rmax=20.0):
    """Surface points on the rays from c towards the target points, and the
    outward unit normals there."""
    c = np.asarray(c, float)
    T = np.atleast_2d(np.asarray(targets, float))
    D = T - c
    D /= np.linalg.norm(D, axis=1, keepdims=True)
    t = raycast(fn, c, D, rmax)
    P = c + D * t[:, None]
    return P, normals(fn, P)


def _weights(P, lam, closed):
    """Arc length plus lam * turning angle for a polyline (sample spacing)."""
    if closed:
        Q = np.vstack([P, P[:1]])
    else:
        Q = P
    seg = np.linalg.norm(np.diff(Q, axis=0), axis=1)
    T = np.diff(Q, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12)
    if closed:
        Tp = np.roll(T, 1, axis=0)
    else:
        Tp = np.vstack([T[:1], T[:-1]])
    ang = np.arccos(np.clip((T * Tp).sum(1), -1, 1))
    if closed:
        ang = 0.5 * (ang + np.roll(ang, -1))
    return seg + lam * ang


def _resample_param(par, w, n, endpoint):
    cum = np.concatenate([[0.0], np.cumsum(w)])
    if endpoint:
        target = np.linspace(0, cum[-1], n)
        return np.interp(target, cum, par)
    target = np.linspace(0, cum[-1], n, endpoint=False)
    p_ext = np.concatenate([par, [par[0] + 2 * math.pi]])
    return np.interp(target, cum, p_ext)


def dirs(theta, phi):
    """Unit vectors: theta = azimuth from +x towards +y, phi = angle from +z."""
    st, ct = np.sin(theta), np.cos(theta)
    sp, cp = np.sin(phi), np.cos(phi)
    return np.stack([ct * sp, st * sp, cp], axis=-1)


def star_grid(fn, c, nu=256, nv=128, lam_u=0.18, lam_v=0.18, rings=(0.3, 0.42, 0.5, 0.58, 0.72),
              dense_u=1440, dense_v=720, rmax=20.0):
    """Points of the surface on an nu x (nv+1) grid of rays from c.
    Row 0 is the top pole (phi = 0), row nv the bottom pole (phi = pi).
    Returns P (nu, nv+1, 3), theta (nu,), phi (nu, nv+1)."""
    c = np.asarray(c, float)
    th = np.linspace(0, 2 * math.pi, dense_u, endpoint=False)
    w = np.zeros(dense_u)
    for r in rings:
        D = dirs(th, np.full(dense_u, r * math.pi))
        P = c + D * raycast(fn, c, D, rmax)[:, None]
        w += _weights(P, lam_u, True)
    theta = _resample_param(th, w, nu, endpoint=False)
    ph = np.linspace(0, math.pi, dense_v)
    TH, PH = np.meshgrid(theta, ph, indexing="ij")
    D = dirs(TH.ravel(), PH.ravel())
    P = (c + D * raycast(fn, c, D, rmax)[:, None]).reshape(nu, dense_v, 3)
    phi = np.empty((nu, nv + 1))
    for i in range(nu):
        phi[i] = _resample_param(ph, _weights(P[i], lam_v, False), nv + 1, endpoint=True)
    TH = np.repeat(theta[:, None], nv + 1, axis=1)
    D = dirs(TH.ravel(), phi.ravel())
    P = (c + D * raycast(fn, c, D, rmax)[:, None]).reshape(nu, nv + 1, 3)
    return P, theta, phi


def grid_bmesh(P, to_world, uv=True):
    """bmesh of a closed star grid from star_grid (poles merged)."""
    nu, n1 = P.shape[0], P.shape[1]
    nv = n1 - 1
    bm = bmesh.new()
    top = bm.verts.new(to_world(P[0, 0]))
    bot = bm.verts.new(to_world(P[0, nv]))
    V = [[bm.verts.new(to_world(P[i, j])) for j in range(1, nv)] for i in range(nu)]
    uvl = bm.loops.layers.uv.new("UVMap") if uv else None
    faces = []
    for i in range(nu):
        k = (i + 1) % nu
        u0, u1 = i / nu, (i + 1) / nu
        f = bm.faces.new((top, V[k][0], V[i][0]))
        faces.append((f, [(0.5 * (u0 + u1), 0.0), (u1, 1 / nv), (u0, 1 / nv)]))
        for j in range(nv - 2):
            f = bm.faces.new((V[i][j], V[k][j], V[k][j + 1], V[i][j + 1]))
            v0, v1 = (j + 1) / nv, (j + 2) / nv
            faces.append((f, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]))
        f = bm.faces.new((V[i][nv - 2], V[k][nv - 2], bot))
        faces.append((f, [(u0, (nv - 1) / nv), (u1, (nv - 1) / nv), (0.5 * (u0 + u1), 1.0)]))
    if uvl is not None:
        for f, cs in faces:
            for lp, cc in zip(f.loops, cs):
                lp[uvl].uv = cc
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


# ---------------------------------------------------------------------------
# parts that follow the surface
# ---------------------------------------------------------------------------

def frames_along(P, N, closed):
    """Tangent T, normal N (re-orthogonalised) and binormal B along a path."""
    P = np.asarray(P, float)
    if closed:
        T = np.roll(P, -1, axis=0) - np.roll(P, 1, axis=0)
    else:
        T = np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12)
    N = np.asarray(N, float)
    N = N - (N * T).sum(1, keepdims=True) * T
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    B = np.cross(T, N)
    return T, N, B


def strip(P, N, width, out, inn, closed, to_world, w_scale=None):
    """Solid band of rectangular section along a path on a surface:
    `width` across the path (in the surface), from `inn` below the surface
    to `out` above it.  Returns a closed bmesh (end caps if open)."""
    T, N, B = frames_along(P, N, closed)
    ws = np.ones(len(P)) if w_scale is None else np.asarray(w_scale, float)
    sec = [(-0.5, out), (0.5, out), (0.5, -inn), (-0.5, -inn)]
    bm = bmesh.new()
    rings = []
    for i in range(len(P)):
        rings.append([bm.verts.new(to_world(P[i] + B[i] * (a * width * ws[i]) + N[i] * b)) for a, b in sec])
    n = len(rings)
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        a, b = rings[i], rings[(i + 1) % n]
        for j in range(4):
            k = (j + 1) % 4
            bm.faces.new((a[j], a[k], b[k], b[j]))
    if not closed:
        bm.faces.new(rings[0])
        bm.faces.new(list(reversed(rings[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def tube(P, radius, closed, to_world, seg=8):
    """Round bar along a path (rails, handles)."""
    P = np.asarray(P, float)
    if closed:
        T = np.roll(P, -1, axis=0) - np.roll(P, 1, axis=0)
    else:
        T = np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12)
    ref = np.array([0.0, 0.0, 1.0])
    bm = bmesh.new()
    rings = []
    prev = None
    for i in range(len(P)):
        t = T[i]
        if prev is None:
            a = ref if abs(t @ ref) < 0.9 else np.array([1.0, 0.0, 0.0])
            u = np.cross(t, a)
        else:
            u = prev - (prev @ t) * t
        u /= np.linalg.norm(u)
        v = np.cross(t, u)
        prev = u
        rings.append([bm.verts.new(to_world(P[i] + radius * (math.cos(2 * math.pi * k / seg) * u +
                                                              math.sin(2 * math.pi * k / seg) * v)))
                      for k in range(seg)])
    n = len(rings)
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        a, b = rings[i], rings[(i + 1) % n]
        for j in range(seg):
            k = (j + 1) % seg
            bm.faces.new((a[j], a[k], b[k], b[j]))
    if not closed:
        bm.faces.new(rings[0])
        bm.faces.new(list(reversed(rings[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def resample(P, n, closed=False):
    """n points evenly spaced by arc length along a polyline."""
    P = np.asarray(P, float)
    Q = np.vstack([P, P[:1]]) if closed else P
    seg = np.linalg.norm(np.diff(Q, axis=0), axis=1)
    L = np.concatenate([[0], np.cumsum(seg)])
    t = np.linspace(0, L[-1], n, endpoint=not closed)
    return np.stack([np.interp(t, L, Q[:, k]) for k in range(Q.shape[1])], axis=1)


def arclength(P):
    P = np.asarray(P, float)
    return np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])


def vec(p):
    return Vector((float(p[0]), float(p[1]), float(p[2])))
