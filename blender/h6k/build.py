"""Assemble the Kawanishi H6K5 (九七式飛行艇 二三型) from the part modules.

variant 'game' : separate parts, glazing, cockpit interior, control surfaces
variant 'print': watertight, merged per print part, shallow window recesses
"""
import os
import sys

import bpy  # noqa: F401  (load bpy before the modules that use bmesh)

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from lib import bl          # noqa: E402
import hull as H            # noqa: E402
import wing as W            # noqa: E402
import engine as E          # noqa: E402
import airframe as A        # noqa: E402
import glazing as G         # noqa: E402
import materials as M       # noqa: E402
import interior as I        # noqa: E402
import canopy as C          # noqa: E402
import mk                   # noqa: E402

GROUPS = ("Hull", "Canopy", "Glazing", "Wing", "Engines", "Tail", "Floats", "Struts", "Turrets", "Interior",
          "Details")


def cut(target, cutters, op="DIFFERENCE"):
    """Boolean with material transfer from the cutters (recess bottoms)."""
    return mk.boolean(target, cutters, op)


def relink(ob, coll):
    for uc in list(ob.users_collection):
        uc.objects.unlink(ob)
    coll.objects.link(ob)


def build(variant="game"):
    game = variant == "game"
    bl.reset_scene()
    mats = M.build()
    root = bl.collection("H6K")
    cols = {k: bl.collection(f"H6K_{k}", root) for k in GROUPS}
    parts = {}

    hull = H.build(cols["Hull"], mats["skin"])
    mk.shade(hull, 32)
    parts["Hull"] = hull

    # --- cockpit canopy (separate part on the deck) ---------------------------
    for o in C.build(cols["Canopy"], mats, game):
        parts[o.name] = o

    # --- openings in the hull ---------------------------------------------------
    win_cut, win_glass = G.side_openings(cols["Glazing"], mats, depth_win=0.05 if game else 0.02, game=game)
    tur_objs, tur_cut = G.build_turrets(cols["Turrets"], mats, game)
    for c in win_cut + tur_cut:
        if c.data.materials and c.data.materials[0] is None:
            c.data.materials[0] = mats["skin"]
    if game:
        cut(hull, [C.cavity_cutter(cols["Interior"])])
    cut(hull, win_cut + tur_cut)
    parts.update({o.name: o for o in win_glass + tur_objs})

    # --- wing, engines, tail, floats, struts --------------------------------------
    parts.update(W.build(cols["Wing"], mats, separate_surfaces=game))
    for o in E.build(cols["Engines"], mats):
        parts[o.name] = o
    af = A.build(cols["Tail"], mats)
    for k, o in af.items():
        if k.startswith(("Float_", "FloatStrut_", "FloatWire")):
            relink(o, cols["Floats"])
        elif k.startswith(("MainStrut", "JuryStrut", "Cabane")):
            relink(o, cols["Struts"])
        elif k.startswith(("Mast_", "Aerial")):
            relink(o, cols["Details"])
    parts.update(af)
    if game:
        for o in I.build(cols["Interior"], mats):
            parts[o.name] = o
    return parts, cols, mats


if __name__ == "__main__":
    build("game")
