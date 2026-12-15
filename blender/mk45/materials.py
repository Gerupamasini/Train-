"""Materials of the Mk 45 (glTF-ready principled BSDF, no procedural nodes):
semi-gloss paint (JMSDF Munsell N5 or USN haze gray), the barrel, the
painted training base, the gun-port floor, the boot, seams and the tampion."""
import spec as S
from lib import bl


def c(name):
    return S.PAINT[name]


def build(variant):
    v = S.VARIANTS[variant]
    boot = v["boot"]
    m = {}
    m["paint"] = bl.principled("Mk45_Paint", c(v["paint"]), S.ROUGH["paint"], 0.0, srgb=True)
    m["barrel"] = bl.principled("Mk45_Barrel", c(v["barrel"]), S.ROUGH["paint"] - 0.05, 0.0, srgb=True)
    m["base"] = bl.principled("Mk45_Base", c(v["base"]), S.ROUGH["base"], 0.0, srgb=True)
    m["slot"] = bl.principled("Mk45_PortInterior", c("slot_dark"), 0.6, 0.0, srgb=True)
    rough = S.ROUGH["boot_fabric"] if boot == "boot_jmsdf" else S.ROUGH["boot_rubber"]
    m["boot"] = bl.principled("Mk45_Boot", c(boot), rough, 0.0, srgb=True)
    m["gap"] = bl.principled("Mk45_Seam", c("gap"), 0.7, 0.0, srgb=True)
    m["bore"] = bl.principled("Mk45_Bore", c("bore"), 0.6, 0.3, srgb=True)
    m["tampion"] = bl.principled("Mk45_Tampion", c("tampion_face"), 0.35, 0.0, srgb=True)
    m["gold"] = bl.principled("Mk45_Gold", c("tampion_gold"), 0.3, 0.9, srgb=True)
    return m
