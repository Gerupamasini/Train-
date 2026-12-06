"""Turboprops of the Fuji (一石発動機): slender nacelles that reach far ahead
of the leading edge, a pointed spinner sitting in an annular intake, four-
blade propellers, the upper nacelle faired into the wing top over ~3 m and a
shallow tub under the wing ending in the jet pipe ahead of the flaps (cover
cutaway: long turbine nacelles hung under the leading edge, the far wing's
three nacelles with long fairings over the wing).

Engine positions: fspec.ENGINES (b from the hull centre line, outboard);
each outer wing is the H8K2 wing half, so wing.surface_z(s, b) gives the wing
surface at the nacelle.
"""
import math

import numpy as np
from mathutils import Vector

import fspec as F
import spec as S
import wing as W
import engine as E8
from geom import P
import mk

AX = Vector((0, -1, 0))        # thrust axis points forward (towards -Y)


def _smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def _se(c, n):
    return math.copysign(abs(c) ** (2.0 / n), c)


def ypos(e, sign):
    return sign * (F.HULL_Y + e["b"])


def sx_of(sign):
    return "L" if sign > 0 else "R"


def stations(e):
    st = e["s_tip"]
    lip = st + F.SPINNER_L - 0.06
    chord = e["te"] - e["le"]
    return dict(tip=st, prop=st + F.PROP_X, lip=lip, cowl1=lip + F.COWL_LEN, le=e["le"],
                end=e["le"] + F.TUB_END * chord, chord=chord)


def nozzle_z(e):
    st = stations(e)
    wl = W.surface_z(st["end"], e["b"], "lower")
    return min(e["z"] - F.NACELLE_R + F.NOZZLE_R + 0.06, wl - F.NOZZLE_R - 0.05)


def nacelle(e, sign, coll, mats):
    """Lofted nacelle from the intake lip to the end of the under-wing tub.
    The front cap (inside the lip, behind the spinner) is the dark intake."""
    b, zl = e["b"], e["z"]
    st = stations(e)
    lip, le, s_end = st["lip"], st["le"], st["end"]
    R = F.NACELLE_R
    tub = s_end - le
    zn = nozzle_z(e)
    hw_end = F.NOZZLE_R + 0.07
    bot_end = zn - F.NOZZLE_R - 0.05
    top_end = W.surface_z(s_end, b, "lower") + 0.10
    # front: rolled lip then the barrel
    ss = [lip, lip + 0.008, lip + 0.025, lip + 0.05, lip + 0.09, lip + 0.15, lip + 0.25, lip + 0.40,
          lip + 0.60, lip + 0.85]
    ss += list(np.linspace(lip + 1.1, le, 7))
    ss += list(np.linspace(le + 0.12, s_end - 0.35, 18)) + [s_end - 0.20, s_end - 0.08, s_end]
    y0 = ypos(e, sign)
    rings = []
    nseg = 48
    for s in ss:
        x = s - lip
        if s <= le:
            # rolled intake lip, then a gentle swell to the full barrel
            r_lip = F.INTAKE_R + 0.035 + (F.LIP_R - F.INTAKE_R - 0.035) * math.sqrt(min(1.0, x / 0.05))
            r = r_lip + (R - F.LIP_R) * math.sin(0.5 * math.pi * min(1.0, x / 1.4))
            top, bot, hw, zm, nu, nl = zl + r, zl - r, r, zl, 2.0, 2.0
        else:
            u = s - le
            v = u / tub
            wu = W.surface_z(s, b, "upper")
            # upper part: faired into the wing top over TOP_FAIR
            top = zl + R + ((wu - 0.06) - (zl + R)) * _smooth(u / F.TOP_FAIR)
            top = max(top, top_end)
            # lower part: full depth to mid-tub, then up to the jet pipe
            bot = zl - R + (bot_end - (zl - R)) * _smooth((v - 0.35) / 0.65)
            hw = R + (hw_end - R) * _smooth((v - 0.10) / 0.90) ** 0.8
            zm = min(max(zl, bot + 0.05), top - 0.05)
            nu = 2.0 + 0.6 * _smooth(u / 1.5)
            nl = 2.0 + 0.6 * _smooth(u / 1.2)
        ring = []
        for k in range(nseg):
            a = 2 * math.pi * k / nseg
            c, s_ = math.cos(a), math.sin(a)
            n = nu if s_ >= 0 else nl
            h = (top - zm) if s_ >= 0 else (zm - bot)
            ring.append(P(s, y0 + sign * hw * _se(c, n), zm + h * _se(s_, n)))
        rings.append(ring)
    ob = mk.solid_loft(f"Nacelle_{e['name']}_{sx_of(sign)}", coll, rings, mats["skin"],
                       cap0="flat", cap1="flat", smooth=40.0)
    # the front cap is the intake (dark), the rear cap is behind the jet pipe
    ob.data.materials.append(mats["dark"])
    yf = P(lip + 0.002, 0, 0).y
    for p in ob.data.polygons:
        if p.normal.y < -0.98 and p.center.y < yf:
            p.material_index = 1
    return ob


def jet_pipe(e, sign, coll, mats):
    """Short jet pipe sticking out of the rear of the nacelle tub."""
    st = stations(e)
    zn = nozzle_z(e)
    o = P(st["end"] - 0.40, ypos(e, sign), zn)
    r = F.NOZZLE_R
    L = 0.85
    prof = [(0.0, 0.0), (0.0, r), (L - 0.06, r), (L, r - 0.012), (L, r - 0.030), (L - 0.05, r - 0.035),
            (L - 0.10, 0.0)]
    pipe = mk.revolve_profile(f"JetPipe_{e['name']}_{sx_of(sign)}", coll, prof, o, -AX,
                              mats["exhaust"], seg=28, smooth=50.0)
    return pipe


def spinner(e, sign, coll, mats):
    """Pointed (tangent-ogive) spinner, its base sitting in the intake ring."""
    st = stations(e)
    L, R = F.SPINNER_L, F.SPINNER_R
    rho = (R * R + L * L) / (2 * R)
    prof = [(0.0, 0.0)]
    for i in range(1, 25):
        x = L * (i / 24) ** 1.3
        prof.append((x, math.sqrt(max(0.0, rho * rho - (L - x) ** 2)) + R - rho))
    prof += [(L + 0.08, R), (L + 0.10, 0.0)]
    return mk.revolve_profile(f"Spinner_{e['name']}_{sx_of(sign)}", coll, prof, P(st["tip"], ypos(e, sign), e["z"]),
                              -AX, mats["prop"], seg=40, smooth=60.0)


def propeller(e, sign, coll, mats):
    """Four blades (the H8K2 blade loft, scaled to PROP_D)."""
    st = stations(e)
    hub = P(st["prop"], ypos(e, sign), e["z"])
    keep = S.PROP_D
    S.PROP_D = F.PROP_D
    try:
        blades = []
        for k in range(4):
            ang = math.radians(45 + 90 * k + (10 if sign > 0 else 0) + 7 * ["Inner", "Middle", "Outer"].index(e["name"]))
            blades.append(E8.blade(coll, mats, f"Blade_{e['name']}_{sx_of(sign)}_{k}", hub, ang, 1))
    finally:
        S.PROP_D = keep
    return blades


def build(coll, mats):
    out = []
    for e in F.ENGINES:
        for sign in (+1, -1):
            out.append(nacelle(e, sign, coll, mats))
            out.append(jet_pipe(e, sign, coll, mats))
            out.append(spinner(e, sign, coll, mats))
            out += propeller(e, sign, coll, mats)
    return out
