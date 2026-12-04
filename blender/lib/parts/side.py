"""Body-side parts.

Local frame: origin on the outer side surface, +Y out of the side, +X along
the car, +Z up.  Build for the +Y side; the -Y side is the same part turned
180 deg about Z."""
import math

from lib import bl


def grab_handle(coll, M, h=1.28, standoff=0.045, r=0.012):
    """Vertical grab handle beside a door.  Origin: lower fixing point."""
    return [bl.curve_mesh("GrabHandle", coll, [(0, -0.005, 0), (0, standoff, 0.03), (0, standoff, h - 0.03),
                                               (0, -0.005, h)], r, M["stainless"], res=6)]


def crew_step(coll, M, w=0.42, d=0.20, hang=0.34, out=0.02):
    """Step plate under a crew door on two hangers.  Origin: on the body
    bottom edge line at step height, step centre."""
    p = [bl.box("CrewStep", coll, (w, d, 0.012), (0, out, 0), M["steel_dark"], bevel=0.003)]
    for x in (-w / 2 + 0.01, w / 2 - 0.01):
        p.append(bl.box("CrewStepHanger", coll, (0.025, 0.02, hang), (x, -0.04, hang / 2), M["steel_dark"]))
    return p


def door_lamp(coll, M, size=0.05, proud=0.025):
    """Door-open indicator lamp."""
    return [bl.prism("DoorLamp", coll, bl.rrect(size, size, 0.02, 3), "XZ", 0.0, proud, M["door_lamp"])]


def door_buttons(coll, M):
    """Outside door push-button box (open / close)."""
    p = [bl.prism("DoorButtonBox", coll, bl.rrect(0.07, 0.16, 0.01, 2), "XZ", 0.0, 0.018, M["black_plastic"])]
    for z, role in ((0.04, "button_green"), (-0.04, "button_red")):
        p.append(bl.prism("DoorButton", coll, bl.rrect(0.035, 0.035, 0.015, 3, 0.0, z), "XZ", 0.018, 0.026, M[role]))
    return p


def side_dest(coll, M, w=0.38, h=0.20):
    """Side destination indicator (LED) in a black frame."""
    return [bl.prism("SideDestFrame", coll, bl.rrect(w, h, 0.02, 3), "XZ", 0.0, 0.012, M["black_plastic"]),
            bl.prism("SideDestLED", coll, bl.rrect(w - 0.04, h - 0.05, 0.01, 3), "XZ", 0.012, 0.016,
                     M["dest_led_side"])]


def rain_gutter(coll, M, length, embed=0.004, out=0.024, lip=0.006, h=0.030, role="body", hook=0, rise=0.022,
                rb=0.006):
    """L-section rain gutter (水切り) strip right under a cant edge.  Origin:
    on the side surface at the cant-edge height, centred along its length;
    the strip top is 4 mm below it.  hook = +1 / -1 bends the strip's +X / -X
    end up the side by `rise` (inner bend radius rb), as the gutters over the
    cab doors end towards the car end (photo 100-46); 0 leaves it straight."""
    zt, zb = -0.004, -0.004 - h
    ro = rb + h
    x0, x1 = -length / 2, length / 2
    if hook > 0:
        x1 -= ro
    elif hook < 0:
        x0 += ro
    sec = [(0.0, zb), (out, zb), (out, zt), (out - lip, zt), (out - lip, zb + 0.007), (0.0, zb + 0.007)]
    ob = bl.prism("RainGutter", coll, [(y - embed, z) for y, z in sec], "YZ", x0, x1, M[role])
    bl.bevel_mod(ob, 0.0025, 2, 40)
    out_ = [ob]
    if hook:
        xe = hook * length / 2
        cx, cz = xe - hook * ro, zt + rb
        angs = [math.radians(90 * i / 8) for i in range(9)]
        pts = [(cx + hook * ro * math.sin(a), cz - ro * math.cos(a)) for a in angs]
        pts += [(xe, cz + rise), (xe - hook * h, cz + rise)]
        pts += [(cx + hook * rb * math.sin(a), cz - rb * math.cos(a)) for a in reversed(angs)]
        # reaches 30 mm into the side: above the cant edge the body falls back
        end = bl.prism("RainGutterHook", coll, pts, "XZ", -embed - 0.03, out - lip, M[role])
        bl.bevel_mod(end, 0.002, 2, 40)
        out_.append(end)
    return out_


def door_drip(coll, M, length, h=0.02, proud=0.018, role="body"):
    """Drip strip over a door opening.  Origin: strip centre on the side."""
    return [bl.prism("DoorDrip", coll, bl.rrect(length, h, 0.0, 1), "XZ", 0.0, proud, M[role])]
