"""Flight-deck cavity and a simplified cockpit interior seen through the
glazing: floor, two pilot seats, control columns, instrument panel and
glare shield, flight-engineer panel and the bulkhead behind."""
import math

import bmesh
import numpy as np
from mathutils import Vector

import spec as S
import hull as H
from geom import P
import mk
from lib import bl

SKIN = 0.035
CAV_S0, CAV_S1 = 3.92, 7.30
FLOOR_Z = 3.30


def cockpit_cavity(coll):
    """Inner offset of the hull limited to the flight deck (above the floor)."""
    rings = []
    ss = np.linspace(CAV_S0, CAV_S1, 26)
    for s in ss:
        pr = H.params(s)
        pr = dict(pr)
        pr["bc"] -= SKIN
        pr["bs"] -= SKIN
        pr["zt"] -= SKIN
        pr["zs"] -= SKIN * 0.5
        h = H.half_section(pr, 10, 20, 20)
        h = [(y, max(z, FLOOR_Z)) for (y, z) in h if z >= FLOOR_Z - 0.3]
        h = [(max(y - 0.0, 0.0), z) for y, z in h]
        # make sure it starts on the centre line at floor level
        h = [(0.0, FLOOR_Z)] + [p for p in h if p[1] > FLOOR_Z + 1e-3]
        h[-1] = (0.0, h[-1][1])
        ring = [P(s, y, z) for y, z in h] + [P(s, -y, z) for y, z in reversed(h[1:-1])]
        rings.append(ring)
    n = min(len(r) for r in rings)
    rings = [r[:n] if len(r) == n else _resample(r, n) for r in rings]
    return mk.solid_loft("cut_cockpit", coll, rings, None, "flat", "flat", smooth=None)


def _resample(ring, n):
    a = np.array([tuple(v) for v in ring] + [tuple(ring[0])])
    seg = np.linalg.norm(np.diff(a, axis=0), axis=1)
    L = np.concatenate([[0], np.cumsum(seg)])
    t = np.linspace(0, L[-1], n + 1)[:-1]
    return [Vector((np.interp(x, L, a[:, 0]), np.interp(x, L, a[:, 1]), np.interp(x, L, a[:, 2]))) for x in t]


def seat(name, coll, s, y, mats):
    objs = []
    objs.append(bl.box(name + "_Pan", coll, (0.46, 0.46, 0.07), P(s, y, FLOOR_Z + 0.45), mats["seat"], bevel=0.02))
    back = bl.box(name + "_Back", coll, (0.46, 0.08, 0.62), P(s + 0.25, y, FLOOR_Z + 0.78), mats["seat"], bevel=0.02)
    objs.append(back)
    objs.append(bl.box(name + "_Base", coll, (0.30, 0.34, 0.42), P(s + 0.04, y, FLOOR_Z + 0.21), mats["cockpit"], bevel=0.01))
    return objs


def build(coll, mats):
    objs = []
    # floor
    objs.append(bl.box("Cockpit_Floor", coll, (2.1, CAV_S1 - CAV_S0 - 0.1, 0.04),
                       P(0.5 * (CAV_S0 + CAV_S1), 0, FLOOR_Z + 0.02), mats["cockpit"]))
    # pilot seats (captain port, co-pilot starboard)
    for nm, y in (("Seat_Captain", 0.48), ("Seat_CoPilot", -0.48)):
        objs += seat(nm, coll, 5.30, y, mats)
        # control column with yoke
        objs.append(mk.tube(nm.replace("Seat", "Column"), coll,
                            [P(4.85, y, FLOOR_Z), P(4.88, y, FLOOR_Z + 0.55), P(4.82, y, FLOOR_Z + 0.85)],
                            0.03, mats["dark"], seg=10))
        objs.append(mk.tube(nm.replace("Seat", "Yoke"), coll,
                            [P(4.80, y - 0.17, FLOOR_Z + 0.92), P(4.82, y - 0.12, FLOOR_Z + 0.88),
                             P(4.82, y + 0.12, FLOOR_Z + 0.88), P(4.80, y + 0.17, FLOOR_Z + 0.92)],
                            0.018, mats["dark"], seg=8))
    # instrument panel and glare shield
    objs.append(bl.box("Cockpit_InstrumentPanel", coll, (1.6, 0.05, 0.40), P(4.52, 0, FLOOR_Z + 0.98),
                       mats["dark"], bevel=0.01))
    for i in range(14):
        col, row = i % 7, i // 7
        y = -0.66 + col * 0.22
        objs.append(mk.revolve_profile(f"Cockpit_Gauge{i:02d}", coll, [(0, 0), (0, 0.045), (0.015, 0.045), (0.015, 0)],
                                       P(4.49, y, FLOOR_Z + 1.06 - row * 0.16), Vector((0, -1, 0)),
                                       mats["gauge"], seg=16))
    objs.append(bl.box("Cockpit_GlareShield", coll, (1.6, 0.25, 0.04), P(4.48, 0, FLOOR_Z + 1.20),
                       mats["cockpit"], bevel=0.01))
    # throttle quadrant between the seats
    objs.append(bl.box("Cockpit_Throttles", coll, (0.22, 0.45, 0.55), P(5.0, 0, FLOOR_Z + 0.32),
                       mats["cockpit"], bevel=0.02))
    # flight engineer / navigator stations behind
    objs.append(bl.box("Cockpit_EngineerPanel", coll, (0.06, 0.9, 0.7), P(6.55, -0.55, FLOOR_Z + 0.95),
                       mats["dark"], bevel=0.01))
    objs.append(bl.box("Cockpit_NavTable", coll, (0.7, 0.9, 0.04), P(6.40, 0.62, FLOOR_Z + 0.75),
                       mats["cockpit"], bevel=0.01))
    objs += seat("Seat_Engineer", coll, 6.15, -0.55, mats)
    objs.append(bl.box("Cockpit_RearBulkhead", coll, (2.3, 0.04, 1.5), P(CAV_S1 - 0.04, 0, FLOOR_Z + 0.75),
                       mats["cockpit"]))
    return objs
