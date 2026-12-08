"""The two spray lips ("smiles") on the bow of the Lun: shelves running from
the stem knuckles round the bow and aft along the sides (side view of the
three-view; front and three-quarter photographs).  Each lip is a separate
part a side: SprayLip_Upper_L/R, SprayLip_Lower_L/R.

Section of a lip: a flat top a little above its centre line, a sharp outer
edge `out` m off the skin, and a sloping underside back to the skin.
"""
import math

import numpy as np

import spec as S
import hull as H
from geom import P, Pchip
import mk


def _tables(d):
    s, z = zip(*d["pts"])
    return Pchip(s, z), Pchip(s, d["out"])


def build_lip(coll, mat, d, sign, name):
    zf, of = _tables(d)
    s0, s1 = d["pts"][0][0], d["pts"][-1][0]
    t = d["t"]
    rings = []
    for s in np.linspace(s0, s1, 48):
        z = float(zf(s))
        out = max(float(of(s)), 0.02)
        ys = H.surface_y(s, z)
        ysl = H.surface_y(s, z - 0.6 * out - t)
        sec = [(max(ys - 0.10, 0.01), z + t), (ys + out * 0.92, z + 0.02), (ys + out, z - 0.01),
               (ys + out * 0.95, z - 0.05), (max(ysl - 0.10, 0.01), z - 0.6 * out - t)]
        ring = [P(s, sign * y, zz) for y, zz in sec]
        if sign < 0:
            ring = list(reversed(ring))
        rings.append(ring)
    return mk.solid_loft(name, coll, rings, mat, cap0="fan", cap1="fan", smooth=35.0)


def build(coll, mat):
    out = {}
    for sign, sx in ((1, "L"), (-1, "R")):
        for nm, d in (("Upper", S.LIP_UPPER), ("Lower", S.LIP_LOWER)):
            n = f"SprayLip_{nm}_{sx}"
            out[n] = build_lip(coll, mat, d, sign, n)
    return out
