"""Windows, doors, cockpit glazing, turrets, blisters and guns.

Every opening is described in a 2-D parameter space and mapped onto the
analytic hull surface:
  side openings      (s, z)  -> y on the hull side
  windshield panes   (y, z)  -> s on the cockpit front slope
For each opening a cutter solid is built (from slightly outside the skin to a
given depth inside it) and, where glazed, a glass patch just below the skin.
"""
import math

import bmesh
import numpy as np
from mathutils import Vector

import spec as S
import hull as H
from geom import P
import mk

# ---------------------------------------------------------------------------
# surface mapping
# ---------------------------------------------------------------------------

_cache = {}


def _half(s):
    key = round(s, 4)
    h = _cache.get(key)
    if h is None:
        h = np.array(H.half_section(H.params(s), 40, 80, 60))
        _cache[key] = h
    return h


def side_y(s, z):
    """Half-width of the hull at (s, z) (outermost crossing)."""
    h = _half(s)
    y, zz = h[:, 0], h[:, 1]
    best = 0.0
    for i in range(len(h) - 1):
        z0, z1 = zz[i], zz[i + 1]
        if (z0 - z) * (z1 - z) <= 0 and abs(z1 - z0) > 1e-12:
            t = (z - z0) / (z1 - z0)
            best = max(best, y[i] + (y[i + 1] - y[i]) * t)
    return best


def side_point(s, z, sign, off=0.0):
    """Surface point on side `sign` (+1 port, -1 starboard) offset along the
    outward normal by `off`."""
    y = side_y(s, z)
    d = 0.01
    dy_dz = (side_y(s, z + d) - side_y(s, z - d)) / (2 * d)
    dy_ds = (side_y(s + d, z) - side_y(s - d, z)) / (2 * d)
    # surface F(s,z) = y ; normal ~ (−dy/ds, 1, −dy/dz) in (s, y, z)
    n = Vector((-dy_ds, 1.0, -dy_dz)).normalized()
    p = Vector((s, y, z)) + n * off
    return P(p.x, sign * p.y, p.z)


def roof_z(s, y):
    """z of the roof (upper part of the section) at half-width y."""
    h = _half(s)
    k = int(np.argmax(h[:, 0]))
    up = h[k:]
    ys, zs = up[::-1, 0], up[::-1, 1]       # y increasing
    if y >= ys[-1]:
        return zs[-1]
    return float(np.interp(y, ys, zs))


def _bottom_z(s, y):
    pr = H.params(s)
    t = min(max(y, 0.0) / pr["bc"], 1.0)
    return pr["zk"] + (pr["zc"] - pr["zk"]) * t ** pr["p"]


def bottom_point(s, y, sign, off=0.0):
    """Point on the hull bottom / raked chin face at (s, |y|), offset along the
    outward (downward-forward) normal."""
    z = _bottom_z(s, y)
    d = 0.004
    fs = (_bottom_z(s + d, y) - _bottom_z(s - d, y)) / (2 * d)
    fy = (_bottom_z(s, y + d) - _bottom_z(s, max(y - d, 0.0))) / (y + d - max(y - d, 0.0))
    n = Vector((fs, fy, -1.0)).normalized()
    p = Vector((s, y, z)) + n * off
    return P(p.x, sign * p.y, p.z)


def front_s(y, z, lo=3.80, hi=4.70):
    """Station on the cockpit front slope where the roof passes (y, z)."""
    for _ in range(30):
        m = 0.5 * (lo + hi)
        if roof_z(m, y) < z:
            lo = m
        else:
            hi = m
    return 0.5 * (lo + hi)


def front_point(y, z, sign, off=0.0):
    s = front_s(abs(y), z)
    d = 0.01
    ds_dy = (front_s(abs(y) + d, z) - front_s(max(abs(y) - d, 0.0), z)) / (2 * d)
    ds_dz = (front_s(abs(y), z + d) - front_s(abs(y), z - d)) / (2 * d)
    n = Vector((-1.0, ds_dy, ds_dz)).normalized()       # (s, y, z), outward = forward
    p = Vector((s, abs(y), z)) + n * off
    return P(p.x, sign * math.copysign(p.y, y) if y != 0 else sign * p.y, p.z)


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


