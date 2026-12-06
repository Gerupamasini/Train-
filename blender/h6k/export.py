"""Exports: master .blend, game glTF (LOD0/LOD1) and print STLs.

  python3 blender/h6k/export.py            -> everything into models/h6k/
  python3 blender/h6k/export.py --print    -> STL only
  python3 blender/h6k/export.py --game     -> textures, GLB and .blend only
"""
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
from geom import P          # noqa: E402

OUT = os.path.join(ROOT, "models", "h6k")
TEX = os.path.join(OUT, "textures")


def log(*a):
    print("[h6k]", *a, flush=True)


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


def reparent(ob, parent):
    mw = ob.matrix_world.copy()
    ob.parent = parent
    ob.matrix_world = mw


def rig(parts):
    """Empties at the propeller hubs (blades and spinner as children) and
    pivots on the hinge lines of the ailerons, flaps, elevators and rudders.
    Rudder trim tabs are children of their rudder."""
    import engine as E
    import wing as W
    root = bpy.data.objects.new("H6K", None)
    bpy.data.collections["H6K"].objects.link(root)
    for e in S.ENGINES:
        st = E.stations(e)
        for sign, sx in ((1, "L"), (-1, "R")):
            hub = P(st["prop"], sign * e["b"], e["z"])
            prop = bpy.data.objects.new(f"Prop_{e['name']}_{sx}", None)
            prop.empty_display_type = "ARROWS"
            prop.empty_display_size = 0.5
            bpy.data.collections["H6K_Engines"].objects.link(prop)
            prop.location = hub
            prop.parent = root
            # refresh matrix_world of the new empty before re-parenting children
            bpy.context.view_layer.update()
            for k, o in parts.items():
                if k.startswith((f"Blade_{e['name']}_{sx}", f"Spinner_{e['name']}_{sx}")):
                    reparent(o, prop)
    for sx, sign in (("L", 1), ("R", -1)):
        for nm, d in (("Aileron", S.AILERON), ("Flap", S.FLAP)):
            o = parts.get(f"{nm}_{sx}")
            if o is None:
                continue
            bm = 0.5 * (d["b0"] + d["b1"])
            s_h = W.hinge_s(bm, d["chord"])
            zl, zu = W.surface_z(s_h, bm, "lower"), W.surface_z(s_h, bm, "upper")
            set_pivot(o, P(s_h, sign * bm, 0.5 * (zl + zu)))
        o = parts.get(f"Elevator_{sx}")
        if o is not None:
            set_pivot(o, P(S.TAILPLANE["hinge"], sign * 2.4, S.TAILPLANE["z"]))
        rud = parts.get(f"Rudder_{sx}")
        if rud is not None:
            set_pivot(rud, P(S.FIN["s_hinge"], sign * S.FIN_B, 4.4))
            bpy.context.view_layer.update()
            for k in (f"RudderTab0_{sx}", f"RudderTab1_{sx}"):
                if k in parts:
                    set_pivot(parts[k], P(S.FIN["tab_s"], sign * S.FIN_B, 4.4))
                    reparent(parts[k], rud)
    bpy.context.view_layer.update()
    for o in parts.values():
        if o.parent is None:
            reparent(o, root)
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
    skip = ("Cylinder_", "Harness_", "Cockpit_", "Seat_", "Column_", "Wheel_", "Pedal_", "Baffle_",
            "Crankcase_")
    return not name.startswith(skip)


def decimate_copy(ob, ratio, coll):
    c = bl.duplicate(ob, ob.name + "_LOD1", coll)
    if ratio < 1.0:
        m = c.modifiers.new("dec", "DECIMATE")
        m.ratio = ratio
        bl.apply_modifiers(c)
    return c


# ---------------------------------------------------------------------------
# print export
# ---------------------------------------------------------------------------

