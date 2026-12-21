"""Hanger of the gondola: a round tube in the YZ plane (cabin frame) that
leaves the grip carriage sideways to the door side, drops, and swings back
under the rope to the roof mount; plus the clevis block that joins it to
the carriage on the swing pivot."""
import math

import spec as S
from lib import bl


def arc(cy, cz, r, a0, a1, n):
    """Points on an arc in the YZ plane (degrees), without the first point."""
    out = []
    for i in range(1, n + 1):
        t = math.radians(a0 + (a1 - a0) * i / n)
        out.append((cy + r * math.cos(t), cz + r * math.sin(t)))
    return out


def path(lite=False):
    H = S.HANGER
    n = 6 if lite else 14
    za, y0, yo, rt, rl = H["arm_z"], H["y0"], H["y_out"], H["r_top"], H["r_low"]
    zb = H["z_low"] + 2 * rl                         # bottom of the vertical leg
    pts = [(y0, za), (yo + rt, za)]                  # arm, heading -Y
    pts += arc(yo + rt, za - rt, rt, 90.0, 180.0, n)            # bend down
    pts += [(yo, zb)]                                            # vertical leg
    pts += arc(yo + rl, zb, rl, 180.0, 270.0, n)                # bend to +Y
    pts += arc(yo + rl, zb - 2 * rl, rl, 90.0, 0.0, n)          # bend down over the roof centre
    pts += [(yo + 2 * rl, H["z_end"])]
    return [(0.0, y, z) for y, z in pts]


def build(coll, mats, lite=False):
    H = S.HANGER
    parts = {}
    parts["Hanger"] = bl.curve_mesh("Hanger", coll, path(lite), H["r"], mats["steel"],
                                    res=8 if lite else 16, smooth=50.0, weld=True)
    px, py, pz = S.SWING_PIVOT
    parts["HangerClevis"] = bl.box("HangerClevis", coll, (0.15, 0.14, 0.13), (px, py, pz + S.ROPE_Z),
                                   mats["steel"], bevel=0.0 if lite else 0.015)
    return parts