def rpoly(pts, r, n=6):
    """Closed polygon with filleted corners (counter-clockwise or not)."""
    a = [np.asarray(p, float) for p in pts]
    out = []
    m = len(a)
    for i in range(m):
        p0, p1, p2 = a[i - 1], a[i], a[(i + 1) % m]
        u, v = p0 - p1, p2 - p1
        lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        u, v = u / lu, v / lv
        ang = math.acos(max(-1.0, min(1.0, float(u @ v))))
        d = min(r / math.tan(ang / 2), 0.45 * lu, 0.45 * lv)
        q0, q2 = p1 + u * d, p1 + v * d
        for k in range(n + 1):
            t = k / n
            # quadratic Bezier through the corner
            q = (1 - t) ** 2 * q0 + 2 * t * (1 - t) * p1 + t * t * q2
            out.append((float(q[0]), float(q[1])))
    return out


def oval(a0, a1, b0, b1, n=40):
    """Stadium with round ends at top and bottom (doors)."""
    return rrect(a0, a1, b0, b1, 0.5 * (a1 - a0) * 0.62, n)


def circle(a, b, r, n=28):
    return [(a + r * math.cos(2 * math.pi * i / n), b + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def teardrop(a0, a1, b0, b1, n=48):
    """Blunt (round) end at a0, pointed end at a1."""
    pts = []
    rb = 0.5 * (b1 - b0)
    cb = 0.5 * (b0 + b1)
    for i in range(n):
        t = 2 * math.pi * i / n
        x = math.cos(t)
        y = math.sin(t)
        # egg: x in [-1,1] mapped so that the blunt end is at a0
        u = (1 - x) / 2         # 0 at x=1 .. 1 at x=-1
        width = (1 - 0.55 * (1 - u)) if u < 1 else 1
        pts.append((a1 - (a1 - a0) * u, cb + rb * y * (0.45 + 0.55 * u ** 0.6)))
    return pts


def offset_outline(pts, d):
    """Offset a closed polygon by d (positive = outward for CCW)."""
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


def _patch(bm, outline, mapper, off, uvl=None, uv_of=None, flip=False):
    c = np.mean(np.asarray(outline), axis=0)
    rings = []
    for rho in RHOS:
        ring = []
        for (a, b) in outline:
            pa, pb = c[0] + rho * (a - c[0]), c[1] + rho * (b - c[1])
            ring.append((bm.verts.new(mapper(pa, pb, off)), (pa, pb)))
        rings.append(ring)
    cv = bm.verts.new(mapper(c[0], c[1], off))
    n = len(outline)
    faces = []
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            q = (r0[i][0], r0[j][0], r1[j][0], r1[i][0])
            faces.append(bm.faces.new(q if not flip else q[::-1]))
    last = rings[-1]
    for i in range(n):
        j = (i + 1) % n
        tri = (last[i][0], last[j][0], cv)
        faces.append(bm.faces.new(tri if not flip else tri[::-1]))
    return rings[0], faces


def opening_cutter(name, coll, outline, mapper, depth, out=0.06, mat_bottom=None):
    """Closed solid from `out` outside the skin to `depth` inside."""
    bm = bmesh.new()
    top, _ = _patch(bm, outline, mapper, out)
    bot, fb = _patch(bm, outline, mapper, -depth, flip=True)
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((top[i][0], bot[i][0], bot[j][0], top[j][0]))
    for f in fb:
        f.material_index = 1
    ob = mk.to_object(name, bm, coll)
    ob.data.materials.append(None)
    if mat_bottom is not None:
        ob.data.materials.append(mat_bottom)
    else:
        ob.data.materials.append(None)
    return ob


def band_cutter(name, coll, outline, mapper, width, depth, out=0.04):
    """Groove cutter following an outline (door seams)."""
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


def glass_patch(name, coll, outline, mapper, inset, mat, thick=0.0):
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    top, ft = _patch(bm, outline, mapper, -inset)
    if thick > 0:
        bot, fb = _patch(bm, outline, mapper, -inset - thick, flip=True)
        n = len(outline)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((top[i][0], bot[i][0], bot[j][0], top[j][0]))
    a = np.asarray(outline)
    lo, hi = a.min(0), a.max(0)
    for f in bm.faces:
        for lp in f.loops:
            co = lp.vert.co
            lp[uvl].uv = (0.5, 0.5)
    ob = mk.to_object(name, bm, coll, mat, 80.0)
    return ob


# ---------------------------------------------------------------------------
# mappers
# ---------------------------------------------------------------------------

def side_mapper(sign):
    return lambda s, z, off: side_point(s, z, sign, off)


def bottom_mapper(sign):
    return lambda s, y, off: bottom_point(s, y, sign, off)


def front_mapper(sign):
    return lambda y, z, off: front_point(y, z, sign, off)


def outline_of(w):
    if w["shape"] == "oval":
        return oval(w["s0"], w["s1"], w["z0"], w["z1"])
    if w["shape"] == "rect":
        return rrect(w["s0"], w["s1"], w["z0"], w["z1"], 0.008, 16)
    return rrect(w["s0"], w["s1"], w["z0"], w["z1"], w.get("r", 0.03))


def sides_of(w):
    return {"P": [+1], "S": [-1], "B": [+1, -1]}[w["side"]]


# ---------------------------------------------------------------------------
# builders
# ---------------------------------------------------------------------------

def side_openings(coll, mats, depth_win=0.05, depth_slot=0.03, game=True):
    """Returns (cutters, glass objects)."""
    cutters, glass = [], []
    k = 0
    for w in S.WINDOWS:
        for sign in sides_of(w):
            sx = "L" if sign > 0 else "R"
            mp = side_mapper(sign)
            ol = outline_of(w)
            k += 1
            if w["kind"] == "window":
                cutters.append(opening_cutter(f"cut_win{k}", coll, ol, mp, depth_win, mat_bottom=mats["interior"]))
                if game:
                    glass.append(glass_patch(f"Window_{k:02d}_{sx}_Glass", coll, ol, mp, 0.010, mats["glass"]))
            elif w["kind"] == "slot":
                cutters.append(opening_cutter(f"cut_slot{k}", coll, ol, mp, depth_slot, mat_bottom=mats["dark"]))
            elif w["kind"] == "door":
                cutters.append(band_cutter(f"cut_door{k}", coll, ol, mp, 0.014, 0.012))
                pt = w["port"]
                pc = circle(pt["s"], pt["z"], pt["r"])
                cutters.append(opening_cutter(f"cut_port{k}", coll, pc, mp, depth_win, mat_bottom=mats["interior"]))
                if game:
                    glass.append(glass_patch(f"DoorPort_{k:02d}_{sx}_Glass", coll, pc, mp, 0.010, mats["glass"]))
    return cutters, glass


def cockpit_panes():
    """[(kind, sign, outline)] kind: 'side' (s,z) or 'front' (y,z)."""
    C = S.COCKPIT
    panes = []
    for sign in (+1, -1):
        for (s0, s1) in C["lower"]:
            panes.append(("side", sign, rrect(s0, s1, C["sill_z1"] + 0.03, C["lower_top"], 0.025, 24)))
        for (s0, s1) in C["upper"]:
            zt = min(S.TOP(s0), S.TOP(s1))
            panes.append(("side", sign, rrect(s0, s1, C["lower_top"] + 0.07, zt - 0.09, 0.025, 24)))
        # raked side panel of the windscreen
        panes.append(("side", sign, rpoly(C["side_panel"], 0.03)))
        # windshield: two rows, three panes per side
        ys = [(0.04, 0.34), (0.40, 0.66), (0.72, 0.90)]
        for (y0, y1) in ys:
            for (z0, z1) in C["front_rows"]:
                panes.append(("front", sign, rrect(y0, y1, z0, z1, 0.02, 20)))
    return panes


# bomb-aimer's window on the raked chin: one wide window (~0.75 m) split by a
# mullion on the keel line (Kanoya head-on photo); (s, |y|) corners per pane
CHIN_WINDOWS = [((0.27, 0.035), (0.55, 0.035), (0.55, 0.38), (0.27, 0.34))]


def chin_windows(coll, mats, depth=0.04, game=True):
    """Bomb-aimer's window on the raked chin under the bow cap (two panes)."""
    cutters, glass = [], []
    for k, poly in enumerate(CHIN_WINDOWS):
        ol = rpoly(poly, 0.03)
        for sign, sx in ((1, "L"), (-1, "R")):
            mp = bottom_mapper(sign)
            cutters.append(opening_cutter(f"cut_chin{k}{sx}", coll, ol, mp, depth, mat_bottom=mats["interior"]))
            if game:
                glass.append(glass_patch(f"ChinWindow_{k}_{sx}_Glass", coll, ol, mp, 0.008, mats["glass"]))
    return cutters, glass


def cockpit(coll, mats, depth=0.06, game=True):
    cutters, glass = [], []
    for i, (kind, sign, ol) in enumerate(cockpit_panes()):
        mp = side_mapper(sign) if kind == "side" else front_mapper(sign)
        if kind == "front" and sign < 0:
            ol = [(a, b) for a, b in ol]
        cutters.append(opening_cutter(f"cut_ck{i}", coll, ol, mp, depth, mat_bottom=mats["interior"]))
        if game:
            glass.append(glass_patch(f"Cockpit_Pane{i:02d}_Glass", coll, ol, mp, 0.008, mats["glass"]))
    return cutters, glass


# ---------------------------------------------------------------------------
# turrets, blisters, domes
# ---------------------------------------------------------------------------

def sphere_rings(c, r, n_lat=14, n_lon=32, lat0=-90, lat1=90, axis="Y", sx=1.0, sy=1.0, sz=1.0):
    rings = []
    for i in range(n_lat + 1):
        la = math.radians(lat0 + (lat1 - lat0) * i / n_lat)
        ring = []
        for j in range(n_lon):
            lo = 2 * math.pi * j / n_lon
            x = r * math.cos(la) * math.cos(lo)
            z = r * math.cos(la) * math.sin(lo)
            yy = r * math.sin(la)
            if axis == "Y":       # pole along -Y (forward)
                ring.append(c + Vector((x * sx, -yy * sy, z * sz)))
            else:                 # pole along +Z
                ring.append(c + Vector((x * sx, z * sy, yy * sz)))
        rings.append(ring)
    return rings


def dome(name, coll, c, r, mat, axis="Y", lat0=-90, lat1=90, sx=1, sy=1, sz=1):
    rings = sphere_rings(c, r, 16, 40, lat0 + 0.5, lat1 - 0.5, axis, sx, sy, sz)
    pole0 = c + (Vector((0, -r * sy * math.sin(math.radians(lat0)), 0)) if axis == "Y" else Vector((0, 0, r * sz * math.sin(math.radians(lat0)))))
    pole1 = c + (Vector((0, -r * sy * math.sin(math.radians(lat1)), 0)) if axis == "Y" else Vector((0, 0, r * sz * math.sin(math.radians(lat1)))))
    return mk.solid_loft(name, coll, rings, mat, cap0="fan" if lat0 <= -89 else "flat",
                         cap1="fan" if lat1 >= 89 else "flat", tip0=pole0 if lat0 <= -89 else None,
                         tip1=pole1 if lat1 >= 89 else None, smooth=60.0)


def frame_arc(name, coll, pts, mat, r=0.018):
    return mk.tube(name, coll, pts, r, mat, seg=8)


def section_frames(name, coll, ob, planes, mat, r=0.02, skip_normals=(), step=0.03):
    """Glazing bars: tubes along the intersections of mesh `ob` with planes
    [(point, normal), ...].  Cut edges lying on faces whose normal is close to
    one of `skip_normals` (internal caps of a boolean part) are dropped."""
    out = []
    skip = [Vector(n).normalized() for n in skip_normals]
    for k, (co, no) in enumerate(planes):
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.transform(ob.matrix_world)
        res = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-5,
                                     plane_co=Vector(co), plane_no=Vector(no))
        bm.normal_update()
        cut = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)
               and not any(f.normal.dot(n) > 0.9 for f in e.link_faces for n in skip)]
        adj = {}
        for e in cut:
            a, b = e.verts
            adj.setdefault(a, []).append(b)
            adj.setdefault(b, []).append(a)
        seen = set()
        starts = [v for v, l in adj.items() if len(l) == 1] + list(adj)
        j = 0
        for v0 in starts:
            if v0 in seen:
                continue
            chain, cur = [v0], v0
            seen.add(v0)
            while True:
                nxt = [w for w in adj[cur] if w not in seen]
                if not nxt:
                    break
                cur = nxt[0]
                seen.add(cur)
                chain.append(cur)
            closed = len(chain) > 3 and chain[0] in adj[chain[-1]]
            pts = [v.co + v.normal * (0.6 * r) for v in chain]
            if closed:
                pts.append(pts[0])
            # resample to an even spacing (bisect leaves very short edges)
            res_pts = [pts[0]]
            for p in pts[1:]:
                if (p - res_pts[-1]).length >= step:
                    res_pts.append(p)
            if (pts[-1] - res_pts[-1]).length > 1e-4:
                if len(res_pts) > 1 and (pts[-1] - res_pts[-1]).length < 0.3 * step:
                    res_pts[-1] = pts[-1]
                else:
                    res_pts.append(pts[-1])
            if len(res_pts) >= 2 and sum((res_pts[i + 1] - res_pts[i]).length for i in range(len(res_pts) - 1)) > 0.05:
                out.append(mk.tube(f"{name}{k}_{j}", coll, res_pts, r, mat, seg=8))
                j += 1
        bm.free()
    return out


