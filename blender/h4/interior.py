"""Flight-deck interior of the H-4 (game variant), after the ASME landmark
brochure and museum photographs:

  pilot (port) and co-pilot (starboard) side by side under the windscreen,
  control columns with wheels, rudder pedals, instrument panel and coaming,
  throttle pedestal with eight throttles between them; the flight engineer's
  station on the starboard side behind the co-pilot, the radio operator's
  station on the port side behind the pilot, the flight-test recorder desk
  and the strain-gauge calibration table further aft (port), the propeller
  test console (starboard), crew-rest seats, the ladder to the top hatch and
  the spiral stairway down to the cargo deck; birch ring frames and
  stringers of the Duramold structure.

The cavity itself is cab.cavity_cutter (hull and cab inset by the skin above
FLOOR_Z, from the windscreen to the wing front spar).
"""
import math

import numpy as np
from mathutils import Vector

import cab as C
import hull as H
from geom import P
import mk
from lib import bl

FLOOR_Z = C.FLOOR_Z


def wall_y(s, z, skin=C.SKIN):
    return H.surface_y(s, z) - skin


def seat(name, coll, s, y, mats, yaw=0.0, z=FLOOR_Z):
    objs = [bl.box(name + "_Pan", coll, (0.50, 0.48, 0.09), P(s, y, z + 0.48), mats["seat"], bevel=0.03),
            bl.box(name + "_Back", coll, (0.50, 0.09, 0.68), P(s + 0.27, y, z + 0.86), mats["seat"], bevel=0.03),
            bl.box(name + "_Base", coll, (0.32, 0.36, 0.44), P(s + 0.04, y, z + 0.22), mats["cockpit"], bevel=0.015)]
    for dy in (-0.24, 0.24):
        objs.append(bl.box(f"{name}_Arm{'L' if dy > 0 else 'R'}", coll, (0.05, 0.36, 0.05),
                           P(s + 0.06, y + dy, z + 0.70), mats["cockpit"], bevel=0.01))
    if yaw:
        for o in objs:
            o.data.transform(_rot_about(P(s, y, z), yaw))
    return objs


def _rot_about(c, ang):
    from mathutils import Matrix
    c = Vector(c)
    return Matrix.Translation(c) @ Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation(-c)


def column(name, coll, s, y, mats):
    z = FLOOR_Z
    objs = [mk.tube(name + "_Post", coll, [P(s + 0.10, y, z), P(s, y, z + 0.62), P(s - 0.04, y, z + 0.80)],
                    0.035, mats["cockpit"], seg=10)]
    # wheel (rim, hub, two spokes)
    c = P(s - 0.06, y, z + 0.86)
    rim = [(math.cos(t) * 0.014, 0.19 + math.sin(t) * 0.014) for t in np.linspace(0, 2 * math.pi, 9)[:-1]]
    objs.append(mk.revolve_profile(name + "_Wheel", coll, rim, c, Vector((0, -1, 0.25)), mats["rubber"],
                                   seg=28, closed=True))
    objs.append(mk.tube(name + "_Spoke", coll, [c + Vector((-0.19, 0.01, 0)), c + Vector((0.19, 0.01, 0))],
                        0.012, mats["metal"], seg=6))
    for dy in (-0.17, 0.17):
        objs.append(bl.box(f"{name}_Pedal{'L' if dy > 0 else 'R'}", coll, (0.10, 0.04, 0.22),
                           P(s - 0.42, y + dy, z + 0.16), mats["metal"], bevel=0.01,
                           rot=(math.radians(-35), 0, 0)))
    return objs


def gauge(name, coll, c, axis, sign, mats, r=0.046):
    """Instrument: metal bezel, black dial face and a white needle; `c` is
    the centre of the dial face, which looks along `sign` x `axis`."""
    d = Vector((1, 0, 0) if axis == "X" else (0, 1, 0)) * sign
    c = Vector(c)
    parts = [bl.cyl(name, coll, r, 0.025, c - d * 0.0125, axis=axis, seg=18, mat=mats["metal"]),
             bl.cyl(name + "_dial", coll, r * 0.84, 0.004, c, axis=axis, seg=18, mat=mats["gauge"])]
    size = (0.003, 0.006, r * 0.62) if axis == "X" else (0.006, 0.003, r * 0.62)
    parts.append(bl.box(name + "_needle", coll, size, c + d * 0.003 + Vector((0, 0, r * 0.26)), mats["white"]))
    return bl.join(parts, name)


