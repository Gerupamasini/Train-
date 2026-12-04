"""Bolsterless air-spring bogies (DT59 powered / TR243 trailer style)."""
import math

from mathutils import Matrix, Vector

from lib import bl
from kiha101 import spec as S

# wheel profile (radius, lateral position) for the +Y wheel, closed loop
WHEEL_PROFILE = [
    (0.0, 0.482), (0.118, 0.482), (0.135, 0.528), (0.355, 0.535), (0.372, 0.495),
    (0.446, 0.495), (0.456, 0.501), (0.459, 0.509), (0.454, 0.519), (0.442, 0.526),
    (0.432, 0.533), (0.430, 0.560), (0.4275, 0.620), (0.420, 0.626), (0.372, 0.626),
    (0.358, 0.578), (0.138, 0.572), (0.118, 0.618), (0.0, 0.618),
]


def wheelset(coll, M, x, name):
    """Returns the wheelset object (origin at axle centre) for rotation in-game."""
    parts = []
    w = bl.revolve(name + "_wheelR", coll, WHEEL_PROFILE, (0, 0, 0), "Y", 64, M["wheel"])
    parts.append(w)
    parts.append(bl.mirror_y(w, name + "_wheelL"))
    parts.append(bl.cyl("axle", coll, 0.085, 1.30, (0, 0, 0), "Y", 32, M["axle"]))
    for sgn in (-1, 1):
        parts.append(bl.cyl("journal", coll, 0.07, 0.24, (0, sgn * 0.78, 0), "Y", 24, M["axle"]))
        # balancing/inspection marks on wheel face (small boss)
    ws = bl.join(parts, name)
    bl.translate(ws, (x, 0, S.WHEEL_R))
    ws.location = (0, 0, 0)
    return ws


