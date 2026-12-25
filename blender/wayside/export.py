"""沿線設備の書き出し。

  python3 blender/wayside/export.py            全部
  python3 blender/wayside/export.py station    1 種だけ

出力（models/wayside/game/）: wayside_<種類>.glb と _lod1.glb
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

OUT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "models", "wayside")

if __name__ == "__main__":
    for k in [a for a in sys.argv[1:] if a in S.VARIANTS] or list(S.VARIANTS):
        for lod in (0, 1):
            root = B.build(k, lod)
            path = os.path.join(OUT, "game", f"wayside_{k}{'_lod1' if lod else ''}.glb")
            size = pbr.export_glb(path, [root, *root.children], max_px=256 if lod else None)
            print("[wayside]", os.path.basename(path), f"{size / 1e6:.2f} MB", B.stats(root), flush=True)
