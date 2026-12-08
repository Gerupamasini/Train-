"""Main wing of the H-4: straight taper (leading edge swept 5.5 deg aft,
trailing edge 5.5 deg forward), thick NACA 230-type sections (18 % at the
hull, 10 % at the tip), 2.7 deg dihedral, rounded tips; slotted flaps
inboard on external hinge brackets, fabric ailerons with two trim tabs
outboard (three-view top and front views, museum photographs).

Span coordinate b (metres from the centre line, + = port).  Each half is one
loft from the centre line (buried in the hull) to the tip.
"""
import math

import bmesh
import numpy as np

import spec as S
from geom import P, airfoil
import mk

NF = 96            # points around the airfoil
X_T = 0.30         # chordwise position of the chord-plane reference
CAMBER = 0.018
CAM_POS = 0.22


def incidence(b):
    """Rigging incidence (deg) with washout towards the tip."""
    f = max(0.0, abs(b) - S.WING_ROOT_B) / (S.WING_TIP_B - S.WING_ROOT_B)
    return 3.0 - 2.0 * f


def planform(b):
    """(le, te) stations at span b including the rounded tip."""
    b = abs(b)
    le, te = float(S.WING_LE(b)), float(S.WING_TE(b))
    b_r = S.WING_TIP_B - S.WING_TIP_ROUND
    if b > b_r:
        u = min(1.0, (b - b_r) / S.WING_TIP_ROUND)
        f = math.sqrt(max(0.0, 1 - u * u))
        sc = le + 0.40 * (te - le)
        le, te = sc - (sc - le) * f, sc + (te - sc) * f
    return le, te


