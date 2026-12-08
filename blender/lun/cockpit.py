"""Cockpit of the Lun: the top of the head round the windscreen is a
separate part (Cockpit), cut out of the hull between s 4.15 and 8.6 above
z 6.05 (the panel joint seen on the photographs).

Windscreen (2026 front photograph, enlarged and measured): three front
panes across the raked forehead (centre pane and one a side) and a small
corner pane a side; three small side windows a side along the top of the
flank.  The panes are mapped onto the hull surface: (y, z) on the forehead
for the windscreen, (s, z) on the flank for the side windows.

The flight-deck cavity (game) follows the inside of the skin 8 cm in; the
cockpit interior is in interior.py.  A raised escape-hatch fairing sits on
the roof behind the cockpit (RoofHatch).
"""
import math

import bmesh
import numpy as np
from mathutils import Vector

import spec as S
import hull as H
import surf as U
from geom import P, S0
import mk

C = S.COCKPIT
FD = S.FLIGHT_DECK


# ---------------------------------------------------------------------------
# forehead mapping: (y, z) -> point on the hull where the roof at half-width
# y passes height z (the roof rises monotonically with s over the forehead)
# ---------------------------------------------------------------------------

def forehead_s(y, z, lo=3.6, hi=7.0):
    def f(s):
        r = H.roof_z(s, y)
        return (r if r is not None else H.params(s)["zs"]) - z
    a, b = lo, hi
    fa = f(a)
    for _ in range(50):
        m = 0.5 * (a + b)
        fm = f(m)
        if (fm > 0) == (fa > 0):
            a, fa = m, fm
        else:
            b = m
    return 0.5 * (a + b)


def forehead_point(y, z, off=0.0):
    s = forehead_s(y, z)
    d = 0.01
    p0 = Vector((s, y, z))
    py = Vector((forehead_s(y + d, z), y + d, z))
    pz = Vector((forehead_s(y, z + d), y, z + d))
    n = (py - p0).cross(pz - p0).normalized()
    if n.x > 0:          # outward = forward (s decreasing)
        n = -n
    p = p0 + n * off
    return P(p.x, p.y, p.z)


def forehead_mapper():
    return lambda a, b, off: forehead_point(a, b, off)


# ---------------------------------------------------------------------------
# parts
# ---------------------------------------------------------------------------

