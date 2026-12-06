"""Tail surfaces, tailplane fairing, wing-tip floats with struts and bracing
wires, and radio masts."""
import math

import bmesh
import numpy as np
from mathutils import Vector

import spec as S
import wing as W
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
# fin and rudder
# ---------------------------------------------------------------------------

def fin(coll, mat):
    poly = S.FIN_OUTLINE + []
    z_top = max(z for _, z in poly)
    zs = list(np.linspace(4.60, 8.10, 16)) + [8.10 + (z_top - 8.10) * math.sin(0.5 * math.pi * i / 10) for i in range(1, 10)]
    zs.append(z_top - 0.003)
    rings = []
    for z in zs:
        le, te = outline_span(poly + [(23.18, 4.60)], z)
        c = te - le
        f = (z - 4.60) / (z_top - 4.60)
        tc = S.FIN["tc_root"] + (S.FIN["tc_top"] - S.FIN["tc_root"]) * f
        foil = symmetric_airfoil(40, t=tc, te_thick=0.006)
        rings.append([P(le + x * c, -y * c, z) for x, y in foil])
    tip = P(sum(outline_span(poly + [(23.18, 4.60)], z_top - 0.003)) / 2, 0, z_top)
    ob = mk.solid_loft("Fin", coll, rings, mat, cap0="flat", cap1="fan", tip1=tip, smooth=30.0)
    g = 0.012
    h, hz0, hs, hz1 = S.FIN["s_hinge"], S.FIN["horn_z0"], S.FIN["horn_s"], S.FIN["horn_z1"]
    ht = S.FIN["horn_top"]
    z_bot = 5.02

    def rpoly(d):
        return [(h + d, z_bot + d), (h + d, hz0 + d), (hs + d, hz0 + d), (hs + d, hz1 - d * 0.5),
                (ht[0] + d, ht[1] - d * 0.3), (ht[0] + 0.6, 10.0), (29.0, 10.0), (29.0, z_bot + d)]
    rud = split_surface(ob, coll, rpoly(+g), rpoly(-g), "Rudder", side_prism)
    return ob, rud


# ---------------------------------------------------------------------------
# tailplane and elevators
# ---------------------------------------------------------------------------

def tp_planform(b):
    T = S.TAILPLANE
    f = b / T["half_span"]
    le = T["s_le_root"] + (T["s_le_tip"] - T["s_le_root"]) * f
    te = T["s_te_root"] + (T["s_te_tip"] - T["s_te_root"]) * f
    R = 0.85
    b_r = T["half_span"] - R
    if b > b_r:
        u = min(1.0, (b - b_r) / R)
        k = math.sqrt(max(0.0, 1 - u * u))
        sc = le + 0.40 * (te - le)
        le, te = sc - (sc - le) * k, sc + (te - sc) * k
    return le, te


def tailplane(coll, mat):
    T = S.TAILPLANE
    out = {}
    hs = T["half_span"]
    bs = list(np.linspace(0.0, hs - 0.85, 12)) + [hs - 0.85 + 0.85 * math.sin(0.5 * math.pi * i / 10) for i in range(1, 10)]
    bs.append(hs - 0.003)
    for sign, sx in ((+1, "L"), (-1, "R")):
        rings = []
        for b in bs:
            le, te = tp_planform(b)
            c = max(te - le, 1e-3)
            tc = 0.10 - 0.025 * b / hs
            foil = symmetric_airfoil(40, t=tc, te_thick=0.006)
            ring = [P(le + x * c, sign * b, T["z"] + y * c) for x, y in foil]
            rings.append(ring)
        tip = P(sum(tp_planform(hs - 0.003)) / 2, sign * hs, T["z"])
        rect = (0, 0, 0.5, 1) if sign > 0 else (0.5, 0, 1, 1)
        ob = mk.solid_loft(f"Tailplane_{sx}", coll, rings, mat, cap0="flat", cap1="fan", tip1=tip,
                           uv_rect=rect, vparam=np.array(bs) / hs, smooth=30.0)
        g = 0.012

        def epoly(d, sgn=sign):
            pts = []
            b0, b1 = 0.32, hs - 0.12
            for i in range(9):
                b = b0 - d + (b1 - b0 + 2 * d) * i / 8
                hng = T["hinge_root"] + (T["hinge_tip"] - T["hinge_root"]) * b / hs
                pts.append((hng - d, b))
            pts += [(29.0, b1 + d), (29.0, b0 - d)]
            return pts
        elev = split_surface(ob, coll, epoly(-g), epoly(+g), f"Elevator_{sx}",
                             lambda n, c, p, sg=sign: plan_prism(n, c, p, sg, 4.0, 5.8))
        out[f"Tailplane_{sx}"] = ob
        out[f"Elevator_{sx}"] = elev
    return out


def tail_fairing(coll, mat):
    """Spindle-shaped fillet where the tailplane passes through the fin root."""
    s0, s1 = 24.30, 27.35
    rings = []
    for i in range(24):
        t = i / 23
        s = s0 + (s1 - s0) * t
        k = math.sin(math.pi * t) ** 0.7
        hw = 0.30 * k + 0.004
        hh = 0.26 * k + 0.004
        zc = 4.80
        ring = []
        for j in range(32):
            a = 2 * math.pi * j / 32
            ring.append(P(s, hw * math.cos(a), zc + hh * math.sin(a)))
        rings.append(ring)
    return mk.solid_loft("TailFairing", coll, rings, mat, cap0="fan", cap1="fan", smooth=45.0)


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


