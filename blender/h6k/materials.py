"""Base materials of the H6K5 (late scheme: 濃緑色 over 明灰白色).

Painted surfaces get image textures later (finish.py / texture.py); these
principled materials carry the reference colours so that the model also works
without the atlases."""
import spec as S
from lib import bl


def c(name):
    return tuple(v / 255.0 for v in S.PAINT[name])


def build():
    m = {}
    m["skin"] = bl.principled("H6K_Skin", c("green"), 0.55, 0.15, srgb=True)
    m["wing"] = bl.principled("H6K_Wing", c("green"), 0.55, 0.15, srgb=True)
    m["float"] = bl.principled("H6K_Float", c("green"), 0.55, 0.15, srgb=True)
    m["cowl"] = bl.principled("H6K_Cowl", c("black"), 0.45, 0.30, srgb=True)
    m["strut"] = bl.principled("H6K_Strut", c("green"), 0.50, 0.15, srgb=True)
    m["wire"] = bl.principled("H6K_Wire", c("black"), 0.40, 0.8, srgb=True)
    m["engine"] = bl.principled("H6K_Engine", (0.16, 0.16, 0.16), 0.45, 0.85)
    m["dark"] = bl.principled("H6K_Dark", (0.02, 0.02, 0.02), 0.7)
    m["metal"] = bl.principled("H6K_Metal", c("metal"), 0.35, 1.0, srgb=True)
    m["spinner"] = bl.principled("H6K_Spinner", c("prop"), 0.40, 0.2, srgb=True, coat=0.3)
    m["prop"] = bl.principled("H6K_Prop", c("prop"), 0.50, 0.3, srgb=True)
    m["prop_tip"] = bl.principled("H6K_PropTip", c("yellow"), 0.50, 0.1, srgb=True)
    m["exhaust"] = bl.principled("H6K_Exhaust", (0.12, 0.07, 0.05), 0.75, 0.6)
    m["glass"] = bl.principled("H6K_Glass", (0.85, 0.9, 0.92), 0.03, 0.0, transmission=1.0, ior=1.49,
                               alpha=0.25)
    m["frame"] = bl.principled("H6K_Frame", c("green"), 0.45, 0.2, srgb=True)
    m["interior"] = bl.principled("H6K_Interior", (0.06, 0.07, 0.06), 0.8)
    m["cockpit"] = bl.principled("H6K_CockpitInterior", c("interior"), 0.7, srgb=True)
    m["gun"] = bl.principled("H6K_Gun", (0.04, 0.04, 0.045), 0.35, 1.0)
    m["white"] = bl.principled("H6K_White", c("white"), 0.3, srgb=True)
    m["gauge"] = bl.principled("H6K_Gauge", (0.03, 0.03, 0.03), 0.15)
    m["seat"] = bl.principled("H6K_Seat", (0.25, 0.18, 0.12), 0.6)
    m["rubber"] = bl.principled("H6K_Rubber", (0.03, 0.03, 0.03), 0.9)
    m["wood"] = bl.principled("H6K_Floor", (0.22, 0.16, 0.10), 0.7)
    g = m["glass"]
    try:
        g.surface_render_method = "BLENDED"
    except AttributeError:
        pass
    return m
