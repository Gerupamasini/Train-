"""Interior: floor, long seats, partitions, poles, straps, lights, cabs."""
import math

from lib import bl
from kiha101 import spec as S
from kiha101.body import side_windows_x

YW = S.W2 - S.WALL - 0.005      # inner wall
ZF = S.ZF


def seat_run(coll, M, side, x0, x1, name):
    """Longitudinal bench (per-seat cushions) along one wall from x0 to x1."""
    parts = []
    sgn = side
    depth = 0.52
    yw = YW
    yf = yw - depth
    # base / heater cover
    ya, yb = sorted((sgn * yw, sgn * (yf + 0.08)))
    parts.append(bl.box_minmax(name + "_base", coll, (x0, ya, ZF), (x1, yb, ZF + 0.31), M["seat_base"], bevel=0.01))
    # heater grille slots
    n = int((x1 - x0) / 0.06)
    for k in range(n):
        x = x0 + 0.04 + k * 0.06
        if x > x1 - 0.04:
            break
        parts.append(bl.box("heater_slot", coll, (0.03, 0.004, 0.12), (x, sgn * (yf + 0.078), ZF + 0.16), M["black_plastic"]))
    # cushions per seat
    w = 0.455
    nseat = max(1, int((x1 - x0 + 0.01) / w))
    pad = (x1 - x0 - nseat * w) / 2
    for k in range(nseat):
        cx0 = x0 + pad + k * w + 0.006
        cx1 = cx0 + w - 0.012
        parts.append(bl.box_minmax("cushion", coll, (cx0, min(sgn * yw, sgn * yf), ZF + 0.30),
                                   (cx1, max(sgn * yw, sgn * yf), ZF + 0.43), M["moquette"], bevel=0.035, seg=3))
        # backrest (tilted)
        bk = bl.box("backrest", coll, (w - 0.012, 0.10, 0.46), ((cx0 + cx1) / 2, sgn * (yw - 0.07), ZF + 0.69),
                    M["moquette"], bevel=0.035, seg=3, rot=(sgn * math.radians(-8), 0, 0))
        parts.append(bk)
    # stanchion poles at thirds
    for k in range(1, nseat):
        if k % 3 == 0 or (nseat == 7 and k in (2, 5)):
            px = x0 + pad + k * w
            parts.append(bl.cyl("stanchion", coll, 0.016, S.ZR - 0.06 - ZF - 0.43,
                                (px, sgn * (yf + 0.05), (ZF + 0.43 + S.ZR - 0.06) / 2), "Z", 16, M["stainless"]))
    return parts


def partition(coll, M, side, x, name, facing):
    """Seat-end side screen (袖仕切り) with grab pole."""
    parts = []
    sgn = side
    y0, y1 = YW - 0.58, YW
    pts = [(y0, ZF + 0.05), (y1, ZF + 0.05), (y1, ZF + 1.75), (y0 + 0.25, ZF + 1.75), (y0, ZF + 1.45)]
    pts = [(sgn * a, b) for a, b in pts]
    if sgn < 0:
        pts = pts[::-1]
    pan = bl.prism(name, coll, pts, "YZ", x - 0.015, x + 0.015, M["partition"], bevel=0.008)
    parts.append(pan)
    parts.append(bl.cyl("partition_pole", coll, 0.017, S.ZR - 0.06 - ZF - 0.02,
                        (x + facing * 0.04, sgn * (y0 + 0.02), (ZF + 0.02 + S.ZR - 0.06) / 2), "Z", 16, M["stainless"]))
    return parts


def straps(coll, M, x0, x1, y):
    parts = [bl.cyl("strap_rail", coll, 0.016, x1 - x0, ((x0 + x1) / 2, y, 3.02), "X", 14, M["stainless"])]
    n = int((x1 - x0) / 0.29)
    for k in range(n):
        x = x0 + 0.15 + k * 0.29
        parts.append(bl.box("strap_belt", coll, (0.025, 0.006, 0.20), (x, y, 2.90), M["strap_belt"]))
        tri = [(x - 0.065, 2.70), (x + 0.065, 2.70), (x, 2.80)]
        inner = [(x - 0.045, 2.715), (x + 0.045, 2.715), (x, 2.783)]
        parts.append(bl.ring_prism("strap_handle", coll, tri, inner, "XZ", y - 0.012, y + 0.012, M["strap_handle"]))
    return parts


