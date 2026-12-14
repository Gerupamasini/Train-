"""Base materials of the Lun (blue-grey overall of the 2020s repaint at
Derbent).  Painted surfaces get image textures later (finish.py /
texture.py); these principled materials carry the reference colours so that
the model also works without the atlases."""
import spec as S
from lib import bl


def c(name):
    return tuple(v / 255.0 for v in S.PAINT[name])


def build():
    m = {}
    m["skin"] = bl.principled("Lun_Skin", c("derbent"), 0.45, 0.25, srgb=True)
    m["wing"] = bl.principled("Lun_Wing", c("derbent"), 0.45, 0.25, srgb=True)
    m["tail"] = bl.principled("Lun_Tail", c("derbent"), 0.45, 0.25, srgb=True)
    m["float"] = bl.principled("Lun_Float", c("derbent"), 0.45, 0.25, srgb=True)
    m["nacelle"] = bl.principled("Lun_Nacelle", c("derbent"), 0.42, 0.30, srgb=True)
    m["launcher"] = bl.principled("Lun_Launcher", c("derbent"), 0.45, 0.25, srgb=True)
    m["pod"] = bl.principled("Lun_Pod", c("derbent"), 0.40, 0.20, srgb=True)
    m["inlet"] = bl.principled("Lun_Inlet", c("inlet_cover"), 0.55, 0.15, srgb=True)
    m["fan"] = bl.principled("Lun_Fan", (0.35, 0.36, 0.37), 0.35, 0.95)
    m["spinner"] = bl.principled("Lun_Spinner", c("derbent"), 0.35, 0.35, srgb=True)
    m["exhaust"] = bl.principled("Lun_Exhaust", (0.06, 0.05, 0.045), 0.7, 0.7)
    m["wire"] = bl.principled("Lun_Wire", (0.45, 0.46, 0.47), 0.4, 0.9)
    m["metal"] = bl.principled("Lun_Metal", c("derbent_dark"), 0.40, 0.6, srgb=True)
    m["metal_dark"] = bl.principled("Lun_MetalDark", (0.08, 0.085, 0.09), 0.45, 0.7)
    m["gun"] = bl.principled("Lun_Gun", (0.05, 0.05, 0.05), 0.4, 0.85)
    m["dark"] = bl.principled("Lun_Dark", (0.02, 0.02, 0.02), 0.7)
    m["glass"] = bl.principled("Lun_Glass", (0.80, 0.86, 0.88), 0.03, 0.0, transmission=1.0, ior=1.49, alpha=0.25)
    m["interior"] = bl.principled("Lun_Quilt", c("quilt_green"), 0.85, srgb=True)
    m["panel"] = bl.principled("Lun_Panel", c("interior_teal"), 0.55, srgb=True)
    m["floor"] = bl.principled("Lun_Floor", (0.12, 0.11, 0.10), 0.8)
    m["seat"] = bl.principled("Lun_Seat", c("seat_brown"), 0.6, srgb=True)
    m["gauge"] = bl.principled("Lun_Gauge", (0.03, 0.03, 0.03), 0.15)
    m["screen"] = bl.principled("Lun_Screen", (0.02, 0.05, 0.04), 0.1)
    m["black"] = bl.principled("Lun_Black", c("black"), 0.5, srgb=True)
    try:
        m["glass"].surface_render_method = "BLENDED"
    except AttributeError:
        pass
    return m
