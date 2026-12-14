"""Preview renders of the built 127/54 Compact master file.

Run:  python3 blender/oto127/render.py [--blend models/oto127/oto127.blend]
                                      [--samples 64] [--w 1600] [--h 900]
                                      [--views front34_port side_stbd ...]
                                      [--elev 0]

Opens the master file written by export.py (display set: deck, HDRI, sun and
the cameras of scene.VIEWS), sets the barrel elevation and renders the views
into models/oto127/renders/.  The standard set: front, both sides, rear and top
(orthographic), two three-quarter views and two close-ups (slot, door).
No bottom view: the mount sits on the deck and nothing below it is modelled.
"""
import argparse
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import bpy  # noqa: E402

import scene  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blend", default=os.path.join(REPO, "models", "oto127", "oto127.blend"))
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--w", type=int, default=1600)
    ap.add_argument("--h", type=int, default=900)
    ap.add_argument("--views", nargs="*", default=None)
    ap.add_argument("--elev", type=float, default=0.0, help="barrel elevation (deg)")
    ap.add_argument("--suffix", default="")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.blend))
    gun = bpy.data.objects.get("Oto127_Gun")
    if gun is not None:
        # local X of the gun empty is the trunnion axis; the muzzle points to
        # Blender -Y, so raising it is a negative turn about +X
        gun.rotation_euler[0] = math.radians(-a.elev)
    out = os.path.join(os.path.dirname(os.path.abspath(a.blend)), "renders")
    t0 = time.time()
    for p in scene.render_views(out, a.views, samples=a.samples, w=a.w, h=a.h):
        if a.suffix:
            dst = p.replace(".png", f"_{a.suffix}.png")
            os.replace(p, dst)
            p = dst
        print("rendered", os.path.relpath(p, REPO), f"{time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
