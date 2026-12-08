"""Openings in the hull of the H-4 (the cab is cab.py):
  * port flight-deck window band: an outlined panel with fourteen panes in
    four groups (two, four, one large + four, one large + two), mullions
  * starboard slanted slot window ahead of the wing
  * seven cargo-deck portholes a side and two round openings under the
    wing-root leading edge
  * bow doors (both sides): a closed leaf forward (porthole, recessed
    handles) and an open doorway aft; the mooring hawse below them
"""
import math

import spec as S
import surf as U
import mk
from lib import bl


def _sides(both=True):
    return ((1, "L"), (-1, "R")) if both else ((1, "L"),)


def openings(coll, mats, game=True):
    """Returns (cutters, objects)."""
    cut, objs = [], []
    depth = 0.10 if game else 0.03
    inner = mats["interior"]
    # ---------------- port window band ----------------
    mp = U.side_mapper(+1)
    B = S.BAND
    band = U.rpoly([(B["s0"], B["z0"]), (B["s1"], B["z0"]), (B["s1"], B["z1"]), (9.2, B["z1"]),
                    (7.2, B["z1"] - 0.30), (B["s0"] + 0.35, 7.70), (B["s0"], 7.25)], 0.10)
    cut.append(U.band_cutter("cut_band", coll, band, mp, 0.018, 0.010))
    rows_bars = []
    for k, (s0, s1, z0, z1, rows, r) in enumerate(S.BAND_WINDOWS):
        ol = U.rrect(s0, s1, z0, z1, r)
        cut.append(U.opening_cutter(f"cut_bw{k}", coll, ol, mp, depth, mat_bottom=None if game else inner))
        if game:
            objs.append(U.glass_patch(f"BandWindow_{k:02d}_L_Glass", coll, ol, mp, 0.05, mats["glass"]))
            for j in range(1, rows):
                z = z0 + (z1 - z0) * j / rows
                rows_bars.append(((s0 - 0.01, z), (s1 + 0.01, z)))
    if game and rows_bars:
        objs.append(U.frame_bars("BandMullions_L", coll, rows_bars, mp, 0.035, (-0.09, -0.035), mats["skin"]))
    # ---------------- starboard slot window ----------------
    mps = U.side_mapper(-1)
    ol = U.rpoly(S.STBD_SLOT, 0.06)
    cut.append(U.opening_cutter("cut_slot", coll, ol, mps, depth, mat_bottom=None if game else inner))
    if game:
        objs.append(U.glass_patch("SlotWindow_R_Glass", coll, ol, mps, 0.05, mats["glass"]))
    # ---------------- portholes and round openings ----------------
    for sign, sx in _sides():
        m = U.side_mapper(sign)
        for k, s in enumerate(S.PORTHOLES):
            ol = U.circle(s, S.PORTHOLE_Z, S.PORTHOLE_R, 20)
            cut.append(U.opening_cutter(f"cut_ph{k}{sx}", coll, ol, m, depth, mat_bottom=None if game else inner))
            if game:
                objs.append(U.glass_patch(f"Porthole_{k}_{sx}_Glass", coll, ol, m, 0.04, mats["glass"]))
        for k, (s, z) in enumerate(S.ROUND_VENTS):
            ol = U.circle(s, z, S.ROUND_VENT_R, 28)
            cut.append(U.opening_cutter(f"cut_rv{k}{sx}", coll, ol, m, 0.12, mat_bottom=mats["dark"]))
        # bow doors
        L, D = S.DOOR_LEAF, S.DOORWAY
        leaf = U.rrect(L["s0"], L["s1"], L["z0"], L["z1"], L["r"])
        way = U.rrect(D["s0"], D["s1"], D["z0"], D["z1"], D["r"])
        cut.append(U.band_cutter(f"cut_leaf{sx}", coll, leaf, m, 0.022, 0.018))
        sc, zc = 0.5 * (L["s0"] + L["s1"]), L["z1"] - 0.30
        port = U.circle(sc, zc, 0.15, 24)
        cut.append(U.opening_cutter(f"cut_leafport{sx}", coll, port, m, 0.06, mat_bottom=None if game else inner))
        if game:
            objs.append(U.glass_patch(f"DoorPort_{sx}_Glass", coll, port, m, 0.03, mats["glass"]))
        # recessed handles / step pockets on the leaf
        for j, (a0, a1, b0, b1) in enumerate(((sc - 0.20, sc - 0.04, 4.05, 4.30), (sc + 0.04, sc + 0.20, 4.05, 4.30),
                                              (sc - 0.20, sc - 0.04, 3.62, 3.88), (sc + 0.04, sc + 0.20, 3.62, 3.88))):
            cut.append(U.opening_cutter(f"cut_handle{j}{sx}", coll, U.rrect(a0, a1, b0, b1, 0.05), m, 0.05,
                                        mat_bottom=mats["dark"]))
        # open doorway into the bow compartment
        cut.append(U.opening_cutter(f"cut_doorway{sx}", coll, way, m, 0.55 if game else 0.04,
                                    mat_bottom=mats["interior"]))
        # hawse fitting below the doors
        H_ = S.HAWSE
        p0 = m(H_["s"], H_["z"], 0.0)
        nn = m(H_["s"], H_["z"], 1.0) - p0
        prof = [(-0.04, 0.072), (0.035, 0.072), (0.055, 0.085), (0.06, 0.11), (0.04, H_["r"]), (-0.04, H_["r"] + 0.01)]
        objs.append(mk.revolve_profile(f"Hawse_{sx}", coll, prof, p0, nn, mats["metal"], seg=28, closed=True,
                                       smooth=50.0))
        cut.append(U.opening_cutter(f"cut_hawse{sx}", coll, U.circle(H_["s"], H_["z"], H_["r"] * 0.55, 20), m,
                                    0.20, out=0.12, mat_bottom=mats["dark"]))
    for c in cut:
        if c.data.materials and c.data.materials[0] is None:
            c.data.materials[0] = mats["skin"]
    return cut, objs
