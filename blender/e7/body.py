"""E7 body shell: outer skin (loft of geom.section), wall thickness (inner
cavity), window / door / cab / headlight / gangway openings, and the
skin-conforming glazing and door leaves.

Texture atlas (UV) of the painted skin, see uv_of():
  u = (xi(x) - U_X0) / U_LEN      along the car (1.8 mm per texel at 16k;
                                  geom.xi stretches the last metre of the
                                  nose, where the skin turns forward)
  v = 0.5 + s / (2 * S_MAX)       s = signed arc length around the section
                                  from the roof centre line (+ on the +Y side)
  rear end wall: planar (y, z) region at u > END_U0.
Openings are cut with MANIFOLD booleans; afterwards every painted face
gets its UV again by projection onto the original skin, so the paint
wraps into the opening reveals and onto the separate door leaves exactly
as on the real car (e.g. the copper band crossing the front doors).
"""
import math

import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from lib import bl
from e7 import geom as G
from e7 import spec as S

U_X0, U_LEN = S.X_END - 0.05, 30.0
S_MAX = 5.8
END_U0 = 26.5                 # rear end wall region (metres along u)
WALL = 0.05
X_IN_END = 11.30              # front end of the inner cavity (cab nose)
Z_IN_FLOOR = 1.06


def uv_of(x, s):
    return (G.xi(x) - U_X0) / U_LEN, 0.5 + s / (2 * S_MAX)


def uv_end(y, z):
    """Rear end wall (viewer behind the car: right = +Y)."""
    return (END_U0 + 1.75 + y) / U_LEN, 0.5 + (z - 2.30) / (2 * S_MAX)


# ---------------------------------------------------------------------------
# solids from rings / grids
# ---------------------------------------------------------------------------

def _ring_solid(name, coll, rings, start_cap="fan", end_point=None, mat=None, uvs=None):
    """Closed solid lofted through rings (list of (m, 3) arrays, same m).
    The first ring is closed by a fan around its centroid, the last either
    by a fan or by converging to `end_point`.  uvs: per ring (m, 2) uv."""
    bm = bmesh.new()
    V = [[bm.verts.new(tuple(p)) for p in r] for r in rings]
    m = len(rings[0])
    for a, b in zip(V[:-1], V[1:]):
        for k in range(m):
            k1 = (k + 1) % m
            bm.faces.new((a[k], a[k1], b[k1], b[k]))
    c0 = bm.verts.new(tuple(np.mean(rings[0], axis=0)))
    for k in range(m):
        bm.faces.new((V[0][(k + 1) % m], V[0][k], c0))
    if end_point is not None:
        tip = bm.verts.new(tuple(end_point))
    else:
        tip = bm.verts.new(tuple(np.mean(rings[-1], axis=0)))
    for k in range(m):
        bm.faces.new((V[-1][k], V[-1][(k + 1) % m], tip))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm, V, c0, tip


