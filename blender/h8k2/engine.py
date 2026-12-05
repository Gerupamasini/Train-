"""Engines: Mitsubishi Kasei 22 (MK4Q) in NACA cowlings, nacelles, cowl flaps,
exhaust stacks, spinners and four-blade propellers."""
import math

import bmesh
import numpy as np
from mathutils import Matrix, Vector

import spec as S
import wing as W
from geom import P, airfoil
import mk

AX = Vector((0, -1, 0))        # thrust axis points forward (towards -Y)


def stations(e):
    st = e["s_tip"]
    return dict(spinner0=st, spinner1=st + S.SPINNER_LEN, prop=st + 0.42, lip=st + 0.66,
                cowl1=st + 0.66 + S.COWL_LEN, flap1=st + 0.66 + S.COWL_LEN + 0.30)


def nacelle(e, sign, coll, mat):
    """Nacelle fairing aft of the cowl flaps, blending into the wing."""
    b, zl = e["b"], e["z"]
    st = stations(e)
    s0 = st["flap1"] - 0.06
    s_end_top = 12.05 if e["name"] == "Inner" else 11.75
    r0 = S.COWL_D / 2 - 0.06
    rings = []
    ss = np.linspace(s0, s_end_top, 22)
    for s in ss:
        t = (s - s0) / (s_end_top - s0)
        wu = W.surface_z(s, b, "upper")
        wl = W.surface_z(s, b, "lower")
        if wu is None:
            wu, wl = zl + 0.3, zl - 0.3
        top = (zl + r0) * (1 - t ** 1.6) + (wu - 0.06) * t ** 1.6
        bot_target = wl + 0.05
        tb = min(1.0, t / 0.8)
        bot = (zl - r0) * (1 - tb ** 1.4) + bot_target * tb ** 1.4
        hw = r0 * (1 - 0.88 * t ** 0.9)
        zc, hh = (top + bot) / 2, max((top - bot) / 2, 0.02)
        ring = []
        for k in range(32):
            a = 2 * math.pi * k / 32
            c, s_ = math.cos(a), math.sin(a)
            n = 2.0 + 0.6 * t
            y = hw * math.copysign(abs(c) ** (2 / n), c)
            z = hh * math.copysign(abs(s_) ** (2 / n), s_)
            ring.append(P(s, sign * (b + y), zc + z))
        rings.append(ring)
    return mk.solid_loft(f"Nacelle_{e['name']}_{'L' if sign > 0 else 'R'}", coll, rings, mat,
                         cap0="flat", cap1="fan", smooth=40.0)


def cowl(e, sign, coll, mat):
    b, z = e["b"], e["z"]
    st = stations(e)
    R = S.COWL_D / 2
    L = S.COWL_LEN
    # closed profile (x along axis aft from the lip, r) : outer skin then inner
    prof = [(0.00, R - 0.115), (0.012, R - 0.07), (0.04, R - 0.035), (0.10, R - 0.012),
            (0.22, R), (0.6, R + 0.004), (1.0, R - 0.006), (L, R - 0.035),
            (L, R - 0.065), (0.30, R - 0.085), (0.06, R - 0.11), (0.02, R - 0.125)]
    o = P(st["lip"], sign * b, z)
    return mk.revolve_profile(f"Cowl_{e['name']}_{'L' if sign > 0 else 'R'}", coll,
                              prof, o, -AX, mat, seg=64, closed=True, smooth=50.0)


def cowl_flaps(e, sign, coll, mat, n=18, open_deg=7.0):
    b, z = e["b"], e["z"]
    st = stations(e)
    R = S.COWL_D / 2 - 0.05
    bm = bmesh.new()
    s0 = st["cowl1"] - 0.01
    Lf = 0.31
    for i in range(n):
        a0 = 2 * math.pi * (i + 0.04) / n
        a1 = 2 * math.pi * (i + 0.96) / n
        quads = []
        for (x, r) in ((0.0, R), (Lf, R + Lf * math.tan(math.radians(open_deg)))):
            for a in (a0, a1):
                quads.append((x, r, a))
        vs = []
        for dr in (0.0, -0.008):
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


