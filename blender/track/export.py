"""線路キットの書き出し。

  python3 blender/track/export.py            全部
  python3 blender/track/export.py narrow     1 種だけ

出力（models/track/）: game/track_<種類>.glb と _lod1.glb、track.blend（狭軌の編集用マスター）
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import bpy                  # noqa: E402

from lib import pbr         # noqa: E402
import build as B           # noqa: E402
import spec as S            # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "models", "track")

if __name__ == "__main__":
    kinds = list(S.VARIANTS) + ["turnout"]
    for k in [a for a in sys.argv[1:] if a in kinds] or kinds:
        for lod in (0, 1):
            root = B.build(k, lod)
            path = os.path.join(OUT, "game", f"track_{k}{'_lod1' if lod else ''}.glb")
            size = pbr.export_glb(path, [root, *root.children], max_px=512 if lod else None)
            print("[track]", os.path.basename(path), f"{size / 1e6:.2f} MB", B.stats(root), flush=True)
            if k == "narrow" and not lod:
                bpy.ops.file.pack_all()
                bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "track.blend"), compress=True)
