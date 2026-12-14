"""Openings in the hull of the Lun (the cockpit glazing is cockpit.py, the
gunners' cabins turret.py):
  * portholes along both sides (side view: five over the wing root, one
    behind the step, two further aft)
  * the entry door on the port side behind the wing leading edge
  * the access hatch below the engine block (both sides)
  * the two hawse holes in the nose cap, the mooring cleat recesses
"""
import spec as S
import surf as U
import mk


def openings(coll, mats, game=True):
    """Returns (cutters, objects)."""
    cut, objs = [], []
    depth = 0.10 if game else 0.03
    inner = mats["interior"]
    for sign, sx in ((1, "L"), (-1, "R")):
        m = U.side_mapper(sign)
        for k, (s, z) in enumerate(S.PORTHOLES):
            ol = U.circle(s, z, S.PORTHOLE_R, 22)
            cut.append(U.opening_cutter(f"cut_ph{k}{sx}", coll, ol, m, depth, mat_bottom=None if game else inner))
            if game:
                objs.append(U.glass_patch(f"Porthole_{k}_{sx}_Glass", coll, ol, m, 0.04, mats["glass"]))
                # raised ring round the porthole
                from cockpit import frame_rim
                objs.append(frame_rim(f"PortholeRim_{k}_{sx}", coll, ol, m, mats["skin"], w=0.05, h=0.02))
        # access hatch below the engine block (panel seam and a recessed handle)
        Hh = S.HATCH_L
        cut.append(U.band_cutter(f"cut_hatch{sx}", coll, U.rrect(Hh["s0"], Hh["s1"], Hh["z0"], Hh["z1"], Hh["r"]), m,
                                 0.022, 0.018))
        sc = 0.5 * (Hh["s0"] + Hh["s1"])
        cut.append(U.opening_cutter(f"cut_hhandle{sx}", coll, U.rrect(sc - 0.14, sc + 0.14, Hh["z0"] + 0.12,
                                                                       Hh["z0"] + 0.26, 0.05), m, 0.05,
                                    mat_bottom=mats["dark"]))
        # hawse holes in the nose cap
        Hw = S.HAWSE
        cut.append(U.opening_cutter(f"cut_hawse{sx}", coll, U.circle(Hw["s"], Hw["z"], Hw["r"], 18), m, 0.25,
                                    out=0.15, mat_bottom=mats["dark"]))
    # entry door, port side: seam round the leaf, porthole and handles
    m = U.side_mapper(1)
    D = S.DOOR_L
    leaf = U.rrect(D["s0"], D["s1"], D["z0"], D["z1"], D["r"])
    cut.append(U.band_cutter("cut_door", coll, leaf, m, 0.024, 0.020))
    sc = 0.5 * (D["s0"] + D["s1"])
    port = U.circle(sc, D["z1"] - 0.38, 0.13, 20)
    cut.append(U.opening_cutter("cut_doorport", coll, port, m, depth, mat_bottom=None if game else inner))
    if game:
        objs.append(U.glass_patch("DoorPort_L_Glass", coll, port, m, 0.03, mats["glass"]))
    cut.append(U.opening_cutter("cut_doorhandle", coll, U.rrect(sc - 0.16, sc + 0.16, D["z0"] + 0.70, D["z0"] + 0.84,
                                                                  0.05), m, 0.05, mat_bottom=mats["dark"]))
    for c in cut:
        if c.data.materials and c.data.materials[0] is None:
            c.data.materials[0] = mats["skin"]
    return cut, objs
