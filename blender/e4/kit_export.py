"""1/87 印刷キットの書き出し。

  python3 blender/e4/kit_export.py              STL とビューア用の GLB
  python3 blender/e4/kit_export.py --stl        STL だけ
  python3 blender/e4/kit_export.py --fit 0.25   すきま（片側 mm）を変えて作る

出力（models/e4/）:
  print/e4_1-87_<部品>[_x個数].stl   mm 単位。印刷台に置く向き（下面が z = 0）
  print/kit.json                     部品表と、印刷の向きから組み立て位置へ戻す変換（kit_verify.py が使う）
  game/e4_kit.glb, e4_kit_exploded.glb と各 _lod1.glb   組み立てた姿と分解図（実車の大きさに直してある）
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
ROOT = os.path.dirname(os.path.dirname(HERE))

import bpy                      # noqa: E402
import numpy as np              # noqa: E402
from mathutils import Matrix    # noqa: E402

import body                     # noqa: E402
import kit_build as B           # noqa: E402
import kit_geom as G            # noqa: E402
import kit_spec as Q            # noqa: E402
import spec as S                # noqa: E402
import materials as MT          # noqa: E402
from lib import bl              # noqa: E402
from mesh import inside         # noqa: E402

OUT = os.path.join(ROOT, "models", "e4")
PRINT, GAME = os.path.join(OUT, "print"), os.path.join(OUT, "game")
PAINT = os.path.join(OUT, "textures", "e4_kit_paint.png")
PX = 14                                          # 塗装見本の画像 [画素/mm]
SIZE = (300, 54, 16)                             # 画像の範囲 [mm]: 長さ、横から見た高さ、上から見た屋根の半幅


def log(*a):
    print("[e4 kit]", *a, flush=True)


# ---- STL -----------------------------------------------------------------------
def write_stl(path, P, T):
    r = np.zeros(len(T), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    v = P[T]
    n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    r["n"] = n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    r["v"] = v
    with open(path, "wb") as f:
        f.write(b"E4 E444 1/87 print kit, mm".ljust(80) + np.uint32(len(T)).tobytes() + r.tobytes())


def stl_name(it):
    return f"e4_1-87_{it.name}" + (f"_x{it.qty}" if it.qty > 1 else "") + ".stl"


def export_stl(items, tests):
    os.makedirs(PRINT, exist_ok=True)
    for f in os.listdir(PRINT):
        if f.startswith("e4_1-87_") and f.endswith(".stl"):
            os.remove(os.path.join(PRINT, f))
    rows = []
    for it in items + tests:
        P, T = G.tri_arrays(it.ob)
        R = B.upright(it.up)
        W = P @ R.T
        lo, hi = W.min(0), W.max(0)
        t = -np.array([.5 * (lo[0] + hi[0]), .5 * (lo[1] + hi[1]), lo[2]])
        write_stl(os.path.join(PRINT, stl_name(it)), W + t, T)
        rows.append(dict(name=it.name, file=stl_name(it), label=it.label, material=it.mat, qty=it.qty, size=[round(float(v), 1) for v in hi - lo],
                         volume_cm3=round(G.stats(it.ob)[0], 2), test=it in tests, rotation=np.round(R, 9).tolist(), offset=np.round(t, 6).tolist(),
                         places=[dict(rotation=np.asarray(r).tolist(), position=np.asarray(p, float).round(6).tolist()) for r, p, _ in it.places]))
    meta = dict(scale=f"1/{Q.SCALE}", unit="mm", fit=Q.FIT, wall=Q.WALL, note="組み立て位置 = places.rotation * (rotation^T * (STL の点 - offset)) + places.position", parts=rows)
    with open(os.path.join(PRINT, "kit.json"), "w") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    log(f"STL {len(rows)} 種類、{sum(r['qty'] for r in rows if not r['test'])} 個、合計 {sum(r['volume_cm3'] * r['qty'] for r in rows if not r['test']):.0f} cm3")


# ---- ビューア用の GLB ---------------------------------------------------------------
COLORS = {"body": ((222, 223, 222), .5, 0, 1), "frame": ((70, 74, 80), .6, 0, 1), "clear": ((24, 32, 36), .08, 0, .62), "black": ((22, 22, 24), .6, 0, 1),
          "blue": (S.BLUE, .35, 0, 1), "metal": ((128, 131, 135), .45, .35, 1), "raw": ((176, 176, 170), .8, 0, 1), "paint": ((255, 255, 255), .35, 0, 1)}


def paint_image(areas):
    """塗り分けを 1 枚の画像にする。横 = 先端からの距離。下は横から見た帯（縦 = 高さ）、上は屋根のすべり止め（縦 = 中心線からの距離）"""
    w, h, r = (int(v * PX) for v in SIZE)
    d = (np.arange(w) + .5) / PX / Q.K
    z = (np.arange(h) + .5)[:, None] / PX / Q.K                 # 下から上
    im = np.empty((h, w, 4), np.float32)
    im[...] = [*[c / 255 for c in S.WHITE], 1]
    top = np.empty((r, w, 4), np.float32)
    top[...] = im[0, 0]
    at = np.stack(np.meshgrid(d, (np.arange(r) + .5) / PX / Q.K), -1)
    for p, m in areas:
        i0, i1 = np.searchsorted(d, [p[:, 0].min(), p[:, 0].max()])
        k = inside(p, at[:, i0:i1].reshape(-1, 2)).reshape(r, -1)
        top[:, i0:i1][k] = [*[c / 255 for c in MT.P[m][0]], 1]
    for row, c in ((0, S.VARIANTS["toki"]["band"]), (1, S.BLUE)):
        a = np.clip((body.band_z(d, row)[None, :] - z) * PX * Q.K + .5, 0, 1)[..., None]      # 境目の画素は塗る割合で混ぜる
        im[..., :3] = im[..., :3] * (1 - a) + np.array(c, np.float32) / 255 * a
    im = np.concatenate([im, top])
    g = bpy.data.images.new("e4_kit_paint", w, h + r)
    g.pixels.foreach_set(im.ravel())
    g.filepath_raw, g.file_format = PAINT, "PNG"
    g.save()
    return bpy.data.images.load(PAINT)


def materials(areas):
    M = {}
    for k, (c, r, m, a) in COLORS.items():
        M[k] = bl.principled("Kit_" + k, c, r, m, srgb=True, alpha=a)
    nt = M["paint"].node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = paint_image(areas)
    nt.links.new(tex.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    return M


def shaded(F, it, M, name, ratio=1.0):
    """表示用の複製。車体と扉は、外から見える面だけを塗り分ける"""
    o = G.dup(it.ob)
    o.name = o.data.name = name
    if ratio < 1:
        m = o.modifiers.new("dec", "DECIMATE")
        m.ratio, m.use_collapse_triangulate = ratio, True
        bl.apply_modifiers(o)
    me = o.data
    me.materials.clear()
    if it.name.startswith(("body_", "door_")):
        me.materials.append(M["raw"])
        me.materials.append(M["paint"])
        v = np.empty(3 * len(me.vertices), np.float32)
        me.vertices.foreach_get("co", v)
        li = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", li)
        v = v.reshape(-1, 3)
        tri = li.reshape(-1, 3)
        cut_face = np.abs(v[tri, 0] + Q.SPLIT).max(1) < .01
        deep = F.depth(v)[tri].max(1)                            # 3 つの角がどれも表面の近く（溝やくぼみの底まで）なら外側
        me.polygons.foreach_set("material_index", ((deep < .75) & ~cut_face).astype(np.int32))
        roof = ((v[tri, 2] > 47) & (np.abs(v[tri, 1]) < SIZE[2] - .5)).all(1).repeat(3)
        v = v[li]
        me.uv_layers.new(name="UVMap")
        uv = np.stack([-v[:, 0] / SIZE[0], np.where(roof, SIZE[1] + np.abs(v[:, 1]), v[:, 2]) / (SIZE[1] + SIZE[2])], 1)
        me.uv_layers[0].uv.foreach_set("vector", uv.astype(np.float32).ravel())
    else:
        me.materials.append(M[it.mat])
    bl.shade(o, 28)
    return o


def export_glb(F, L, items):
    M = materials(L.areas)
    # 実車の大きさに直して、ほかの塗装と同じ視点で見られるようにする
    big = Matrix.Translation((S.X_TIP, 0, 0)) @ Matrix.Scale(1 / Q.K, 4)
    for lod, suffix in ((0, ""), (1, "_lod1")):
        src = {}
        for it in items:
            tri = len(it.ob.data.polygons)
            src[it.name] = shaded(F, it, M, "Kit_" + it.name + suffix, 1.0 if not lod else max(.12, min(1.0, 500 / tri)))
        for variant, k in (("kit", 0.0), ("kit_exploded", 1.0)):
            coll = bl.collection(variant + suffix)
            root = bpy.data.objects.new("E4_" + variant, None)
            coll.objects.link(root)
            root.matrix_world = big
            obs = [root]
            for it in items:
                for i, (R, p, e) in enumerate(it.places):
                    o = bpy.data.objects.new(it.name + (f"_{i + 1}" if it.qty > 1 else ""), src[it.name].data)
                    coll.objects.link(o)
                    o.parent = root
                    s = np.asarray(p, float) + k * (np.asarray(it.explode, float) + np.asarray(e, float))
                    o.matrix_local = Matrix.Translation(s.tolist()) @ Matrix(np.asarray(R).tolist()).to_4x4()
                    obs.append(o)
            bpy.context.view_layer.update()
            bpy.ops.object.select_all(action="DESELECT")
            for o in obs:
                o.select_set(True)
            path = os.path.join(GAME, f"e4_{variant}{suffix}.glb")
            bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=False, export_yup=True, export_texcoords=True,
                                      export_normals=True, export_materials="EXPORT", export_image_format="AUTO", export_extras=False)
            log("wrote", os.path.relpath(path, ROOT), f"{os.path.getsize(path) / 1e6:.2f} MB")
    return M


if __name__ == "__main__":
    if "--fit" in sys.argv:
        Q.FIT = float(sys.argv[sys.argv.index("--fit") + 1])
    t0 = time.time()
    F_, L_, items_ = B.build(log)
    export_stl(items_, B.gauge(F_, items_))
    if "--stl" not in sys.argv:
        export_glb(F_, L_, items_)
    log(f"{time.time() - t0:.0f} s")
