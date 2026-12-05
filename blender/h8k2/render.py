"""Render the preview images of models/h8k2/h8k2.blend into models/h8k2/renders/.

  python3 blender/h8k2/render.py [view ...]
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
    bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "models", "h8k2", "h8k2.blend"))
    views = [a for a in sys.argv[1:] if a in scene.VIEWS] or None
    scene.render_views(os.path.join(ROOT, "models", "h8k2", "renders"), views, samples=64, w=1600, h=900)
