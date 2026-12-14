"""Engine block of the Lun: eight Kuznetsov NK-87 turbofans, four a side, in
a horizontal pylon on the bow just behind the cockpit (front, side and top
views; photographs of the inlets at Derbent).

Per engine (k = 1..4 from the hull outwards, L / R):
  Nacelle_k_X   cowling with the inlet duct (to the fan face) and the
                exhaust duct cut in (revolved closed profile)
  Spinner_k_X   pointed spinner
  IGV_k_X       five inlet guide struts from the spinner to the duct
  Fan_k_X       33 fan blades (game only)
  Plug_k_X      exhaust centre body
The pylon is one part per side (EnginePylon_X), from inside the hull out to
the rounded tip beyond the outboard nacelle.  The second port inlet carries
the wire-mesh FOD guard of the 2020s display (FODGuard_2_L).
"""
import math

import bmesh
import numpy as np
from mathutils import Matrix, Vector

import spec as S
from geom import P
import mk

Y_AX = Vector((0, 1, 0))          # Blender axis along s (aft)


def nacelle_profile():
    """Closed profile (x = s, r) of the cowling with the inlet and exhaust
    cavities: pole at the fan face -> inlet duct -> lip -> outer cowl ->
    nozzle lip -> exhaust duct -> pole."""
    L, F, N = S.ENG_S_LIP, S.ENG_S_FAN, S.ENG_S_NOZ
    R, Ri = S.NAC_R, S.INLET_R
    prof = [(F + 0.02, 0.0), (F + 0.02, S.FAN_R + 0.005), (F - 0.20, Ri - 0.015), (L + 0.30, Ri),
            (L + 0.10, Ri + 0.02), (L + 0.02, Ri + 0.06), (L, Ri + 0.11)]
    # round lip
    for a in np.linspace(math.pi, 0.5 * math.pi, 7)[1:]:
        prof.append((L + 0.11 + 0.11 * math.cos(a), Ri + 0.11 + (R - Ri - 0.11) * math.sin(a) * 1.0))
    prof += [(L + 0.45, R + 0.035), (L + 1.1, R + 0.065), (L + 2.4, R + 0.07), (L + 4.0, R + 0.05),
             (N - 2.6, R - 0.02), (N - 1.3, R - 0.12), (N - 0.35, S.NOZ_R + 0.16), (N, S.NOZ_R + 0.12),
             (N, S.NOZ_R), (N - 0.05, S.NOZ_R - 0.03), (N - 0.70, S.NOZ_R - 0.06), (N - 0.72, 0.0)]
    return prof


def axis_origin(b, sign):
    return P(0.0, sign * b, S.ENG_AXIS_Z)


def spinner(name, coll, mat, b, sign):
    F = S.ENG_S_FAN
    r = S.SPINNER_R
    prof = [(F - 0.62, 0.0), (F - 0.55, 0.06), (F - 0.42, 0.13), (F - 0.27, 0.20), (F - 0.12, 0.25),
            (F, r), (F + 0.06, r), (F + 0.06, 0.0)]
    return mk.revolve_profile(name, coll, prof, axis_origin(b, sign), Y_AX, mat, seg=32, smooth=50.0)


def plug(name, coll, mat, b, sign):
    N = S.ENG_S_NOZ
    prof = [(N - 0.80, 0.0), (N - 0.80, 0.34), (N - 0.40, 0.33), (N - 0.10, 0.26), (N + 0.15, 0.12),
            (N + 0.24, 0.0)]
    return mk.revolve_profile(name, coll, prof, axis_origin(b, sign), Y_AX, mat, seg=28, smooth=50.0)


def _radial_box(bm, o, d, ang, r0, r1, s0, s1, w, twist=0.0):
    """Thin plate from radius r0 to r1 at angle ang (around axis d at o),
    chord along the axis from s0 to s1, thickness w, twisted by `twist` rad
    from root to tip."""
    e1 = Vector((1, 0, 0))
    e2 = Vector((0, 0, 1))
    vs = []
    for r, tw in ((r0, 0.0), (r1, twist)):
        rad = e1 * math.cos(ang) + e2 * math.sin(ang)
        tan = -e1 * math.sin(ang) + e2 * math.cos(ang)
        c = (s1 - s0)
        mid = 0.5 * (s0 + s1)
        for sx, tx in ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)):
            # chord direction rotated by the twist in the (axis, tangent) plane
            ch = d * math.cos(tw) + tan * math.sin(tw)
            th = -d * math.sin(tw) + tan * math.cos(tw)
            vs.append(bm.verts.new(o + d * mid + ch * (sx * c) + th * (tx * w) + rad * r))
    idx = ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0))
    for f in idx:
        bm.faces.new([vs[i] for i in f])


def igv(name, coll, mat, b, sign):
    bm = bmesh.new()
    o = axis_origin(b, sign)
    F = S.ENG_S_FAN
    n = S.IGV_STRUTS
    for k in range(n):
        ang = math.pi / 2 + 2 * math.pi * k / n
        _radial_box(bm, o, Y_AX, ang, S.SPINNER_R * 0.75, S.INLET_R - 0.005, F - 0.42, F - 0.12, 0.05, 0.15)
    return mk.to_object(name, bm, coll, mat, 30.0)


