"""Materials of the gondola cabin (glTF-ready principled BSDF, no procedural
nodes): body paint (per variant), white roof, black frames, opaque tinted
glass, rubber bumper, seams, galvanised steel, haul rope and tyres."""
import spec as S
from lib import bl


def c(name):
    return S.PAINT[name]


def build(variant):
    v = S.VARIANTS[variant]
    R = S.ROUGH
    m = {}
    m["paint"] = bl.principled("G8_Paint", c(v["paint"]), R["paint"], v["metal"], srgb=True)
    m["roof"] = bl.principled("G8_Roof", c("roof"), R["roof"], 0.0, srgb=True)
    m["frame"] = bl.principled("G8_Frame", c("frame"), R["frame"], 0.0, srgb=True)
    m["glass"] = bl.principled("G8_Glass", c("glass"), R["glass"], 0.0, srgb=True, spec=0.7)
    m["bumper"] = bl.principled("G8_Bumper", c("bumper"), R["bumper"], 0.0, srgb=True)
    m["gap"] = bl.principled("G8_Seam", c("gap"), R["gap"], 0.0, srgb=True)
    m["steel"] = bl.principled("G8_Steel", c("steel"), R["steel"], 0.85, srgb=True)
    m["rope"] = bl.principled("G8_Rope", c("rope"), R["rope"], 0.7, srgb=True)
    m["rubber"] = bl.principled("G8_Rubber", c("rubber"), R["rubber"], 0.0, srgb=True)
    return m
