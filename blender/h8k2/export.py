"""Exports: master .blend, game glTF (LOD0/LOD1) and print STLs.

  python3 blender/h8k2/export.py            -> everything into models/h8k2/
  python3 blender/h8k2/export.py --print    -> STL only
"""
import math
import os
import sys
import time

import bpy
import bmesh
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from lib import bl          # noqa: E402
import build as B           # noqa: E402
import finish as F          # noqa: E402
import spec as S            # noqa: E402

OUT = os.path.join(ROOT, "models", "h8k2")
TEX = os.path.join(OUT, "textures")


def log(*a):
    print("[h8k2]", *a, flush=True)


def nonmanifold(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    n = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    return n


# ---------------------------------------------------------------------------
# hierarchy for the game asset: pivots for moving parts
# ---------------------------------------------------------------------------

def set_pivot(ob, point):
    """Move the object origin to `point` (world) keeping the mesh in place."""
    mw = ob.matrix_world.copy()
    local = mw.inverted() @ Vector(point)
    ob.data.transform(Matrix.Translation(-local))
    ob.matrix_world = mw @ Matrix.Translation(local)


def rig(parts):
    import engine as E
    import wing as W
    from geom import P
    root = bpy.data.objects.new("H8K2", None)
    bpy.data.collections["H8K2"].objects.link(root)
    for e in S.ENGINES:
        st = E.stations(e)
        for sign, sx in ((1, "L"), (-1, "R")):
            hub = P(st["prop"], sign * e["b"], e["z"])
            prop = bpy.data.objects.new(f"Prop_{e['name']}_{sx}", None)
            prop.empty_display_type = "ARROWS"
            prop.empty_display_size = 0.5
            bpy.data.collections["H8K2_Engines"].objects.link(prop)
            prop.location = hub
            prop.parent = root
            # refresh matrix_world of the new empty before re-parenting children,
            # otherwise they keep a stale identity parent matrix and get offset by the hub
            bpy.context.view_layer.update()
            for k, o in parts.items():
                if k.startswith((f"Blade_{e['name']}_{sx}", f"Spinner_{e['name']}_{sx}")):
                    mw = o.matrix_world.copy()
                    o.parent = prop
                    o.matrix_world = mw
    # control surfaces: pivot on the hinge line
    for sx, sign in (("L", 1), ("R", -1)):
        for nm, d in (("Aileron", S.AILERON), ("Flap", S.FLAP)):
            o = parts.get(f"{nm}_{sx}")
            if o is None:
                continue
            bm = 0.5 * (d["b0"] + d["b1"])
            s_h = W.hinge_s(bm, d["chord"])
            set_pivot(o, P(s_h, sign * bm, W.surface_z(s_h, bm, "lower") + 0.5 * (
                W.surface_z(s_h, bm, "upper") - W.surface_z(s_h, bm, "lower"))))
        o = parts.get(f"Elevator_{sx}")
        if o is not None:
            set_pivot(o, P(S.TAILPLANE["hinge_root"], sign * 2.4, S.TAILPLANE["z"]))
    if "Rudder" in parts:
        set_pivot(parts["Rudder"], P(S.FIN["s_hinge"], 0, 6.5))
    for o in parts.values():
        if o.parent is None:
            mw = o.matrix_world.copy()
            o.parent = root
            o.matrix_world = mw
    return root


# ---------------------------------------------------------------------------
# game export
# ---------------------------------------------------------------------------

def export_glb(path, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True,
                              export_apply=True, export_yup=True, export_texcoords=True,
                              export_normals=True, export_materials="EXPORT",
                              export_image_format="AUTO")
    log("wrote", os.path.relpath(path, ROOT), f"{os.path.getsize(path) / 1e6:.1f} MB")


def lod1_filter(name):
    skip = ("Cylinder_", "Harness_", "Cockpit_", "Seat_", "Column_", "Yoke_", "FloatWireFitting",
            "Gauge", "Baffle_")
    return not name.startswith(skip)


def decimate_copy(ob, ratio, coll):
    c = bl.duplicate(ob, ob.name + "_LOD1", coll)
    m = c.modifiers.new("dec", "DECIMATE")
    m.ratio = ratio
    bl.apply_modifiers(c)
    return c


# ---------------------------------------------------------------------------
# print export
# ---------------------------------------------------------------------------

PRINT_GROUPS = {
    # file suffix: name prefixes
    "airframe": ("Hull", "Wing_", "Nacelle_", "Cowl_", "CowlFlaps_", "Crankcase_", "Cylinder_",
                 "Spinner_", "Exhaust_", "CarbIntake_", "OilScoop_", "Fin", "Rudder", "Tailplane_",
                 "TailFairing", "TailTurret", "BowTurret_", "DorsalTurret_", "Blister_",
                 "Mast_", "TailLight_", "Baffle_"),
    # cockpit canopy: separate part glued onto the flight deck (with the astrodome on its roof)
    "canopy": ("Canopy", "Astrodome"),
    # spray strakes (かつおぶし): a pair glued onto the forebody bottom
    "katsuobushi": ("Katsuobushi_",),
    "floats": ("Float_", "FloatStrut_"),
    "props": ("Blade_",),
}


def solid_union(objs, name):
    objs = [o for o in objs if o.type == "MESH" and len(o.data.polygons)]
    bad = [o.name for o in objs if nonmanifold(o)]
    if bad:
        log("  skip non-manifold:", ", ".join(bad[:8]), "..." if len(bad) > 8 else "")
    objs = [o for o in objs if o.name not in bad]
    base = max(objs, key=lambda o: len(o.data.vertices))
    tgt = bl.duplicate(base, name)
    for o in objs:
        o.hide_set(False)
    tgt.data.materials.clear()
    others = [bl.duplicate(o, "u_" + o.name) for o in objs if o is not base]
    B.cut(tgt, others, "UNION")
    return tgt


def export_stl(ob, path, scale):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    # metres -> millimetres at model scale
    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True, global_scale=1000.0 / scale,
                          apply_modifiers=True, ascii_format=False)
    log("wrote", os.path.relpath(path, ROOT), f"{os.path.getsize(path) / 1e6:.1f} MB")


