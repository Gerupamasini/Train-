"""E4 系のマテリアル（glTF でそのまま使える Principled BSDF）。

塗装は 1 色 1 マテリアルで、汚れと影の画像（textures.grime、グレースケール）を掛ける。
塗り分けの境目は形で切ってあるので、画像の解像度に左右されない。
"""
import spec as S
from lib import bl, parts

P = {   # 役割: (sRGB の色, 粗さ, 金属, その他)
    # 塗装
    "white": (S.WHITE, 0.22, 0.0, dict(coat=1.0, tex=True)),
    "blue": (S.BLUE, 0.20, 0.0, dict(coat=1.0, tex=True)),
    "band": (None, 0.22, 0.0, dict(coat=1.0, tex=True)),
    # 屋根: すべり止め塗装（砂を混ぜたつやのない塗料）、車端の黄色、冷房のステンレスのふた
    # antislip と yellow_roof は、屋根の汚れ（textures.grime）を掛けたあとで写真の濃さになるように明るくしてある
    "antislip": ((112, 113, 116), 0.95, 0.0, dict(tex=True)),
    "yellow_roof": ((240, 222, 92), 0.90, 0.0, dict(tex=True)),
    "ac_cover": ((176, 179, 183), 0.46, 0.75, {}),
    "ac_frame": ((158, 161, 164), 0.5, 0.5, {}),
    "seal_red": ((150, 74, 80), 0.7, 0.0, {}),
    "antenna_pit": ((26, 26, 28), 0.8, 0.0, {}),
    "pit": ((168, 165, 157), 0.6, 0.0, {}),
    "end_white": ((214, 213, 207), 0.5, 0.0, dict(coat=0.2)),
    "plow": (S.BLUE, 0.20, 0.0, dict(coat=1.0)),
    "seam": ((140, 143, 146), 0.5, 0.0, {}),
    "mark_line": ((92, 108, 160), 0.4, 0.0, {}),
    # パンタグラフ、特高圧
    "panta": ((150, 152, 154), 0.45, 0.6, {}),
    "panta_dark": ((54, 56, 58), 0.5, 0.5, {}),
    "insulator": ((216, 213, 205), 0.25, 0.0, dict(coat=1.0)),
    "cover_cream": ((214, 206, 186), 0.6, 0.0, {}),
    "cable": ((30, 31, 33), 0.55, 0.0, {}),
    # すき間、ゴム、金具
    "gap": ((12, 12, 13), 0.85, 0.0, {}),
    "gasket": ((16, 16, 17), 0.5, 0.0, {}),
    "frit": ((9, 9, 10), 0.16, 0.0, {}),
    "pillar": ((26, 23, 22), 0.92, 0.0, {}),             # つやがあると空が映って柱だけ明るくなる
    "alu": ((182, 184, 186), 0.32, 1.0, {}),
    "bolt": ((120, 120, 118), 0.45, 0.8, {}),
    "handrail": ((176, 178, 180), 0.28, 1.0, {}),
    "drip": ((196, 198, 200), 0.35, 0.3, dict(coat=0.5)),
    "sign": ((255, 255, 255), 0.35, 0.0, {}),
    # ガラス
    "glass_side": ((20, 25, 26), 0.03, 0.0, dict(alpha=0.58, coat=1.0)),
    "glass_dark": ((22, 26, 28), 0.04, 0.0, dict(coat=1.0)),            # 軽量版の窓（室内がないので透かさない）
    "glass_cab": ((14, 24, 24), 0.02, 0.0, dict(alpha=0.42, coat=1.0)),
    "glass_lamp": ((34, 36, 38), 0.02, 0.0, dict(alpha=0.30, coat=1.0)),
    "glass_lamp_on": ((34, 36, 38), 0.02, 0.0, dict(alpha=0.10, coat=1.0)),                    # 灯が明るいときは、ガラスの色は目立たない
    # 灯
    # 灯（lights.py）。_on は点灯のとき。灯室（lamp_house）は、点いている灯の色を帯びる
    "lamp_house": ((104, 104, 103), 0.55, 0.15, {}),
    "lamp_house_head": ((104, 104, 103), 0.55, 0.15, dict(emit=(255, 214, 164), power=0.16)),
    "lamp_house_tail": ((104, 104, 103), 0.55, 0.15, dict(emit=(255, 26, 20), power=0.05)),
    "lamp_rim": ((92, 94, 97), 0.32, 0.85, {}),
    "beam_bowl": ((206, 207, 208), 0.14, 1.0, {}),                                             # 外側: シールドビーム（電球色）
    "beam_bowl_on": ((206, 207, 208), 0.14, 1.0, dict(emit=(255, 196, 122), power=12.0)),
    "beam_core": ((214, 208, 196), 0.25, 0.2, dict(coat=1.0)),
    "beam_core_on": ((214, 208, 196), 0.25, 0.2, dict(coat=1.0, emit=(255, 226, 178), power=40.0)),
    "beam_glass": ((214, 220, 222), 0.06, 0.0, dict(alpha=0.22, coat=1.0)),
    "beam_glass_on": ((214, 220, 222), 0.06, 0.0, dict(alpha=0.45, coat=1.0, emit=(255, 214, 158), power=14.0)),
    "hid": ((168, 176, 178), 0.05, 0.35, dict(coat=1.0)),                                      # 内側: HID（白）
    "hid_on": ((168, 176, 178), 0.05, 0.35, dict(coat=1.0, emit=(255, 251, 238), power=30.0)),
    "hid_ring": ((28, 29, 31), 0.35, 0.3, {}),
    "hid_ring_on": ((28, 29, 31), 0.35, 0.3, dict(emit=(255, 246, 224), power=1.2)),
    "led_red": ((84, 8, 11), 0.16, 0.0, dict(coat=1.0)),                                     # 尾灯: 赤い LED
    "led_red_on": ((84, 8, 11), 0.16, 0.0, dict(coat=1.0, emit=(255, 18, 12), power=2.4)),
    "led_base": ((38, 9, 11), 0.5, 0.0, {}),
    "led_base_on": ((38, 9, 11), 0.5, 0.0, dict(emit=(255, 14, 10), power=0.8)),
    "side_lamp": ((150, 60, 20), 0.2, 0.0, dict(coat=1.0)),
    "led": ((255, 255, 255), 0.12, 0.0, dict(img="led", glow=1.2, coat=1.0)),
    "grille": ((92, 94, 96), 0.5, 0.6, {}),
    # 室内
    "reveal": ((198, 196, 188), 0.55, 0.0, {}),
    "liner": ((214, 211, 200), 0.6, 0.0, dict(emit=(214, 211, 200), power=0.10)),
    "liner_cab": ((118, 123, 121), 0.7, 0.0, dict(emit=(118, 123, 121), power=0.10)),
    "ceiling": ((222, 219, 208), 0.6, 0.0, dict(emit=(222, 219, 208), power=0.22)),
    "ceiling_up": ((142, 172, 200), 0.55, 0.0, dict(emit=(142, 172, 200), power=0.20)),
    "ceiling_low": ((222, 202, 92), 0.55, 0.0, dict(emit=(222, 198, 84), power=0.20)),
    "vestibule": ((186, 184, 176), 0.6, 0.0, dict(emit=(186, 184, 176), power=0.12)),
    "light": ((255, 252, 240), 0.5, 0.0, dict(emit=(255, 246, 226), power=5.0)),
    "floor": ((36, 35, 34), 0.95, 0.0, {}),
    "floor_cab": ((30, 31, 32), 0.95, 0.0, {}),
    "partition": ((196, 160, 104), 0.5, 0.0, dict(emit=(196, 150, 90), power=0.22)),
    "partition_low": ((206, 204, 192), 0.55, 0.0, dict(emit=(206, 204, 192), power=0.12)),
    "seat": ((255, 255, 255), 0.85, 0.0, dict(img="seat")),
    "seat_side": ((40, 46, 54), 0.85, 0.0, {}),
    "seat_arm": ((122, 122, 118), 0.5, 0.0, {}),
    "door_blue": ((26, 84, 178), 0.4, 0.0, dict(emit=(26, 84, 178), power=0.16)),
    "door_yellow": ((232, 196, 40), 0.4, 0.0, dict(emit=(232, 190, 36), power=0.16)),
    "rack": ((200, 198, 190), 0.45, 0.2, {}),
    "desk": ((84, 90, 92), 0.6, 0.0, {}),
    "desk_dark": ((24, 25, 27), 0.5, 0.0, {}),
    "screen": ((8, 14, 20), 0.15, 0.0, dict(emit=(30, 84, 108), power=0.45)),
    "screen_led": ((20, 8, 4), 0.2, 0.0, dict(emit=(255, 96, 24), power=0.5)),
    "cab_seat": ((44, 48, 56), 0.85, 0.0, {}),
    "lever": ((190, 190, 188), 0.35, 0.6, {}),
    # 文字とマーク（透過画像）
    "mark": ((255, 255, 255), 0.35, 0.0, dict(img="mark", cut=True, coat=0.6)),
    # 連結面・床下
    "hood": ((34, 35, 37), 0.75, 0.0, {}),
    "hood_frame": ((58, 62, 68), 0.45, 0.5, {}),
    "gangway": ((206, 206, 200), 0.6, 0.0, {}),
    # 車間の外幌（車体の塗り分けが続くが、黄ばんで色が沈んでいる）
    "strip_white": ((196, 187, 170), 0.6, 0.0, {}),
    "strip_band": (None, 0.6, 0.0, {}),
    "strip_blue": ((42, 58, 96), 0.6, 0.0, {}),
    "under": ((52, 53, 56), 0.75, 0.2, {}),
    "under_dark": ((18, 18, 19), 0.9, 0.0, {}),
    "yellow": ((226, 196, 40), 0.5, 0.0, {}),
    # 分割併合の装置（色は写真の見た目）
    "cover_frame": ((122, 117, 110), 0.65, 0.1, {}),       # カバーの合わせ目の枠
    "mouth": ((86, 83, 79), 0.8, 0.0, {}),                 # 開口の中の板と台
    "brass": ((158, 132, 88), 0.4, 0.8, {}),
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


def build(variant, tex=None):
    """tex: {名前: bpy の画像}。None なら単色"""
    tex = tex or {}
    out = parts.Mats()
    for role, (col, rough, metal, o) in P.items():
        if role == "band":
            col = S.VARIANTS[variant]["band"]
        if role == "strip_band":
            col = tuple(int(.72 * a + .28 * b) for a, b in zip(S.VARIANTS[variant]["band"], (150, 140, 124)))
        m = bl.principled("E4_" + role, col, rough, metal, srgb=True, alpha=o.get("alpha", 1.0), coat=o.get("coat", 0.0))
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Coat Roughness"].default_value = 0.03
        if "emit" in o:
            b.inputs["Emission Color"].default_value = (*bl.srgb_to_lin(o["emit"]), 1)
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
