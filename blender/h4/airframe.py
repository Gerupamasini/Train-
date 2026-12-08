"""Tail (fin and rudder with two trim tabs, tailplane mounted on the fin
with elevators and two trim tabs a side), wing-tip floats on single
streamlined pylons, and the radio masts of the H-4."""
import math

import bmesh
import numpy as np
from mathutils import Vector

import spec as S
import wing as W
import hull as H
from geom import P, symmetric_airfoil
import mk


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def side_prism(name, coll, pts_sz, y0=-3.0, y1=3.0):
    """Prism from a side-view polygon [(s, z)] extruded across y (cutter)."""
    bm = bmesh.new()
    a = [bm.verts.new(P(s, y0, z)) for s, z in pts_sz]
    b = [bm.verts.new(P(s, y1, z)) for s, z in pts_sz]
    n = len(pts_sz)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(a)
    bm.faces.new(list(reversed(b)))
    return mk.to_object(name, bm, coll)


def plan_prism(name, coll, pts_sb, sign=1, z0=8.0, z1=15.0):
    bm = bmesh.new()
    a = [bm.verts.new(P(s, sign * b, z0)) for s, b in pts_sb]
    c = [bm.verts.new(P(s, sign * b, z1)) for s, b in pts_sb]
    n = len(pts_sb)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], c[j], c[i]))
    bm.faces.new(a)
    bm.faces.new(list(reversed(c)))
    return mk.to_object(name, bm, coll)


def split_surface(main, coll, cut_in_pts, cut_out_pts, name, maker):
    """Separate a control surface from `main` using two prisms."""
    from lib import bl
    piece = bl.duplicate(main, name)
    bl.boolean(piece, [maker("c_in_" + name, coll, cut_in_pts)], "INTERSECT")
    bl.boolean(main, [maker("c_out_" + name, coll, cut_out_pts)], "DIFFERENCE")
    return piece


def _interp_outline(pts, z):
    zs = [p[1] for p in pts]
    ss = [p[0] for p in pts]
    if zs[0] > zs[-1]:
        zs, ss = zs[::-1], ss[::-1]
    return float(np.interp(z, zs, ss))


def fin_span(z):
    """(le, te) of the fin at height z."""
    return _interp_outline(S.FIN_LE, z), _interp_outline(S.FIN_TE, z)


def rudder_hinge(z):
    (s0, z0), (s1, z1) = S.RUDDER["hinge0"], S.RUDDER["hinge1"]
    return s0 + (s1 - s0) * (z - z0) / (z1 - z0)


# ---------------------------------------------------------------------------
# fin and rudder
# ---------------------------------------------------------------------------

def fin(coll, mats, game=True):
    F = S.FIN
    z_top = F["z_top"]
    z_bot = F["z_root"]
    z_r = z_top - 0.9
    zs = list(np.linspace(z_bot, z_r, 30)) + [z_r + (z_top - z_r) * math.sin(0.5 * math.pi * i / 10)
                                               for i in range(1, 10)]
    zs.append(z_top - 0.004)
    rings = []
    for z in zs:
        le, te = fin_span(min(z, z_top - 0.004))
        c = max(te - le, 0.02)
        f = (z - z_bot) / (z_top - z_bot)
        tc = F["tc_root"] + (F["tc_top"] - F["tc_root"]) * f
        # the chord shrinks to the rounded top: keep the thickness of the
        # last full section so the top stays a smooth cap
        foil = symmetric_airfoil(56, t=tc, te_thick=0.004)
        rings.append([P(le + x * c, -y * c, z) for x, y in foil])
    tip = P(sum(fin_span(z_top - 0.004)) / 2, 0.0, z_top)
    ob = mk.solid_loft("Fin", coll, rings, mats["skin"], cap0="flat", cap1="fan", tip1=tip, smooth=30.0)
    out = {"Fin": ob}
    if not game:
        return out
    g = 0.03
    zr0 = S.RUDDER["z_bottom"]

    def rpoly(d):
        z0, z1 = zr0 + d, z_top + 1.0
        return [(rudder_hinge(z0) + d, z0), (rudder_hinge(z1) + d, z1), (70.0, z1), (70.0, z0)]
    rud = split_surface(ob, coll, rpoly(+g), rpoly(-g / 2), "Rudder", side_prism)
    out["Rudder"] = rud
    for k, (z0, z1) in enumerate(S.RUDDER_TABS):
        def tpoly(d, z0=z0, z1=z1):
            pts = []
            for z in np.linspace(z0 + d, z1 - d, 6):
                pts.append((fin_span(z)[1] - S.RUDDER_TAB_CHORD + d, z))
            return pts + [(70.0, z1 - d), (70.0, z0 + d)]
        out[f"RudderTab{k}"] = split_surface(rud, coll, tpoly(+0.02), tpoly(-0.01), f"RudderTab{k}", side_prism)
    return out