def instrument_panel(coll, mats):
    """Main panel under the windscreen with the coaming; two-step panel with
    gauge rows for pilot, co-pilot and the eight engines in the middle."""
    objs = []
    s = 5.86
    z0, z1 = FLOOR_Z + 0.55, FLOOR_Z + 1.05
    hw = wall_y(s, z1) - 0.05
    objs.append(bl.box("Cockpit_Panel", coll, (2 * hw, 0.08, z1 - z0), P(s, 0, 0.5 * (z0 + z1)), mats["gauge"],
                       bevel=0.01))
    objs.append(bl.box("Cockpit_Coaming", coll, (2 * hw + 0.04, 0.30, 0.06), P(s - 0.08, 0, z1 + 0.03),
                       mats["cockpit"], bevel=0.02))
    objs.append(bl.box("Cockpit_PanelBase", coll, (2 * hw, 0.10, z0 - FLOOR_Z), P(s + 0.02, 0, 0.5 * (z0 + FLOOR_Z)),
                       mats["cockpit"], bevel=0.01))
    # gauges: dial faces with bezels
    k = 0
    for cy, ncol, nrow in ((0.70, 4, 3), (-0.70, 4, 3), (0.0, 4, 4)):
        for i in range(ncol):
            for j in range(nrow):
                y = cy + (i - (ncol - 1) / 2) * 0.12
                z = z0 + 0.08 + j * 0.115
                if z > z1 - 0.06:
                    continue
                # dial faces look aft to the pilots, on the aft face of the panel
                objs.append(gauge(f"Gauge_{k:02d}", coll, P(s + 0.04 + 0.026, y, z), "Y", +1, mats,
                                  0.046 if (i + j) % 3 else 0.038))
                k += 1
    return objs


def throttles(coll, mats):
    """Pedestal between the pilots with eight throttle levers and the
    propeller pitch and mixture levers."""
    objs = []
    s, z = 6.25, FLOOR_Z
    objs.append(bl.box("Cockpit_Pedestal", coll, (0.42, 0.80, 0.72), P(s, 0, z + 0.36), mats["cockpit"],
                       bevel=0.03))
    for i in range(8):
        y = -0.18 + i * 0.0514
        a = P(s - 0.05, y, z + 0.72)
        b = P(s - 0.22, y, z + 0.96)
        objs.append(mk.tube(f"Throttle_{i}", coll, [a, b], 0.008, mats["metal"], seg=6))
        objs.append(bl.box(f"ThrottleKnob_{i}", coll, (0.035, 0.03, 0.03), b, mats["black"], bevel=0.008))
    return objs


