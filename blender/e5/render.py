"""E5 系・E6 系のレンダー（Cycles）。

  python3 blender/e5/render.py [視点 ...] [--draft] [--reuse]      （E6 系は blender/e6/render.py）

--reuse は、書き出しで作った画像 (models/<形式>/textures/) を描き直さずに使う。
視点は scene.views にある。出力先は models/<形式>/renders/（環境変数 E5_RENDER_OUT で変えられる）。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
ROOT = os.path.dirname(os.path.dirname(HERE))

import build as B   # noqa: E402
import scene        # noqa: E402
import spec as S    # noqa: E402

EXPOSURE = {"saloon": 0.4, "saloon_green": 0.4, "cab": 2.0, "bogie": -0.2, "plow": 0.2, "side_middle": 0.3, "side_green": 0.3, "logo": 0.5, "logo_green": 0.5,
            "nose_last": 0.1, "rear34": 0.1, "train_rear": 0.0}      # 段数。ほかは -0.4。山側は日かげなので明るくする
SIZE = {"side": (1600, 460), "side_middle": (1600, 460), "side_green": (1600, 460), "side_big": (1600, 460), "front": (900, 900), "whole": (1800, 760), "train": (1600, 800), "train_rear": (1600, 800)}


def main(argv):
    draft = "--draft" in argv
    out = os.environ.get("E5_RENDER_OUT", os.path.join(ROOT, "models", S.ID, "renders"))
    v = next((a for a in argv if a in S.VARIANTS), B.DEFAULT)
    views = [a for a in argv if a in scene.views(v)] or list(scene.views(v))
    os.makedirs(out, exist_ok=True)
    B.build(v, reuse="--reuse" in argv)
    scene.setup(v)
    for name in views:
        w, h = SIZE.get(name, (1280, 720))
        k = .5 if draft else 1.0
        path = os.path.join(out, f"{S.ID}_{name}.png")
        scene.render(name, path, 14 if draft else 28, int(w * k), int(h * k), EXPOSURE.get(name, -.4))
        print(f"[{S.ID}] rendered", path, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
