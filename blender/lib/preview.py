"""沿線設備などの小物を、空の HDRI で確認用にレンダーする。"""
import math
import os

import bpy
from mathutils import Vector

from lib import bl

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HDRI = os.path.join(ROOT, "models", "shared", "hdri", "kloofendal_48d_partly_cloudy_puresky_2k.hdr")


def setup(ground_z=None, ground=(96, 104, 72)):
    sc = bpy.context.scene
    w = bpy.data.worlds.new("Sky")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(HDRI)
    nt.links.new(env.outputs["Color"], nt.nodes["Background"].inputs["Color"])
    sc.render.engine = "CYCLES"
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "AgX"
    if ground_z is not None:
        c = bl.collection("Preview")
        bl.box("Ground", c, (400, 400, .1), (0, 0, ground_z - .05), bl.principled("Ground", ground, 1.0, srgb=True))


def shot(path, loc, tgt, lens=35, w=1280, h=720, samples=40):
    sc = bpy.context.scene
    cam = bpy.data.objects.get("PreviewCam")
    if cam is None:
        cam = bpy.data.objects.new("PreviewCam", bpy.data.cameras.new("PreviewCam"))
        sc.collection.objects.link(cam)
    cam.data.lens, cam.data.clip_end = lens, 2000
    cam.location = loc
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.cycles.samples = samples
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.filepath = os.path.abspath(path)
    sc.render.image_settings.file_format = "PNG"
    os.makedirs(os.path.dirname(sc.render.filepath), exist_ok=True)
    bpy.ops.render.render(write_still=True)