def _cap_geom():
    B = S.BOW_TURRET
    sr = S.S_RING
    zb, zf, zt = B["z_bottom"], B["z_front"], S.TOP(sr)
    d0, db = sr - B["s_front"], B["depth_bottom"]
    return sr, zb, zf, zt, d0, db


def cap_point(phi, psi, off=0.0, back=0.0):
    """Bow cap surface. phi in [-pi/2, pi/2]: side-profile angle (bottom ->
    front -> top); psi in [0, pi]: plan angle (port ring -> nose -> starboard
    ring). back: shift of the ring plane (s) for the solid's rear face."""
    sr, zb, zf, zt, d0, db = _cap_geom()
    if phi >= 0:
        z = zf + (zt - zf) * math.sin(phi)
        d = d0 * math.cos(phi)
    else:
        z = zf + (zf - zb) * math.sin(phi)
        d = db + (d0 - db) * math.cos(phi)
    w = H.ring_halfwidth(min(z, zt - 1e-4))
    s = sr - back - d * math.sin(psi)
    y = w * math.cos(psi)
    p = Vector((s, y, z))
    if off:
        e = 1e-3
        a = Vector(_cap_raw(phi + e, psi)) - Vector(_cap_raw(phi - e, psi))
        b = Vector(_cap_raw(phi, psi + e)) - Vector(_cap_raw(phi, psi - e))
        n = a.cross(b)
        if n.length > 1e-9:
            n.normalize()
            if n.dot(Vector((-math.sin(psi), math.cos(psi), 0.3 * math.sin(phi)))) < 0:
                n = -n
            p = p + n * off
    return P(p.x, p.y, p.z)