def bogie(coll, M, xc, powered, end_sign, name):
    """Build a bogie centred at car x = xc. end_sign = +1 if the car end is
    towards +x of this bogie (the bogie's outer side)."""
    frame_parts = []
    wb = S.WHEELBASE / 2
    yf = 0.80  # side frame / axle-box centre line
    # side frames (box section with lowered centre)
    sf_pts = [(-1.42, 0.665), (-1.42, 0.80), (-0.86, 0.80), (-0.60, 0.705), (0.60, 0.705), (0.86, 0.80),
              (1.42, 0.80), (1.42, 0.665), (1.18, 0.665), (1.12, 0.63), (0.86, 0.63), (0.62, 0.49),
              (-0.62, 0.49), (-0.86, 0.63), (-1.12, 0.63), (-1.18, 0.665)]
    for sgn in (-1, 1):
        sf = bl.prism("sideframe", coll, sf_pts, "XZ", sgn * yf - 0.085, sgn * yf + 0.085, M["bogie"])
        bl.bevel_mod(sf, 0.018, 2, 30)
        frame_parts.append(sf)
        # web stiffeners / lightening details on the outer face
        for x in (-0.95, -0.35, 0.35, 0.95):
            frame_parts.append(bl.box("rib", coll, (0.025, 0.02, 0.10), (x, sgn * (yf + 0.092), 0.70), M["bogie"]))
        # air spring (bellows + plates)
        prof = [(0.0, 0.705), (0.22, 0.705), (0.25, 0.73), (0.285, 0.78), (0.29, 0.81), (0.275, 0.85),
                (0.24, 0.885), (0.0, 0.885)]
        frame_parts.append(bl.revolve("airspring", coll, prof, (0, sgn * yf, 0), "Z", 40, M["rubber"]))
        frame_parts.append(bl.cyl("airspring_plate", coll, 0.30, 0.035, (0, sgn * yf, 0.905), "Z", 40, M["bogie"],
                                  bevel=0.006))
        frame_parts.append(bl.cyl("airspring_seat", coll, 0.24, 0.03, (0, sgn * yf, 0.715), "Z", 40, M["bogie"]))
        # axle boxes, wing springs, dampers
        for ax in (-wb, wb):
            frame_parts.append(bl.cyl("axlebox", coll, 0.13, 0.20, (ax, sgn * yf, S.WHEEL_R), "Y", 32, M["bogie"],
                                      bevel=0.012))
            frame_parts.append(bl.cyl("axlebox_cover", coll, 0.115, 0.04, (ax, sgn * (yf + 0.115), S.WHEEL_R), "Y", 32,
                                      M["bogie"], bevel=0.008))
            for b in range(6):
                a = 2 * math.pi * b / 6
                frame_parts.append(bl.cyl("cover_bolt", coll, 0.012, 0.02,
                                          (ax + 0.085 * math.cos(a), sgn * (yf + 0.14), S.WHEEL_R + 0.085 * math.sin(a)),
                                          "Y", 8, M["steel_dark"]))
            frame_parts.append(bl.box("axlebox_wing", coll, (0.56, 0.17, 0.04), (ax, sgn * yf, S.WHEEL_R + 0.03),
                                      M["bogie"], bevel=0.01))
            for wx in (ax - 0.23, ax + 0.23):
                frame_parts.append(bl.curve_mesh("wingspring", coll,
                                                 bl.helix_pts((wx, sgn * yf, 0.56), 0.062, 0.15, 4.5, 20),
                                                 0.014, M["spring"], res=6))
                frame_parts.append(bl.cyl("springcap", coll, 0.075, 0.015, (wx, sgn * yf, 0.64), "Z", 20, M["bogie"]))
            # vertical axle damper (oil damper) on one wing
            frame_parts.append(bl.cyl("axle_damper", coll, 0.03, 0.17, (ax + 0.33 * (1 if ax > 0 else -1), sgn * (yf + 0.02),
                                                                     0.57), "Z", 14, M["steel_dark"]))
            # tread brake unit (inboard of each wheel)
            bx = ax - 0.53 * (1 if ax > 0 else -1)
            frame_parts.append(bl.box("brake_unit", coll, (0.18, 0.16, 0.22), (bx - 0.06 * (1 if ax > 0 else -1),
                                                                                   sgn * 0.57, 0.50), M["steel_dark"],
                                      bevel=0.02))
            frame_parts.append(bl.box("brake_shoe", coll, (0.045, 0.11, 0.30), (ax - 0.452 * (1 if ax > 0 else -1),
                                                                                    sgn * 0.575, 0.43), M["brake_shoe"],
                                      bevel=0.008))
            frame_parts.append(bl.cyl("brake_cyl", coll, 0.06, 0.12, (bx - 0.1 * (1 if ax > 0 else -1), sgn * 0.57, 0.60),
                                      "X", 16, M["steel_dark"]))
    # transoms (cross beams)
    for tx in (-0.24, 0.24):
        frame_parts.append(bl.cyl("transom", coll, 0.075, 2 * yf + 0.05, (tx, 0, 0.60), "Y", 28, M["bogie"]))
    frame_parts.append(bl.box("transom_plate", coll, (0.56, 1.2, 0.03), (0, 0, 0.66), M["bogie"], bevel=0.008))
    # centre pin / traction link
    frame_parts.append(bl.box("centre_pin", coll, (0.22, 0.28, 0.32), (0, 0, 0.80), M["bogie"], bevel=0.02))
    frame_parts.append(bl.cyl("traction_link", coll, 0.035, 0.9, (0, -0.30, 0.66), "X", 14, M["steel_dark"]))
    # lateral damper
    frame_parts.append(bl.curve_mesh("lateral_damper", coll, [(0.12, 0.35, 0.62), (0.12, -0.05, 0.86)], 0.035,
                                     M["steel_dark"], res=8))
    # levelling valve rods
    for sgn in (-1, 1):
        frame_parts.append(bl.curve_mesh("level_rod", coll, [(0.45, sgn * (yf + 0.15), 0.74),
                                                             (0.45, sgn * (yf + 0.15), 0.94)], 0.008, M["steel_dark"]))
    if powered:
        # final drives on both axles + cardan shaft between them, input shaft
        for ax in (-wb, wb):
            frame_parts.append(bl.box("final_drive", coll, (0.52, 0.30, 0.46), (ax * 0.97, -0.22, S.WHEEL_R + 0.02),
                                      M["gearbox"], bevel=0.05))
            frame_parts.append(bl.cyl("final_drive_bell", coll, 0.15, 0.12, (ax * 0.97 - 0.2 * (1 if ax > 0 else -1),
                                                                             -0.22, S.WHEEL_R + 0.02), "X", 24,
                                      M["gearbox"], bevel=0.02))
            frame_parts.append(bl.box("torque_arm", coll, (0.45, 0.06, 0.06), (ax * 0.6, -0.22, 0.66), M["steel_dark"]))
        frame_parts.append(bl.cyl("cardan", coll, 0.045, 1.25, (0, -0.22, S.WHEEL_R + 0.02), "X", 18, M["steel_dark"]))
        for jx in (-0.6, 0.6):
            frame_parts.append(bl.cyl("ujoint", coll, 0.07, 0.07, (jx, -0.22, S.WHEEL_R + 0.02), "X", 18, M["steel_dark"]))
    # life guards / ATS pickup at the car-end side of the bogie
    ox = 1.50 * end_sign
    for sgn in (-1, 1):
        frame_parts.append(bl.box("life_guard", coll, (0.02, 0.16, 0.30), (ox, sgn * 0.56, 0.30), M["steel_dark"],
                                  bevel=0.004))
        frame_parts.append(bl.box("life_guard_arm", coll, (0.12, 0.05, 0.05), (ox - 0.06 * end_sign, sgn * 0.62, 0.63),
                                  M["steel_dark"]))
        frame_parts.append(bl.box("life_guard_post", coll, (0.03, 0.05, 0.25), (ox, sgn * 0.62, 0.52), M["steel_dark"]))
    frame_parts.append(bl.box("ATS_pickup", coll, (0.20, 0.16, 0.10), (ox - 0.1 * end_sign, -0.30, 0.18), M["black_plastic"],
                              bevel=0.01))
    frame_parts.append(bl.box("ATS_bracket", coll, (0.04, 0.04, 0.42), (ox - 0.1 * end_sign, -0.30, 0.42), M["steel_dark"]))
    frame_parts.append(bl.box("ATS_beam", coll, (0.06, 1.6, 0.06), (ox - 0.12 * end_sign, 0.0, 0.63), M["steel_dark"]))
    # brake hoses
    for sgn in (-1, 1):
        frame_parts.append(bl.curve_mesh("brake_hose", coll, [(0.3, sgn * 0.5, 0.95), (0.35, sgn * 0.55, 0.80),
                                                              (0.55, sgn * 0.6, 0.70)], 0.015, M["rubber"], bezier=True))
    frame = bl.join(frame_parts, name + "_frame")
    bl.translate(frame, (xc, 0, 0))
    wsets = [wheelset(coll, M, xc + ax, f"{name}_wheelset{i + 1}") for i, ax in enumerate((-wb, wb))]
    return frame, wsets
