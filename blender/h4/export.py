"""Exports: master .blend, game glTF (LOD0/LOD1) and print STLs.

  python3 blender/h4/export.py            -> everything into models/h4/
  python3 blender/h4/export.py --print    -> STL only
  python3 blender/h4/export.py --game     -> textures, GLB and .blend only
"""
import os
import re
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
import mk                   # noqa: E402
from geom import P          # noqa: E402

OUT = os.path.join(ROOT, "models", "h4")
TEX = os.path.join(OUT, "textures")
SCALES = (144, 200)


def log(*a):
    print("[h4]", *a, flush=True)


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
    """Empties at the eight propeller hubs (blades and spinner as children)
    and pivots on the hinge lines of the ailerons, flaps, elevators and the
    rudder; trim tabs are children of their control surface."""
    import airframe as A
    import engine as E
    import wing as W
    root = bpy.data.objects.new("H4", None)
    bpy.data.collections["H4"].objects.link(root)
    for e in S.ENGINES:
        st = E.stations(e)
        for sign, sx in ((1, "L"), (-1, "R")):
            hub = P(st["prop"], sign * e["b"], e["z"])
            prop = bpy.data.objects.new(f"Prop_{e['name']}_{sx}", None)
            prop.empty_display_type = "ARROWS"
            prop.empty_display_size = 1.0
            bpy.data.collections["H4_Propellers"].objects.link(prop)
            prop.location = hub
            prop.parent = root
            bpy.context.view_layer.update()
            for k, o in parts.items():
                if k.startswith((f"Blade_{e['name']}_{sx}", f"Spinner_{e['name']}_{sx}")):
                    reparent(o, prop)

    def wing_pivot(o, d, sign, b0=None, b1=None, hinge=None):
        bm = 0.5 * ((b0 if b0 is not None else d["b0"]) + (b1 if b1 is not None else d["b1"]))
        s_h = hinge(bm) if hinge else W.hinge_s(bm, d)
        zl, zu = W.surface_z(s_h, bm, "lower"), W.surface_z(s_h, bm, "upper")
        set_pivot(o, P(s_h, sign * bm, 0.5 * (zl + zu)))

    for sx, sign in (("L", 1), ("R", -1)):
        for nm, d in (("Aileron", S.AILERON), ("Flap", S.FLAP)):
            o = parts.get(f"{nm}_{sx}")
            if o is not None:
                wing_pivot(o, d, sign)
        ail = parts.get(f"Aileron_{sx}")
        bpy.context.view_layer.update()
        for k, (b0, b1) in enumerate(S.AILERON_TABS):
            o = parts.get(f"AileronTab{k}_{sx}")
            if o is None:
                continue
            wing_pivot(o, S.AILERON, sign, b0, b1, lambda b: W.planform(b)[1] - S.AILERON_TAB_CHORD)
            if ail is not None:
                reparent(o, ail)
        el = parts.get(f"Elevator_{sx}")
        if el is not None:
            bm = 0.5 * (S.ELEVATOR["b0"] + S.ELEVATOR["b1"])
            set_pivot(el, P(float(S.TP_HINGE(bm)), sign * bm, S.TAILPLANE["z"]))
            bpy.context.view_layer.update()
            for k, (b0, b1) in enumerate(S.ELEVATOR_TABS):
                o = parts.get(f"ElevatorTab{k}_{sx}")
                if o is None:
                    continue
                bt = 0.5 * (b0 + b1)
                set_pivot(o, P(A.tp_planform(bt)[1] - S.ELEVATOR_TAB_CHORD, sign * bt, S.TAILPLANE["z"]))
                reparent(o, el)
    rud = parts.get("Rudder")
    if rud is not None:
        zm = 0.5 * (S.RUDDER["z_bottom"] + S.FIN["z_top"])
        set_pivot(rud, P(A.rudder_hinge(zm), 0.0, zm))
        bpy.context.view_layer.update()
        for k, (z0, z1) in enumerate(S.RUDDER_TABS):
            o = parts.get(f"RudderTab{k}")
            if o is None:
                continue
            zt = 0.5 * (z0 + z1)
            set_pivot(o, P(A.fin_span(zt)[1] - S.RUDDER_TAB_CHORD, 0.0, zt))
            reparent(o, rud)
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
                              export_image_format="AUTO", export_image_quality=92)
    log("wrote", os.path.relpath(path, ROOT), f"{os.path.getsize(path) / 1e6:.1f} MB")


LOD1_SKIP = ("Cylinder_", "Harness_", "Baffle_", "Crankcase_")


def lod1_filter(ob):
    """LOD1 drops the flight-deck interior and the engine internals."""
    if ob.name.startswith(LOD1_SKIP):
        return False
    return not any(c.name == "H4_Interior" for c in ob.users_collection)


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

ENGINE_PARTS = ("Nacelle_", "Cowl_", "CowlFlaps_", "Chin_", "Exhaust_", "Crankcase_", "Baffle_")

