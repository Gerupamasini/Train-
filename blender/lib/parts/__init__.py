"""Reusable rolling-stock parts.

Every builder in this package creates the pieces of ONE part around a local
origin (its mounting point) and returns them as a list of mesh objects.
`make()` joins them into a single object named after the part, and the car
script places it with a transform.  Identical parts share one mesh
(`instance()`), so editing the mesh changes every copy, and the part library
file (see `write_library`) holds each part type once, at the origin, marked
as an asset for the Blender Asset Browser.

Modules: roof, front, side, glazing, underfloor, bogie, interior, wheelset
(any gauge / wheel size), hsr_bogie (Shinkansen bolsterless bogies),
hsr_seat (rotating reclining seat blocks, luggage racks).

Local frames (metres, +Z up):
  roof      origin on the roof surface under the part centre, +X along the car
            (parts reach `embed` below z=0 so they sit on a cambered roof)
  end       origin on the end face, +X out of the face
  side      origin on the side face, +Y out of the face
  under     origin at the top centre (hanging point under the floor)
  glazing   origin at the opening centre on the outer surface, +Y out
  bogie     origin at the bogie centre on top of rail, +X along the car

Materials are looked up by role in a `Mats` dict; a role the car does not
define gets a plain default material, so every builder also works on its own.
"""
import math
import os
import uuid

import bpy
from mathutils import Matrix, Vector

from lib import bl

# default look of each material role (sRGB 0-255 colour, roughness, metallic)
DEFAULTS = {
    "body": ((235, 236, 232), 0.35, 0.0),
    "inner": ((200, 200, 196), 0.6, 0.0),
    "roof_equip": ((190, 192, 192), 0.45, 0.0),
    "roof_equip_dark": ((60, 62, 64), 0.6, 0.0),
    "black_plastic": ((18, 18, 19), 0.55, 0.0),
    "rubber": ((14, 14, 14), 0.8, 0.0),
    "stainless": ((200, 202, 204), 0.25, 1.0),
    "chrome": ((230, 230, 232), 0.08, 1.0),
    "steel_dark": ((40, 40, 42), 0.55, 0.6),
    "underbody": ((52, 52, 54), 0.7, 0.0),
    "underbody_gray": ((90, 92, 94), 0.6, 0.0),
    "engine": ((70, 72, 72), 0.6, 0.3),
    "exhaust": ((60, 50, 44), 0.8, 0.4),
    "soot": ((10, 10, 10), 0.95, 0.0),
    "antenna": ((205, 205, 200), 0.4, 0.0),
    "glass_side": ((40, 52, 56), 0.03, 0.0),
    "glass_front": ((40, 52, 56), 0.03, 0.0),
    "alu": ((175, 178, 182), 0.3, 1.0),
    "gangway_frame": ((190, 192, 195), 0.3, 1.0),
    "headlight_lens": ((240, 240, 240), 0.02, 0.0),
    "headlight_emit": ((255, 250, 235), 0.3, 0.0),
    "reflector": ((235, 235, 235), 0.05, 1.0),
    "taillight": ((140, 10, 10), 0.2, 0.0),
    "dest_led": ((20, 16, 12), 0.3, 0.0),
    "dest_led_side": ((20, 16, 12), 0.3, 0.0),
    "door_lamp": ((200, 120, 40), 0.3, 0.0),
    "button_green": ((30, 140, 60), 0.4, 0.0),
    "button_red": ((170, 30, 30), 0.4, 0.0),
    "coupler": ((45, 45, 47), 0.6, 0.5),
    "endbox": ((60, 62, 64), 0.6, 0.0),
    "label_white": ((235, 235, 230), 0.5, 0.0),
    "plate_edge": ((196, 188, 168), 0.6, 0.2),
    "gangdoor": ((40, 130, 200), 0.4, 0.0),
    "bogie": ((40, 40, 42), 0.65, 0.2),
    "gearbox": ((45, 45, 47), 0.6, 0.3),
    "spring": ((35, 35, 37), 0.5, 0.5),
    "brake_shoe": ((50, 44, 40), 0.9, 0.2),
    "wheel": ((60, 50, 44), 0.6, 0.5),
    "axle": ((70, 70, 72), 0.5, 0.6),
    "pipe": ((60, 60, 62), 0.6, 0.4),
    "conduit": ((35, 35, 37), 0.7, 0.2),
    "yellow": ((230, 190, 20), 0.5, 0.0),
    "floor": ((120, 110, 100), 0.7, 0.0),
    "step": ((90, 90, 92), 0.6, 0.3),
    "seat_base": ((150, 152, 155), 0.5, 0.2),
    "moquette": ((40, 70, 140), 0.9, 0.0),
    "partition": ((215, 212, 205), 0.5, 0.0),
    "strap_belt": ((30, 30, 30), 0.7, 0.0),
    "strap_handle": ((230, 230, 225), 0.4, 0.0),
    "rack": ((190, 192, 195), 0.35, 1.0),
    "ceiling": ((235, 235, 230), 0.6, 0.0),
    "light_cover": ((245, 245, 240), 0.3, 0.0),
    "interior_light": ((255, 252, 240), 0.3, 0.0),
    "advert": ((230, 230, 230), 0.6, 0.0),
    "cab_desk": ((70, 75, 80), 0.6, 0.0),
    "instrument": ((25, 25, 25), 0.4, 0.0),
    "gauge": ((240, 240, 235), 0.3, 0.0),
    "cab_seat": ((50, 60, 80), 0.8, 0.0),
    "sunvisor": ((40, 40, 40), 0.3, 0.0),
    "farebox": ((80, 90, 100), 0.5, 0.2),
    "fare_screen": ((10, 10, 10), 0.2, 0.0),
    # high-speed bogies (hsr_bogie)
    "bogie_frame": ((92, 52, 38), 0.6, 0.1),
    "damper": ((160, 164, 166), 0.45, 0.2),
    "brake_disc": ((150, 146, 140), 0.35, 0.9),
    "coupling": ((225, 225, 220), 0.45, 0.1),
}