def station(name, coll, s0, s1, side, mats, kind="panel"):
    """Crew station against the side wall: desk, cabinet, instruments and a
    swivel seat facing it.  On the starboard wall the gauges or equipment
    racks hang on a wall panel above the desk; on the port side the window
    band fills the wall, so the instruments sit in a low console on the desk."""
    objs = []
    z = FLOOR_Z
    sc = 0.5 * (s0 + s1)
    # the sides lean inwards above the shoulder line: keep clear of the
    # wall over the whole height of the station
    yw = min(wall_y(ss, z + h) for ss in (s0, sc, s1) for h in (0.75, 1.05, 1.45))
    y_desk = side * (yw - 0.32)
    objs.append(bl.box(name + "_Desk", coll, (0.62, s1 - s0, 0.05), P(sc, y_desk, z + 0.74), mats["wood"], bevel=0.01))
    objs.append(bl.box(name + "_Cabinet", coll, (0.52, s1 - s0 - 0.06, 0.70), P(sc, y_desk + side * 0.04, z + 0.36),
                       mats["cockpit"], bevel=0.01))
    if side < 0:
        # wall panel / rack above the desk, three rows of instruments
        yp, depth, rows, z_row0 = side * (yw - 0.08), 0.12, 3, z + 0.88
        objs.append(bl.box(name + "_WallPanel", coll, (depth, s1 - s0, 0.62), P(sc, yp, z + 1.10), mats["gauge"],
                           bevel=0.01))
    else:
        # console on the desk under the windows, two rows of instruments
        depth = 0.24
        yp, rows, z_row0 = side * (yw - 0.10 - depth / 2), 2, z + 0.86
        objs.append(bl.box(name + "_WallPanel", coll, (depth, s1 - s0 - 0.04, 0.26), P(sc, yp, z + 0.90),
                           mats["gauge"], bevel=0.01))
    face = yp - side * depth / 2
    n = int((s1 - s0) / 0.16)
    for i in range(n):
        for j in range(rows):
            ss = s0 + 0.10 + i * 0.16
            zz = z_row0 + j * (0.17 if rows == 3 else 0.11)
            if kind == "radio":
                objs.append(bl.box(f"{name}_Knob{i}{j}", coll, (0.05, 0.10, 0.09), P(ss, face - side * 0.01, zz),
                                   mats["metal"], bevel=0.01))
            else:
                objs.append(gauge(f"{name}_Gauge{i}{j}", coll, P(ss, face - side * 0.026, zz), "X", -side,
                                  mats, 0.045))
    objs += seat(name + "_Seat", coll, sc, side * (yw - 0.95), mats, yaw=side * math.pi / 2)
    return objs


def spiral_stair(coll, mats, s=15.45, y=-0.95, r=0.80, depth=3.6):
    """Spiral stairway from the flight deck down to the cargo deck: central
    column, wedge treads and a hand rail (cockpit-stairway photograph)."""
    objs = []
    z_top = FLOOR_Z
    objs.append(bl.cyl("Stair_Column", coll, 0.07, depth + 1.0, P(s, y, z_top - depth / 2 + 0.5), seg=16,
                       mat=mats["metal"]))
    n = 16
    for i in range(n):
        a = 2 * math.pi * i / 12.0
        zz = z_top - 0.22 * (i + 1)
        c = P(s, y, zz)
        d = Vector((math.cos(a), math.sin(a), 0))
        t = Vector((-math.sin(a), math.cos(a), 0))
        objs.append(bl.box(f"Stair_Tread{i:02d}", coll, (0.30, r, 0.04), c + d * (r / 2 + 0.03), mats["wood"],
                           bevel=0.01, rot=(0, 0, a - math.pi / 2)))
    pts = []
    for i in range(0, 4 * n + 1):
        a = 2 * math.pi * (i / 4) / 12.0
        zz = z_top - 0.22 * (i / 4 + 1) + 0.85
        pts.append(P(s, y, 0) + Vector((math.cos(a) * r, math.sin(a) * r, zz)))
    objs.append(mk.tube("Stair_Rail", coll, pts, 0.02, mats["metal"], seg=8, cap=True))
    # floor well rail
    ring = [(math.cos(t) * 0.02, r + 0.12 + math.sin(t) * 0.02) for t in np.linspace(0, 2 * math.pi, 7)[:-1]]
    objs.append(mk.revolve_profile("Stair_WellRail", coll, ring, P(s, y, z_top + 0.95), Vector((0, 0, 1)),
                                   mats["metal"], seg=32, closed=True))
    for k in range(4):
        a = 2 * math.pi * (k + 0.5) / 4
        p = P(s, y, z_top) + Vector((math.cos(a) * (r + 0.12), math.sin(a) * (r + 0.12), 0))
        objs.append(mk.tube(f"Stair_Post{k}", coll, [p, p + Vector((0, 0, 0.95))], 0.02, mats["metal"], seg=6))
    return objs


def ladder(name, coll, s, mats):
    """Ladder to the top hatch."""
    objs = []
    z0, z1 = FLOOR_Z, C.top_z(s, 0.0) - 0.05
    for dy in (-0.22, 0.22):
        objs.append(mk.tube(f"{name}_Rail{'L' if dy > 0 else 'R'}", coll, [P(s + 0.35, dy, z0), P(s, dy, z1)],
                            0.022, mats["metal"], seg=8))
    n = int((z1 - z0) / 0.30)
    for i in range(1, n + 1):
        t = i / (n + 1)
        objs.append(mk.tube(f"{name}_Rung{i}", coll, [P(s + 0.35 * (1 - t), -0.22, z0 + (z1 - z0) * t),
                                                       P(s + 0.35 * (1 - t), 0.22, z0 + (z1 - z0) * t)],
                            0.014, mats["metal"], seg=6))
    return objs


