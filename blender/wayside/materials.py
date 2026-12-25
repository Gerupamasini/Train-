"""沿線設備のマテリアル（glTF にそのまま出せる PBR）。"""
import os

import spec as S
from lib import bl, pbr, tactile, tiles

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(os.path.dirname(os.path.dirname(HERE)), "models", "shared", "textures")


def build():
    f = [os.path.join(TEX, f"concrete_{k}.png") for k in ("basecolor", "normal", "orm")]
    if not all(os.path.exists(p) for p in f):
        tiles.concrete(TEX)
    P = lambda n, col, r, m=0.0, **k: bl.principled("Way_" + n, S.C[col], r, m, srgb=True, **k)
    return dict(
        concrete=pbr.textured("Way_Concrete", f, tint=(.97, .96, .93)),
        dark_concrete=pbr.textured("Way_ConcreteDark", f, tint=(.74, .73, .70)),
        asphalt=pbr.textured("Way_Asphalt", f, tint=(.66, .66, .65)),
        tactile=pbr.textured("Way_Tactile", tactile.make(TEX)),
        steel=P("Steel", "steel", .48, .75), dark=P("DarkSteel", "dark", .55, .4), insulator=P("Insulator", "insulator", .25), copper=P("Copper", "copper", .5, .8),
        roof=P("Roof", "roof", .5, .35), white=P("WhitePaint", "white", .55), bench=P("Bench", "bench", .4), red=P("Red", "red", .5),
        wood=P("Wood", "wood", .85), rail=P("OldRail", "rail", .8, .3), green=P("Green", "green", .5),
        lamp=bl.principled("Way_Lamp", S.C["lamp"], .4, srgb=True, emission=S.C["lamp"], emission_strength=2.0),
    )
