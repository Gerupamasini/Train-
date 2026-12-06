"""Engines of the H6K5: Mitsubishi Kinsei 51/53 14-cylinder two-row radials
(1,218 mm diameter) in short NACA cowlings at the wing leading edge, with
cowl flaps, exhaust stubs, carburettor intake and oil-cooler scoop; the
nacelle fairing runs back over the upper wing surface (three-view top and
side views; in-flight photographs); spinners and three-blade constant-speed
propellers.
"""
import math

import bmesh
import numpy as np
from mathutils import Vector

import spec as S
import wing as W
from geom import P, airfoil
import mk

AX = Vector((0, -1, 0))        # thrust axis points forward (towards -Y)

# cowling profile for a 0.75 m radius (x aft from the lip, r): outer skin
# front to back, then the inner skin back to front
_COWL_OUT = [(0.000, 0.590), (0.005, 0.612), (0.020, 0.640), (0.050, 0.672), (0.100, 0.705),
             (0.160, 0.728), (0.240, 0.744), (0.340, 0.751), (0.600, 0.755), (0.900, 0.754),
             (1.200, 0.748)]
_COWL_IN = [(1.200, 0.712), (0.600, 0.716), (0.300, 0.708), (0.200, 0.694), (0.130, 0.668),
            (0.080, 0.632), (0.045, 0.602), (0.020, 0.584), (0.006, 0.580)]


def _k():
    return S.COWL_D / 1.50


def cowl_r(x):
    """Outer radius of the cowling x metres behind the lip."""
    xs, rs = zip(*_COWL_OUT)
    return float(np.interp(x / (S.COWL_LEN / 1.20), xs, rs)) * _k()


def cowl_r_in(x):
    xs, rs = zip(*_COWL_IN[::-1])
    return float(np.interp(x / (S.COWL_LEN / 1.20), xs, rs)) * _k()


def stations(e):
    lip = S.S_LIP
    return dict(spinner0=S.S_SPINNER, prop=S.S_PROP, lip=lip, cowl1=lip + S.COWL_LEN,
                flap1=lip + S.COWL_LEN + S.COWL_FLAP_LEN, le=S.WING_LE(e["b"]))


def _frame(e, sign):
    """Local frame of one engine: point(x aft of lip, lateral outboard, up)."""
    st = stations(e)

    def pt(x, lat, up):
        return P(st["lip"] + x, sign * (e["b"] + lat), e["z"] + up)
    return pt


def _smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def _se(c, n):
    return math.copysign(abs(c) ** (2.0 / n), c)


def cowl_flaps(e, sign, coll, mat, n=20):
    """Closed cowl flaps: slightly converging segments with hairline gaps."""
    b, z = e["b"], e["z"]
    st = stations(e)
    R0 = cowl_r(S.COWL_LEN) - 0.002
    R1 = R0 - 0.010
    bm = bmesh.new()
    s0 = st["cowl1"] - 0.01
    Lf = S.COWL_FLAP_LEN + 0.01
    for i in range(n):
        a0 = 2 * math.pi * (i + 0.012) / n
        a1 = 2 * math.pi * (i + 0.988) / n
        quads = []
        for (x, r) in ((0.0, R0), (Lf, R1)):
            for a in (a0, a1):
                quads.append((x, r, a))
        vs = []
        for dr in (0.0, -0.010):
            for (x, r, a) in quads:
                vs.append(bm.verts.new(P(s0 + x, sign * (b + (r + dr) * math.cos(a)), z + (r + dr) * math.sin(a))))
        o0, o1, o2, o3, i0, i1, i2, i3 = vs
        for f in ((o0, o1, o3, o2), (i2, i3, i1, i0), (o0, o2, i2, i0), (o1, i1, i3, o3),
                  (o0, i0, i1, o1), (o2, o3, i3, i2)):
            bm.faces.new(f)
    return mk.to_object(f"CowlFlaps_{e['name']}_{'L' if sign > 0 else 'R'}", bm, coll, mat, 30.0)


