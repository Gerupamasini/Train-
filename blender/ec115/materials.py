"""115 系のマテリアル（glTF でそのまま使える Principled BSDF）。

塗装は 1 色 1 マテリアルで、汚れの画像（textures.grime）を掛ける。塗り分けの境目は形で切ってあるので、
画像の解像度に左右されない。床下と台車は鉄粉の画像（textures.dust）を箱型の投影で貼る。
"""
import spec as S
from lib import bl, parts

DUST = dict(img="dust", box=True)
P = {   # 役割: (sRGB の色, 粗さ, 金属, その他)
    "roof": ((116, 118, 120), 0.92, 0.0, dict(tex=True)),
    "end_wall": ((196, 194, 184), 0.55, 0.0, dict(coat=0.2)),
    "pipe": ((214, 212, 200), 0.45, 0.0, dict(coat=0.3)),
    # すき間、ゴム、金具
    "gap": ((10, 10, 11), 0.9, 0.0, {}),
    "gasket": ((20, 20, 21), 0.55, 0.0, {}),
    "bolt": ((122, 120, 114), 0.5, 0.7, {}),
    "steel": ((178, 178, 176), 0.34, 1.0, {}),
    "steel_dark": ((74, 66, 60), 0.6, 0.6, {}),
    "alu": ((186, 187, 188), 0.38, 1.0, {}),
    "brass": ((190, 156, 84), 0.32, 1.0, {}),
    "copper": ((150, 98, 66), 0.45, 0.9, {}),
    "wiper": ((66, 68, 70), 0.45, 0.6, {}),
    # ガラスと灯
    "glass_side": ((24, 30, 30), 0.03, 0.0, dict(alpha=0.46, coat=1.0)),
    "glass_cab": ((20, 32, 28), 0.02, 0.0, dict(alpha=0.36, coat=1.0)),
    "glass_in": ((70, 80, 80), 0.04, 0.0, dict(alpha=0.25)),
    "glass_dark": ((22, 27, 29), 0.05, 0.0, dict(coat=1.0)),            # 軽量版の窓（室内がないので透かさない）
    "glass_frost": ((214, 212, 200), 0.5, 0.0, {}),
    "glass_lamp": ((206, 214, 218), 0.03, 0.0, dict(alpha=0.22, coat=1.0)),
    "reflector": ((226, 226, 220), 0.12, 1.0, dict(emit=(255, 236, 200), power=0.35)),
    "lamp": ((255, 250, 236), 0.2, 0.0, dict(emit=(255, 232, 186), power=5.0)),
    "reflector_off": ((206, 208, 206), 0.12, 1.0, {}),
    "lamp_off": ((226, 226, 220), 0.2, 0.0, {}),
    "tail_lens": ((74, 8, 11), 0.12, 0.0, dict(coat=1.0)),
    "tail_lit": ((150, 12, 14), 0.12, 0.0, dict(coat=1.0, emit=(255, 24, 20), power=1.6)),
    "side_lamp": ((150, 26, 18), 0.2, 0.0, dict(coat=1.0)),
    "side_lamp_dark": ((60, 26, 22), 0.25, 0.0, dict(coat=1.0)),
    "dest_front": ((255, 255, 255), 0.3, 0.0, dict(img="dest", glow=0.35, coat=0.6)),
    "dest_side": ((255, 255, 255), 0.3, 0.0, dict(img="dest", glow=0.20, coat=0.6)),
    # 前面の床下、幌、連結器
    "hood": ((30, 31, 33), 0.8, 0.0, {}),
    "hood_frame": ((58, 59, 61), 0.5, 0.6, {}),
    "hose": ((26, 26, 27), 0.6, 0.0, {}),
    "plug": (None, 0.45, 0.0, dict(coat=0.3)),
    "coupler": ((206, 186, 170), 0.7, 0.35, DUST),
    "skirt_front": ((156, 154, 152), 0.75, 0.1, DUST),
    "plow": ((150, 147, 144), 0.75, 0.1, DUST),
    # 屋根の上
    "cooler": ((150, 153, 156), 0.55, 0.15, {}),
    "cooler_vent": ((198, 200, 201), 0.5, 0.1, {}),
    "cooler_base": ((84, 86, 89), 0.7, 0.1, {}),
    "vent": ((112, 116, 120), 0.65, 0.1, {}),
    "vent_in": ((44, 46, 48), 0.8, 0.0, {}),
    "roof_metal": ((104, 107, 111), 0.6, 0.2, {}),
    "roof_box": ((112, 115, 118), 0.65, 0.1, {}),
    "antenna": ((124, 130, 136), 0.5, 0.0, {}),
    "panta": ((168, 168, 166), 0.42, 0.7, {}),
    "panta_dark": ((82, 84, 86), 0.5, 0.5, {}),
    "slider": ((104, 76, 56), 0.5, 0.7, {}),
    "insulator": ((52, 118, 92), 0.18, 0.0, dict(coat=1.0)),
    "insulator_br": ((110, 58, 38), 0.25, 0.0, dict(coat=1.0)),
    # 床下と台車（鉄粉の画像に掛ける色）
    "under": ((186, 183, 180), 0.85, 0.05, DUST),
    "under_box": ((212, 209, 205), 0.82, 0.05, DUST),
    "resistor": ((200, 193, 186), 0.7, 0.2, DUST),
    "bogie": ((186, 181, 175), 0.8, 0.1, DUST),
    "spring": ((168, 162, 155), 0.7, 0.2, DUST),
    "damper": ((192, 187, 181), 0.7, 0.1, DUST),
    "motor": ((184, 179, 174), 0.8, 0.1, DUST),
    "brake_shoe": ((160, 150, 142), 0.8, 0.2, DUST),
    "conduit": ((172, 168, 164), 0.8, 0.1, DUST),
    "wheel": ((104, 97, 90), 0.42, 0.75, {}),
    "axle": ((98, 91, 84), 0.55, 0.5, {}),
    "brake_disc": ((120, 112, 104), 0.33, 0.85, {}),
    "tank_gray": ((214, 212, 206), 0.7, 0.0, DUST),
    "tag_yellow": ((222, 160, 34), 0.5, 0.0, {}),
    "tag_red": ((178, 42, 34), 0.45, 0.0, {}),
    # 客室
    "lining": ((206, 203, 190), 0.5, 0.0, {}),
    "wall": ((218, 212, 188), 0.42, 0.0, dict(emit=(218, 212, 188), power=0.10)),
    "ceiling": ((224, 222, 212), 0.5, 0.0, dict(emit=(224, 222, 212), power=0.20)),
    "ceiling_mid": ((212, 212, 206), 0.45, 0.0, dict(emit=(212, 212, 206), power=0.14)),
    "panel_gray": ((176, 177, 174), 0.45, 0.2, {}),
    "grille": ((66, 68, 70), 0.5, 0.4, {}),
    "light": ((255, 253, 246), 0.4, 0.0, dict(emit=(255, 250, 236), power=5.0)),
    "door_steel": ((176, 177, 178), 0.30, 0.9, {}),
    "door_cream": ((222, 216, 192), 0.45, 0.0, dict(emit=(222, 216, 192), power=0.08)),
    "floor": ((112, 106, 94), 0.32, 0.0, {}),
    "floor_mat": ((88, 86, 80), 0.6, 0.0, {}),
    "seat": ((255, 255, 255), 0.9, 0.0, dict(img="seat")),
    "seat_head": ((34, 37, 54), 0.85, 0.0, {}),
    "seat_base": ((132, 130, 124), 0.5, 0.2, {}),
    "partition": ((206, 200, 180), 0.45, 0.0, dict(emit=(206, 200, 180), power=0.06)),
    "strap": ((232, 230, 222), 0.4, 0.0, dict(coat=0.3)),
    "strap_belt": ((196, 178, 148), 0.8, 0.0, {}),
    "poster": ((255, 255, 255), 0.5, 0.0, dict(img="poster", glow=0.12)),
    # 乗務員室
    "cab_wall": ((172, 188, 146), 0.55, 0.0, dict(emit=(172, 188, 146), power=0.05)),
    "cab_ceiling": ((186, 194, 170), 0.6, 0.0, dict(emit=(186, 194, 170), power=0.04)),
    "cab_dark": ((26, 34, 32), 0.6, 0.0, {}),
    "floor_cab": ((44, 54, 50), 0.8, 0.0, {}),
    "desk": ((28, 72, 60), 0.45, 0.0, dict(coat=0.2)),
    "device_green": ((104, 142, 118), 0.5, 0.0, {}),
    "device_cream": ((212, 208, 188), 0.5, 0.0, {}),
    "gauges": ((255, 255, 255), 0.35, 0.0, dict(img="gauges", glow=0.25)),
    "screen": ((16, 22, 26), 0.12, 0.0, dict(coat=1.0)),
    "blind": ((66, 84, 70), 0.8, 0.0, {}),
    "visor": ((20, 28, 26), 0.2, 0.0, {}),
    "knob": ((216, 198, 164), 0.3, 0.0, dict(coat=1.0)),
    "knob_dark": ((20, 20, 21), 0.3, 0.0, dict(coat=1.0)),
    "cab_seat": ((40, 72, 128), 0.9, 0.0, {}),
    # 文字とマーク（透過画像）
    "mark": ((255, 255, 255), 0.35, 0.0, dict(img="mark", cut=True, coat=0.5)),
}
PLUG = {"niigata1": (200, 200, 194), "niigata2": (204, 204, 194), "niigata3": (150, 160, 190), "natsukashi": (142, 32, 50)}
BOX_UV = tuple(k for k, v in P.items() if v[3].get("box"))


