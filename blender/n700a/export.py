"""N700A（783 形）の書き出し。

  python3 blender/n700a/export.py                   2 塗装と編集用マスター
  python3 blender/n700a/export.py g | x             片方だけ

出力（models/n700a/）:
  game/n700a_<塗装>.glb        LOD0: 外装・台車・室内
  game/n700a_<塗装>_lod1.glb   LOD1: 外装だけの軽量版
  n700a.blend                  編集用マスター（1000 番台、表示用の場面つき）

マテリアルはすべて Principled BSDF。汚れと影は 1 枚のグレースケール画像にベイクして、塗装色に掛ける。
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

OUT = os.path.join(ROOT, "models", "n700a")
MASTER = B.DEFAULT
LOD1_KEEP = {"Fittings": .40, "Decals": 1.0}         # 残す三角形の割合。車体とガラスは粗い格子で作り直す
LOD1_BOGIE = .10


def log(*a):
    print("[n700a]", *a, flush=True)


def export_glb(path, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=False, export_yup=True,
                              export_texcoords=True, export_normals=True, export_materials="EXPORT", export_image_format="AUTO",
                              export_extras=False)
    log("wrote", os.path.relpath(path, ROOT), f"{os.path.getsize(path) / 1e6:.2f} MB,", B.tri_count(objs), "triangles")


def export_lod1(variant, objs, mats, path):
    coll = bl.collection("N700A_LOD1")
    root = bpy.data.objects.new("N700A_LOD1", None)
    coll.objects.link(root)
    _, sk, gl = B.skin(variant, 2.0)
    for o in (sk.to_object("Body_L1", coll, mats), gl.to_object("Glass_L1", coll, mats)):
        bl.parent(o, root)

    def copy(q):
        c = q.copy()
        c.data = q.data.copy()
        coll.objects.link(c)
        c.parent = None
        c.matrix_world = q.matrix_world.copy()
        c.name = q.name + "_L1"
        return c

    def decimate(o, ratio, keep_mat):
        m = o.modifiers.new("dec", "DECIMATE")
        m.ratio = ratio
        if keep_mat:
            m.delimit = {"MATERIAL"}
        m.use_collapse_triangulate = True
        bl.apply_modifiers(o)
    bogie = []
    for name, o in objs.items():
        if o.get("bogie_type"):
            bogie += [copy(q) for q in [o] + list(o.children_recursive) if q.type == "MESH"]
        elif name in LOD1_KEEP:
            c = copy(o)
            if LOD1_KEEP[name] < 1:
                decimate(c, LOD1_KEEP[name], True)
            bl.parent(c, root)
    j = bl.join(bogie, "Bogies_L1")
    decimate(j, LOD1_BOGIE, False)
    bl.shade(j, 32)
    bl.parent(j, root)
    export_glb(path, [root] + list(root.children_recursive))
    for o in list(coll.objects):
        bpy.data.objects.remove(o)


def export_variant(v):
    t = time.time()
    root, objs, mats = B.build(v)
    log(f"{v}: built {len(objs)} parts in {time.time() - t:.1f} s")
    game = os.path.join(OUT, "game")
    os.makedirs(game, exist_ok=True)
    export_glb(os.path.join(game, f"n700a_{v}.glb"), [root] + list(root.children_recursive))
    export_lod1(v, objs, mats, os.path.join(game, f"n700a_{v}_lod1.glb"))
    if v == MASTER:
        import scene
        scene.setup()
        bpy.ops.file.pack_all()
        path = os.path.join(OUT, "n700a.blend")
        bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
        log("wrote models/n700a/n700a.blend", f"{os.path.getsize(path) / 1e6:.2f} MB")


if __name__ == "__main__":
    for v in [a for a in sys.argv[1:] if a in S.VARIANTS] or list(S.VARIANTS):
        export_variant(v)
