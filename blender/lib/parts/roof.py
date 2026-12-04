"""Roof equipment.  Local frame: origin on the roof surface under the part
(the highest roof point under its footprint), +X along the car, +Z up.
`drop` = how far the roof falls away under the footprint (camber), `embed` =
extra depth below that so the part always meets a curved roof."""
import math

from lib import bl


def roof_box(coll, M, length, width, height, drop=0.0, embed=0.05, bevel=0.02, mat="roof_equip", name="RoofBox"):
    """Plain equipment cover box."""
    return [bl.box_minmax(name, coll, (-length / 2, -width / 2, -drop - embed), (length / 2, width / 2, height),
                          M[mat], bevel=bevel)]


def ac_unit(coll, M, length=2.0, width=1.76, height=0.26, drop=0.0, n_louvres=14, embed=0.05):
    """Roof-mounted packaged air conditioner (AU26-like): body, raised lid with
    two service hatches and slots, angled side louvres."""
    L2, W2 = length / 2, width / 2
    p = roof_box(coll, M, length, width, height, drop, embed, bevel=0.04, name="AC_Body")
    zt = height
    p.append(bl.box_minmax("AC_Lid", coll, (-L2 + 0.18, -W2 + 0.26, zt - 0.02), (L2 - 0.18, W2 - 0.26, zt + 0.07),
                           M["roof_equip"], bevel=0.025))
    for cx in (-L2 + 0.6, L2 - 0.6):
        p.append(bl.box("AC_Hatch", coll, (0.55, 0.9, 0.012), (cx, 0.0, zt + 0.075), M["roof_equip"], bevel=0.005))
        for k in range(6):
            p.append(bl.box("AC_Slot", coll, (0.30, 0.025, 0.006), (cx, -0.3 + k * 0.12, zt + 0.083),
                            M["black_plastic"]))
    pitch = (length - 0.30) / max(1, n_louvres - 1)
    for sgn in (-1, 1):
        for k in range(n_louvres):
            p.append(bl.box("AC_Louvre", coll, (0.07, 0.012, 0.16), (-L2 + 0.15 + k * pitch, sgn * (W2 + 0.005), zt - 0.13),
                            M["roof_equip_dark"], rot=(0, 0, math.radians(20))))
    return p


def fan_box(coll, M, length=3.8, width=1.24, height=0.20, drop=0.0, side_drop=0.0, fan_r=0.36, n_louvres=26,
            embed=0.05):
    """Radiator / condenser cover with two top fans (grille bars, hub) and
    angled louvres down both sides."""
    L2, W2 = length / 2, width / 2
    p = roof_box(coll, M, length, width, height, drop, embed, bevel=0.035, name="FanBox_Body")
    zt = height
    for fx in (-L2 + 0.95, L2 - 0.95):
        p.append(bl.cyl("FanRing", coll, fan_r, 0.04, (fx, 0.0, zt + 0.01), "Z", 40, M["roof_equip"], bevel=0.008))
        p.append(bl.cyl("FanWell", coll, fan_r - 0.04, 0.03, (fx, 0.0, zt + 0.02), "Z", 40, M["black_plastic"]))
        for k in range(7):
            p.append(bl.box("FanBar", coll, (2 * fan_r - 0.06, 0.012, 0.012), (fx, -0.27 + k * 0.09, zt + 0.035),
                            M["steel_dark"]))
        p.append(bl.cyl("FanHub", coll, 0.07, 0.03, (fx, 0.0, zt + 0.03), "Z", 16, M["steel_dark"]))
    pitch = (length - 0.24) / max(1, n_louvres - 1)
    for sgn in (-1, 1):
        for k in range(n_louvres):
            p.append(bl.box("FanBox_Louvre", coll, (0.08, 0.012, 0.11), (-L2 + 0.12 + k * pitch, sgn * (W2 + 0.005),
                                                                          -side_drop + 0.09),
                            M["roof_equip_dark"], rot=(0, 0, math.radians(15))))
    return p


def exhaust_stack(coll, M, pipe_r=0.075, pipe_h=0.36):
    """Engine exhaust stack on a small base, sooty bore."""
    return [bl.box("ExhaustBase", coll, (0.34, 0.30, 0.12), (0, 0, 0.03), M["roof_equip"], bevel=0.02),
            bl.cyl("ExhaustPipe", coll, pipe_r, pipe_h, (0, 0, 0.06 + pipe_h / 2), "Z", 24, M["exhaust"]),
            bl.cyl("ExhaustLip", coll, pipe_r + 0.01, 0.02, (0, 0, 0.06 + pipe_h), "Z", 24, M["exhaust"]),
            bl.cyl("ExhaustBore", coll, pipe_r - 0.015, 0.02, (0, 0, 0.065 + pipe_h), "Z", 24, M["soot"])]


def radio_antenna(coll, M, height=0.24, r=0.055, cable=((-0.1, 0, 0.02), (-0.4, -0.05, 0.01), (-0.8, -0.05, 0.01))):
    """Train-radio antenna (radome on a base plate) with its feed cable."""
    p = [bl.box("AntennaBase", coll, (0.22, 0.16, 0.05), (0, 0, 0.01), M["roof_equip"], bevel=0.01),
         bl.cyl("AntennaRadome", coll, r, height, (0, 0, 0.02 + height / 2), "Z", 20, M["antenna"], bevel=0.01),
         bl.cyl("AntennaCap", coll, r + 0.005, 0.03, (0, 0, 0.02 + height + 0.01), "Z", 20, M["antenna"], bevel=0.01)]
    if cable:
        p.append(bl.curve_mesh("AntennaCable", coll, list(cable), 0.012, M["black_plastic"], bezier=True))
    return p


def gps_antenna(coll, M, r=0.05, h=0.03):
    """Puck antenna (GPS / train information)."""
    return [bl.cyl("GPS_Antenna", coll, r, h, (0, 0, 0.01), "Z", 16, M["black_plastic"], bevel=0.01)]