def finned_cylinder_profile(r_barrel=0.072, r_fin=0.098, length=0.30, n_fins=11, head=0.08):
    """Profile (x radial outward, r) for an air-cooled cylinder."""
    prof = [(0.0, 0.0), (0.0, r_barrel)]
    pitch = (length - head) / n_fins
    x = 0.02
    for i in range(n_fins):
        prof += [(x, r_barrel), (x + 0.002, r_fin), (x + 0.008, r_fin), (x + 0.010, r_barrel)]
        x += pitch
    # head with deeper fins and a dome
    for i in range(4):
        prof += [(x, r_barrel + 0.01), (x + 0.002, r_fin + 0.008), (x + 0.010, r_fin + 0.008), (x + 0.012, r_barrel + 0.01)]
        x += 0.018
    prof += [(x + 0.01, r_barrel * 0.8), (x + 0.025, 0.0)]
    return prof


def radial_engine(e, sign, coll, mats):
    """Front and rear rows of 7 cylinders, crankcase, reduction gear housing."""
    b, z = e["b"], e["z"]
    st = stations(e)
    sx = "L" if sign > 0 else "R"
    objs = []
    s_front = st["lip"] + 0.26
    centre = P(s_front, sign * b, z)
    # reduction gear housing + crankcase
    prof = [(-0.30, 0.0), (-0.30, 0.07), (-0.26, 0.14), (-0.17, 0.22), (-0.07, 0.26), (0.0, 0.28),
            (0.05, 0.30), (0.30, 0.30), (0.36, 0.26), (0.40, 0.0)]
    objs.append(mk.revolve_profile(f"Crankcase_{e['name']}_{sx}", coll, prof, centre, -AX,
                                   mats["engine"], seg=36))
    cyl_prof = finned_cylinder_profile(0.064, 0.088, 0.26, 10, 0.07)
    for row, dx, off in ((0, 0.05, 0.0), (1, 0.27, 0.5)):
        for k in range(7):
            a = 2 * math.pi * (k + off) / 7 + math.pi / 2
            d = Vector((sign * math.cos(a), 0, math.sin(a)))
            o = centre + Vector((0, dx, 0)) + d * 0.255
            ob = mk.revolve_profile(f"Cylinder_{e['name']}_{sx}_{row}{k}", coll, cyl_prof, o, d,
                                    mats["engine"], seg=12, up=Vector((0, 1, 0)), smooth=60.0)
            objs.append(ob)
    # ignition harness ring and baffle plate (dark) behind the cylinders
    objs.append(mk.revolve_profile(f"Baffle_{e['name']}_{sx}", coll,
                                   [(0.0, 0.0), (0.0, 0.64), (0.02, 0.64), (0.02, 0.0)],
                                   centre + Vector((0, 0.45, 0)), -AX, mats["dark"], seg=36))
    ring_prof = [(math.cos(t) * 0.012, 0.30 + math.sin(t) * 0.012) for t in np.linspace(0, 2 * math.pi, 9)[:-1]]
    objs.append(mk.revolve_profile(f"Harness_{e['name']}_{sx}", coll, ring_prof,
                                   centre + Vector((0, -0.02, 0)), -AX, mats["metal"], seg=36, closed=True))
    return objs