STRUT_S = (10.37, 11.56)


def float_struts(sign, coll, mat_strut, mat_wire):
    F = S.FLOAT
    b = F["b"]
    out = []
    sx = "L" if sign > 0 else "R"
    tops, bases = [], []
    for k, s in enumerate(STRUT_S):
        zb = float_deck_z(s) - 0.05
        zt = W.surface_z(s, b, "lower") + 0.05
        n = 14
        pts = [P(s, sign * b, zb + (zt - zb) * i / (n - 1)) for i in range(n)]

        def rad(i, n=n):
            u = i / (n - 1)
            return 0.10 + 0.09 * max(0.0, (u - 0.84) / 0.16) ** 2.4 + 0.05 * max(0.0, (0.10 - u) / 0.10) ** 2
        out.append(mk.tube(f"FloatStrut_{sx}_{'F' if k == 0 else 'A'}", coll, pts, rad, mat_strut, seg=16))
        tops.append(P(s, sign * b, zt - 0.25))
        bases.append(P(s, sign * b, zb + 0.10))
    # bracing wires
    wires = []
    for k, s in enumerate(STRUT_S):
        for db in (-2.3, +2.0):
            bw = b + db
            zw = W.surface_z(s, bw, "lower")
            wires.append((bases[k] + Vector((sign * 0.10 * np.sign(db), 0, 0)), P(s, sign * bw, zw + 0.02)))
    wires.append((tops[0], bases[1]))
    wires.append((tops[1], bases[0]))
    for i, (a, c) in enumerate(wires):
        out.append(mk.tube(f"FloatWire_{sx}_{i}", coll, [a, c], 0.009, mat_wire, seg=6))
        # small streamlined fittings at the wing end
        d = (c - a).normalized()
        out.append(mk.tube(f"FloatWireFitting_{sx}_{i}", coll, [c - d * 0.16, c + d * 0.02],
                           lambda j: (0.012, 0.04)[j], mat_strut, seg=8))
    return out


# ---------------------------------------------------------------------------
# masts
# ---------------------------------------------------------------------------

def masts(coll, mat, hull_top):
    """Radio masts: forward mast with a hooked head, the main mast behind the
    flight deck and the two short masts either side of the dorsal turret, plus
    the aerial wires (main mast -> forward dorsal mast, aft dorsal mast -> fin)."""
    out = []
    heads = {}
    for nm, s, h, lean, hook in S.MASTS:
        z0 = hull_top(s) - 0.03
        p0 = P(s, 0, z0)
        p1 = P(s + lean, 0, z0 + h)
        pts = [p0, p0.lerp(p1, 0.5), p1]
        r0 = 0.055 if h > 0.9 else 0.045
        out.append(mk.tube(nm, coll, pts, lambda i, r0=r0: (r0, 0.75 * r0, 0.5 * r0)[i], mat, seg=10))
        heads[nm] = p1
        if hook > 0:     # forward-pointing hook (bow mast)
            out.append(mk.tube(nm + "_Head", coll, [p1 + Vector((0, 0.06, -0.02)), p1 + Vector((0, -hook, 0.02))],
                               0.022, mat, seg=8))
        elif hook < 0:   # short arm pointing aft and slightly up, carrying the wire
            tip = p1 + Vector((0, -hook, 0.06))
            out.append(mk.tube(nm + "_Arm", coll, [p1 + Vector((0, -0.03, -0.01)), tip], 0.016, mat, seg=8))
            heads[nm] = tip
    for k, (a, b) in enumerate(S.AERIALS):
        pa = heads.get(a) or P(*a)
        pb = heads.get(b) or P(*b)
        out.append(mk.tube(f"AerialWire{k}", coll, [pa, pb], 0.005, mat, seg=5))
    return out


def hinge_brackets(coll, mat):
    """External aileron hinge brackets under the trailing edge (Kanoya photo):
    chordwise plates hanging below the hinge line."""
    out = []
    A_ = S.AILERON
    for sign, sx in ((1, "L"), (-1, "R")):
        for k, b in enumerate(S.AILERON_BRACKETS_B):
            s_h = W.hinge_s(b, A_["chord"])
            prof = []
            for ds, dz in ((-0.42, 0.02), (0.06, 0.02), (0.06, -0.12), (0.0, -0.18), (-0.10, -0.18)):
                s = s_h + ds
                zl = W.surface_z(min(s, s_h - 0.01), b, "lower")
                prof.append((s, zl + dz))
            rings = [[P(s, sign * b + dy, z) for s, z in prof] for dy in (-0.011, 0.011)]
            out.append(mk.solid_loft(f"HingeBracket_{sx}_{k}", coll, rings, mat, cap0="flat", cap1="flat",
                                     smooth=0.0))
    return out


def build(coll, mats, hull_top):
    out = {}
    f, r = fin(coll, mats["skin"])
    out["Fin"], out["Rudder"] = f, r
    out.update(tailplane(coll, mats["skin"]))
    out["TailFairing"] = tail_fairing(coll, mats["skin"])
    for sign in (+1, -1):
        sx = "L" if sign > 0 else "R"
        out[f"Float_{sx}"] = float_body(sign, coll, mats["float"])
        for ob in float_struts(sign, coll, mats["strut"], mats["wire"]):
            out[ob.name] = ob
    for ob in masts(coll, mats["strut"], hull_top):
        out[ob.name] = ob
    for ob in hinge_brackets(coll, mats["metal"]):
        out[ob.name] = ob
    return out