def _cap_raw(phi, psi):
    sr, zb, zf, zt, d0, db = _cap_geom()
    phi = max(-math.pi / 2, min(math.pi / 2, phi))
    if phi >= 0:
        z = zf + (zt - zf) * math.sin(phi)
        d = d0 * math.cos(phi)
    else:
        z = zf + (zf - zb) * math.sin(phi)
        d = db + (d0 - db) * math.cos(phi)
    w = H.ring_halfwidth(min(z, zt - 1e-4))
    return (sr - d * math.sin(psi), w * math.cos(psi), z)


def bow_cap_solid(name, coll, mat, mat_back, back=0.004, lift=0.002, n_phi=28, n_psi=36):
    """Closed glazed cap: curved shell + flat bottom + flat rear face."""
    sr, zb, zf, zt, d0, db = _cap_geom()
    bm = bmesh.new()
    phis = [-math.pi / 2 + math.pi * k / (n_phi - 1) for k in range(n_phi)]
    psis = [math.pi * j / (n_psi - 1) for j in range(n_psi)]
    rows = []
    for phi in phis[:-1]:
        row = []
        for j, psi in enumerate(psis):
            # only the ring columns move with `back` (print: overlap into the hull)
            v = cap_point(phi, psi, back=back if j in (0, n_psi - 1) else 0.004)
            if phi <= -math.pi / 2 + 1e-9:
                v.z += lift
            row.append(bm.verts.new(v))
        rows.append(row)
    pole = bm.verts.new(P(sr - back, 0.0, zt))
    for r0, r1 in zip(rows[:-1], rows[1:]):
        for j in range(n_psi - 1):
            bm.faces.new((r0[j], r0[j + 1], r1[j + 1], r1[j]))
    last = rows[-1]
    for j in range(n_psi - 1):
        bm.faces.new((last[j], last[j + 1], pole))
    fb = bm.faces.new(list(reversed(rows[0])))
    back_loop = [r[0] for r in rows] + [pole] + [r[-1] for r in reversed(rows)]
    fr = bm.faces.new(back_loop)
    fr.material_index = 1
    ob = mk.to_object(name, bm, coll, mat, 60.0)
    ob.data.materials.append(mat_back)
    return ob


