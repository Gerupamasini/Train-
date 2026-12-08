"""Base materials of the H-4 (single light grey overall over the birch
Duramold skin, as photographed at the Evergreen museum).

Painted surfaces get image textures later (finish.py / texture.py); these
principled materials carry the reference colours so that the model also works
without the atlases."""
import spec as S
from lib import bl


def c(name):
    return tuple(v / 255.0 for v in S.PAINT[name])


def build():
    m = {}
    m["skin"] = bl.principled("H4_Skin", c("grey"), 0.48, 0.20, srgb=True)
    m["wing"] = bl.principled("H4_Wing", c("grey"), 0.48, 0.20, srgb=True)
    m["float"] = bl.principled("H4_Float", c("grey"), 0.48, 0.20, srgb=True)
    m["cowl"] = bl.principled("H4_Cowl", c("metal"), 0.38, 0.55, srgb=True)
    m["fabric"] = bl.principled("H4_Fabric", c("grey"), 0.58, 0.10, srgb=True)
    m["wire"] = bl.principled("H4_Wire", c("black"), 0.40, 0.8, srgb=True)
    m["engine"] = bl.principled("H4_Engine", (0.13, 0.13, 0.135), 0.45, 0.85)
    m["dark"] = bl.principled("H4_Dark", (0.02, 0.02, 0.02), 0.7)
    m["metal"] = bl.principled("H4_Metal", c("metal"), 0.35, 1.0, srgb=True)
    m["spinner"] = bl.principled("H4_Spinner", c("metal"), 0.30, 0.75, srgb=True, coat=0.2)
    m["prop"] = bl.principled("H4_Prop", c("prop"), 0.45, 0.35, srgb=True)
    m["prop_tip"] = bl.principled("H4_PropTip", c("yellow"), 0.45, 0.1, srgb=True)
    m["exhaust"] = bl.principled("H4_Exhaust", (0.10, 0.07, 0.05), 0.75, 0.6)
    m["glass"] = bl.principled("H4_Glass", (0.85, 0.9, 0.92), 0.03, 0.0, transmission=1.0, ior=1.49,
                               alpha=0.25)
    m["glass_dark"] = bl.principled("H4_GlassDark", (0.30, 0.34, 0.36), 0.05, 0.0, transmission=0.6,
                                    ior=1.49, alpha=0.55)
    m["interior"] = bl.principled("H4_Interior", (0.05, 0.05, 0.05), 0.85)
    m["cockpit"] = bl.principled("H4_CockpitInterior", c("interior"), 0.7, srgb=True)
    m["wood"] = bl.principled("H4_Wood", c("wood"), 0.6, srgb=True)
    m["plywood"] = bl.principled("H4_Plywood", c("plywood"), 0.62, srgb=True)
    m["floor"] = bl.principled("H4_Floor", (0.16, 0.14, 0.11), 0.75)
    m["white"] = bl.principled("H4_White", (0.9, 0.9, 0.88), 0.3)
    m["gauge"] = bl.principled("H4_Gauge", (0.03, 0.03, 0.03), 0.15)
    m["seat"] = bl.principled("H4_Seat", (0.30, 0.20, 0.12), 0.55)
    m["rubber"] = bl.principled("H4_Rubber", (0.03, 0.03, 0.03), 0.9)
    m["red"] = bl.principled("H4_Red", (0.55, 0.04, 0.03), 0.4)
    m["black"] = bl.principled("H4_Black", c("black"), 0.5, srgb=True)
    for k in ("glass", "glass_dark"):
        try:
            m[k].surface_render_method = "BLENDED"
        except AttributeError:
            pass
    return m
