"""Assemble the Hughes H-4 Hercules from the part modules.

variant 'game' : separate parts, glazing, flight-deck interior, control
                 surfaces and trim tabs split off for animation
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
import cab as C             # noqa: E402
import wing as W            # noqa: E402
import engine as E          # noqa: E402
import airframe as A        # noqa: E402
import glazing as G         # noqa: E402
import materials as M       # noqa: E402
import interior as I        # noqa: E402
import mk                   # noqa: E402

GROUPS = ("Hull", "Cab", "Glazing", "Wing", "ControlSurfaces", "Engines", "Propellers", "Tail", "Floats",
          "Interior", "Details")

# collection of each part by name prefix (first match wins)
ROUTES = (
    (("Aileron", "Flap_", "Elevator", "Rudder"), "ControlSurfaces"),
    (("Blade_", "Spinner_"), "Propellers"),
    (("Fin", "Tailplane_"), "Tail"),
    (("Float_", "FloatPylon_"), "Floats"),
    (("Mast_", "Aerial_", "Hawse_", "BandMullions", "Wiper_"), "Details"),
    (("ObsHatch",), "Cab"),
)


def relink(ob, coll):
    for uc in list(ob.users_collection):
        uc.objects.unlink(ob)
    coll.objects.link(ob)


def route(parts, cols):
    for k, o in parts.items():
        if k.endswith("_Glass"):
            relink(o, cols["Glazing"])
            continue
        for prefixes, g in ROUTES:
            if k.startswith(prefixes):
                relink(o, cols[g])
                break


def build(variant="game"):
    game = variant == "game"
    bl.reset_scene()
    mats = M.build()
    root = bl.collection("H4")
    cols = {k: bl.collection(f"H4_{k}", root) for k in GROUPS}
    parts = {}

    hull = H.build(cols["Hull"], mats["skin"])
    parts["Hull"] = hull

    # --- flight-deck cab (separate part on the bow deck) ------------------------
    for o in C.build(cols["Cab"], mats, game):
        parts[o.name] = o
    cab = parts["Cab"]

    # --- openings in the hull -----------------------------------------------------
    tmp = bl.collection("_build_tmp")
    cut, objs = G.openings(tmp, mats, game)
    for o in objs:
        relink(o, cols["Glazing"])
        parts[o.name] = o
    mk.boolean(hull, cut)
    if game:
        mk.boolean(hull, [C.cavity_cutter(tmp, mats["plywood"])])
        mk.boolean(cab, [C.cavity_cutter(tmp, mats["plywood"])])
        # the observation hatch opens into the flight deck
        mk.boolean(parts["ObsHatch"], [C.cavity_cutter(tmp, mats["plywood"])])
    mk.shade(hull, 32)
    mk.shade(cab, 32)

    # --- wing, engines, tail, floats ------------------------------------------------
    parts.update(W.build(cols["Wing"], mats, separate_surfaces=game))
    for o in E.build(cols["Engines"], mats):
        parts[o.name] = o
    parts.update(A.build(cols["Tail"], mats, game))
    if game:
        for o in I.build(cols["Interior"], mats):
            parts[o.name] = o
    route(parts, cols)
    bpy.data.collections.remove(tmp)
    return parts, cols, mats


if __name__ == "__main__":
    import time
    t = time.time()
    parts, cols, mats = build(sys.argv[-1] if sys.argv[-1] in ("game", "print") else "game")
    print("[h4] built", len(parts), "objects in", round(time.time() - t, 1), "s")
    for k, c in cols.items():
        print("  ", k, len(c.objects))
