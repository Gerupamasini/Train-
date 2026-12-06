"""Assemble the Kawanishi H8K2 (二式大艇 一二型) from the part modules.

variant 'game' : separate parts, glazing, cockpit interior, control surfaces
variant 'print': watertight, merged per print part, shallow window recesses
"""
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from lib import bl          # noqa: E402
import spec as S            # noqa: E402
import hull as H            # noqa: E402
import wing as W            # noqa: E402
import engine as E          # noqa: E402
import airframe as A        # noqa: E402
import glazing as G         # noqa: E402
import materials as M       # noqa: E402
import interior as I        # noqa: E402
import canopy as C          # noqa: E402
import strake as K          # noqa: E402
import mk                   # noqa: E402


def cut(target, cutters, op="DIFFERENCE"):
    """Boolean with material transfer from the cutters (recess bottoms)."""
    return mk.boolean(target, cutters, op)


def build(variant="game"):
    game = variant == "game"
    bl.reset_scene()
    mats = M.build()
    root = bl.collection("H8K2")
    cols = {k: bl.collection(f"H8K2_{k}", root) for k in
            ("Hull", "Canopy", "Katsuobushi", "Glazing", "Wing", "Engines", "Tail", "Floats", "Turrets", "Interior", "Details")}
    parts = {}

    hull = H.build(cols["Hull"], mats["skin"])
    hull.name = "Hull"
    mk.shade(hull, 32)
    parts["Hull"] = hull

    # --- cockpit canopy (separate part on the flight deck) ----------------------
    for o in C.build(cols["Canopy"], mats, hull, game):
        parts[o.name] = o

    # --- spray strakes (かつおぶし): separate parts on the forebody bottom ---------
    for o in K.build(cols["Katsuobushi"], mats["bottom"], game):
        parts[o.name] = o

    # --- openings -----------------------------------------------------------
    win_cut, win_glass = G.side_openings(cols["Glazing"], mats, depth_win=0.05 if game else 0.025, game=game)
    tur_objs, tur_cut = G.build_turrets(cols["Turrets"], mats, game)
    for c in win_cut + tur_cut:
        if c.data.materials and c.data.materials[0] is None:
            c.data.materials[0] = mats["skin"]
    if game:
        cut(hull, C.cavity_cutter(cols["Interior"], I.CAV_S0, I.CAV_S1, I.FLOOR_Z, I.SKIN))
    cut(hull, win_cut + tur_cut)
    parts.update({o.name: o for o in win_glass + tur_objs})

    # --- wing, engines, tail, floats -------------------------------------------
    parts.update(W.build(cols["Wing"], mats, separate_surfaces=game))
    for o in E.build(cols["Engines"], mats):
        parts[o.name] = o
    af = A.build(cols["Tail"], mats, S.TOP)
    for k, o in af.items():
        if k.startswith(("Float", "FloatStrut", "FloatWire")):
            for uc in list(o.users_collection):
                uc.objects.unlink(o)
            cols["Floats"].objects.link(o)
        elif k.startswith(("Mast", "Aerial")):
            for uc in list(o.users_collection):
                uc.objects.unlink(o)
            cols["Details"].objects.link(o)
        elif k.startswith("HingeBracket"):
            for uc in list(o.users_collection):
                uc.objects.unlink(o)
            cols["Wing"].objects.link(o)
    parts.update(af)
    if game:
        for o in I.build(cols["Interior"], mats):
            parts[o.name] = o
    return parts, cols, mats


if __name__ == "__main__":
    build("game")
