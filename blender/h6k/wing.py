"""Main wing of the H6K: constant-chord centre section carrying the four
engines (|b| <= 10 m), tapered outer panels with rounded tips; split flaps
on the centre section, ailerons on the outer panels.

Span coordinate b (metres from the centre line, + = port). The section at b
is a cambered NACA-4-type profile whose thickness and height follow the
front view (spec.wing_thickness / wing_chord_plane) and the planform
(spec.WING_LE / WING_TE).
"""
import math

import numpy as np

import spec as S
from geom import P, airfoil
import mk

NF = 72            # points around the airfoil
X_T = 0.30         # chordwise position of maximum thickness
CAMBER = 0.022


def incidence(b):
    """Rigging incidence (deg), small washout on the outer panels."""
    return 2.0 - 1.5 * max(0.0, min(1.0, (b - S.WING_CS_B) / (S.WING_TIP_B - S.WING_CS_B)))


def planform(b):
    """(le, te) stations at span b including the rounded tip."""
    le, te = S.WING_LE(b), S.WING_TE(b)
    b_r = S.WING_TIP_B - S.WING_TIP_ROUND
    if b > b_r:
        u = min(1.0, (b - b_r) / S.WING_TIP_ROUND)
        f = math.sqrt(max(0.0, 1 - u * u))
        sc = le + 0.42 * (te - le)
        le, te = sc - (sc - le) * f, sc + (te - sc) * f
    return le, te


def section(b):
    """List of (s, z) around the section (TE upper -> LE -> TE lower)."""
    le0, te0 = S.WING_LE(b), S.WING_TE(b)
    c0 = te0 - le0
    tc = S.wing_tc(min(b, S.WING_TIP_B - S.WING_TIP_ROUND))
    le, te = planform(b)
    c = max(te - le, 1e-4)
    foil = airfoil(NF // 2 + 1, t=tc, camber=CAMBER, cam_pos=0.4, te_thick=0.0035)
    # mean line at x = X_T placed on the chord plane of the front view
    m, p = CAMBER, 0.4
    yc_t = m / p ** 2 * (2 * p * X_T - X_T ** 2)
    zc = S.wing_chord_plane(b) - c0 * yc_t
    ti = math.tan(math.radians(incidence(b)))
    out = []
    for x, z in foil:
        s = le + x * c
        out.append((s, zc + z * c + (X_T - x) * c * ti))
    return out


def surface_z(s, b, which="upper"):
    """z of the upper or lower wing surface at (s, b) (None if off the wing)."""
    sec = section(b)
    half = len(sec) // 2
    pts = sec[:half + 1][::-1] if which == "upper" else sec[half:]
    xs = [p[0] for p in pts]
    if s < min(xs) or s > max(xs):
        return None
    return float(np.interp(s, xs, [p[1] for p in pts]))


def span_stations():
    b_r = S.WING_TIP_B - S.WING_TIP_ROUND
    keys = [0.0, 0.5, 1.0, 1.5, 1.75, 2.25, 2.75, 3.2, 3.7, 4.16, 4.6, 5.2, 5.8, 6.3, 6.8, 7.3,
            7.8, 8.3, 8.8, 9.3, 9.8, 10.0, 10.2, 10.5, 11.0, 11.6, 12.3, 13.0, 13.7, 14.4, 15.1,
            15.8, 16.5, 17.2, 17.8, b_r]
    tip = [b_r + S.WING_TIP_ROUND * math.sin(0.5 * math.pi * i / 12) for i in range(1, 12)]
    tip.append(S.WING_TIP_B - 0.004)
    return keys + tip


def build_half(coll, mat, sign=+1, name="Wing_L"):
    bs = span_stations()
    rings = []
    for b in bs:
        rings.append([P(s, sign * b, z) for s, z in section(b)])
    if sign < 0:
        rings = [list(reversed(r)) for r in rings]
    vp = np.array(bs) / S.WING_TIP_B
    # UV: port wing in the left half of the atlas, starboard in the right
    rect = (0.0, 0.0, 0.5, 1.0) if sign > 0 else (0.5, 0.0, 1.0, 1.0)
    tip = P(planform(S.WING_TIP_B - 0.004)[0] * 0.5 + planform(S.WING_TIP_B - 0.004)[1] * 0.5,
            sign * S.WING_TIP_B, S.wing_chord_plane(S.WING_TIP_B))
    return mk.solid_loft(name, coll, rings, mat, cap0="flat", cap1="fan", tip1=tip,
                         uv_rect=rect, vparam=vp, smooth=30.0)


def hinge_s(b, frac):
    le, te = S.WING_LE(b), S.WING_TE(b)
    return te - frac * (te - le)


def surface_cutter(name, coll, b0, b1, frac, sign, grow=0.0, n=8):
    """Plan-view prism (vertical) covering a control surface between b0..b1
    aft of the hinge line; grow > 0 enlarges it (for the gap)."""
    import bmesh
    bm = bmesh.new()
    pts = []
    for i in range(n + 1):
        b = b0 - grow + (b1 - b0 + 2 * grow) * i / n
        pts.append((hinge_s(b, frac) - grow, b))
    for i in range(n, -1, -1):
        b = b0 - grow + (b1 - b0 + 2 * grow) * i / n
        pts.append((planform(min(b, S.WING_TIP_B - 0.01))[1] + 0.4, b))
    lo = [bm.verts.new(P(s, sign * b, 3.0)) for s, b in pts]
    hi = [bm.verts.new(P(s, sign * b, 8.0)) for s, b in pts]
    k = len(pts)
    for i in range(k):
        j = (i + 1) % k
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bm.faces.new(lo)
    bm.faces.new(list(reversed(hi)))
    return mk.to_object(name, bm, coll)


def build(coll, mats, separate_surfaces=True):
    """Returns dict of objects. mats: dict with 'wing'."""
    from lib import bl
    import bpy
    out = {}
    tmp = bl.collection("_tmp_cutters")
    for sign, sfx in ((+1, "L"), (-1, "R")):
        w = build_half(coll, mats["wing"], sign, f"Wing_{sfx}")
        if separate_surfaces:
            gap = 0.012
            parts = []
            for nm, d in (("Aileron", S.AILERON), ("Flap", S.FLAP)):
                piece = bl.duplicate(w, f"{nm}_{sfx}") if hasattr(bl, "duplicate") else None
                c_in = surface_cutter(f"c_in_{nm}{sfx}", tmp, d["b0"] + gap, d["b1"] - gap,
                                      d["chord"] - gap / 3.0, sign)
                bl.boolean(piece, [c_in], "INTERSECT")
                c_out = surface_cutter(f"c_out_{nm}{sfx}", tmp, d["b0"], d["b1"], d["chord"], sign, grow=gap)
                parts.append(c_out)
                out[f"{nm}_{sfx}"] = piece
            bl.boolean(w, parts, "DIFFERENCE")
        out[f"Wing_{sfx}"] = w
    for o in list(tmp.objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(tmp)
    return out
