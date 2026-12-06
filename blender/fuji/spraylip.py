"""Spray lips of the Fuji hull: a ledge standing out of each side of the
forebody, from just behind the forefoot to the main step (Tokuma Bunko vol. 3
cover: head-on, the forebody shows a wide, down-turned lip on each side, like
the spray suppressors of a modern flying boat).

Each lip is a thin wedge lofted along the hull side at z = chine + z_off: the
root sits a few centimetres inside the skin (hull.surface_y), the tip stands
out w and droops a little; w eases in from the bow and out towards the step.
Built at y = 0 (one hull) like the rest of the hull group.
"""
import math

import numpy as np

import fspec as F
import spec as S
import hull as H
from geom import P
import mk


def _smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def chine_z(s):
    if s <= S.S_STEP1:
        return float(S.CHINE_FWD(s))
    if s <= S.S_STEP2:
        return float(S.CHINE_AFT(s))
    return float(S.CHINE_TAIL(s))


def width(s):
    L = F.SPRAY_LIP
    a, b = L["s_full"]
    return L["w"] * _smooth((s - L["s0"]) / (a - L["s0"])) * _smooth((L["s1"] - s) / (L["s1"] - b))


def lip_z(s):
    return chine_z(s) + F.SPRAY_LIP["z_off"]


def section(s):
    """Port-side lip section at station s: closed loop of (y, z), outward
    normal order (top surface root -> tip, then the underside back)."""
    L = F.SPRAY_LIP
    w = max(width(s), 0.004)
    f = w / L["w"]
    z0 = lip_z(s)
    y0 = H.surface_y(s, z0) - 0.05
    t = L["t"] * (0.35 + 0.65 * f)
    dr = L["droop"] * f
    tip_t = 0.025 + 0.02 * f
    pts = []
    n = 6
    # top surface: from the root, slightly convex, down to the tip
    for i in range(n + 1):
        u = i / n
        y = y0 + (w + 0.05) * u
        zt = z0 + 0.5 * t * (1 - u) + 0.5 * tip_t * u - dr * u * u
        pts.append((y, zt + 0.02 * f * math.sin(math.pi * u)))
    # rounded tip
    yt = y0 + w + 0.05
    zc = z0 - dr
    for a in np.linspace(0.5 * math.pi, -0.5 * math.pi, 7)[1:-1]:
        pts.append((yt + 0.5 * tip_t * math.cos(a), zc + 0.5 * tip_t * math.sin(a)))
    # underside: flat, back to the root
    for i in range(n, -1, -1):
        u = i / n
        y = y0 + (w + 0.05) * u
        pts.append((y, z0 - 0.5 * t * (1 - u) - 0.5 * tip_t * u - dr * u * u))
    return pts


def build(coll, mat, n=64):
    L = F.SPRAY_LIP
    ss = np.linspace(L["s0"], L["s1"], n)
    out = []
    for sign, sx in ((+1, "L"), (-1, "R")):
        rings = []
        for s in ss:
            ring = [P(s, sign * y, z) for y, z in section(float(s))]
            rings.append(ring if sign > 0 else list(reversed(ring)))
        out.append(mk.solid_loft(f"SprayLip_{sx}", coll, rings, mat, cap0="flat", cap1="flat",
                                 vparam=(ss - L["s0"]) / (L["s1"] - L["s0"]), smooth=35.0))
    return out
