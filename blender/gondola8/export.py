"""Exports of the 8-seat gondola: game glTF (LOD0/LOD1) for each paint and
the master .blend (red) with the display scene.

  python3 blender/gondola8/export.py            -> all paints
  python3 blender/gondola8/export.py blue       -> one paint only

Output (models/gondola8/):
  game/gondola8_<paint>.glb        LOD0 (red is the default of the site)
  game/gondola8_<paint>_lod1.glb   LOD1: coarser corners and tubes, flat
                                   glass, no small fittings
  gondola8.blend                   master (red) with sky, sun and cameras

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

OUT = os.path.join(ROOT, "models", "gondola8")
DEFAULT = "red"
BLEND = "gondola8.blend"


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


if __name__ == "__main__":
    bpy.context.preferences.filepaths.save_version = 0
    wanted = [a for a in sys.argv[1:] if a in S.VARIANTS] or list(S.VARIANTS)
    stats = {}
    for v in wanted:
        export_variant(v, stats)
    path = os.path.join(OUT, "stats.json")
    old = json.load(open(path)) if os.path.exists(path) else {}
    old.update(stats)
    with open(path, "w") as f:
        json.dump(dict(sorted(old.items())), f, indent=2)
        f.write("\n")
