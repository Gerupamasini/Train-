"""Preview renders of the built KiHa 101 master file.

Run:  python3 blender/kiha101/render.py [--blend models/kiha101/kiha101.blend]
                                        [--samples 96] [--w 1920] [--h 1080]
                                        [--views front34 front ...] [--liveries 0 1 2]

Adds the display set (track, sky, cameras) to the master file, renders every
view for every paint scheme into <dir of blend>/renders/ and saves the file
again, so that it opens ready to render in Blender.
"""
import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import bpy  # noqa: E402

from kiha101 import build as B, livery, scene  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blend", default=os.path.join(REPO, "models", "kiha101", "kiha101.blend"))
    ap.add_argument("--samples", type=int, default=96)
    ap.add_argument("--w", type=int, default=1920)
    ap.add_argument("--h", type=int, default=1080)
    ap.add_argument("--views", nargs="*", default=None)
    ap.add_argument("--liveries", nargs="*", type=int, default=None)
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.blend))
    if bpy.data.objects.get("Track") is None and bpy.data.collections.get("Display") is None:
        scene.build_track()
    scene.setup_world()
    scene.setup_render(a.samples, a.w, a.h)
    out = os.path.join(os.path.dirname(os.path.abspath(a.blend)), "renders")
    sc = bpy.context.scene
    lis = a.liveries if a.liveries is not None else list(range(len(livery.LIVERY_ORDER)))
    t0 = time.time()
    for li in lis:
        B.set_livery(li)
        key = livery.LIVERY_ORDER[li]
        names = a.views
        if names is None and li > 0:
            names = ["front34", "front", "side_left", "front_close"]   # the paint shows here
        for p in scene.render_views(out, names):
            dst = p.replace(".png", f"_{key}.png")
            os.replace(p, dst)
            print("rendered", os.path.relpath(dst, REPO), f"{time.time() - t0:.0f}s", flush=True)
    B.set_livery(lis[0] if lis else 0)
    bpy.ops.wm.save_mainfile(compress=True)


if __name__ == "__main__":
    main()