class Mats(dict):
    """role -> material; unknown roles get a default principled material."""

    def __missing__(self, role):
        col, rough, metal = DEFAULTS.get(role, ((180, 180, 180), 0.5, 0.0))
        m = bl.principled(f"Part_{role}", col, rough, metal, srgb=True)
        self[role] = m
        return m


# ---------------------------------------------------------------------------
# transforms
# ---------------------------------------------------------------------------

def at(loc=(0.0, 0.0, 0.0), rot_z_deg=0.0, rot=None):
    """World matrix: rotation about Z (or a full Euler rot in degrees), then
    translation to loc."""
    if rot is not None:
        r = Matrix.Rotation(math.radians(rot[2]), 4, "Z") @ Matrix.Rotation(math.radians(rot[1]), 4, "Y") @ \
            Matrix.Rotation(math.radians(rot[0]), 4, "X")
    else:
        r = Matrix.Rotation(math.radians(rot_z_deg), 4, "Z")
    return Matrix.Translation(Vector(loc)) @ r


ROT180 = Matrix.Rotation(math.pi, 4, "Z")


def point_sym(m):
    """Matrix of the copy at the other car end (180 deg about the car centre)."""
    return ROT180 @ m


# ---------------------------------------------------------------------------
# parts
# ---------------------------------------------------------------------------

def make(name, pieces, coll, matrix=None, kind="", smooth=None, **meta):
    """Join pieces (built in local coordinates) into one part object named
    `name`, give it `matrix` and tag it with custom properties."""
    pieces = [p for p in pieces if p is not None]
    ob = bl.join(pieces, name)
    bl.link(ob, coll)
    ob.name = name
    ob.data.name = kind or name
    if smooth is not None:
        bl.shade(ob, smooth)
    ob.matrix_world = matrix if matrix is not None else Matrix.Identity(4)
    tag(ob, kind or name, **meta)
    return ob


