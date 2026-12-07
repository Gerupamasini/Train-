"""Display scene for the Fuji master file: the H8K2 sky, sun and calm sea
(blender/h8k2/scene.py), the Fuji cameras and the preview renders.

Views in FLYING are rendered in the air: the sea plane is lowered far below
the aircraft for them."""
import os

import bpy

import scene as SC          # blender/h8k2/scene.py

# name: (camera location, target, lens)   (Blender frame: X = y (+ port),
# Y = s - 10 (aft +), Z = z; metres)
VIEWS = {
    # the cover drawing's viewpoint: high on the port bow
    "cover": ((40.0, -26.0, 21.0), (3.0, 1.5, 3.0), 42),
    "front34_port": ((31.0, -35.0, 10.0), (1.5, 1.5, 3.8), 40),
    "front34_stbd": ((-33.0, -32.0, 6.0), (-1.5, 1.5, 3.8), 40),
    "front": ((0.0, -78.0, 5.0), (0.0, 0.0, 4.5), 50),
    "side_port": ((75.0, 4.0, 4.5), (0.0, 4.0, 4.5), 68),
    "rear34": ((-30.0, 40.0, 13.0), (1.5, 3.0, 4.0), 40),
    # nose up in the frame: a slight forward tilt fixes the camera roll
    "top": ((0.0, 5.2, 80.0), (0.0, 3.9, 0.0), 45),
    "noses": ((9.0, -22.0, 5.5), (2.0, -9.0, 3.6), 40),
    # port hull's cockpit: H-4 style flight-deck house, bow dome, anti-glare panel
    "cockpit": ((10.5, -16.5, 7.4), (4.1, -5.6, 4.85), 52),
    "engines": ((19.0, -17.0, 7.5), (10.0, -3.0, 4.8), 40),
    "tails": ((15.0, 27.0, 11.5), (1.5, 15.5, 6.0), 40),
    "underside": ((14.0, -24.0, -10.0), (2.0, 2.0, 3.5), 35),
}
FLYING = {"cover", "underside"}
SEA_DROP = -400.0


def setup(with_sea=True):
    SC.setup_world()
    SC.setup_render()
    if with_sea:
        SC.sea(size=30000.0)
    cams = {k: SC.camera("Cam_" + k, *v) for k, v in VIEWS.items()}
    bpy.context.scene.camera = cams["cover"]
    return cams


def render_views(outdir, views=None, samples=96, w=1920, h=1080, prefix="fuji"):
    os.makedirs(outdir, exist_ok=True)
    SC.setup_render(samples, w, h)
    sc = bpy.context.scene
    sea = bpy.data.objects.get("Sea")
    for k in (views or VIEWS):
        sc.camera = bpy.data.objects.get("Cam_" + k) or SC.camera("Cam_" + k, *VIEWS[k])
        if sea:
            sea.location.z = SEA_DROP if k in FLYING else 0.0
        sc.render.filepath = os.path.join(outdir, f"{prefix}_{k}.png")
        bpy.ops.render.render(write_still=True)
        print("[fuji] rendered", k, flush=True)
    if sea:
        sea.location.z = 0.0