def spinner(e, sign, coll, mat):
    b, z = e["b"], e["z"]
    st = stations(e)
    R = S.SPINNER_D / 2
    L = S.SPINNER_LEN
    prof = [(0.0, 0.0)]
    for i in range(1, 13):
        x = L * (1 - math.cos(0.5 * math.pi * i / 12))
        t = x / L
        prof.append((x, R * math.sqrt(1 - (1 - t) ** 2) ** 0.85))
    prof += [(L + 0.04, R), (L + 0.04, 0.0)]
    return mk.revolve_profile(f"Spinner_{e['name']}_{'L' if sign > 0 else 'R'}", coll, prof,
                              P(st["spinner0"], sign * b, z), -AX, mat, seg=40, smooth=60.0)


def blade(coll, mats, name, hub, ang0, sign_rot=1):
    """One propeller blade as a loft of airfoil sections from shank to tip."""
    R = S.PROP_D / 2
    rs = list(np.linspace(0.20, 0.42, 4)) + list(np.linspace(0.48, R - 0.10, 14)) + \
        [R - 0.10 + 0.10 * math.sin(0.5 * math.pi * i / 6) for i in range(1, 6)] + [R - 0.002]
    pitch = 3.6
    rings = []
    for r in rs:
        if r < 0.42:
            # round shank blending into the blade
            t = (r - 0.20) / 0.22
            chord = 0.11 + 0.13 * t
            tc = 1.0 - 0.72 * t
        else:
            u = (r - 0.42) / (R - 0.42)
            chord = 0.24 + 0.11 * math.sin(math.pi * min(1, u / 0.7) * 0.55) - 0.03 * u
            if r > R - 0.10:
                v = (r - (R - 0.10)) / 0.10
                chord *= math.sqrt(max(1 - v * v, 0.0004))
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
        if R - 0.20 < rr < R - 0.10:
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


def exhausts(e, sign, coll, mat):
    """Individual exhaust stacks emerging behind the cowl flaps (both sides)."""
    b, z = e["b"], e["z"]
    st = stations(e)
    objs = []
    R = S.COWL_D / 2 - 0.02
    s0 = st["flap1"] - 0.10
    for side in (+1, -1):
        for k, ang in enumerate((-25, -5, 15)):
            a = math.radians(ang)
            y = side * R * math.cos(a)
            zz = R * math.sin(a)
            p0 = P(s0, sign * (b + y * 0.92), z + zz * 0.92)
            p1 = P(s0 + 0.42, sign * (b + y * 1.02), z + zz * 1.0 - 0.02)
            objs.append(mk.tube(f"Exhaust_{e['name']}_{'L' if sign > 0 else 'R'}_{'o' if side > 0 else 'i'}{k}",
                                coll, [p0, p1], 0.045, mat, seg=12))
    return objs


def intake(e, sign, coll, mat):
    """Carburettor intake on top of the cowling and oil-cooler scoop below."""
    b, z = e["b"], e["z"]
    st = stations(e)
    R = S.COWL_D / 2
    objs = []
    for nm, dz, w, h, L in (("CarbIntake", +1, 0.16, 0.10, 0.55), ("OilScoop", -1, 0.26, 0.14, 0.85)):
        s0 = st["lip"] + 0.08
        prof = []
        rings = []
        for i in range(10):
            t = i / 9
            s = s0 + L * t
            hh = h * (0.55 + 0.45 * math.sin(math.pi * min(1, t * 1.4) / 2)) * (1 - 0.6 * max(0, t - 0.6) / 0.4)
            ww = w * (1 - 0.3 * t)
            ring = []
            for k in range(20):
                a = 2 * math.pi * k / 20
                yy = ww / 2 * math.cos(a)
                zz = dz * (R - 0.02 + hh / 2 + hh / 2 * math.sin(a))
                ring.append(P(s, sign * (b + yy), z + zz))
            rings.append(ring)
        objs.append(mk.solid_loft(f"{nm}_{e['name']}_{'L' if sign > 0 else 'R'}", coll, rings, mat,
                                  cap0="flat", cap1="flat", smooth=45.0))
    return objs


def build(coll, mats):
    out = []
    for e in S.ENGINES:
        for sign in (+1, -1):
            out.append(nacelle(e, sign, coll, mats["skin"]))
            out.append(cowl(e, sign, coll, mats["cowl"]))
            out.append(cowl_flaps(e, sign, coll, mats["cowl"]))
            out += radial_engine(e, sign, coll, mats)
            out.append(spinner(e, sign, coll, mats["spinner"]))
            out += propeller(e, sign, coll, mats)
            out += exhausts(e, sign, coll, mats["exhaust"])
            out += intake(e, sign, coll, mats["cowl"])
    return out
