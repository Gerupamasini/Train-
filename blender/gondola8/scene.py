"""Display scene for the gondola master file: sky (HDRI), sun and cameras
round the hanging cabin (Cycles).  No ground: the cabin hangs on the rope
(origin = rope axis, cabin bottom at Z -4.15)."""
import math
import os

import bpy
from mathutils import Vector

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HDRI = os.path.join(REPO, "models", "shared", "hdri", "kloofendal_48d_partly_cloudy_puresky_2k.hdr")

# name: (camera location, target, lens)
VIEWS = {
    "front34_door": ((6.6, -6.2, -0.9), (0.0, -0.1, -2.15), 40),
    "front34_left": ((6.6, 6.2, -1.1), (0.0, -0.1, -2.15), 40),
    "side_door": ((0.0, -11.5, -2.1), (0.0, 0.0, -2.1), 45),
    "front": ((11.5, 0.0, -2.1), (0.0, 0.0, -2.1), 45),
    "rear34": ((-6.6, -5.8, -0.6), (0.0, -0.1, -2.15), 40),
    "below": ((4.2, -4.4, -7.4), (0.0, -0.1, -2.6), 40),
    "top": ((0.0, 0.0, 9.0), (0.0, 0.0, -2.0), 40),
    "grip": ((1.5, -2.1, 0.55), (0.0, -0.15, -0.20), 40),
}


def display():
    c = bpy.data.collections.get("Display")
    if c is None:
        c = bpy.data.collections.new("Display")
        bpy.context.scene.collection.children.link(c)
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
    bg.inputs["Strength"].default_value = strength
    sc.world = w
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy = 3.0
    sun.angle = math.radians(1.5)
    so = bpy.data.objects.new("Sun", sun)
    display().objects.link(so)
    so.rotation_euler = (math.radians(40), 0, math.radians(-55))


def setup_render(samples=48, w=1400, h=1000):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.use_adaptive_sampling = True
    sc.render.resolution_x = w
    sc.render.resolution_y = h
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "None"


def aim(o, loc, tgt):
    o.location = loc
    d = Vector(tgt) - Vector(loc)
    if abs(d.normalized().z) > 0.99:          # straight down: travel direction to the right
        o.rotation_euler = (0.0, 0.0, 0.0)
    else:
        o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def camera(name, loc, tgt, lens):
    cam = bpy.data.cameras.new(name)
    cam.lens = lens
    cam.clip_end = 300
    o = bpy.data.objects.new(name, cam)
    display().objects.link(o)
    aim(o, loc, tgt)
    return o


def setup():
    setup_world()
    setup_render()
    cams = {k: camera("Cam_" + k, *v) for k, v in VIEWS.items()}
    bpy.context.scene.camera = cams["front34_door"]
    return cams


def place_cameras():
    for k, (loc, tgt, lens) in VIEWS.items():
        o = bpy.data.objects.get("Cam_" + k)
        if o is None:
            o = camera("Cam_" + k, loc, tgt, lens)
        o.data.lens = lens
        aim(o, loc, tgt)


def render_views(outdir, prefix, views=None, samples=48, w=1400, h=1000):
    os.makedirs(outdir, exist_ok=True)
    setup_render(samples, w, h)
    sc = bpy.context.scene
    for k in (views or VIEWS):
        sc.camera = bpy.data.objects["Cam_" + k]
        sc.render.filepath = os.path.join(outdir, f"{prefix}_{k}.png")
        bpy.ops.render.render(write_still=True)
        print("[gondola8] rendered", prefix, k, flush=True)
