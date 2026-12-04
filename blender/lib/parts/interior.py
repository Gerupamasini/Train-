"""Interior fittings.

Wall-mounted parts are built against a wall on the +Y side: origin on the
floor (or at the stated height) at the wall surface, the part reaching into
the car towards -Y.  Turn them 180 deg about Z for the -Y wall.  Heights are
above the floor unless stated."""
import math

from lib import bl
from lib.parts import localize


def long_seat(coll, M, length, depth=0.52, seat_w=0.455, pole_top=2.33, pole_at=None):
    """Longitudinal bench: heater base with grille, one cushion and tilted
    backrest per seat, seat-end stanchions.  pole_at(k, nseat) -> bool picks
    the seat joints that get a stanchion (default every third)."""
    L2 = length / 2
    p = [bl.box_minmax("seat_base", coll, (-L2, -(depth - 0.08), 0.0), (L2, 0.0, 0.31), M["seat_base"], bevel=0.01)]
    k = 0
    while True:
        x = -L2 + 0.04 + k * 0.06
        if x > L2 - 0.04:
            break
        p.append(bl.box("heater_slot", coll, (0.03, 0.004, 0.12), (x, -(depth - 0.078), 0.16), M["black_plastic"]))
        k += 1
    nseat = max(1, int((length + 0.01) / seat_w))
    pad = (length - nseat * seat_w) / 2
    for k in range(nseat):
        cx0 = -L2 + pad + k * seat_w + 0.006
        cx1 = cx0 + seat_w - 0.012
        p.append(bl.box_minmax("cushion", coll, (cx0, -depth, 0.30), (cx1, 0.0, 0.43), M["moquette"], bevel=0.035,
                               seg=3))
        p.append(bl.box("backrest", coll, (seat_w - 0.012, 0.10, 0.46), ((cx0 + cx1) / 2, -0.07, 0.69), M["moquette"],
                        bevel=0.035, seg=3, rot=(math.radians(-8), 0, 0)))
    pole_at = pole_at or (lambda k, n: k % 3 == 0 or (n == 7 and k in (2, 5)))
    for k in range(1, nseat):
        if pole_at(k, nseat):
            p.append(bl.cyl("stanchion", coll, 0.016, pole_top - 0.43, (-L2 + pad + k * seat_w, -(depth - 0.05),
                                                                        (0.43 + pole_top) / 2), "Z", 16, M["stainless"]))
    return p


def side_partition(coll, M, facing=1, pole_top=2.33, w=0.58, h=1.75):
    """Seat-end side screen (袖仕切り) with a grab pole on the `facing` side
    (+1: +X).  Origin: floor at the wall, screen mid-plane."""
    pts = [(-w, 0.05), (0.0, 0.05), (0.0, h), (-w + 0.25, h), (-w, h - 0.30)]
    return [bl.prism("SidePartition", coll, pts, "YZ", -0.015, 0.015, M["partition"], bevel=0.008),
            bl.cyl("partition_pole", coll, 0.017, pole_top - 0.02, (facing * 0.04, -w + 0.02, (0.02 + pole_top) / 2), "Z",
                   16, M["stainless"])]


def strap_rail(coll, M, length, pitch=0.29):
    """Strap-hanger rail with belts and triangular handles.  Origin: rail
    centre."""
    p = [bl.cyl("strap_rail", coll, 0.016, length, (0, 0, 0), "X", 14, M["stainless"])]
    for k in range(int(length / pitch)):
        x = -length / 2 + 0.15 + k * pitch
        p.append(bl.box("strap_belt", coll, (0.025, 0.006, 0.20), (x, 0, -0.12), M["strap_belt"]))
        p.append(bl.ring_prism("strap_handle", coll, [(x - 0.065, -0.32), (x + 0.065, -0.32), (x, -0.22)],
                               [(x - 0.045, -0.305), (x + 0.045, -0.305), (x, -0.237)], "XZ", -0.012, 0.012,
                               M["strap_handle"]))
    return p


