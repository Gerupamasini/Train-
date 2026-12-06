"""Simplified cockpit interior seen through the canopy: floor, two pilot
seats, control columns, instrument panel and glare shield, flight-engineer
panel and the bulkhead behind. The flight-deck cavity itself is cut by
canopy.cavity_cutter (cabin section inset by SKIN, from CAV_S0 to CAV_S1)."""

from mathutils import Vector

from geom import P
import canopy as C
import mk
from lib import bl

SKIN = 0.035
CAV_S0, CAV_S1 = 3.92, 7.30
FLOOR_Z = 3.30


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
        objs += seat(nm, coll, 5.52, y, mats)
        # control column with yoke
        objs.append(mk.tube(nm.replace("Seat", "Column"), coll,
                            [P(5.10, y, FLOOR_Z), P(5.13, y, FLOOR_Z + 0.55), P(5.07, y, FLOOR_Z + 0.85)],
                            0.03, mats["dark"], seg=10))
        objs.append(mk.tube(nm.replace("Seat", "Yoke"), coll,
                            [P(5.05, y - 0.17, FLOOR_Z + 0.92), P(5.07, y - 0.12, FLOOR_Z + 0.88),
                             P(5.07, y + 0.12, FLOOR_Z + 0.88), P(5.05, y + 0.17, FLOOR_Z + 0.92)],
                            0.018, mats["dark"], seg=8))
    # instrument panel and glare shield
    objs.append(bl.box("Cockpit_InstrumentPanel", coll, (1.6, 0.05, 0.40), P(4.77, 0, FLOOR_Z + 0.98),
                       mats["dark"], bevel=0.01))
    for i in range(14):
        col, row = i % 7, i // 7
        y = -0.66 + col * 0.22
        objs.append(mk.revolve_profile(f"Cockpit_Gauge{i:02d}", coll, [(0, 0), (0, 0.045), (0.015, 0.045), (0.015, 0)],
                                       P(4.74, y, FLOOR_Z + 1.06 - row * 0.16), Vector((0, -1, 0)),
                                       mats["gauge"], seg=16))
    # glare shield: kept behind the raked windscreen (outer panes sweep aft)
    objs.append(bl.box("Cockpit_GlareShield", coll, (1.30, 0.20, 0.04), P(4.83, 0, FLOOR_Z + 1.20),
                       mats["dark"], bevel=0.01))
    # throttle quadrant between the seats
    objs.append(bl.box("Cockpit_Throttles", coll, (0.22, 0.45, 0.55), P(5.25, 0, FLOOR_Z + 0.32),
                       mats["cockpit"], bevel=0.02))
    # flight engineer / navigator stations behind
    objs.append(bl.box("Cockpit_EngineerPanel", coll, (0.06, 0.9, 0.7), P(6.55, -0.55, FLOOR_Z + 0.95),
                       mats["dark"], bevel=0.01))
    objs.append(bl.box("Cockpit_NavTable", coll, (0.7, 0.9, 0.04), P(6.40, 0.62, FLOOR_Z + 0.75),
                       mats["cockpit"], bevel=0.01))
    objs += seat("Seat_Engineer", coll, 6.15, -0.55, mats)
    # rear bulkhead: the cavity section itself (the roof here is already
    # blending back into the fuselage), so it can never show through the skin
    sb = CAV_S1 - 0.04
    h = C.cavity_half(sb, FLOOR_Z, SKIN + 0.005)
    ring = [(y, z) for (y, z) in h] + [(-y, z) for (y, z) in reversed(h[1:-1])]
    objs.append(bl.prism("Cockpit_RearBulkhead", coll, ring, "XZ", sb - 10 - 0.02, sb - 10 + 0.02,
                         mats["cockpit"]))
    return objs