def _image(nt, img):
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = img
    return n


def _multiply(nt, img, col, b):
    n = _image(nt, img)
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
    mx.inputs["Factor"].default_value = 1.0
    nt.links.new(n.outputs["Color"], mx.inputs[6])
    mx.inputs[7].default_value = (*bl.srgb_to_lin(col), 1)
    nt.links.new(mx.outputs[2], b.inputs["Base Color"])


def build(variant, tex=None):
    """tex: {名前: bpy の画像}。None なら単色"""
    tex = tex or {}
    out = parts.Mats()
    paint = {k: (c, 0.26, 0.0, dict(coat=0.7, tex=True)) for k, c in S.COLORS[variant].items()}
    for role, (col, rough, metal, o) in {**P, **paint}.items():
        col = PLUG[variant] if role == "plug" else col
        m = bl.principled("EC115_" + role, col, rough, metal, srgb=True, alpha=o.get("alpha", 1.0), coat=o.get("coat", 0.0))
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Coat Roughness"].default_value = 0.06
        if "emit" in o:
            b.inputs["Emission Color"].default_value = (*bl.srgb_to_lin(o["emit"]), 1)
            b.inputs["Emission Strength"].default_value = o["power"]
        if o.get("tex") and "grime" in tex:
            _multiply(nt, tex["grime"], col, b)
        if o.get("img") in tex:
            if o.get("box"):
                _multiply(nt, tex[o["img"]], col, b)
            else:
                n = _image(nt, tex[o["img"]])
                nt.links.new(n.outputs["Color"], b.inputs["Base Color"])
                if "glow" in o:
                    nt.links.new(n.outputs["Color"], b.inputs["Emission Color"])
                    b.inputs["Emission Strength"].default_value = o["glow"]
                if o.get("cut"):
                    nt.links.new(n.outputs["Alpha"], b.inputs["Alpha"])
        m.use_backface_culling = "alpha" not in o
        out[role] = m
    return out


def box_uv(soup, scale=1.0):
    """鉄粉の画像を貼る材質に、いちばん近い軸の向きから見た位置を UV として付ける"""
    import numpy as np
    for i, (p, n, m) in enumerate(zip(soup.P, soup.N, soup.M)):
        k = np.isin(m, BOX_UV)
        if not k.any():
            continue
        a = np.abs(n[k].mean(1)).argmax(1)
        q = p[k]
        u = np.where((a == 0)[:, None], q[..., 1], q[..., 0])
        v = np.where((a == 2)[:, None], q[..., 1], q[..., 2])
        t = np.array(soup.T[i], float)
        t[k] = np.stack([u, v], -1) / scale
        soup.T[i] = t
    return soup
