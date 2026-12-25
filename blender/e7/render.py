"""Renders of the E7 / W7 (Cycles).

  python3 blender/e7/render.py [e7|w7] [view ...] [--draft]

Views are listed in scene.VIEWS; output goes to models/e7/renders/.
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

EXPOSURE = {"saloon": 1.2, "bogie": 0.0}      # stops, default -0.55
SIZE = {"side_right": (1600, 448), "front": (900, 900), "headlight": (1280, 720)}


def main(argv):
    draft = "--draft" in argv
    out = os.environ.get("E7_RENDER_OUT", os.path.join(ROOT, "models", "e7", "renders"))
    v = next((a for a in argv if a in S.VARIANTS), "e7")
    views = [a for a in argv if a in scene.VIEWS] or list(scene.VIEWS)
    os.makedirs(out, exist_ok=True)
    B.build(v)
    scene.setup()
    for name in views:
        w, h = SIZE.get(name, (1280, 720))
        k = 0.5 if draft else 1.0
        path = os.path.join(out, f"e7_{v}_{name}.png")
        scene.render(name, path, 16 if draft else 28, int(w * k), int(h * k), EXPOSURE.get(name, -0.55))
        print("[e7] rendered", path, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
