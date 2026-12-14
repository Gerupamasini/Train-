"""Exports: master .blend and the game glTF (LOD0 / LOD1).

  python3 blender/oto127/export.py

1. builds the model (build.py) and sets up the moving parts:
     Oto127            root empty (training axis on the deck)
       Oto127_Base     fixed: base ring, flange, gussets
       Oto127_Turret   trains about the vertical axis: drum, shell, fittings
         Oto127_Gun    elevates about the trunnion axis (-15 .. +83 deg):
                       barrel, collar, muzzle brake, cradle, slot fairing
2. writes  models/oto127/game/oto127_jmsdf.glb       (LOD0, every part)
           models/oto127/game/oto127_jmsdf_lod1.glb  (outside only, small
                                                      parts dropped, decimated)
3. saves   models/oto127/oto127.blend (with the display set of scene.py)

The materials are plain principled BSDFs (materials.py: one paint grey, dark
brake, bare steel), so they go to glTF PBR as they are; there is no
procedural shading to bake.
"""
import os
import sys
import time

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from lib import bl          # noqa: E402
import build as B           # noqa: E402
import spec as S            # noqa: E402
from frame import P         # noqa: E402

OUT = os.path.join(ROOT, "models", "oto127")
PAINT = "jmsdf"

# LOD1: outside only; parts under ~0.1 m are dropped, the rest decimated
LOD1_SKIP = ("SlotBolts", "DoorHinges_", "DoorVent_", "DoorRail_", "LiftingEyes", "VentGap",
             "MuzzleFace", "Gussets", "StepLadder_", "VSeam_")
LOD1_RATIO = {"Shell": 0.22, "Ladder_L": 0.3, "Ladder_R": 0.3, "SeamBand": 0.3, "SlotFrame": 0.4,
              "MuzzleBrake": 0.5, "DrumRib": 0.5}


def log(*a):
    print("[oto127]", *a, flush=True)


def set_pivot(ob, point):
    """Move the object origin to `point` (world) keeping the mesh in place."""
    mw = ob.matrix_world.copy()
    local = mw.inverted() @ Vector(point)
    ob.data.transform(Matrix.Translation(-local))
    ob.matrix_world = mw @ Matrix.Translation(local)


def reparent(ob, parent):
    mw = ob.matrix_world.copy()
    ob.parent = parent
    ob.matrix_world = mw


def empty(name, coll, loc, parent=None, size=1.0):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "ARROWS"
    e.empty_display_size = size
    coll.objects.link(e)
    e.location = loc
    if parent is not None:
        e.parent = parent
    return e


def rig(parts, cols):
    """Empties for the three groups; every part becomes a child of its
    group, with its origin on the group's axis."""
    root_c = bpy.data.collections["Oto127"]
    root = empty("Oto127", root_c, (0, 0, 0), size=2.0)
    base = empty("Oto127_Base", root_c, (0, 0, 0), root)
    turret = empty("Oto127_Turret", root_c, (0, 0, 0), root)
    trunnion = P(S.TRUNNION_F, 0.0, S.TRUNNION_Z)
    gun = empty("Oto127_Gun", root_c, trunnion, turret)
    gun["axis"] = "local X (Blender), + raises the muzzle"
    gun["elevation_deg"] = [S.ELEV_MIN, S.ELEV_MAX]
    turret["axis"] = "local Z"
    bpy.context.view_layer.update()
    groups = {"Base": base, "Turret": turret, "Gun": gun}
    for g, par in groups.items():
        for o in list(cols[g].objects):
            if o.type != "MESH":
                continue
            set_pivot(o, par.matrix_world.translation)
            reparent(o, par)
    bpy.context.view_layer.update()
    return root


def export_glb(path, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True,
                              export_apply=True, export_yup=True, export_texcoords=True,
                              export_normals=True, export_materials="EXPORT")
    log("wrote", os.path.relpath(path, ROOT), f"{os.path.getsize(path) / 1e6:.2f} MB")


def tris(objs):
    return sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs if o.type == "MESH")


def lod1(root):
    coll = bl.collection("Oto127_LOD1")
    lroot = bpy.data.objects.new("Oto127_LOD1", None)
    coll.objects.link(lroot)
    copies = {}
    # the group empties are copied so that LOD1 keeps the same moving parts
    for e in [root] + [c for c in root.children_recursive if c.type == "EMPTY"]:
        if e is root:
            copies[e] = lroot
            continue
        c = bpy.data.objects.new(e.name + "_LOD1", None)
        coll.objects.link(c)
        c.parent = copies[e.parent]
        c.matrix_local = e.matrix_local.copy()
        copies[e] = c
    bpy.context.view_layer.update()
    for o in root.children_recursive:
        if o.type != "MESH" or o.name.startswith(LOD1_SKIP):
            continue
        c = bl.duplicate(o, o.name + "_LOD1", coll)
        r = LOD1_RATIO.get(o.name, 1.0 if len(o.data.polygons) < 600 else 0.5)
        if r < 1.0:
            m = c.modifiers.new("dec", "DECIMATE")
            m.ratio = r
            bl.apply_modifiers(c)
        c.parent = copies[o.parent]
        c.matrix_local = o.matrix_local.copy()
    bpy.context.view_layer.update()
    return lroot, coll


def main():
    t = time.time()
    parts, cols, mats = B.build()
    log(f"built {len(parts)} parts in {time.time() - t:.0f}s, {tris(parts.values())} tris")
    root = rig(parts, cols)
    os.makedirs(os.path.join(OUT, "game"), exist_ok=True)
    objs = [root] + list(root.children_recursive)
    export_glb(os.path.join(OUT, "game", f"oto127_{PAINT}.glb"), objs)
    lroot, lcoll = lod1(root)
    lobjs = [lroot] + list(lroot.children_recursive)
    log(f"LOD1 {tris(lobjs)} tris")
    export_glb(os.path.join(OUT, "game", f"oto127_{PAINT}_lod1.glb"), lobjs)
    for o in list(lcoll.objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(lcoll)
    import scene
    scene.setup()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "oto127.blend"), relative_remap=True, compress=True)
    log("wrote models/oto127/oto127.blend")


if __name__ == "__main__":
    main()
