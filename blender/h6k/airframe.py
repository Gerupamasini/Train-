"""Tail (twin fins and rudders, tailplane and elevators, tailplane struts),
wing-tip floats with their N struts and bracing wires, the wing bracing
(main struts, jury struts, cabane) and the radio masts of the H6K."""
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

def side_prism(name, coll, pts_sz, y0=-2.0, y1=2.0):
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


def plan_prism(name, coll, pts_sb, sign=1, z0=3.0, z1=7.0):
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


def outline_span(poly, z):
    """Leading/trailing s of a closed side-view polygon at height z."""
    xs = []
    n = len(poly)
    for i in range(n):
        (s0, z0), (s1, z1) = poly[i], poly[(i + 1) % n]
        if (z0 - z) * (z1 - z) <= 0 and abs(z1 - z0) > 1e-9:
            xs.append(s0 + (s1 - s0) * (z - z0) / (z1 - z0))
    return min(xs), max(xs)


def split_surface(main, coll, cut_in_pts, cut_out_pts, name, maker):
    """Separate a control surface from `main` using two prisms."""
    from lib import bl
    piece = bl.duplicate(main, name)
    bl.boolean(piece, [maker("c_in_" + name, coll, cut_in_pts)], "INTERSECT")
    bl.boolean(main, [maker("c_out_" + name, coll, cut_out_pts)], "DIFFERENCE")
    return piece


# ---------------------------------------------------------------------------
# twin fins and rudders (inset at |b| = FIN_B, standing on the tailplane)
# ---------------------------------------------------------------------------

def fin(coll, mats, sign):
    sx = "L" if sign > 0 else "R"
    b = sign * S.FIN_B
    poly = S.FIN_OUTLINE
    z_top = max(z for _, z in poly)
    z_bot = S.FIN["z_root"] - 0.10            # root inside the tailplane
    zs = list(np.linspace(z_bot, 5.30, 14)) + [5.30 + (z_top - 5.30) * math.sin(0.5 * math.pi * i / 8)
                                                  for i in range(1, 8)]
    zs.append(z_top - 0.003)
    rings = []
    for z in zs:
        le, te = outline_span(poly, max(z, S.FIN["z_root"] + 0.01))
        c = te - le
        f = (z - z_bot) / (z_top - z_bot)
        tc = S.FIN["tc_root"] + (S.FIN["tc_top"] - S.FIN["tc_root"]) * f
        foil = symmetric_airfoil(40, t=tc, te_thick=0.006)
        rings.append([P(le + x * c, b - y * c, z) for x, y in foil])
    if sign < 0:
        rings = [list(reversed(r)) for r in rings]
    tip = P(sum(outline_span(poly, z_top - 0.003)) / 2, b, z_top)
    rect = (0.0, 0.0, 0.25, 1.0) if sign > 0 else (0.25, 0.0, 0.5, 1.0)
    ob = mk.solid_loft(f"Fin_{sx}", coll, rings, mats["skin"], cap0="flat", cap1="fan", tip1=tip, smooth=30.0,
                       uv_rect=rect)
    g = 0.012
    h = S.FIN["s_hinge"]
    zr0 = S.FIN["z_root"] + 0.13

    def rpoly(d):
        return [(h + d, zr0 + d), (h + d, 6.2), (26.5, 6.2), (26.5, zr0 + d)]
    rud = split_surface(ob, coll, rpoly(+g), rpoly(-g), f"Rudder_{sx}", side_prism)
    # trim tabs on the rudder trailing edge (two per rudder, side view)
    tabs = []
    ts = S.FIN["tab_s"]
    for k, (z0, z1) in enumerate(S.FIN["tabs"]):
        def tpoly(d, z0=z0, z1=z1):
            return [(ts + d, z0 + d), (ts + d, z1 - d), (26.5, z1 - d), (26.5, z0 + d)]
        tabs.append(split_surface(rud, coll, tpoly(+0.008), tpoly(-0.008), f"RudderTab{k}_{sx}", side_prism))
    return ob, rud, tabs


# ---------------------------------------------------------------------------
# tailplane and elevators
# ---------------------------------------------------------------------------

def tp_planform(b):
    T = S.TAILPLANE
    f = b / T["half_span"]
    le = T["s_le_root"] + (T["s_le_tip"] - T["s_le_root"]) * f
    te = T["s_te_root"] + (T["s_te_tip"] - T["s_te_root"]) * f
    R = T["tip_round"]
    b_r = T["half_span"] - R
    if b > b_r:
        u = min(1.0, (b - b_r) / R)
        k = math.sqrt(max(0.0, 1 - u * u))
        sc = le + 0.45 * (te - le)
        le, te = sc - (sc - le) * k, sc + (te - sc) * k
    return le, te


