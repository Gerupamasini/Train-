"""Flight-deck cab of the H-4: a narrow hump on the bow deck carrying the
vee windscreen (two raked front panes meeting on a centre post, two corner
panes swept back to the side walls), two side windows a side, two small
windows aft near the roof, and the top hatch with its observation window.
The roof follows the side-view top line and runs into the deck by s 12.

The windscreen panes are flat: the lofted hump is cut by four planes (front
pair, corner pair), so every pane, post and sill lies in a true plane.
"""
import math

import bmesh
import numpy as np
from mathutils import Vector

import spec as S
import hull as H
import surf as U
from geom import P
import mk

C = S.CAB
W = C["half"]
R = C["roof_r"]
S_START = C["s_front"] - 0.55
S_FADE = 10.6


def bump(s):
    return float(C["roof"](s)) - float(S.TOP(s))


def k_roof(s):
    """How closely the cab roof follows the camber of the hull deck (0 flat,
    1 parallel) – flat over the flight deck, merging aft."""
    t = min(1.0, max(0.0, (s - 7.0) / 4.5))
    return 0.45 + 0.55 * t * t * (3 - 2 * t)


def hull_roof(s, y):
    z = H.roof_z(s, y)
    if z is None:
        pr = H.params(s)
        z = pr["zs"]
    return z


def top_z(s, y):
    zt = float(S.TOP(s))
    b = bump(s)
    if s > S_FADE:
        b -= 0.25 * ((s - S_FADE) / (C["s_end"] - S_FADE)) ** 1.5      # sink the end into the deck
    return zt + b - k_roof(s) * (zt - hull_roof(s, y))


def half_section(s, n_top=16, n_arc=8, n_wall=6, n_bot=8):
    """Port half of the cab section (y, z) from the bottom centre round the
    wall and roof to the top centre."""
    w = W
    zc = top_z(s, w - R)
    zb_w = hull_roof(s, w) - 0.35
    pts = []
    for i in range(n_bot):
        y = w * i / (n_bot - 1)
        pts.append((y, hull_roof(s, y) - 0.35 if i < n_bot - 1 else zb_w))
    z_wall_top = zc - R
    for i in range(1, n_wall):
        t = i / (n_wall - 1)
        pts.append((w, zb_w + (z_wall_top - zb_w) * t))
    for i in range(1, n_arc):
        a = 0.5 * math.pi * i / (n_arc - 1)
        pts.append((w - R + R * math.cos(a), zc - R + R * math.sin(a)))
    for i in range(1, n_top):
        y = (w - R) * (1 - i / (n_top - 1))
        pts.append((y, top_z(s, y)))
    return pts


def ring(s):
    h = half_section(s)
    port = h
    stbd = [(-y, z) for y, z in reversed(h[1:-1])]
    return port + stbd


def stations():
    return list(np.linspace(S_START, 7.0, 18)) + list(np.linspace(7.0, C["s_end"], 26)[1:])


# ---------------------------------------------------------------------------
# windscreen planes (aircraft frame, port side; mirrored for starboard)
# ---------------------------------------------------------------------------

def _v(s, y, z):
    return np.array([s, y, z], float)


def planes():
    """Returns dict of (point, outward normal) in aircraft (s, y, z) for the
    port front and corner panes."""
    F = _v(C["s_front"], 0.0, C["z_front"])
    T = _v(C["s_post_top"], 0.0, C["z_post_top"])
    rake = T - F                                     # along the posts
    C0 = _v(C["s_front"] + C["corner_ds"], C["corner_y"], C["z_front"])
    D0 = _v(C["s_front"] + C["corner_ds"] + C["side_ds"], W + 0.002, C["z_front"])
    nf = np.cross(C0 - F, rake)
    nf = -nf / np.linalg.norm(nf) if nf[0] > 0 else nf / np.linalg.norm(nf)
    nc = np.cross(D0 - C0, rake)
    nc = -nc / np.linalg.norm(nc) if nc[0] > 0 else nc / np.linalg.norm(nc)
    return dict(front=(F, nf), corner=(C0, nc), rake=rake / np.linalg.norm(rake), C0=C0, D0=D0)


