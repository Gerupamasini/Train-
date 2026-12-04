"""E7 display scene: the shared lib.scene set on Shinkansen slab track
(1,435 mm), and the preview cameras."""
from lib import scene as _scene
from lib.scene import camera, setup_render, setup_world  # noqa: F401
from e7 import spec as S

VIEWS = {
    "front34": ((22.0, -7.5, 2.6), (9.0, 0.0, 1.9), 40),
    "front34_left": ((21.0, 8.0, 3.2), (8.5, 0.0, 1.9), 40),
    "side": ((0.5, -30.0, 2.1), (0.5, 0.0, 2.0), 42),
    "front": ((34.0, 0.0, 2.0), (13.0, 0.0, 1.75), 85),
    "nose": ((15.5, -3.6, 1.8), (11.5, 0.0, 1.6), 35),
    "cab_top": ((14.5, 3.2, 5.6), (9.0, 0.0, 2.9), 38),
    "rear34": ((-21.0, -8.5, 3.2), (-9.0, 0.0, 1.8), 40),
    "bogie": ((8.8, -4.6, 0.85), (8.8, 0.0, 0.70), 35),
    "doors": ((5.0, -5.5, 2.2), (5.0, 0.0, 2.2), 35),
    "interior": ((-6.9, 0.25, 2.55), (3.0, -0.3, 2.0), 22),
    "cab": ((8.05, -0.62, 2.78), (10.3, 0.15, 2.28), 18),
}


def build_track(length=70.0):
    return _scene.build_track(S.GAUGE, length, slab=True)


def render_views(out_dir, names=None, samples=None, w=None, h=None):
    return _scene.render_views(out_dir, VIEWS, "e7", names, samples, w, h)
