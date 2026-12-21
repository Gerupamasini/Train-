"""Hanger of the gondola: a round tube in the YZ plane (cabin frame) that
leaves the grip carriage sideways to the door side, drops, and swings back
under the rope to the roof mount; plus the clevis block that joins it to
the carriage on the swing pivot.

mode 'print': a 1.2 mm tube (1/200) through spec.HANGER_PRINT corners,
vertical and 45 deg runs joined by fillets, so it prints without supports;
it ends inside the grip wedge (no clevis)."""
import math

from mathutils import Vector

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


def fillet_path(corners, r, n=8):
    """Polyline through corner points (Y, Z) with each inner corner rounded
    by a fillet of radius r."""
    P = [Vector(c) for c in corners]
    out = [P[0]]
    for i in range(1, len(P) - 1):
        d1 = (P[i] - P[i - 1]).normalized()
        d2 = (P[i + 1] - P[i]).normalized()
        turn = math.acos(max(-1.0, min(1.0, d1.dot(d2))))
        if turn < 1e-6:
            out.append(P[i])
            continue
        t = r * math.tan(turn / 2)
        a = P[i] - d1 * t
        left = d1.x * d2.y - d1.y * d2.x > 0                 # turning counter-clockwise
        nrm = Vector((-d1.y, d1.x)) if left else Vector((d1.y, -d1.x))
        c = a + nrm * r
        a0 = math.atan2(a.y - c.y, a.x - c.x)
        sweep = turn if left else -turn
        for k in range(n + 1):
            ang = a0 + sweep * k / n
            out.append(Vector((c.x + r * math.cos(ang), c.y + r * math.sin(ang))))
    out.append(P[-1])
    return [(0.0, p.x, p.y) for p in out]


def build(coll, mats, mode="lod0"):
    parts = {}
    if mode == "print":
        H = S.HANGER_PRINT
        parts["Hanger"] = bl.curve_mesh("Hanger", coll, fillet_path(H["corners"], H["fillet"]), H["r"],
                                        mats["steel"], res=16, smooth=50.0, weld=True)
        return parts
    lite = mode == "lod1"
    H = S.HANGER
    parts["Hanger"] = bl.curve_mesh("Hanger", coll, path(lite), H["r"], mats["steel"],
                                    res=8 if lite else 16, smooth=50.0, weld=True)
    px, py, pz = S.SWING_PIVOT
    parts["HangerClevis"] = bl.box("HangerClevis", coll, (0.15, 0.14, 0.13), (px, py, pz + S.ROPE_Z),
                                   mats["steel"], bevel=0.0 if lite else 0.015)
    return parts