# ---------------------------------------------------------------------------
# tailplane and elevators
# ---------------------------------------------------------------------------

def tp_planform(b):
    return float(S.TP_LE(b)), float(S.TP_TE(b))


def tailplane(coll, mats, game=True):
    T = S.TAILPLANE
    out = {}
    hs = T["half_span"]
    bk = hs * 16.1 / 17.45          # start of the rounded tip
    bs = list(np.linspace(0.0, bk, 34)) + list(np.linspace(bk, hs - 0.004, 14)[1:])
    for sign, sx in ((+1, "L"), (-1, "R")):
        rings = []
        for b in bs:
            le, te = tp_planform(b)
            c = max(te - le, 0.03)
            tc = T["t_root"] + (T["t_tip"] - T["t_root"]) * b / hs
            foil = symmetric_airfoil(48, t=tc, te_thick=0.004)
            rings.append([P(le + x * c, sign * b, T["z"] + y * c) for x, y in foil])
        if sign < 0:
            rings = [list(reversed(r)) for r in rings]
        tip = P(sum(tp_planform(hs - 0.004)) / 2, sign * hs, T["z"])
        rect = (0.0, 0.0, 0.5, 1.0) if sign > 0 else (0.5, 0.0, 1.0, 1.0)
        ob = mk.solid_loft(f"Tailplane_{sx}", coll, rings, mats["skin"], cap0="flat", cap1="fan", tip1=tip,
                           uv_rect=rect, vparam=np.array(bs) / hs, smooth=30.0)
        out[f"Tailplane_{sx}"] = ob
        if not game:
            continue
        g = 0.03
        E = S.ELEVATOR

        def epoly(d, b0=E["b0"], b1=E["b1"], hinge=lambda b: float(S.TP_HINGE(b))):
            pts = []
            for i in range(13):
                b = b0 - d + (b1 - b0 + 2 * d) * i / 12
                pts.append((hinge(b) - d, b))
            pts += [(70.0, b1 + d), (70.0, b0 - d)]
            return pts
        elev = split_surface(ob, coll, epoly(-g), epoly(+g / 2), f"Elevator_{sx}",
                             lambda n, c, p, sg=sign: plan_prism(n, c, p, sg))
        out[f"Elevator_{sx}"] = elev
        for k, (b0, b1) in enumerate(S.ELEVATOR_TABS):
            def th(b):
                return tp_planform(b)[1] - S.ELEVATOR_TAB_CHORD
            tab = split_surface(elev, coll, epoly(-0.02, b0, b1, th), epoly(0.01, b0, b1, th),
                                f"ElevatorTab{k}_{sx}", lambda n, c, p, sg=sign: plan_prism(n, c, p, sg))
            out[tab.name] = tab
    return out


# ---------------------------------------------------------------------------
# wing-tip floats on single streamlined pylons
# ---------------------------------------------------------------------------

def float_section(t):
    """(keel z, chine z, half beam, deck z) at fraction t along the float:
    rounded bow, parallel body, step, tapered stern (photographs)."""
    F = S.FLOAT
    zb, D, B = F["z_bottom"], F["depth"], F["beam"] / 2
    tf = F["step_frac"]
    if t < 0.30:
        hb = B * math.sqrt(max(0.0, 1 - ((0.30 - t) / 0.30) ** 2)) ** 0.9
    elif t < 0.58:
        hb = B
    else:
        hb = B * (1 - 0.90 * ((t - 0.58) / 0.42) ** 1.4)
    if t <= tf:
        zk = zb + 0.95 * ((0.30 - t) / 0.30) ** 2.2 if t < 0.30 else zb
    else:
        zk = zb + 0.16 + 0.95 * ((t - tf) / (1 - tf)) ** 1.25
    deck_peak = zb + D
    if t < 0.36:
        zt = deck_peak - 0.85 * ((0.36 - t) / 0.36) ** 2.0
    else:
        zt = deck_peak - 0.55 * ((t - 0.36) / 0.64) ** 1.5
    zc = min(zk + hb * math.tan(math.radians(22)), zt - 0.1)
    return zk, zc, max(hb, 0.004), zt


def float_ring(t, b0, sign, n_b=10, n_s=8, n_t=16):
    F = S.FLOAT
    s = F["s_nose"] + F["length"] * t
    zk, zc, hb, zt = float_section(t)
    half = []
    for i in range(n_b):
        u = i / (n_b - 1)
        half.append((hb * u, zk + (zc - zk) * u ** 1.15))
    zs = zc + 0.45 * (zt - zc)
    for i in range(1, n_s):
        u = i / (n_s - 1)
        half.append((hb * (1 - 0.04 * u * u), zc + (zs - zc) * u))
    hs = hb * 0.96
    for i in range(1, n_t):
        th = 0.5 * math.pi * i / (n_t - 1)
        half.append((hs * math.cos(th) ** 0.85, zs + (zt - zs) * math.sin(th) ** 1.0))
    half[-1] = (0.0, zt)
    ring = [(y, z) for y, z in half] + [(-y, z) for y, z in reversed(half[1:-1])]
    return [P(s, sign * (b0 + y), z) for y, z in ring], s


