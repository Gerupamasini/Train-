"""E2 のマテリアル（glTF でそのまま使える Principled BSDF）。

塗装は 1 色 1 マテリアルで、汚れと影の画像（textures.grime）を掛ける。
塗り分けの境目は形で切ってあるので、画像の解像度に左右されない。
"""
import spec as S
from lib import bl, parts

P = {   # 役割: (sRGB の色, 粗さ, 金属, その他)
    # 塗装
    "white": (S.WHITE, 0.20, 0.0, dict(coat=1.0, tex=True)),
    "blue": (S.BLUE, 0.20, 0.0, dict(coat=1.0, tex=True)),
    "red": (S.RED, 0.20, 0.0, dict(coat=1.0, tex=True)),
    "pink": (S.PINK, 0.20, 0.0, dict(coat=1.0, tex=True)),
    "blue_dull": (S.BLUE, 0.42, 0.0, dict(coat=0.25, coat_rough=0.3, tex=True)),   # 排障器。写真ではつやが無い [P02・P04]
    "walk": (S.WALKWAY, 0.55, 0.0, dict(coat=0.15, coat_rough=0.4, tex=True)),        # 屋根の灰色の帯 [写真 100・102]
    "end_white": ((206, 207, 203), 0.5, 0.0, dict(coat=0.2)),
    # すき間、ゴム、金具
    "gap": ((12, 12, 13), 0.85, 0.0, {}),
    "roof_pad": ((44, 40, 40), 0.85, 0.0, {}),                           # 屋根の黒い部分 [P05・P10]
    "seam": ((104, 108, 112), 0.6, 0.0, {}),
    "gasket": ((18, 18, 20), 0.5, 0.0, {}),
    "pillar": ((30, 32, 36), 0.22, 0.0, dict(coat=0.6)),                 # 前面窓の柱と桟。ガラスの裏の黒灰の枠
    "pillar_rim": ((128, 130, 134), 0.3, 0.3, {}),
    "frame_metal": ((150, 152, 154), 0.30, 0.8, {}),
    "recess": ((122, 122, 116), 0.5, 0.2, {}),
    "alu": ((182, 184, 186), 0.32, 1.0, {}),
    "bolt": ((124, 124, 122), 0.45, 0.8, {}),
    "drip": ((176, 176, 172), 0.4, 0.4, {}),
    # ガラス
    "glass_side": ((20, 24, 26), 0.03, 0.0, dict(alpha=0.55, coat=1.0)),
    "glass_cab": ((24, 28, 32), 0.02, 0.0, dict(alpha=0.50, coat=1.0)),
    "glass_dark": ((10, 12, 14), 0.05, 0.0, dict(coat=1.0)),            # 軽量版の窓
    # 屋根上の機器
    "cover_grey": (S.COVER, 0.34, 0.0, dict(coat=0.5, coat_rough=0.12)),  # パンタグラフのカバー [写真 060・100]
    "cover_slope": ((152, 147, 138), 0.5, 0.0, dict(coat=0.2, coat_rough=0.3)),        # 坂と段は摩耗粉で茶色くなる [写真 060]
    "cover_step": ((128, 121, 112), 0.6, 0.0, {}),
    "cover_walk": ((90, 87, 83), 0.75, 0.0, {}),
    "cover_in": ((112, 111, 106), 0.7, 0.0, {}),
    "cover_foot": ((58, 56, 53), 0.7, 0.2, {}),
    "insulator": ((232, 233, 228), 0.18, 0.0, dict(coat=0.8)),
    "panta": ((126, 124, 118), 0.42, 0.7, {}),
    "panta_dark": ((62, 58, 54), 0.6, 0.4, {}),
    "cable": ((24, 24, 26), 0.6, 0.0, {}),
    # 灯
    "lamp_house": ((172, 168, 180), 0.5, 0.0, dict(emit=(200, 190, 200), power=0.10)),
    "lamp_bezel": ((96, 98, 102), 0.3, 0.8, {}),
    "reflector": ((150, 153, 158), 0.14, 1.0, {}),
    "lens": ((246, 248, 250), 0.03, 0.0, dict(coat=1.0, emit=(255, 232, 196), power=3.4)),
    "tail": ((92, 20, 20), 0.25, 0.0, dict(coat=1.0)),                 # 前照灯を点けている間は消えている
    "side_lamp": ((150, 60, 20), 0.2, 0.0, dict(coat=1.0)),
    "led": ((255, 255, 255), 0.12, 0.0, dict(img="led", glow=1.3, coat=1.0)),
    "led_small": ((255, 255, 255), 0.12, 0.0, dict(img="led_small", glow=1.3, coat=1.0)),        # 自由席
    "led_res": ((255, 255, 255), 0.12, 0.0, dict(img="led_res", glow=1.3, coat=1.0)),            # 指定席
    "louver": ((86, 90, 92), 0.6, 0.2, {}),
    # 室内
    "reveal": ((206, 200, 186), 0.55, 0.0, {}),
    "liner": ((222, 216, 198), 0.6, 0.0, dict(emit=(222, 210, 180), power=0.14)),
    "liner_cab": ((112, 118, 118), 0.7, 0.0, dict(emit=(112, 118, 118), power=0.08)),
    "ceiling": ((226, 222, 200), 0.6, 0.0, dict(emit=(228, 222, 180), power=0.30)),
    "ceiling_dark": ((150, 142, 124), 0.65, 0.0, dict(emit=(150, 138, 110), power=0.08)),
    "wood": ((196, 150, 92), 0.5, 0.0, dict(emit=(200, 146, 80), power=0.10)),
    "light": ((255, 252, 230), 0.5, 0.0, dict(emit=(255, 244, 206), power=5.0)),
    "floor": ((255, 255, 255), 0.7, 0.0, dict(img="floor")),
    "floor_side": ((84, 82, 70), 0.85, 0.0, {}),
    "floor_deck": ((110, 104, 92), 0.75, 0.0, {}),
    "floor_cab": ((36, 38, 40), 0.95, 0.0, {}),
    "partition": ((198, 160, 108), 0.5, 0.0, dict(emit=(196, 150, 92), power=0.10)),
    "panel_grey": ((186, 184, 174), 0.5, 0.0, dict(emit=(186, 180, 164), power=0.10)),
    "door_in": ((142, 142, 134), 0.35, 0.5, {}),
    "seat_g": ((255, 255, 255), 0.9, 0.0, dict(img="seat_g")),
    "seat_p": ((255, 255, 255), 0.9, 0.0, dict(img="seat_p")),
    "seat_b": ((255, 255, 255), 0.9, 0.0, dict(img="seat_b")),
    "seat_gc": ((255, 255, 255), 0.92, 0.0, dict(img="seat_gc")),         # グリーン車
    "carpet": ((255, 255, 255), 0.95, 0.0, dict(img="carpet")),
    "seat_side": ((74, 78, 82), 0.7, 0.0, {}),
    "seat_arm": ((164, 162, 156), 0.5, 0.0, {}),
    "cover_white": ((236, 233, 226), 0.9, 0.0, {}),
    "rack": ((150, 148, 140), 0.35, 0.6, {}),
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
    "hood_white": ((206, 202, 190), 0.55, 0.0, dict(coat=0.3)),
    "hood_blue": ((40, 50, 88), 0.55, 0.0, dict(coat=0.3)),
    "hood_red": ((176, 40, 50), 0.55, 0.0, dict(coat=0.3)),
    "hood_pink": ((190, 58, 116), 0.55, 0.0, dict(coat=0.3)),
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


def build(tex=None):
    """tex: {名前: bpy の画像}。None なら単色"""
    tex = tex or {}
    out = parts.Mats()
    for role, (col, rough, metal, o) in P.items():
        m = bl.principled("E2_" + role, col, rough, metal, srgb=True, alpha=o.get("alpha", 1.0), coat=o.get("coat", 0.0))
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Coat Roughness"].default_value = o.get("coat_rough", 0.03)
        if "emit" in o:
            b.inputs["Emission Color"].default_value = (*bl.srgb_to_lin(o["emit"]), 1)
            b.inputs["Emission Strength"].default_value = o["power"]
        if o.get("tex") and "grime" in tex:
            n = nt.nodes.new("ShaderNodeTexImage")
            n.image = tex["grime"]
            n.extension = "EXTEND"                       # 繰り返しにすると、屋根の中心で床側の暗い画素が混ざって筋になる
            mx = nt.nodes.new("ShaderNodeMix")
            mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
            mx.inputs["Factor"].default_value = 1.0
            nt.links.new(n.outputs["Color"], mx.inputs[6])
            mx.inputs[7].default_value = (*bl.srgb_to_lin(col), 1)
            nt.links.new(mx.outputs[2], b.inputs["Base Color"])
        if o.get("img") in tex:
            n = nt.nodes.new("ShaderNodeTexImage")
            n.image = tex[o["img"]]
            nt.links.new(n.outputs["Color"], b.inputs["Base Color"])
            if "glow" in o:
                nt.links.new(n.outputs["Color"], b.inputs["Emission Color"])
                b.inputs["Emission Strength"].default_value = o["glow"]
            if o.get("cut"):
                nt.links.new(n.outputs["Alpha"], b.inputs["Alpha"])
        m.use_backface_culling = "alpha" not in o
        out[role] = m
    return out
