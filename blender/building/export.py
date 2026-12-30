"""建物のキットの書き出し。  python3 blender/building/export.py

出力（models/building/game/）: building_town.glb と _lod1.glb
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from lib import pbr         # noqa: E402
import build as B           # noqa: E402
import spec as S            # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "models", "building", "game")

if __name__ == "__main__":
    for k in S.VARIANTS:
        for lod in (0, 1):
            root = B.build(k, lod)
            path = os.path.join(OUT, f"building_{k}{'_lod1' if lod else ''}.glb")
            os.makedirs(OUT, exist_ok=True)
            size = pbr.export_glb(path, [root, *root.children], max_px=256 if lod else None)
            print("[building]", os.path.basename(path), f"{size / 1e6:.2f} MB", B.stats(root), flush=True)
