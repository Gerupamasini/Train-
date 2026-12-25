"""N700A のレンダー（Cycles）。

  python3 blender/n700a/render.py [g|x] [視点 ...] [--draft]

視点は scene.VIEWS にある。出力先は models/n700a/renders/（環境変数 N700A_RENDER_OUT で変えられる）。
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

EXPOSURE = {"saloon": 0.6, "cab": 2.0, "bogie": 0.1, "bogie_front": 0.1}      # 段数。ほかは -0.4
SIZE = {"side": (1600, 460), "front": (900, 900)}


def main(argv):
    draft = "--draft" in argv
    out = os.environ.get("N700A_RENDER_OUT", os.path.join(ROOT, "models", "n700a", "renders"))
    v = next((a for a in argv if a in S.VARIANTS), B.DEFAULT)
    views = [a for a in argv if a in scene.VIEWS] or list(scene.VIEWS)
    os.makedirs(out, exist_ok=True)
    B.build(v)
    scene.setup()
    for name in views:
        w, h = SIZE.get(name, (1280, 720))
        k = .5 if draft else 1.0
        path = os.path.join(out, f"n700a_{v}_{name}.png")
        scene.render(name, path, 14 if draft else 28, int(w * k), int(h * k), EXPOSURE.get(name, -.4))
        print("[n700a] rendered", path, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