def blade(coll, mats, name, hub, ang0, sign_rot=1):
    """One propeller blade as a loft of airfoil sections from shank to tip."""
    R = S.PROP_D / 2
    rt = 0.18       # length of the rounded tip
    rs = list(np.linspace(0.20, 0.42, 4)) + list(np.linspace(0.48, R - rt, 13)) + \
        [R - rt + rt * math.sin(0.5 * math.pi * i / 8) for i in range(1, 8)] + [R - 0.002]
    pitch = 3.2
    rings = []
    for r in rs:
        if r < 0.42:
            # round shank blending into the blade
            t = (r - 0.20) / 0.22
            chord = 0.11 + 0.09 * t
            tc = 1.0 - 0.72 * t
        else:
            u = (r - 0.42) / (R - 0.42)
            # Sumitomo (Hamilton Standard type) blades: ~0.25 m wide at mid
            # radius, narrowing a little outboard to a rounded tip
            chord = 0.19 + 0.06 * math.sin(0.5 * math.pi * min(1.0, u / 0.5)) - 0.045 * max(0.0, u - 0.5) / 0.5
            if r > R - rt:
                v = (r - (R - rt)) / rt
                chord *= math.sqrt(max(1 - v * v, 0.0004)) ** 0.8
            tc = 0.28 - 0.21 * min(1, u / 0.85)
        beta = math.atan(pitch / (2 * math.pi * r))
        foil = airfoil(25, t=min(tc, 0.98), camber=0.03 if r > 0.42 else 0.0, cam_pos=0.4, te_thick=0.01)
        ring = []
        for x, zf in foil:
            # chord direction rotated by beta from the plane of rotation
            cx = (x - 0.35) * chord
            cz = zf * chord
            # local frame: e_t (tangential, direction of rotation), e_a (axial, forward = -Y)
            tang = cx * math.cos(beta) - cz * math.sin(beta)
            axial = cx * math.sin(beta) + cz * math.cos(beta)
            ring.append((r, sign_rot * tang, axial))
        rings.append(ring)
    # place: radial direction at angle ang0 in the propeller plane
    ca, sa = math.cos(ang0), math.sin(ang0)
    er = Vector((ca, 0, sa))
    et = Vector((-sa, 0, ca))
    ea = Vector((0, -1, 0))
    vr = [[hub + er * r + et * t + ea * (-a) for (r, t, a) in ring] for ring in rings]
    ob = mk.solid_loft(name, coll, vr, mats["prop"], cap0="flat", cap1="fan", smooth=50.0)
    # yellow warning bands near the tip: assign a second material by radius
    ob.data.materials.append(mats["prop_tip"])
    for p in ob.data.polygons:
        c = p.center
        rr = (c - hub).dot(er) if False else math.hypot(c.x - hub.x, c.z - hub.z)
        if rr > R - 0.10:          # yellow warning tips
            p.material_index = 1
    return ob




def nacelle(e, sign, coll, mat):
    """Nacelle fairing behind the cowl flaps.  The engines sit at the leading
    edge with the cowling standing well above the wing (front view); the
    fairing keeps the cowling top ~0.4 m above the upper surface back to
    s 8.8, then curves down into the wing by NACELLE_END (top view).
    Underneath it closes into the lower surface by ~40 % chord."""
    b, zl = e["b"], e["z"]
    st = stations(e)
    s0 = st["flap1"] - 0.05
    s_end = S.NACELLE_END
    r0 = cowl_r(S.COWL_LEN) - 0.025
    ss = list(np.linspace(s0, 8.6, 10)) + list(np.linspace(8.7, s_end - 0.25, 7)) + \
        [s_end - 0.25 + 0.25 * math.sin(0.5 * math.pi * i / 7) for i in range(1, 7)] + [s_end - 0.004]
    s_bot = st["le"] + 0.40 * (S.WING_TE(b) - st["le"])
    rings = []
    nseg = 48
    for s in ss:
        v = (s - s0) / (s_end - s0)
        wu = W.surface_z(min(max(s, st["le"] + 0.005), S.WING_TE(b) - 0.01), b, "upper")
        wl = W.surface_z(min(max(s, st["le"] + 0.02), S.WING_TE(b) - 0.01), b, "lower")
        # top line: cowl top -> 0.38 m over the wing -> into the wing
        t_top = zl + r0
        if s > 8.6:
            u = (s - 8.6) / (s_end - 8.6)
            h_over = (t_top - wu) * (1 - u) ** 0.5 if u < 1 else 0.0
            h_over = max(h_over * math.sqrt(max(0.0, 1 - u ** 2.5)), 0.0)
            top = wu + h_over - 0.02
        else:
            u = (s - s0) / (8.6 - s0)
            top = t_top - (t_top - (wu + 0.95 * (t_top - wu))) * u
        bot0 = zl - r0
        ub = (s - s0) / (s_bot - s0)
        bot = bot0 + (wl + 0.03 - bot0) * _smooth(ub) if ub < 1 else wl + 0.03
        bot = min(bot, top - 0.01)
        hw = r0 * (1.0 - 0.18 * _smooth(v / 0.7)) * (math.sqrt(max(0.0, 1 - ((v - 0.78) / 0.22) ** 2)) if v > 0.78 else 1.0)
        hw = max(hw, 0.006)
        zm = min(max(zl, bot + 0.02), top - 0.02)
        ring = []
        for k in range(nseg):
            a = 2 * math.pi * k / nseg
            c, s_ = math.cos(a), math.sin(a)
            n = 2.0 + 0.6 * _smooth(v / 0.5) if s_ >= 0 else 2.2
            h = (top - zm) if s_ >= 0 else (zm - bot)
            ring.append(P(s, sign * (b + hw * _se(c, n)), zm + h * _se(s_, n)))
        rings.append(ring)
    return mk.solid_loft(f"Nacelle_{e['name']}_{'L' if sign > 0 else 'R'}", coll, rings, mat,
                         cap0="flat", cap1="fan", smooth=40.0)