def door_step_well(coll, M, width, well=0.35, depth=0.175):
    """Step well inside a side door with the yellow edge line and the door
    rail.  Origin: floor level at the wall, door centre."""
    w2 = width / 2
    return [bl.box_minmax("step_well", coll, (-w2, -well, -depth), (w2, 0.0, 0.002), M["step"]),
            bl.box_minmax("step_edge", coll, (-w2, -well - 0.04, -0.001), (w2, -well, 0.003), M["yellow"]),
            bl.box_minmax("door_rail", coll, (-w2 - 0.2, -0.02, 0.0), (w2 + 0.2, 0.0, 0.012), M["alu"])]


def luggage_rack(coll, M, length, depth=0.30, bracket_pitch=1.4):
    """Wall rack over the seats.  Origin: rack top at the wall, centre."""
    L2 = length / 2
    p = [bl.box_minmax("rack", coll, (-L2 + 0.1, -depth, 0.0), (L2 - 0.1, 0.0, 0.015), M["rack"])]
    for i in range(int(length / bracket_pitch) + 1):
        p.append(bl.box("rack_bracket", coll, (0.02, depth + 0.02, 0.08), (-L2 + 0.2 + i * bracket_pitch, -depth / 2,
                                                                           -0.02), M["stainless"]))
    p.append(bl.cyl("rack_bar", coll, 0.014, length - 0.2, (0, -depth, 0.02), "X", 12, M["stainless"]))
    return p


def wheelchair_rail(coll, M, length, rail_z=0.775, pad_z=0.375):
    """Horizontal handrail and back pad of a wheelchair space."""
    return [bl.cyl("wc_rail", coll, 0.017, length - 0.1, (0, -0.06, rail_z), "X", 14, M["stainless"]),
            bl.box("wc_pad", coll, (length - 0.25, 0.05, 0.35), (0, -0.03, pad_z), M["moquette"], bevel=0.02)]


def grab_pole(coll, M, h=1.2, r=0.016):
    """Vertical grab pole.  Origin: bottom end."""
    return [bl.cyl("grab_pole", coll, r, h, (0, 0, h / 2), "Z", 14, M["stainless"])]


def ceiling_diffuser(coll, M, w=0.30, d=0.50, n_slats=5):
    """Air-conditioning outlet.  Origin: ceiling surface, centre."""
    p = [bl.box("diffuser", coll, (w, d, 0.012), (0, 0, -0.006), M["black_plastic"])]
    for s in range(n_slats):
        p.append(bl.box("diffuser_slat", coll, (w - 0.02, 0.02, 0.006), (0, -0.2 + s * 0.1, -0.013), M["ceiling"]))
    return p


def light_unit(coll, M, length=1.72, w=0.18):
    """Ceiling light: diffuser cover with the lit tube.  Origin: top centre."""
    L2 = length / 2
    return [bl.box_minmax("light_cover", coll, (-L2, -w / 2, -0.03), (L2, w / 2, 0.0), M["light_cover"], bevel=0.012),
            bl.box_minmax("light_tube", coll, (-L2 + 0.05, -0.05, -0.034), (L2 - 0.05, 0.05, -0.03), M["interior_light"])]


def hanging_advert(coll, M, role="advert", w=0.52, h=0.36):
    """Hanging advertisement board (中吊り) on its rod.  Origin: rod centre."""
    return [bl.box("advert", coll, (w, 0.006, h), (0, 0, -0.19), M[role], bevel=0.003),
            bl.cyl("advert_rod", coll, 0.006, w + 0.04, (0, 0, 0), "X", 8, M["stainless"])]


# --- driver's cab ---------------------------------------------------------
_ZF = 1.175   # design floor height used while transcribing


