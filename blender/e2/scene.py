"""表示用の場面: 空、太陽、線路、カメラ（Cycles）。"""
import math
import os

import bpy
from mathutils import Vector

import spec as S
from lib import bl

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HDRI = os.path.join(REPO, "models", "shared", "hdri", "kloofendal_48d_partly_cloudy_puresky_2k.hdr")

# 名前: (カメラの位置, 注視点, 焦点距離 mm)
VIEWS = {
    "front34": ((26.0, 9.6, 2.5), (8.5, 0.1, 1.75), 50),
    "side": ((0.0, 42.0, 2.1), (0.0, 0.0, 1.85), 54),
    "front": ((60.0, 0.0, 2.3), (9.0, 0.0, 1.85), 400),
    "rear34": ((-23.5, 9.0, 4.4), (-8.0, 0.0, 1.8), 46),
    "nose": ((19.4, 5.6, 1.9), (10.7, 0.3, 1.55), 42),
    "nose_side": ((9.6, 17.0, 1.9), (9.0, 0.0, 1.85), 60),
    "nose_top": ((17.6, 4.2, 6.2), (9.6, 0.0, 1.9), 42),
    "right34": ((25.6, -9.4, 3.0), (8.4, -0.1, 1.75), 50),
    "shoulder": ((21.5, -5.2, 3.9), (8.0, -0.15, 2.75), 62),
    "window": ((15.2, 1.6, 3.6), (9.9, 0.0, 2.95), 60),
    "plow": ((17.4, 3.4, 0.7), (11.9, 0.35, 0.55), 58),
    "roof": ((-21.0, 7.0, 9.5), (-7.0, 0.0, 3.0), 45),
    "bogie": ((-9.1, 7.4, 1.0), (-9.1, 1.4, 0.8), 42),
    "bogie_front": ((8.4, 7.4, 1.0), (8.4, 1.4, 0.8), 42),
    "doors": ((5.4, 8.0, 2.3), (5.0, 1.6, 2.0), 42),
    "logo": ((-9.5, -8.5, 2.3), (-9.5, -1.6, 2.0), 42),
    "end": ((-18.5, 4.4, 2.4), (-13.0, 0.1, 1.9), 40),
    "saloon": ((-7.3, 0.0, 2.75), (3.0, -0.06, 2.35), 20),
    "cab": ((6.9, 0.0, 2.65), (10.4, 0.1, 2.2), 17),
}


def display():
    return bl.collection("Display")


def _mat(name, col, rough, metal=0.0):
    return bl.principled("Scene_" + name, col, rough, metal, srgb=True)


def track(x0=-60.0, x1=70.0):
    """スラブ軌道とレール（表示用。書き出さない）"""
    c = display()
    conc, bed, rail = _mat("Slab", (112, 109, 103), 0.9), _mat("Ground", (74, 70, 64), 0.95), _mat("Rail", (120, 92, 72), 0.6, 0.5)
    head = _mat("RailHead", (190, 190, 188), 0.25, 0.9)
    ln, xc = x1 - x0, 0.5 * (x0 + x1)
    o = [bl.box("Ground", c, (400, 400, 0.02), (0, 0, -0.86), bed), bl.box("TrackBed", c, (ln, 3.4, 0.30), (xc, 0, -0.70), conc)]
    o += [bl.box("Slab", c, (4.93, 2.34, 0.19), (x0 + 2.5 + 5.0 * i, 0, -0.355), conc, 0.01, 1) for i in range(int(ln / 5.0))]
    for s in (-1, 1):
        y = s * (S.GAUGE / 2 + 0.0325)
        half = [(0.0725, -0.174), (0.0725, -0.163), (0.009, -0.145), (0.009, -0.049), (0.0325, -0.036), (0.0325, -0.006), (0.026, 0.0)]
        o.append(bl.prism("Rail", c, [(y + a, b) for a, b in half] + [(y - a, b) for a, b in half[::-1]], "YZ", x0, x1, rail))
        o.append(bl.box("RailTop", c, (ln, 0.050, 0.001), (xc, y, 0.0), head))
        o += [bl.box("Clip", c, (0.16, 0.36, 0.07), (x0 + 0.3 + 0.625 * i, y, -0.215), conc, 0.0) for i in range(int(ln / 0.625))]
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
    sun.energy, sun.angle = 3.0, math.radians(1.2)
    so = bpy.data.objects.new("Sun", sun)
    display().objects.link(so)
    so.rotation_euler = (math.radians(42), 0, math.radians(130))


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
    sc.cycles.max_bounces = 6
    sc.cycles.use_adaptive_sampling = True
    sc.view_settings.exposure = exposure
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
