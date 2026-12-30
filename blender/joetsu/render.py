"""確認用レンダー（models/joetsu/renders/）。書き出した GLB を、シミュレーターと同じ配置で実際の地形の上に並べて写す。

  python3 blender/joetsu/render.py [名前...]      先に export.py を動かしておく

大宮・熊谷・本庄早稲田・高崎・上毛高原・長岡・燕三条・新潟の駅は、高架橋をシミュレーターが部品キットから並べるので、ここでは写さない。
"""
import json
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from data import Frame, ground          # noqa: E402
from lib import bl, preview             # noqa: E402

GAME = os.path.join(preview.ROOT, "models", "joetsu", "game")
OUT = os.path.join(preview.ROOT, "models", "joetsu", "renders")
PLACES = json.load(open(os.path.join(preview.ROOT, "site", "sim", "routes", "joetsu", "scenery.json")))
YZ, GL, UR = Frame("D", 0.0), Frame("G1", 2100.0), Frame("D", 29720.0)
VIEWS = {  # 基準、カメラ (前, 左, 高さ)、注視点、レンズ、詳細版にする範囲 (m)
    "yuzawa_west": (YZ, (-30, 51, -5.3), (8, 20, -1.5), 28, 150),
    "yuzawa_east": (YZ, (16.5, -147, -17.7), (2, -86, -9.5), 30, 150),
    "yuzawa_aerial": (YZ, (-420, -150, 80), (-20, 0, 0), 30, 200),
    "yuzawa_viaduct": (YZ, (330, -70, 4), (184, -10, 0), 28, 200),
    "gala": (GL, (70, -100, 6), (125, -45, 7), 24, 150),
    "urasa": (UR, (30, -95, -9), (-60, -20, -1), 26, 150),
}


def point(F, p):
    X, Y = F.world(np.array([float(p[0])]), np.array([float(p[1])]))
    return np.array([X[0], Y[0], F.z + p[2]])


def terrain(c, r=1600.0, step=16.0):
    """中心 c のまわりの地面。近くは細かく、遠くは粗い格子にする。"""
    t = np.linspace(-1, 1, int(r / step) + 1)
    a = np.sign(t) * np.abs(t) ** 1.8 * r
    X, Y = np.meshgrid(c[0] + a, c[1] + a)
    Z = ground(X.ravel(), Y.ravel())
    n = len(a)
    i = np.arange(n * n).reshape(n, n)
    me = bpy.data.meshes.new("Terrain")
    me.from_pydata(np.c_[X.ravel() - c[0], Y.ravel() - c[1], Z - c[2]].tolist(), [], np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4).tolist())
    me.materials.append(bl.principled("Terrain", (92, 104, 74), 1.0, srgb=True))
    me.shade_smooth()
    bl.collection("Preview").objects.link(bpy.data.objects.new("Terrain", me))


def place(c, near):
    """GLB を置く。遠い区画は軽量版、見えない区画は置かない。"""
    for q in PLACES:
        p = np.array([q["x"], -q["z"], q["y"]]) - c
        d = np.hypot(p[0], p[1]) - q["r"]
        if d > 1500:
            continue
        old = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(GAME, f"joetsu_{q['key']}{'' if d < near else '_lod1'}.glb"))
        root = bpy.data.objects.new(q["key"], None)
        bpy.context.scene.collection.objects.link(root)
        for o in set(bpy.data.objects) - old - {root}:
            if o.parent is None:
                o.parent = root
        root.location = p
        root.rotation_euler = (0, 0, q.get("yaw", 0))


if __name__ == "__main__":
    for k in [a for a in sys.argv[1:] if a in VIEWS] or list(VIEWS):
        F, loc, tgt, lens, near = VIEWS[k]
        bl.reset_scene()
        c = point(F, (0, 0, 0))
        preview.setup()
        terrain(c)
        place(c, near)
        preview.shot(os.path.join(OUT, f"joetsu_{k}.png"), point(F, loc) - c, point(F, tgt) - c, lens, 960, 540, 14)
