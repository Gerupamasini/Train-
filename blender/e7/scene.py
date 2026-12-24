"""Display scene of the E7 / W7 master files: sky, sun, ballasted track,
cameras (Cycles)."""
import math
import os

import bpy
import numpy as np
from mathutils import Vector

import spec as S
from lib import bl

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HDRI = os.path.join(REPO, "models", "shared", "hdri", "kloofendal_48d_partly_cloudy_puresky_2k.hdr")

# name: (camera location, target, lens)
VIEWS = {
    "front34": ((24.5, 8.6, 2.6), (7.6, 0.2, 1.75), 50),
    "side_right": ((0.4, -42.0, 2.0), (0.4, 0.0, 1.9), 55),
    "front": ((36.0, 0.0, 2.1), (0.0, 0.0, 1.95), 120),
    "rear34": ((-22.5, 8.0, 4.2), (-7.5, 0.0, 1.9), 48),
    "nose": ((18.4, 4.4, 1.7), (12.2, 0.25, 1.25), 55),
    "headlight": ((13.9, 4.0, 1.95), (11.45, 1.10, 1.70), 85),
    "roof": ((-19.0, 7.5, 9.5), (-6.5, 0.0, 3.2), 45),
    "bogie": ((8.75, 5.6, 0.75), (8.75, 1.4, 0.62), 40),
    "saloon": ((-7.55, -0.23, 2.72), (2.0, -0.23, 2.28), 19),
}


def display():
    return bl.collection("Display")


def _mat(name, col, rough, metal=0.0):
    return bl.principled("Scene_" + name, col, rough, metal, srgb=True)


def track(x0=-60.0, x1=70.0):
    """Slab track with rails under the car (display only, not exported)."""
    c = display()
    conc, bed, rail = _mat("Slab", (150, 147, 140), 0.9), _mat("Ground", (112, 108, 100), 0.95), _mat("Rail", (120, 92, 72), 0.6, 0.5)
    head = _mat("RailHead", (190, 190, 188), 0.25, 0.9)
    L, xc = x1 - x0, 0.5 * (x0 + x1)
    o = [bl.box("Ground", c, (400, 400, 0.02), (0, 0, -0.86), bed),
         bl.box("TrackBed", c, (L, 3.4, 0.30), (xc, 0, -0.70), conc)]
    for i in range(int(L / 5.0)):
        o.append(bl.box("Slab", c, (4.93, 2.34, 0.19), (x0 + 2.5 + 5.0 * i, 0, -0.355), conc, 0.01, 1))
    for s in (-1, 1):
        y = s * (S.GAUGE / 2 + 0.0325)
        o.append(bl.prism("Rail", c, [(y - 0.0725, -0.174), (y + 0.0725, -0.174), (y + 0.0725, -0.163), (y + 0.009, -0.145), (y + 0.009, -0.049),
                                      (y + 0.0325, -0.036), (y + 0.0325, -0.006), (y + 0.026, 0.0), (y - 0.026, 0.0), (y - 0.0325, -0.006),
                                      (y - 0.0325, -0.036), (y - 0.009, -0.049), (y - 0.009, -0.145), (y - 0.0725, -0.163)], "YZ", x0, x1, rail))
        o.append(bl.box("RailTop", c, (L, 0.050, 0.001), (xc, y, 0.0), head))
        for i in range(int(L / 0.625)):
            o.append(bl.box("Clip", c, (0.16, 0.36, 0.07), (x0 + 0.3 + 0.625 * i, y, -0.215), conc, 0.0))
    np.random.seed(7)
    return bl.join(o, "Track")


def world(rot_deg=205.0, strength=1.0):
    sc = bpy.context.scene
    w = bpy.data.worlds.new("Sky")
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    if os.path.exists(HDRI):
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(HDRI, check_existing=True)
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (0, 0, math.radians(rot_deg))
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        nt.links.new(mp.outputs[0], env.inputs["Vector"])
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    sc.world = w
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy = 3.2
    sun.angle = math.radians(1.2)
    so = bpy.data.objects.new("Sun", sun)
    display().objects.link(so)
    so.rotation_euler = (math.radians(38), 0, math.radians(125))


def camera(name, loc, tgt, lens):
    cam = bpy.data.cameras.new(name)
    cam.lens = lens
    cam.clip_start, cam.clip_end = 0.05, 600
    o = bpy.data.objects.new(name, cam)
    display().objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


def setup():
    world()
    track()
    cams = {k: camera("Cam_" + k, *v) for k, v in VIEWS.items()}
    sc = bpy.context.scene
    sc.camera = cams["front34"]
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    return cams


def render(name, path, samples=48, w=1600, h=900, exposure=0.0):
    sc = bpy.context.scene
    sc.camera = bpy.data.objects["Cam_" + name]
    sc.cycles.samples = samples
    sc.cycles.max_bounces = 8 if name != "saloon" else 5
    sc.cycles.use_adaptive_sampling = True
    sc.view_settings.exposure = exposure
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