def bow_turret(coll, mats, game=True):
    """Glazed bow cap of the restored No.426: a deep rounded cap on a flat
    bottom, with a ring frame, a horizontal band at the front-most height,
    ribs in the upper half and crossed diagonals in the lower half; 20 mm
    cannon through the front."""
    B = S.BOW_TURRET
    sr, zb, zf, zt, d0, db = _cap_geom()
    objs = []
    if game:
        objs.append(bow_cap_solid("BowTurret_Glass", coll, mats["glass"], mats["interior"]))
    else:
        objs.append(bow_cap_solid("BowTurret_Glass", coll, mats["glass"], mats["interior"], back=-0.03,
                                  lift=-0.03))
    fr = mats["frame"]
    hp = math.pi / 2

    def curve(f, n=40):
        return [f(k / (n - 1)) for k in range(n)]

    # ring frame along the bulkhead and the bottom edge
    objs.append(frame_arc("BowTurret_FrameRing", coll,
                          curve(lambda t: cap_point(-hp + 2 * hp * t, 0.0, 0.012)) +
                          curve(lambda t: cap_point(hp - 2 * hp * t, math.pi, 0.012))[1:], fr, 0.03))
    objs.append(frame_arc("BowTurret_FrameBase", coll,
                          curve(lambda t: cap_point(-hp + 0.02, math.pi * t, 0.012)), fr, 0.026))
    # horizontal band at the front-most height and one in the upper half
    for k, ph in enumerate((0.0, 0.85)):
        objs.append(frame_arc(f"BowTurret_FrameBand{k}", coll,
                              curve(lambda t, ph=ph: cap_point(ph, 0.04 + (math.pi - 0.08) * t, 0.010)),
                              fr, 0.024 if k == 0 else 0.018))
    # upper ribs
    for k, ps in enumerate((hp - 0.55, hp, hp + 0.55)):
        objs.append(frame_arc(f"BowTurret_FrameRib{k}", coll,
                              curve(lambda t, ps=ps: cap_point(0.0 + (hp - 0.06) * t, ps, 0.010), 24),
                              fr, 0.016))
    # crossed diagonals in the lower half, each side
    for sx, flip in (("L", False), ("R", True)):
        for k, (a, b) in enumerate((((-0.12, 0.10), (-1.35, 1.05)), ((-1.35, 0.12), (-0.12, 1.05)))):
            def f(t, a=a, b=b, flip=flip):
                ph = a[0] + (b[0] - a[0]) * t
                ps = a[1] + (b[1] - a[1]) * t
                return cap_point(ph, math.pi - ps if flip else ps, 0.010)
            objs.append(frame_arc(f"BowTurret_FrameDiag_{sx}{k}", coll, curve(f, 24), fr, 0.016))
    # 20 mm cannon through the front
    gz = B["gun_z"]
    base = P(sr - d0 + 0.25, 0, gz)
    objs.append(gun("BowTurret_Gun", coll, base, Vector((0, -1, -0.04)), 1.15, mats))
    return objs, []


