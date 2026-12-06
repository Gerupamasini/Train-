"""Windows, doors, gun positions and guns of the H6K5 (the cockpit canopy is
a separate part, see canopy.py).

Every opening is described in a 2-D parameter space and mapped onto the
analytic hull surface:
  side openings      (s, z)  -> y on the hull side
  deck openings      (s, y)  -> z on the deck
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


def outline_of(w):
    if w["shape"] == "circle":
        return circle(w["s"], w["z"], w["r"])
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
                pc = rrect(pt["s0"], pt["s1"], pt["z0"], pt["z1"], 0.025)
                cutters.append(opening_cutter(f"cut_port{k}", coll, pc, mp, depth_win, mat_bottom=mats["interior"]))
                if game:
                    glass.append(glass_patch(f"DoorPort_{k:02d}_{sx}_Glass", coll, pc, mp, 0.010, mats["glass"]))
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


def gun(name, coll, base, direction, length, mats):
    d = Vector(direction).normalized()
    prof = [(0.0, 0.0), (0.0, 0.05), (0.35, 0.045), (0.40, 0.03), (length - 0.12, 0.022),
            (length - 0.11, 0.032), (length, 0.030), (length, 0.0)]
    return mk.revolve_profile(name, coll, prof, base, d, mats["gun"], seg=14, smooth=50.0)




# ---------------------------------------------------------------------------
# deck mapping (s, |y|) -> point on the roof superellipse
# ---------------------------------------------------------------------------

def deck_point(s, y, sign=1, off=0.0):
    z = H.roof_z(s, abs(y))
    d = 0.004
    dzs = (H.roof_z(s + d, abs(y)) - H.roof_z(s - d, abs(y))) / (2 * d)
    y0, y1 = max(abs(y) - d, 0.0), abs(y) + d
    dzy = (H.roof_z(s, y1) - H.roof_z(s, y0)) / (y1 - y0)
    n = Vector((-dzs, -dzy if y >= 0 else dzy, 1.0)).normalized()
    p = Vector((s, y, z)) + n * off
    return P(p.x, sign * p.y, p.z)


def deck_mapper():
    return lambda s, y, off: deck_point(s, y, 1, off)


# ---------------------------------------------------------------------------
# guns
# ---------------------------------------------------------------------------

def mg77(name, coll, base, direction, mats, up=Vector((0, 0, 1))):
    """Type 92 7.7 mm flexible machine gun (Lewis pattern): receiver, barrel
    in a slim jacket with a muzzle cone, pan magazine on top, spade grip."""
    d = Vector(direction).normalized()
    side = d.cross(up).normalized()
    u = side.cross(d).normalized()
    objs = []
    prof = [(0.0, 0.0), (0.0, 0.035), (0.30, 0.035), (0.31, 0.028), (0.62, 0.024), (0.64, 0.016),
            (0.86, 0.011), (0.87, 0.016), (0.90, 0.016), (0.90, 0.0)]
    objs.append(mk.revolve_profile(name, coll, prof, base, d, mats["gun"], seg=12, smooth=50.0))
    drum = [(0.0, 0.0), (0.0, 0.135), (0.012, 0.145), (0.048, 0.145), (0.06, 0.135), (0.06, 0.0)]
    objs.append(mk.revolve_profile(name + "_Mag", coll, drum, base + d * 0.16 + u * 0.035, u, mats["gun"],
                                   seg=24, smooth=40.0))
    objs.append(mk.tube(name + "_Grip", coll, [base - d * 0.02, base - d * 0.10 - u * 0.04,
                                                base - d * 0.12 - u * 0.12], 0.013, mats["gun"], seg=8))
    return objs


def cannon20(name, coll, base, direction, mats, up=Vector((0, 0, 1))):
    """Type 99 Mk 1 20 mm cannon: receiver, long barrel, drum magazine."""
    d = Vector(direction).normalized()
    side = d.cross(up).normalized()
    u = side.cross(d).normalized()
    prof = [(0.0, 0.0), (0.0, 0.055), (0.42, 0.055), (0.45, 0.034), (0.60, 0.030), (1.10, 0.024),
            (1.12, 0.032), (1.24, 0.032), (1.26, 0.020), (1.30, 0.020), (1.30, 0.0)]
    objs = [mk.revolve_profile(name, coll, prof, base, d, mats["gun"], seg=14, smooth=50.0)]
    drum = [(0.0, 0.0), (0.0, 0.15), (0.015, 0.165), (0.105, 0.165), (0.12, 0.15), (0.12, 0.0)]
    objs.append(mk.revolve_profile(name + "_Mag", coll, drum, base + d * 0.18 - side * 0.06 + u * 0.02,
                                   side, mats["gun"], seg=24, smooth=40.0))
    return objs


# ---------------------------------------------------------------------------
# bow
# ---------------------------------------------------------------------------

def bow_details(coll, mats):
    """Hatch on the bow deck (the H6K4's gun position, a mooring hatch on the
    H6K5), mooring bollard, stem light."""
    objs, cutters = [], []
    B = S.BOW_HATCH
    ol = rrect(B["s0"], B["s1"], -B["half"], B["half"], 0.06)
    mp = lambda s, y, off: deck_point(s, y, 1, off)
    cutters.append(band_cutter("cut_bowhatch", coll, ol, mp, 0.016, 0.012))
    # hinges on the forward edge
    for yy in (-0.22, 0.22):
        p = deck_point(B["s0"] + 0.03, yy, 1, 0.012)
        objs.append(mk.revolve_profile(f"BowHatch_Hinge{'L' if yy > 0 else 'R'}", coll,
                                       [(-0.05, 0.0), (-0.05, 0.016), (0.05, 0.016), (0.05, 0.0)],
                                       p, Vector((1, 0, 0)), mats["metal"], seg=10))
    # mooring bollard and fairlead on the bow deck
    p = deck_point(0.95, 0.0, 1, -0.03)
    objs.append(mk.revolve_profile("Bollard", coll, [(0.0, 0.0), (0.0, 0.05), (0.10, 0.045), (0.11, 0.065),
                                                     (0.13, 0.065), (0.14, 0.0)],
                                   p, Vector((0, 0, 1)), mats["metal"], seg=16))
    L = S.BOW_LIGHT
    c = P(L["s"] + 0.02, 0.0, L["z"] - 0.02)
    objs.append(dome("BowLight_Glass", coll, c, L["r"], mats["glass"], axis="Y", lat0=0, lat1=90))
    return objs, cutters


# ---------------------------------------------------------------------------
# beam blisters
# ---------------------------------------------------------------------------

def blister_shape(B, t):
    """(half height, bulge) of the blister at fraction t (0 = round front)."""
    hh = 0.5 * (B["z1"] - B["z0"])
    if t < 0.35:
        k = math.sqrt(max(0.0, 1 - ((0.35 - t) / 0.35) ** 2))
    else:
        k = 1 - ((t - 0.35) / 0.65) ** 1.6
    return hh * max(k, 0.0), 0.26 * max(k, 0.0) ** 0.8


def blisters(coll, mats, game=True):
    """Teardrop beam blisters, round end forward, with a horizontal and two
    vertical frames (three-view); 7.7 mm gun through the aft opening."""
    objs, cutters = [], []
    for B in S.BLISTERS:
        sign = B["side"]
        sx = "L" if sign > 0 else "R"
        mp = side_mapper(sign)
        zc = 0.5 * (B["z0"] + B["z1"])
        ol = teardrop(B["s0"], B["s1"], B["z0"], B["z1"])
        if game:
            cutters.append(opening_cutter(f"cut_blister{sx}", coll, offset_outline(ol, -0.03), mp, 0.06,
                                          mat_bottom=mats["interior"]))
        rings = []
        ts = [0.004 + 0.992 * (1 - math.cos(0.5 * math.pi * i / 10)) * 0.35 for i in range(11)] + \
            list(np.linspace(0.37, 0.996, 14))
        for t in ts:
            s = B["s0"] + (B["s1"] - B["s0"]) * t
            hh, bulge = blister_shape(B, t)
            hh = max(hh, 0.004)
            ring = []
            for j in range(32):
                a = 2 * math.pi * j / 32
                z = zc + hh * math.sin(a)
                o = max(0.0, math.cos(a)) ** 0.7 * bulge - 0.05
                ring.append(side_point(s, z, sign, o))
            rings.append(ring)
        tip0 = side_point(B["s0"] - 0.005, zc, sign, -0.05)
        tip1 = side_point(B["s1"] + 0.005, zc, sign, -0.05)
        objs.append(mk.solid_loft(f"Blister_{sx}_Glass", coll, rings, mats["glass"], cap0="fan", cap1="fan",
                                  tip0=tip0, tip1=tip1, smooth=60))
        # frames: rim, horizontal bar and two hoops
        rim = [side_point(s, z, sign, 0.004) for s, z in offset_outline(ol, 0.01)]
        objs.append(frame_arc(f"Blister_{sx}_FrameRim", coll, rim + [rim[0]], mats["frame"], 0.02))
        mid = []
        for t in np.linspace(0.01, 0.97, 24):
            s = B["s0"] + (B["s1"] - B["s0"]) * t
            mid.append(side_point(s, zc, sign, blister_shape(B, t)[1] - 0.05 + 0.012))
        objs.append(frame_arc(f"Blister_{sx}_FrameMid", coll, mid, mats["frame"], 0.014))
        for k, t in enumerate((0.30, 0.62)):
            s = B["s0"] + (B["s1"] - B["s0"]) * t
            hh, bulge = blister_shape(B, t)
            pts = [side_point(s, zc + hh * math.sin(a), sign, max(0.0, math.cos(a)) ** 0.7 * bulge - 0.05 + 0.012)
                   for a in np.linspace(-math.pi / 2 + 0.05, math.pi / 2 - 0.05, 16)]
            objs.append(frame_arc(f"Blister_{sx}_FrameHoop{k}", coll, pts, mats["frame"], 0.014))
        # gun: muzzle through the aft (open) end, pointing out and aft
        gp = side_point(B["s0"] + 0.55 * (B["s1"] - B["s0"]), zc + 0.05, sign, -0.25)
        objs += mg77(f"Blister_{sx}_Gun", coll, gp, Vector((sign * 0.85, 0.45, 0.10)), mats)
    return objs, cutters


# ---------------------------------------------------------------------------
# forward turret (H6K5) and open dorsal position
# ---------------------------------------------------------------------------

def forward_turret(coll, mats):
    T = S.FWD_TURRET
    s, r = T["s"], T["r"]
    zt = S.TOP(s)
    base = P(s, 0, zt - 0.10)
    objs = [mk.revolve_profile("FwdTurret_Ring", coll,
                               [(0.0, 0.0), (0.0, r + 0.07), (0.16, r + 0.05), (0.18, r + 0.01), (0.18, 0.0)],
                               base, Vector((0, 0, 1)), mats["skin"], seg=48, up=Vector((0, 1, 0)))]
    c = P(s, 0, zt + 0.07)
    sz = (T["h"] - 0.07) / r
    objs.append(dome("FwdTurret_Glass", coll, c, r, mats["glass"], axis="Z", lat0=0, lat1=90, sz=sz))
    for k, la in enumerate((0.0, 38.0)):
        rr = (r + 0.006) * math.cos(math.radians(la))
        zz = (r + 0.006) * math.sin(math.radians(la)) * sz
        objs.append(frame_arc(f"FwdTurret_FrameRing{k}", coll,
                              [c + Vector((rr * math.cos(t), rr * math.sin(t), zz)) for t in np.linspace(0, 2 * math.pi, 49)],
                              mats["frame"], 0.02 if k == 0 else 0.015))
    for k, lo in enumerate(np.linspace(0, 2 * math.pi, 9)[:-1]):
        if abs(math.sin(lo) + 1) < 0.2:
            continue                       # gun slot on the front
        pts = []
        for la in np.linspace(0, 84, 12):
            rr = (r + 0.006) * math.cos(math.radians(la))
            pts.append(c + Vector((rr * math.cos(lo), rr * math.sin(lo), (r + 0.006) * math.sin(math.radians(la)) * sz)))
        objs.append(frame_arc(f"FwdTurret_FrameRib{k}", coll, pts, mats["frame"], 0.014))
    objs += mg77("FwdTurret_Gun", coll, c + Vector((0, -0.05, 0.12)), Vector((0, -1, 0.25)), mats)
    return objs, []


def dorsal_position(coll, mats, game=True):
    """Open dorsal gun position: round hatch with a raised coaming, a folding
    wind deflector ahead of it and a 7.7 mm gun on its mount."""
    D = S.DORSAL
    s, r = D["s"], D["r"]
    zt = S.TOP(s)
    objs, cutters = [], []
    depth = 0.45 if game else 0.12
    cut = mk.revolve_profile("cut_dorsal", coll, [(0.0, 0.0), (0.0, r), (depth + 0.3, r), (depth + 0.3, 0.0)],
                             P(s, 0, zt - depth), Vector((0, 0, 1)), None, seg=40)
    cut.data.materials.append(None)
    cut.data.materials.append(mats["interior"])
    for p in cut.data.polygons:
        p.material_index = 1
    cutters.append(cut)
    ring = [(0.03 * math.cos(a), r + 0.02 + 0.03 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 11)[:-1]]
    objs.append(mk.revolve_profile("Dorsal_Coaming", coll, ring, P(s, 0, zt + 0.005), Vector((0, 0, 1)),
                                   mats["metal"], seg=40, closed=True, smooth=60.0))
    # wind deflector: a curved transparent screen on the forward half
    rings = []
    for h in (0.0, 0.22):
        rings.append([P(s + (r + 0.05) * math.sin(a) * 1.0, (r + 0.05) * math.cos(a), zt + 0.02 + h * (1 - 0.3 * abs(math.cos(a))))
                      for a in np.linspace(math.radians(205), math.radians(335), 15)])
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in rr] for rr in rings]
    for i in range(len(rings[0]) - 1):
        bm.faces.new((vs[0][i], vs[0][i + 1], vs[1][i + 1], vs[1][i]))
    sh = mk.to_object("Dorsal_Windscreen_Glass", bm, coll, mats["glass"], 60.0)
    m = sh.modifiers.new("t", "SOLIDIFY")
    m.thickness = 0.008
    from lib import bl
    bl.apply_modifiers(sh)
    objs.append(sh)
    # mount post and gun pointing aft and up
    base = P(s + 0.05, 0, zt - 0.35)
    objs.append(mk.tube("Dorsal_GunPost", coll, [base, base + Vector((0, 0, 0.62))], 0.03, mats["gun"], seg=10))
    objs += mg77("Dorsal_Gun", coll, base + Vector((0, 0.0, 0.66)), Vector((0, 1, 0.45)), mats)
    return objs, cutters


# ---------------------------------------------------------------------------
# tail turret
# ---------------------------------------------------------------------------

def tail_turret(coll, mats, game=True):
    """Glazed tail turret with the 20 mm cannon: the hull end section,
    rounded off over the last metre; the rear 0.65 m is glazed (side view:
    vertical frames at s 25.06-25.58, horizontal bars).  For print the turret
    stays one solid (glass and frames are painted)."""
    from lib import bl
    import airframe as A
    T = S.TAIL_TURRET
    s0, s1 = T["s0"] - 0.03, T["s1"]
    h_end = np.array(H.half_section(H.params(S.S_HULL_END, "tail"), 18, 26, 22))
    zc = 0.5 * (h_end[:, 1].min() + h_end[:, 1].max())
    rings = []
    n = 16
    for i in range(n + 1):
        t = i / n
        s = s0 + (s1 - s0) * t
        k = math.sqrt(max(0.0, 1 - t ** 2.4))
        ring = []
        for y, z in list(h_end) + [(-y, z) for y, z in reversed(h_end[1:-1])]:
            # the end closes down towards zc; the offsets fade out near zc so
            # the upper and lower halves never cross
            w = min(1.0, abs(z - zc) / 0.25)
            if z >= zc:
                zz = zc + (z - zc) * (0.25 + 0.75 * k ** 0.6) - 0.10 * t * w
            else:
                zz = zc + (z - zc) * (0.30 + 0.70 * k ** 0.8) + 0.12 * t * w
            ring.append(P(s, y * (0.40 + 0.60 * k ** 0.7), zz))
        rings.append(ring)
    body = mk.solid_loft("TailTurret", coll, rings, mats["skin"], cap0="flat", cap1="fan", smooth=40.0)
    if not game:
        return [body], []
    sg = T["glass_s0"]
    box = [(sg, 0.5), (s1 + 0.5, 0.5), (s1 + 0.5, 6.0), (sg, 6.0)]
    g = bl.duplicate(body, "TailTurret_Glass")
    bl.boolean(g, [A.side_prism("c_tt_g", coll, box)], "INTERSECT")
    bl.boolean(body, [A.side_prism("c_tt_b", coll, box)], "DIFFERENCE")
    g.data.materials.clear()
    g.data.materials.append(mats["glass"])
    objs = [body, g]
    planes = [(P(sg + 0.01, 0, 0), (0, 1, 0)), (P(25.20, 0, 0), (0, 1, 0)), (P(25.38, 0, 0), (0, 1, 0)),
              (P(0, 0, 2.30), (0, 0, 1)), (P(0, 0, 2.78), (0, 0, 1))]
    objs += section_frames("TailTurret_Frame", coll, g, planes, mats["frame"], r=0.018,
                           skip_normals=((0, -1, 0),))
    objs += cannon20("TailTurret_Gun", coll, P(s1 - 0.45, 0, 2.52), Vector((0, 1, 0.08)), mats)
    return objs, []


def build_turrets(coll, mats, game=True):
    objs, cutters = [], []
    for f in (bow_details, forward_turret):
        o, c = f(coll, mats)
        objs += o
        cutters += c
    o, c = blisters(coll, mats, game)
    objs += o
    cutters += c
    o, c = dorsal_position(coll, mats, game)
    objs += o
    cutters += c
    o, c = tail_turret(coll, mats, game)
    objs += o
    cutters += c
    return objs, cutters
