"""Underfloor equipment: engine, transmission, tanks, radiator, boxes, piping."""
import math

from lib import bl
from kiha101 import spec as S

ZU = S.ZB  # underside of body


def equip_box(coll, M, name, x0, x1, y0, y1, z0, z1=ZU, mat=None, lid=True, hangers=True, handles=2, bevel=0.025):
    """Hung equipment box with lid, handles, latches and hanger brackets."""
    mat = mat or M["underbody"]
    parts = [bl.box_minmax(name, coll, (x0, y0, z0), (x1, y1, min(z1, ZU - 0.06)), mat, bevel=bevel)]
    zt = min(z1, ZU - 0.06)
    out = 1 if (y0 + y1) > 0 else -1          # which side faces outward
    yo = y1 if out > 0 else y0
    if lid:
        m = 0.05
        parts.append(bl.box_minmax(name + "_lid", coll, (x0 + m, yo - 0.004 if out > 0 else yo - 0.012, z0 + m),
                                   (x1 - m, yo + 0.012 if out > 0 else yo + 0.004, zt - m), mat, bevel=0.01))
        for k in range(handles):
            hx = x0 + (x1 - x0) * (k + 1) / (handles + 1)
            parts.append(bl.box(name + "_handle", coll, (0.10, 0.025, 0.025), (hx, yo + 0.03 * out, (z0 + zt) / 2),
                                M["steel_dark"], bevel=0.006))
            parts.append(bl.box(name + "_latch", coll, (0.04, 0.02, 0.05), (hx, yo + 0.02 * out, zt - m - 0.03),
                                M["steel_dark"], bevel=0.004))
        # hinge line at the bottom of the lid
        parts.append(bl.cyl(name + "_hinge", coll, 0.012, x1 - x0 - 0.16, ((x0 + x1) / 2, yo + 0.014 * out, z0 + m + 0.01),
                            "X", 10, M["steel_dark"]))
    if hangers:
        for hx in (x0 + 0.08, x1 - 0.08):
            for hy in (y0 + 0.05, y1 - 0.05):
                parts.append(bl.box(name + "_hanger", coll, (0.08, 0.012, ZU - zt + 0.02), (hx, hy, (zt + ZU) / 2),
                                    M["steel_dark"]))
    return parts