def cowl(e, sign, coll, mats):
    st = stations(e)
    k = _k()
    sc = S.COWL_LEN / 1.20
    prof = [(x * sc, r * k) for x, r in _COWL_OUT + _COWL_IN]
    o = P(st["lip"], sign * e["b"], e["z"])
    return mk.revolve_profile(f"Cowl_{e['name']}_{'L' if sign > 0 else 'R'}", coll,
                              prof, o, -AX, mats["cowl"], seg=72, closed=True, smooth=50.0)


def exhausts(e, sign, coll, mats):
    """Two short exhaust stubs each side under the cowl flaps (collector ring
    outlets), angled down and out."""
    pt = _frame(e, sign)
    x = S.COWL_LEN + 0.06
    R = cowl_r(S.COWL_LEN)
    out = []
    sx = "L" if sign > 0 else "R"
    for k, (side, ang) in enumerate(((1, -28.0), (1, -55.0), (-1, -28.0), (-1, -55.0))):
        a = math.radians(ang)
        lat, up = side * math.cos(a), math.sin(a)
        p0 = pt(x, lat * (R - 0.06), up * (R - 0.06))
        p1 = pt(x + 0.30, lat * (R + 0.04), up * (R + 0.04))
        out.append(mk.tube(f"Exhaust_{e['name']}_{sx}{k}", coll, [p0, p0.lerp(p1, 0.5), p1],
                           lambda i: (0.05, 0.048, 0.045)[i], mats["exhaust"], seg=12))
    return out


def spinner(e, sign, coll, mats):
    """Pointed spinner over the propeller hub."""
    b, z = e["b"], e["z"]
    st = stations(e)
    sx = "L" if sign > 0 else "R"
    R = S.SPINNER_D / 2
    L = st["lip"] - 0.05 - st["spinner0"]
    prof = [(0.0, 0.0)]
    for i in range(1, 17):
        th = 0.5 * math.pi * i / 16
        prof.append((L * 0.62 * (1 - math.cos(th)), R * math.sin(th) ** 0.85))
    prof += [(L - 0.02, R), (L, R - 0.03), (L, 0.0)]
    dome = mk.revolve_profile(f"Spinner_{e['name']}_{sx}", coll, prof, P(st["spinner0"], sign * b, z),
                              -AX, mats["spinner"], seg=40, smooth=60.0)
    return [dome]


def propeller(e, sign, coll, mats):
    b, z = e["b"], e["z"]
    st = stations(e)
    hub = P(st["prop"], sign * b, z)
    sx = "L" if sign > 0 else "R"
    blades = []
    for k in range(S.PROP_BLADES):
        ang = math.radians(90 + 120 * k + (20 if sign > 0 else 0) + (35 if e["name"] == "Outer" else 0))
        blades.append(blade(coll, mats, f"Blade_{e['name']}_{sx}_{k}", hub, ang, 1))
    return blades


