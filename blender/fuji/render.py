"""Render the preview images of models/fuji/fuji.blend into models/fuji/renders/.

  python3 blender/fuji/render.py [view ...]
"""
import os
import sys

import bpy

import assemble as A        # sets sys.path (fuji, h8k2, blender)
import fscene               # noqa: E402

ROOT = os.path.dirname(A.BLENDER)

if __name__ == "__main__":
    bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "models", "fuji", "fuji.blend"))
    views = [a for a in sys.argv[1:] if a in fscene.VIEWS] or None
    fscene.render_views(os.path.join(ROOT, "models", "fuji", "renders"), views, samples=64, w=1600, h=900)
