"""Small parts of the Lun (photographs at Kaspiysk and Derbent):
  * NoseAerial: the antenna frame over the nose - two posts on the forehead,
    a boom running forward to above the nose tip and a crossbar with
    downturned ends at its front (the "trident" of the front views)
  * Aerial_<k>: two whip / blade aerials on the roof behind the cockpit
  * Hydroski: the retractable planing ski under the forebody (retracted,
    flush with a small step round it)
  * Handrail_L/R: the grab rails along the deck edge either side of the
    launchers
  * Cleat_<k>_X: mooring cleats on the bow
"""
import math

from mathutils import Vector

import spec as S
import hull as H
from geom import P
import mk


def _roof(s, y=0.0):
    z = H.roof_z(s, y)
    return z if z is not None else float(S.TOP(s))


def nose_aerial(coll, mat):
    from lib import bl
    objs = []
    zb = 7.66
    posts = (5.35, 6.75)
    for k, s in enumerate(posts):
        objs.append(mk.tube(f"na_post{k}", coll, [P(s, 0.0, _roof(s) - 0.05), P(s - 0.10, 0.0, zb)], 0.045, mat, seg=10))
    # boom: from behind the rear post forward to above the nose tip, rising a little
    boom = [P(7.05, 0.0, zb - 0.02), P(4.0, 0.0, zb + 0.06), P(0.55, 0.0, zb + 0.22)]
    objs.append(mk.tube("na_boom", coll, boom, 0.050, mat, seg=12))
    # diagonal brace from the front post
    objs.append(mk.tube("na_brace", coll, [P(posts[0], 0.0, _roof(posts[0]) + 0.10), P(3.6, 0.0, zb + 0.05)], 0.030,
                        mat, seg=8))
    # crossbar at the front with the downturned ends
    cz = zb + 0.22
    objs.append(mk.tube("na_cross", coll, [P(0.65, -0.78, cz + 0.08), P(0.60, 0.0, cz), P(0.65, 0.78, cz + 0.08)],
                        0.035, mat, seg=10))
    for k, y in enumerate((-0.78, 0.78, 0.0)):
        p0 = P(0.65 if y else 0.55, y, cz + (0.08 if y else 0.0))
        objs.append(mk.tube(f"na_tip{k}", coll, [p0, p0 + Vector((0, -0.10, -0.42))], 0.025, mat, seg=8))
    # second, shorter crossbar on the boom
    objs.append(mk.tube("na_cross2", coll, [P(2.2, -0.45, zb + 0.10), P(2.2, 0.45, zb + 0.10)], 0.025, mat, seg=8))
    return bl.join(objs, "NoseAerial")


def aerials(coll, mat):
    from lib import bl
    out = {}
    for k, (s, y, h) in enumerate(((7.55, 0.55, 0.55), (8.30, -0.55, 0.55), (20.6, 0.0, 0.70))):
        z = _roof(s, abs(y))
        base = bl.box(f"a_base{k}", coll, (0.10, 0.20, 0.05), P(s, y, z + 0.01), mat, bevel=0.015)
        mast = mk.tube(f"a_mast{k}", coll, [P(s, y, z), P(s + 0.10, y, z + h), P(s - 0.30, y, z + h + 0.02)], 0.018,
                       mat, seg=8)
        out[f"Aerial_{k}"] = bl.join([base, mast], f"Aerial_{k}")
    return out


def hydroski(coll, mat):
    """Retracted ski: a shallow plate under the planing bottom, pointed at
    the front."""
    Hs = S.HYDROSKI
    import numpy as np
    rings = []
    for s in np.linspace(Hs["s0"], Hs["s1"], 18):
        t = (s - Hs["s0"]) / (Hs["s1"] - Hs["s0"])
        w = Hs["half"] * min(1.0, 0.25 + t / 0.3) ** 0.6
        ring = []
        for j in range(16):
            a = 2 * math.pi * j / 16
            y = w * math.cos(a)
            zb = H.bottom_z(s, y)
            z = zb + (0.10 if math.sin(a) > 0 else -0.07 * (1.0 - 0.6 * t)) * abs(math.sin(a))
            ring.append(P(s, y, z))
        rings.append(ring)
    return mk.solid_loft("Hydroski", coll, rings, mat, cap0="fan", cap1="flat", smooth=35.0)


def handrails(coll, mat):
    from lib import bl
    out = {}
    import numpy as np
    for sign, sx in ((1, "L"), (-1, "R")):
        y = 1.75
        pts, posts = [], []
        for s in np.linspace(14.0, 49.0, 36):
            z = _roof(s, y) + 0.20
            pts.append(P(s, sign * y, z))
        objs = [mk.tube(f"hr_rail{sx}", coll, pts, 0.016, mat, seg=6)]
        for k, s in enumerate(np.linspace(14.0, 49.0, 15)):
            z = _roof(s, y)
            objs.append(mk.tube(f"hr_post{sx}{k}", coll, [P(s, sign * y, z - 0.03), P(s, sign * y, z + 0.21)], 0.014,
                                mat, seg=6))
        out[f"Handrail_{sx}"] = bl.join(objs, f"Handrail_{sx}")
    return out


def cleats(coll, mat):
    from lib import bl
    out = {}
    for sign, sx in ((1, "L"), (-1, "R")):
        for k, s in enumerate((1.6, 12.6)):
            y = 0.9 if s < 3 else 1.2
            z = _roof(s, y)
            base = bl.box(f"cl_b{k}{sx}", coll, (0.10, 0.36, 0.05), P(s, sign * y, z + 0.01), mat, bevel=0.015)
            horn = bl.box(f"cl_h{k}{sx}", coll, (0.06, 0.48, 0.05), P(s, sign * y, z + 0.10), mat, bevel=0.02)
            post = bl.box(f"cl_p{k}{sx}", coll, (0.06, 0.10, 0.10), P(s, sign * y, z + 0.05), mat, bevel=0.01)
            out[f"Cleat_{k}_{sx}"] = bl.join([base, horn, post], f"Cleat_{k}_{sx}")
    return out


def build(coll, mats):
    out = {"NoseAerial": nose_aerial(coll, mats["metal"]), "Hydroski": hydroski(coll, mats["skin"])}
    out.update(aerials(coll, mats["metal"]))
    out.update(handrails(coll, mats["metal"]))
    out.update(cleats(coll, mats["metal"]))
    return out
