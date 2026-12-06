"""Materials for the H8K2 (Kanoya survivor No.426, markings T-31).

Painted surfaces get image textures later (texture.py); here the base
principled materials are created with the reference colours so that the
model is usable without the atlases too."""
import bpy

import spec as S
from lib import bl


def c(name):
    return tuple(v / 255.0 for v in S.PAINT[name])


def build():
    m = {}
    m["skin"] = bl.principled("H8K_Skin", c("green"), 0.55, 0.15, srgb=True)
    m["wing"] = bl.principled("H8K_Wing", c("green"), 0.55, 0.15, srgb=True)
    m["float"] = bl.principled("H8K_Float", c("green"), 0.55, 0.15, srgb=True)
    m["bottom"] = bl.principled("H8K_BottomGrey", c("grey_bottom"), 0.62, 0.15, srgb=True)   # spray strakes
    m["cowl"] = bl.principled("H8K_Cowl", c("green"), 0.45, 0.20, srgb=True)
    m["strut"] = bl.principled("H8K_Strut", c("green"), 0.50, 0.15, srgb=True)
    m["wire"] = bl.principled("H8K_Wire", c("black"), 0.40, 0.8, srgb=True)
    m["engine"] = bl.principled("H8K_Engine", (0.18, 0.18, 0.18), 0.45, 0.85)
    m["dark"] = bl.principled("H8K_Dark", (0.02, 0.02, 0.02), 0.7)
    m["metal"] = bl.principled("H8K_Metal", c("metal"), 0.35, 1.0, srgb=True)
    m["spinner"] = bl.principled("H8K_Spinner", c("spinner"), 0.40, 0.0, srgb=True, coat=0.3)
    m["prop"] = bl.principled("H8K_Prop", c("prop"), 0.50, 0.3, srgb=True)
    m["prop_tip"] = bl.principled("H8K_PropTip", c("yellow"), 0.50, 0.1, srgb=True)
    m["exhaust"] = bl.principled("H8K_Exhaust", (0.12, 0.07, 0.05), 0.75, 0.6)
    m["glass"] = bl.principled("H8K_Glass", (0.85, 0.9, 0.92), 0.03, 0.0, transmission=1.0, ior=1.49,
                               alpha=0.25)
    m["frame"] = bl.principled("H8K_Frame", c("green"), 0.45, 0.2, srgb=True)
    m["interior"] = bl.principled("H8K_Interior", (0.06, 0.07, 0.06), 0.8)
    m["gun"] = bl.principled("H8K_Gun", (0.04, 0.04, 0.045), 0.35, 1.0)
    m["white"] = bl.principled("H8K_White", c("white"), 0.3, srgb=True)
    m["gauge"] = bl.principled("H8K_Gauge", (0.03, 0.03, 0.03), 0.15)
    m["cockpit"] = bl.principled("H8K_CockpitInterior", (0.13, 0.15, 0.08), 0.7)   # 川西 機内色 (green-grey)
    m["seat"] = bl.principled("H8K_Seat", (0.25, 0.18, 0.12), 0.6)
    m["rubber"] = bl.principled("H8K_Rubber", (0.03, 0.03, 0.03), 0.9)
    g = m["glass"]
    g.blend_method = "BLEND" if hasattr(g, "blend_method") else None
    try:
        g.surface_render_method = "BLENDED"
    except AttributeError:
        pass
    return m
