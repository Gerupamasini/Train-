"""Flight deck of the Lun (game variant): the cavity is cut by
cockpit.cavity_cutter and lined with the quilted green insulation of the
Soviet flight decks; here the furniture: floor, instrument panel with the
glareshield, gauges and two CRT displays (teal panels), the centre pedestal
with the eight engine throttles, two control columns with ram's-horn yokes,
rudder pedals, two pilots' seats, the overhead panel, the flight
engineer's station behind the right seat and the rear bulkhead with its
door.
"""
import math

from mathutils import Vector

import spec as S
import hull as H
import cockpit as C
from geom import P
import mk

FD = S.FLIGHT_DECK


def _roof(s, y=0.0):
    z = H.roof_z(s, y)
    return z if z is not None else float(S.TOP(s))


def seat(name, coll, mats, s, y, face=-1.0):
    """Pilot's seat facing forward (face = -1: towards -s)."""
    from lib import bl
    zf = FD["z_floor"]
    objs = [bl.box(name + "_base", coll, (0.42, 0.42, 0.30), P(s, y, zf + 0.15), mats["metal_dark"], bevel=0.02),
            bl.box(name + "_cush", coll, (0.52, 0.50, 0.12), P(s, y, zf + 0.36), mats["seat"], bevel=0.04),
            bl.box(name + "_back", coll, (0.52, 0.12, 0.72), P(s - 0.30 * face, y, zf + 0.76), mats["seat"],
                   bevel=0.04, rot=(math.radians(-12 * face), 0, 0)),
            bl.box(name + "_head", coll, (0.32, 0.10, 0.20), P(s - 0.36 * face, y, zf + 1.20), mats["seat"],
                   bevel=0.03)]
    for k, dy in enumerate((-0.28, 0.28)):
        objs.append(bl.box(f"{name}_arm{k}", coll, (0.06, 0.42, 0.06), P(s - 0.02 * face, y + dy, zf + 0.58),
                           mats["metal_dark"], bevel=0.01))
    return bl.join(objs, name)


def yoke(name, coll, mats, s, y):
    zf = FD["z_floor"]
    from lib import bl
    col = mk.tube(name + "_col", coll, [P(s + 0.15, y, zf), P(s + 0.02, y, zf + 0.62), P(s, y, zf + 0.70)], 0.035,
                  mats["metal_dark"], seg=10)
    hub = bl.box(name + "_hub", coll, (0.14, 0.10, 0.10), P(s + 0.03, y, zf + 0.72), mats["black"], bevel=0.02)
    horn = mk.tube(name + "_horn", coll, [P(s + 0.06, y - 0.17, zf + 0.86), P(s + 0.04, y - 0.17, zf + 0.72),
                                          P(s + 0.04, y + 0.17, zf + 0.72), P(s + 0.06, y + 0.17, zf + 0.86)],
                   0.022, mats["black"], seg=8)
    return bl.join([col, hub, horn], name)


def on_face(face, z, h=0.0, tilt=20.0):
    """(s, z) of the point at height z on the slanted panel face (through the
    point face=(s, z), leaning forward by tilt), moved h out of the face."""
    t = math.radians(tilt)
    sf, zf = face
    return sf - (z - zf) * math.tan(t) + h * math.cos(t), z + h * math.sin(t)


def gauges(name, coll, mats, face, y0, y1, z0, z1, n_y, n_z, r=0.040, tilt=20.0):
    """Round gauges standing on the panel face (a slanted plane facing aft)."""
    from lib import bl
    objs = []
    t = math.radians(tilt)
    d = Vector((0.0, math.cos(t), math.sin(t)))       # outward from the panel face (aft, up)
    for i in range(n_y):
        for j in range(n_z):
            y = y0 + (y1 - y0) * (i + 0.5) / n_y
            s, z = on_face(face, z0 + (z1 - z0) * (j + 0.5) / n_z, -0.002, tilt)
            objs.append(mk.revolve_profile(f"{name}_{i}_{j}", coll,
                                           [(0.0, 0.0), (0.0, r), (0.012, r), (0.012, r * 0.82), (0.006, 0.0)],
                                           P(s, y, z), d, mats["gauge"], seg=14, smooth=40.0))
    return bl.join(objs, name)