def dorsal_turret(coll, mats):
    D = S.DORSAL_TURRET
    s = D["s"]
    zt = S.TOP(s)
    c = P(s, 0, zt + D["ring_h"] - 0.02)
    r = D["r"]
    objs = []
    ring = mk.revolve_profile("DorsalTurret_Ring", coll,
                              [(-0.30, 0.0), (-0.30, r + 0.06), (D["ring_h"], r + 0.05), (D["ring_h"], 0.0)],
                              P(s, 0, zt - 0.02 - D["ring_h"]), Vector((0, 0, 1)), mats["skin"], seg=48,
                              up=Vector((0, 1, 0)))
    objs.append(ring)
    objs.append(dome("DorsalTurret_Glass", coll, c, r, mats["glass"], axis="Z", lat0=0, lat1=90, sz=0.82))
    for k, la in enumerate((30, 58)):
        rr = (r + 0.004) * math.cos(math.radians(la))
        zz = (r + 0.004) * math.sin(math.radians(la)) * 0.82
        objs.append(frame_arc(f"DorsalTurret_FrameRing{k}", coll,
                              [c + Vector((rr * math.cos(t), rr * math.sin(t), zz)) for t in np.linspace(0, 2 * math.pi, 41)],
                              mats["frame"]))
    for k, lo in enumerate(np.linspace(0, 2 * math.pi, 7)[:-1]):
        pts = []
        for la in np.linspace(0, 86, 12):
            rr = (r + 0.004) * math.cos(math.radians(la))
            pts.append(c + Vector((rr * math.cos(lo), rr * math.sin(lo), (r + 0.004) * math.sin(math.radians(la)) * 0.82)))
        objs.append(frame_arc(f"DorsalTurret_FrameRib{k}", coll, pts, mats["frame"]))
    # gun slot cover and 20 mm cannon pointing aft and up
    objs.append(gun("DorsalTurret_Gun", coll, c + Vector((0, 0.1, 0.22)), Vector((0, 1, 0.35)), 1.25, mats))
    return objs, []


