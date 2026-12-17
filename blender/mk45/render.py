"""Render the preview images of the Mk 45 masters into models/mk45/renders/.

  python3 blender/mk45/render.py [mod4|mod2] [view ...]

Needs the .blend files written by export.py.  Views are those of
scene.VIEWS (perspective views and the orthographic views used for the
drawing comparison).
"""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
ROOT = os.path.dirname(os.path.dirname(HERE))

import scene  # noqa: E402
from export import OUT, TARGETS  # noqa: E402

PREVIEW = ("front34_stbd", "front34_port", "side_stbd", "rear34", "front", "rear", "top", "gunport")

if __name__ == "__main__":
    args = sys.argv[1:]
    variants = [a for a in args if a in TARGETS] or list(TARGETS)
    views = [a for a in args if a in scene.VIEWS] or list(PREVIEW)
    for v in variants:
        stem, blend = TARGETS[v]
        bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, blend))
        scene.place_cameras()
        scene.render_views(os.path.join(OUT, "renders"), stem, views, samples=48, w=1600, h=1000)
