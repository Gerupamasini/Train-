"""Assemble the Lun-class ekranoplan from the part modules.

variant 'game' : separate parts, glazing, flight-deck interior, flaps,
                 rudders and elevators split off for animation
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
import cockpit as C         # noqa: E402
import spray as SP          # noqa: E402
import wing as W            # noqa: E402
import engine as E          # noqa: E402
import launcher as L        # noqa: E402
import turret as T          # noqa: E402
import tail as A            # noqa: E402
import glazing as G         # noqa: E402
import details as D         # noqa: E402
import materials as M       # noqa: E402
import interior as I        # noqa: E402
import mk                   # noqa: E402

GROUPS = ("Hull", "Cockpit", "Glazing", "Wing", "ControlSurfaces", "Engines", "Launchers", "Guns", "Tail",
          "Interior", "Details")

# collection of each part by name prefix (first match wins)
ROUTES = (
    (("Flap_", "Elevator_", "Rudder_"), "ControlSurfaces"),
    (("Wing_", "Endplate_", "FlapBracket_"), "Wing"),
    (("EnginePylon_", "Nacelle_", "Spinner_", "IGV_", "Fan_", "Plug_", "FODGuard_"), "Engines"),
    (("Launcher",), "Launchers"),
    (("GunStand_", "GunnerCabin_", "Turret_", "Guns_", "TailCabin", "TailShelf"), "Guns"),
    (("Fin", "Dorsal", "Tailplane_", "Pod_", "TailBlister_"), "Tail"),
    (("Cockpit", "Windscreen", "RoofHatch"), "Cockpit"),
    (("SprayLip_", "Hydroski"), "Hull"),
    (("FD_",), "Interior"),
    (("NoseAerial", "Aerial_", "Handrail_", "Cleat_", "PortholeRim_"), "Details"),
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
    root = bl.collection("Lun")
    cols = {k: bl.collection(f"Lun_{k}", root) for k in GROUPS}
    parts = {}
    tmp = bl.collection("_build_tmp")

    hull = H.build(cols["Hull"], mats["skin"])
    parts["Hull"] = hull

    # --- openings in the hull, the cockpit part and its glazing ----------------
    cut, objs = G.openings(tmp, mats, game)
    for o in objs:
        parts[o.name] = o
    mk.boolean(hull, cut)
    ck = C.split(hull, cols["Cockpit"])
    parts["Cockpit"] = ck
    cut, objs = C.openings(tmp, mats, game)
    for o in objs:
        parts[o.name] = o
    mk.boolean(ck, cut)
    if game:
        mk.boolean(hull, [C.cavity_cutter(tmp, mats["interior"])])
        mk.boolean(ck, [C.cavity_cutter(tmp, mats["interior"])])
    mk.shade(hull, 32)
    mk.shade(ck, 32)
    parts["RoofHatch"] = C.roof_hatch(cols["Cockpit"], mats["skin"])

    # --- the other parts ---------------------------------------------------------
    parts.update(SP.build(cols["Hull"], mats["skin"]))
    parts.update(W.build(cols["Wing"], mats, separate_surfaces=game))
    parts.update(E.build(cols["Engines"], mats, game))
    parts.update(L.build(cols["Launchers"], mats, game))
    parts.update(T.build(cols["Guns"], mats, game))
    parts.update(A.build(cols["Tail"], mats, separate_surfaces=game))
    parts.update(D.build(cols["Details"], mats))
    if game:
        parts.update(I.build(cols["Interior"], mats))
    route(parts, cols)
    for o in parts.values():
        uvs = getattr(o.data, "uv_layers", None)
        if uvs and uvs.active is None:
            uvs.active_index = 0
    for o in list(tmp.objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(tmp)
    return parts, cols, mats


if __name__ == "__main__":
    import time
    t = time.time()
    parts, cols, mats = build(sys.argv[-1] if sys.argv[-1] in ("game", "print") else "game")
    print("[lun] built", len(parts), "objects in", round(time.time() - t, 1), "s")
    for k, c in cols.items():
        print("  ", k, len(c.objects))
