"""Detachable grip and carriage on the haul rope (rope frame: rope axis on
Y = 0, Z = 0): rope piece, jaws round the rope, spring body, carriage with
two running wheels, friction plate for the station tyres, the swing pivot
pin and the grip-opening lever with its roller."""
import spec as S
from lib import bl


def build(coll, mats, lite=False):
    G = S.GRIP
    seg = 10 if lite else 20
    parts = {}
    parts["HaulRope"] = bl.cyl("HaulRope", coll, S.ROPE["r"], S.ROPE["length"], (0, 0, 0), axis="X",
                               seg=10 if lite else 16, mat=mats["rope"])
    parts["GripJaw"] = bl.box("GripJaw", coll, G["jaw"]["size"], G["jaw"]["c"], mats["steel"],
                              bevel=0.0 if lite else 0.015)
    parts["GripBody"] = bl.box("GripBody", coll, G["body"]["size"], G["body"]["c"], mats["steel"],
                               bevel=0.0 if lite else 0.02)
    parts["Carriage"] = bl.box("Carriage", coll, G["carriage"]["size"], G["carriage"]["c"], mats["steel"],
                               bevel=0.0 if lite else 0.01)
    parts["FrictionPlate"] = bl.box("FrictionPlate", coll, G["plate"]["size"], G["plate"]["c"],
                                    mats["frame"], bevel=0.0 if lite else 0.004)
    w = G["wheels"]
    for i, x in enumerate(w["x"]):
        parts[f"Wheel_{i}"] = bl.cyl(f"Wheel_{i}", coll, w["r"], w["w"], (x, w["y"], w["z"]), axis="Y",
                                     seg=seg, mat=mats["rubber"], bevel=0.0 if lite else 0.01)
        if not lite:
            parts[f"WheelHub_{i}"] = bl.cyl(f"WheelHub_{i}", coll, w["r"] * 0.45, w["w"] + 0.016,
                                            (x, w["y"], w["z"]), axis="Y", seg=16, mat=mats["steel"],
                                            bevel=0.004)
    if not lite:
        p = G["pin"]
        parts["SwingPin"] = bl.cyl("SwingPin", coll, p["r"], p["len"], p["c"], axis="Y", seg=16,
                                   mat=mats["steel"], bevel=0.004)
        lv = G["lever"]
        top = G["body"]["c"][2] + G["body"]["size"][2] / 2
        y = G["body"]["c"][1]
        parts["GripLever"] = bl.box("GripLever", coll, (0.03, 0.03, 0.14), (lv["x"], y, top + 0.06),
                                    mats["steel"], bevel=0.005)
        parts["GripRoller"] = bl.cyl("GripRoller", coll, lv["roller_r"], lv["roller_w"],
                                     (lv["x"], y - 0.03, top + 0.12), axis="Y", seg=16,
                                     mat=mats["rubber"], bevel=0.005)
    return parts
