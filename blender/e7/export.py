"""Export of the E7 / W7 leading car.

  python3 blender/e7/export.py             both liveries and the master file
  python3 blender/e7/export.py e7 | w7     one livery

Output (models/e7/):
  game/e7_e7.glb, game/e7_w7.glb           LOD0: exterior, bogies, interior
  game/e7_e7_lod1.glb, game/e7_w7_lod1.glb LOD1: exterior only
  e7.blend                                 master (E7) with the display scene

All materials are plain principled BSDF; dust and contact shadow are one
baked grayscale image multiplied with the paint colours.
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
ROOT = os.path.dirname(os.path.dirname(HERE))

import bpy          # noqa: E402

import build as B   # noqa: E402
import spec as S    # noqa: E402
from lib import bl  # noqa: E402

OUT = os.path.join(ROOT, "models", "e7")
# LOD1: exterior objects and the share of triangles they keep.  The body and
# the panes stay whole: collapsing edges breaks the borders of the livery.
LOD1 = {"Body": 1.0, "Fittings": 0.45, "Glass": 1.0, "Decals": 1.0}
LOD1_BOGIE = 0.10


def log(*a):
    print("[e7]", *a, flush=True)


def export_glb(path, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=False, export_yup=True,
                              export_texcoords=True, export_normals=True, export_materials="EXPORT", export_image_format="AUTO",
                              export_extras=False)
    log("wrote", os.path.relpath(path, ROOT), f"{os.path.getsize(path) / 1e6:.2f} MB,", B.tri_count(objs), "triangles")


def smooth_by_angle(ob):
    bl.shade(ob, 32)


def export_lod1(objs, path):
    coll = bl.collection("E7_LOD1")
    root = bpy.data.objects.new("E7_LOD1", None)
    coll.objects.link(root)
    bogie = []
    for name, o in objs.items():
        src = [o] + list(o.children_recursive) if o.get("bogie_type") else [o]
        if not o.get("bogie_type") and name not in LOD1:
            continue
        for q in src:
            if q.type != "MESH":
                continue
            c = q.copy()
            c.data = q.data.copy()
            coll.objects.link(c)
            c.parent = None
            c.matrix_world = q.matrix_world.copy()
            c.name = q.name + "_L1"
            if len(src) > 1 or o.get("bogie_type"):
                bogie.append(c)
                continue
            r = LOD1[name]
            if r < 1:
                m = c.modifiers.new("dec", "DECIMATE")
                m.ratio = r
                m.delimit = {"MATERIAL"}
                m.use_collapse_triangulate = True
                bl.apply_modifiers(c)
            bl.parent(c, root)
    if bogie:
        b = bl.join(bogie, "Bogies_L1")
        m = b.modifiers.new("dec", "DECIMATE")
        m.ratio = LOD1_BOGIE
        bl.apply_modifiers(b)
        smooth_by_angle(b)
        bl.parent(b, root)
    export_glb(path, [root] + list(root.children_recursive))
    for o in list(coll.objects):
        bpy.data.objects.remove(o)


def export_variant(v, master):
    t = time.time()
    root, objs, _mats = B.build(v)
    log(f"{v}: built {len(objs)} parts in {time.time() - t:.1f} s")
    game = os.path.join(OUT, "game")
    os.makedirs(game, exist_ok=True)
    export_glb(os.path.join(game, f"e7_{v}.glb"), [root] + list(root.children_recursive))
    export_lod1(objs, os.path.join(game, f"e7_{v}_lod1.glb"))
    if master:
        import scene
        scene.setup()
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "e7.blend"), compress=True)
        log("wrote models/e7/e7.blend", f"{os.path.getsize(os.path.join(OUT, 'e7.blend')) / 1e6:.2f} MB")


if __name__ == "__main__":
    for v in [a for a in sys.argv[1:] if a in S.VARIANTS] or list(S.VARIANTS):
        export_variant(v, master=v == "e7")
