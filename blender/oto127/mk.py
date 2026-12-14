"""Mesh builders in the gun frame (f, s, z) used by the part modules."""
import math

import bmesh
import numpy as np
from mathutils import Matrix, Vector

from frame import to_bl
from lib import bl


def obj(name, bm, coll, mat=None, smooth=40.0):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bl.from_bm(name, bm, coll, mat, smooth)


def lathe(prof, origin, axis, seg=48, bm=None, ref=None, closed=False):
    """Solid of revolution.  prof = [(a, r)] along the axis (a from origin);
    the first and last points may have r = 0 (closed with fans) or r > 0
    (closed with flat caps).  closed=True: the profile is a loop (rings,
    annuli).  Gun-frame origin / axis; returns the bmesh."""
    bm = bm or bmesh.new()
    o = np.asarray(origin, float)
    ax = np.asarray(axis, float)
    ax = ax / np.linalg.norm(ax)
    if ref is None:
        ref = np.array([0.0, 0.0, 1.0]) if abs(ax[2]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u = np.cross(ax, ref)
    u /= np.linalg.norm(u)
    v = np.cross(ax, u)
    rings = []
    for a, r in prof:
        if r <= 1e-9:
            rings.append([bm.verts.new(to_bl(o + ax * a))])
            continue
        rings.append([bm.verts.new(to_bl(o + ax * a + r * (math.cos(t) * u + math.sin(t) * v)))
                      for t in np.linspace(0, 2 * math.pi, seg, endpoint=False)])
    pairs = list(zip(rings[:-1], rings[1:]))
    if closed:
        pairs.append((rings[-1], rings[0]))
    for ra, rb in pairs:
        if len(ra) == 1 and len(rb) == 1:
            continue
        if len(ra) == 1:
            for j in range(seg):
                bm.faces.new((ra[0], rb[(j + 1) % seg], rb[j]))
        elif len(rb) == 1:
            for j in range(seg):
                bm.faces.new((ra[j], ra[(j + 1) % seg], rb[0]))
        else:
            for j in range(seg):
                k = (j + 1) % seg
                bm.faces.new((ra[j], ra[k], rb[k], rb[j]))
    if not closed and len(rings[0]) > 1:
        bm.faces.new(list(reversed(rings[0])))
    if not closed and len(rings[-1]) > 1:
        bm.faces.new(rings[-1])
    return bm


def prism_local(outline, origin, u, v, w, d0, d1, bm=None):
    """Prism of a 2D outline [(x, y)] in the plane origin + x*u + y*v,
    extruded along w from d0 to d1 (gun-frame vectors)."""
    bm = bm or bmesh.new()
    o, u, v, w = (np.asarray(x, float) for x in (origin, u, v, w))
    a = [bm.verts.new(to_bl(o + x * u + y * v + d0 * w)) for x, y in outline]
    b = [bm.verts.new(to_bl(o + x * u + y * v + d1 * w)) for x, y in outline]
    n = len(outline)
    bm.faces.new(list(reversed(a)))
    bm.faces.new(b)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    return bm


def box_local(center, u, v, w, su, sv, sw, bm=None):
    hu, hv = su / 2, sv / 2
    return prism_local([(-hu, -hv), (hu, -hv), (hu, hv), (-hu, hv)], center, u, v, w, -sw / 2, sw / 2, bm)


def frame_from_normal(n, up=(0.0, 0.0, 1.0)):
    """Local axes on a surface: u horizontal (forward on the port side),
    v up the surface, w = n out of it."""
    n = np.asarray(n, float)
    n = n / np.linalg.norm(n)
    up = np.asarray(up, float)
    u = np.cross(n, up)
    if np.linalg.norm(u) < 1e-6:
        u = np.array([1.0, 0.0, 0.0])
    u /= np.linalg.norm(u)
    v = np.cross(u, n)
    return u, v, n


def stadium(w, h, n=24):
    """Outline with semicircular ends at top and bottom (w <= h)."""
    r = w / 2
    c = h / 2 - r
    pts = []
    for t in np.linspace(0, math.pi, n):
        pts.append((r * math.cos(t), c + r * math.sin(t)))
    for t in np.linspace(math.pi, 2 * math.pi, n):
        pts.append((r * math.cos(t), -c + r * math.sin(t)))
    return pts


def rrect(w, h, r, n=8):
    return bl.rrect(w, h, r, n)


def ring_local(center, axis, R, r, seg=24, seg_r=8, arc=(0.0, 2 * math.pi), ref=None, bm=None):
    """Torus (or a part of one) around `axis` through `center`."""
    bm = bm or bmesh.new()
    c = np.asarray(center, float)
    ax = np.asarray(axis, float)
    ax /= np.linalg.norm(ax)
    if ref is None:
        ref = np.array([0.0, 0.0, 1.0]) if abs(ax[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    e1 = np.cross(ax, ref)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(ax, e1)
    full = abs(arc[1] - arc[0] - 2 * math.pi) < 1e-6
    ts = np.linspace(arc[0], arc[1], seg, endpoint=not full)
    rings = []
    for t in ts:
        d = math.cos(t) * e1 + math.sin(t) * e2
        p0 = c + R * d
        rings.append([bm.verts.new(to_bl(p0 + r * (math.cos(q) * d + math.sin(q) * ax)))
                      for q in np.linspace(0, 2 * math.pi, seg_r, endpoint=False)])
    n = len(rings)
    rng = range(n) if full else range(n - 1)
    for i in rng:
        a, b = rings[i], rings[(i + 1) % n]
        for j in range(seg_r):
            k = (j + 1) % seg_r
            bm.faces.new((a[j], a[k], b[k], b[j]))
    if not full:
        bm.faces.new(rings[0])
        bm.faces.new(list(reversed(rings[-1])))
    return bm


def transform_bm(bm, M):
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    return bm


def rot_z(deg):
    return Matrix.Rotation(math.radians(deg), 4, "Z")
