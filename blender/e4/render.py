"""E4 系のレンダー（Cycles）。

  python3 blender/e4/render.py [toki|yamabuki] [16] [視点 ...] [--draft] [--saved]

視点は scene.VIEWS にある。省くと GALLERY の視点を描く。16 を付けると 16 両編成を組み立てて scene.VIEWS16 を描く。--saved は、組み立て直さずに書き出し済みの e4.blend（朱鷺色）を使う。出力先は models/e4/renders/（環境変数 E4_RENDER_OUT で変えられる）。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
ROOT = os.path.dirname(os.path.dirname(HERE))

import bpy          # noqa: E402

import build as B   # noqa: E402
import motion       # noqa: E402
import scene        # noqa: E402
import spec as S    # noqa: E402

EXPOSURE = {"saloon": 1.0, "saloon_low": 0.5, "saloon_up": 0.4, "saloon_up3": 0.4, "saloon_flat": 0.7, "cab": 2.0, "bogie": 0.1, "vents": 1.2, "tail34": 0.6, "tail": 0.3}     # 段数。ほかは -0.4
SIZE = {"side": (1600, 460), "front": (900, 900), **{v: (1600, 330) for v in scene.VIEWS if v[:3] == "car"}}
GALLERY = ("train", "front34", "nose", "front", "side", "tail34", "car7b", "car6b", "car5b", "car4b", "car3b", "car2b", "car1b", "joint", "vents", "panta", "roof",
           "doors", "logo", "lamp", "tail", "nose_low", "nose_top", "bogie", "saloon", "saloon_up", "saloon_up3", "saloon_low", "saloon_flat", "cab", *scene.OPEN)


def main(argv):
    draft = "--draft" in argv
    out = os.environ.get("E4_RENDER_OUT", os.path.join(ROOT, "models", "e4", "renders"))
    v = next((a for a in argv if a in S.VARIANTS), "toki")
    sets = 2 if "16" in argv else 1
    views = [a for a in argv if a in scene.VIEWS or a in scene.VIEWS16] or list(GALLERY if sets == 1 else scene.VIEWS16)
    os.makedirs(out, exist_ok=True)
    if "--saved" in argv and v == "toki" and sets == 1:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "models", "e4", "e4.blend"))
    else:
        B.build(v, reuse=os.path.exists(os.path.join(B.TEX, f"e4_{v}_mark.png")), sets=sets)
        scene.setup(sets)
    bpy.context.scene.render.use_persistent_data = True          # 視点ごとの準備を使い回す
    S.use(8)
    nose = {n: bpy.data.objects[f"Car8_{n}"] for n in ("CoverL", "CoverR", "Coupler")}
    for name in views:
        motion.pose(nose, sets > 1 or name in scene.OPEN)
        w, h = SIZE.get(name, (1280, 720))
        k = .5 if draft else 1.0
        path = os.path.join(out, f"e4_{v}_{name}.png")
        scene.render(name, path, 14 if draft else 28, int(w * k), int(h * k), EXPOSURE.get(name, -.4))
        print("[e4] rendered", path, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
