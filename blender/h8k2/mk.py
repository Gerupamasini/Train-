"""Object construction helpers shared by the H8K2 part modules."""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from geom import loft
from lib import bl


def to_object(name, bm, coll, mat=None, smooth_angle=None):
    me = bpy.data.meshes.new(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if mat is not None:
        me.materials.append(mat)
    if smooth_angle is not None:
        shade(ob, smooth_angle)
    return ob


def shade(ob, angle=35.0):
    me = ob.data
    for p in me.polygons:
        p.use_smooth = True
    try:
        me.set_sharp_from_angle(angle=math.radians(angle))
    except AttributeError:
        pass


def arc_uv(ring):
    a = np.asarray([tuple(p) for p in ring], float)
    seg = np.linalg.norm(np.diff(np.vstack([a, a[:1]]), axis=0), axis=1)
    L = np.concatenate([[0], np.cumsum(seg)])
    return L[:-1] / L[-1]


def solid_loft(name, coll, rings, mat=None, cap0="flat", cap1="flat", uv_rect=(0, 0, 1, 1),
               smooth=35.0, tip0=None, tip1=None, vparam=None):
    """Closed loft through rings (lists of Vector, equal length, closed loops).
    cap: 'flat' (ngon), 'fan' (to centroid, or tip0/tip1 point), None.
    UV: u along the loft, v around the ring, mapped into uv_rect (u0,v0,u1,v1)."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    u0, v0, u1, v1 = uv_rect
    n = len(rings)
    if vparam is None:
        vparam = np.linspace(0, 1, n)
    uvs = []
    for i, r in enumerate(rings):
        a = arc_uv(r)
        uvs.append([(u0 + (u1 - u0) * vparam[i], v0 + (v1 - v0) * float(x)) for x in a])
    grid = loft(bm, rings, closed_u=True, uv=uvs, uv_layer=uvl)
    for which, cap, tip in ((0, cap0, tip0), (-1, cap1, tip1)):
        ring = grid[which]
        uu = u0 if which == 0 else u1
        if cap == "flat":
            f = bm.faces.new(ring if which == -1 else list(reversed(ring)))
            for lp in f.loops:
                lp[uvl].uv = (uu, (v0 + v1) / 2)
        elif cap == "fan":
            c = Vector(tip) if tip is not None else sum((v.co for v in ring), Vector()) / len(ring)
            t = bm.verts.new(c)
            nu = len(ring)
            for j in range(nu):
                k = (j + 1) % nu
                tri = (ring[j], ring[k], t) if which == -1 else (ring[k], ring[j], t)
                f = bm.faces.new(tri)
                for lp in f.loops:
                    lp[uvl].uv = (uu, (v0 + v1) / 2)
    return to_object(name, bm, coll, mat, smooth)


def revolve_profile(name, coll, prof, axis_origin, axis_dir, mat=None, seg=48, smooth=35.0,
                    up=Vector((0, 0, 1)), sx=1.0, sy=1.0, uv_rect=(0, 0, 1, 1), closed=False):
    """Revolve a profile [(x_along_axis, r)] around an axis. Profile endpoints
    with r == 0 become poles. sx/sy scale the section (elliptic)."""
    d = Vector(axis_dir).normalized()
    e1 = up.cross(d)
    if e1.length < 1e-6:
        e1 = Vector((1, 0, 0))
    e1.normalize()
    e2 = d.cross(e1)
    o = Vector(axis_origin)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    rows = []
    L = np.concatenate([[0], np.cumsum([math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(prof[:-1], prof[1:])])])
    L = L / max(L[-1], 1e-9)
    for (x, r) in prof:
        if r <= 1e-7:
            rows.append([bm.verts.new(o + d * x)])
        else:
            row = []
            for j in range(seg):
                a = 2 * math.pi * j / seg
                row.append(bm.verts.new(o + d * x + e1 * (r * sx * math.cos(a)) + e2 * (r * sy * math.sin(a))))
            rows.append(row)
    u0, v0, u1, v1 = uv_rect
    pairs = list(range(len(rows) - 1))
    if closed:
        rows.append(rows[0])
        L = np.append(L, 1.0)
        pairs.append(len(rows) - 2)
    for i in pairs:
        A, B = rows[i], rows[i + 1]
        for j in range(seg):
            k = (j + 1) % seg
            ja, jb = j / seg, (j + 1) / seg
            if len(A) == 1 and len(B) == 1:
                continue
            if len(A) == 1:
                f = bm.faces.new((A[0], B[k], B[j]))
                co = [(L[i], (ja + jb) / 2), (L[i + 1], jb), (L[i + 1], ja)]
            elif len(B) == 1:
                f = bm.faces.new((A[j], A[k], B[0]))
                co = [(L[i], ja), (L[i], jb), (L[i + 1], (ja + jb) / 2)]
            else:
                f = bm.faces.new((A[j], A[k], B[k], B[j]))
                co = [(L[i], ja), (L[i], jb), (L[i + 1], jb), (L[i + 1], ja)]
            for lp, c in zip(f.loops, co):
                lp[uvl].uv = (u0 + (u1 - u0) * c[0], v0 + (v1 - v0) * c[1])
    # flat caps where the profile ends on a non-zero radius
    for which in (() if closed else (0, -1)):
        if len(rows[which]) > 1:
            ring = rows[which]
            bm.faces.new(list(reversed(ring)) if which == 0 else ring)
    return to_object(name, bm, coll, mat, smooth)


def frame_from(origin, xdir, ydir):
    """4x4 matrix with given origin and x/y axes (z = x cross y)."""
    x = Vector(xdir).normalized()
    y = Vector(ydir)
    y = (y - x * y.dot(x)).normalized()
    z = x.cross(y)
    M = Matrix.Identity(4)
    for i in range(3):
        M[i][0], M[i][1], M[i][2], M[i][3] = x[i], y[i], z[i], origin[i]
    return M


def tube(name, coll, pts, r, mat=None, seg=10, cap=True, smooth=40.0):
    """Swept circular tube along a polyline of Vectors."""
    pts = [Vector(p) for p in pts]
    rings = []
    prev_n = None
    for i, p in enumerate(pts):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == len(pts) - 1:
            t = pts[-1] - pts[-2]
        else:
            t = (pts[i + 1] - pts[i - 1])
        t.normalize()
        if prev_n is None:
            ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            n = ref - t * ref.dot(t)
        else:
            n = prev_n - t * prev_n.dot(t)
        n.normalize()
        prev_n = n
        b = t.cross(n)
        rr = r(i) if callable(r) else r
        rings.append([p + n * (rr * math.cos(2 * math.pi * j / seg)) + b * (rr * math.sin(2 * math.pi * j / seg))
                      for j in range(seg)])
    return solid_loft(name, coll, rings, mat, "flat" if cap else None, "flat" if cap else None, smooth=smooth)


def streamline_strut(name, coll, p0, p1, chord, thick, mat=None, chord_dir=Vector((0, -1, 0)), n=16):
    """Streamlined strut (symmetric section) from p0 to p1; chord along chord_dir
    (leading edge points that way)."""
    from geom import symmetric_airfoil
    p0, p1 = Vector(p0), Vector(p1)
    ax = (p1 - p0).normalized()
    c = Vector(chord_dir)
    c = (c - ax * c.dot(ax)).normalized()
    side = ax.cross(c)
    foil = symmetric_airfoil(n, t=thick / chord, te_thick=0.02)
    rings = []
    for p in (p0, p1):
        ring = []
        for x, z in foil:
            ring.append(p + c * (chord * (0.35 - x)) + side * (chord * z))
        rings.append(ring)
    return solid_loft(name, coll, rings, mat, "flat", "flat", smooth=60.0)


def boolean(target, cutters, op="DIFFERENCE"):
    """Boolean (MANIFOLD solver) with material transfer from the cutters, so
    recess walls and bottoms take the cutter's material. Cutters are deleted."""
    if not cutters:
        return target
    tmpc = bpy.data.collections.new("_cut_tmp")
    bpy.context.scene.collection.children.link(tmpc)
    for c in cutters:
        for uc in list(c.users_collection):
            uc.objects.unlink(c)
        tmpc.objects.link(c)
    m = target.modifiers.new("cut", "BOOLEAN")
    m.operation = op
    m.solver = "MANIFOLD"
    m.operand_type = "COLLECTION"
    m.collection = tmpc
    if hasattr(m, "material_mode"):
        m.material_mode = "TRANSFER"
    bl.apply_modifiers(target)
    for c in list(tmpc.objects):
        me = c.data
        bpy.data.objects.remove(c)
        if me is not None and me.users == 0:
            bpy.data.meshes.remove(me)
    bpy.data.collections.remove(tmpc)
    return target
