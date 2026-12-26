"""115 系のレンダー（Cycles）。

  python3 blender/ec115/render.py [塗装] [視点 ...] [--draft]

塗装は niigata1 / niigata2 / niigata3 / natsukashi、視点は scene.VIEWS にある。視点を省くと GALLERY を描く。
出力先は models/ec115/renders/（環境変数 EC115_RENDER_OUT で変えられる）。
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
import scene        # noqa: E402
import spec as S    # noqa: E402

EXPOSURE = {"saloon": 0.9, "seats": 0.9, "end": 0.9, "cab": 1.6, "bogie": 0.2, "bogie_t": 0.2, "under": 0.2, "under_r": 0.9, "under_m": 0.9, "side_r": 0.6,
            "side_t": 0.0, "tail34": 0.2, "tail_face": 0.2, "face_low": 0.2}     # 段数。ほかは -0.3
SIZE = {"front": (900, 900), **{v: (1600, 400) for v in ("side", "side_r", "side_m", "side_t")}, **{v: (1600, 520) for v in ("under", "under_r", "under_m")}}
GALLERY = {"niigata2": ("front34", "train", "side", "face", "face_low", "front", "top34", "panta", "roof", "door", "bogie", "under", "under_r", "under_m", "joint", "saloon", "seats", "cab", "tail34"),
           "niigata1": ("front34", "side", "face"), "niigata3": ("front34", "side", "face"), "natsukashi": ("front34", "side", "face")}


def main(argv):
    draft = "--draft" in argv
    out = os.environ.get("EC115_RENDER_OUT", os.path.join(ROOT, "models", "ec115", "renders"))
    v = next((a for a in argv if a in S.VARIANTS), "niigata2")
    views = [a for a in argv if a in scene.VIEWS] or list(GALLERY[v])
    os.makedirs(out, exist_ok=True)
    B.build(v, reuse=True)
    scene.setup()
    bpy.context.scene.render.use_persistent_data = True          # 視点ごとの準備を使い回す
    for name in views:
        w, h = SIZE.get(name, (1280, 720))
        k = .5 if draft else 1.0
        path = os.path.join(out, f"ec115_{v}_{name}.png")
        scene.render(name, path, 14 if draft else 20, int(w * k), int(h * k), EXPOSURE.get(name, -.3))
        print("[ec115] rendered", path, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
