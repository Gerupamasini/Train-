"""KiHa 101 display scene: the shared lib.scene set on 1,067 mm track, and
the preview cameras."""
from lib import scene as _scene
from lib.scene import camera, setup_render, setup_world  # noqa: F401
from kiha101 import spec as S

VIEWS = {
    "front34": ((15.5, -7.2, 1.9), (5.5, 0.0, 1.9), 40),
    "rear34_left": ((-15.0, 8.0, 2.6), (-4.0, 0.0, 1.9), 40),
    "side_left": ((0.0, 30.0, 2.1), (0.0, 0.0, 2.0), 50),
    "front": ((26.0, 0.0, 2.2), (0.0, 0.0, 2.05), 85),
    "bogie": ((8.2, -4.2, 0.55), (5.6, 0.0, 0.62), 35),
    "roof": ((14.0, -6.5, 8.5), (2.0, 0.0, 3.3), 38),
    "interior": ((-6.4, 0.25, 2.25), (6.0, -0.1, 2.0), 22),
    # close-ups of the front-end shape (centre band, hood, corner chamfer,
    # roof shoulder facet, cant-rail drip strip)
    "front_close": ((12.6, -3.4, 2.5), (8.2, 0.0, 2.25), 45),
    "front_top": ((11.0, 2.6, 4.6), (8.0, 0.0, 3.1), 40),
    "corner_top": ((10.2, -3.2, 3.95), (8.0, -1.2, 3.25), 40),
}



def build_track(length=60.0):
    return _scene.build_track(S.GAUGE, length)


def render_views(out_dir, names=None, samples=None, w=None, h=None):
    return _scene.render_views(out_dir, VIEWS, "kiha101", names, samples, w, h)
