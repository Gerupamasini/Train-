"""表示用の場面: 空、太陽、線路（バラスト軌道、狭軌）、カメラ（Cycles）。書き出しには含めない。"""
import math
import os

import bpy
import numpy as np
from mathutils import Vector

import spec as S
from lib import bl

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HDRI = os.path.join(REPO, "models", "shared", "hdri", "kloofendal_48d_partly_cloudy_puresky_2k.hdr")

# 名前: (車両, カメラの位置, 注視点, 焦点距離 mm)。位置はその車両の座標（中心が原点、クハは自分の先頭が +x）
VIEWS = {
    "front34": ("Mc", (21.0, 7.6, 2.5), (5.6, 0.5, 1.95), 46),
    "train": ("Mc", (30.0, 12.0, 4.6), (-3.0, 0.8, 1.5), 40),
    "side": ("Mc", (0.0, 34.0, 2.3), (0.0, 0.0, 2.05), 54),
    "side_r": ("Mc", (0.0, -34.0, 2.3), (0.0, 0.0, 2.05), 54),
    "side_m": ("M", (0.0, 34.0, 2.3), (0.0, 0.0, 2.05), 54),
    "side_t": ("T", (0.0, -34.0, 2.3), (0.0, 0.0, 2.05), 54),
    "front": ("Mc", (30.0, 0.0, 2.3), (0.0, 0.0, 2.05), 150),
    "face": ("Mc", (14.6, 2.9, 2.35), (9.6, 0.15, 2.15), 44),
    "face_low": ("Mc", (13.4, 2.2, 0.95), (9.6, 0.15, 0.95), 42),
    "tail34": ("T", (21.0, -7.6, 2.5), (5.6, -0.5, 1.95), 46),
    "tail_face": ("T", (14.6, -2.9, 2.35), (9.6, -0.15, 2.15), 44),
    "top34": ("Mc", (17.5, 6.8, 8.0), (3.0, 0.2, 3.0), 42),
    "panta": ("Mc", (-14.4, 5.4, 6.4), (-7.2, 0.0, 4.1), 46),
    "roof": ("M", (13.0, 6.0, 7.2), (1.0, 0.0, 3.5), 44),
    "door": ("Mc", (5.4, 6.2, 2.3), (5.4, 1.4, 2.2), 38),
    "crew": ("Mc", (9.8, 4.6, 2.35), (7.6, 1.4, 2.25), 44),
    "bogie": ("Mc", (7.0, 5.4, 0.95), (7.0, 1.0, 0.68), 48),
    "bogie_t": ("T", (7.0, 5.4, 0.95), (7.0, 1.0, 0.68), 48),
    "under": ("Mc", (1.4, 8.6, 1.0), (1.4, 1.2, 0.72), 42),
    "under_r": ("Mc", (1.4, -8.6, 1.0), (1.4, -1.2, 0.72), 42),
    "under_m": ("M", (0.8, -8.6, 1.0), (0.8, -1.2, 0.72), 42),
    "joint": ("Mc", (-10.0, 6.8, 2.3), (-10.0, 1.2, 2.05), 42),
    "saloon": ("M", (5.05, 0.02, 2.80), (-3.0, 0.0, 2.30), 20),
    "seats": ("M", (5.2, -0.55, 2.62), (2.6, 0.75, 1.90), 24),
    "end": ("Mc", (-4.6, 0.05, 2.70), (-9.6, 0.0, 2.25), 22),
    "cab": ("Mc", (7.95, 0.62, 2.95), (9.6, 0.84, 2.45), 20),
}


def display():
    return bl.collection("Display")


def _mat(name, col, rough, metal=0.0):
    return bl.principled("Scene_" + name, col, rough, metal, srgb=True)


def ballast():
    """砕石らしい、細かい凹凸と色むら（シェーダー）"""
    m = _mat("Ballast", (118, 108, 98), 0.95)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    v = nt.nodes.new("ShaderNodeTexVoronoi")
    v.inputs["Scale"].default_value = 17.0
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tc.outputs["Object"], v.inputs["Vector"])
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].color = (*bl.srgb_to_lin((74, 64, 56)), 1)
    r.color_ramp.elements[1].color = (*bl.srgb_to_lin((168, 156, 142)), 1)
    nt.links.new(v.outputs["Color"], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], b.inputs["Base Color"])
    p = nt.nodes.new("ShaderNodeBump")
    p.inputs["Distance"].default_value, p.inputs["Strength"].default_value = .03, 1.0
    p.invert = True
    nt.links.new(v.outputs["Distance"], p.inputs["Height"])
    nt.links.new(p.outputs["Normal"], b.inputs["Normal"])
    return m


def track(x0=-90.0, x1=90.0):
    """バラスト軌道、PC まくらぎ、レール（表示用）"""
    c = display()
    conc, bed, stone, rail = _mat("Tie", (134, 128, 118), 0.9), _mat("Ground", (98, 96, 70), 0.95), ballast(), _mat("Rail", (112, 78, 56), 0.7, 0.4)
    head = _mat("RailHead", (190, 190, 188), 0.25, 0.9)
    ln, xc = x1 - x0, 0.5 * (x0 + x1)
    o = [bl.box("Ground", c, (500, 500, 0.02), (0, 0, -0.62), bed)]
    o.append(bl.prism("Ballast", c, [(-2.3, -.61), (-1.55, -.20), (1.55, -.20), (2.3, -.61)], "YZ", x0, x1, stone))
    n = int(ln / .60)
    o += [bl.box("Tie", c, (0.24, 2.0, 0.17), (x0 + .30 + .60 * i, 0, -0.245), conc, 0.015, 1) for i in range(n)]
    for s in (-1, 1):
        y = s * (S.GAUGE / 2 + 0.0325)
        half = [(0.0635, -0.153), (0.0635, -0.143), (0.008, -0.128), (0.008, -0.046), (0.0325, -0.034), (0.0325, -0.006), (0.026, 0.0)]
        o.append(bl.prism("Rail", c, [(y + a, b) for a, b in half] + [(y - a, b) for a, b in half[::-1]], "YZ", x0, x1, rail))
        o.append(bl.box("RailTop", c, (ln, 0.050, 0.001), (xc, y, 0.0), head))
        o += [bl.box("Clip", c, (0.09, 0.26, 0.05), (x0 + .30 + .60 * i, y, -0.145), rail, 0.0) for i in range(n)]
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
    for name, e, rot in (("Sun", 3.0, (46, 0, 122)),):
        sun = bpy.data.lights.new(name, "SUN")
        sun.energy, sun.angle = e, math.radians(1.2)
        so = bpy.data.objects.new(name, sun)
        display().objects.link(so)
        so.rotation_euler = np.radians(rot)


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
    cams = {}
    for k, (car, loc, tgt, lens) in VIEWS.items():
        no = S.CARS.index(car) + 1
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