def carb_intake(e, sign, coll, mats):
    """Carburettor air intake on top of the cowling, just behind the lip."""
    pt = _frame(e, sign)
    R = S.COWL_D / 2
    xs = [0.10, 0.12, 0.16, 0.24, 0.36, 0.50, 0.62, 0.70]
    rings = []
    for x in xs:
        rc = cowl_r(x)
        t = (x - 0.10) / 0.60
        hh = 0.10 * (1 - _smooth((t - 0.6) / 0.4))
        w = 0.13 * (1 - 0.3 * _smooth((t - 0.6) / 0.4))
        ring = []
        for i in range(21):
            yy = w * math.cos(math.pi * i / 20)
            uu = min(1.0, abs(yy) / w)
            z0 = math.sqrt(max(rc * rc - yy * yy, 0.0)) - 0.01
            ring.append(pt(x, yy, z0 + (hh + 0.01) * (1 - uu ** 4) ** 1.5))
        ring += [pt(x, -w, math.sqrt(max(rc * rc - w * w, 0.0)) - 0.02), pt(x, w, math.sqrt(max(rc * rc - w * w, 0.0)) - 0.02)]
        rings.append(ring)
    sx = "L" if sign > 0 else "R"
    ob = mk.solid_loft(f"CarbIntake_{e['name']}_{sx}", coll, rings, mats["cowl"], cap0="flat", cap1="fan", smooth=50.0)
    ob.data.materials.append(mats["dark"])
    for p in ob.data.polygons:
        if p.normal.y < -0.9 and p.center.y < pt(0.105, 0, 0).y:
            p.material_index = 1
    return ob


def oil_scoop(e, sign, coll, mats):
    """Oil-cooler intake under the cowling (chin scoop), faired back into the
    nacelle bottom."""
    pt = _frame(e, sign)
    st = stations(e)
    R = S.COWL_D / 2
    x0, x_end = 0.55, st["le"] + 0.70 - st["lip"]
    xs = [x0, x0 + 0.02, x0 + 0.06, x0 + 0.14, x0 + 0.26] + list(np.linspace(x0 + 0.40, x_end, 8))
    rings = []
    for x in xs:
        tb = _smooth((x - x0) / 0.20)
        tr = _smooth((x - x0 - 0.40) / (x_end - x0 - 0.40))
        w = 0.20 - 0.10 * tr
        depth = (0.16 * (1 - tr) + 0.005) * (0.6 + 0.4 * tb)
        zb = -(R - 0.02 + depth)
        ring = []
        for i in range(28):
            a = 2 * math.pi * i / 28
            c, s_ = math.cos(a), math.sin(a)
            zz = -(R - 0.06) + ((-(R - 0.06) - zb) * _se(s_, 2.6) if s_ < 0 else 0.03 * s_)
            ring.append(pt(x, w * _se(c, 2.6), zz))
        rings.append(ring)
    sx = "L" if sign > 0 else "R"
    ob = mk.solid_loft(f"OilScoop_{e['name']}_{sx}", coll, rings, mats["cowl"], cap0="flat", cap1="fan", smooth=45.0)
    ob.data.materials.append(mats["dark"])
    for p in ob.data.polygons:
        if p.normal.y < -0.95 and p.center.y < pt(x0 + 0.005, 0, 0).y:
            p.material_index = 1
    return ob


def build(coll, mats):
    out = []
    for e in S.ENGINES:
        for sign in (+1, -1):
            out.append(nacelle(e, sign, coll, mats["skin"]))
            out.append(cowl(e, sign, coll, mats))
            out.append(cowl_flaps(e, sign, coll, mats["cowl"]))
            out += radial_engine(e, sign, coll, mats)
            out += exhausts(e, sign, coll, mats)
            out += spinner(e, sign, coll, mats)
            out += propeller(e, sign, coll, mats)
            out.append(carb_intake(e, sign, coll, mats))
            out.append(oil_scoop(e, sign, coll, mats))
    return out