def tailplane(coll, mats):
    T = S.TAILPLANE
    out = {}
    hs = T["half_span"]
    R = T["tip_round"]
    bs = list(np.linspace(0.0, hs - R, 14)) + [hs - R + R * math.sin(0.5 * math.pi * i / 10) for i in range(1, 10)]
    bs.append(hs - 0.003)
    for sign, sx in ((+1, "L"), (-1, "R")):
        rings = []
        for b in bs:
            le, te = tp_planform(b)
            c = max(te - le, 1e-3)
            tc = T["t"] - 0.02 * b / hs
            foil = symmetric_airfoil(40, t=tc, te_thick=0.006)
            rings.append([P(le + x * c, sign * b, T["z"] + y * c) for x, y in foil])
        if sign < 0:
            rings = [list(reversed(r)) for r in rings]
        tip = P(sum(tp_planform(hs - 0.003)) / 2, sign * hs, T["z"])
        rect = (0.5, 0, 0.75, 1) if sign > 0 else (0.75, 0, 1, 1)
        ob = mk.solid_loft(f"Tailplane_{sx}", coll, rings, mats["skin"], cap0="flat", cap1="fan", tip1=tip,
                           uv_rect=rect, vparam=np.array(bs) / hs, smooth=30.0)
        g = 0.012

        def epoly(d, sgn=sign):
            pts = []
            b0, b1 = 0.50, hs - 0.10
            for i in range(9):
                b = b0 - d + (b1 - b0 + 2 * d) * i / 8
                pts.append((T["hinge"] - d, b))
            pts += [(27.0, b1 + d), (27.0, b0 - d)]
            return pts
        elev = split_surface(ob, coll, epoly(-g), epoly(+g), f"Elevator_{sx}",
                             lambda n, c, p, sg=sign: plan_prism(n, c, p, sg, 2.6, 3.8))
        # cut-outs in the elevator round the fin roots
        out[f"Tailplane_{sx}"] = ob
        out[f"Elevator_{sx}"] = elev
    return out


def tailplane_struts(coll, mats):
    """One streamlined strut each side from the rear hull to the tailplane."""
    out = {}
    for sign, sx in ((1, "L"), (-1, "R")):
        s0, z0 = 22.55, 2.05
        y0 = H.surface_y(s0, z0) - 0.03
        b1 = 1.85
        le, te = tp_planform(b1)
        s1 = le + 0.30 * (te - le)
        z1 = S.TAILPLANE["z"] - 0.10
        out[f"TailStrut_{sx}"] = mk.streamline_strut(f"TailStrut_{sx}", coll, P(s0, sign * y0, z0),
                                                    P(s1, sign * b1, z1), 0.16, 0.055, mats["strut"])
    return out


# ---------------------------------------------------------------------------
# wing-tip floats
# ---------------------------------------------------------------------------

def float_section(t):
    """(keel z, chine z, half beam, deck z) at fraction t along the float."""
    F = S.FLOAT
    zb, D, B = F["z_bottom"], F["depth"], F["beam"] / 2
    tf = F["step_frac"]
    # plan: rounded bow, parallel middle, tapered stern
    if t < 0.38:
        hb = B * math.sqrt(max(0.0, 1 - ((0.38 - t) / 0.38) ** 2))
    elif t < 0.60:
        hb = B
    else:
        hb = B * (1 - 0.88 * ((t - 0.60) / 0.40) ** 1.3)
    if t <= tf:
        zk = zb + 0.30 * ((tf - t) / tf) ** 2.0
    else:
        zk = zb + 0.06 + 0.42 * ((t - tf) / (1 - tf)) ** 1.2
    deck_peak = zb + D
    if t < 0.42:
        zt = deck_peak - 0.28 * ((0.42 - t) / 0.42) ** 2.0
    else:
        zt = deck_peak - 0.34 * ((t - 0.42) / 0.58) ** 1.6
    zc = min(zk + hb * math.tan(math.radians(24)), zt - 0.05)
    return zk, zc, max(hb, 0.004), zt


def float_ring(t, b0, sign, n_b=8, n_s=6, n_t=12):
    F = S.FLOAT
    s = F["s_nose"] + F["length"] * t
    zk, zc, hb, zt = float_section(t)
    half = []
    for i in range(n_b):
        u = i / (n_b - 1)
        half.append((hb * u, zk + (zc - zk) * u ** 1.15))
    zs = zc + 0.55 * (zt - zc)
    for i in range(1, n_s):
        u = i / (n_s - 1)
        half.append((hb * (1 - 0.06 * u * u), zc + (zs - zc) * u))
    hs = hb * 0.94
    for i in range(1, n_t):
        th = 0.5 * math.pi * i / (n_t - 1)
        half.append((hs * math.cos(th) ** 0.8, zs + (zt - zs) * math.sin(th) ** 1.0))
    half[-1] = (0.0, zt)
    ring = [(y, z) for y, z in half] + [(-y, z) for y, z in reversed(half[1:-1])]
    return [P(s, sign * (b0 + y), z) for y, z in ring], s