def float_body(sign, coll, mat):
    F = S.FLOAT
    tf = F["step_frac"]
    ts = list(0.004 + (0.30 - 0.004) * (1 - np.cos(np.linspace(0, math.pi / 2, 22)))) + \
        list(np.linspace(0.30, tf, 14)[1:]) + list(np.linspace(tf + 0.004, 0.996, 26))
    rings = [float_ring(t, F["b"], sign)[0] for t in ts]
    if sign < 0:
        rings = [list(reversed(r)) for r in rings]
    z0 = float_section(0.0)
    nose = P(F["s_nose"] - 0.01, sign * F["b"], 0.5 * (z0[3] + z0[0]))
    z1 = float_section(1.0)
    tail = P(F["s_nose"] + F["length"] + 0.02, sign * F["b"], z1[0] + 0.10)
    return mk.solid_loft(f"Float_{'L' if sign > 0 else 'R'}", coll, rings, mat, cap0="fan", cap1="fan",
                         tip0=nose, tip1=tail, smooth=40.0)


def float_deck_z(s):
    F = S.FLOAT
    t = (s - F["s_nose"]) / F["length"]
    return float_section(t)[3]


def float_pylon(sign, coll, mats):
    """Single streamlined pylon from the float deck into the wing, swept and
    tapered (side and front photographs)."""
    F, Y = S.FLOAT, S.FLOAT_PYLON
    b = F["b"]
    zs = []
    zf = min(float_deck_z(Y["s0_float"]), float_deck_z(Y["s1_float"])) - 0.25
    zw = W.surface_z(0.5 * (Y["s0_wing"] + Y["s1_wing"]), b, "lower") + 0.35
    rings = []
    for k in range(12):
        t = k / 11
        z = zf + (zw - zf) * t
        s0 = Y["s0_float"] + (Y["s0_wing"] - Y["s0_float"]) * t
        s1 = Y["s1_float"] + (Y["s1_wing"] - Y["s1_float"]) * t
        c = s1 - s0
        th = Y["t"] * (0.85 + 0.15 * t)
        foil = symmetric_airfoil(40, t=th / c, te_thick=0.01)
        rings.append([P(s0 + x * c, sign * b - y * c, z) for x, y in foil])
    if sign < 0:
        rings = [list(reversed(r)) for r in rings]
    return mk.solid_loft(f"FloatPylon_{'L' if sign > 0 else 'R'}", coll, rings, mats["float"],
                         cap0="flat", cap1="flat", smooth=35.0)


# ---------------------------------------------------------------------------
# masts and aerials
# ---------------------------------------------------------------------------

def masts(coll, mats):
    out = {}
    for k, M in enumerate(S.MASTS):
        s = M["s"]
        z0 = float(S.TOP(s)) - 0.05
        p0, p1 = P(s, 0, z0), P(s + 0.25, 0, z0 + M["h"])
        out[f"Mast_{k}"] = mk.tube(f"Mast_{k}", coll, [p0, p0.lerp(p1, 0.5), p1],
                                   lambda i: (0.06, 0.045, 0.03)[i], mats["metal"], seg=10)
    # aerial wire from the forward mast to the fin top
    a = P(S.MASTS[0]["s"] + 0.25, 0, float(S.TOP(S.MASTS[0]["s"])) - 0.05 + S.MASTS[0]["h"])
    zt = S.FIN["z_top"] - 1.2
    b = P(fin_span(zt)[0] + 0.6, 0, zt)
    m1 = P(S.MASTS[1]["s"] + 0.25, 0, float(S.TOP(S.MASTS[1]["s"])) - 0.05 + S.MASTS[1]["h"])
    out["Aerial_0"] = mk.tube("Aerial_0", coll, [a, m1], 0.008, mats["wire"], seg=5)
    out["Aerial_1"] = mk.tube("Aerial_1", coll, [m1, b], 0.008, mats["wire"], seg=5)
    return out


def build(coll, mats, game=True):
    out = {}
    out.update(fin(coll, mats, game))
    out.update(tailplane(coll, mats, game))
    for sign in (+1, -1):
        sx = "L" if sign > 0 else "R"
        out[f"Float_{sx}"] = float_body(sign, coll, mats["float"])
        out[f"FloatPylon_{sx}"] = float_pylon(sign, coll, mats)
    out.update(masts(coll, mats))
    return out