PRINT_GROUPS = {
    # hull with the fin and the tailplanes in one piece (glazing printed as
    # shallow recesses)
    "hull": (("Hull", "Fin", "Tailplane_", "Hawse_"), None),
    # flight-deck cab with the observation hatch: a separate part whose
    # underside follows the hull roof
    "cab": (("Cab", "ObsHatch"), "hull"),
    # each wing half with its four engines, cowlings, chin fairings and flap
    # hinge fairings; the root is trimmed to the hull side
    "wing_L": (("Wing_", "FlapFairing_") + ENGINE_PARTS, "hull", "L"),
    "wing_R": (("Wing_", "FlapFairing_") + ENGINE_PARTS, "hull", "R"),
    # wing-tip floats with their pylons
    "floats": (("Float_", "FloatPylon_"), None),
    # one propeller (four blades + spinner); print eight
    "props": (("Blade_E1_L", "Spinner_E1_L"), None),
}

# masts, aerials, wipers, cylinders and ignition harness are too fine to print
# (a cylinder is about 0.6 mm at 1/200)
PRINT_EXCLUDE = ("Mast_", "Aerial_", "Wiper_", "Cylinder_", "Harness_")
_SIDE = re.compile(r"_([LR])(_?\d+)?$")


def side_of(name):
    m = _SIDE.search(name)
    return m.group(1) if m else None


def clean_solid(ob, merge=2e-5, short=2e-4):
    """Weld vertices closer than `merge` (float32 STL coordinates of a
    340 mm part resolve about 4 micrometres full size) and collapse edges
    shorter than `short` (0.2 mm full size), so that the STL stays closed."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=merge)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=short)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=short)
    # vertices left on only two edges sit inside a doubled sliver face pair
    two = [v for v in bm.verts if len(v.link_edges) == 2]
    if two:
        bmesh.ops.dissolve_verts(bm, verts=two)
        bmesh.ops.triangulate(bm, faces=bm.faces)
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
    if others:
        mk.boolean(tgt, others, "UNION")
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
    for g, spec in PRINT_GROUPS.items():
        prefixes, trim = spec[0], spec[1]
        side = spec[2] if len(spec) > 2 else None
        objs = [o for k, o in parts.items() if k.startswith(prefixes) and not k.startswith(PRINT_EXCLUDE)
                and (side is None or side_of(k) == side)]
        used.update(o.name for o in objs)
        u = solid_union(objs, f"Print_{g}")
        for c in list(u.users_collection):
            c.objects.unlink(u)
        coll.objects.link(u)
        if trim:
            cutter = bl.duplicate(out[trim], f"trim_{g}")
            mk.boolean(u, [cutter], "DIFFERENCE")
        if g == "props":
            # propeller hub at the origin, axis along Z (spinner up)
            e = S.ENGINES[0]
            hub = Vector(P(E.stations(e)["prop"], e["b"], e["z"]))
            u.data.transform(Matrix.Rotation(-1.5707963, 4, "X") @ Matrix.Translation(-hub))
        if g == "floats":
            # the floats sit 70 m apart on the aircraft: print them side by
            # side, 2 m apart full size, so that they fit a printer bed
            vs = u.data.vertices
            dp = min(v.co.x for v in vs if v.co.x > 0) - 1.0
            ds = max(v.co.x for v in vs if v.co.x <= 0) + 1.0
            for v in vs:
                v.co.x -= dp if v.co.x > 0 else ds
        clean_solid(u)
        log(f"  {g}: {len(objs)} parts, {len(u.data.vertices)} verts, non-manifold edges {nonmanifold(u)}")
        out[g] = u
    rest = sorted(k for k in parts if k not in used and not k.startswith(("Blade_", "Spinner_"))
                  and not k.startswith(PRINT_EXCLUDE))
    if rest:
        log("  not printed:", ", ".join(rest))
    return out


def main(do_game=True, do_print=True):
    os.makedirs(OUT, exist_ok=True)
    if do_print:
        pp = print_parts()
        os.makedirs(os.path.join(OUT, "print"), exist_ok=True)
        for scale in SCALES:
            for g, ob in pp.items():
                export_stl(ob, os.path.join(OUT, "print", f"h4_1-{scale}_{g}.stl"), scale)
    if do_game:
        t = time.time()
        parts, cols, mats = B.build("game")
        log(f"game build {time.time() - t:.0f}s, {len(parts)} objects")
        F.paint(parts, TEX, 0.5, log=log)
        F.apply_materials(parts, TEX)
        root = rig(parts)
        os.makedirs(os.path.join(OUT, "game"), exist_ok=True)
        objs = [root] + list(root.children_recursive)
        export_glb(os.path.join(OUT, "game", "h4.glb"), objs)
        # LOD1: drop the flight-deck interior and engine internals, decimate the rest
        lod = bl.collection("H4_LOD1")
        lroot = bpy.data.objects.new("H4_LOD1", None)
        lod.objects.link(lroot)
        for o in objs[1:]:
            if o.type != "MESH" or not lod1_filter(o):
                continue
            c = decimate_copy(o, 0.35 if len(o.data.vertices) > 400 else 1.0, lod)
            mw = o.matrix_world.copy()
            c.parent = lroot
            c.matrix_world = mw
        export_glb(os.path.join(OUT, "game", "h4_lod1.glb"), [lroot] + list(lroot.children))
        for o in list(lod.objects):
            bpy.data.objects.remove(o)
        bpy.data.collections.remove(lod)
        import scene
        scene.setup()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "h4.blend"), relative_remap=True, compress=True)
        log("wrote models/h4/h4.blend")


if __name__ == "__main__":
    args = sys.argv[1:]
    main(do_game="--print" not in args, do_print="--game" not in args)
