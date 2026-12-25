"""Materials of the E7 / W7 (glTF-ready principled BSDF).

The paint is one plain colour per material with a clear coat; a shared
grayscale texture (dust, contact shadows; textures.py) multiplies it, so the
paint borders stay geometry and stay sharp at any distance.
"""
import bpy

import spec as S
from lib import bl, parts

P = {   # role: (sRGB colour, roughness, metallic, options)
    # paint
    "white": (S.COL["white"], 0.30, 0.0, dict(coat=0.6, tex=True)),
    "blue": (S.COL["blue"], 0.28, 0.10, dict(coat=1.0, tex=True)),
    "copper": (S.COL["copper"], 0.34, 0.40, dict(coat=1.0, tex=True)),
    "canopy": (S.COL["canopy"], 0.12, 0.0, dict(coat=1.0)),
    "roof_grey": (S.COL["grey"], 0.5, 0.0, dict(tex=True)),
    "end_white": ((206, 204, 197), 0.5, 0.0, {}),
    # gaps, rubber, trim
    "gap": ((14, 14, 15), 0.85, 0.0, {}),
    "gasket": ((17, 17, 18), 0.55, 0.0, {}),
    "trim": ((150, 154, 158), 0.35, 0.8, {}),
    "bolt": ((150, 150, 148), 0.4, 0.7, {}),
    "alu": ((176, 179, 182), 0.32, 1.0, {}),
    "chrome": ((225, 226, 228), 0.10, 1.0, {}),
    "handrail": ((150, 152, 153), 0.38, 0.6, {}),
    # glass
    "glass_side": ((16, 20, 22), 0.03, 0.0, dict(alpha=0.62, coat=1.0)),
    "glass_cab": ((20, 32, 32), 0.02, 0.0, dict(alpha=0.42, coat=1.0)),
    "glass_lamp": ((190, 195, 198), 0.02, 0.0, dict(alpha=0.10, coat=1.0)),
    # interior shell
    "reveal": ((206, 204, 198), 0.55, 0.0, {}),
    "liner": ((226, 223, 214), 0.6, 0.0, {}),
    "liner_cab": ((52, 55, 58), 0.7, 0.0, {}),
    "floor_aisle": ((96, 58, 48), 0.8, 0.0, {}),
    "floor_deck": ((120, 116, 110), 0.7, 0.0, {}),
    "partition": ((222, 219, 210), 0.5, 0.0, {}),
    # the light lines wash the ceiling; a viewer without bounce light needs it as a faint glow
    "ceiling": ((224, 222, 215), 0.6, 0.0, dict(emit=(224, 222, 215), power=0.30)),
    "door_glass": ((150, 158, 160), 0.35, 0.0, dict(alpha=0.55)),
    "bronze": ((132, 104, 78), 0.35, 0.6, {}),
    "seat_red": ((255, 255, 255), 0.85, 0.0, dict(img="seat_red")),
    "seat_grey": ((58, 56, 58), 0.88, 0.0, {}),
    "seat_shell": ((74, 72, 72), 0.5, 0.0, {}),
    "seat_arm": ((26, 25, 26), 0.55, 0.0, {}),
    "seat_frame": ((130, 132, 135), 0.35, 0.8, {}),
    "antimacassar": ((238, 237, 232), 0.9, 0.0, {}),
    "light": ((255, 252, 240), 0.5, 0.0, dict(emit=(255, 246, 226), power=7.0)),
    "rack_glass": ((210, 218, 220), 0.1, 0.0, dict(alpha=0.35)),
    "desk": ((62, 66, 71), 0.6, 0.0, {}),
    "desk_dark": ((24, 25, 27), 0.5, 0.0, {}),
    "screen": ((8, 14, 20), 0.15, 0.0, dict(emit=(40, 104, 146), power=0.9)),
    "cab_seat": ((44, 46, 52), 0.85, 0.0, {}),
    "lever": ((190, 190, 188), 0.35, 0.6, {}),
    # lamps and displays
    "lamp_house": ((16, 16, 17), 0.35, 0.0, {}),
    "gold": ((205, 146, 88), 0.18, 1.0, {}),
    "lens": ((225, 232, 238), 0.03, 0.0, dict(coat=1.0, emit=(255, 244, 222), power=0.35)),
    "lens_dark": ((40, 44, 48), 0.05, 0.6, dict(coat=1.0)),
    "tail": ((150, 8, 14), 0.18, 0.0, dict(coat=1.0, emit=(255, 10, 14), power=0.35)),
    "led": ((255, 255, 255), 0.12, 0.0, dict(img="led", glow=1.1, coat=1.0)),
    "led_small": ((255, 255, 255), 0.12, 0.0, dict(img="led_small", glow=1.1, coat=1.0)),
    # decals
    "mark": ((255, 255, 255), 0.35, 0.0, dict(img="mark", cut=True)),
    "text_grey": ((112, 116, 120), 0.45, 0.0, {}),
    "text_black": ((30, 32, 34), 0.5, 0.0, {}),
    "sign_blue": ((24, 96, 176), 0.45, 0.0, {}),
    "sign_red": ((196, 40, 44), 0.45, 0.0, {}),
    "yellow": ((226, 188, 40), 0.4, 0.0, dict(tex=True)),
    # roof, ends, underfloor
    "antenna": ((74, 78, 82), 0.45, 0.2, {}),
    "insulator": ((206, 208, 206), 0.3, 0.0, dict(coat=0.5)),
    "hood_side": ((178, 172, 160), 0.8, 0.0, {}),
    "roof_pad": ((168, 158, 142), 0.9, 0.0, {}),
    "hood": ((34, 35, 37), 0.75, 0.0, {}),
    "hood_frame": ((120, 122, 124), 0.45, 0.6, {}),
    "under": ((46, 47, 49), 0.75, 0.2, {}),
    "under_dark": ((20, 20, 21), 0.9, 0.0, {}),
    "plough": ((205, 204, 198), 0.45, 0.0, dict(coat=0.3)),
    # bogie
    "bogie": ((98, 100, 102), 0.55, 0.15, {}),
    "bogie_frame": ((106, 108, 110), 0.55, 0.15, {}),
    "steel_dark": ((58, 57, 56), 0.5, 0.6, {}),
    "wheel": ((92, 86, 80), 0.42, 0.75, {}),
    "axle": ((84, 82, 80), 0.45, 0.7, {}),
    "brake_disc": ((112, 108, 104), 0.33, 0.85, {}),
    "brake_shoe": ((50, 44, 40), 0.85, 0.2, {}),
    "spring": ((52, 53, 55), 0.5, 0.4, {}),
    "damper": ((66, 68, 71), 0.4, 0.3, {}),
    "coupling": ((70, 68, 66), 0.5, 0.6, {}),
    "gearbox": ((74, 76, 78), 0.55, 0.3, {}),
    "rubber": ((18, 18, 18), 0.8, 0.0, {}),
    "black_plastic": ((20, 20, 21), 0.55, 0.0, {}),
    "conduit": ((34, 35, 37), 0.7, 0.2, {}),
}


def build(tex=None):
    """tex: {name: bpy image} of textures.build(); None = plain colours."""
    tex = tex or {}
    out = parts.Mats()
    for role, (col, rough, metal, o) in P.items():
        m = bl.principled("E7_" + role, col, rough, metal, srgb=True, alpha=o.get("alpha", 1.0), coat=o.get("coat", 0.0))
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Coat Roughness"].default_value = 0.04
        if "emit" in o:
            b.inputs["Emission Color"].default_value = (*bl.srgb_to_lin(o["emit"]), 1)
            b.inputs["Emission Strength"].default_value = o["power"]
        if o.get("tex") and "grime" in tex:
            n = nt.nodes.new("ShaderNodeTexImage")
            n.image = tex["grime"]
            mx = nt.nodes.new("ShaderNodeMix")
            mx.data_type = "RGBA"
            mx.blend_type = "MULTIPLY"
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


def used():
    return [m for m in bpy.data.materials if m.name.startswith("E7_")]
