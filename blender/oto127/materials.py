"""Materials (glTF-ready principled BSDF, no procedural nodes).

JMSDF finish: one medium neutral grey over the GRP shell, the base and the
barrel (glossy on the GRP), a near-black muzzle brake with a bare-steel
muzzle face, dark grey in the slot and on the cradle."""
import spec as S
from lib import bl


def c(name):
    return tuple(v / 255.0 for v in S.PAINT[name])


def build():
    m = {}
    m["paint"] = bl.principled("Oto_GRP", c("gray"), S.ROUGH_GRP, 0.0, srgb=True)
    m["paint_steel"] = bl.principled("Oto_PaintSteel", c("gray"), S.ROUGH_STEEL, 0.0, srgb=True)
    m["steel"] = bl.principled("Oto_Base", c("gray"), 0.5, 0.0, srgb=True)
    m["brake"] = bl.principled("Oto_Brake", c("brake"), 0.5, 0.35, srgb=True)
    m["steel_bare"] = bl.principled("Oto_BareSteel", (0.62, 0.62, 0.60), 0.32, 1.0, srgb=True)
    m["bore"] = bl.principled("Oto_Bore", (0.03, 0.03, 0.03), 0.6, 0.5)
    m["dark"] = bl.principled("Oto_Dark", c("dark"), 0.7, 0.0, srgb=True)
    return m
