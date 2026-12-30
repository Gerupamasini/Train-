"""表示用の場面: 空、太陽、線路、カメラ（Cycles）。"""
import math
import os

import bpy
from mathutils import Vector

import spec as S
from lib import bl

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HDRI = os.path.join(REPO, "models", "shared", "hdri", "kloofendal_48d_partly_cloudy_puresky_2k.hdr")


def views(variant):
    """{名前: (カメラの位置, 注視点, 焦点距離 mm)}。x は、先頭車の先端 (half)、車両の中心 (c)、連結面から決める"""
    nos = sorted(S.CARS[variant])
    n = len(nos)
    half = (2 * S.HEAD_LEN + (n - 2) * S.CAR_LEN) / 2
    c = {no: half - S.HEAD_LEN - (i - .5) * S.CAR_LEN for i, no in enumerate(nos)}
    c[nos[0]], c[nos[-1]] = half - S.HEAD_LEN / 2, S.HEAD_LEN / 2 - half
    at = lambda x0, *q: tuple((x0 + p[0],) + p[1:] if isinstance(p, tuple) else p for p in q)
    k, L = half / 100.7, S.CAR_LEN
    W, D = S.SHAPE_W, S.STYLE_D                                                        # 前面窓の前後の位置、扉の位置
    green = next(q for q in nos if S.CARS[variant][q]["kind"] in ("e515", "e611"))
    pan = next(q for q in nos if S.CARS[variant][q].get("panta"))
    ord_ = nos[1] if S.ID == "e5" else nos[2]
    joint = c[nos[1]] - L / 2
    px = c[pan] + (L / 2 - S.PANTA) * (1 if S.CARS[variant][pan]["panta"] == "F" else -1)
    out = {
        "whole": ((260 * k, 70 * k, 30 * k), (24 * k, 0.0, 0.8), 118),
        "train": ((half + 19, 10.0, 3.4), (half - 21, 0.4, 1.5), 42),
        "train_rear": ((-half - 19, 10.0, 3.4), (21 - half, 0.4, 1.5), 42),
        "front34": at(half, (12.5, 9.2, 2.4), (-6.0, 0.1, 1.55), 48),
        "side": at(c[nos[0]], (0.0, 42.0, 2.1), (0.0, 0.0, 1.85), 54 * 26.5 / S.HEAD_LEN),
        "side_last": at(c[nos[-1]], (0.0, -42.0, 2.1), (0.0, 0.0, 1.85), 54 * 26.5 / S.HEAD_LEN),
        "side_middle": at(c[ord_], (0.0, 42.0, 2.4), (0.0, 0.0, 2.2), 54 * 25 / L),
        "side_panta": at(c[pan], (0.0, 42.0, 2.8), (0.0, 0.0, 2.5), 52 * 25 / L),
        "side_green": at(c[green], (0.0, 42.0, 2.1), (0.0, 0.0, 1.85), 54 * 25 / (S.HEAD_LEN if S.ID == "e6" else L)),
        "front": at(half, (50.0, 0.0, 2.2), (-4.0, 0.0, 1.75), 400),
        "nose": at(half, (6.5, 5.2, 2.2), (-3.6, 0.25, 1.55), 38),
        "nose_side": at(half, (-W, 19.0, 1.9), (-W, 0.0, 1.85), 42),
        "nose_top": at(half, (5.5, 4.6, 6.8), (-5.2, 0.0, 1.8), 38),
        "nose_last": at(-half, (-6.5, -5.2, 2.2), (3.6, -0.25, 1.55), 38),
        "window": at(half, (-W + 6.0, 1.9, 3.9), (-W, 0.0, 2.65), 58),
        "lamp": at(half, (-W + 5.0, 2.7, 2.7), (-W + .3, 0.55, 2.35), 70),
        "plow": at(half, (3.2, 3.2, 0.75), (-1.9, 0.35, 0.55), 58),
        "panta": at(px, (6.0, 7.6, 7.4), (0.0, 0.0, 4.0), 42),
        "panta_side": at(px, (0.0, 16.0, 4.3), (0.0, 0.0, 3.9), 50),
        "roof": at(px, (-22.0, 7.5, 11.5), (3.0, 0.0, 3.2), 38),
        "joint": at(joint, (2.6, 7.4, 2.4), (0.0, 1.4, 2.0), 36),
        "bogie": at(joint - .5 * (L - S.BOGIE_CC), (0.0, 7.4, 0.55), (0.0, 1.0, 0.75), 42),
        "doors": at(half - D, (0.0, 8.0, 2.3), (0.0, 1.6, 2.1), 42),
        "logo": at(half - S.LOGO_D, (0.0, 8.5, 2.4), (0.0, 1.6, 2.25), 50),
        "saloon": at(c[ord_], (-.30 * L, 0.0, 2.65), (1.0, -0.06, 2.3), 20),
        "saloon_green": at(c[green], (-.24 * L if S.ID == "e5" else -8.8, 0.0, 2.65), (3.0 if S.ID == "e5" else -1.0, 0.0, 2.25), 20),
        "cab": at(half, (-S.CAB["back"] + .25, 0.0, 2.75 + S.CAB["dz"]), (-S.CAB["front"] - .5, 0.1, 2.25 + S.CAB["dz"]), 17),
    }
    if S.ID == "e5":
        out["saloon_gran"] = at(c[nos[-1]], (9.4, 0.0, 2.65), (2.0, 0.0, 2.2), 20)
    return out


def display():
    return bl.collection("Display")


def _mat(name, col, rough, metal=0.0):
    return bl.principled("Scene_" + name, col, rough, metal, srgb=True)


def track(x0=-170.0, x1=170.0):
    """スラブ軌道とレール（表示用。書き出さない）"""
    c = display()
    conc, bed, rail = _mat("Slab", (112, 109, 103), 0.9), _mat("Ground", (74, 70, 64), 0.95), _mat("Rail", (120, 92, 72), 0.6, 0.5)
    head = _mat("RailHead", (190, 190, 188), 0.25, 0.9)
    ln, xc = x1 - x0, 0.5 * (x0 + x1)
    o = [bl.box("Ground", c, (900, 900, 0.02), (0, 0, -0.86), bed), bl.box("TrackBed", c, (ln, 3.4, 0.30), (xc, 0, -0.70), conc)]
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
    cam.clip_start, cam.clip_end = 0.05, 1500
    o = bpy.data.objects.new(name, cam)
    display().objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


def setup(variant):
    world()
    track()
    cams = {k: camera("Cam_" + k, *v) for k, v in views(variant).items()}
    sc = bpy.context.scene
    sc.camera = cams["train"]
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
