"""Engines of the H-4: eight Pratt & Whitney R-4360 Wasp Major (28
cylinders in four staggered rows of seven, 1,397 mm diameter) in long
cowlings at the wing leading edge with a band of cowl flaps; the nacelle
runs into the wing, and a long keel-shaped fairing hangs under each nacelle
back to mid chord (museum photographs); pointed spinners and four-blade
Hamilton Standard propellers, 17 ft 2 in, black with yellow tips.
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
    return float(np.interp(x / (cowl_len() / 1.20), xs, rs)) * _k()


def cowl_r_in(x):
    xs, rs = zip(*_COWL_IN[::-1])
    return float(np.interp(x / (cowl_len() / 1.20), xs, rs)) * _k()


def stations(e):
    le = float(S.WING_LE(e["b"]))
    return dict(spinner0=le - S.D_SPINNER, prop=le - S.D_PROP, lip=le - S.D_LIP,
                cowl1=le - S.D_COWL_END, flap1=le - S.D_FLAP_END, le=le)


def cowl_len():
    return S.D_LIP - S.D_COWL_END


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


def cowl_flaps(e, sign, coll, mat, n=28):
    """Closed cowl flaps: slightly converging segments with hairline gaps."""
    b, z = e["b"], e["z"]
    st = stations(e)
    R0 = cowl_r(cowl_len()) - 0.002
    R1 = R0 - 0.040
    bm = bmesh.new()
    s0 = st["cowl1"] - 0.01
    Lf = (S.D_COWL_END - S.D_FLAP_END) + 0.01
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
    """R-4360: four rows of seven cylinders, each row turned 12.9 deg on the
    one in front (the "corncob"), crankcase, reduction-gear nose and
    ignition harness ring."""
    b, z = e["b"], e["z"]
    st = stations(e)
    sx = "L" if sign > 0 else "R"
    objs = []
    s_front = st["lip"] + 0.34
    centre = P(s_front, sign * b, z)
    prof = [(-0.34, 0.0), (-0.34, 0.09), (-0.30, 0.17), (-0.22, 0.25), (-0.12, 0.30), (0.0, 0.32),
            (0.04, 0.33), (0.86, 0.33), (0.92, 0.30), (0.98, 0.0)]
    objs.append(mk.revolve_profile(f"Crankcase_{e['name']}_{sx}", coll, prof, centre, -AX,
                                   mats["engine"], seg=36))
    cyl_prof = finned_cylinder_profile(0.066, 0.090, 0.30, 11, 0.075)
    for row in range(4):
        dx = 0.06 + 0.215 * row
        for k in range(7):
            a = 2 * math.pi * (k / 7 + row / 28) + math.pi / 2
            d = Vector((sign * math.cos(a), 0, math.sin(a)))
            o = centre + Vector((0, dx, 0)) + d * 0.31
            ob = mk.revolve_profile(f"Cylinder_{e['name']}_{sx}_{row}{k}", coll, cyl_prof, o, d,
                                    mats["engine"], seg=10, up=Vector((0, 1, 0)), smooth=60.0)
            objs.append(ob)
    objs.append(mk.revolve_profile(f"Baffle_{e['name']}_{sx}", coll,
                                   [(0.0, 0.0), (0.0, 0.70), (0.02, 0.70), (0.02, 0.0)],
                                   centre + Vector((0, 0.86, 0)), -AX, mats["dark"], seg=36))
    ring_prof = [(math.cos(t) * 0.014, 0.36 + math.sin(t) * 0.014) for t in np.linspace(0, 2 * math.pi, 9)[:-1]]
    objs.append(mk.revolve_profile(f"Harness_{e['name']}_{sx}", coll, ring_prof,
                                   centre + Vector((0, -0.05, 0)), -AX, mats["metal"], seg=40, closed=True))
    return objs


def blade(coll, mats, name, hub, ang0, sign_rot=1):
    """One Hamilton Standard blade as a loft of airfoil sections from the
    round shank to the square-ish tip; black with a yellow tip band."""
    R = S.PROP_D / 2
    rt = 0.16
    r_sh, r_bl = 0.36, 0.62
    rs = list(np.linspace(r_sh, r_bl, 5)) + list(np.linspace(r_bl + 0.06, R - rt, 18)) + \
        [R - rt + rt * math.sin(0.5 * math.pi * i / 7) for i in range(1, 7)] + [R - 0.003]
    pitch = 5.6
    rings = []
    for r in rs:
        if r < r_bl:
            t = (r - r_sh) / (r_bl - r_sh)
            chord = 0.17 + 0.17 * t
            tc = 1.0 - 0.74 * t
        else:
            u = (r - r_bl) / (R - r_bl)
            chord = 0.34 + 0.05 * math.sin(math.pi * min(1.0, u / 0.7)) - 0.06 * max(0.0, u - 0.7) / 0.3
            if r > R - rt:
                v = (r - (R - rt)) / rt
                chord *= math.sqrt(max(1 - v * v, 0.0004)) ** 0.5
            tc = 0.24 - 0.18 * min(1, u / 0.9)
        beta = math.atan(pitch / (2 * math.pi * r))
        foil = airfoil(25, t=min(tc, 0.98), camber=0.03 if r > r_bl else 0.0, cam_pos=0.4, te_thick=0.008)
        ring = []
        for x, zf in foil:
            cx = (x - 0.35) * chord
            cz = zf * chord
            tang = cx * math.cos(beta) - cz * math.sin(beta)
            axial = cx * math.sin(beta) + cz * math.cos(beta)
            ring.append((r, sign_rot * tang, axial))
        rings.append(ring)
    ca, sa = math.cos(ang0), math.sin(ang0)
    er = Vector((ca, 0, sa))
    et = Vector((-sa, 0, ca))
    ea = Vector((0, -1, 0))
    vr = [[hub + er * r + et * t + ea * (-a) for (r, t, a) in ring] for ring in rings]
    ob = mk.solid_loft(name, coll, vr, mats["prop"], cap0="flat", cap1="fan", smooth=50.0)
    ob.data.materials.append(mats["prop_tip"])
    for p in ob.data.polygons:
        c = p.center
        rr = math.hypot(c.x - hub.x, c.z - hub.z)
        if rr > R - 0.26:
            p.material_index = 1
    return ob


def nacelle(e, sign, coll, mat):
    """Nacelle behind the cowl flaps.  It keeps the cowl section to the wing
    leading edge, its top then fairs into the upper surface within 1.5 m
    and its underside sweeps up into the lower surface by ~35 % chord."""
    b, zl = e["b"], e["z"]
    st = stations(e)
    le = st["le"]
    te = W.planform(b)[1]
    s0 = st["flap1"] - 0.05
    s_top = le + 1.6
    s_bot = le + 0.35 * (te - le)
    s_end = s_bot
    r0 = cowl_r(cowl_len()) - 0.035
    ss = list(np.linspace(s0, le, 10)) + list(np.linspace(le, s_end, 16)[1:])
    rings = []
    nseg = 48
    for s in ss:
        sw = min(max(s, le + 0.01), te - 0.05)
        wu = W.surface_z(sw, b, "upper")
        wl = W.surface_z(sw, b, "lower")
        t_top = zl + r0
        if s > le:
            u = min(1.0, (s - le) / (s_top - le))
            top = t_top + (min(wu, t_top) - 0.02 - t_top) * _smooth(u)
            if s > s_top:
                top = wu - 0.05
        else:
            top = t_top
        bot0 = zl - r0
        ub = (s - le) / (s_bot - le)
        bot = bot0 if ub <= 0 else bot0 + (wl + 0.06 - bot0) * _smooth(ub)
        top = max(top, bot + 0.05)
        v = (s - s0) / (s_end - s0)
        hw = r0 * (1.0 - 0.10 * _smooth((s - le) / (s_end - le)))
        zm = 0.5 * (top + bot)
        ring = []
        for k in range(nseg):
            a = 2 * math.pi * k / nseg
            c, s_ = math.cos(a), math.sin(a)
            h = (top - zm) if s_ >= 0 else (zm - bot)
            ring.append(P(s, sign * (b + hw * _se(c, 2.0)), zm + h * _se(s_, 2.0)))
        rings.append(ring)
    return mk.solid_loft(f"Nacelle_{e['name']}_{'L' if sign > 0 else 'R'}", coll, rings, mat,
                         cap0="flat", cap1="flat", smooth=40.0)


def chin(e, sign, coll, mats):
    """Keel-shaped fairing under the nacelle (oil-cooler and carburettor air
    duct): pointed nose just behind the cowl flaps, deepest under the
    leading edge, faired into the wing underside at mid chord (photos)."""
    b, zl = e["b"], e["z"]
    st = stations(e)
    le = st["le"]
    s0 = st["cowl1"] + 0.10
    s1 = s0 + S.CHIN_LEN
    r0 = cowl_r(cowl_len())
    ss = [s0 + (s1 - s0) * t for t in (0.0, 0.01, 0.03, 0.06, 0.10, 0.15, 0.22, 0.30, 0.40, 0.50, 0.60, 0.70,
                                        0.80, 0.88, 0.94, 0.98, 1.0)]
    rings = []
    for s in ss:
        t = (s - s0) / (s1 - s0)
        nose = math.sqrt(min(1.0, t / 0.16)) if t < 0.16 else 1.0
        tail = 1.0 - _smooth((t - 0.55) / 0.45)
        depth = 0.62 * nose * (0.25 + 0.75 * tail) + 0.01
        w = 0.42 * (0.35 + 0.65 * nose) * (0.45 + 0.55 * tail) + 0.01
        if s < le + 0.2:
            zt = zl - r0 * 0.55
        else:
            zt = W.surface_z(min(s, W.planform(b)[1] - 0.05), b, "lower") + 0.25
        zb = zl - r0 - depth * 0.85 + (zt - (zl - r0 * 0.55)) * _smooth((t - 0.3) / 0.7)
        zb = min(zb, zt - 0.04)
        ring = []
        for k in range(28):
            a = 2 * math.pi * k / 28
            c, s_ = math.cos(a), math.sin(a)
            zz = 0.5 * (zt + zb) + 0.5 * (zt - zb) * _se(s_, 2.0 if s_ < 0 else 3.0)
            ring.append(P(s, sign * (b + w * _se(c, 2.2)), zz))
        rings.append(ring)
    sx = "L" if sign > 0 else "R"
    ob = mk.solid_loft(f"Chin_{e['name']}_{sx}", coll, rings, mats["skin"], cap0="fan", cap1="fan",
                       smooth=45.0)
    return ob


def cowl(e, sign, coll, mats):
    st = stations(e)
    k = _k()
    sc = cowl_len() / 1.20
    prof = [(x * sc, r * k) for x, r in _COWL_OUT + _COWL_IN]
    o = P(st["lip"], sign * e["b"], e["z"])
    return mk.revolve_profile(f"Cowl_{e['name']}_{'L' if sign > 0 else 'R'}", coll,
                              prof, o, -AX, mats["cowl"], seg=72, closed=True, smooth=50.0)


def exhausts(e, sign, coll, mats):
    """Exhaust outlets: two flattened stubs each side under the cowl flaps."""
    pt = _frame(e, sign)
    x = cowl_len() + 0.10
    R = cowl_r(cowl_len())
    out = []
    sx = "L" if sign > 0 else "R"
    for k, (side, ang) in enumerate(((1, -20.0), (1, -48.0), (-1, -20.0), (-1, -48.0))):
        a = math.radians(ang)
        lat, up = side * math.cos(a), math.sin(a)
        p0 = pt(x, lat * (R - 0.08), up * (R - 0.08))
        p1 = pt(x + 0.42, lat * (R + 0.05), up * (R + 0.05))
        out.append(mk.tube(f"Exhaust_{e['name']}_{sx}{k}", coll, [p0, p0.lerp(p1, 0.5), p1],
                           lambda i: (0.075, 0.072, 0.068)[i], mats["exhaust"], seg=12))
    return out


def spinner(e, sign, coll, mats):
    """Pointed spinner with a short cylindrical skirt over the hub."""
    b, z = e["b"], e["z"]
    st = stations(e)
    sx = "L" if sign > 0 else "R"
    R = S.SPINNER_D / 2
    L = st["lip"] - 0.04 - st["spinner0"]
    prof = [(0.0, 0.0)]
    for i in range(1, 21):
        th = 0.5 * math.pi * i / 20
        prof.append((L * 0.72 * (1 - math.cos(th)), R * math.sin(th) ** 1.15))
    prof += [(L - 0.03, R), (L, R - 0.04), (L, 0.0)]
    dome = mk.revolve_profile(f"Spinner_{e['name']}_{sx}", coll, prof, P(st["spinner0"], sign * b, z),
                              -AX, mats["spinner"], seg=48, smooth=60.0)
    return [dome]


def propeller(e, sign, coll, mats):
    b, z = e["b"], e["z"]
    st = stations(e)
    hub = P(st["prop"], sign * b, z)
    sx = "L" if sign > 0 else "R"
    blades = []
    i = int(e["name"][1])
    for k in range(S.PROP_BLADES):
        ang = math.radians(45 + 90 * k + 17 * i + (8 if sign > 0 else 0))
        blades.append(blade(coll, mats, f"Blade_{e['name']}_{sx}_{k}", hub, ang, 1))
    return blades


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
            out.append(chin(e, sign, coll, mats))
    return out
