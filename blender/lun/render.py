"""Render the preview images of models/lun/lun.blend into models/lun/renders/.

  python3 blender/lun/render.py [view ...]
"""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
ROOT = os.path.dirname(os.path.dirname(HERE))

import scene  # noqa: E402

if __name__ == "__main__":
    bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "models", "lun", "lun.blend"))
    scene.place_cameras()
    views = [a for a in sys.argv[1:] if a in scene.VIEWS] or None
    scene.render_views(os.path.join(ROOT, "models", "lun", "renders"), views, samples=32, w=1600, h=900)
