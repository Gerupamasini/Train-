"""樹木の書き出し。  python3 blender/tree/export.py [種類...]

出力（models/tree/game/）: tree_<種類>.glb（詳細版）と _lod1.glb（十字の板）。
"""
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import build as B           # noqa: E402
import spec as S            # noqa: E402
import bpy                  # noqa: E402

OUT = os.path.join(B.ROOT, "models", "tree", "game")


def glb(path, root):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in [root, *root.children]:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True, export_yup=True, export_texcoords=True,
                              export_normals=True, export_materials="EXPORT", export_image_format="AUTO")
    # 葉の抜きが MASK（しきい値で切り抜き）になっているか確かめる
    b = open(path, "rb").read()
    n = struct.unpack_from("<I", b, 12)[0]
    j = json.loads(b[20:20 + n])
    modes = {m["name"]: m.get("alphaMode", "OPAQUE") for m in j["materials"]}
    tris = sum(j["accessors"][p["indices"]]["count"] // 3 for m in j["meshes"] for p in m["primitives"])
    print("[tree]", os.path.basename(path), f"{len(b) / 1e6:.2f} MB", tris, "tris", modes, flush=True)
    assert all(v == "MASK" for k, v in modes.items() if "Bark" not in k), modes


if __name__ == "__main__":
    for k in [a for a in sys.argv[1:] if a in S.VARIANTS] or list(S.VARIANTS):
        glb(os.path.join(OUT, f"tree_{k}.glb"), B.build(k))
        far = os.path.join(B.TEX, f"{k}_far.png")
        B.shoot(k, far)
        glb(os.path.join(OUT, f"tree_{k}_lod1.glb"), B.impostor(k, far))