def float_body(sign, coll, mat):
    F = S.FLOAT
    tf = F["step_frac"]
    ts = list(np.linspace(0.004, tf, 30)) + list(np.linspace(tf + 0.004, 0.996, 24))
    rings = [float_ring(t, F["b"], sign)[0] for t in ts]
    if sign < 0:
        rings = [list(reversed(r)) for r in rings]
    nose = P(F["s_nose"] - 0.02, sign * F["b"], 0.5 * (float_section(0.0)[3] + float_section(0.0)[0]))
    tail = P(F["s_nose"] + F["length"] + 0.01, sign * F["b"], float_section(1.0)[0] + 0.12)
    return mk.solid_loft(f"Float_{'L' if sign > 0 else 'R'}", coll, rings, mat, cap0="fan", cap1="fan",
                         tip0=nose, tip1=tail, smooth=40.0)


def float_deck_z(s):
    F = S.FLOAT
    t = (s - F["s_nose"]) / F["length"]
    return float_section(t)[3]



def float_struts(sign, coll, mats):
    """N struts: two uprights from the float deck to the wing, an inboard
    and an outboard diagonal from each upright foot, X wires between the
    uprights (three-view front and side views)."""
    F = S.FLOAT
    b = F["b"]
    out = []
    sx = "L" if sign > 0 else "R"
    feet = []
    for k, s in enumerate(S.FLOAT_STRUT_S):
        zb = float_deck_z(s) - 0.05
        zt = W.surface_z(s, b, "lower") + 0.06
        out.append(mk.streamline_strut(f"FloatStrut_{sx}_{'F' if k == 0 else 'A'}", coll, P(s, sign * b, zb),
                                       P(s, sign * b, zt), 0.20, 0.07, mats["strut"]))
        feet.append((s, zb + 0.12, zt))
    for k, (s, zf, zt) in enumerate(feet):
        for j, bw in enumerate(S.FLOAT_DIAG_B):
            sw = s + 0.15
            zw = W.surface_z(sw, bw, "lower") + 0.04
            out.append(mk.streamline_strut(f"FloatStrut_{sx}_D{k}{j}", coll, P(s, sign * (b + 0.03 * (1 if bw > b else -1)), zf),
                                           P(sw, sign * bw, zw), 0.14, 0.05, mats["strut"]))
    (s0, f0, t0), (s1, f1, t1) = feet
    for i, (a, c) in enumerate(((P(s0, sign * b, f0 + 0.05), P(s1, sign * b, t1 - 0.12)),
                                (P(s1, sign * b, f1 + 0.05), P(s0, sign * b, t0 - 0.12)))):
        out.append(mk.tube(f"FloatWire_{sx}_{i}", coll, [a, c], 0.008, mats["wire"], seg=6))
    return out


# ---------------------------------------------------------------------------
# wing bracing
# ---------------------------------------------------------------------------

def main_struts(coll, mats):
    """Parallel pair of streamlined struts each side from the hull side to
    the wing at |b| 8.3, each with a jury strut to the wing at |b| 4.16."""
    out = {}
    for sign, sx in ((1, "L"), (-1, "R")):
        for k, (s_h, s_w) in enumerate(S.MAIN_STRUTS):
            zf = S.MAIN_STRUT_FOOT_Z
            yf = H.surface_y(s_h, zf) - 0.04
            bw = S.MAIN_STRUT_TOP_B
            zw = W.surface_z(s_w, bw, "lower") + 0.05
            p0, p1 = P(s_h, sign * yf, zf), P(s_w, sign * bw, zw)
            nm = f"MainStrut_{sx}_{'F' if k == 0 else 'A'}"
            out[nm] = mk.streamline_strut(nm, coll, p0, p1, 0.30, 0.10, mats["strut"])
            # foot fitting on the hull side
            out[nm + "_Foot"] = mk.revolve_profile(nm + "_Foot", coll,
                                                   [(0.0, 0.0), (0.0, 0.10), (0.10, 0.085), (0.16, 0.05), (0.20, 0.0)],
                                                   p0 - (p1 - p0).normalized() * 0.04, (p1 - p0), mats["strut"],
                                                   seg=16, smooth=50.0)
            # jury strut from the main strut up to the wing
            J = S.JURY
            t = (J["b_strut"] - yf) / (bw - yf)
            pj = p0.lerp(p1, t)
            s_j = s_h + (s_w - s_h) * t
            zj = W.surface_z(s_j, J["b_wing"], "lower") + 0.04
            nm = f"JuryStrut_{sx}_{'F' if k == 0 else 'A'}"
            out[nm] = mk.streamline_strut(nm, coll, pj, P(s_j, sign * J["b_wing"], zj), 0.16, 0.055, mats["strut"])
    return out


