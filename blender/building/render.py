"""確認用レンダー（models/building/renders/）。  python3 blender/building/render.py"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from lib import preview     # noqa: E402
import build as B           # noqa: E402

if __name__ == "__main__":
    B.build("town")
    preview.setup(0)
    preview.shot(os.path.join(preview.ROOT, "models", "building", "renders", "building_town.png"), (-36, -42, 26), (4, 16, 6), 30, 960, 540, 24)
