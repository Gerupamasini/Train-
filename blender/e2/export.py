"""E2 系 0 番台のフル編成の書き出し。

  python3 blender/e2/export.py                  全部（下の 4 つを順に別の Python で実行する）
  python3 blender/e2/export.py n | j            片方の編成だけ
  python3 blender/e2/export.py n lod0 | lod1    1 ファイルだけ（この Python の中で実行する）

出力（models/e2/）:
  game/e2_<塗装>.glb        LOD0: 全車両の外装・台車・室内（n = N 編成 8 両、j = J 編成 10 両）
  game/e2_<塗装>_lod1.glb   LOD1: 外装だけの軽量版
  e2.blend                  編集用マスター（N 編成、表示用の場面つき）

マテリアルはすべて Principled BSDF。汚れと影は 1 枚の画像にベイクして、塗装色に掛ける。
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.environ.get("E2_OUT", os.path.join(ROOT, "models", "e2"))
VARIANTS, LODS = ("n", "j"), ("lod0", "lod1")
MASTER = "n"


def log(*a):
    print("[e2]", *a, flush=True)


def export_glb(path, objs):
    import bpy
    import build as B
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=False, export_yup=True,
                              export_texcoords=True, export_normals=True, export_materials="EXPORT", export_image_format="AUTO",
                              export_extras=False)
    tri, draws = B.stats(objs)
    log("wrote", os.path.basename(path), f"{os.path.getsize(path) / 1e6:.2f} MB, {tri} triangles, {draws} draws")


def export_one(v, lod):
    import bpy
    import build as B
    t0 = time.time()
    t, _m, _sh = (B.build if lod == "lod0" else B.build_light)(v, reuse=lod == "lod1")
    log(f"{v} {lod}: built in {time.time() - t0:.0f} s")
    export_glb(os.path.join(OUT, "game", f"e2_{v}{'' if lod == 'lod0' else '_lod1'}.glb"), [t.root] + list(t.root.children_recursive))
    if (v, lod) == (MASTER, "lod0"):
        import scene
        scene.setup(v)
        bpy.ops.file.pack_all()
        path = os.path.join(OUT, "e2.blend")
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
        log("wrote e2.blend", f"{os.path.getsize(path) / 1e6:.2f} MB")


if __name__ == "__main__":
    args = sys.argv[1:]
    vs, ls = [v for v in VARIANTS if v in args] or list(VARIANTS), [x for x in LODS if x in args] or list(LODS)
    os.makedirs(os.path.join(OUT, "game"), exist_ok=True)
    if len(vs) == 1 and len(ls) == 1:
        export_one(vs[0], ls[0])
    else:                                                  # 画像は lod0 が描き、lod1 が使い回すので、塗装ごとに順番に実行する
        for v in vs:
            for x in ls:
                if subprocess.call([sys.executable, __file__, v, x]):
                    sys.exit(1)
