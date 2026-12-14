"""Exports of the Lun: master .blend, game glTF (two finishes, LOD0/LOD1) and
print STLs.

  python3 blender/lun/export.py            -> everything into models/lun/
  python3 blender/lun/export.py --print    -> STL only
  python3 blender/lun/export.py --game     -> textures, GLB and .blend only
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
import glbtex               # noqa: E402
import spec as S            # noqa: E402
import mk                   # noqa: E402
from geom import P, S0      # noqa: E402

OUT = os.path.join(ROOT, "models", "lun")
TEX = os.path.join(OUT, "textures")
SCALES = (144, 200)
# (scheme, glb stem): the first is the default variant of the site
FINISHES = (("derbent", "lun"), ("kaspiysk", "lun_kaspiysk"))


def log(*a):
    print("[lun]", *a, flush=True)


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


def empty(name, coll, loc, parent):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "ARROWS"
    e.empty_display_size = 0.8
    coll.objects.link(e)
    e.location = loc
    e.parent = parent
    return e


def rig(parts):
    """Pivots: flap segments on their hinge lines, rudders and elevators on
    theirs, the launch containers on their rear pivots, the gun mounts on
    their centres (guns as children); an empty at each fan (spinner, guide
    struts and fan blades as children) for spinning the engines."""
    import engine as E
    import tail as A
    import wing as W
    import launcher as L
    root = bpy.data.objects.new("Lun", None)
    bpy.data.collections["Lun"].objects.link(root)
    bpy.context.view_layer.update()
    for sign, sx in ((1, "L"), (-1, "R")):
        for k, b in enumerate(S.ENG_B, 1):
            e = empty(f"Fan_{k}_{sx}_Axis", bpy.data.collections["Lun_Engines"], P(S.ENG_S_FAN, sign * b, S.ENG_AXIS_Z),
                      root)
            bpy.context.view_layer.update()
            for nm in (f"Spinner_{k}_{sx}", f"Fan_{k}_{sx}"):
                o = parts.get(nm)
                if o is not None:
                    reparent(o, e)
        for k in range(len(S.FLAP_B) - 1):
            o = parts.get(f"Flap_{k + 1}_{sx}")
            if o is not None:
                a, b = W.hinge_axis(sign, S.FLAP_B[k], S.FLAP_B[k + 1])
                set_pivot(o, 0.5 * (a + b))
        for k in range(len(S.ELEVATOR_B) - 1):
            o = parts.get(f"Elevator_{k + 1}_{sx}")
            if o is not None:
                bm = 0.5 * (S.ELEVATOR_B[k] + S.ELEVATOR_B[k + 1])
                set_pivot(o, P(A.tp_hinge(bm), sign * bm, S.TAILPLANE["z"]))
        for k in range(3):
            o = parts.get(f"Launcher_{k + 1}_{sx}")
            if o is not None:
                rear, d, front = L.axis(k, sign)
                set_pivot(o, rear)
                bpy.context.view_layer.update()
                for nm in (f"LauncherBands_{k + 1}_{sx}",):
                    c = parts.get(nm)
                    if c is not None:
                        reparent(c, o)
    for nm, (z0, z1) in (("Rudder_Lower", (S.RUDDER["z0"], S.RUDDER["z_split"])),
                         ("Rudder_Upper", (S.RUDDER["z_split"], S.RUDDER["z1"]))):
        o = parts.get(nm)
        if o is not None:
            zm = 0.5 * (z0 + z1)
            set_pivot(o, P(A.rudder_hinge(zm), 0.0, zm))
    for where, T in (("Fwd", S.FWD_TURRET), ("Tail", S.TAIL_TURRET)):
        t = parts.get(f"Turret_{where}")
        g = parts.get(f"Guns_{where}")
        c = P(T["s"], 0.0, T["z"])
        if t is not None:
            set_pivot(t, c)
            if g is not None:
                set_pivot(g, c)
                bpy.context.view_layer.update()
                reparent(g, t)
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


LOD1_SKIP = ("Fan_", "IGV_", "FODGuard_", "Handrail_", "PortholeRim_", "WindscreenFrame_", "CockpitSideFrame_",
             "Cleat_")


def lod1_filter(ob):
    """LOD1 drops the flight-deck interior, fan blades, guide struts, the
    FOD guard, handrails and the small rims."""
    if ob.name.startswith(LOD1_SKIP):
        return False
    return not any(c.name == "Lun_Interior" for c in ob.users_collection)


def decimate_copy(ob, ratio, coll):
    c = bl.duplicate(ob, ob.name + "_LOD1", coll)
    if ratio < 1.0:
        m = c.modifiers.new("dec", "DECIMATE")
        m.ratio = ratio
        bl.apply_modifiers(c)
    return c


def export_lod1(objs, path):
    lod = bl.collection("Lun_LOD1")
    lroot = bpy.data.objects.new("Lun_LOD1", None)
    lod.objects.link(lroot)
    for o in objs:
        if o.type != "MESH" or not lod1_filter(o):
            continue
        c = decimate_copy(o, 0.35 if len(o.data.vertices) > 400 else 1.0, lod)
        mw = o.matrix_world.copy()
        c.parent = lroot
        c.matrix_world = mw
    export_glb(path, [lroot] + list(lroot.children))
    for o in list(lod.objects):
        me = o.data
        bpy.data.objects.remove(o)
        if me is not None and me.users == 0:
            bpy.data.meshes.remove(me)
    bpy.data.collections.remove(lod)


# ---------------------------------------------------------------------------
# print export
# ---------------------------------------------------------------------------

PRINT_GROUPS = {
    # hull with the spray lips, the hydro-ski, the forward gun stand, the
    # launcher cradles, the roof hatch fairing and the tail gunner's cabin with
    # its mount, guns and shelf
    "hull": (("Hull", "SprayLip_", "Hydroski", "GunStand_", "LauncherCradle_", "RoofHatch", "TailCabin",
              "TailShelf", "TailBlister_", "Turret_Tail", "Guns_Tail", "Cleat_"), None),
    # the cockpit roof with the windscreen: a separate part cut out of the hull
    "cockpit": (("Cockpit",), None),
    # the forward gunner's cabin with the ball mount and the twin guns
    "gun_fwd": (("GunnerCabin_", "Turret_Fwd", "Guns_Fwd"), None),
    # fin, dorsal fillet, rudders, tailplane, elevators and the radar pods
    "tail": (("Fin", "Dorsal", "Rudder_", "Tailplane_", "Elevator_", "Pod_", "FinTipFairing", "Aerial_PodTop"),
             "hull"),
    # each wing half with its end-plate float (flaps in one piece with it)
    "wing_L": (("Wing_", "Endplate_", "Flap_", "FlapBracket_"), "hull", "L"),
    "wing_R": (("Wing_", "Endplate_", "Flap_", "FlapBracket_"), "hull", "R"),
    # each half of the engine block: the pylon with four nacelles, spinners
    # and exhaust plugs
    "engines_L": (("EnginePylon_", "Nacelle_", "Spinner_", "Plug_"), "hull", "L"),
    "engines_R": (("EnginePylon_", "Nacelle_", "Spinner_", "Plug_"), "hull", "R"),
    # the six launch containers with their bands and jacks
    "launchers": (("Launcher_", "LauncherBands_", "LauncherRam_"), "hull"),
}

# aerials, handrails and the nose antenna frame are too fine to print
PRINT_EXCLUDE = ("NoseAerial", "Aerial_0", "Aerial_1", "Aerial_2", "Handrail_")
_SIDE = re.compile(r"_([LR])(_?\d+)?$")


def side_of(name):
    m = _SIDE.search(name)
    return m.group(1) if m else None


def clean_solid(ob, merge=2e-5, short=2e-4):
    """Weld vertices closer than `merge` and collapse edges shorter than
    `short` (0.2 mm full size), so that the STL stays closed.  If the clean
    opens the mesh (thin slivers where two parts meet), the union result is
    kept as it was."""
    before = nonmanifold(ob)
    keep = ob.data.copy()
    _clean(ob, merge, short)
    if nonmanifold(ob) > before:
        old = ob.data
        ob.data = keep
        bpy.data.meshes.remove(old)
    else:
        bpy.data.meshes.remove(keep)


def _clean(ob, merge, short):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=merge)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=short)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=short)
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
    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True, global_scale=1000.0 / scale,
                          apply_modifiers=True, ascii_format=False)
    log("wrote", os.path.relpath(path, ROOT), f"{os.path.getsize(path) / 1e6:.1f} MB")


def print_parts():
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
                and (side is None or side_of(k) == side) and not k.endswith("_Glass")]
        used.update(o.name for o in objs)
        u = solid_union(objs, f"Print_{g}")
        for c in list(u.users_collection):
            c.objects.unlink(u)
        coll.objects.link(u)
        if trim:
            cutter = bl.duplicate(out[trim], f"trim_{g}")
            mk.boolean(u, [cutter], "DIFFERENCE")
        clean_solid(u)
        log(f"  {g}: {len(objs)} parts, {len(u.data.vertices)} verts, non-manifold edges {nonmanifold(u)}")
        out[g] = u
    rest = sorted(k for k in parts if k not in used and not k.startswith(PRINT_EXCLUDE) and not k.endswith("_Glass"))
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
                export_stl(ob, os.path.join(OUT, "print", f"lun_1-{scale}_{g}.stl"), scale)
    if do_game:
        t = time.time()
        parts, cols, mats = B.build("game")
        log(f"game build {time.time() - t:.0f}s, {len(parts)} objects")
        root = None
        for i, (scheme, stem) in enumerate(FINISHES):
            texdir = os.path.join(TEX, scheme)
            if i == 0:
                F.paint(parts, texdir, scheme, log=log)     # lays out the atlases
            else:
                F.repaint(parts, texdir, scheme, log=log)
            F.apply_materials(parts, texdir, scheme)
            if root is None:
                root = rig(parts)
            os.makedirs(os.path.join(OUT, "game"), exist_ok=True)
            objs = [root] + list(root.children_recursive)
            for path, lod1 in ((os.path.join(OUT, "game", f"{stem}.glb"), False),
                               (os.path.join(OUT, "game", f"{stem}_lod1.glb"), True)):
                if lod1:
                    export_lod1(objs[1:], path)
                else:
                    export_glb(path, objs)
                # base colour as JPEG, half-size images in LOD1
                glbtex.compact(path, 0.5 if lod1 else 1.0)
                log("  compacted", os.path.basename(path), f"{os.path.getsize(path) / 1e6:.1f} MB")
        # the master file keeps the default finish
        F.apply_materials(parts, os.path.join(TEX, FINISHES[0][0]), FINISHES[0][0])
        import scene
        scene.setup()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "lun.blend"), relative_remap=True, compress=True)
        log("wrote models/lun/lun.blend")


if __name__ == "__main__":
    args = sys.argv[1:]
    main(do_game="--print" not in args, do_print="--game" not in args)