def fan(name, coll, mat, b, sign):
    bm = bmesh.new()
    o = axis_origin(b, sign)
    F = S.ENG_S_FAN
    n = S.FAN_BLADES
    for k in range(n):
        ang = 2 * math.pi * (k + 0.5) / n
        _radial_box(bm, o, Y_AX, ang, S.SPINNER_R, S.FAN_R - 0.01, F + 0.02, F + 0.20, 0.012, 0.75)
    return mk.to_object(name, bm, coll, mat, 25.0)


def fod_guard(name, coll, mat, b, sign):
    """Wire-mesh dome over the inlet: radial wires and rings."""
    o = axis_origin(b, sign)
    L = S.ENG_S_LIP
    R = S.NAC_R - 0.02
    objs = []

    def pt(t, ang):
        # dome: from the lip rim (t = 0) to the apex (t = 1) 0.55 m ahead
        r = R * math.cos(0.5 * math.pi * t)
        x = L - 0.02 - 0.55 * math.sin(0.5 * math.pi * t)
        return o + Vector((r * math.cos(ang), x, r * math.sin(ang)))
    bm_all = []
    for k in range(24):
        ang = 2 * math.pi * k / 24
        bm_all.append([pt(t, ang) for t in np.linspace(0.0, 0.96, 8)])
    for i, pts in enumerate(bm_all):
        objs.append(mk.tube(f"{name}_w{i}", coll, pts, 0.010, mat, seg=5))
    for t in (0.0, 0.25, 0.5, 0.75):
        ring = [pt(t, 2 * math.pi * k / 48) for k in range(49)]
        objs.append(mk.tube(f"{name}_r{t}", coll, ring, 0.012 if t == 0.0 else 0.009, mat, seg=5))
    from lib import bl
    return bl.join(objs, name)


# ---------------------------------------------------------------------------
# pylon
# ---------------------------------------------------------------------------

def pylon_section(b, n=26):
    """(s, z) round the pylon section at span b: upper surface from the
    blunt rear face forward round the leading edge and back along the lower
    surface (rounded tip)."""
    Pd = S.PYLON
    s0, s1 = Pd["s0"], Pd["s1"]
    hs = Pd["half_span"]
    f = 1.0
    tip0 = hs - 0.9
    if b > tip0:
        u = min(1.0, (b - tip0) / 0.9)
        f = math.sqrt(max(0.0, 1 - u * u))
    xs = s0 + (s1 - s0) * (0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, n)))
    zm = 0.5 * (Pd["upper"](xs) + Pd["lower"](xs))
    up = zm + (Pd["upper"](xs) - zm) * max(f, 0.08)
    lo = zm + (Pd["lower"](xs) - zm) * max(f, 0.08)
    sc = 0.5 * (s0 + s1)
    xs = sc + (xs - sc) * (0.30 + 0.70 * f)
    out = [(float(x), float(z)) for x, z in zip(xs[::-1], up[::-1])]
    out += [(float(x), float(z)) for x, z in zip(xs[1:-1], lo[1:-1])]
    return out


def build_pylon(coll, mat, sign, name):
    hs = S.PYLON["half_span"]
    bs = list(np.linspace(0.0, hs - 0.9, 30)) + [hs - 0.9 + 0.9 * math.sin(0.5 * math.pi * i / 10) for i in range(1, 10)]
    bs.append(hs - 0.01)
    rings = [[P(s, sign * b, z) for s, z in pylon_section(b)] for b in bs]
    if sign < 0:
        rings = [list(reversed(r)) for r in rings]
    return mk.solid_loft(name, coll, rings, mat, cap0="flat", cap1="fan", smooth=35.0,
                         vparam=np.array(bs) / hs)


def build(coll, mats, game=True):
    out = {}
    prof = nacelle_profile()
    for sign, sx in ((1, "L"), (-1, "R")):
        out[f"EnginePylon_{sx}"] = build_pylon(coll, mats["nacelle"], sign, f"EnginePylon_{sx}")
        for k, b in enumerate(S.ENG_B, 1):
            o = axis_origin(b, sign)
            nm = f"Nacelle_{k}_{sx}"
            out[nm] = mk.revolve_profile(nm, coll, prof, o, Y_AX, mats["nacelle"], seg=48, smooth=40.0)
            out[f"Spinner_{k}_{sx}"] = spinner(f"Spinner_{k}_{sx}", coll, mats["spinner"], b, sign)
            out[f"Plug_{k}_{sx}"] = plug(f"Plug_{k}_{sx}", coll, mats["exhaust"], b, sign)
            if game:
                out[f"IGV_{k}_{sx}"] = igv(f"IGV_{k}_{sx}", coll, mats["inlet"], b, sign)
                out[f"Fan_{k}_{sx}"] = fan(f"Fan_{k}_{sx}", coll, mats["fan"], b, sign)
                if (sx, k) == S.FOD_GUARD:
                    out[f"FODGuard_{k}_{sx}"] = fod_guard(f"FODGuard_{k}_{sx}", coll, mats["wire"], b, sign)
    return out
