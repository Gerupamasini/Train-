"""Exports of the Fuji: master .blend, game glTF (LOD0/LOD1) and print STLs.

  python3 blender/fuji/export.py            -> everything into models/fuji/
  python3 blender/fuji/export.py --game     -> no STL
  python3 blender/fuji/export.py --print    -> STL only
"""
import os
import sys
import time

import bpy
import bmesh
from mathutils import Matrix, Vector

import assemble as A        # sets sys.path (fuji, h8k2, blender)
from lib import bl          # noqa: E402
import spec as S            # noqa: E402
import fspec as F           # noqa: E402
import fpaint as FP         # noqa: E402

ROOT = os.path.dirname(A.BLENDER)
OUT = os.path.join(ROOT, "models", "fuji")
TEX = os.path.join(OUT, "textures")


def log(*a):
    print("[fuji]", *a, flush=True)


def nonmanifold(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    n = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    return n


def base_name(k):
    """Part name without the hull prefix (P_/S_)."""
    return k[2:] if k.startswith(("P_", "S_")) else k


# ---------------------------------------------------------------------------
# hierarchy for the game asset: pivots for moving parts
# ---------------------------------------------------------------------------

def set_pivot(ob, point):
    """Move the object origin to `point` (world) keeping the mesh in place."""
    mw = ob.matrix_world.copy()
    local = mw.inverted() @ Vector(point)
    ob.data.transform(Matrix.Translation(-local))
    ob.matrix_world = mw @ Matrix.Translation(local)


def set_pivot_shared(objs, point):
    """set_pivot for objects sharing one mesh and differing by a translation
    (the starboard copies): `point` is the pivot of the first object, the
    others get the same pivot relative to their own position."""
    mw = objs[0].matrix_world.copy()
    local = mw.inverted() @ Vector(point)
    objs[0].data.transform(Matrix.Translation(-local))
    for o in objs:
        o.matrix_world = o.matrix_world @ Matrix.Translation(local)


def rig(parts):
    import turboprop as TP
    import wing as W
    from geom import P
    root = bpy.data.objects.new(A.ROOT_NAME, None)
    bpy.data.collections[A.ROOT_NAME].objects.link(root)
    for e in F.ENGINES:
        st = TP.stations(e)
        for sign in (1, -1):
            sx = TP.sx_of(sign)
            prop = bpy.data.objects.new(f"Prop_{e['name']}_{sx}", None)
            prop.empty_display_type = "ARROWS"
            prop.empty_display_size = 0.6
            bpy.data.collections["Fuji_Engines"].objects.link(prop)
            prop.location = P(st["prop"], TP.ypos(e, sign), e["z"])
            prop.parent = root
            # refresh matrix_world of the new empty before re-parenting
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
            zl, zu = W.surface_z(s_h, bm, "lower"), W.surface_z(s_h, bm, "upper")
            set_pivot(o, P(s_h, sign * (F.HULL_Y + bm), 0.5 * (zl + zu)))
    if "Elevator" in parts:
        set_pivot(parts["Elevator"], P(F.TAILPLANE["hinge"], 0.0, F.TAILPLANE["z"]))
    if "Rudder_P" in parts:
        set_pivot_shared([parts["Rudder_P"], parts["Rudder_S"]], P(F.FIN["hinge"], F.HULL_Y, 6.5))
    bpy.context.view_layer.update()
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
    skip = ("Cockpit_", "Seat_", "Column_", "Yoke_", "HingeBracket_", "AerialWire")
    return not base_name(name).startswith(skip)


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
    # file suffix: name prefixes (hull parts without their P_/S_ prefix)
    "airframe": ("Hull", "Wing_", "Nacelle_", "JetPipe_", "Spinner_", "Fin_", "Rudder_", "Tailplane",
                 "TailFairing", "TailTurret", "DorsalTurret_", "Blister_", "Mast_Dorsal", "TailLight_",
                 "NoseGun_", "SprayLip_"),
    # flight-deck houses (H-4 style), glued onto the hull tops, with their
    # loop aerial and main mast
    "cockpit": ("Cockpit", "Mast_Main"),
    # astrodomes with their guns: separate clear parts glued onto the roofs
    "astrodome": ("Astrodome",),
    # spray strakes (かつおぶし): a pair under each forebody
    "katsuobushi": ("Katsuobushi_",),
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
    tgt.data.materials.clear()
    others = [bl.duplicate(o, "u_" + o.name) for o in objs if o is not base]
    A.cut(tgt, others, "UNION")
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
    parts, cols, mats = A.build("print")
    log(f"print build {time.time() - t:.0f}s, {len(parts)} objects")
    out = {}
    coll = bl.collection("Print")
    for g, prefixes in PRINT_GROUPS.items():
        objs = [o for k, o in parts.items() if base_name(k).startswith(prefixes)]
        if g == "props":
            # one propeller (blades + spinner)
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
                export_stl(ob, os.path.join(OUT, "print", f"fuji_1-{scale}_{g}.stl"), scale)
    if do_game:
        t = time.time()
        parts, cols, mats = A.build("game")
        log(f"game build {time.time() - t:.0f}s, {len(parts)} objects")
        groups = FP.prepare(parts)
        FP.paint(groups, TEX, 0.6, log=log)
        FP.apply_materials(groups, TEX)
        FP.rename_materials()
        root = rig(parts)
        os.makedirs(os.path.join(OUT, "game"), exist_ok=True)
        objs = [root] + list(root.children_recursive)
        export_glb(os.path.join(OUT, "game", "fuji.glb"), objs)
        # LOD1: drop the cockpit interiors and small fittings, decimate the rest
        lod = bl.collection("Fuji_LOD1")
        lroot = bpy.data.objects.new("Fuji_LOD1", None)
        lod.objects.link(lroot)
        for o in objs[1:]:
            if o.type != "MESH" or not lod1_filter(o.name):
                continue
            c = decimate_copy(o, 0.35 if len(o.data.vertices) > 400 else 1.0, lod)
            mw = o.matrix_world.copy()
            c.parent = lroot
            c.matrix_world = mw
        export_glb(os.path.join(OUT, "game", "fuji_lod1.glb"), [lroot] + list(lroot.children))
        for o in list(lod.objects):
            bpy.data.objects.remove(o)
        bpy.data.collections.remove(lod)
        import fscene
        fscene.setup()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "fuji.blend"), relative_remap=True,
                                    compress=True)
        log("wrote models/fuji/fuji.blend")


if __name__ == "__main__":
    args = sys.argv[1:]
    main(do_game="--print" not in args, do_print="--game" not in args)