def plane_s(pt_n, y, z):
    """s on a plane at (y, z)."""
    p, n = pt_n
    return p[0] - (n[1] * (y - p[1]) + n[2] * (z - p[2])) / n[0]


def cut_prism(name, coll, pt_n, sign, size=6.0):
    """Big prism covering the half-space in front of a plane (one side)."""
    p, n = pt_n
    n = np.array([n[0], sign * n[1], n[2]])
    p = np.array([p[0], sign * p[1], p[2]])
    # orthonormal basis of the plane
    a = np.cross(n, [0, 0, 1.0])
    if np.linalg.norm(a) < 1e-6:
        a = np.cross(n, [0, 1.0, 0])
    a /= np.linalg.norm(a)
    b = np.cross(n, a)
    bm = bmesh.new()
    vs = []
    for dn in (0.0, size):
        for da, db in ((-size, -size), (size, -size), (size, size), (-size, size)):
            q = p + n * dn + a * da + b * db
            vs.append(bm.verts.new(P(*q)))
    for f in ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
        bm.faces.new([vs[i] for i in f])
    return mk.to_object(name, bm, coll)


def windscreen_cutters(coll, shift=0.0):
    """Prisms that trim the hump to the vee windscreen; shift > 0 moves the
    planes inward (for the cavity)."""
    pl = planes()
    out = []
    for key in ("front", "corner"):
        p, n = pl[key]
        for sign in (1, -1):
            out.append(cut_prism(f"c_ws_{key}{sign}", coll, (p - n * shift, n), sign))
    return out


# ---------------------------------------------------------------------------
# panes
# ---------------------------------------------------------------------------

FRAME = 0.055     # post / sill width


def pane_mapper(key, sign):
    """(y, z) on the windscreen plane -> Blender point, offset along the
    plane normal."""
    pl = planes()
    p, n = pl[key]

    def m(y, z, off):
        s = plane_s((p, n), y, z)
        q = np.array([s, y, z]) + n * off
        return P(q[0], sign * q[1], q[2])
    return m


def pane_outlines():
    pl = planes()
    zb, zt = C["z_front"] + 0.17, C["z_post_top"] - 0.07
    cy = C["corner_y"]
    front = [(FRAME / 2 + 0.01, zb), (cy - FRAME / 2, zb), (cy - FRAME / 2, zt), (FRAME / 2 + 0.01, zt)]
    corner = [(cy + FRAME / 2, zb), (W - FRAME, zb), (W - FRAME, zt - 0.02), (cy + FRAME / 2, zt)]
    return dict(front=U.rpoly(front, 0.03), corner=U.rpoly(corner, 0.03))


_half_cache = {}


def _cab_half(s):
    key = round(s, 4)
    h = _half_cache.get(key)
    if h is None:
        h = np.array(half_section(s, 30, 14, 20, 8))
        _half_cache[key] = h
    return h


cab_side_point = U.make_side_point(_cab_half)