def frames(coll, mats):
    """Birch ring frames (upper half) and two stringers each side, visible
    through the window band."""
    objs = []
    s = 6.4
    k = 0
    while s < C.CAV_S1 - 0.2:
        h = C.cavity_half(s)
        pts = [(y, z) for y, z in h if z > FLOOR_Z + 0.02]
        poly = []
        for y, z in pts[1:]:
            poly.append(P(s, y - 0.04 * (1 if y > 0.2 else 0), z - 0.08))
        mirror = [P(s, -p.x + 0.0, p.z) for p in reversed(poly)]
        line = mirror + poly
        line = [P(s, q.x, q.z) for q in line]
        if len(line) > 3:
            objs.append(mk.tube(f"Frame_{k:02d}", coll, line, 0.045, mats["wood"], seg=6))
        s += 0.61 * 2
        k += 1
    return objs


def build(coll, mats):
    objs = []
    s0, s1 = C.CAV_S0, C.CAV_S1
    # floor with the stair well
    floor = bl.box("Cockpit_Floor", coll, (2 * wall_y(11.0, FLOOR_Z + 0.05) + 0.1, s1 - s0 - 0.05, 0.06),
                   P(0.5 * (s0 + s1), 0, FLOOR_Z - 0.03), mats["floor"])
    hole = bl.cyl("c_well", coll, 0.92, 0.5, P(15.45, -0.95, FLOOR_Z), seg=32)
    mk.boolean(floor, [hole])
    objs.append(floor)
    # rear bulkhead (wing front spar) with a door
    bh = bl.box("Cockpit_Bulkhead", coll, (8.0, 0.06, 3.0), P(s1 - 0.04, 0, FLOOR_Z + 1.5), mats["wood"])
    objs.append(bh)
    objs.append(bl.box("Cockpit_BulkheadDoor", coll, (0.80, 0.03, 1.85), P(s1 - 0.08, 0, FLOOR_Z + 0.93),
                       mats["cockpit"], bevel=0.02))
    objs += instrument_panel(coll, mats)
    objs += throttles(coll, mats)
    for nm, y in (("Pilot", 0.68), ("Copilot", -0.68)):
        objs += seat(nm + "_Seat", coll, 6.62, y, mats)
        objs += column(nm + "_Column", coll, 6.08, y, mats)
    objs += station("Engineer", coll, 8.40, 10.20, -1, mats, "panel")
    objs += station("Radio", coll, 8.40, 9.70, +1, mats, "radio")
    objs += station("Recorder", coll, 10.10, 11.30, +1, mats, "panel")
    objs += station("StrainGauge", coll, 11.70, 12.90, +1, mats, "radio")
    objs += station("AsstEngineer", coll, 13.30, 14.50, +1, mats, "panel")
    objs += station("PropTest", coll, 12.60, 14.00, -1, mats, "radio")
    for k, (s, y) in enumerate(((11.6, -0.9), (11.6, -1.55))):
        objs += seat(f"Rest{k}_Seat", coll, s, y, mats)
    objs += spiral_stair(coll, mats)
    objs += ladder("HatchLadder", coll, 7.30, mats)
    objs += frames(coll, mats)
    # clip everything to the cavity so nothing pokes through the skin
    cav = C.cavity_cutter(coll)
    keep = []
    import bpy
    clip = ("Frame_", "Cockpit_", "Gauge_")
    for o in objs:
        if not (o.name.startswith(clip) or o.name.endswith(("_Desk", "_Cabinet", "_WallPanel"))
                or "_Gauge" in o.name or "_Knob" in o.name):
            keep.append(o)
            continue
        bl.boolean(o, [cav], "INTERSECT", keep=True)
        if len(o.data.polygons) == 0:
            bpy.data.objects.remove(o)
            continue
        keep.append(o)
    bpy.data.objects.remove(cav)
    return keep
