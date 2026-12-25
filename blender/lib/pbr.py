"""画像（ベースカラー・法線・ORM）から glTF にそのまま出せるマテリアルを作る。"""
import os

import bpy

from lib import bl


def _image(path, data):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = "Non-Color" if data else "sRGB"
    return im


def textured(name, files, tint=(1, 1, 1), normal=1.0, metal=0.0):
    """files = (basecolor, normal, orm)。tint はベースカラーに掛ける色（sRGB 0〜1）。"""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    base, nrm, orm = files

    def tex(path, data):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = _image(path, data)
        return t

    tb = tex(base, False)
    if tuple(tint) != (1, 1, 1):
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        nt.links.new(tb.outputs["Color"], mix.inputs[6])
        mix.inputs[7].default_value = (*bl.srgb_to_lin(tint), 1.0)
        nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    else:
        nt.links.new(tb.outputs["Color"], b.inputs["Base Color"])
    tn = tex(nrm, True)
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = normal
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if orm:
        to = tex(orm, True)
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(to.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], b.inputs["Roughness"])
        occ = _occlusion_group()
        g = nt.nodes.new("ShaderNodeGroup")
        g.node_tree = occ
        nt.links.new(sep.outputs["Red"], g.inputs["Occlusion"])
        if metal:
            nt.links.new(sep.outputs["Blue"], b.inputs["Metallic"])
    m.diffuse_color = (*bl.srgb_to_lin(tint), 1)
    return m


def _occlusion_group():
    g = bpy.data.node_groups.get("glTF Material Output")
    if g is None:
        g = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        g.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    return g


def export_glb(path, objs, jpeg=88, max_px=None):
    """選んだオブジェクトだけを GLB に書き出す（画像は JPEG、カスタムプロパティは extras）。
    max_px を渡すと、それより大きい画像を縮めてから書き出す（軽量版用）。"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if max_px:
        for im in bpy.data.images:
            if im.source == "FILE" and im.size[0] > max_px:
                im.scale(max_px, max(1, int(im.size[1] * max_px / im.size[0])))
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True, export_yup=True,
                              export_texcoords=True, export_normals=True, export_materials="EXPORT", export_extras=True,
                              export_image_format="JPEG", export_image_quality=jpeg)
    return os.path.getsize(path)