def print_parts():
    t = time.time()
    parts, cols, mats = B.build("print")
    log(f"print build {time.time() - t:.0f}s, {len(parts)} objects")
    out = {}
    coll = bl.collection("Print")
    for g, prefixes in PRINT_GROUPS.items():
        objs = [o for k, o in parts.items() if k.startswith(prefixes) and not k.startswith(("FloatWire",))]
        if g == "props":
            # one propeller (blades + spinner), positioned at the origin
            objs = [o for k, o in parts.items() if k.startswith(("Blade_Inner_L", "Spinner_Inner_L"))]
        u = solid_union(objs, f"Print_{g}")
        for c in list(u.users_collection):
            c.objects.unlink(u)
        coll.objects.link(u)
        log(f"  {g}: {len(u.data.vertices)} verts, non-manifold edges {nonmanifold(u)}")
        out[g] = u
    return out


def main(do_game=True, do_print=True):
    os.makedirs(OUT, exist_ok=True)
    if do_print:
        pp = print_parts()
        os.makedirs(os.path.join(OUT, "print"), exist_ok=True)
        for scale in (72, 144):
            for g, ob in pp.items():
                export_stl(ob, os.path.join(OUT, "print", f"h8k2_1-{scale}_{g}.stl"), scale)
    if do_game:
        t = time.time()
        parts, cols, mats = B.build("game")
        log(f"game build {time.time() - t:.0f}s, {len(parts)} objects")
        F.paint(parts, TEX, 0.6, log=log)
        F.apply_materials(parts, TEX)
        root = rig(parts)
        os.makedirs(os.path.join(OUT, "game"), exist_ok=True)
        objs = [root] + list(root.children_recursive)
        export_glb(os.path.join(OUT, "game", "h8k2.glb"), objs)
        # LOD1: drop interior and engine internals, decimate the rest
        lod = bl.collection("H8K2_LOD1")
        lroot = bpy.data.objects.new("H8K2_LOD1", None)
        lod.objects.link(lroot)
        for o in objs[1:]:
            if o.type != "MESH" or not lod1_filter(o.name):
                continue
            c = decimate_copy(o, 0.35 if len(o.data.vertices) > 400 else 1.0, lod)
            mw = o.matrix_world.copy()
            c.parent = lroot
            c.matrix_world = mw
        export_glb(os.path.join(OUT, "game", "h8k2_lod1.glb"), [lroot] + list(lroot.children))
        for o in list(lod.objects):
            bpy.data.objects.remove(o)
        bpy.data.collections.remove(lod)
        import scene
        scene.setup()
        bpy.ops.file.pack_all() if False else None
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "h8k2.blend"), relative_remap=True,
                                    compress=True)
        log("wrote models/h8k2/h8k2.blend")


if __name__ == "__main__":
    args = sys.argv[1:]
    main(do_game="--print" not in args, do_print="--game" not in args)