def tag(ob, kind, **meta):
    ob["part"] = kind
    for k, v in meta.items():
        ob[k] = v
    return ob


def instance(src, name, matrix, coll=None, **meta):
    """Copy of a part sharing its mesh (Alt+D), placed with `matrix`."""
    nb = src.copy()
    nb.name = name
    (coll or src.users_collection[0]).objects.link(nb)
    nb.matrix_world = matrix
    for k, v in meta.items():
        nb[k] = v
    return nb


def localize(pieces, origin):
    """Move pieces built at world/design coordinates so that `origin` becomes
    their local origin; returns the matrix that puts them back."""
    o = Vector(origin)
    for p in pieces:
        if p is not None:
            bl.translate(p, -o)
    return Matrix.Translation(o)


def place_child(child, parent):
    """Parent keeping the world transform."""
    return bl.parent(child, parent)


# ---------------------------------------------------------------------------
# part library (.blend with every part once, at the origin, as assets)
# ---------------------------------------------------------------------------

def write_library(objs, path, catalogs, train=""):
    """Write each part type (custom property 'part') once, at the origin, to
    `path` as Blender assets named after the type.  catalogs: {category:
    catalog path} e.g. {"roof": "Train/Roof"}; the catalog definition file
    blender_assets.cats.txt is written next to it."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    first = {}
    for o in objs:
        if o.type == "MESH" and "part" in o and o["part"] not in first:
            first[o["part"]] = o
    # asset names must be free: park scene objects that use them
    parked = []
    for kind in first:
        ob = bpy.data.objects.get(kind)
        if ob is not None:
            parked.append((ob, kind))
            ob.name = kind + "__scene"
    out, cat_ids = [], {}
    for kind, o in first.items():
        lib = bpy.data.objects.new(kind, o.data)
        for k in o.keys():
            if not k.startswith("_") and k != "end":
                try:
                    lib[k] = o[k]
                except TypeError:
                    pass
        lib.asset_mark()
        cat = o.get("category", "misc")
        cpath = catalogs.get(cat, f"Train/{cat.title()}")
        if cpath not in cat_ids:
            cat_ids[cpath] = str(uuid.uuid5(uuid.NAMESPACE_URL, "train-parts/" + cpath))
        lib.asset_data.catalog_id = cat_ids[cpath]
        lib.asset_data.description = o.get("description", kind)
        for t in [train, cat] + (o.get("tags", "").split(",") if o.get("tags") else []):
            if t:
                lib.asset_data.tags.new(t, skip_if_exists=True)
        out.append(lib)
    bpy.data.libraries.write(path, set(out), path_remap="RELATIVE_ALL", compress=True)
    # one catalog file for the whole library folder: keep the catalogs that
    # other trains' libraries already use (ids are derived from the path)
    cats = os.path.join(os.path.dirname(path), "blender_assets.cats.txt")
    known = dict(cat_ids)
    if os.path.exists(cats):
        with open(cats) as f:
            for ln in f:
                ln = ln.strip()
                if ln and not ln.startswith("#") and not ln.startswith("VERSION") and ln.count(":") >= 2:
                    cid, cpath = ln.split(":")[:2]
                    known.setdefault(cpath, cid)
    lines = ["# This is an Asset Catalog Definition file for Blender.", "VERSION 1", ""]
    for cpath, cid in sorted(known.items()):
        lines.append(f"{cid}:{cpath}:{cpath.replace('/', '-')}")
    with open(cats, "w") as f:
        f.write("\n".join(lines) + "\n")
    for lib in out:
        bpy.data.objects.remove(lib)
    for ob, kind in parked:
        ob.name = kind
    return path, len(out)
