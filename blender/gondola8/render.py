"""Render the preview images of the gondola master into
models/gondola8/renders/.

  python3 blender/gondola8/render.py [view ...]
  python3 blender/gondola8/render.py --print [view ...]   the 1/200 print shape

Needs gondola8.blend written by export.py (the print shape is built here).
Views are those of scene.VIEWS.
"""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import scene  # noqa: E402
from export import OUT, BLEND, DEFAULT, print_solid  # noqa: E402

PRINT_VIEWS = ("front34_door", "front34_left", "side_door", "front", "rear34", "grip")

if __name__ == "__main__":
    if "--print" in sys.argv:
        views = [a for a in sys.argv[1:] if a in scene.VIEWS] or list(PRINT_VIEWS)
        print_solid()
        scene.setup()
        prefix = "gondola8_print200"
    else:
        views = [a for a in sys.argv[1:] if a in scene.VIEWS] or list(scene.VIEWS)
        bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, BLEND))
        scene.place_cameras()
        prefix = f"gondola8_{DEFAULT}"
    scene.render_views(os.path.join(OUT, "renders"), prefix, views, samples=40, w=1400, h=1000)
