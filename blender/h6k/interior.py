"""Flight-deck interior of the H6K seen through the canopy (game variant):
floor, captain's and co-pilot's seats side by side, control columns with
wheels, instrument panel and coaming under the windscreen, throttle
quadrant, flight engineer's panel and radio operator's table behind, and a
rear bulkhead.  The cavity itself is canopy.cavity_cutter (the canopy inset
by its skin, down to FLOOR_Z, between CAV_S0 and CAV_S1)."""
import math

from mathutils import Vector

import canopy as C
import hull as H
from geom import P
import mk
from lib import bl

FLOOR_Z = C.FLOOR_Z
SEAT_S = 4.55


def half_width(s, z, skin=0.06):
    return H.surface_y(s, z) - skin


def seat(name, coll, s, y, mats):
    z = FLOOR_Z
    objs = [bl.box(name + "_Pan", coll, (0.46, 0.44, 0.07), P(s, y, z + 0.46), mats["seat"], bevel=0.02),
            bl.box(name + "_Back", coll, (0.46, 0.08, 0.60), P(s + 0.25, y, z + 0.80), mats["seat"], bevel=0.02),
            bl.box(name + "_Base", coll, (0.30, 0.34, 0.42), P(s + 0.04, y, z + 0.21), mats["cockpit"], bevel=0.01)]
    for dy in (-0.21, 0.21):
        objs.append(bl.box(f"{name}_Arm{'L' if dy > 0 else 'R'}", coll, (0.04, 0.32, 0.04),
                           P(s + 0.05, y + dy, z + 0.66), mats["cockpit"], bevel=0.008))
    return objs


def build(coll, mats):
    objs = []
    s0, s1 = C.CAV_S0, C.CAV_S1
    w = min(half_width(0.5 * (s0 + s1), FLOOR_Z + 0.05), C.CAV_HALF)
    objs.append(bl.box("Cockpit_Floor", coll, (2 * w, s1 - s0 - 0.04, 0.04),
                       P(0.5 * (s0 + s1), 0, FLOOR_Z + 0.02), mats["wood"]))
    # captain (port) and co-pilot (starboard), side by side under the long panes
    for nm, y in (("Seat_Captain", 0.46), ("Seat_CoPilot", -0.46)):
        objs += seat(nm, coll, SEAT_S, y, mats)
        sc = SEAT_S - 0.62
        col = nm.replace("Seat", "Column")
        objs.append(mk.tube(col, coll, [P(sc, y, FLOOR_Z), P(sc + 0.02, y, FLOOR_Z + 0.55),
                                        P(sc - 0.04, y, FLOOR_Z + 0.80)], 0.03, mats["dark"], seg=10))
        # control wheel
        objs.append(mk.revolve_profile(nm.replace("Seat", "Wheel"), coll,
                                       [(0.012 * math.cos(a), 0.16 + 0.012 * math.sin(a)) for a in
                                        [2 * math.pi * i / 8 for i in range(8)]],
                                       P(sc - 0.06, y, FLOOR_Z + 0.86), Vector((0, -1, 0.35)), mats["dark"],
                                       seg=24, closed=True, smooth=60.0))
        # rudder pedals
        for dy in (-0.12, 0.12):
            objs.append(bl.box(f"{nm.replace('Seat', 'Pedal')}{'L' if dy > 0 else 'R'}", coll,
                               (0.06, 0.09, 0.20), P(sc - 0.42, y + dy, FLOOR_Z + 0.16), mats["dark"], bevel=0.01))
    # instrument panel under the windscreen and the coaming above it
    zp = FLOOR_Z + 0.79
    objs.append(bl.box("Cockpit_InstrumentPanel", coll, (1.70, 0.05, 0.42), P(3.55, 0, zp), mats["dark"], bevel=0.01))
    for i in range(16):
        col, row = i % 8, i // 8
        y = -0.70 + col * 0.20
        objs.append(mk.revolve_profile(f"Cockpit_Gauge{i:02d}", coll,
                                       [(0, 0), (0, 0.045), (0.015, 0.045), (0.015, 0)],
                                       P(3.52, y, zp + 0.08 - row * 0.17), Vector((0, -1, 0)), mats["gauge"], seg=16))
    objs.append(bl.box("Cockpit_Coaming", coll, (1.70, 0.24, 0.04), P(3.50, 0, zp + 0.23), mats["cockpit"],
                       bevel=0.01))
    # central pedestal with the throttle quadrant (four levers)
    objs.append(bl.box("Cockpit_Throttles", coll, (0.24, 0.55, 0.62), P(4.05, 0, FLOOR_Z + 0.31),
                       mats["cockpit"], bevel=0.02))
    for k in range(4):
        y = -0.09 + 0.06 * k
        objs.append(mk.tube(f"Cockpit_Lever{k}", coll, [P(4.05, y, FLOOR_Z + 0.62), P(3.98, y, FLOOR_Z + 0.80)],
                            0.008, mats["metal"], seg=6))
    # flight engineer (starboard) and radio operator (port) behind the pilots
    objs.append(bl.box("Cockpit_EngineerPanel", coll, (0.70, 0.05, 0.62), P(5.55, -0.80, FLOOR_Z + 1.00),
                       mats["dark"], bevel=0.01))
    objs += seat("Seat_Engineer", coll, 5.45, -0.42, mats)
    objs.append(bl.box("Cockpit_RadioTable", coll, (0.70, 0.55, 0.04), P(5.50, 0.62, FLOOR_Z + 0.74),
                       mats["cockpit"], bevel=0.01))
    objs.append(bl.box("Cockpit_Radio", coll, (0.45, 0.30, 0.32), P(5.55, 0.74, FLOOR_Z + 0.92), mats["dark"],
                       bevel=0.01))
    # rear bulkhead with a door opening outline (dark panel)
    sb = s1 - 0.03
    wb = C.CAV_HALF
    objs.append(bl.box("Cockpit_RearBulkhead", coll, (2 * wb, 0.03, 1.15), P(sb, 0, FLOOR_Z + 0.575),
                       mats["cockpit"]))
    objs.append(bl.box("Cockpit_BulkheadDoor", coll, (0.55, 0.035, 0.95), P(sb - 0.005, 0, FLOOR_Z + 0.50),
                       mats["dark"]))
    clip_to_cavity(coll, [o for o in objs if o.name in CLIPPED])
    return objs


# wide boxes that would otherwise poke through the narrow windscreen section or
# above the curved deck at the rear corners
CLIPPED = ("Cockpit_InstrumentPanel", "Cockpit_Coaming", "Cockpit_EngineerPanel", "Cockpit_RadioTable",
           "Cockpit_Radio", "Cockpit_RearBulkhead", "Cockpit_BulkheadDoor")


def clip_to_cavity(coll, objs):
    """Intersect the parts with the cockpit cavity (inside of the canopy and
    the hull below it), so nothing shows outside the canopy."""
    import bpy
    cav = C.cavity_cutter(coll)
    for o in objs:
        bl.boolean(o, [cav], "INTERSECT", keep=True)
    bpy.data.objects.remove(cav)