def build(coll, mats, game=True):
    """Returns list of objects: the cab body (windows cut) and glass."""
    from lib import bl
    tmp = bl.collection("_cab_tmp")
    sts = stations()
    rings = [[P(s, y, z) for (y, z) in ring(s)] for s in sts]
    body = mk.solid_loft("Cab", coll, rings, mats["skin"], cap0="flat", cap1="flat",
                         uv_rect=(0, 0, 1, 1), smooth=40.0)
    mk.boolean(body, windscreen_cutters(tmp))
    out = [body]
    cutters = []
    # game: cut right through the skin (SKIN thick) into the flight-deck
    # cavity, so that no sliver of skin is left across a pane
    depth = 0.18 if game else 0.03
    ols = pane_outlines()
    for key in ("front", "corner"):
        for sign, sx in ((1, "L"), (-1, "R")):
            mp = pane_mapper(key, sign)
            ol = ols[key] if sign > 0 else [(y, z) for y, z in ols[key]][::-1]
            cutters.append(U.opening_cutter(f"c_ws_{key}{sx}", tmp, ols[key], mp, depth,
                                            mat_bottom=mats["interior"] if not game else None))
            if game:
                out.append(U.glass_patch(f"Windscreen_{key.capitalize()}_{sx}_Glass", coll, ols[key], mp,
                                         0.025, mats["glass"]))
    # side windows (both sides) and the two small windows near the roof
    for k, (s0, s1, z0, z1) in enumerate(S.CAB_SIDE_WINDOWS + S.CAB_AFT_WINDOWS):
        ol = U.rrect(s0, s1, z0, z1, 0.035)
        for sign, sx in ((1, "L"), (-1, "R")):
            mp = U.side_mapper(sign, cab_side_point)
            cutters.append(U.opening_cutter(f"c_cw{k}{sx}", tmp, ol, mp, depth,
                                            mat_bottom=mats["interior"] if not game else None))
            if game:
                out.append(U.glass_patch(f"CabWindow_{k}_{sx}_Glass", coll, ol, mp, 0.02, mats["glass"]))
    mk.boolean(body, cutters)
    out += observation_hatch(coll, mats, game)
    out += windscreen_wipers(coll, mats) if game else []
    for o in list(tmp.objects):
        import bpy
        bpy.data.objects.remove(o)
    import bpy
    bpy.data.collections.remove(tmp)
    mk.shade(body, 32)
    return out


def observation_hatch(coll, mats, game=True):
    """Top hatch on the cab roof: a low box with an observation window in its
    front and sides (photographs of the hatch and the view from it)."""
    from lib import bl
    O = S.OBS_HATCH
    s0, s1, hw, h = O["s0"], O["s1"], O["half"], O["h"]
    zb = top_z(0.5 * (s0 + s1), 0.0) - 0.12
    rings = []
    ss = np.linspace(s0, s1, 7)
    for s in ss:
        f = (s - s0) / (s1 - s0)
        hh = h * (0.62 + 0.38 * min(1.0, f / 0.35))           # raked front
        w = hw * (0.9 + 0.1 * min(1.0, f / 0.35))
        r = 0.07
        sec = [(-w, zb), (w, zb)]
        for i in range(6):
            a = 0.5 * math.pi * i / 5
            sec.append((w - r + r * math.cos(a), zb + hh - r + r * math.sin(a)))
        for i in range(6):
            a = 0.5 * math.pi + 0.5 * math.pi * i / 5
            sec.append((-w + r + r * math.cos(a), zb + hh - r + r * math.sin(a)))
        rings.append([P(s, y, z) for y, z in sec])
    box = mk.solid_loft("ObsHatch", coll, rings, mats["skin"], cap0="flat", cap1="flat", smooth=35.0)
    out = [box]
    if game:
        # glass: front pane and one each side
        zc = zb + 0.12
        for k, (sgn, y) in enumerate(((1, hw * 0.98), (-1, -hw * 0.98))):
            pts = [P(s0 + 0.18, y + sgn * 0.004, zc + 0.08), P(s1 - 0.12, y + sgn * 0.004, zc + 0.08),
                   P(s1 - 0.12, y + sgn * 0.004, zc + h - 0.18), P(s0 + 0.18, y + sgn * 0.004, zc + h * 0.7 - 0.18)]
            out.append(_flat_glass(f"ObsHatch_Side{k}_Glass", coll, pts, mats["glass_dark"]))
        f = s0 - 0.004
        pts = [P(f, -hw * 0.75, zc + 0.05), P(f, hw * 0.75, zc + 0.05), P(f, hw * 0.75, zc + h * 0.62 - 0.15),
               P(f, -hw * 0.75, zc + h * 0.62 - 0.15)]
        out.append(_flat_glass("ObsHatch_Front_Glass", coll, pts, mats["glass_dark"]))
    return out


