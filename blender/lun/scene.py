"""Display scene for the Lun master file: sky, sun, calm sea, cameras and
preview renders (Cycles)."""
import math
import os

import bpy
from mathutils import Vector

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HDRI = os.path.join(REPO, "models", "shared", "hdri", "kloofendal_48d_partly_cloudy_puresky_2k.hdr")

# name: (camera location, target, lens)   (Blender frame, metres:
# X = vehicle y (port +), Y = s - 36 (aft +), Z = height above the keel)
VIEWS = {
    "front34_port": ((58.0, -88.0, 24.0), (0.0, -3.0, 7.0), 40),
    "front34_stbd": ((-64.0, -80.0, 12.0), (0.0, -2.0, 7.0), 40),
    "side_port": ((128.0, 1.0, 9.0), (0.0, 1.0, 9.0), 50),
    "rear34": ((-72.0, 92.0, 32.0), (0.0, 6.0, 8.0), 40),
    "top": ((0.0, 0.0, 195.0), (0.0, 0.5, 8.0), 40),
    "front": ((0.0, -120.0, 8.0), (0.0, 0.0, 8.0), 50),
    "nose_detail": ((-15.0, -54.0, 9.5), (0.0, -30.5, 6.6), 45),
    "flight_deck": ((0.0, -28.6, 7.05), (0.0, -31.4, 6.62), 15),
    "engines": ((26.0, -52.0, 9.5), (5.0, -25.5, 6.3), 40),
    "launchers": ((30.0, -6.0, 21.0), (0.0, -5.0, 9.0), 35),
    "fwd_gun": ((11.0, -29.0, 11.5), (0.0, -20.6, 9.0), 50),
    "tail": ((-30.0, 58.0, 12.0), (0.0, 23.0, 12.0), 35),
}
DEBUG_VIEWS = {
    "stem": ((-9.0, -44.0, 2.5), (0.0, -31.0, 3.0), 40),
    "below": ((20.0, -30.0, -6.0), (0.0, -10.0, 2.0), 35),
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
    sun.energy = 3.2
    sun.angle = math.radians(1.5)
    so = bpy.data.objects.new("Sun", sun)
    sc.collection.objects.link(so)
    so.rotation_euler = (math.radians(42), 0, math.radians(35))


def sea(z=1.2, size=1500.0):
    """Calm sea plane: dark blue-green water with procedural ripples."""
    me = bpy.data.meshes.new("Sea")
    h = size / 2
    me.from_pydata([(-h, -h, z), (h, -h, z), (h, h, z), (-h, h, z)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new("Sea", me)
    m = bpy.data.materials.new("Sea")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.010, 0.030, 0.035, 1)
    b.inputs["Roughness"].default_value = 0.06
    b.inputs["IOR"].default_value = 1.33
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.35
    nz.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.18
    nt.links.new(nz.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    me.materials.append(m)
    c = bpy.data.collections.get("Display") or bpy.data.collections.new("Display")
    if c.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(c)
    c.objects.link(ob)
    return ob


def setup_render(samples=64, w=1920, h=1080):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.use_adaptive_sampling = True
    sc.render.resolution_x = w
    sc.render.resolution_y = h
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast" if False else "None"
    sc.unit_settings.system = "METRIC"


def camera(name, loc, tgt, lens):
    cam = bpy.data.cameras.new(name)
    cam.lens = lens
    cam.clip_end = 2000
    o = bpy.data.objects.new(name, cam)
    c = bpy.data.collections.get("Display")
    if c is None:
        c = bpy.data.collections.new("Display")
        bpy.context.scene.collection.children.link(c)
    c.objects.link(o)
    o.location = loc
    d = Vector(tgt) - Vector(loc)
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return o


def setup(with_sea=True):
    setup_world()
    setup_render()
    if with_sea:
        sea()
    cabin_light()
    cams = {k: camera("Cam_" + k, *v) for k, v in VIEWS.items()}
    bpy.context.scene.camera = cams["front34_port"]
    return cams


def cabin_light():
    """Soft ceiling light in the flight deck (the cabin is dark otherwise)."""
    if bpy.data.objects.get("CabinLight") is not None:
        return
    li = bpy.data.lights.new("CabinLight", "AREA")
    li.shape = "RECTANGLE"
    li.size, li.size_y = 1.6, 0.5
    li.energy = 45.0
    li.color = (1.0, 0.93, 0.82)
    o = bpy.data.objects.new("CabinLight", li)
    c = bpy.data.collections.get("Display")
    if c is None:
        c = bpy.data.collections.new("Display")
        bpy.context.scene.collection.children.link(c)
    c.objects.link(o)
    o.location = (0.0, 7.0 - 36.0, 7.22)     # s 7.0, just under the ceiling


def place_cameras():
    """Move the cameras of an opened master file to the current VIEWS."""
    cabin_light()
    for k, (loc, tgt, lens) in VIEWS.items():
        o = bpy.data.objects.get("Cam_" + k)
        if o is None:
            o = camera("Cam_" + k, loc, tgt, lens)
        o.data.lens = lens
        o.location = loc
        o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def render_views(outdir, views=None, samples=96, w=1920, h=1080):
    os.makedirs(outdir, exist_ok=True)
    setup_render(samples, w, h)
    sc = bpy.context.scene
    for k in (views or VIEWS):
        sc.camera = bpy.data.objects["Cam_" + k]
        sc.render.filepath = os.path.join(outdir, f"lun_{k}.png")
        bpy.ops.render.render(write_still=True)
        print("[lun] rendered", k, flush=True)