def build(coll, M):
    parts = []
    # floor
    parts.append(bl.box_minmax("Floor", coll, (-S.XE + S.END_WALL, -YW, ZF - 0.05), (S.XE - S.END_WALL, YW, ZF),
                               M["floor"]))
    # yellow step edges + door wells (passenger doors)
    for nm in ("door_b", "door_a"):
        x0, x1, *_ = S.SIDE_OPEN[nm]
        for side, (a, b) in ((1, (x0, x1)), (-1, (-x1, -x0))):
            parts.append(bl.box_minmax("step_well", coll, (a, min(side * (YW - 0.35), side * YW), 1.0),
                                       (b, max(side * (YW - 0.35), side * YW), ZF + 0.002), M["step"]))
            parts.append(bl.box_minmax("step_edge", coll, (a, side * (YW - 0.37) - 0.02, ZF - 0.001),
                                       (b, side * (YW - 0.37) + 0.02, ZF + 0.003), M["yellow"]))
            parts.append(bl.box_minmax("door_rail", coll, (a - 0.2, min(side * (YW - 0.02), side * YW), ZF),
                                       (b + 0.2, max(side * (YW - 0.02), side * YW), ZF + 0.012), M["alu"]))
    # seat line on the floor (seated / standing boundary)
    # long seats: +Y side from door_a to just before the wheelchair space near door_b
    da = S.SIDE_OPEN["door_a"]
    db = S.SIDE_OPEN["door_b"]
    runs = [(+1, da[1] + 0.06, db[0] - 1.25), (-1, -(db[0] - 1.25), -(da[1] + 0.06))]
    for side, x0, x1 in runs:
        parts += seat_run(coll, M, side, x0, x1, "LongSeat")
        parts += partition(coll, M, side, x0 - 0.03, "SidePartition", 1)
        parts += partition(coll, M, side, x1 + 0.03, "SidePartition", -1)
        parts.append(bl.box_minmax("seat_line", coll, (x0, side * (YW - 0.80) - 0.015, ZF + 0.0005),
                                   (x1, side * (YW - 0.80) + 0.015, ZF + 0.0025), M["black_plastic"]))
        # luggage rack above seats
        parts.append(bl.box_minmax("rack", coll, (x0 + 0.1, min(side * (YW - 0.30), side * YW), 2.95),
                                   (x1 - 0.1, max(side * (YW - 0.30), side * YW), 2.965), M["rack"]))
        for xb in [x0 + 0.2 + i * 1.4 for i in range(int((x1 - x0) / 1.4) + 1)]:
            parts.append(bl.box("rack_bracket", coll, (0.02, 0.32, 0.08), (xb, side * (YW - 0.15), 2.93), M["stainless"]))
        parts.append(bl.cyl("rack_bar", coll, 0.014, x1 - x0 - 0.2, ((x0 + x1) / 2, side * (YW - 0.30), 2.97), "X", 12,
                            M["stainless"]))
    # wheelchair space: fold-up seat + horizontal handrail (+Y near door_b, point sym on -Y)
    for side in (1, -1):
        wx0, wx1 = db[0] - 1.15, db[0] - 0.1
        if side < 0:
            wx0, wx1 = -wx1, -wx0
        parts.append(bl.cyl("wc_rail", coll, 0.017, wx1 - wx0 - 0.1, ((wx0 + wx1) / 2, side * (YW - 0.06), 1.95), "X", 14,
                            M["stainless"]))
        parts.append(bl.box("wc_pad", coll, (wx1 - wx0 - 0.25, 0.05, 0.35), ((wx0 + wx1) / 2, side * (YW - 0.03), 1.55),
                            M["moquette"], bevel=0.02))
    # standing space grab poles near doors
    for nm in ("door_b", "door_a"):
        x0, x1, *_ = S.SIDE_OPEN[nm]
        for side, xx in ((1, (x0, x1)), (-1, (-x1, -x0))):
            for x in xx:
                parts.append(bl.cyl("door_pole", coll, 0.016, 1.2, (x + (0.08 if x == xx[1] else -0.08), side * (YW - 0.05),
                                                                     1.95), "Z", 14, M["stainless"]))
    # straps along both sides of the aisle
    for y in (-0.62, 0.62):
        parts += straps(coll, M, -6.3, 6.3, y)
    # ceiling: centre panel, light strips, AC diffusers
    zc = S.roof_z(0.0) - S.WALL - 0.12
    parts.append(bl.box_minmax("CeilingPanel", coll, (-S.XE + 0.3, -0.48, zc), (S.XE - 0.3, 0.48, zc + 0.02), M["ceiling"]))
    for k in range(20):
        x = -7.2 + k * 0.76
        parts.append(bl.box("diffuser", coll, (0.30, 0.50, 0.012), (x, 0.0, zc - 0.006), M["black_plastic"]))
        for s in range(5):
            parts.append(bl.box("diffuser_slat", coll, (0.28, 0.02, 0.006), (x, -0.2 + s * 0.1, zc - 0.013), M["ceiling"]))
    for y in (-0.62, 0.62):
        zl = S.roof_z(y) - S.WALL - 0.10
        for k in range(8):
            x0 = -7.4 + k * 1.86
            parts.append(bl.box_minmax("light_cover", coll, (x0, y - 0.09, zl - 0.03), (x0 + 1.72, y + 0.09, zl),
                                       M["light_cover"], bevel=0.012))
            parts.append(bl.box_minmax("light_tube", coll, (x0 + 0.05, y - 0.05, zl - 0.034), (x0 + 1.67, y + 0.05, zl - 0.03),
                                       M["interior_light"]))
    # hanging advert frames (中吊り)
    for k in range(6):
        x = -5.0 + k * 2.0
        parts.append(bl.box("advert", coll, (0.52, 0.006, 0.36), (x, 0.0, 2.95), M["advert"], bevel=0.003))
        parts.append(bl.cyl("advert_rod", coll, 0.006, 0.56, (x, 0.0, 3.14), "X", 8, M["stainless"]))
    # --- cabs (half-width, driver side): end B on +Y, end A on -Y (point sym)
    cab = []
    cx0 = S.SIDE_OPEN["crew_door"][0] - 0.05     # cab partition plane
    xe = S.XE - S.END_WALL
    # partition outline follows the inside of the roof (shoulder facet)
    top = [(y, S.roof_z(min(y + 0.06, S.W2)) - S.WALL - 0.03) for y in
           [YW - (YW - 0.02) * i / 12 for i in range(13)]]
    cab.append(bl.prism("CabPartition", coll, [(0.02, ZF), (YW, ZF)] + top, "YZ", cx0 - 0.02, cx0 + 0.02,
                        M["partition"]))
    cab.append(bl.box_minmax("CabPartitionSide", coll, (cx0, 0.0, ZF), (xe, 0.04, 2.0), M["partition"]))
    cab.append(bl.box_minmax("CabPartitionWindow", coll, (cx0 - 0.025, 0.15, 2.0), (cx0 + 0.025, 0.65, 2.75),
                             M["glass_side"]))
    # driver desk (sloped instrument panel)
    desk = [(xe - 0.55, ZF), (xe, ZF), (xe, 2.08), (xe - 0.18, 2.10), (xe - 0.55, 1.92)]
    cab.append(bl.prism("CabDesk", coll, desk, "XZ", 0.10, YW - 0.02, M["cab_desk"], bevel=0.01))
    cab.append(bl.box("InstrumentPanel", coll, (0.30, 0.70, 0.01), (xe - 0.12, 0.85, 2.09), M["instrument"],
                      rot=(0, math.radians(-8), 0)))
    for k, (y, r) in enumerate(((0.62, 0.06), (0.80, 0.06), (1.0, 0.05), (1.15, 0.045))):
        cab.append(bl.cyl("gauge", coll, r, 0.02, (xe - 0.10, y, 2.10), "Z", 24, M["gauge"]))
    cab.append(bl.box("MasterController", coll, (0.20, 0.14, 0.12), (xe - 0.38, 0.50, 2.0), M["black_plastic"], bevel=0.02))
    cab.append(bl.cyl("MC_handle", coll, 0.015, 0.22, (xe - 0.42, 0.50, 2.14), "X", 10, M["chrome"]))
    cab.append(bl.box("BrakeValve", coll, (0.18, 0.14, 0.12), (xe - 0.38, 1.18, 2.0), M["black_plastic"], bevel=0.02))
    cab.append(bl.cyl("BV_handle", coll, 0.015, 0.20, (xe - 0.42, 1.18, 2.14), "X", 10, M["chrome"]))
    # driver seat
    cab.append(bl.box("DriverSeat", coll, (0.48, 0.48, 0.10), (xe - 0.95, 0.85, 1.72), M["cab_seat"], bevel=0.04))
    cab.append(bl.box("DriverSeatBack", coll, (0.10, 0.48, 0.55), (xe - 1.22, 0.85, 2.05), M["cab_seat"], bevel=0.04))
    cab.append(bl.cyl("DriverSeatPost", coll, 0.04, 0.50, (xe - 0.95, 0.85, 1.42), "Z", 16, M["steel_dark"]))
    # sun visor + cab ceiling panel
    cab.append(bl.box("SunVisor", coll, (0.02, 0.70, 0.22), (xe - 0.04, 0.95, 3.12), M["sunvisor"], bevel=0.005))
    # fare box & ticket machine (one-man operation), fare display above the cab
    cab.append(bl.box_minmax("FareBox", coll, (cx0 - 0.50, 0.08, ZF), (cx0 - 0.05, 0.42, ZF + 1.05), M["farebox"],
                             bevel=0.02))
    cab.append(bl.box_minmax("FareBoxTop", coll, (cx0 - 0.48, 0.10, ZF + 1.05), (cx0 - 0.07, 0.40, ZF + 1.12),
                             M["black_plastic"], bevel=0.015))
    cab.append(bl.box_minmax("FareDisplay", coll, (cx0 - 0.06, -0.70, 2.72), (cx0 + 0.0, -0.05, 3.05), M["black_plastic"],
                             bevel=0.01))
    cab.append(bl.box_minmax("FareDisplayScreen", coll, (cx0 - 0.065, -0.67, 2.75), (cx0 - 0.06, -0.08, 3.02),
                             M["fare_screen"]))
    for nm in ("door_b",):
        x0, x1, *_ = S.SIDE_OPEN[nm]
        cab.append(bl.box_minmax("TicketMachine", coll, (x0 - 0.30, YW - 0.20, 1.75), (x0 - 0.06, YW, 2.15),
                                 M["farebox"], bevel=0.015))
    parts += cab
    parts += [bl.point_symmetric(o) for o in cab]
    return parts
