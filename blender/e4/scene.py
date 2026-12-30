"""表示用の場面: 空、太陽、線路、カメラ（Cycles）。"""
import math
import os

import bpy
from mathutils import Vector

import spec as S
from lib import bl

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HDRI = os.path.join(REPO, "models", "shared", "hdri", "kloofendal_48d_partly_cloudy_puresky_2k.hdr")

# 名前: (号車, カメラの位置, 注視点, 焦点距離 mm)。位置はその車両の座標（中心が原点、1 号車は自分の先端が +x）
VIEWS = {
    "front34": (8, (25.0, 8.4, 2.3), (6.4, 0.3, 1.95), 46),
    "side": (8, (0.0, 40.0, 2.3), (0.0, 0.0, 2.1), 52),
    "front": (8, (44.0, 0.0, 2.6), (0.0, 0.0, 2.2), 130),
    "nose": (8, (17.6, 5.6, 2.3), (10.4, 0.2, 1.75), 45),
    "nose_top": (8, (16.0, 3.8, 6.6), (9.0, 0.0, 2.4), 45),
    "lamp": (8, (13.2, 4.6, 2.5), (9.9, 1.0, 2.15), 70),
    "tail": (1, (13.2, 4.6, 2.5), (9.9, 1.0, 2.15), 70),
    "nose_low": (8, (16.0, 3.2, 0.9), (11.6, 0.2, 0.75), 50),
    "doors": (8, (4.2, 8.2, 2.4), (4.2, 1.5, 2.3), 45),
    "logo": (8, (-10.6, 8.2, 2.9), (-10.6, 1.5, 2.8), 45),
    "cab": (8, (6.35, 0.05, 3.12), (8.6, 0.12, 2.42), 18),
    "train": (8, (36.0, 14.0, 5.0), (0.0, 2.1, 1.3), 41),
    "tail34": (1, (25.0, -8.4, 2.3), (6.4, -0.3, 1.95), 46),
    "panta": (4, (-19.0, 6.6, 8.2), (-11.2, 0.0, 4.2), 50),
    "roof": (6, (-24.0, 7.0, 10.5), (-8.0, 0.0, 3.4), 40),
    "joint": (6, (-12.5, 8.4, 2.6), (-12.5, 1.5, 2.45), 42),
    "gap_top": (7, (-15.5, 3.0, 7.5), (-12.4, 0.0, 4.2), 40),
    "vents": (3, (-9.6, -8.6, 2.6), (-9.6, -1.5, 2.45), 42),
    "bogie": (6, (-8.75, 6.4, 0.95), (-8.75, 1.4, 0.75), 45),
    "saloon": (7, (-5.35, 0.0, 3.72), (1.0, 0.0, 3.25), 18),
    "saloon_up3": (2, (-5.35, 0.0, 3.72), (1.0, 0.0, 3.20), 18),
    "saloon_up": (5, (-5.35, 0.0, 3.72), (1.0, 0.0, 3.20), 18),
    "saloon_low": (5, (-5.35, -0.24, 1.86), (1.0, -0.24, 1.35), 18),
    "saloon_flat": (2, (-11.70, 0.0, 2.55), (-8.0, 0.0, 2.05), 18),
}
VIEWS.update({f"car{n}{s}": (n, (0.0, 34.0 * g * (-1 if n == 1 else 1), 2.4), (0.0, 0.0, 2.35), 45) for n in range(1, 9) for s, g in (("b", 1), ("a", -1))})


# 連結器カバーを開いた姿で描く視点
OPEN = {
    "open": (8, (16.6, 2.9, 2.35), (12.1, 0.05, 1.25), 45),
    "open_front": (8, (17.6, 0.0, 1.55), (12.2, 0.0, 1.22), 55),
    "coupler": (8, (14.35, 0.85, 1.72), (12.2, 0.0, 1.20), 35),
}
VIEWS.update(OPEN)
# 16 両編成の視点（8 号車と 9 号車の連結面は、8 号車の座標で x = 12.50）
VIEWS16 = {
    "joint16": (8, (15.6, 7.2, 3.3), (12.3, 0.0, 1.75), 35),
    "joint16_side": (8, (12.5, 15.0, 2.0), (12.5, 0.0, 2.0), 40),
    "train16": (16, (36.0, 14.0, 5.0), (0.0, 2.1, 1.3), 41),
}


def display():
    return bl.collection("Display")


def _mat(name, col, rough, metal=0.0):
    return bl.principled("Scene_" + name, col, rough, metal, srgb=True)


def track(x0=-135.0, x1=135.0):
    """スラブ軌道とレール（表示用。書き出さない）"""
    c = display()
    conc, bed, rail = _mat("Slab", (112, 109, 103), 0.9), _mat("Ground", (74, 70, 64), 0.95), _mat("Rail", (120, 92, 72), 0.6, 0.5)
    head = _mat("RailHead", (190, 190, 188), 0.25, 0.9)
    ln, xc = x1 - x0, 0.5 * (x0 + x1)
    o = [bl.box("Ground", c, (1600, 1600, 0.02), (0, 0, -0.86), bed), bl.box("TrackBed", c, (ln, 3.4, 0.30), (xc, 0, -0.70), conc)]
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


def setup(sets=1):
    world()
    track(-135.0 * sets, 135.0 * sets)
    cams = {}
    for k, (no, loc, tgt, lens) in {**VIEWS, **(VIEWS16 if sets > 1 else {})}.items():
        m = next(o for o in bpy.data.objects if o.type == "EMPTY" and o.name.startswith(f"Car{no}_")).matrix_world
        cams[k] = camera("Cam_" + k, m @ Vector(loc), m @ Vector(tgt), lens)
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
