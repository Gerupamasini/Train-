"""Elevating mass seen from outside: the gun-port shield (a cylinder segment
round the trunnion axis that closes the port as the gun elevates), its
flange, the cradle, the barrel (Mk 36 5"/62 or Mk 19 5"/54) with sleeve,
collar and muzzle, the boot and (JMSDF) the muzzle tampion.

All parts are made at 0 deg elevation; build.py parents them to the
elevation pivot on the trunnion axis (X 0, Z 2.159)."""
import math

import bmesh
import numpy as np
from mathutils import Matrix, Vector

import spec as S
from geom import Pchip, revolve_x
from lib import bl

MM = S.MM


def drum(name, coll, mat, R, t, y0, y1, a0, a1, seg=40):
    """Cylinder segment about the trunnion axis (Y): radius R (outer),
    thickness t, y0 <= y <= y1, angles a0..a1 deg from +X towards +Z."""
    zc = S.ELEV_Z * MM
    bm = bmesh.new()
    outer, inner = [], []
    for i in range(seg + 1):
        a = math.radians(a0 + (a1 - a0) * i / seg)
        c, s = math.cos(a), math.sin(a)
        outer.append([bm.verts.new((R * c, y, zc + R * s)) for y in (y0, y1)])
        inner.append([bm.verts.new(((R - t) * c, y, zc + (R - t) * s)) for y in (y0, y1)])
    for i in range(seg):
        o0, o1, i0, i1 = outer[i], outer[i + 1], inner[i], inner[i + 1]
        bm.faces.new((o0[0], o1[0], o1[1], o0[1]))
        bm.faces.new((i0[1], i1[1], i1[0], i0[0]))
        bm.faces.new((o0[0], i0[0], i1[0], o1[0]))
        bm.faces.new((o1[1], i1[1], i0[1], o0[1]))
    for o, i in ((outer[0], inner[0]), (outer[-1], inner[-1])):
        bm.faces.new((o[0], o[1], i[1], i[0]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bl.from_bm(name, bm, coll, mat, 30.0)


def port_shield(coll, mats, R, hw, a0=-55.0, a1=112.0, t=0.04):
    """Plain gun-port shield (Mod 2): cylinder segment of radius R about the
    trunnion axis, |y| <= hw."""
    return drum("PortShield", coll, mats["paint"], R, t, -hw, hw, a0, a1)


def port_shield_m4(coll, tmp, mats, hw, P, a0=-55.0, a1=112.0, t=0.04):
    """Mod 4 gun-port shield (J1/J4): bolted side bands of radius R either
    side, a middle recessed to Rc with a circular opening round the cradle,
    and a dark recess behind the opening."""
    zc = S.ELEV_Z * MM
    R, Rc, band = P["R"] * MM, P["Rc"] * MM, P["band"] * MM
    r_open, x_back = P["r_open"] * MM, P["x_back"] * MM
    yi = hw - band
    mid = drum("PortShield", coll, mats["paint"], Rc, t, -yi - 0.002, yi + 0.002, a0, a1)
    cut = bl.cyl("open_cut", tmp, r_open, 1.2, (0.9, 0.0, zc), axis="X", seg=48)
    bl.boolean(mid, [cut])
    parts = [mid]
    for sgn in (-1, 1):
        y0, y1 = sorted((sgn * hw, sgn * yi))
        parts.append(drum("band", coll, mats["paint"], R, R - Rc + t, y0, y1, a0, a1))
        n = int((a1 - a0 - 6.0) / 4.5)
        for k in range(n + 1):
            a = math.radians(a0 + 3.0 + (a1 - a0 - 6.0) * k / n)
            b = bl.cyl("bolt", coll, 0.010, 0.012, (R + 0.005, sgn * (yi + 0.022), zc), axis="X", seg=6,
                       mat=mats["paint"], smooth=0.0)
            c = Vector((0.0, 0.0, zc))
            bl.transform_mesh(b, Matrix.Translation(c) @ Matrix.Rotation(-a, 4, "Y") @ Matrix.Translation(-c))
            parts.append(b)
    shield = bl.join(parts, "PortShield")
    # the recess behind the opening: a short dark tube and its back plate
    prof = [(x_back, 0.0), (x_back, r_open), (Rc, r_open)]
    recess = revolve_x("PortRecess", coll, prof, mats["slot"], seg=48, smooth=30.0, center=(0, 0, zc))
    return shield, recess


def flange(coll, mat, x, r_in, r_out, t=0.05):
    zc = S.ELEV_Z * MM
    prof = [(x - 0.02, r_in), (x + t, r_in), (x + t, r_out - 0.012), (x + t - 0.012, r_out), (x - 0.02, r_out)]
    ob = revolve_x("PortFlange", coll, prof, mat, seg=48, smooth=30.0, center=(0, 0, zc))
    # bolt heads round the flange
    bolts = []
    for k in range(16):
        a = 2 * math.pi * k / 16
        rr = r_out - 0.03
        bolts.append(bl.cyl("bolt", coll, 0.011, 0.016, (x + t + 0.008, rr * math.cos(a), zc + rr * math.sin(a)),
                            axis="X", seg=6, mat=mat))
    return bl.join([ob] + bolts, "PortFlange")


def tube(coll, mat, G):
    """Barrel: sleeve with collar, tapered tube, muzzle swell."""
    zc = S.ELEV_Z * MM
    sl = G["sleeve"]
    taper = Pchip([x for x, r in G["tube"]], [r for x, r in G["tube"]])
    mz = G["muzzle"]
    x_end = G["breech_x"] + G["length"]
    prof = [(sl["x0"] - 5.0, 0.0), (sl["x0"] - 5.0, sl["r"]), (sl["x1"] - sl["collar_w"] - 8, sl["r"]),
            (sl["x1"] - sl["collar_w"], sl["collar_r"]), (sl["x1"], sl["collar_r"]), (sl["x1"] + 6, G["tube"][0][1])]
    for x in np.linspace(G["tube"][0][0] + 40.0, mz["x0"] - 20.0, 24):
        prof.append((float(x), float(taper(x))))
    prof += [(mz["x0"], mz["r"]), (x_end - 6.0, mz["r"]), (x_end, mz["r"] - 6.0), (x_end, 0.0)]
    prof = [(x * MM, r * MM) for x, r in prof]
    return revolve_x("Barrel", coll, prof, mat, seg=40, smooth=30.0, center=(0, 0, zc))


def bore(coll, mat, G):
    zc = S.ELEV_Z * MM
    x_end = (G["breech_x"] + G["length"]) * MM
    return bl.cyl("Bore", coll, S.BORE / 2 * MM, 0.002, (x_end + 0.0004, 0, zc), axis="X", seg=32, mat=mat)


def cradle(coll, mat, G, x0):
    zc = S.ELEV_Z * MM
    c = G["cradle"]
    x1 = c["x1"] * MM
    r = c["r"] * MM
    prof = [(x0 - 0.05, 0.0), (x0 - 0.05, r), (x1 - 0.015, r), (x1, r - 0.012), (x1, 0.0)]
    return revolve_x("Cradle", coll, prof, mat, seg=40, smooth=30.0, center=(0, 0, zc))


def cradle_fitting(coll, mat, F):
    """Fan-shaped fitting on top of the cradle (J1/J4/asahi): a housing with
    a rounded top, five ribs fanning out from the bottom of its front face,
    a lug on top and a neck down to the cradle."""
    zc = S.ELEV_Z * MM
    x0, x1 = F["x0"] * MM, F["x1"] * MM
    w, h, z = F["w"] * MM, F["h"] * MM, F["z"] * MM
    r = w / 2
    zb = z - h / 2                                  # bottom of the housing
    zr = z + h / 2 - r                              # centre of the rounded top
    out = [(r, zb), (r, zr)]
    out += [(r * math.cos(a), zr + r * math.sin(a)) for a in np.linspace(0, math.pi, 17)[1:-1]]
    out += [(-r, zr), (-r, zb)]
    house = bl.prism("housing", coll, out, "YZ", x0, x1, mat, bevel=0.012, smooth=35.0)
    parts = [house]
    hub = (0.0, zb + 0.05)
    for a in np.radians([30, 60, 90, 120, 150]):
        L = (zr + r - 0.04 - hub[1]) if abs(a - math.pi / 2) < 0.1 else 0.85 * r / max(abs(math.cos(a)), 0.5)
        tip = (hub[0] + L * math.cos(a), hub[1] + L * math.sin(a))
        nx, ny = -math.sin(a) * 0.012, math.cos(a) * 0.012
        q = [(hub[0] + nx, hub[1] + ny), (tip[0] + nx * 0.4, tip[1] + ny * 0.4),
             (tip[0] - nx * 0.4, tip[1] - ny * 0.4), (hub[0] - nx, hub[1] - ny)]
        parts.append(bl.prism("rib", coll, q, "YZ", x1 - 0.005, x1 + 0.025, mat, smooth=0.0))
    parts.append(bl.box("lug", coll, (0.08, 0.10, 0.05), ((x0 + x1) / 2 + 0.01, 0.0, zr + r + 0.02), mat,
                        bevel=0.008))
    neck_top = zb + 0.01
    neck_bot = zc + S.M4_GUN["cradle"]["r"] * MM - 0.03
    parts.append(bl.box_minmax("neck", coll, (x0 + 0.02, -0.09, neck_bot), (x1 - 0.02, 0.09, neck_top), mat,
                               bevel=0.008))
    return bl.join(parts, "CradleFitting")


def _barrel_r(G, x):
    """Outer radius (mm) of what the boot covers at x: cradle, sleeve, tube."""
    if x <= G["cradle"]["x1"]:
        return G["cradle"]["r"]
    sl = G["sleeve"]
    if x <= sl["x1"]:
        return sl["collar_r"] if x >= sl["x1"] - sl["collar_w"] else sl["r"]
    return G["tube"][0][1]


def boot(coll, mat, G, nx=40, na=40):
    """Boot over the cradle front and sleeve.  Fabric (Mod 4, J1/J4):
    irregular crumpled folds, made from a fixed set of waves so that every
    run gives the same shape, and a cuff at the muzzle end.  Rubber (Mod 2):
    smooth taper."""
    zc = S.ELEV_Z * MM
    b = G["boot"]
    x0, x1, amp = b["x0"], b["x1"], b["crumple"]
    nx = nx if amp > 0 else 6
    rng = np.random.RandomState(4562)              # fixed: the shape never changes
    waves = [(rng.uniform(0.5, 1.0), rng.randint(2, 7), rng.uniform(2.0, 7.0), rng.uniform(0, 2 * math.pi),
              rng.uniform(0, 2 * math.pi)) for _ in range(7)]
    norm = sum(w[0] for w in waves)
    cuff = 45.0 if amp > 0 else 0.0
    bm = bmesh.new()
    rings = []

    def ring(x, rad):
        rows = []
        for j in range(na):
            a = 2 * math.pi * j / na
            r = rad(a)
            rows.append(bm.verts.new((x * MM, r * MM * math.cos(a), zc + r * MM * math.sin(a))))
        rings.append(rows)

    r_in0 = _barrel_r(G, x0) - 2.0
    r_in1 = _barrel_r(G, x1 + 1.0) - 2.0
    ring(x0, lambda a: r_in0)
    xs_end = x1 - cuff
    for i in range(nx + 1):
        t = i / nx
        x = x0 + (xs_end - x0) * t
        base = b["r0"] + (b["r1"] - b["r0"]) * t
        env = math.sin(math.pi * t) ** 0.6

        def rad(a, t=t, base=base, env=env):
            if amp <= 0:
                return base
            # 1 - 2|sin|: sharp creases, rounded hollows between them
            d = sum(A * (1.0 - 2.0 * abs(math.sin(0.5 * (k * a + m * math.pi * t + p1))))
                    * (0.6 + 0.4 * math.sin(m * math.pi * t + p2)) for A, k, m, p1, p2 in waves) / norm
            return base + amp * env * (1.6 * d)
        ring(x, rad)
    if cuff:
        rc = b["r1"] + 8.0
        ring(xs_end + 4.0, lambda a: rc)
        ring(x1, lambda a: rc)
    ring(x1, lambda a: r_in1)
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for j in range(na):
            bm.faces.new((r0[j], r0[(j + 1) % na], r1[(j + 1) % na], r1[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bl.from_bm("Boot", bm, coll, mat, 28.0 if amp > 0 else 50.0)


def end_plates(coll, mat, G):
    """Square plates either side of the cradle front, each with four bolts
    and a round boss facing forward (J1/J4, asahi)."""
    zc = S.ELEV_Z * MM
    p = G["end_plate"]
    x, w, h, t = p["x"] * MM, p["w"] * MM, p["h"] * MM, p["t"] * MM
    r_c = G["cradle"]["r"] * MM
    parts = []
    for sgn in (-1, 1):
        y = sgn * p["y"] * MM
        parts.append(bl.box("plate", coll, (t, w, h), (x - t / 2, y, zc), mat, bevel=0.006))
        # web joining the plate to the cradle
        yi = sgn * (r_c - 0.03)
        yo = y - sgn * w / 2
        parts.append(bl.box_minmax("web", coll, (x - 0.13, min(yi, yo), zc - 0.08), (x - t, max(yi, yo), zc + 0.08),
                                   mat, bevel=0.005))
        parts.append(bl.cyl("boss", coll, p["boss_r"] * MM, 0.035, (x + 0.0175, y, zc), axis="X", seg=20, mat=mat,
                            bevel=0.004))
        for dy in (-1, 1):
            for dz in (-1, 1):
                parts.append(bl.cyl("bolt", coll, 0.012, 0.012, (x + 0.006, y + dy * (w / 2 - 0.03),
                                                                    zc + dz * (h / 2 - 0.03)),
                                    axis="X", seg=6, mat=mat, smooth=0.0))
    return bl.join(parts, "CradleEndPlates")


def tampion(coll, mats, G):
    """JMSDF muzzle tampion: navy face, gold rim and a gold cherry-blossom
    badge (photo J1)."""
    zc = S.ELEV_Z * MM
    x_end = (G["breech_x"] + G["length"]) * MM
    r = (G["muzzle"]["r"] - 7.0) * MM
    face = bl.cyl("TampionFace", coll, r, 0.010, (x_end + 0.005, 0, zc), axis="X", seg=40, mat=mats["tampion"])
    rim_ = revolve_x("TampionRim", coll, [(x_end + 0.001, r - 0.008), (x_end + 0.013, r - 0.008),
                                         (x_end + 0.013, r + 0.001), (x_end + 0.001, r + 0.001)],
                     mats["gold"], seg=40, smooth=30.0, center=(0, 0, zc))
    # five-petal blossom
    pts = []
    for k in range(5 * 24):
        a = 2 * math.pi * k / (5 * 24)
        rr = 0.046 * (0.62 + 0.38 * abs(math.cos(2.5 * a))) - 0.006 * (abs(math.cos(2.5 * a)) > 0.985)
        pts.append((rr * math.cos(a + math.pi / 2), zc + rr * math.sin(a + math.pi / 2)))
    badge = bl.prism("TampionBadge", coll, pts, "YZ", x_end + 0.010, x_end + 0.0135, mats["gold"], smooth=0.0)
    return {"TampionFace": face, "TampionRim": rim_, "TampionBadge": badge}


def build(coll, mats, mod, with_tampion, tmp=None):
    G = S.M4_GUN if mod == "mod4" else S.M2_GUN
    parts = {}
    if mod == "mod4":
        P = G["port_shield"]
        hw = S.M4_SLOT_HALF * MM - 0.012
        parts["PortShield"], parts["PortRecess"] = port_shield_m4(coll, tmp or coll, mats, hw, P)
        x_back = P["x_back"] * MM
        parts["PortFlange"] = flange(coll, mats["paint"], x_back, 0.17, P["flange_r"] * MM)
        parts["Cradle"] = cradle(coll, mats["paint"], G, x_back)
        parts["CradleFitting"] = cradle_fitting(coll, mats["paint"], G["fitting"])
        parts["CradleEndPlates"] = end_plates(coll, mats["paint"], G)
    else:
        R, hw = 0.97, S.M2_SLOT_HALF * MM - 0.012
        parts["PortShield"] = port_shield(coll, mats, R, hw)
        parts["PortFlange"] = flange(coll, mats["paint"], R, 0.17, min(hw - 0.02, G["port_shield"]["r_out"] * MM))
        parts["Cradle"] = cradle(coll, mats["paint"], G, R)
    parts["Barrel"] = tube(coll, mats["barrel"], G)
    parts["Boot"] = boot(coll, mats["boot"], G)
    if with_tampion:
        parts.update(tampion(coll, mats, G))
    else:
        parts["Bore"] = bore(coll, mats["bore"], G)
    return parts
