"""115 系 N 編成（3 両、新潟色 4 種）の書き出し。

  python3 blender/ec115/export.py                      全部（下の 8 つを、CPU の数だけ同時に実行する）
  python3 blender/ec115/export.py niigata2             1 塗装だけ
  python3 blender/ec115/export.py niigata2 lod1        1 ファイルだけ（この Python の中で実行する）

出力（models/ec115/）:
  game/ec115_<塗装>.glb        LOD0: 3 両の外装・台車・床下・客室・運転台
  game/ec115_<塗装>_lod1.glb   LOD1: 外装だけの軽量版
  ec115.blend                  編集用マスター（2 次新潟色、表示用の場面つき）

マテリアルはすべて Principled BSDF。汚れは画像にベイクして、塗装色に掛ける。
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
OUT = os.path.join(ROOT, "models", "ec115")
VARIANTS, LODS = ("niigata1", "niigata2", "niigata3", "natsukashi"), ("lod0", "lod1")
MASTER = "niigata2"


def log(*a):
    print("[ec115]", *a, flush=True)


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
    log("wrote", os.path.relpath(path, ROOT), f"{os.path.getsize(path) / 1e6:.2f} MB, {tri} triangles, {draws} draws")


def export_one(v, lod):
    import bpy
    import build as B
    t0 = time.time()
    t = (B.build if lod == "lod0" else B.build_light)(v, reuse=True)
    log(f"{v} {lod}: built in {time.time() - t0:.0f} s")
    export_glb(os.path.join(OUT, "game", f"ec115_{v}{'' if lod == 'lod0' else '_lod1'}.glb"), [t.root] + list(t.root.children_recursive))
    if (v, lod) == (MASTER, "lod0"):
        import scene
        scene.setup()
        bpy.ops.file.pack_all()
        path = os.path.join(OUT, "ec115.blend")
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
        log("wrote models/ec115/ec115.blend", f"{os.path.getsize(path) / 1e6:.2f} MB")


def make_textures(vs):
    """画像を先に書く。塗装によらないものは 1 回だけ"""
    import textures
    from build import TEX
    for i, v in enumerate(vs):
        if i:
            textures.mark_atlas(v).save(os.path.join(TEX, f"ec115_{v}_mark.png"))
            textures.dest(v).save(os.path.join(TEX, f"ec115_{v}_dest.png"))
        else:
            textures.write(v, TEX)
    log("wrote", os.path.relpath(TEX, ROOT))


def run(jobs):
    """(塗装, LOD) を、CPU の数だけ同時に別の Python で書き出す。失敗した数を返す"""
    live, bad = [], 0
    while jobs or live:
        while jobs and len(live) < (os.cpu_count() or 2):
            live.append(subprocess.Popen([sys.executable, __file__, *jobs.pop(0)]))
        time.sleep(.2)
        bad += sum(1 for j in live if j.poll())
        live = [j for j in live if j.poll() is None]
    return bad


if __name__ == "__main__":
    args = sys.argv[1:]
    vs, ls = [v for v in VARIANTS if v in args] or list(VARIANTS), [x for x in LODS if x in args]
    os.makedirs(os.path.join(OUT, "game"), exist_ok=True)
    if len(vs) == 1 and len(ls) == 1:
        export_one(vs[0], ls[0])
    else:
        make_textures(vs)
        sys.exit(1 if run([(v, x) for x in ls or LODS for v in vs]) else 0)