def driver_desk(coll, M, y0=0.10, y1=1.40, gauges=((0.62, 0.06), (0.80, 0.06), (1.0, 0.05), (1.15, 0.045)),
                mc_y=0.50, bv_y=1.18):
    """Sloped driver's desk with instrument panel, gauges, master controller
    and brake valve.  Origin: floor at the cab front wall, y = car centre
    line; the desk spans y0..y1."""
    xe = 0.0
    desk = [(xe - 0.55, _ZF), (xe, _ZF), (xe, 2.08), (xe - 0.18, 2.10), (xe - 0.55, 1.92)]
    yc = (y0 + y1) / 2
    p = [bl.prism("CabDesk", coll, desk, "XZ", y0, y1, M["cab_desk"], bevel=0.01),
         bl.box("InstrumentPanel", coll, (0.30, 0.70, 0.01), (xe - 0.12, yc + 0.10, 2.09), M["instrument"],
                rot=(0, math.radians(-8), 0))]
    for y, r in gauges:
        p.append(bl.cyl("gauge", coll, r, 0.02, (xe - 0.10, y, 2.10), "Z", 24, M["gauge"]))
    p += [bl.box("MasterController", coll, (0.20, 0.14, 0.12), (xe - 0.38, mc_y, 2.0), M["black_plastic"], bevel=0.02),
          bl.cyl("MC_handle", coll, 0.015, 0.22, (xe - 0.42, mc_y, 2.14), "X", 10, M["chrome"]),
          bl.box("BrakeValve", coll, (0.18, 0.14, 0.12), (xe - 0.38, bv_y, 2.0), M["black_plastic"], bevel=0.02),
          bl.cyl("BV_handle", coll, 0.015, 0.20, (xe - 0.42, bv_y, 2.14), "X", 10, M["chrome"])]
    localize(p, (0, 0, _ZF))
    return p


def driver_seat(coll, M):
    """Driver's seat on a post.  Origin: floor under the seat centre, the
    occupant faces +X."""
    return [bl.box("DriverSeat", coll, (0.48, 0.48, 0.10), (0, 0, 0.545), M["cab_seat"], bevel=0.04),
            bl.box("DriverSeatBack", coll, (0.10, 0.48, 0.55), (-0.27, 0, 0.875), M["cab_seat"], bevel=0.04),
            bl.cyl("DriverSeatPost", coll, 0.04, 0.50, (0, 0, 0.245), "Z", 16, M["steel_dark"])]


def sun_visor(coll, M, w=0.70, h=0.22):
    return [bl.box("SunVisor", coll, (0.02, w, h), (0, 0, 0), M["sunvisor"], bevel=0.005)]


def fare_box(coll, M, w=0.45, d=0.34, h=1.05):
    """One-man-operation fare box.  Origin: floor, centre."""
    return [bl.box_minmax("FareBox", coll, (-w / 2, -d / 2, 0.0), (w / 2, d / 2, h), M["farebox"], bevel=0.02),
            bl.box_minmax("FareBoxTop", coll, (-w / 2 + 0.02, -d / 2 + 0.02, h), (w / 2 - 0.02, d / 2 - 0.02, h + 0.07),
                          M["black_plastic"], bevel=0.015)]


def fare_display(coll, M, w=0.65, h=0.33):
    """Fare / next-stop display facing -X.  Origin: centre of its back."""
    return [bl.box_minmax("FareDisplay", coll, (-0.06, -w / 2, -h / 2), (0.0, w / 2, h / 2), M["black_plastic"],
                          bevel=0.01),
            bl.box_minmax("FareDisplayScreen", coll, (-0.065, -w / 2 + 0.03, -h / 2 + 0.03),
                          (-0.06, w / 2 - 0.03, h / 2 - 0.03), M["fare_screen"])]


def ticket_machine(coll, M, w=0.24, d=0.20, h=0.40):
    """Wall-mounted numbered-ticket machine.  Origin: bottom at the wall."""
    return [bl.box_minmax("TicketMachine", coll, (-w / 2, -d, 0.0), (w / 2, 0.0, h), M["farebox"], bevel=0.015)]
