"""N700A のマテリアル（glTF でそのまま使える Principled BSDF）。

塗装は 1 色 1 マテリアルで、汚れの画像（textures.grime）を掛け、外板どうしの遮り（textures.shade）を付ける。
塗り分けの境目は形で切ってあるので、画像の解像度に左右されない。
"""
import bpy

import spec as S
from lib import bl, parts

P = {   # 役割: (sRGB の色, 粗さ, 金属, その他)
    # 塗装
    "white": (S.WHITE, 0.20, 0.0, dict(coat=1.0, tex=True)),
    "blue": (S.BLUE, 0.20, 0.0, dict(coat=1.0, tex=True)),
    "grey": (S.GREY, 0.30, 0.0, dict(coat=0.6, tex=True)),
    "grey_dark": ((92, 98, 102), 0.45, 0.0, {}),
    "roof_grey": ((150, 150, 146), 0.75, 0.0, dict(tex=True)),
    "cover": ((226, 229, 228), 0.35, 0.0, dict(coat=0.5)),
    "cover_grey": ((150, 154, 154), 0.5, 0.1, {}),
    "end_white": ((206, 207, 203), 0.5, 0.0, dict(coat=0.2)),
    # すき間、ゴム、金具
    "gap": ((12, 12, 13), 0.85, 0.0, {}),
    "seam": ((104, 108, 112), 0.6, 0.0, {}),
    "gasket": ((18, 18, 20), 0.5, 0.0, {}),
    "frit": ((38, 40, 46), 0.48, 0.0, dict(two_sided=True)),            # 窓のまわりの黒い枠。写真ではつやがない。車内からも柱に見える
    "alu": ((182, 184, 186), 0.32, 1.0, {}),
    "bolt": ((124, 124, 122), 0.45, 0.8, {}),
    "drip": ((206, 208, 208), 0.35, 0.3, dict(coat=0.5)),
    # ガラス
    "glass_side": ((20, 24, 26), 0.03, 0.0, dict(alpha=0.55, coat=1.0)),
    "glass_cab": ((20, 36, 44), 0.02, 0.0, dict(alpha=0.58, coat=1.0)),
    "glass_lamp": ((30, 33, 34), 0.02, 0.0, dict(alpha=0.12, coat=1.0)),   # 透明カバー。濃くすると、サイトで中の灯が灰色に沈む
    # 灯
    "lamp_rim": ((206, 204, 192), 0.4, 0.0, {}),
    "lamp_house": ((92, 94, 92), 0.36, 0.35, dict(lit="glow", power=1.0)),
    "lamp_bezel": ((150, 152, 154), 0.22, 0.9, {}),
    "reflector": ((150, 153, 158), 0.14, 1.0, {}),
    "lens": ((246, 248, 250), 0.03, 0.0, dict(coat=1.0, emit=(255, 247, 228), power=3.0)),
    "lens_rim": ((236, 236, 230), 0.05, 0.0, dict(coat=1.0, emit=(255, 238, 200), power=1.0)),
    "tail": ((150, 148, 144), 0.26, 0.2, dict(coat=1.0)),         # 前照灯を点けている間は消えている
    "side_lamp": ((150, 60, 20), 0.2, 0.0, dict(coat=1.0)),
    "led": ((255, 255, 255), 0.12, 0.0, dict(img="led", glow=1.3, coat=1.0)),
    "led_small": ((255, 255, 255), 0.12, 0.0, dict(img="led_small", glow=1.3, coat=1.0)),
    "louver": ((86, 90, 92), 0.6, 0.2, {}),
    # 室内
    "reveal": ((206, 200, 186), 0.55, 0.0, {}),
    "liner": ((224, 214, 192), 0.6, 0.0, dict(emit=(224, 210, 184), power=0.18)),
    "liner_cab": ((112, 118, 118), 0.7, 0.0, dict(emit=(112, 118, 118), power=0.20)),
    "ceiling": ((228, 218, 198), 0.6, 0.0, dict(emit=(228, 214, 190), power=0.28)),
    "light": ((255, 252, 240), 0.5, 0.0, dict(emit=(255, 244, 222), power=5.0)),
    "floor": ((255, 255, 255), 0.7, 0.0, dict(img="floor")),
    "floor_side": ((92, 76, 52), 0.85, 0.0, {}),
    "floor_deck": ((110, 104, 92), 0.75, 0.0, {}),
    "floor_cab": ((36, 38, 40), 0.95, 0.0, {}),
    "partition": ((214, 202, 178), 0.5, 0.0, dict(emit=(206, 192, 166), power=0.16)),
    "door_in": ((150, 142, 128), 0.45, 0.1, {}),
    "seat": ((255, 255, 255), 0.9, 0.0, dict(img="seat")),
    "seat_side": ((74, 78, 82), 0.7, 0.0, {}),
    "seat_arm": ((164, 162, 156), 0.5, 0.0, {}),
    "cover_white": ((236, 233, 226), 0.9, 0.0, {}),
    "rack": ((206, 198, 180), 0.45, 0.1, {}),
    "sign": ((238, 234, 224), 0.4, 0.0, {}),
    "sign_dark": ((58, 56, 54), 0.4, 0.0, {}),
    "grille": ((104, 98, 88), 0.6, 0.3, {}),
    "poster": ((196, 60, 60), 0.4, 0.0, {}),
    "desk": ((86, 92, 96), 0.6, 0.0, {}),
    "desk_dark": ((26, 27, 30), 0.5, 0.0, {}),
    "screen": ((8, 14, 20), 0.15, 0.0, dict(emit=(40, 104, 128), power=0.5)),
    "screen_led": ((24, 14, 4), 0.2, 0.0, dict(emit=(255, 150, 36), power=0.6)),
    "cab_seat": ((48, 54, 66), 0.85, 0.0, {}),
    "lever": ((190, 190, 188), 0.35, 0.6, {}),
    # 文字とマーク（透過画像）
    "mark": ((255, 255, 255), 0.30, 0.0, dict(img="mark", cut=True, coat=0.8)),
    # 連結面・床下
    "hood": ((214, 208, 192), 0.75, 0.0, {}),
    "hood_in": ((60, 60, 60), 0.85, 0.0, {}),
    "hood_frame": ((148, 150, 150), 0.45, 0.6, {}),
    "under": ((74, 76, 79), 0.75, 0.2, {}),
    "under_dark": ((18, 18, 19), 0.9, 0.0, {}),
    "coupling": ((112, 74, 58), 0.6, 0.4, {}),
    # 台車
    "bogie": ((112, 113, 114), 0.55, 0.15, {}),
    "bogie_frame": ((118, 119, 120), 0.55, 0.15, {}),
    "steel_dark": ((58, 57, 56), 0.5, 0.6, {}),
    "wheel": ((96, 90, 84), 0.42, 0.75, {}),
    "axle": ((84, 82, 80), 0.45, 0.7, {}),
    "brake_disc": ((112, 108, 104), 0.33, 0.85, {}),
    "brake_shoe": ((50, 44, 40), 0.85, 0.2, {}),
    "spring": ((52, 53, 55), 0.5, 0.4, {}),
    "damper": ((78, 80, 83), 0.4, 0.3, {}),
    "gearbox": ((74, 76, 78), 0.55, 0.3, {}),
    "rubber": ((18, 18, 18), 0.8, 0.0, {}),
    "black_plastic": ((20, 20, 21), 0.55, 0.0, {}),
    "conduit": ((34, 35, 37), 0.7, 0.2, {}),
}


