"""Render the preview images of the gondola master into
models/gondola8/renders/.

  python3 blender/gondola8/render.py [view ...]

Needs gondola8.blend written by export.py.  Views are those of scene.VIEWS.
"""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import scene  # noqa: E402
from export import OUT, BLEND, DEFAULT  # noqa: E402

if __name__ == "__main__":
    views = [a for a in sys.argv[1:] if a in scene.VIEWS] or list(scene.VIEWS)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, BLEND))
    scene.place_cameras()
    scene.render_views(os.path.join(OUT, "renders"), f"gondola8_{DEFAULT}", views,
                       samples=40, w=1400, h=1000)