def split(hull, coll):
    """Cut the cockpit part out of the hull.  Returns the Cockpit object."""
    from lib import bl
    tmp = bl.collection("_tmp_cockpit")
    ck = bl.duplicate(hull, "Cockpit", coll)
    for c in list(ck.users_collection):
        if c is not coll:
            c.objects.unlink(ck)
    mn = (-4.0, C["s0"] - S0, C["z_cut"])
    mx = (4.0, C["s1"] - S0, 12.0)
    bl.boolean(ck, [bl.box_minmax("c_ck_in", tmp, mn, mx)], "INTERSECT")
    bl.boolean(hull, [bl.box_minmax("c_ck_out", tmp, mn, mx)], "DIFFERENCE")
    import bpy
    for o in list(tmp.objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(tmp)
    return ck


def openings(coll, mats, game=True):
    """Windscreen and side-window cutters and glass for the Cockpit."""
    cut, objs = [], []
    depth = 0.13 if game else 0.03
    fm = forehead_mapper()
    for k, (y0, y1, z0, z1) in enumerate(S.WS_PANES):
        ol = U.rrect(y0, y1, z0, z1, 0.05)
        cut.append(U.opening_cutter(f"cut_ws{k}", coll, ol, fm, depth, out=0.10))
        if game:
            objs.append(U.glass_patch(f"Windscreen_{k}_Glass", coll, ol, fm, 0.05, mats["glass"]))
    for sign, sx in ((1, "L"), (-1, "R")):
        m = U.side_mapper(sign)
        for k, (s0, s1, z0, z1) in enumerate(S.COCKPIT_SIDE_WINDOWS):
            ol = U.rrect(s0, s1, z0, z1, 0.05)
            cut.append(U.opening_cutter(f"cut_cs{k}{sx}", coll, ol, m, depth, out=0.10))
            if game:
                objs.append(U.glass_patch(f"CockpitSide_{k}_{sx}_Glass", coll, ol, m, 0.05, mats["glass"]))
    for c in cut:
        c.data.materials[0] = mats["skin"]
        if c.data.materials[1] is None:
            c.data.materials[1] = mats["interior"]
    # window frames (raised rims round each opening on the skin)
    if game:
        for k, (y0, y1, z0, z1) in enumerate(S.WS_PANES):
            objs.append(frame_rim(f"WindscreenFrame_{k}", coll, U.rrect(y0, y1, z0, z1, 0.05), fm, mats["skin"]))
        for sign, sx in ((1, "L"), (-1, "R")):
            m = U.side_mapper(sign)
            for k, (s0, s1, z0, z1) in enumerate(S.COCKPIT_SIDE_WINDOWS):
                objs.append(frame_rim(f"CockpitSideFrame_{k}_{sx}", coll, U.rrect(s0, s1, z0, z1, 0.05), m,
                                      mats["skin"]))
    return cut, objs


def frame_rim(name, coll, outline, mapper, mat, w=0.045, h=0.018):
    """Thin raised frame round a window outline."""
    o = U.offset_outline(outline, w)
    bm = bmesh.new()
    n = len(outline)
    ot = [bm.verts.new(mapper(a, b, h)) for a, b in o]
    it = [bm.verts.new(mapper(a, b, h)) for a, b in outline]
    ob = [bm.verts.new(mapper(a, b, -0.03)) for a, b in o]
    ib = [bm.verts.new(mapper(a, b, -0.03)) for a, b in outline]
    for k in range(n):
        j = (k + 1) % n
        bm.faces.new((ot[k], ot[j], it[j], it[k]))
        bm.faces.new((ob[k], ib[k], ib[j], ob[j]))
        bm.faces.new((ot[k], ob[k], ob[j], ot[j]))
        bm.faces.new((it[k], it[j], ib[j], ib[k]))
    return mk.to_object(name, bm, coll, mat, 40.0)


def cavity_cutter(coll, mat, t=0.08):
    """Closed solid following the inside of the skin of the flight deck
    (game): the hull section above the floor, offset t inwards."""
    ss = list(np.linspace(FD["s0"], FD["s1"], 30))
    rings = []
    for s in ss:
        h = np.array(H.half_section(H.params(s), 20, 40, 40))
        # inward offset along the 2-D normals of the half-section polyline
        d = np.gradient(h, axis=0)
        nrm = np.stack([d[:, 1], -d[:, 0]], -1)
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
        # the polyline runs keel -> top centre counter-clockwise (y >= 0): the
        # right-hand normal points out; move inwards
        inner = h - nrm * t
        keep = inner[:, 1] > FD["z_floor"]
        pts = inner[keep]
        pts[:, 0] = np.clip(pts[:, 0], 0.0, None)
        pts[:, 0] = np.minimum(pts[:, 0], FD["half"])
        half = [(float(pts[0, 0]), FD["z_floor"])] + [(float(y), float(z)) for y, z in pts]
        half[-1] = (0.0, half[-1][1])
        half = [(0.0, FD["z_floor"])] + half
        # resample to a fixed count so the rings match
        a = np.array(half)
        seg = np.linalg.norm(np.diff(a, axis=0), axis=1)
        L = np.concatenate([[0], np.cumsum(seg)])
        tt = np.linspace(0, L[-1], 40)
        half = list(zip(np.interp(tt, L, a[:, 0]), np.interp(tt, L, a[:, 1])))
        ring = [P(s, y, z) for y, z in half] + [P(s, -y, z) for y, z in reversed(half[1:-1])]
        rings.append(ring)
    ob = mk.solid_loft("c_flightdeck", coll, rings, None, cap0="flat", cap1="flat", smooth=None)
    ob.data.materials.append(mat)
    return ob


def roof_hatch(coll, mat):
    """Raised escape-hatch fairing on the roof behind the cockpit."""
    Rh = S.ROOF_HATCH
    rings = []
    ss = np.linspace(Rh["s0"], Rh["s1"], 22)
    for s in ss:
        t = (s - Rh["s0"]) / (Rh["s1"] - Rh["s0"])
        h = Rh["h"] * min(1.0, t / 0.18) ** 0.7 * (1.0 if t < 0.92 else max(0.2, 1 - (t - 0.92) / 0.08))
        w = Rh["half"]
        ring = []
        for j in range(24):
            a = 2 * math.pi * j / 24
            c, sn = math.cos(a), math.sin(a)
            y = w * math.copysign(abs(c) ** 0.5, c)
            zr = H.roof_z(s, abs(y)) or float(S.TOP(s))
            ztop = float(S.TOP(s)) + h
            z = (zr - 0.15) if sn < 0 else zr + (ztop - zr) * abs(sn) ** 0.5
            ring.append(P(s, y, z))
        rings.append(ring)
    return mk.solid_loft("RoofHatch", coll, rings, mat, cap0="fan", cap1="fan", smooth=40.0)