def build(coll, mats):
    from lib import bl
    out = {}
    zf = FD["z_floor"]
    out["FD_Floor"] = bl.box("FD_Floor", coll, (2.7, FD["s1"] - FD["s0"] - 0.5, 0.05),
                             P(0.5 * (FD["s0"] + FD["s1"]) + 0.2, 0.0, zf - 0.025), mats["floor"])
    # instrument panel: slanted teal panel across the cockpit with the glareshield
    ps = 5.55
    tilt = math.radians(20)
    panel = bl.box("FD_Panel_p", coll, (2.30, 0.10, 0.62), P(ps, 0.0, zf + 0.62), mats["panel"], bevel=0.02,
                   rot=(tilt, 0, 0))
    shield = bl.box("FD_Panel_g", coll, (2.36, 0.36, 0.06), P(ps - 0.12, 0.0, zf + 0.96), mats["black"], bevel=0.02)
    under = bl.box("FD_Panel_u", coll, (2.10, 0.40, 0.30), P(ps - 0.10, 0.0, zf + 0.15), mats["panel"], bevel=0.02)
    out["FD_Panel"] = bl.join([panel, shield, under], "FD_Panel")
    # aft face of the slanted panel: a point on it (the gauges, displays and
    # CRT stand on this face)
    face = (ps + 0.05 * math.cos(tilt), zf + 0.62 + 0.05 * math.sin(tilt))
    for k, y in enumerate((0.62, -0.62)):
        out[f"FD_Gauges_{k}"] = gauges(f"FD_Gauges_{k}", coll, mats, face, y - 0.42, y + 0.42, zf + 0.40,
                                       zf + 0.72, 4, 2)
        s, z = on_face(face, zf + 0.84, 0.012)
        out[f"FD_Display_{k}"] = bl.box(f"FD_Display_{k}", coll, (0.22, 0.03, 0.16), P(s, y, z),
                                        mats["screen"], bevel=0.01, rot=(tilt, 0, 0))
    # the large CRT in the middle of the panel and the gauges below it
    s, z = on_face(face, zf + 0.80, 0.027)
    out["FD_CRT"] = bl.box("FD_CRT", coll, (0.34, 0.06, 0.26), P(s, 0.0, z), mats["screen"],
                           bevel=0.015, rot=(tilt, 0, 0))
    out["FD_Gauges_C"] = gauges("FD_Gauges_C", coll, mats, face, -0.30, 0.30, zf + 0.36, zf + 0.62, 4, 2)
    # centre pedestal with the eight throttles
    ped = bl.box("FD_Pedestal_b", coll, (0.44, 1.30, 0.55), P(6.55, 0.0, zf + 0.27), mats["panel"], bevel=0.03)
    objs = [ped]
    for k in range(8):
        y = -0.18 + 0.36 * k / 7
        objs.append(bl.box(f"FD_thr{k}", coll, (0.022, 0.05, 0.24), P(6.30, y, zf + 0.66), mats["metal"],
                           bevel=0.006, rot=(math.radians(-25), 0, 0)))
        objs.append(bl.box(f"FD_knob{k}", coll, (0.035, 0.05, 0.035), P(6.25, y, zf + 0.77), mats["black"],
                           bevel=0.01))
    out["FD_Throttles"] = bl.join(objs, "FD_Throttles")
    for sx, y in (("L", 0.66), ("R", -0.66)):
        out[f"FD_Seat_{sx}"] = seat(f"FD_Seat_{sx}", coll, mats, 6.85, y)
        out[f"FD_Yoke_{sx}"] = yoke(f"FD_Yoke_{sx}", coll, mats, 6.15, y)
        out[f"FD_Pedals_{sx}"] = bl.join([bl.box(f"FD_ped{sx}{k}", coll, (0.10, 0.06, 0.18),
                                                 P(5.95, y + dy, zf + 0.12), mats["black"], bevel=0.01,
                                                 rot=(math.radians(30), 0, 0)) for k, dy in enumerate((-0.12, 0.12))],
                                         f"FD_Pedals_{sx}")
    # overhead panel hanging from the roof between the seats
    zr = _roof(7.0, 0.0) - 0.10
    out["FD_Overhead"] = bl.box("FD_Overhead", coll, (0.80, 1.30, 0.14), P(7.0, 0.0, zr - 0.07), mats["panel"],
                                bevel=0.02)
    # flight engineer's station behind the right seat, facing starboard
    eng_panel = bl.box("FD_Eng_p", coll, (0.10, 1.60, 0.90), P(8.75, -1.15, zf + 0.75), mats["panel"], bevel=0.02)
    eng_desk = bl.box("FD_Eng_d", coll, (0.45, 1.50, 0.05), P(8.75, -0.92, zf + 0.72), mats["panel"], bevel=0.01)
    out["FD_EngineerStation"] = bl.join([eng_panel, eng_desk], "FD_EngineerStation")
    # engine gauges on the engineer's panel (inboard face at y = -1.10)
    eg = []
    for i in range(6):
        for j in range(3):
            s = 8.15 + 1.20 * (i + 0.5) / 6
            z = zf + 0.82 + 0.30 * (j + 0.5) / 3
            eg.append(mk.revolve_profile(f"FD_eg_{i}_{j}", coll,
                                         [(0.0, 0.0), (0.0, 0.034), (0.012, 0.034), (0.012, 0.028), (0.006, 0.0)],
                                         P(s, -1.098, z), Vector((1.0, 0.0, 0.0)), mats["gauge"], seg=14,
                                         smooth=40.0))
    out["FD_EngineerGauges"] = bl.join(eg, "FD_EngineerGauges")
    out["FD_EngineerSeat"] = seat("FD_EngineerSeat", coll, mats, 8.75, -0.45, face=-1.0)
    # equipment racks on the port wall
    out["FD_Rack"] = bl.box("FD_Rack", coll, (0.45, 1.40, 0.95), P(8.85, 0.98, zf + 0.48), mats["metal_dark"],
                            bevel=0.02)
    # rear bulkhead with the door to the cabin
    bh = bl.box("FD_Bulkhead_w", coll, (2.9, 0.06, 1.65), P(FD["s1"] - 0.30, 0.0, zf + 0.82), mats["panel"])
    door = bl.box("FD_Bulkhead_d", coll, (0.62, 0.04, 1.45), P(FD["s1"] - 0.34, 0.0, zf + 0.74), mats["metal_dark"],
                  bevel=0.02)
    bhd = bl.join([bh, door], "FD_Bulkhead")
    # trim it to the inside of the roof (a flat plate would poke through the
    # curved top beside the roof hatch)
    mk.boolean(bhd, [C.cavity_cutter(coll, mats["panel"], t=0.10)], op="INTERSECT")
    out["FD_Bulkhead"] = bhd
    return out
