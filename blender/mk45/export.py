"""Exports of the Mk 45: master .blend files and game glTF (LOD0/LOD1) for
both mounts.

  python3 blender/mk45/export.py            -> Mod 4 and Mod 2
  python3 blender/mk45/export.py mod4       -> one mount only

Output (models/mk45/):
  game/mk45_mod4.glb, game/mk45_mod4_lod1.glb   JMSDF Mod 4 (default)
  game/mk45_mod2.glb, game/mk45_mod2_lod1.glb   USN Mod 2
  mk45.blend (Mod 4), mk45_mod2.blend          masters with the display scene

The glTF keeps the pivots as nodes: Mk45 (root, on the mounting surface)
-> Train (rotates about Z) -> Elevation (on the trunnion axis, Z 2.159 m).
All materials are plain principled BSDF (base colour, roughness,
metallic), so they go to glTF PBR as they are; nothing to bake.
"""
import os
import sys
import time

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from lib import bl          # noqa: E402
import build as B           # noqa: E402
import spec as S            # noqa: E402

OUT = os.path.join(ROOT, "models", "mk45")
# variant -> (glb stem, .blend name); the first is the default of the site
TARGETS = {"mod4": ("mk45_mod4", "mk45.blend"), "mod2": ("mk45_mod2", "mk45_mod2.blend")}


def log(*a):
    print("[mk45]", *a, flush=True)


def export_glb(path, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True,
                              export_apply=True, export_yup=True, export_texcoords=True,
                              export_normals=True, export_materials="EXPORT")
    log("wrote", os.path.relpath(path, ROOT), f"{os.path.getsize(path) / 1e6:.2f} MB")


# LOD1: the exterior without the small fittings (hinges, latch, door hole,
# louver lips, tampion badge); the larger meshes decimated
LOD1_SKIP = ("DoorHinges_", "DoorHole_", "DoorLatch_", "TampionBadge", "CradleEndPlates", "CradleFitting")


def export_lod1(parts, pivots, path):
    lod = bl.collection("Mk45_LOD1")
    root = bpy.data.objects.new("Mk45_LOD1", None)
    lod.objects.link(root)
    for k, o in parts.items():
        if o.type != "MESH" or k.startswith(LOD1_SKIP):
            continue
        c = bl.duplicate(o, k + "_LOD1", lod)
        if len(o.data.vertices) > 400:
            m = c.modifiers.new("dec", "DECIMATE")
            m.ratio = 0.35
            bl.apply_modifiers(c)
        mw = o.matrix_world.copy()
        c.parent = root
        c.matrix_world = mw
    export_glb(path, [root] + list(root.children))
    tris = sum(len(c.data.polygons) for c in root.children)
    for o in list(lod.objects):
        me = o.data
        bpy.data.objects.remove(o)
        if me is not None and me.users == 0:
            bpy.data.meshes.remove(me)
    bpy.data.collections.remove(lod)
    return tris


def tri_count(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    n = 0
    for o in objs:
        if o.type == "MESH":
            me = o.evaluated_get(dg).to_mesh()
            me.calc_loop_triangles()
            n += len(me.loop_triangles)
            o.evaluated_get(dg).to_mesh_clear()
    return n


def export_variant(variant):
    stem, blend = TARGETS[variant]
    t = time.time()
    parts, cols, mats, pivots = B.build(variant)
    log(f"{variant}: built {len(parts)} parts in {time.time() - t:.1f} s")
    game = os.path.join(OUT, "game")
    os.makedirs(game, exist_ok=True)
    root = pivots["root"]
    objs = [root] + list(root.children_recursive)
    export_glb(os.path.join(game, f"{stem}.glb"), objs)
    lod0 = tri_count(objs)
    lod1 = export_lod1(parts, pivots, os.path.join(game, f"{stem}_lod1.glb"))
    log(f"{variant}: LOD0 {lod0} triangles, LOD1 about {lod1} faces")
    import scene
    scene.setup()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, blend), relative_remap=True, compress=True)
    log("wrote", os.path.relpath(os.path.join(OUT, blend), ROOT))


if __name__ == "__main__":
    wanted = [a for a in sys.argv[1:] if a in S.VARIANTS] or list(TARGETS)
    for v in wanted:
        export_variant(v)
