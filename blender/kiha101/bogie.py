"""KiHa 101 bogies: DT59 (powered, end A) and TR243 (trailer, end B).

Each bogie is a frame object with its parts as children (air springs, axle
boxes, brake units, life guards, hoses, final drives) and two wheelsets
(origin on the axle, for spinning).  Bogie A is bogie B turned 180 deg, so
the two share every common mesh; all four wheelsets share one mesh."""
from lib import parts
from lib.parts import bogie as BG
from kiha101 import spec as S
from kiha101.car import other_side

at = parts.at


def build(car):
    M, C = car.M, car.coll("bogies")
    R, wb, yf = S.WHEEL_R, S.WHEELBASE / 2, 0.80
    builders = {"AirSpring": lambda: BG.air_spring(C, M),
                "AxleBox_PlusY": lambda: BG.axle_box(C, M, 1, 1),     # cover on the +Y face
                "AxleBox_MinusY": lambda: BG.axle_box(C, M, -1, 1),
                "BrakeUnit": lambda: BG.brake_unit(C, M),
                "LifeGuard": lambda: BG.life_guards(C, M),
                "BrakeHoses": lambda: BG.brake_hoses(C, M)}
    # (name in the bogie frame: 1 = axle towards the car end, L/R = +Y/-Y), mesh, local matrix
    layout = [("AirSpring_L", "AirSpring", at((0, yf, 0.705))),
              ("AirSpring_R", "AirSpring", at((0, -yf, 0.705))),
              ("AxleBox_1L", "AxleBox_PlusY", at((wb, yf, R))),
              ("AxleBox_2R", "AxleBox_PlusY", at((-wb, -yf, R), 180)),
              ("AxleBox_1R", "AxleBox_MinusY", at((wb, -yf, R))),
              ("AxleBox_2L", "AxleBox_MinusY", at((-wb, yf, R), 180)),
              ("BrakeUnit_1L", "BrakeUnit", at((wb - 0.452, 0.57, R))),
              ("BrakeUnit_1R", "BrakeUnit", at((wb - 0.452, -0.57, R))),
              ("BrakeUnit_2L", "BrakeUnit", at((-wb + 0.452, 0.57, R), 180)),
              ("BrakeUnit_2R", "BrakeUnit", at((-wb + 0.452, -0.57, R), 180)),
              ("LifeGuard", "LifeGuard", at((1.50, 0, 0))),
              ("BrakeHoses", "BrakeHoses", at((0, 0, 0)))]
    src = {}
    out = {}
    for key, xc, rot, powered in (("B_TR243", S.BOGIE_X, 0, False), ("A_DT59", -S.BOGIE_X, 180, True)):
        mb = at((xc, 0, 0), rot)
        name = f"Bogie_{key}"
        if "frame" not in src:
            fr = src["frame"] = car.part(name, BG.frame(C, M, yf), "bogies", mb, kind="BogieFrame", end=key[0])
        else:
            fr = car.copy(src["frame"], name, mb, end=key[0])
        for sub, kind, ml in layout:
            nm = f"{name}_{other_side(sub) if rot else sub}"     # names use the car side
            if kind not in src:
                src[kind] = car.part(nm, builders[kind](), "bogies", mb @ ml, kind=kind, parent=fr)
            else:
                car.copy(src[kind], nm, mb @ ml, parent=fr)
        for i, ax in enumerate((wb, -wb)):
            m = mb @ at((ax, 0, R))
            nm = f"{name}_Wheelset{i + 1}"
            if "wheel" not in src:
                src["wheel"] = car.part(nm, BG.wheelset(C, M), "bogies", m, kind="Wheelset", parent=fr)
            else:
                car.copy(src["wheel"], nm, m, parent=fr)
        if powered:
            # final drives on both axles and the cardan shaft between them
            # (on the -Y side of the car: +Y in this turned bogie's frame)
            fd = car.part(f"{name}_FinalDrive1", BG.final_drive(C, M, -1), "bogies",
                          mb @ at((0.97 * wb, 0.22, R + 0.02)), kind="FinalDrive", parent=fr)
            car.copy(fd, f"{name}_FinalDrive2", mb @ at((-0.97 * wb, 0.22, R + 0.02), 180), parent=fr)
            car.part(f"{name}_CardanShaft", BG.cardan_shaft(C, M), "bogies", mb @ at((0, 0.22, R + 0.02)),
                     kind="CardanShaft", parent=fr)
        out[key] = fr
    return out