def _flat_glass(name, coll, pts, mat):
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in pts]
    bm.faces.new(vs)
    n = (pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized()
    vs2 = [bm.verts.new(p - n * 0.01) for p in pts]
    bm.faces.new(list(reversed(vs2)))
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        bm.faces.new((vs[i], vs2[i], vs2[j], vs[j]))
    return mk.to_object(name, bm, coll, mat, 30.0)


def windscreen_wipers(coll, mats):
    """A wiper on each front pane (arm and blade), parked along the sill."""
    out = []
    for sign, sx in ((1, "L"), (-1, "R")):
        mp = pane_mapper("front", sign)
        zb = C["z_front"] + 0.19
        a = mp(0.35, zb, 0.03)
        b = mp(0.85, zb + 0.32, 0.03)
        out.append(mk.tube(f"Wiper_{sx}", coll, [a, a.lerp(b, 0.5), b], 0.009, mats["dark"], seg=6))
    return out


# ---------------------------------------------------------------------------
# flight-deck cavity (game variant): the cab and the upper hull above the
# flight-deck floor, inset by the skin, from the windscreen to the wing
# spar bulkhead
# ---------------------------------------------------------------------------
FLOOR_Z = 7.05
CAV_S0 = 5.05
CAV_S1 = 17.10
SKIN = 0.07


def cavity_half(s):
    """Port half outline (y, z) of the cavity: upper envelope of the hull
    roof and the cab, inset by the skin, down to the floor."""
    pr = H.params(s)
    ys = list(np.linspace(0.0, 3.9, 80))
    env = []
    for y in ys:
        zh = H.roof_z(s, y)
        if zh is None:
            # outside the roof: near-vertical side
            break
        z = zh
        if s < C["s_end"] and y <= W - 0.002:
            if y <= W - R:
                z = max(z, top_z(s, y))
            else:
                a = math.acos(min(1.0, (y - (W - R)) / R))
                zc = top_z(s, W - R)
                z = max(z, zc - R + R * math.sin(a))
        env.append((y, z))
    # side below the shoulder down to the floor
    yside = H.surface_y(s, FLOOR_Z)
    pts = [(0.0, FLOOR_Z), (yside, FLOOR_Z)]
    zs = pr["zs"]
    if zs > FLOOR_Z:
        pts.append((pr["bs"], zs))
    pts += [p for p in env[::-1] if p[1] > FLOOR_Z]
    return pts


def cavity_cutter(coll, mat=None):
    """Closed solid of the flight-deck cavity (`mat`: material of the inner
    skin it leaves in the hull and the cab)."""
    from lib import bl
    ss = list(np.linspace(CAV_S0, 7.0, 14)) + list(np.linspace(7.0, CAV_S1, 30)[1:])
    rings = []
    for s in ss:
        h = cavity_half(s)
        full = [(y, z) for y, z in h] + [(-y, z) for y, z in reversed(h[1:-1])]
        full = U.offset_outline(full, -SKIN)
        # keep the floor flat and the centre line symmetric
        full = [(y, max(z, FLOOR_Z)) for y, z in full]
        rings.append(full)
    n = max(len(r) for r in rings)
    rr = []
    for s, r in zip(ss, rings):
        a = np.asarray(r)
        seg = np.linalg.norm(np.diff(np.vstack([a, a[:1]]), axis=0), axis=1)
        L = np.concatenate([[0], np.cumsum(seg)])
        t = np.linspace(0, L[-1], 96, endpoint=False)
        ys = np.interp(t, L, np.r_[a[:, 0], a[0, 0]])
        zs = np.interp(t, L, np.r_[a[:, 1], a[0, 1]])
        rr.append([P(s, y, z) for y, z in zip(ys, zs)])
    cav = mk.solid_loft("cut_cavity", coll, rr, mat, cap0="flat", cap1="flat")
    mk.boolean(cav, windscreen_cutters(coll, shift=SKIN))
    return cav