def tail_turret(coll, mats):
    T = S.TAIL_TURRET
    s0, s1 = T["s0"] - 0.02, T["s1"]
    h_end = np.array(H.half_section(H.params(S.S_HULL_END, "tail"), 18, 26, 22))
    zc = 0.5 * (h_end[:, 1].min() + h_end[:, 1].max())
    # the glazing starts level with the bottom of the lower tail window
    # (Kanoya tail photo); two rows of panes split at the window gap
    glass_z0 = T["glass_z0"]
    rings, rings_g = [], []
    n = 14
    for i in range(n + 1):
        t = i / n
        s = s0 + (s1 - s0) * t
        k = math.sqrt(max(0.0, 1 - t ** 2.2))
        ring = []
        for y, z in list(h_end) + [(-y, z) for y, z in reversed(h_end[1:-1])]:
            zz = zc + (z - zc) * (0.25 + 0.75 * k) if z < zc else zc + (z - zc) * (0.15 + 0.85 * k ** 0.7)
            ring.append(P(s, y * (0.35 + 0.65 * k ** 0.8), zz))
        rings.append(ring)
    body = mk.solid_loft("TailTurret", coll, rings, mats["skin"], cap0="flat", cap1="fan", smooth=40.0)
    # glass: separate the upper part with a box intersection
    from lib import bl
    import airframe as A
    g = bl.duplicate(body, "TailTurret_Glass")
    bl.boolean(g, [A.side_prism("c_tt_g", coll, [(s0 + 0.03, glass_z0), (s1 + 0.3, glass_z0), (s1 + 0.3, 6.0), (s0 + 0.03, 6.0)])],
               "INTERSECT")
    bl.boolean(body, [A.side_prism("c_tt_b", coll, [(s0 + 0.03, glass_z0), (s1 + 0.3, glass_z0), (s1 + 0.3, 6.0), (s0 + 0.03, 6.0)])],
               "DIFFERENCE")
    g.data.materials.clear()
    g.data.materials.append(mats["glass"])
    objs = [body, g]
    # frames: sill, mid-height bar, forward arch and the two corner bars that run
    # over the roof and down the aft face
    planes = [(P(0, 0, glass_z0 + 0.02), (0, 0, 1)), (P(0, 0, T["glass_zm"]), (0, 0, 1)),
              (P(s0 + 0.06, 0, 0), (0, 1, 0))]
    planes += [(P(0, sg * T["corner_y"], 0), (1, 0, 0)) for sg in (1, -1)]
    objs += section_frames("TailTurret_Frame", coll, g, planes, mats["frame"], r=0.02,
                           skip_normals=((0, -1, 0), (0, 0, -1)))
    objs.append(gun("TailTurret_Gun", coll, P(s1 - 0.1, 0, 4.45), Vector((0, 1, 0.12)), 1.25, mats))
    # tail lights
    for sx, yy in (("L", 0.18), ("R", -0.18)):
        objs.append(mk.revolve_profile(f"TailLight_{sx}", coll, [(0, 0), (0, 0.035), (0.06, 0.035), (0.09, 0.0)],
                                       P(S.S_HULL_END - 0.02, yy, 3.42), Vector((0, 1, 0)), mats["white"], seg=12))
    return objs, []


