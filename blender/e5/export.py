"""E5 系・E6 系のフル編成の書き出し。

  python3 blender/e5/export.py                全部（下の 2 つを順に別の Python で実行する。E6 系は blender/e6/export.py）
  python3 blender/e5/export.py lod0 | lod1    1 ファイルだけ（この Python の中で実行する）

出力（models/<形式>/）:
  game/<形式>_<塗装>.glb        LOD0: 全車両の外装・台車・室内
  game/<形式>_<塗装>_lod1.glb   LOD1: 外装だけの軽量版
  <形式>.blend                  編集用マスター（表示用の場面つき）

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
import spec as S     # noqa: E402

OUT = os.environ.get("E5_OUT", os.path.join(ROOT, "models", S.ID))
VARIANTS, LODS = tuple(S.VARIANTS), ("lod0", "lod1")
MASTER = S.DEFAULT


def log(*a):
    print(f"[{S.ID}]", *a, flush=True)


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
    export_glb(os.path.join(OUT, "game", f"{S.ID}_{v}{'' if lod == 'lod0' else '_lod1'}.glb"), [t.root] + list(t.root.children_recursive))
    if (v, lod) == (MASTER, "lod0"):
        import scene
        scene.setup(v)
        bpy.ops.file.pack_all()
        path = os.path.join(OUT, S.ID + ".blend")
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
        log(f"wrote {S.ID}.blend", f"{os.path.getsize(path) / 1e6:.2f} MB")


def main(args):
    vs, ls = [v for v in VARIANTS if v in args] or list(VARIANTS), [x for x in LODS if x in args] or list(LODS)
    os.makedirs(os.path.join(OUT, "game"), exist_ok=True)
    if len(vs) == 1 and len(ls) == 1:
        export_one(vs[0], ls[0])
    else:                                                  # 画像は lod0 が描き、lod1 が使い回すので、塗装ごとに順番に実行する
        for v in vs:
            for x in ls:
                if subprocess.call([sys.executable, sys.argv[0], v, x]):
                    sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
