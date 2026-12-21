"""Exports of the 8-seat gondola: game glTF (LOD0/LOD1) for each paint and
the master .blend (red) with the display scene.

  python3 blender/gondola8/export.py            -> all paints and the print STL
  python3 blender/gondola8/export.py blue       -> one paint only
  python3 blender/gondola8/export.py --print    -> print STL only
  python3 blender/gondola8/export.py --game     -> glTF only

Output (models/gondola8/):
  game/gondola8_<paint>.glb        LOD0 (red is the default of the site)
  game/gondola8_<paint>_lod1.glb   LOD1: coarser corners and tubes, flat
                                   glass, no small fittings
  gondola8.blend                   master (red) with sky, sun and cameras
  print/gondola8_1-200_onepiece.stl  1/200 print (mm), one closed solid,
                                   printed upright without supports
                                   (spec.PRINT: 0.4 mm nozzle)
  print/print_check.json           printability check of the STL (verify.py)
  game/gondola8_print200.glb       the print shape at full size, for the viewer

The glTF keeps the pivots as nodes: Gondola8 (root, on the rope axis) ->
Swing (hanger pivot; hanger and cabin).  All materials are plain
principled BSDF (base colour, roughness, metallic), so they go to glTF PBR
as they are; nothing to bake.
"""
import json
import os
import sys
import time

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import build as B           # noqa: E402
import spec as S            # noqa: E402

from lib import bl          # noqa: E402

OUT = os.path.join(ROOT, "models", "gondola8")
DEFAULT = "red"
BLEND = "gondola8.blend"
PRINT_STL = os.path.join(OUT, "print", f"gondola8_1-{S.PRINT['scale']}_onepiece.stl")


def log(*a):
    print("[gondola8]", *a, flush=True)


def export_glb(path, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True,
                              export_apply=True, export_yup=True, export_texcoords=True,
                              export_normals=True, export_materials="EXPORT",
                              export_cameras=False, export_lights=False)
    log("wrote", os.path.relpath(path, ROOT), f"{os.path.getsize(path) / 1e3:.0f} kB")


def tri_count(objs):
    n = 0
    for o in objs:
        if o.type == "MESH":
            o.data.calc_loop_triangles()
            n += len(o.data.loop_triangles)
    return n


def export_variant(variant, stats):
    game = os.path.join(OUT, "game")
    os.makedirs(game, exist_ok=True)
    for lite in (False, True):
        t = time.time()
        parts, cols, mats, pivots = B.build(variant, lite=lite)
        open_edges = sum(B.check_closed(parts).values())
        if open_edges:
            raise SystemExit(f"{variant} lite={lite}: {open_edges} open edges (must be solid)")
        root = pivots["root"]
        objs = [root] + list(root.children_recursive)
        stem = f"gondola8_{variant}" + ("_lod1" if lite else "")
        export_glb(os.path.join(game, stem + ".glb"), objs)
        stats[stem] = {"objects": len(parts), "triangles": tri_count(objs), "open_edges": open_edges,
                       "bytes": os.path.getsize(os.path.join(game, stem + ".glb"))}
        log(f"{stem}: {len(parts)} parts, {stats[stem]['triangles']} triangles, {time.time() - t:.1f} s")
        if variant == DEFAULT and not lite:
            import scene
            scene.setup()
            bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, BLEND), relative_remap=True,
                                        compress=True)
            log("wrote", os.path.relpath(os.path.join(OUT, BLEND), ROOT))


def print_solid():
    """Build the print version and union every part into one closed solid
    (light gray, in the rope frame at full size)."""
    parts, cols, mats, pivots = B.build(DEFAULT, printing=True)
    base = parts["CabinBody"]
    others = [o for k, o in parts.items() if o is not base]
    bl.boolean(base, others, op="UNION", solver="MANIFOLD")
    base.name = base.data.name = "Gondola8_Print"
    open_edges = B.check_closed({"print": base})["print"]
    if open_edges:
        raise SystemExit(f"print: {open_edges} open edges after the union")
    gray = bl.principled("G8_PrintGray", (205, 205, 200), 0.6, 0.0, srgb=True)
    bl.set_material(base, gray)
    bl.shade(base, 35.0)
    return base, pivots


def export_print(stats):
    """glTF preview of the print shape at full size (rope frame), then the
    STL in millimetres with the bottom of the cabin on Z = 0."""
    from mathutils import Matrix
    t = time.time()
    base, pivots = print_solid()
    root = pivots["root"]
    glb = os.path.join(OUT, "game", f"gondola8_print{S.PRINT['scale']}.glb")
    export_glb(glb, [root] + list(root.children_recursive))
    stats[os.path.basename(glb)[:-4]] = {"objects": 1, "triangles": tri_count([base]), "open_edges": 0,
                                         "bytes": os.path.getsize(glb)}
    # STL: bottom of the cabin on the bed
    bpy.context.view_layer.update()
    mw = base.matrix_world.copy()
    zmin = min((mw @ v.co).z for v in base.data.vertices)
    base.parent = None
    base.matrix_world = mw
    bl.transform_mesh(base, mw)
    base.matrix_world = Matrix.Identity(4)
    bl.translate(base, (0.0, 0.0, -zmin))
    os.makedirs(os.path.dirname(PRINT_STL), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    base.select_set(True)
    bpy.context.view_layer.objects.active = base
    bpy.ops.wm.stl_export(filepath=PRINT_STL, export_selected_objects=True,
                          global_scale=1000.0 / S.PRINT["scale"], apply_modifiers=True, ascii_format=False)
    log("wrote", os.path.relpath(PRINT_STL, ROOT), f"{os.path.getsize(PRINT_STL) / 1e3:.0f} kB",
        f"{time.time() - t:.1f} s")
    import verify
    rep = verify.check(PRINT_STL)
    log(f"print: {rep['size_mm']} mm, open edges {rep['non_manifold_edges']}, "
        f"overhang > {rep['overhang_limit_deg']} deg {rep['overhang_area_mm2']} mm2, "
        f"thinnest {rep['min_thickness_mm']} mm, thinner than {rep['thin_limit_mm']} mm "
        f"{rep['thin_area_mm2']} mm2")


if __name__ == "__main__":
    bpy.context.preferences.filepaths.save_version = 0
    args = sys.argv[1:]
    wanted = [a for a in args if a in S.VARIANTS] or list(S.VARIANTS)
    stats = {}
    if "--print" not in args:
        for v in wanted:
            export_variant(v, stats)
    if "--game" not in args:
        export_print(stats)
    path = os.path.join(OUT, "stats.json")
    old = json.load(open(path)) if os.path.exists(path) else {}
    old.update(stats)
    with open(path, "w") as f:
        json.dump(dict(sorted(old.items())), f, indent=2)
        f.write("\n")
