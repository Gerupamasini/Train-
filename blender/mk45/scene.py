"""Display scene for the Mk 45 master files: sky, sun, a steel deck under the
mount, perspective cameras and orthographic cameras for the drawing
comparison (Cycles)."""
import math
import os

import bpy
from mathutils import Vector

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HDRI = os.path.join(REPO, "models", "shared", "hdri", "kloofendal_48d_partly_cloudy_puresky_2k.hdr")

# name: (camera location, target, lens or ortho scale, ortho?)
VIEWS = {
    "front34_stbd": ((9.6, -7.4, 5.2), (2.2, 0.0, 1.75), 42, False),
    "front34_port": ((9.0, 8.2, 4.6), (2.2, 0.0, 1.75), 42, False),
    "side_stbd": ((2.6, -19.0, 2.1), (2.6, 0.0, 1.7), 50, False),
    "rear34": ((-8.6, -7.0, 5.0), (0.6, 0.0, 1.6), 40, False),
    "front": ((18.0, 0.0, 2.2), (0.0, 0.0, 1.7), 60, False),
    "top": ((2.6, 0.0, 24.0), (2.6, 0.0, 0.0), 50, False),
    "gunport": ((5.4, -2.6, 3.3), (1.2, 0.0, 2.1), 40, False),
    # orthographic, for the drawing comparison
    "ortho_side": ((2.6, -30.0, 1.7), (2.6, 0.0, 1.7), 11.0, True),
    "ortho_front": ((30.0, 0.0, 1.7), (0.0, 0.0, 1.7), 4.6, True),
    "ortho_top": ((2.6, 0.0, 30.0), (2.6, 0.0, 0.0), 11.0, True),
    "ortho_rear": ((-30.0, 0.0, 1.7), (0.0, 0.0, 1.7), 4.6, True),
}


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


def display():
    c = bpy.data.collections.get("Display")
    if c is None:
        c = bpy.data.collections.new("Display")
        bpy.context.scene.collection.children.link(c)
    return c


def deck(size=30.0):
    """Painted steel deck (dark gray non-skid) at the stand mounting surface."""
    me = bpy.data.meshes.new("Deck")
    h = size / 2
    me.from_pydata([(-h, -h, -0.002), (h, -h, -0.002), (h, h, -0.002), (-h, h, -0.002)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new("Deck", me)
    m = bpy.data.materials.new("Deck")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.045, 0.048, 0.052, 1)
    b.inputs["Roughness"].default_value = 0.85
    me.materials.append(m)
    display().objects.link(ob)
    return ob


def setup_render(samples=64, w=1600, h=1000):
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
    sc.unit_settings.system = "METRIC"


def camera(name, loc, tgt, lens, ortho=False):
    cam = bpy.data.cameras.new(name)
    if ortho:
        cam.type = "ORTHO"
        cam.ortho_scale = lens
    else:
        cam.lens = lens
    cam.clip_end = 500
    o = bpy.data.objects.new(name, cam)
    display().objects.link(o)
    o.location = loc
    d = Vector(tgt) - Vector(loc)
    up = "Y" if abs(d.normalized().z) < 0.99 else "Y"
    o.rotation_euler = d.to_track_quat("-Z", up).to_euler()
    if abs(d.normalized().z) > 0.99:      # straight down: bow to the right of the frame
        o.rotation_euler = (0.0, 0.0, math.radians(0.0))
    return o


def setup(with_deck=True):
    setup_world()
    setup_render()
    if with_deck:
        deck()
    cams = {k: camera("Cam_" + k, *v) for k, v in VIEWS.items()}
    bpy.context.scene.camera = cams["front34_stbd"]
    return cams


def place_cameras():
    for k, (loc, tgt, lens, ortho) in VIEWS.items():
        o = bpy.data.objects.get("Cam_" + k)
        if o is None:
            o = camera("Cam_" + k, loc, tgt, lens, ortho)
        if ortho:
            o.data.type = "ORTHO"
            o.data.ortho_scale = lens
        else:
            o.data.type = "PERSP"
            o.data.lens = lens
        o.location = loc
        d = Vector(tgt) - Vector(loc)
        if abs(d.normalized().z) > 0.99:
            o.rotation_euler = (0.0, 0.0, 0.0)
        else:
            o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def render_views(outdir, prefix, views=None, samples=64, w=1600, h=1000):
    os.makedirs(outdir, exist_ok=True)
    setup_render(samples, w, h)
    sc = bpy.context.scene
    for k in (views or VIEWS):
        sc.camera = bpy.data.objects["Cam_" + k]
        sc.render.filepath = os.path.join(outdir, f"{prefix}_{k}.png")
        bpy.ops.render.render(write_still=True)
        print("[mk45] rendered", prefix, k, flush=True)