def _gltf_group():
    """glTF の書き出しが読む、遮りの受け口（Blender のレンダーには影響しない）"""
    n = "glTF Material Output"
    g = bpy.data.node_groups.get(n)
    if g is None:
        g = bpy.data.node_groups.new(n, "ShaderNodeTree")
        g.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    return g


def build(tex=None):
    """tex: {名前: bpy の画像}。None なら単色"""
    tex = tex or {}
    out = parts.Mats()
    for role, (col, rough, metal, o) in P.items():
        m = bl.principled("N700A_" + role, col, rough, metal, srgb=True, alpha=o.get("alpha", 1.0), coat=o.get("coat", 0.0))
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Coat Roughness"].default_value = 0.03
        if "emit" in o:
            b.inputs["Emission Color"].default_value = (*bl.srgb_to_lin(o["emit"]), 1)
            b.inputs["Emission Strength"].default_value = o["power"]
        if o.get("lit") in tex:                                               # 光る強さの画像
            n = nt.nodes.new("ShaderNodeTexImage")
            n.image = tex[o["lit"]]
            nt.links.new(n.outputs["Color"], b.inputs["Emission Color"])
            b.inputs["Emission Strength"].default_value = o["power"]
        if o.get("tex") and "grime" in tex:
            n = nt.nodes.new("ShaderNodeTexImage")
            n.image = tex["grime"]
            mx = nt.nodes.new("ShaderNodeMix")
            mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
            mx.inputs["Factor"].default_value = 1.0
            nt.links.new(n.outputs["Color"], mx.inputs[6])
            mx.inputs[7].default_value = (*bl.srgb_to_lin(col), 1)
            nt.links.new(mx.outputs[2], b.inputs["Base Color"])
        if o.get("tex") and "shade" in tex:                                  # glTF の occlusionTexture（間接光だけを弱める）
            n = nt.nodes.new("ShaderNodeTexImage")
            n.image = tex["shade"]
            n.image.colorspace_settings.name = "Non-Color"
            g = nt.nodes.new("ShaderNodeGroup")
            g.node_tree = _gltf_group()
            nt.links.new(n.outputs["Color"], g.inputs["Occlusion"])
        if o.get("img") in tex:
            n = nt.nodes.new("ShaderNodeTexImage")
            n.image = tex[o["img"]]
            nt.links.new(n.outputs["Color"], b.inputs["Base Color"])
            if "glow" in o:
                nt.links.new(n.outputs["Color"], b.inputs["Emission Color"])
                b.inputs["Emission Strength"].default_value = o["glow"]
            if o.get("cut"):
                nt.links.new(n.outputs["Alpha"], b.inputs["Alpha"])
        m.use_backface_culling = not ("alpha" in o or o.get("two_sided"))
        out[role] = m
    return out
