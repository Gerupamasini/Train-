"""Elevating mass seen from outside: the gun-port shield (a cylinder segment
round the trunnion axis that closes the port as the gun elevates), its
flange, the cradle, the barrel (Mk 36 5"/62 or Mk 19 5"/54) with sleeve,
collar and muzzle, the boot and (JMSDF) the muzzle tampion.

All parts are made at 0 deg elevation; build.py parents them to the
elevation pivot on the trunnion axis (X 0, Z 2.159)."""
import math

import bmesh
import numpy as np
from mathutils import Vector

import spec as S
from geom import Pchip, revolve_x
from lib import bl

MM = S.MM


def port_shield(coll, mat, R, hw, a0=-55.0, a1=112.0, t=0.04, seg=40):
    """Cylinder segment, radius R about the trunnion axis (Y), |y| <= hw."""
    zc = S.ELEV_Z * MM
    bm = bmesh.new()
    outer, inner = [], []
    for i in range(seg + 1):
        a = math.radians(a0 + (a1 - a0) * i / seg)
        c, s = math.cos(a), math.sin(a)
        outer.append([bm.verts.new((R * c, y, zc + R * s)) for y in (-hw, hw)])
        inner.append([bm.verts.new(((R - t) * c, y, zc + (R - t) * s)) for y in (-hw, hw)])
    for i in range(seg):
        o0, o1, i0, i1 = outer[i], outer[i + 1], inner[i], inner[i + 1]
        bm.faces.new((o0[0], o1[0], o1[1], o0[1]))
        bm.faces.new((i0[1], i1[1], i1[0], i0[0]))
        bm.faces.new((o0[0], i0[0], i1[0], o1[0]))
        bm.faces.new((o1[1], i1[1], i0[1], o0[1]))
    for o, i in ((outer[0], inner[0]), (outer[-1], inner[-1])):
        bm.faces.new((o[0], o[1], i[1], i[0]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bl.from_bm("PortShield", bm, coll, mat, 30.0)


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


def cradle_fitting(coll, mat, x):
    """Scallop-shaped bracket on top of the cradle front (photos J1/J4)."""
    zc = S.ELEV_Z * MM
    r = 0.125
    pts = [(x + r * math.cos(a), zc + 0.16 + r * math.sin(a)) for a in np.linspace(0, math.pi, 13)]
    fan = bl.prism("fan", coll, pts, "XZ", -0.018, 0.018, mat, smooth=0.0)
    ribs = []
    for a in np.linspace(0.25, math.pi - 0.25, 5):
        q = [(x, zc + 0.16), (x + r * math.cos(a - 0.04), zc + 0.16 + r * math.sin(a - 0.04)),
             (x + r * math.cos(a + 0.04), zc + 0.16 + r * math.sin(a + 0.04))]
        ribs.append(bl.prism("rib", coll, q, "XZ", -0.03, 0.03, mat, smooth=0.0))
    base = bl.box("fitbase", coll, (0.2, 0.12, 0.05), (x, 0, zc + 0.165), mat, bevel=0.01)
    return bl.join([fan, base] + ribs, "CradleFitting")


def boot(coll, mat, G):
    """Boot over the cradle front and sleeve, with shallow folds."""
    zc = S.ELEV_Z * MM
    b = G["boot"]
    xs = np.linspace(b["x0"], b["x1"], 90)
    t = (xs - b["x0"]) / (b["x1"] - b["x0"])
    r = b["r0"] + (b["r1"] - b["r0"]) * t
    r = r + 7.0 * np.abs(np.sin(math.pi * b["folds"] * t)) * (1 - 0.6 * t)
    prof = [(b["x0"] * MM, 0.0)] + [(float(x) * MM, float(rr) * MM) for x, rr in zip(xs, r)]
    prof += [(b["x1"] * MM, 0.0)]
    return revolve_x("Boot", coll, prof, mat, seg=40, smooth=50.0, center=(0, 0, zc))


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


def build(coll, mats, mod, with_tampion):
    G = S.M4_GUN if mod == "mod4" else S.M2_GUN
    if mod == "mod4":
        R, hw = 0.95, S.M4_SLOT_HALF * MM - 0.012
    else:
        R, hw = 0.97, S.M2_SLOT_HALF * MM - 0.012
    parts = {}
    parts["PortShield"] = port_shield(coll, mats["paint"], R, hw)
    parts["PortFlange"] = flange(coll, mats["paint"], R, 0.17, min(hw - 0.02, G["port_shield"]["r_out"] * MM))
    parts["Cradle"] = cradle(coll, mats["paint"], G, R)
    if mod == "mod4":
        parts["CradleFitting"] = cradle_fitting(coll, mats["paint"], R + 0.17)
    parts["Barrel"] = tube(coll, mats["barrel"], G)
    parts["Boot"] = boot(coll, mats["boot"], G)
    if with_tampion:
        parts.update(tampion(coll, mats, G))
    else:
        parts["Bore"] = bore(coll, mats["bore"], G)
    return parts
