"""Assemble the Fuji (空中戦艦「富士」, novel-cover version).

variant 'game' : separate parts, glazing, cockpit interiors, control surfaces
variant 'print': watertight parts for the print unions, shallow window recesses

The hull group (hull, cockpit canopy, windows, turrets, spray strakes,
cockpit interior, masts) is the H8K2 of blender/h8k2, built once at y = 0
and placed twice: port hull "P_*" at y = +HULL_Y and starboard hull "S_*" at
y = -HULL_Y (the starboard copies share their meshes with the port ones,
except the hull skin, which gets its own paint atlas).
"""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = os.path.dirname(HERE)
H8K2 = os.path.join(BLENDER, "h8k2")
for p in (BLENDER, H8K2, HERE):
    if p in sys.path:
        sys.path.remove(p)
    sys.path.insert(0, p)
# order: fuji modules first, then the h8k2 part modules, then lib

from lib import bl          # noqa: E402
import spec as S            # noqa: E402
import hull as H            # noqa: E402
import wing as W            # noqa: E402
import airframe as A        # noqa: E402
import glazing as G         # noqa: E402
import materials as M       # noqa: E402
import interior as I        # noqa: E402
import canopy as C          # noqa: E402
import strake as K          # noqa: E402
import mk                   # noqa: E402
import fspec as F           # noqa: E402
import turboprop as TP      # noqa: E402
import tailgroup as TG      # noqa: E402

ROOT_NAME = "Fuji"


def cut(target, cutters, op="DIFFERENCE"):
    return mk.boolean(target, cutters, op)


def hull_group(coll, mats, game):
    """One H8K2 hull with everything that belongs to it, at y = 0."""
    parts = {}
    hull = H.build(coll, mats["skin"])
    hull.name = "Hull"
    mk.shade(hull, 32)
    parts["Hull"] = hull
    for o in C.build(coll, mats, hull, game):
        parts[o.name] = o
    for o in K.build(coll, mats["bottom"], game):
        parts[o.name] = o
    win_cut, win_glass = G.side_openings(coll, mats, depth_win=0.05 if game else 0.025, game=game)
    tur_objs, tur_cut = [], []
    for f in (G.dorsal_turret, G.tail_turret, G.blisters):
        o, c = f(coll, mats)
        tur_objs += o
        tur_cut += c
    tur_objs += G.astrodome(coll, mats)
    c, g = G.chin_windows(coll, mats, game=game)
    tur_cut += c
    tur_objs += g
    tur_objs += TG.nose(coll, mats, game)
    for c in win_cut + tur_cut:
        if c.data.materials and c.data.materials[0] is None:
            c.data.materials[0] = mats["skin"]
    if game:
        cut(hull, C.cavity_cutter(coll, I.CAV_S0, I.CAV_S1, I.FLOOR_Z, I.SKIN))
    cut(hull, win_cut + tur_cut)
    parts.update({o.name: o for o in win_glass + tur_objs})
    # radio masts; the aerial runs from the aft dorsal mast to the fin
    keep = S.AERIALS
    S.AERIALS = (("Mast_Main", "Mast_DorsalFwd"),
                 ("Mast_DorsalAft", (F.fin_le(F.AERIAL_FIN_Z) + 0.06, 0.0, F.AERIAL_FIN_Z)))
    try:
        for o in A.masts(coll, mats["strut"], S.TOP):
            parts[o.name] = o
    finally:
        S.AERIALS = keep
    if game:
        for o in I.build(coll, mats):
            parts[o.name] = o
    return parts


def place_hulls(base, cols):
    """Two hulls from the one built at y = 0."""
    out = {}
    dup = {k: (bl.duplicate(o, f"S_{k}", cols["S"], linked=(k != "Hull"))) for k, o in base.items()}
    for k, o in base.items():
        bl.link(o, cols["P"])
        o.name = f"P_{k}"
    for tag, sign in F.HULLS:
        for k, o0 in base.items():
            o = o0 if tag == "P" else dup[k]
            o.location.x += sign * F.HULL_Y
            out[f"{tag}_{k}"] = o
    return out


def round_nose():
    """Cover: a rounded nose instead of the deep, square-cornered glazed cap
    of the H8K2 -> elliptic plan sections and a fuller side profile for the
    (skinned) cap and the chin shelf under it."""
    S.BOW_TURRET.update(F.NOSE_CAP)


def build(variant="game"):
    game = variant == "game"
    round_nose()
    bl.reset_scene()
    mats = M.build()
    root = bl.collection(ROOT_NAME)
    cols = {k: bl.collection(f"Fuji_{k}", root) for k in
            ("PortHull", "StbdHull", "Wing", "Engines", "Tail", "_Build")}
    parts = {}

    # --- the two hulls ----------------------------------------------------------
    base = hull_group(cols["_Build"], mats, game)
    parts.update(place_hulls(base, {"P": cols["PortHull"], "S": cols["StbdHull"]}))

    # --- wings: H8K2 halves outboard of each hull, centre wing between -----------
    wings = W.build(cols["Wing"], mats, separate_surfaces=game)
    for k, o in wings.items():
        o.location.x += (1 if k.endswith("_L") else -1) * F.HULL_Y
    parts.update(wings)
    if game:
        for o in A.hinge_brackets(cols["Wing"], mats["metal"]):
            o.location.x += (1 if "_L_" in o.name else -1) * F.HULL_Y
            parts[o.name] = o

    # --- centre wing, tail ---------------------------------------------------------
    parts.update(TG.build(cols["Tail"], mats, game))
    cw = parts["Wing_Centre"]
    bl.link(cw, cols["Wing"])

    # --- turboprops ----------------------------------------------------------------
    for o in TP.build(cols["Engines"], mats):
        parts[o.name] = o

    bpy.data.collections.remove(cols["_Build"])
    return parts, cols, mats


def rename_materials(mats):
    for m in bpy.data.materials:
        if m.name.startswith("H8K_"):
            m.name = "Fuji_" + m.name[4:]


if __name__ == "__main__":
    build("game")
