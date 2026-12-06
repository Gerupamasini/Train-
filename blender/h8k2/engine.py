"""Engines: Mitsubishi Kasei 22 (MK4Q) 14-cylinder radials in the long
cowlings of the H8K2, nacelles, cowl flaps, exhaust outlets, carburettor
intake hump, oil-cooler scoop, spinners and four-blade propellers.

Shapes follow the Kanoya airframe (T-31) photos and the H8K2/H8K3 drawings:
  * cowling: thick, well-rounded lip (opening 1.16 m) on a 1.50 m barrel
    1.20 m long, closed cowl flaps behind it
  * a raised hump on top (carburettor-intake duct) from the lip back ~0.95 m
  * three exhaust outlets per side recessed in the cowl just ahead of the
    flaps, staggered round the side (no stacks stick out)
  * an oil-cooler scoop under the cowl, round mouth ~0.7 m behind the lip
  * the nacelle keeps the full diameter back to the wing leading edge; its
    top fairs into the wing upper surface within ~1.5 m, the lower part runs
    under the wing as a shallow tub to 47-56 % chord (H8K2 plan view)
  * spinner: blunt red dome with the brown propeller hub behind it
"""
import math

import bmesh
import numpy as np
from mathutils import Matrix, Vector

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
    st = e["s_tip"]
    lip = st + 0.66
    return dict(spinner0=st, dome1=st + S.SPINNER_DOME, spinner1=st + S.SPINNER_LEN,
                prop=st + 0.47, lip=lip, cowl1=lip + S.COWL_LEN,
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


def nacelle(e, sign, coll, mat):
    """Nacelle behind the cowl flaps: full diameter to the wing leading edge,
    upper part faired into the wing top, lower part a tub under the wing."""
    b, zl = e["b"], e["z"]
    st = stations(e)
    s0 = st["flap1"] - 0.04
    le = st["le"]
    u_end = S.NACELLE_TAIL[e["name"]]
    s_end = le + u_end
    r0 = cowl_r(S.COWL_LEN) - 0.023
    # hw / r0 against the fraction of the tail length behind the leading edge
    g_tab = [(0.0, 1.0), (0.06, 0.995), (0.20, 0.90), (0.33, 0.79), (0.55, 0.64), (0.70, 0.51),
             (0.85, 0.36)]
    gv, gg = zip(*g_tab)
    ss = list(np.linspace(s0, le, 6)) + list(np.linspace(le + 0.15, le + 0.85 * u_end, 14)[0:]) + \
        [le + u_end * (0.85 + 0.15 * math.sin(0.5 * math.pi * i / 7)) for i in range(1, 7)] + [s_end - 0.004]
    rings = []
    nseg = 48
    wl_end = W.surface_z(s_end, b, "lower")
    for s in ss:
        u = s - le
        v = max(0.0, u / u_end)
        if v <= 0.85:
            g = float(np.interp(v, gv, gg))
        else:
            g = 0.36 * math.sqrt(max(0.0, 1 - ((v - 0.85) / 0.15) ** 2))
        hw = max(r0 * g, 0.006)
        wu = W.surface_z(s, b, "upper")
        top = zl + r0 if wu is None else zl + r0 + (wu - 0.05 - zl - r0) * _smooth(u / 1.5)
        bot = zl - r0 + (wl_end - 0.004 - (zl - r0)) * _smooth((u - 1.0) / (u_end - 1.0))
        zm = min(max(zl, bot + 0.02), top - 0.02)
        nu = 2.0 + 0.5 * _smooth(u / 1.5)
        nl = 2.0 + 0.8 * _smooth(u / 1.2)
        ring = []
        for k in range(nseg):
            a = 2 * math.pi * k / nseg
            c, s_ = math.cos(a), math.sin(a)
            n = nu if s_ >= 0 else nl
            h = (top - zm) if s_ >= 0 else (zm - bot)
            ring.append(P(s, sign * (b + hw * _se(c, n)), zm + h * _se(s_, n)))
        rings.append(ring)
    return mk.solid_loft(f"Nacelle_{e['name']}_{'L' if sign > 0 else 'R'}", coll, rings, mat,
                         cap0="flat", cap1="fan", smooth=40.0)


# exhaust outlets per side (Kanoya photos): inverted-L openings 0.17 m long
# and 0.20 m high just ahead of the cowl flaps, staggered round the side
# (x behind the lip, angle from the horizontal, deg)
EXHAUST_OUTLETS = [(1.00, 40.0), (1.02, -12.0), (1.06, -42.0)]


def exhaust_cutters(e, sign, coll, mat):
    """Box cutters for the recessed exhaust outlets on both sides of the cowl:
    a top bar and an aft bar per outlet."""
    pt = _frame(e, sign)
    out = []
    for side in (+1, -1):            # outboard, inboard
        for k, (x, ang) in enumerate(EXHAUST_OUTLETS):
            a = math.radians(ang)
            er = (side * math.cos(a), math.sin(a))
            et = (-side * math.sin(a), math.cos(a))
            r_in = cowl_r_in(x) + 0.010
            for j, (a0, a1, t0, t1) in enumerate(((-0.085, 0.085, 0.02, 0.10), (0.005, 0.085, -0.10, 0.10))):
                bm = bmesh.new()
                vs = []
                for dx in (a0, a1):
                    for dt in (t0, t1):
                        for rr in (r_in, cowl_r(x) + 0.06):
                            vs.append(bm.verts.new(pt(x + dx, er[0] * rr + et[0] * dt, er[1] * rr + et[1] * dt)))
                bmesh.ops.convex_hull(bm, input=vs)
                out.append(mk.to_object(f"cut_exh_{e['name']}_{k}{side}{j}", bm, coll, mat))
    return out


def cowl(e, sign, coll, mats):
    st = stations(e)
    k = _k()
    sc = S.COWL_LEN / 1.20
    prof = [(x * sc, r * k) for x, r in _COWL_OUT + _COWL_IN]
    o = P(st["lip"], sign * e["b"], e["z"])
    ob = mk.revolve_profile(f"Cowl_{e['name']}_{'L' if sign > 0 else 'R'}", coll,
                            prof, o, -AX, mats["cowl"], seg=72, closed=True, smooth=50.0)
    mk.boolean(ob, exhaust_cutters(e, sign, coll, mats["exhaust"]))
    return ob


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
    s_front = st["lip"] + 0.30
    centre = P(s_front, sign * b, z)
    # reduction gear housing + crankcase
    prof = [(-0.34, 0.0), (-0.34, 0.08), (-0.30, 0.16), (-0.20, 0.26), (-0.08, 0.31), (0.0, 0.33),
            (0.05, 0.36), (0.30, 0.36), (0.36, 0.30), (0.40, 0.0)]
    objs.append(mk.revolve_profile(f"Crankcase_{e['name']}_{sx}", coll, prof, centre, -AX,
                                   mats["engine"], seg=36))
    cyl_prof = finned_cylinder_profile()
    for row, dx, off in ((0, 0.05, 0.0), (1, 0.27, 0.5)):
        for k in range(7):
            a = 2 * math.pi * (k + off) / 7 + math.pi / 2
            d = Vector((sign * math.cos(a), 0, math.sin(a)))
            o = centre + Vector((0, dx, 0)) + d * 0.31
            ob = mk.revolve_profile(f"Cylinder_{e['name']}_{sx}_{row}{k}", coll, cyl_prof, o, d,
                                    mats["engine"], seg=12, up=Vector((0, 1, 0)), smooth=60.0)
            objs.append(ob)
    # ignition harness ring and baffle plate (dark) behind the cylinders
    objs.append(mk.revolve_profile(f"Baffle_{e['name']}_{sx}", coll,
                                   [(0.0, 0.0), (0.0, 0.70), (0.02, 0.70), (0.02, 0.0)],
                                   centre + Vector((0, 0.45, 0)), -AX, mats["dark"], seg=36))
    ring_prof = [(math.cos(t) * 0.012, 0.36 + math.sin(t) * 0.012) for t in np.linspace(0, 2 * math.pi, 9)[:-1]]
    objs.append(mk.revolve_profile(f"Harness_{e['name']}_{sx}", coll, ring_prof,
                                   centre + Vector((0, -0.02, 0)), -AX, mats["metal"], seg=36, closed=True))
    return objs


def spinner(e, sign, coll, mats):
    """Blunt red dome and the brown propeller hub behind it (blade roots)."""
    b, z = e["b"], e["z"]
    st = stations(e)
    sx = "L" if sign > 0 else "R"
    R = S.SPINNER_D / 2
    L = S.SPINNER_DOME
    prof = [(0.0, 0.0)]
    for i in range(1, 15):
        th = 0.5 * math.pi * i / 14
        prof.append((L * (1 - math.cos(th)), R * math.sin(th) ** 0.9))
    prof += [(L + 0.02, R), (L + 0.03, 0.0)]
    dome = mk.revolve_profile(f"Spinner_{e['name']}_{sx}", coll, prof, P(st["spinner0"], sign * b, z),
                              -AX, mats["spinner"], seg=40, smooth=60.0)
    Rh = R - 0.02
    x0, x1 = L - 0.01, S.SPINNER_LEN
    hprof = [(x0, 0.0), (x0, Rh), (x1 - 0.05, Rh), (x1 - 0.015, Rh - 0.02), (x1, Rh - 0.06), (x1, 0.0)]
    hub = mk.revolve_profile(f"Spinner_{e['name']}_{sx}_Hub", coll, hprof, P(st["spinner0"], sign * b, z),
                             -AX, mats["prop"], seg=40, smooth=40.0)
    return [dome, hub]


def blade(coll, mats, name, hub, ang0, sign_rot=1):
    """One propeller blade as a loft of airfoil sections from shank to tip."""
    R = S.PROP_D / 2
    rt = 0.20       # length of the rounded tip
    rs = list(np.linspace(0.20, 0.42, 4)) + list(np.linspace(0.48, R - rt, 13)) + \
        [R - rt + rt * math.sin(0.5 * math.pi * i / 8) for i in range(1, 8)] + [R - 0.002]
    pitch = 3.6
    rings = []
    for r in rs:
        if r < 0.42:
            # round shank blending into the blade
            t = (r - 0.20) / 0.22
            chord = 0.11 + 0.09 * t
            tc = 1.0 - 0.72 * t
        else:
            u = (r - 0.42) / (R - 0.42)
            # Kanoya blades: ~0.26 m wide at mid radius, narrowing a little
            # outboard to a rounded tip
            chord = 0.20 + 0.068 * math.sin(0.5 * math.pi * min(1.0, u / 0.5)) - 0.05 * max(0.0, u - 0.5) / 0.5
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
        if rr > R - 0.10:          # yellow tips (Kanoya)
            p.material_index = 1
    return ob


def propeller(e, sign, coll, mats):
    b, z = e["b"], e["z"]
    st = stations(e)
    hub = P(st["prop"], sign * b, z)
    sx = "L" if sign > 0 else "R"
    blades = []
    for k in range(4):
        ang = math.radians(45 + 90 * k + (10 if sign > 0 else 0))
        blades.append(blade(coll, mats, f"Blade_{e['name']}_{sx}_{k}", hub, ang, 1))
    return blades


def carb_hump(e, sign, coll, mat):
    """Raised carburettor-intake duct on top of the cowling: rounded down into
    the lip at the front, 0.20 m high and ~0.40 m wide at half height with
    filleted feet, ending ~0.95 m aft."""
    pt = _frame(e, sign)
    k = _k()
    R = S.COWL_D / 2
    W0, H0, X1, X2 = 0.27 * k, 0.20 * k, 0.72, 0.97
    xs = [0.006, 0.015, 0.03, 0.05, 0.08, 0.11, 0.15, 0.20, 0.26, 0.40, 0.55, 0.68] + \
        list(np.linspace(X1, X2, 8))
    ny = 25
    rings = []
    for x in xs:
        rc = cowl_r(x)
        if x < 0.22:
            ztop = cowl_r(0.0) + (R + H0 - cowl_r(0.0)) * math.sqrt(max(0.0, 1 - (1 - x / 0.22) ** 2))
        elif x <= X1:
            ztop = R + H0
        else:
            ztop = R + H0 * (1 - _smooth((x - X1) / (X2 - X1)))
        hh = max(ztop - rc, 0.003)
        w = W0 * math.sqrt(min(1.0, x / 0.15))
        ring = []
        for i in range(ny):
            yy = w * math.cos(math.pi * i / (ny - 1))          # +w .. -w
            uu = min(1.0, abs(yy) / w)
            z0 = math.sqrt(max(rc * rc - yy * yy, 0.0)) - 0.004
            ring.append(pt(x, yy, z0 + hh * (1 - uu ** 3) ** 1.6))
        z_edge = math.sqrt(max(rc * rc - w * w, 0.0)) - 0.014
        ring += [pt(x, -w, z_edge), pt(x, w, z_edge)]
        rings.append(ring)
    return mk.solid_loft(f"CarbIntake_{e['name']}_{'L' if sign > 0 else 'R'}", coll, rings, mat,
                         cap0="fan", cap1="flat", smooth=50.0)


def oil_scoop(e, sign, coll, mats):
    """Oil-cooler scoop under the cowling: round mouth (dark) 0.68 m behind the
    lip, a 0.50 m wide pod 0.30 m deep that fairs into the nacelle bottom
    behind the wing leading edge."""
    pt = _frame(e, sign)
    st = stations(e)
    R = S.COWL_D / 2
    x0 = 0.68
    x_end = st["le"] + 0.9 - st["lip"]
    r_m, z_m = 0.13, -(R + 0.14)        # mouth radius and centre height
    zmid = -(R - 0.06)                  # widest level of the pod (inside the cowl skin)
    xs = [x0, x0 + 0.02, x0 + 0.06, x0 + 0.12, x0 + 0.20, x0 + 0.30, 1.30] + \
        list(np.linspace(1.45, x_end, 9))
    nseg = 32
    rings = []
    for x in xs:
        tb = _smooth((x - x0) / 0.30)                     # mouth circle -> pod section
        tr = _smooth((x - 1.30) / (x_end - 1.30))         # pod -> faired into the nacelle
        w = 0.25 - 0.13 * tr
        depth = 0.30 * (1 - tr) + 0.005
        zb = -(R - 0.025 + depth)
        ring = []
        for i in range(nseg):
            a = 2 * math.pi * i / nseg
            c, s_ = math.cos(a), math.sin(a)
            ym, zmm = (r_m + 0.02) * c, z_m + (r_m + 0.02) * s_
            yp = w * _se(c, 2.5)
            zp = zmid + ((zmid - zb) * _se(s_, 2.5) if s_ < 0 else 0.04 * s_)
            ring.append(pt(x, ym + (yp - ym) * tb, zmm + (zp - zmm) * tb))
        rings.append(ring)
    sx = "L" if sign > 0 else "R"
    pod = mk.solid_loft(f"OilScoop_{e['name']}_{sx}", coll, rings, mats["cowl"],
                        cap0="flat", cap1="fan", smooth=45.0)
    # the front cap is the mouth: dark
    pod.data.materials.append(mats["dark"])
    for p in pod.data.polygons:
        if p.normal.y < -0.95 and p.center.y < pt(x0 + 0.005, 0, 0).y:
            p.material_index = 1
    # rolled lip round the mouth
    lip_prof = [(math.cos(t) * 0.022, r_m + 0.02 + math.sin(t) * 0.022)
                for t in np.linspace(0, 2 * math.pi, 11)[:-1]]
    lip = mk.revolve_profile(f"OilScoop_{e['name']}_{sx}_Lip", coll, lip_prof, pt(x0 + 0.005, 0, z_m), -AX,
                             mats["cowl"], seg=32, closed=True, smooth=60.0)
    return [pod, lip]


def build(coll, mats):
    out = []
    for e in S.ENGINES:
        for sign in (+1, -1):
            out.append(nacelle(e, sign, coll, mats["skin"]))
            out.append(cowl(e, sign, coll, mats))
            out.append(cowl_flaps(e, sign, coll, mats["cowl"]))
            out += radial_engine(e, sign, coll, mats)
            out += spinner(e, sign, coll, mats)
            out += propeller(e, sign, coll, mats)
            out.append(carb_hump(e, sign, coll, mats["cowl"]))
            out += oil_scoop(e, sign, coll, mats)
    return out