def build(coll, M):
    parts = []
    # --- underframe cross members (visible between equipment)
    for x in [i * 0.9 - 7.2 for i in range(17)]:
        if any(abs(x - bx) < 1.6 for bx in (-S.BOGIE_X, S.BOGIE_X)):
            continue
        parts.append(bl.box("cross_member", coll, (0.08, 2.55, 0.13), (x, 0, ZU - 0.065), M["underbody"]))
    # centre sills / side sill lips
    for y in (-0.42, 0.42):
        parts.append(bl.box("centre_sill", coll, (15.6, 0.10, 0.16), (0, y, ZU - 0.08), M["underbody"]))
    for y in (-1.36, 1.36):
        parts.append(bl.box("side_sill", coll, (16.0, 0.08, 0.09), (0, y, ZU - 0.045), M["underbody"]))
    # bolster beams over the bogies
    for bx in (-S.BOGIE_X, S.BOGIE_X):
        parts.append(bl.box("body_bolster", coll, (0.55, 2.6, 0.10), (bx, 0, ZU - 0.05), M["underbody"], bevel=0.01))
        for y in (-0.80, 0.80):
            parts.append(bl.cyl("airspring_upper", coll, 0.31, 0.02, (bx, y, 0.93), "Z", 32, M["underbody"]))

    # --- engine (DMF11HZ in-line 6, turbo) — centre, slightly to -Y
    ex0, ex1 = -0.55, 0.95
    parts.append(bl.box_minmax("engine_block", coll, (ex0, -0.42, 0.42), (ex1, 0.30, 0.86), M["engine"], bevel=0.04))
    parts.append(bl.box_minmax("engine_oilpan", coll, (ex0 + 0.12, -0.34, 0.30), (ex1 - 0.1, 0.20, 0.44), M["engine"],
                               bevel=0.03))
    for k in range(6):  # cylinder head covers
        cx = ex0 + 0.16 + k * 0.215
        parts.append(bl.box("head_cover", coll, (0.19, 0.46, 0.06), (cx, -0.08, 0.88), M["engine"], bevel=0.015))
    for k in range(12):  # block ribs
        parts.append(bl.box("block_rib", coll, (0.02, 0.012, 0.30), (ex0 + 0.08 + k * 0.12, 0.305, 0.62), M["engine"]))
    parts.append(bl.cyl("turbo", coll, 0.13, 0.18, (ex1 + 0.10, -0.30, 0.74), "Y", 24, M["engine"]))
    parts.append(bl.cyl("turbo_housing", coll, 0.10, 0.22, (ex1 + 0.12, -0.10, 0.74), "X", 24, M["exhaust"]))
    parts.append(bl.curve_mesh("exhaust_manifold", coll, [(ex0 + 0.1, -0.45, 0.75), (ex1 - 0.1, -0.45, 0.75),
                                                          (ex1 + 0.05, -0.38, 0.74)], 0.05, M["exhaust"], bezier=True))
    parts.append(bl.box_minmax("engine_mount_f", coll, (ex1 - 0.05, -0.55, 0.62), (ex1 + 0.05, 0.42, ZU), M["steel_dark"]))
    parts.append(bl.box_minmax("engine_mount_r", coll, (ex0 - 0.05, -0.55, 0.62), (ex0 + 0.05, 0.42, ZU), M["steel_dark"]))
    # silencer + exhaust pipe
    parts.append(bl.cyl("silencer", coll, 0.21, 1.05, (0.15, -0.82, 0.70), "X", 32, M["exhaust"], bevel=0.04))
    parts.append(bl.curve_mesh("exhaust_pipe", coll, [(ex1 + 0.12, -0.25, 0.74), (ex1 + 0.3, -0.55, 0.72),
                                                      (0.75, -0.82, 0.70)], 0.05, M["exhaust"], bezier=True))
    parts.append(bl.curve_mesh("exhaust_riser", coll, [(-0.40, -0.82, 0.70), (-0.6, -0.9, 0.80), (-0.7, -1.0, ZU)],
                               0.055, M["exhaust"], bezier=True))
    # --- transmission DW14B
    tx = -1.15
    parts.append(bl.cyl("converter_housing", coll, 0.32, 0.45, (tx + 0.3, -0.06, 0.64), "X", 36, M["engine"], bevel=0.03))
    parts.append(bl.box_minmax("gearbox", coll, (tx - 0.55, -0.32, 0.40), (tx + 0.05, 0.22, 0.86), M["engine"], bevel=0.04))
    parts.append(bl.cyl("output_flange", coll, 0.09, 0.08, (tx - 0.6, -0.06, 0.52), "X", 20, M["steel_dark"]))
    # propeller shaft to the powered bogie (A end, -X)
    sx0, sx1 = tx - 0.62, -S.BOGIE_X + 1.05
    parts.append(bl.cyl("propeller_shaft", coll, 0.05, abs(sx1 - sx0), ((sx0 + sx1) / 2, -0.14, 0.50), "X", 18,
                        M["steel_dark"]))
    for jx in (sx0 - 0.02, sx1 + 0.02):
        parts.append(bl.cyl("prop_ujoint", coll, 0.085, 0.09, (jx, -0.14, 0.50), "X", 18, M["steel_dark"]))
    parts.append(bl.box("prop_bearing", coll, (0.12, 0.22, 0.18), ((sx0 + sx1) / 2, -0.14, 0.58), M["steel_dark"], bevel=0.02))
    parts.append(bl.box("prop_guard", coll, (abs(sx1 - sx0) - 0.3, 0.30, 0.02), ((sx0 + sx1) / 2, -0.14, 0.40),
                        M["steel_dark"]))

    # --- +Y side equipment
    parts += equip_box(coll, M, "battery_box", 3.25, 4.35, 0.45, 1.25, 0.52, mat=M["underbody"])
    # fuel tank (rounded) with filler + gauge
    parts.append(bl.box_minmax("fuel_tank", coll, (1.45, 0.20, 0.42), (3.05, 1.28, ZU - 0.07), M["underbody"],
                               bevel=0.08, seg=4))
    for k, fx in enumerate((1.75, 2.75)):
        parts.append(bl.box("fuel_strap", coll, (0.06, 1.12, 0.01), (fx, 0.74, 0.415), M["steel_dark"]))
        parts.append(bl.box("fuel_strap_v", coll, (0.06, 0.012, 0.48), (fx, 1.29, 0.66), M["steel_dark"]))
    parts.append(bl.cyl("fuel_filler", coll, 0.06, 0.10, (2.25, 1.32, 0.78), "Y", 20, M["steel_dark"], bevel=0.01))
    parts.append(bl.cyl("fuel_cap", coll, 0.07, 0.03, (2.25, 1.385, 0.78), "Y", 20, M["yellow"], bevel=0.008))
    parts.append(bl.box("fuel_gauge", coll, (0.14, 0.03, 0.10), (2.6, 1.3, 0.62), M["black_plastic"], bevel=0.01))
    # AC compressor (engine driven) near the engine
    parts.append(bl.box_minmax("ac_compressor", coll, (0.95, 0.38, 0.50), (1.35, 0.85, 0.82), M["engine"], bevel=0.03))
    parts.append(bl.curve_mesh("ac_belt_guard", coll, [(0.95, 0.42, 0.66), (0.9, 0.35, 0.70)], 0.05, M["steel_dark"]))
    # main / brake air reservoirs
    for k, (y, z) in enumerate(((0.62, 0.70), (1.05, 0.70))):
        parts.append(bl.cyl(f"air_tank{k}", coll, 0.17, 1.25, (-0.55, y, z), "X", 32, M["underbody"], bevel=0.06, bevel_seg=4))
        for bx in (-1.05, -0.05):
            parts.append(bl.box("tank_band", coll, (0.05, 0.38, 0.38), (bx, y, z), M["steel_dark"]))
            parts.append(bl.box("tank_hanger", coll, (0.05, 0.03, ZU - z - 0.17), (bx, y, (z + 0.17 + ZU) / 2), M["steel_dark"]))
        parts.append(bl.cyl("drain_cock", coll, 0.02, 0.06, (-0.55, y, z - 0.19), "Z", 10, M["steel_dark"]))
    parts += equip_box(coll, M, "brake_control", -2.75, -1.75, 0.55, 1.25, 0.55)
    parts += equip_box(coll, M, "junction_box", -3.75, -3.05, 0.75, 1.25, 0.68, handles=1)
    parts += equip_box(coll, M, "ats_box", 4.55, 4.95, 0.85, 1.25, 0.70, handles=1)
    # --- -Y side equipment
    # radiator with side grille and fan shroud
    rx0, rx1 = 1.35, 2.75
    parts.append(bl.box_minmax("radiator_case", coll, (rx0, -1.25, 0.38), (rx1, -0.45, ZU - 0.05), M["underbody"], bevel=0.03))
    for k in range(24):
        x = rx0 + 0.07 + k * ((rx1 - rx0 - 0.14) / 23)
        parts.append(bl.box("radiator_fin", coll, (0.012, 0.05, 0.42), (x, -1.265, 0.65), M["steel_dark"]))
    parts.append(bl.box_minmax("radiator_core", coll, (rx0 + 0.06, -1.25, 0.43), (rx1 - 0.06, -1.24, ZU - 0.1),
                               M["black_plastic"]))
    parts.append(bl.cyl("radiator_fan", coll, 0.30, 0.10, ((rx0 + rx1) / 2, -0.40, 0.66), "Y", 36, M["steel_dark"]))
    parts += equip_box(coll, M, "siv_box", 3.15, 4.35, -1.25, -0.40, 0.50, handles=2)
    parts += equip_box(coll, M, "oil_cooler", -2.55, -1.55, -1.25, -0.55, 0.55)
    parts += equip_box(coll, M, "control_box", -3.95, -2.85, -1.25, -0.60, 0.60, handles=2)
    parts += equip_box(coll, M, "relay_box", 4.55, 4.95, -1.25, -0.85, 0.70, handles=1)
    # --- end equipment (under cabs): horn, sand/snow guards, battery isolation
    for e in (1, -1):
        parts.append(bl.box("horn_box", coll, (0.35, 0.30, 0.22), (e * 7.55, -e * 0.85, 0.80), M["underbody"], bevel=0.02))
        parts.append(bl.cyl("horn", coll, 0.06, 0.30, (e * 7.70, -e * 0.85, 0.72), "X", 18, M["steel_dark"], r2=0.09))
        parts.append(bl.box("end_box", coll, (0.6, 0.55, 0.30), (e * 7.45, e * 0.70, 0.78), M["underbody"], bevel=0.02))
    # --- piping & conduits running the length of the car
    for y, r, mat in ((0.28, 0.018, M["pipe"]), (0.33, 0.018, M["pipe"]), (-0.30, 0.03, M["conduit"]),
                      (0.95, 0.025, M["conduit"]), (-0.98, 0.022, M["pipe"])):
        parts.append(bl.cyl("pipe", coll, r, 14.6, (0, y, ZU - 0.05 - r), "X", 12, mat))
    for x in [i * 1.2 - 6.6 for i in range(12)]:
        parts.append(bl.box("pipe_clamp", coll, (0.03, 1.4, 0.03), (x, 0.0, ZU - 0.11), M["steel_dark"]))
    # brake/air hose loops to the bogies
    for e in (1, -1):
        parts.append(bl.curve_mesh("bogie_hose", coll, [(e * (S.BOGIE_X - 1.2), 0.33, ZU - 0.07),
                                                        (e * (S.BOGIE_X - 0.8), 0.45, 0.80),
                                                        (e * (S.BOGIE_X - 0.35), 0.55, 0.92)], 0.016, M["rubber"],
                                   bezier=True))
    return parts
