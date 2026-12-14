"""Display scene for the 127/54 Compact master file: sky, sun, a deck patch,
cameras for the five main views and obliques, and preview renders (Cycles).

Cameras are given in the gun frame (f forward, s port, z up) and converted.
Orthographic views ("ortho": scale in metres across the frame) are the
ones used to lay the outline over the maker's drawing (compare.py)."""
import math
import os

import bpy
from mathutils import Vector

from frame import P

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HDRI = os.path.join(REPO, "models", "shared", "hdri", "kloofendal_48d_partly_cloudy_puresky_2k.hdr")

# name: (camera (f, s, z), target (f, s, z), lens mm or ("ortho", width m))
VIEWS = {
    "front34_port": ((14.0, 9.5, 5.5), (1.0, 0.0, 2.0), 50),
    "rear34_stbd": ((-13.0, -9.0, 6.5), (-0.5, 0.0, 2.0), 50),
    "front": ((30.0, 0.0, 2.1), (0.0, 0.0, 2.1), ("ortho", 7.0)),
    "side_port": ((1.2, 30.0, 2.1), (1.2, 0.0, 2.1), ("ortho", 12.0)),
    "side_stbd": ((1.2, -30.0, 2.1), (1.2, 0.0, 2.1), ("ortho", 12.0)),
    "rear": ((-30.0, 0.0, 2.1), (0.0, 0.0, 2.1), ("ortho", 7.0)),
    "top": ((1.2, 0.0, 30.0), (1.2, 0.0, 0.0), ("ortho", 12.0)),
    "bottom": ((1.2, 0.0, -30.0), (1.2, 0.0, 0.0), ("ortho", 12.0)),
    "slot_detail": ((6.5, 2.2, 5.2), (1.4, 0.0, 3.0), 50),
    "door_detail": ((-0.4, 7.0, 2.2), (-0.6, 2.0, 1.4), 45),
}


def _display():
    c = bpy.data.collections.get("Display")
    if c is None:
        c = bpy.data.collections.new("Display")
    if c.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(c)
    return c


def setup_world(strength=1.0, rot_deg=150.0, sun=True):
    sc = bpy.context.scene
    w = bpy.data.worlds.get("Sky") or bpy.data.worlds.new("Sky")
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    if os.path.exists(HDRI) and not any(n.type == "TEX_ENVIRONMENT" for n in nt.nodes):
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
    if sun and bpy.data.objects.get("Sun") is None:
        li = bpy.data.lights.new("Sun", "SUN")
        li.energy = 3.0
        li.angle = math.radians(2.0)
        so = bpy.data.objects.new("Sun", li)
        _display().objects.link(so)
        so.rotation_euler = (math.radians(48), 0, math.radians(-35))


def deck(size=30.0):
    if bpy.data.objects.get("Deck") is not None:
        return
    me = bpy.data.meshes.new("Deck")
    h = size / 2
    me.from_pydata([(-h, -h, 0), (h, -h, 0), (h, h, 0), (-h, h, 0)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new("Deck", me)
    m = bpy.data.materials.new("Deck")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.16, 0.17, 0.18, 1)
    b.inputs["Roughness"].default_value = 0.8
    me.materials.append(m)
    _display().objects.link(ob)


def setup_render(samples=32, w=1600, h=900, transparent=False):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.use_adaptive_sampling = True
    sc.render.resolution_x = w
    sc.render.resolution_y = h
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = transparent
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "None"


def camera(name, loc, tgt, lens):
    cam = bpy.data.cameras.get(name) or bpy.data.cameras.new(name)
    cam.clip_end = 500
    if isinstance(lens, tuple):
        cam.type = "ORTHO"
        cam.ortho_scale = lens[1]
    else:
        cam.type = "PERSP"
        cam.lens = lens
    o = bpy.data.objects.get(name)
    if o is None:
        o = bpy.data.objects.new(name, cam)
        _display().objects.link(o)
    o.location = P(*loc)
    d = P(*tgt) - P(*loc)
    up = "Y"
    if abs(d.normalized().z) > 0.99:
        # straight up/down: keep the muzzle (-Y) to the right of the frame
        o.rotation_euler = (0.0, 0.0, math.radians(90)) if d.z < 0 else (math.radians(180), 0.0, math.radians(90))
    else:
        o.rotation_euler = d.to_track_quat("-Z", up).to_euler()
    return o


def place_cameras(views=None):
    for k, (loc, tgt, lens) in (views or VIEWS).items():
        camera("Cam_" + k, loc, tgt, lens)


def setup(with_deck=True):
    setup_world()
    setup_render()
    if with_deck:
        deck()
    place_cameras()
    bpy.context.scene.camera = bpy.data.objects["Cam_front34_port"]


def render_views(outdir, views=None, samples=32, w=1600, h=900, prefix="oto127_", transparent=False):
    os.makedirs(outdir, exist_ok=True)
    setup_render(samples, w, h, transparent)
    sc = bpy.context.scene
    done = []
    for k in (views or VIEWS):
        sc.camera = bpy.data.objects["Cam_" + k]
        sc.render.filepath = os.path.join(outdir, f"{prefix}{k}.png")
        bpy.ops.render.render(write_still=True)
        done.append(sc.render.filepath)
        print("[oto127] rendered", k, flush=True)
    return done
