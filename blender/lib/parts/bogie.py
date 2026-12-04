"""Bolsterless air-spring bogie parts (DT59 / TR243 style) and wheelsets.

Bogie frame: origin at the bogie centre on top of rail, +X towards the car
end the bogie is nearest to, +Z up.  Sub-parts (air springs, axle boxes,
brake units, drives) have their own origins, given in each docstring, and
are placed in that frame."""
import math

from lib import bl

# wheel profile (radius, lateral position) for the +Y wheel of 1067 mm gauge,
# closed loop; 860 mm new tread diameter
WHEEL_PROFILE = [
    (0.0, 0.482), (0.118, 0.482), (0.135, 0.528), (0.355, 0.535), (0.372, 0.495),
    (0.446, 0.495), (0.456, 0.501), (0.459, 0.509), (0.454, 0.519), (0.442, 0.526),
    (0.432, 0.533), (0.430, 0.560), (0.4275, 0.620), (0.420, 0.626), (0.372, 0.626),
    (0.358, 0.578), (0.138, 0.572), (0.118, 0.618), (0.0, 0.618),
]
SIDEFRAME_PTS = [(-1.42, 0.665), (-1.42, 0.80), (-0.86, 0.80), (-0.60, 0.705), (0.60, 0.705), (0.86, 0.80),
                 (1.42, 0.80), (1.42, 0.665), (1.18, 0.665), (1.12, 0.63), (0.86, 0.63), (0.62, 0.49),
                 (-0.62, 0.49), (-0.86, 0.63), (-1.12, 0.63), (-1.18, 0.665)]


def wheelset(coll, M, profile=WHEEL_PROFILE, axle_len=1.30, journal_y=0.78):
    """Two wheels, axle and journals.  Origin: axle centre (spin about Y)."""
    w = bl.revolve("wheelR", coll, profile, (0, 0, 0), "Y", 64, M["wheel"])
    return [w, bl.mirror_y(w, "wheelL"),
            bl.cyl("axle", coll, 0.085, axle_len, (0, 0, 0), "Y", 32, M["axle"]),
            bl.cyl("journal", coll, 0.07, 0.24, (0, journal_y, 0), "Y", 24, M["axle"]),
            bl.cyl("journal", coll, 0.07, 0.24, (0, -journal_y, 0), "Y", 24, M["axle"])]


def frame(coll, M, yf=0.80, sideframe=SIDEFRAME_PTS):
    """Welded H frame: two box side frames with lowered centres, tubular
    transoms, centre pin, traction link, lateral damper, levelling rods."""
    B, S = M["bogie"], M["steel_dark"]
    p = []
    for sgn in (-1, 1):
        sf = bl.prism("sideframe", coll, sideframe, "XZ", sgn * yf - 0.085, sgn * yf + 0.085, B)
        bl.bevel_mod(sf, 0.018, 2, 30)
        p.append(sf)
        for x in (-0.95, -0.35, 0.35, 0.95):
            p.append(bl.box("rib", coll, (0.025, 0.02, 0.10), (x, sgn * (yf + 0.092), 0.70), B))
        p.append(bl.curve_mesh("level_rod", coll, [(0.45, sgn * (yf + 0.15), 0.74), (0.45, sgn * (yf + 0.15), 0.94)],
                               0.008, S))
    for tx in (-0.24, 0.24):
        p.append(bl.cyl("transom", coll, 0.075, 2 * yf + 0.05, (tx, 0, 0.60), "Y", 28, B))
    p += [bl.box("transom_plate", coll, (0.56, 1.2, 0.03), (0, 0, 0.66), B, bevel=0.008),
          bl.box("centre_pin", coll, (0.22, 0.28, 0.32), (0, 0, 0.80), B, bevel=0.02),
          bl.cyl("traction_link", coll, 0.035, 0.9, (0, -0.30, 0.66), "X", 14, S),
          bl.curve_mesh("lateral_damper", coll, [(0.12, 0.35, 0.62), (0.12, -0.05, 0.86)], 0.035, S, res=8)]
    return p


def air_spring(coll, M):
    """Air-spring bellows with upper plate and seat.  Origin: seat bottom
    centre (0.705 m above rail on the frame)."""
    prof = [(0.0, 0.0), (0.22, 0.0), (0.25, 0.025), (0.285, 0.075), (0.29, 0.105), (0.275, 0.145), (0.24, 0.18),
            (0.0, 0.18)]
    return [bl.revolve("airspring", coll, prof, (0, 0, 0), "Z", 40, M["rubber"]),
            bl.cyl("airspring_plate", coll, 0.30, 0.035, (0, 0, 0.20), "Z", 40, M["bogie"], bevel=0.006),
            bl.cyl("airspring_seat", coll, 0.24, 0.03, (0, 0, 0.01), "Z", 40, M["bogie"])]