def grid_solid(name, coll, g_out, g_in, mat=None, smooth=35.0):
    """Closed solid between two grids of the same shape (nx, ns, 3): the
    outer and inner face plus the four side walls."""
    bm = bmesh.new()
    nx, ns = g_out.shape[0], g_out.shape[1]
    A = [[bm.verts.new(tuple(g_out[i, j])) for j in range(ns)] for i in range(nx)]
    B = [[bm.verts.new(tuple(g_in[i, j])) for j in range(ns)] for i in range(nx)]
    for i in range(nx - 1):
        for j in range(ns - 1):
            bm.faces.new((A[i][j], A[i + 1][j], A[i + 1][j + 1], A[i][j + 1]))
            bm.faces.new((B[i][j + 1], B[i + 1][j + 1], B[i + 1][j], B[i][j]))
    loop = [(i, 0) for i in range(nx)] + [(nx - 1, j) for j in range(1, ns)] + \
           [(i, ns - 1) for i in range(nx - 2, -1, -1)] + [(0, j) for j in range(ns - 2, 0, -1)]
    for k in range(len(loop)):
        (i0, j0), (i1, j1) = loop[k], loop[(k + 1) % len(loop)]
        bm.faces.new((A[i0][j0], B[i0][j0], B[i1][j1], A[i1][j1]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bl.from_bm(name, bm, coll, mat, smooth)


def skin_solid(name, coll, x0, x1, lim, nx, ns, d_out, d_in, mat=None, smooth=35.0):
    """Solid on the skin over a (x, s) region: from d_in below to d_out
    above the surface (cutters, glass panes, door leaves)."""
    return grid_solid(name, coll, G.patch_grid(x0, x1, lim, nx, ns, d_out), G.patch_grid(x0, x1, lim, nx, ns, d_in),
                      mat, smooth)


# ---------------------------------------------------------------------------
# outer skin and inner cavity
# ---------------------------------------------------------------------------

def outer_solid(coll, mat=None, name="Body_Shell"):
    rings, svals, xs = [], [], []
    for x, ring, ss in G.outer_grid():
        rings.append(np.column_stack([np.full(len(ring), x), ring[:, 0], ring[:, 1]]))
        svals.append(ss)
        xs.append(x)
    nh = G.N_HALF
    bm, V, c0, tip = _ring_solid(name, coll, rings, end_point=(S.X_TIP, 0.0, S.Z_TIP))
    uvl = bm.loops.layers.uv.new("UVMap")
    info = {}
    for i, ring_v in enumerate(V):
        for k, v in enumerate(ring_v):
            info[v] = (xs[i], svals[i][k], k == nh - 1)
    for f in bm.faces:
        vs = [l.vert for l in f.loops]
        if c0 in vs:               # rear end wall
            for l in f.loops:
                l[uvl].uv = uv_end(l.vert.co.y, l.vert.co.z)
            continue
        known = [info[v] for v in vs if v in info]
        neg = any(s < -1e-6 for _, s, b in known if not b)
        for l in f.loops:
            v = l.vert
            if v is tip:
                sm = np.mean([s for _, s, _ in known])
                l[uvl].uv = uv_of(S.X_TIP, sm)
                continue
            x, s, bottom = info[v]
            if bottom and neg:
                s = -s
            l[uvl].uv = uv_of(x, s)
    ob = bl.from_bm(name, bm, coll, mat, 0)
    return ob


def inner_solid(coll, mat=None, name="body_inner", wall=WALL, x1=X_IN_END, zf=Z_IN_FLOOR):
    """Cavity: the skin offset inward by `wall`, floor-clamped, from the
    rear end wall to the cab nose."""
    xs = [S.X_END + 0.12]
    x = S.X_END + 0.25
    while x < 2.6:
        xs.append(x)
        x += 1.0
    while x < x1:
        xs.append(x)
        x += 0.10
    xs.append(x1)
    rings = []
    for x in xs:
        a, _ = G.section(x)
        a = G.offset_section(a, wall)
        a[:, 1] = np.maximum(a[:, 1], zf)
        ring, _ = G.full_ring(a)
        rings.append(np.column_stack([np.full(len(ring), x), ring[:, 0], ring[:, 1]]))
    bm, V, c0, tip = _ring_solid(name, coll, rings)
    return bl.from_bm(name, bm, coll, mat, 0)


# ---------------------------------------------------------------------------
# openings
# ---------------------------------------------------------------------------

def side_windows():
    """(name, x0, x1, z0, z1, r) of the passenger windows (+Y side)."""
    out = []
    for i, xc in enumerate(S.window_xs()):
        out.append((f"Window{i + 1:02d}", xc - S.WIN_W / 2, xc + S.WIN_W / 2, S.WIN_ZC - S.WIN_H / 2,
                    S.WIN_ZC + S.WIN_H / 2, S.WIN_R))
    return out


def side_limits(x0, x1, z0, z1, r, side=1, grow=0.0):
    """lim(x) for a rounded rectangle given in (x, z) on the side skin."""
    def lim(x):
        d = min(x - (x0 - grow), (x1 + grow) - x)
        e = 0.0
        if r > 0 and d < r:
            e = r - math.sqrt(max(0.0, r * r - (r - d) ** 2))
        a = G.s_of_z(x, z1 + grow - e, side)
        b = G.s_of_z(x, z0 - grow + e, side)
        return (a, b) if side > 0 else (b, a)
    return lim


def side_cutter(coll, x0, x1, z0, z1, r, side, mat, name="cut"):
    """Prism through the side wall along Y (rounded rectangle)."""
    pts = bl.rrect(x1 - x0, z1 - z0, r, 6, (x0 + x1) / 2, (z0 + z1) / 2)
    y0, y1 = (1.25, 2.2) if side > 0 else (-2.2, -1.25)
    return bl.prism(name, coll, pts, "XZ", y0, y1, mat, smooth=0)


def windscreen_limits(margin=0.07, r=0.22):
    x0, x1 = S.WINDSCREEN_X

    def lim(x):
        w = max(0.02, G.canopy_s(x) - margin)
        d = min(x - x0, x1 - x)
        if d < r:
            w -= r - math.sqrt(max(0.0, r * r - (r - d) ** 2))
        w = max(w, 0.01)
        return -w, w
    return lim


def cab_side_limits(side=1, margin=0.07, depth=0.40, r=0.10):
    x0, x1 = S.CAB_SIDE_WIN_X

    def lim(x):
        hi = G.canopy_s(x) - margin
        lo = hi - depth
        lo, hi = G.rounded_limits(x, x0, x1, lo, hi, r)
        return (lo, hi) if side > 0 else (-hi, -lo)
    return lim


def headlight_limits(side=1, grow=0.0):
    """Lens-shaped headlight outline on the nose flank: centre line a set
    arc length below the shoulder line (spec.HEADLIGHT), pointed ends."""
    (xa, da), (xb, db) = S.HEADLIGHT
    h = S.HEADLIGHT_H / 2 + grow

    def lim(x):
        t = (x - xa) / (xb - xa)
        t = min(max(t, 0.0), 1.0)
        c = G.feature_s(x, "sh") + da + (db - da) * t
        w = h * math.sin(math.pi * t) ** 0.55 + 0.006 + grow
        return (c - w, c + w) if side > 0 else (-c - w, -c + w)
    return lim


def _bvh(ob):
    """BVH of a mesh object in world space."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    t = BVHTree.FromBMesh(bm)
    bm.free()
    return t


def build_shell(coll, mat_body, mat_inner):
    """The painted shell with all openings cut."""
    outer = outer_solid(coll, mat_body)
    ref = bl.duplicate(outer, "e7_skin_ref")         # projection target for UVs
    inner = inner_solid(coll, mat_inner)
    cavity = _bvh(inner)                              # faces left on it get the interior finish
    bl.boolean(outer, [inner], "DIFFERENCE")
    cut = []
    for side in (1, -1):
        for (nm, x0, x1, z0, z1, r) in side_windows():
            cut.append(side_cutter(coll, x0, x1, z0, z1, r, side, mat_body))
        for nm, (x0, x1, z0, z1, r) in S.SIDE_OPEN.items():
            cut.append(side_cutter(coll, x0, x1, z0, z1, r, side, mat_body))
        cut.append(skin_solid("cut_cabwin", coll, S.CAB_SIDE_WIN_X[0], S.CAB_SIDE_WIN_X[1], cab_side_limits(side),
                              24, 8, 0.15, -0.20, mat_body, 0))
        cut.append(skin_solid("cut_headlight", coll, S.HEADLIGHT[1][0], S.HEADLIGHT[0][0], headlight_limits(side),
                              40, 8, 0.15, -0.07, mat_body, 0))
    cut.append(skin_solid("cut_windscreen", coll, S.WINDSCREEN_X[0], S.WINDSCREEN_X[1], windscreen_limits(), 36, 24,
                          0.15, -0.25, mat_body, 0))
    # gangway opening in the rear end wall
    pts = bl.rrect(0.96, 1.96, 0.12, 6, 0.0, S.ZF + 0.98)
    cut.append(bl.prism("cut_gangway", coll, pts, "YZ", S.X_END - 0.2, S.X_END + 0.3, mat_body, smooth=0))
    bl.boolean(outer, cut, "DIFFERENCE")
    # the boolean keeps the operand's material index, so the cavity came out
    # painted: faces on the cavity surface get the interior finish, the
    # reveals of the openings (between skin and cavity) stay painted
    me = outer.data
    if mat_inner.name not in me.materials:
        me.materials.append(mat_inner)
    k_in = list(me.materials).index(mat_inner)
    for f in me.polygons:
        hit = cavity.find_nearest(f.center)
        if hit[0] is not None and hit[3] < 0.004:
            f.material_index = k_in
    project_uv(outer, ref, mat_body.name)
    bl.shade(outer, 30.0)
    flat_end_wall(outer)
    return outer, ref


def flat_end_wall(ob):
    """Flat shading on the planar rear end wall (its long fan triangles
    would otherwise pick up the rounded edge's normals)."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for f in bm.faces:
        if f.normal.x < -0.999 and f.calc_center_median().x < S.X_END + 0.01:
            f.smooth = False
            for e in f.edges:
                if any(g.normal.x > -0.999 for g in e.link_faces):
                    e.smooth = False
    bm.to_mesh(ob.data)
    bm.free()


# ---------------------------------------------------------------------------
# UV projection onto the reference skin
# ---------------------------------------------------------------------------

class SkinUV:
    """Nearest-point UV lookup on the unbroken reference skin."""

    def __init__(self, ref):
        me = ref.data
        me.calc_loop_triangles()
        mw = ref.matrix_world
        self.verts = [mw @ v.co for v in me.vertices]
        self.tris = [tuple(t.vertices) for t in me.loop_triangles]
        uvl = me.uv_layers["UVMap"].data
        self.tri_uv = [tuple(Vector(uvl[li].uv) for li in t.loops) for t in me.loop_triangles]
        self.bvh = BVHTree.FromPolygons(self.verts, self.tris)

    def uv(self, p):
        loc, nrm, i, dist = self.bvh.find_nearest(p)
        if i is None:
            return Vector((0.0, 0.0)), 1e9
        a, b, c = (self.verts[k] for k in self.tris[i])
        w = _bary(loc, a, b, c)
        ua, ub, uc = self.tri_uv[i]
        # rear end wall / skin seam: keep the triangle's own chart
        return ua * w[0] + ub * w[1] + uc * w[2], dist


def _bary(p, a, b, c):
    v0, v1, v2 = b - a, c - a, p - a
    d00, d01, d11 = v0.dot(v0), v0.dot(v1), v1.dot(v1)
    d20, d21 = v2.dot(v0), v2.dot(v1)
    den = d00 * d11 - d01 * d01
    if abs(den) < 1e-18:
        return (1.0, 0.0, 0.0)
    v = (d11 * d20 - d01 * d21) / den
    w = (d00 * d21 - d01 * d20) / den
    return (1 - v - w, v, w)


_SKIN = {}


def set_skin(ref):
    _SKIN["uv"] = SkinUV(ref)


def project_uv(ob, ref=None, mat_name=None, inset=0.0):
    """UV of every face in material `mat_name` (all faces if None) from the
    nearest point of the reference skin; a face's loops are evaluated at
    points pulled slightly towards the face centre (stable at seams)."""
    sk = SkinUV(ref) if ref is not None else _SKIN["uv"]
    me = ob.data
    mw = ob.matrix_world
    idx = None
    if mat_name is not None:
        idx = {i for i, m in enumerate(me.materials) if m is not None and m.name == mat_name}
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        if idx is not None and f.material_index not in idx:
            continue
        c = mw @ f.calc_center_median()
        uvs = []
        for l in f.loops:
            p = mw @ l.vert.co
            uv, _ = sk.uv(p + (c - p) * 0.02)
            uvs.append(uv)
        # a face straddling a chart seam (u or v jump): use its centre chart
        us = [u.x for u in uvs]
        vs = [u.y for u in uvs]
        if max(us) - min(us) > 0.05 or max(vs) - min(vs) > 0.12:
            uc, _ = sk.uv(c)
            uvs = [uc for _ in uvs]
        for l, uv in zip(f.loops, uvs):
            l[uvl].uv = uv
    bm.to_mesh(me)
    bm.free()
    return ob
