"""Display scene shared by the models: track (ballasted or slab track, any
gauge), ground, sky (HDRI + sun), cameras and Cycles render settings."""
import math
import os

import bpy
from mathutils import Vector

from lib import bl

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # repo root
HDRI = os.path.join(REPO, "models", "shared", "hdri", "kloofendal_48d_partly_cloudy_puresky_2k.hdr")


def _ballast_material():
    m = bpy.data.materials.new("Ballast")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 28.0
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.10, 0.10, 0.10, 1)
    ramp.color_ramp.elements[1].color = (0.42, 0.40, 0.37, 1)
    nt.links.new(vor.outputs["Distance"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.9
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.8
    nt.links.new(vor.outputs["Distance"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def build_track(gauge=1.067, length=60.0, slab=False):
    """Track along X at z = 0 (top of rail).  slab: concrete slab track
    (Shinkansen) instead of sleepers on ballast."""
    c = bl.collection("Display")
    rail_m = bl.principled("Rail", (0.30, 0.22, 0.16), 0.6, 0.6)
    head_m = bl.principled("RailHead", (0.62, 0.60, 0.58), 0.25, 1.0)
    sleeper_m = bl.principled("Sleeper_Concrete", (0.48, 0.47, 0.44), 0.85)
    ground_m = bl.principled("Ground", (0.22, 0.21, 0.17), 0.95)
    # 50N / 60 kg-ish rail profile (height 0.153 / 0.174)
    rh = 0.174 if slab else 0.153
    prof = [(-0.065, -rh), (0.065, -rh), (0.065, -rh + 0.013), (0.012, -0.12), (0.008, -0.04), (0.032, -0.03),
            (0.032, 0.0), (-0.032, 0.0), (-0.032, -0.03), (-0.008, -0.04), (-0.012, -0.12), (-0.065, -rh + 0.013)]
    for sgn in (-1, 1):
        y = sgn * (gauge / 2 + 0.032)
        pts = [(py + y, pz) for py, pz in prof]
        bl.prism("Rail", c, pts, "YZ", -length / 2, length / 2, rail_m)
        bl.box("RailHead", c, (length, 0.064, 0.004), (0, y, -0.002), head_m)
    if slab:
        # track slabs (4.93 m x 2.34 m x 0.19 m) on cement-asphalt mortar and
        # the concrete roadbed, rail fastenings every 0.625 m
        sl, fx = [], []
        n = int(length / 4.95) + 1
        for k in range(n):
            x = -length / 2 + 2.475 + k * 4.95
            sl.append(bl.box("slab", c, (4.93, 2.34, 0.19), (x, 0, -rh - 0.04 - 0.095), sleeper_m, bevel=0.01))
        bl.join(sl, "TrackSlabs")
        for k in range(int(length / 0.625)):
            x = -length / 2 + 0.31 + k * 0.625
            for sgn in (-1, 1):
                fx.append(bl.box("fastening", c, (0.16, 0.36, 0.04), (x, sgn * (gauge / 2 + 0.032), -rh - 0.02),
                                 bl.principled("Fastening", (0.06, 0.06, 0.06), 0.6), bevel=0.005))
        bl.join(fx, "Fastenings")
        bl.box("Roadbed", c, (length, 5.2, 0.30), (0, 0, -rh - 0.04 - 0.19 - 0.15 - 0.03), ground_m)
        bl.box("Ground", c, (400, 400, 0.1), (0, 0, -rh - 0.04 - 0.19 - 0.33), ground_m)
        return c
    n = int(length / 0.6)
    sl = []
    for k in range(n):
        x = -length / 2 + 0.3 + k * 0.6
        sl.append(bl.box("sleeper", c, (0.24, gauge + 0.933, 0.17), (x, 0, -0.153 - 0.085), sleeper_m, bevel=0.02))
    bl.join(sl, "Sleepers")
    # ballast bed (trapezoid)
    hw = gauge / 2 + 1.3665
    bal = [(-hw, -0.153 - 0.30), (hw, -0.153 - 0.30), (hw - 0.45, -0.153 - 0.04), (-hw + 0.45, -0.153 - 0.04)]
    bl.prism("Ballast", c, bal, "YZ", -length / 2, length / 2, _ballast_material())
    bl.box("Ground", c, (400, 400, 0.1), (0, 0, -0.153 - 0.34), ground_m)
    return c


def setup_world(strength=1.0, rot_deg=150.0):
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
    else:
        bg.inputs["Color"].default_value = (0.5, 0.65, 0.9, 1)
    bg.inputs["Strength"].default_value = strength
    sc.world = w
    # sun matching the HDRI sun direction (adds crisp shadows)
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy = 3.5
    sun.angle = math.radians(1.5)
    so = bpy.data.objects.new("Sun", sun)
    bl.collection("Display").objects.link(so)
    so.rotation_euler = (math.radians(42), 0, math.radians(rot_deg - 120))
    return w


def setup_render(samples=128, w=1920, h=1080):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 8
    sc.cycles.transmission_bounces = 8
    sc.cycles.use_adaptive_sampling = True
    sc.render.resolution_x = w
    sc.render.resolution_y = h
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.render.image_settings.file_format = "PNG"
    return sc


def camera(name, loc, target, lens=35.0):
    cam = bpy.data.cameras.new(name)
    cam.lens = lens
    cam.clip_start = 0.05
    cam.clip_end = 500
    o = bpy.data.objects.new(name, cam)
    bl.collection("Display").objects.link(o)
    o.location = loc
    d = Vector(target) - Vector(loc)
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return o


def render_views(out_dir, views, prefix, names=None, samples=None, w=None, h=None):
    """Render `views` {name: (camera location, target, lens mm)} (only
    `names` if given) to <out_dir>/<prefix>_<name>.png."""
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    if samples:
        sc.cycles.samples = samples
    if w:
        sc.render.resolution_x = w
        sc.render.resolution_y = h
    paths = []
    for nm, (loc, tgt, lens) in views.items():
        if names and nm not in names:
            continue
        cam = bpy.data.objects.get("Cam_" + nm) or camera("Cam_" + nm, loc, tgt, lens)
        sc.camera = cam
        sc.render.filepath = os.path.join(out_dir, f"{prefix}_{nm}.png")
        bpy.ops.render.render(write_still=True)
        paths.append(sc.render.filepath)
    return paths