PRINT_GROUPS = {
    # hull with the tail group, the turrets and blisters (glazing printed solid)
    "hull": ("Hull", "Fin_", "Rudder", "Tailplane_", "Elevator_", "TailStrut_", "TailTurret", "FwdTurret_",
             "Dorsal_", "Blister_", "Bollard", "BowHatch_", "BowLight_", "Mast_Bow"),
    # cockpit canopy: separate part glued onto the flight deck, DF loop on its roof
    "canopy": ("Canopy", "DFLoop_"),
    # parasol wing with the four engine nacelles, cowlings and engines
    "wing": ("Wing_", "Nacelle_", "Cowl_", "CowlFlaps_", "Crankcase_", "Cylinder_", "Exhaust_", "CarbIntake_",
             "OilScoop_", "Baffle_", "Harness_", "Mast_Wing"),
    # wing bracing: cabane, main struts (with their feet) and jury struts
    "struts": ("MainStrut_", "JuryStrut_", "Cabane"),
    "floats": ("Float_", "FloatStrut_"),
    # one propeller (blades + spinner); print four
    "props": ("Blade_Inner_L", "Spinner_Inner_L"),
}


# guns (barrels about 0.3 mm at 1/72), the bow lamp lens, wires and aerials are too small to print
PRINT_EXCLUDE = ("_Gun", "BowLight_")


def clean_solid(ob, merge=1e-6, short=2e-4):
    """Weld coincident vertices and collapse edges shorter than `short`
    (0.2 mm full size, a few micrometres at model scale: the tiny triangles
    at the stem point), so that the float32 STL stays closed."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=merge)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=short)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=short)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()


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
    import engine as E
    t = time.time()
    parts, cols, mats = B.build("print")
    log(f"print build {time.time() - t:.0f}s, {len(parts)} objects")
    used = set()
    out = {}
    coll = bl.collection("Print")
    for g, prefixes in PRINT_GROUPS.items():
        objs = [o for k, o in parts.items() if k.startswith(prefixes) and not any(x in k for x in PRINT_EXCLUDE)]
        used.update(o.name for o in objs)
        u = solid_union(objs, f"Print_{g}")
        for c in list(u.users_collection):
            c.objects.unlink(u)
        coll.objects.link(u)
        if g == "props":
            # propeller hub at the origin, axis along Z (spinner up)
            e = S.ENGINES[0]
            hub = Vector(P(E.stations(e)["prop"], e["b"], e["z"]))
            u.data.transform(Matrix.Rotation(-1.5707963, 4, "X") @ Matrix.Translation(-hub))
        clean_solid(u)
        log(f"  {g}: {len(objs)} parts, {len(u.data.vertices)} verts, non-manifold edges {nonmanifold(u)}")
        out[g] = u
    rest = sorted(k for k in parts if k not in used and not k.startswith(("Aerial", "FloatWire", "Blade_", "Spinner_"))
                  and not any(x in k for x in PRINT_EXCLUDE))
    if rest:
        log("  not printed:", ", ".join(rest))
    return out


def main(do_game=True, do_print=True):
    os.makedirs(OUT, exist_ok=True)
    if do_print:
        pp = print_parts()
        os.makedirs(os.path.join(OUT, "print"), exist_ok=True)
        for scale in (72, 144):
            for g, ob in pp.items():
                export_stl(ob, os.path.join(OUT, "print", f"h6k_1-{scale}_{g}.stl"), scale)
    if do_game:
        t = time.time()
        parts, cols, mats = B.build("game")
        log(f"game build {time.time() - t:.0f}s, {len(parts)} objects")
        F.paint(parts, TEX, 0.6, log=log)
        F.apply_materials(parts, TEX)
        root = rig(parts)
        os.makedirs(os.path.join(OUT, "game"), exist_ok=True)
        objs = [root] + list(root.children_recursive)
        export_glb(os.path.join(OUT, "game", "h6k.glb"), objs)
        # LOD1: drop the cockpit interior and engine internals, decimate the rest
        lod = bl.collection("H6K_LOD1")
        lroot = bpy.data.objects.new("H6K_LOD1", None)
        lod.objects.link(lroot)
        for o in objs[1:]:
            if o.type != "MESH" or not lod1_filter(o.name):
                continue
            c = decimate_copy(o, 0.35 if len(o.data.vertices) > 400 else 1.0, lod)
            mw = o.matrix_world.copy()
            c.parent = lroot
            c.matrix_world = mw
        export_glb(os.path.join(OUT, "game", "h6k_lod1.glb"), [lroot] + list(lroot.children))
        for o in list(lod.objects):
            bpy.data.objects.remove(o)
        bpy.data.collections.remove(lod)
        import scene
        scene.setup()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "h6k.blend"), relative_remap=True, compress=True)
        log("wrote models/h6k/h6k.blend")


if __name__ == "__main__":
    args = sys.argv[1:]
    main(do_game="--print" not in args, do_print="--game" not in args)
