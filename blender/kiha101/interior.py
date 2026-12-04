"""KiHa 101 interior: floor, long seats, partitions, poles, straps, racks,
lights, adverts and the two half-width cabs, each fitting its own part
(builders in lib.parts.interior).  Built for the +Y wall / end B and
point-mirrored."""
from lib import bl, parts
from lib.parts import interior as I
from kiha101 import spec as S

YW = S.W2 - S.WALL - 0.005      # inner wall
ZF = S.ZF
at = parts.at


def _pair(car, name, pieces, m, kind=None):
    """Part at m (+Y wall / end B) and its point-symmetric copy."""
    return car.sides(name, pieces, "interior", m, kind=kind)


def build(car, adverts=()):
    M, C = car.M, car.coll("interior")
    pole_top = S.ZR - 0.06 - ZF
    da, db = S.SIDE_OPEN["door_a"], S.SIDE_OPEN["door_b"]

    # floor with the seat lines (seated / standing boundary)
    x0, x1 = da[1] + 0.06, db[0] - 1.25
    fl = [bl.box_minmax("Floor", C, (-S.XE + S.END_WALL, -YW, ZF - 0.05), (S.XE - S.END_WALL, YW, ZF), M["floor"])]
    for side in (1, -1):
        a, b = (x0, x1) if side > 0 else (-x1, -x0)
        fl.append(bl.box_minmax("seat_line", C, (a, side * (YW - 0.80) - 0.015, ZF + 0.0005),
                                (b, side * (YW - 0.80) + 0.015, ZF + 0.0025), M["black_plastic"]))
    car.part("Floor", fl, "interior", parts.localize(fl, (0, 0, ZF)))

    # door step wells (one mesh for all four doorways)
    well = None
    for nm, d in (("B", db), ("A", da)):
        m = at(((d[0] + d[1]) / 2, YW, ZF))
        if well is None:
            well = car.part(f"DoorStepWell_{nm}_L", I.door_step_well(C, M, d[1] - d[0]), "interior", m,
                            kind="DoorStepWell")
        else:
            car.copy(well, f"DoorStepWell_{nm}_L", m)
        car.copy(well, f"DoorStepWell_{nm}_R", parts.point_sym(m))

    # long seats, seat-end partitions, luggage racks (+Y wall, mirrored)
    xc, L = (x0 + x1) / 2, x1 - x0
    _pair(car, "LongSeat", I.long_seat(C, M, L, pole_top=pole_top), at((xc, YW, ZF)))
    _pair(car, "SidePartition_1", I.side_partition(C, M, 1, pole_top), at((x0 - 0.03, YW, ZF)), "SidePartition_Fwd")
    _pair(car, "SidePartition_2", I.side_partition(C, M, -1, pole_top), at((x1 + 0.03, YW, ZF)), "SidePartition_Back")
    _pair(car, "LuggageRack", I.luggage_rack(C, M, L), at((xc, YW, 2.95)))
    wx0, wx1 = db[0] - 1.15, db[0] - 0.1
    _pair(car, "WheelchairRail", I.wheelchair_rail(C, M, wx1 - wx0, 1.95 - ZF, 1.55 - ZF),
          at(((wx0 + wx1) / 2, YW, ZF)))

    # grab poles beside the doors
    pole = None
    for nm, (a, b, *_) in (("B", db), ("A", da)):
        for k, x in enumerate((a - 0.08, b + 0.08)):
            m = at((x, YW - 0.05, 1.35))
            if pole is None:
                pole = car.part(f"DoorPole_{nm}{k + 1}_L", I.grab_pole(C, M), "interior", m, kind="GrabPole")
            else:
                car.copy(pole, f"DoorPole_{nm}{k + 1}_L", m)
            car.copy(pole, f"DoorPole_{nm}{k + 1}_R", parts.point_sym(m))

    # straps along both sides of the aisle
    st = car.part("StrapRail_L", I.strap_rail(C, M, 12.6), "interior", at((0, 0.62, 3.02)), kind="StrapRail")
    car.copy(st, "StrapRail_R", at((0, -0.62, 3.02), 180))

    # ceiling: centre panel, air outlets, light units
    zc = S.roof_z(0.0) - S.WALL - 0.12
    cp = [bl.box_minmax("CeilingPanel", C, (-S.XE + 0.3, -0.48, zc), (S.XE - 0.3, 0.48, zc + 0.02), M["ceiling"])]
    car.part("CeilingPanel", cp, "interior", parts.localize(cp, (0, 0, zc + 0.02)))
    dif = None
    for k in range(20):
        m = at((-7.2 + k * 0.76, 0.0, zc))
        if dif is None:
            dif = car.part("Diffuser_01", I.ceiling_diffuser(C, M), "interior", m, kind="CeilingDiffuser")
        else:
            car.copy(dif, f"Diffuser_{k + 1:02d}", m)
    lu = None
    for y, lr in ((0.62, "L"), (-0.62, "R")):
        zl = S.roof_z(y) - S.WALL - 0.10
        for k in range(8):
            m = at((-7.4 + k * 1.86 + 0.86, y, zl))
            if lu is None:
                lu = car.part(f"Light_{k + 1}_{lr}", I.light_unit(C, M), "interior", m, kind="LightUnit")
            else:
                car.copy(lu, f"Light_{k + 1}_{lr}", m)

    # hanging adverts (中吊り), each with its own picture
    for k, mat in enumerate(adverts or [M["advert"]] * 6):
        car.part(f"HangingAdvert_{k + 1}", I.hanging_advert(C, dict(M, advert=mat)), "interior",
                 at((-5.0 + k * 2.0, 0.0, 3.14)), kind=f"HangingAdvert_{k + 1}")

    # --- cabs (half width, driver on the +Y side at end B; end A mirrored)
    cx0 = S.SIDE_OPEN["crew_door"][0] - 0.05     # cab partition plane
    xe = S.XE - S.END_WALL
    top = [(y, S.roof_z(min(y + 0.06, S.W2)) - S.WALL - 0.03) for y in [YW - (YW - 0.02) * i / 12 for i in range(13)]]
    pp = [bl.prism("CabPartition", C, [(0.02, ZF), (YW, ZF)] + top, "YZ", cx0 - 0.02, cx0 + 0.02, M["partition"]),
          bl.box_minmax("CabPartitionSide", C, (cx0, 0.0, ZF), (xe, 0.04, 2.0), M["partition"])]
    car.ends("CabPartition", pp, "interior", parts.localize(pp, (cx0, 0, ZF)))
    pg = [bl.box_minmax("CabPartitionWindow", C, (cx0 - 0.025, 0.15, 2.0), (cx0 + 0.025, 0.65, 2.75), M["glass_side"])]
    car.ends("CabPartitionGlass", pg, "interior", parts.localize(pg, (cx0, 0.40, 2.375)))
    car.ends("DriverDesk", I.driver_desk(C, M, 0.10, YW - 0.02), "interior", at((xe, 0, ZF)))
    car.ends("DriverSeat", I.driver_seat(C, M), "interior", at((xe - 0.95, 0.85, ZF)))
    car.ends("SunVisor", I.sun_visor(C, M), "interior", at((xe - 0.04, 0.95, 3.12)))
    car.ends("FareBox", I.fare_box(C, M), "interior", at((cx0 - 0.275, 0.25, ZF)))
    car.ends("FareDisplay", I.fare_display(C, M), "interior", at((cx0, -0.375, 2.885)))
    car.ends("TicketMachine", I.ticket_machine(C, M), "interior", at((db[0] - 0.18, YW, 1.75)))
