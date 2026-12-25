"""樹木の確認用レンダー（models/tree/renders/）。  python3 blender/tree/render.py"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from lib import preview     # noqa: E402
import build as B           # noqa: E402
import spec as S            # noqa: E402

VIEWS = {"sugi": ((-17, -17, 5), (0, 0, 8.2), 30), "broadleaf": ((-13, -13, 4), (0, 0, 5.6), 30), "grass": ((-1.5, -1.6, .8), (0, 0, .25), 34)}

if __name__ == "__main__":
    for k in [a for a in sys.argv[1:] if a in VIEWS] or list(VIEWS):
        B.build(k)
        preview.setup(0.0)
        preview.shot(os.path.join(preview.ROOT, "models", "tree", "renders", f"tree_{k}.png"), *VIEWS[k], 720, 720, 16)