def axle_box(coll, M, side=1, outboard=1):
    """Axle box with cover and bolts on the `side` face (+1: +Y), wing with
    two coil springs, and the vertical oil damper on the `outboard` side
    (+1: +X).  Origin: axle centre."""
    B, S = M["bogie"], M["steel_dark"]
    p = [bl.cyl("axlebox", coll, 0.13, 0.20, (0, 0, 0), "Y", 32, B, bevel=0.012),
         bl.cyl("axlebox_cover", coll, 0.115, 0.04, (0, side * 0.115, 0), "Y", 32, B, bevel=0.008)]
    for b in range(6):
        a = 2 * math.pi * b / 6
        p.append(bl.cyl("cover_bolt", coll, 0.012, 0.02, (0.085 * math.cos(a), side * 0.14, 0.085 * math.sin(a)), "Y", 8,
                        S))
    p.append(bl.box("axlebox_wing", coll, (0.56, 0.17, 0.04), (0, 0, 0.03), B, bevel=0.01))
    for wx in (-0.23, 0.23):
        p.append(bl.curve_mesh("wingspring", coll, bl.helix_pts((wx, 0, 0.13), 0.062, 0.15, 4.5, 20), 0.014,
                               M["spring"], res=6))
        p.append(bl.cyl("springcap", coll, 0.075, 0.015, (wx, 0, 0.21), "Z", 20, B))
    p.append(bl.cyl("axle_damper", coll, 0.03, 0.17, (outboard * 0.33, side * 0.02, 0.14), "Z", 14, S))
    return p


def brake_unit(coll, M):
    """Tread brake unit acting on a wheel towards +X.  Origin: brake-shoe
    centre (axle height)."""
    S = M["steel_dark"]
    return [bl.box("brake_shoe", coll, (0.045, 0.11, 0.30), (0, 0, 0), M["brake_shoe"], bevel=0.008),
            bl.box("brake_unit", coll, (0.18, 0.16, 0.22), (-0.138, 0, 0.07), S, bevel=0.02),
            bl.cyl("brake_cyl", coll, 0.06, 0.12, (-0.178, 0, 0.17), "X", 16, S)]


def final_drive(coll, M, inboard=-1):
    """Axle-hung final drive (gearbox) with the input bell and torque arm
    towards `inboard` (-1: -X).  Origin: gearbox centre."""
    return [bl.box("final_drive", coll, (0.52, 0.30, 0.46), (0, 0, 0), M["gearbox"], bevel=0.05),
            bl.cyl("final_drive_bell", coll, 0.15, 0.12, (inboard * 0.2, 0, 0), "X", 24, M["gearbox"], bevel=0.02),
            bl.box("torque_arm", coll, (0.45, 0.06, 0.06), (inboard * 0.37, 0, 0.21), M["steel_dark"])]


def cardan_shaft(coll, M, length=1.25, joints=0.6):
    """Shaft between the two final drives.  Origin: shaft centre."""
    S = M["steel_dark"]
    return [bl.cyl("cardan", coll, 0.045, length, (0, 0, 0), "X", 18, S),
            bl.cyl("ujoint", coll, 0.07, 0.07, (-joints, 0, 0), "X", 18, S),
            bl.cyl("ujoint", coll, 0.07, 0.07, (joints, 0, 0), "X", 18, S)]


def life_guards(coll, M, ats=True):
    """Life guards (排障器) on both rails and the ATS pickup beam.  Origin:
    on the bogie centre line at the guard plane (+X = towards the car end)."""
    S = M["steel_dark"]
    p = []
    for sgn in (-1, 1):
        p += [bl.box("life_guard", coll, (0.02, 0.16, 0.30), (0, sgn * 0.56, 0.30), S, bevel=0.004),
              bl.box("life_guard_arm", coll, (0.12, 0.05, 0.05), (-0.06, sgn * 0.62, 0.63), S),
              bl.box("life_guard_post", coll, (0.03, 0.05, 0.25), (0, sgn * 0.62, 0.52), S)]
    if ats:
        p += [bl.box("ATS_pickup", coll, (0.20, 0.16, 0.10), (-0.1, -0.30, 0.18), M["black_plastic"], bevel=0.01),
              bl.box("ATS_bracket", coll, (0.04, 0.04, 0.42), (-0.1, -0.30, 0.42), S)]
    p.append(bl.box("ATS_beam", coll, (0.06, 1.6, 0.06), (-0.12, 0.0, 0.63), S))
    return p


def brake_hoses(coll, M):
    """Brake hoses from the body to the bogie on both sides."""
    return [bl.curve_mesh("brake_hose", coll, [(0.3, sgn * 0.5, 0.95), (0.35, sgn * 0.55, 0.80), (0.55, sgn * 0.6, 0.70)],
                          0.015, M["rubber"], bezier=True) for sgn in (-1, 1)]
