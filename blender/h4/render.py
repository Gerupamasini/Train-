"""Render the preview images of models/h4/h4.blend into models/h4/renders/.

  python3 blender/h4/render.py [view ...]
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
    bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "models", "h4", "h4.blend"))
    scene.place_cameras()
    views = [a for a in sys.argv[1:] if a in scene.VIEWS] or None
    scene.render_views(os.path.join(ROOT, "models", "h4", "renders"), views, samples=32, w=1600, h=900)
