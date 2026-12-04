"""KiHa 101 underfloor: every unit is its own part, placed from the
builders in lib.parts.underfloor.  Units on the -Y side are the +Y-facing
builders turned 180 deg."""
from lib import bl, parts
from lib.parts import underfloor as U
from kiha101 import spec as S

ZU = S.ZB  # underside of body
at = parts.at


def _box(car, name, x0, x1, y0, y1, z0, handles=2, kind=None):
    """Equipment box spanning x0..x1, y0..y1 down to z0; lid on the outer face."""
    out = (y0 + y1) > 0
    pc = U.equip_box(car.coll("underfloor"), car.M, x1 - x0, y1 - y0, ZU - z0, handles=handles, name=name)
    return car.part(name, pc, "underfloor", at(((x0 + x1) / 2, (y0 + y1) / 2, ZU), 0 if out else 180),
                    kind=kind or name)


def build(car):
    M, C = car.M, car.coll("underfloor")
    car.part("Underframe", U.underframe(C, M, bogie_x=(-S.BOGIE_X, S.BOGIE_X)), "underfloor", at((0, 0, ZU)))
    car.part("Piping", U.pipe_bundle(C, M, 14.6, ((0.28, 0.018, "pipe"), (0.33, 0.018, "pipe"), (-0.30, 0.03, "conduit"),
                                                  (0.95, 0.025, "conduit"), (-0.98, 0.022, "pipe")),
                                     [i * 1.2 - 6.6 for i in range(12)]), "underfloor", at((0, 0, ZU)))

    # --- power unit: engine (DMF11HZ), transmission (DW14), cardan shaft
    car.part("Engine", U.diesel_engine(C, M), "underfloor", at((0.2, 0, ZU)))
    car.part("Silencer", U.silencer(C, M), "underfloor", at((0.15, -0.82, 0.70)))
    ex1 = 0.95
    pipes = U.tube_run(C, M, [(ex1 + 0.12, -0.25, 0.74), (ex1 + 0.3, -0.55, 0.72), (0.75, -0.82, 0.70)], 0.05, "exhaust",
                       "exhaust_pipe")
    pipes += U.tube_run(C, M, [(-0.40, -0.82, 0.70), (-0.6, -0.9, 0.80), (-0.7, -1.0, ZU)], 0.055, "exhaust",
                        "exhaust_riser")
    car.part("ExhaustPiping", pipes, "underfloor", parts.localize(pipes, (0.15, -0.82, ZU)))
    tx = -1.15
    car.part("Transmission", U.hydraulic_transmission(C, M), "underfloor", at((tx, 0, ZU)))
    sx0, sx1 = tx - 0.62, -S.BOGIE_X + 1.05
    car.part("PropellerShaft", U.propeller_shaft(C, M, abs(sx1 - sx0)), "underfloor", at(((sx0 + sx1) / 2, -0.14, 0.50)))

    # --- +Y side
    _box(car, "BatteryBox", 3.25, 4.35, 0.45, 1.25, 0.52)
    car.part("FuelTank", U.fuel_tank(C, M), "underfloor", at((2.25, 0.74, ZU)))
    car.part("ACCompressor", U.compressor(C, M), "underfloor", at((1.15, 0.615, ZU)))
    t = car.part("AirTank_1", U.air_tank(C, M), "underfloor", at((-0.55, 0.62, ZU)), kind="AirTank")
    car.copy(t, "AirTank_2", at((-0.55, 1.05, ZU)))
    _box(car, "BrakeControl", -2.75, -1.75, 0.55, 1.25, 0.55)
    _box(car, "JunctionBox", -3.75, -3.05, 0.75, 1.25, 0.68, handles=1)
    _box(car, "ATS_Box", 4.55, 4.95, 0.85, 1.25, 0.70, handles=1)
    # --- -Y side
    car.part("Radiator", U.radiator(C, M), "underfloor", at((2.05, -0.85, ZU), 180))
    _box(car, "SIV_Box", 3.15, 4.35, -1.25, -0.40, 0.50)
    _box(car, "OilCooler", -2.55, -1.55, -1.25, -0.55, 0.55)
    _box(car, "ControlBox", -3.95, -2.85, -1.25, -0.60, 0.60)
    _box(car, "RelayBox", 4.55, 4.95, -1.25, -0.85, 0.70, handles=1)

    # --- under the cabs: horn and end box; hoses down to the bogies
    car.ends("Horn", U.horn(C, M), "underfloor", at((7.55, -0.85, ZU)))
    car.ends("EndBox", U.plain_box(C, M, 0.6, 0.55, 0.30, name="EndBox"), "underfloor", at((7.45, 0.70, ZU)))
    bx = S.BOGIE_X
    hose = U.tube_run(C, M, [(bx - 1.2, 0.33, ZU - 0.07), (bx - 0.8, 0.45, 0.80), (bx - 0.35, 0.55, 0.92)], 0.016,
                      "rubber", "bogie_hose")
    car.ends("BogieHose", hose, "underfloor", parts.localize(hose, (bx - 1.2, 0.33, ZU)))