def cabane(coll, mats):
    """Two A-frames (front and rear spar) from the deck to the wing centre,
    with an X brace between them on each side (side view)."""
    out = {}
    Cb = S.CABANE
    tops = {}
    for k, s in enumerate(Cb["s"]):
        for sign, sx in ((1, "L"), (-1, "R")):
            fb = Cb["foot_b"]
            zf = H.roof_z(s, fb) - 0.03
            zt = W.surface_z(s + 0.05, Cb["top_b"], "lower") + 0.05
            p0, p1 = P(s, sign * fb, zf), P(s + 0.05, sign * Cb["top_b"], zt)
            nm = f"Cabane_{'F' if k == 0 else 'A'}{sx}"
            out[nm] = mk.streamline_strut(nm, coll, p0, p1, 0.24, 0.08, mats["strut"])
            tops[(k, sign)] = (p0, p1)
    for sign, sx in ((1, "L"), (-1, "R")):
        (f0, t0), (f1, t1) = tops[(0, sign)], tops[(1, sign)]
        for i, (a, c) in enumerate(((f0.lerp(t0, 0.1), f1.lerp(t1, 0.85)), (f1.lerp(t1, 0.1), f0.lerp(t0, 0.85)))):
            nm = f"CabaneBrace_{sx}{i}"
            out[nm] = mk.tube(nm, coll, [a, c], 0.025, mats["strut"], seg=8)
    return out


# ---------------------------------------------------------------------------
# masts and aerials
# ---------------------------------------------------------------------------

def masts(coll, mats):
    out = {}
    # bow mast (H6K5 photos) with a short T-head
    M = S.BOW_MAST
    z0 = S.TOP(M["s"]) - 0.03
    p0, p1 = P(M["s"], 0, z0), P(M["s"] + 0.10, 0, z0 + M["h"])
    out["Mast_Bow"] = mk.tube("Mast_Bow", coll, [p0, p0.lerp(p1, 0.5), p1],
                              lambda i: (0.045, 0.034, 0.024)[i], mats["metal"], seg=10)
    out["Mast_Bow_Head"] = mk.tube("Mast_Bow_Head", coll, [p1 + Vector((0, -M["arm"] / 2, 0)),
                                                         p1 + Vector((0, M["arm"] / 2, 0))], 0.022, mats["metal"], seg=8)
    # aerial mast on the wing centre, wires to both fin tops
    A = S.AERIAL_MAST
    zw = W.surface_z(A["s"], 0.0, "upper") - 0.02
    q0, q1 = P(A["s"], 0, zw), P(A["s"] + 0.08, 0, zw + A["h"])
    out["Mast_Wing"] = mk.tube("Mast_Wing", coll, [q0, q1], lambda i: (0.04, 0.02)[i], mats["metal"], seg=10)
    z_top = max(z for _, z in S.FIN_OUTLINE)
    for sign, sx in ((1, "L"), (-1, "R")):
        tgt = P(23.9, sign * S.FIN_B, z_top - 0.03)
        out[f"Aerial_{sx}"] = mk.tube(f"Aerial_{sx}", coll, [q1, tgt], 0.006, mats["wire"], seg=5)
    out["Aerial_Bow"] = mk.tube("Aerial_Bow", coll, [p1 + Vector((0, M["arm"] / 2, 0)), q1], 0.006, mats["wire"], seg=5)
    return out


def build(coll, mats):
    out = {}
    for sign in (+1, -1):
        f, r, tabs = fin(coll, mats, sign)
        out[f.name], out[r.name] = f, r
        for t in tabs:
            out[t.name] = t
    out.update(tailplane(coll, mats))
    out.update(tailplane_struts(coll, mats))
    for sign in (+1, -1):
        sx = "L" if sign > 0 else "R"
        out[f"Float_{sx}"] = float_body(sign, coll, mats["float"])
        for ob in float_struts(sign, coll, mats):
            out[ob.name] = ob
    out.update(main_struts(coll, mats))
    out.update(cabane(coll, mats))
    out.update(masts(coll, mats))
    return out
