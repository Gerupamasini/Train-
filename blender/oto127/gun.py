"""Elevating mass: barrel, collar, muzzle brake (with ports and the bare
muzzle face), and the cradle seen in the slot.  Built at elevation 0 with
the bore axis through the trunnion; export.py pivots it on the trunnion."""
import math

import bmesh
import numpy as np

import mk
import spec as S
from frame import to_bl
from lib import bl

T0 = np.array([S.TRUNNION_F, 0.0, S.TRUNNION_Z])
AX = np.array([1.0, 0.0, 0.0])
MUZZLE_A = S.MUZZLE_FROM_TRUNNION          # muzzle, along the bore from the trunnion
BREECH_A = MUZZLE_A - S.BARREL_L
BORE_R = 0.0635


def build(coll, mats):
    out = {}
    br = S.BRAKE
    co = S.COLLAR
    a_brake = MUZZLE_A - br["l"]
    a_collar = a_brake - co["l"]
    # barrel: tapered tube, breech ring hidden in the house
    prof = [(BREECH_A, 0.0), (BREECH_A, 0.20), (BREECH_A + 0.6, 0.20), (BREECH_A + 0.62, 0.135),
            (2.0, S.BARREL_R_ROOT), (a_collar, S.BARREL_R_MUZZLE), (a_collar + 0.01, 0.0)]
    bm = mk.lathe(prof, T0, AX, seg=40)
    out["Barrel"] = mk.obj("Barrel", bm, coll, mats["paint_steel"], 35)
    # collar with chamfered ends
    c = 0.012
    prof = [(a_collar - 0.005, 0.0), (a_collar - 0.005, co["r"] - c), (a_collar + c, co["r"]),
            (a_brake - c, co["r"]), (a_brake, co["r"] - c), (a_brake, 0.0)]
    bm = mk.lathe(prof, T0, AX, seg=40)
    out["Collar"] = mk.obj("Collar", bm, coll, mats["paint_steel"], 35)
    # muzzle brake: plain cylinder, rows of ports cut through its wall
    rim = br["rim"]
    prof = [(a_brake, 0.0), (a_brake, br["r"]), (MUZZLE_A - rim, br["r"]),
            (MUZZLE_A - rim, br["r"] - 0.004), (MUZZLE_A, br["r"] - 0.004), (MUZZLE_A, 0.0)]
    bm = mk.lathe(prof, T0, AX, seg=48)
    brake = mk.obj("MuzzleBrake", bm, coll, mats["brake"], 35)
    cut = []
    tmp = bl.collection("_gun_tmp")
    for side in (1, -1):
        for row in range(br["rows"]):
            ang = math.radians(-38 + row * 25.0)          # rows round each side
            dirn = np.array([0.0, side * math.cos(ang), math.sin(ang)])
            for k in range(br["ports"]):
                a = a_brake + 0.07 + k * (br["l"] - 0.16) / (br["ports"] - 1)
                ctr = T0 + AX * a + dirn * br["r"]
                bmc = mk.box_local(ctr, AX, np.cross(dirn, AX), dirn, br["port_w"], br["port_h"], 0.10)
                cut.append(mk.obj("_port", bmc, tmp, mats["bore"], None))
    bmc = mk.lathe([(MUZZLE_A - 0.35, 0.0), (MUZZLE_A - 0.35, BORE_R), (MUZZLE_A + 0.05, BORE_R),
                    (MUZZLE_A + 0.05, 0.0)], T0, AX, seg=32)
    cut.append(mk.obj("_bore", bmc, tmp, mats["bore"], None))
    bl.boolean(brake, cut)
    bpy_remove_collection(tmp)
    out["MuzzleBrake"] = brake
    # bare steel ring on the muzzle face
    bm = mk.lathe([(MUZZLE_A - 0.006, BORE_R + 0.006), (MUZZLE_A - 0.006, br["r"] - 0.005),
                   (MUZZLE_A + 0.003, br["r"] - 0.007), (MUZZLE_A + 0.003, BORE_R + 0.008)],
                  T0, AX, seg=48, closed=True)
    out["MuzzleFace"] = mk.obj("MuzzleFace", bm, coll, mats["steel_bare"], 35)
    # cradle in the slot (dark), rounded box along the bore
    cr = S.CRADLE
    sec = bl.rrect(cr["w"], cr["h"], 0.08, 3)
    bm = mk.prism_local(sec, T0 + np.array([0, 0, cr["dz"]]), np.array([0.0, 1.0, 0.0]), np.array([0.0, 0.0, 1.0]),
                        AX, cr["f0"], cr["f1"])
    out["Cradle"] = mk.obj("Cradle", bm, coll, mats["dark"], 30)
    return out


def bpy_remove_collection(c):
    import bpy
    for o in list(c.objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(c)