def section(b):
    """List of (s, z) around the section (TE upper -> LE -> TE lower)."""
    b = abs(b)
    le0, te0 = float(S.WING_LE(b)), float(S.WING_TE(b))
    c0 = te0 - le0
    tc = S.wing_tc(min(b, S.WING_TIP_B - S.WING_TIP_ROUND))
    le, te = planform(b)
    c = max(te - le, 1e-4)
    foil = airfoil(NF // 2 + 1, t=tc, camber=CAMBER, cam_pos=CAM_POS, te_thick=0.003)
    m, p = CAMBER, CAM_POS
    xt = X_T
    yc_t = m / (1 - p) ** 2 * ((1 - 2 * p) + 2 * p * xt - xt ** 2) if xt > p else m / p ** 2 * (2 * p * xt - xt ** 2)
    zc = S.wing_chord_plane(b) - c0 * yc_t
    ti = math.tan(math.radians(incidence(b)))
    sc = le0 + X_T * c0
    out = []
    for x, z in foil:
        s = le + x * c
        out.append((s, zc + z * c + (sc - s) * ti))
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
    keys = list(np.linspace(0.0, S.WING_ROOT_B, 5)) + list(np.linspace(S.WING_ROOT_B, b_r, 58)[1:])
    # exact vertices at the control-surface ends
    extra = [S.FLAP["b0"], S.FLAP["b1"], S.AILERON["b0"], S.AILERON["b1"]]
    for e in extra:
        k = int(np.argmin([abs(x - e) for x in keys]))
        keys[k] = e
    keys = sorted(set(keys))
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
    rect = (0.0, 0.0, 0.5, 1.0) if sign > 0 else (0.5, 0.0, 1.0, 1.0)
    bt = S.WING_TIP_B - 0.004
    tip = P(0.5 * sum(planform(bt)), sign * S.WING_TIP_B, S.wing_chord_plane(S.WING_TIP_B))
    return mk.solid_loft(name, coll, rings, mat, cap0="flat", cap1="fan", tip1=tip,
                         uv_rect=rect, vparam=vp, smooth=30.0)


def surf_chord(d, b):
    """Chord (m) of a control surface d at span b (linear between its ends)."""
    f = (b - d["b0"]) / (d["b1"] - d["b0"])
    return d["chord0"] + (d["chord1"] - d["chord0"]) * min(1.0, max(0.0, f))


def hinge_s(b, d):
    return planform(b)[1] - surf_chord(d, b)


def plan_prism(name, coll, pts_sb, sign, z0=4.0, z1=16.0):
    bm = bmesh.new()
    lo = [bm.verts.new(P(s, sign * b, z0)) for s, b in pts_sb]
    hi = [bm.verts.new(P(s, sign * b, z1)) for s, b in pts_sb]
    k = len(pts_sb)
    for i in range(k):
        j = (i + 1) % k
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bm.faces.new(lo)
    bm.faces.new(list(reversed(hi)))
    return mk.to_object(name, bm, coll)


def surface_cutter(name, coll, d, sign, grow=0.0, n=16, hinge=None, b0=None, b1=None):
    """Plan-view prism covering a control surface aft of its hinge line
    between b0..b1; grow > 0 enlarges it (for the gap)."""
    b0 = d["b0"] if b0 is None else b0
    b1 = d["b1"] if b1 is None else b1
    hinge = hinge or (lambda b: hinge_s(b, d))
    pts = []
    for i in range(n + 1):
        b = b0 - grow + (b1 - b0 + 2 * grow) * i / n
        pts.append((hinge(min(b, S.WING_TIP_B - 0.05)) - grow, b))
    for i in range(n, -1, -1):
        b = b0 - grow + (b1 - b0 + 2 * grow) * i / n
        pts.append((planform(min(b, S.WING_TIP_B - 0.05))[1] + 0.5, b))
    return plan_prism(name, coll, pts, sign)


def flap_fairing(name, coll, mat, b, sign):
    """External flap hinge bracket fairing under the wing: a thin keel-shaped
    fairing from mid chord to behind the flap trailing edge."""
    le, te = planform(b)
    h = hinge_s(b, S.FLAP)
    s0, s1 = h - 2.4, te + 0.45
    ss = np.linspace(s0, s1, 14)
    rings = []
    for s in ss:
        t = (s - s0) / (s1 - s0)
        zl = surface_z(min(s, te - 0.02), b, "lower")
        depth = 0.62 * math.sin(math.pi * min(1.0, t / 0.92) ** 0.8) ** 0.7 + 0.02
        w = 0.11 * (1 - 0.6 * t) + 0.02
        top = zl + 0.15
        if s > te - 0.05:
            top = surface_z(te - 0.05, b, "lower") + 0.05
        bot = zl - depth
        ring = []
        for k in range(12):
            a = 2 * math.pi * k / 12
            c, sn = math.cos(a), math.sin(a)
            zz = (top if sn > 0 else bot) * abs(sn) ** 1 + (0.5 * (top + bot)) * (1 - abs(sn))
            ring.append(P(s, sign * (b + w * c), zz))
        rings.append(ring)
    return mk.solid_loft(name, coll, rings, mat, cap0="fan", cap1="fan", smooth=40.0)


def build(coll, mats, separate_surfaces=True):
    """Returns dict of objects."""
    from lib import bl
    import bpy
    out = {}
    tmp = bl.collection("_tmp_cutters")
    gap = 0.03
    for sign, sfx in ((+1, "L"), (-1, "R")):
        w = build_half(coll, mats["wing"], sign, f"Wing_{sfx}")
        if separate_surfaces:
            parts = []
            for nm, d in (("Aileron", S.AILERON), ("Flap", S.FLAP)):
                piece = bl.duplicate(w, f"{nm}_{sfx}")
                dd = dict(d)
                c_in = surface_cutter(f"c_in_{nm}{sfx}", tmp, d, sign, grow=-gap,
                                      hinge=lambda b, d=d: hinge_s(b, d) + gap)
                bl.boolean(piece, [c_in], "INTERSECT")
                parts.append(surface_cutter(f"c_out_{nm}{sfx}", tmp, dd, sign, grow=gap / 2))
                out[f"{nm}_{sfx}"] = piece
            bl.boolean(w, parts, "DIFFERENCE")
            # aileron trim tabs
            ail = out[f"Aileron_{sfx}"]
            tab_cuts = []
            for k, (b0, b1) in enumerate(S.AILERON_TABS):
                def th(b):
                    return planform(b)[1] - S.AILERON_TAB_CHORD
                tab = bl.duplicate(ail, f"AileronTab{k}_{sfx}")
                bl.boolean(tab, [surface_cutter(f"c_tin{k}{sfx}", tmp, S.AILERON, sign, grow=-0.02,
                                                hinge=lambda b: th(b) + 0.02, b0=b0, b1=b1)], "INTERSECT")
                tab_cuts.append(surface_cutter(f"c_tout{k}{sfx}", tmp, S.AILERON, sign, grow=0.01,
                                               hinge=th, b0=b0, b1=b1))
                out[tab.name] = tab
            bl.boolean(ail, tab_cuts, "DIFFERENCE")
        out[f"Wing_{sfx}"] = w
        for k, b in enumerate(S.FLAP_HINGES_B):
            nm = f"FlapFairing_{sfx}{k}"
            out[nm] = flap_fairing(nm, coll, mats["wing"], b, sign)
    for o in list(tmp.objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(tmp)
    return out