def blisters(coll, mats):
    """Side gun positions: glazed bulge forward + flush sliding hatch aft."""
    B = S.BLISTER
    objs, cutters = [], []
    for sign in (+1, -1):
        sx = "L" if sign > 0 else "R"
        mp = side_mapper(sign)
        ol = teardrop(B["s0"], B["s1"], B["z0"], B["z1"])
        cutters.append(band_cutter(f"cut_blister{sx}", coll, ol, mp, 0.016, 0.012))
        cutters.append(opening_cutter(f"cut_blhatch{sx}", coll,
                                      offset_outline(ol, -0.035), mp, 0.03, mat_bottom=mats["interior"]))
        objs.append(glass_patch(f"Blister_Hatch_{sx}_Glass", coll, offset_outline(ol, -0.035), mp, 0.012,
                                mats["glass"]))
        # glazed bulge over the front 45 %
        sm = B["s0"] + 0.45 * (B["s1"] - B["s0"])
        zc = 0.5 * (B["z0"] + B["z1"])
        rings = []
        for i in range(13):
            t = i / 12
            s = B["s0"] + 0.03 + (sm - B["s0"] - 0.03) * (1 - math.cos(0.5 * math.pi * t))
            half_h = 0.5 * (B["z1"] - B["z0"] - 0.08) * math.sqrt(max(0.0, 1 - (1 - t) ** 2)) + 0.003
            bulge = 0.22 * math.sqrt(max(0.0, 1 - (1 - t) ** 2))
            ring = []
            for j in range(28):
                a = 2 * math.pi * j / 28
                z = zc + half_h * math.sin(a)
                o = max(0.0, math.cos(a)) * bulge - 0.06
                ring.append(side_point(s, z, sign, o) if True else None)
            rings.append(ring)
        # close the aft end flat (sits against the hatch frame)
        objs.append(mk.solid_loft(f"Blister_{sx}_Glass", coll, rings, mats["glass"], cap0="fan", cap1="flat", smooth=60))
        objs.append(frame_arc(f"Blister_{sx}_Frame", coll,
                              [side_point(B["s0"] + 0.03 + (sm - B["s0"] - 0.03) * (1 - math.cos(0.5 * math.pi * i / 10)),
                                          zc, sign, 0.22 * math.sqrt(max(0.0, 1 - (1 - i / 10) ** 2)) - 0.055)
                               for i in range(11)], mats["frame"], 0.016))
        # gun ring mount and cannon
        gp = side_point(sm + 0.30, zc, sign, 0.02)
        objs.append(gun(f"Blister_{sx}_Gun", coll, gp, Vector((sign * 1.0, -0.2, 0.15)), 1.15, mats))
    return objs, cutters


def astrodome(coll, mats):
    A = S.ASTRODOME
    s = A["s"]
    # base sunk 4.5 cm so the dome meets the curved deck on a clean line
    # (at 3 cm its rim ring touched the deck along an edge: non-manifold union)
    c = P(s, 0, S.TOP(s) - 0.045)
    objs = [dome("Astrodome_Glass", coll, c, A["r"], mats["glass"], axis="Z", lat0=0, lat1=90, sz=0.95)]
    # base ring as a closed torus (a tube along a closed polyline would leave
    # two coincident end caps, which breaks the print union)
    ring = [(0.025 * math.cos(a), A["r"] + 0.01 + 0.025 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 11)[:-1]]
    objs.append(mk.revolve_profile("Astrodome_Frame", coll, ring, c + Vector((0, 0, 0.065)), Vector((0, 0, 1)),
                                   mats["frame"], seg=40, closed=True, smooth=60.0))
    return objs


def gun(name, coll, base, direction, length, mats):
    d = Vector(direction).normalized()
    prof = [(0.0, 0.0), (0.0, 0.05), (0.35, 0.045), (0.40, 0.03), (length - 0.12, 0.022),
            (length - 0.11, 0.032), (length, 0.030), (length, 0.0)]
    return mk.revolve_profile(name, coll, prof, base, d, mats["gun"], seg=14, smooth=50.0)


def build_turrets(coll, mats, game=True):
    objs, cutters = [], []
    o, c = bow_turret(coll, mats, game)
    objs += o
    cutters += c
    for f in (dorsal_turret, tail_turret, blisters):
        o, c = f(coll, mats)
        objs += o
        cutters += c
    objs += astrodome(coll, mats)
    c, g = chin_windows(coll, mats, game=game)
    cutters += c
    objs += g
    return objs, cutters
