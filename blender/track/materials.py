"""線路キットのマテリアル（glTF にそのまま出せる PBR）。"""
import os

import spec as S
from lib import bl, pbr, tiles

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(os.path.dirname(os.path.dirname(HERE)), "models", "shared", "textures")


def textures():
    names = {}
    for key, make in (("stones", lambda: tiles.stones(TEX, S.STONE_TILE, S.STONE_PX, S.STONE_SIZE)), ("concrete", lambda: tiles.concrete(TEX))):
        files = [os.path.join(TEX, f"{key}_{k}.png") for k in ("basecolor", "normal", "orm")]
        if not all(os.path.exists(f) for f in files):
            make()
        names[key] = files
    return names


def build():
    t, c = textures(), S.C
    P = lambda n, col, r, m=0.0: bl.principled("Track_" + n, c[col], r, m, srgb=True)
    return dict(
        stones=pbr.textured("Track_Ballast", t["stones"]),
        concrete=pbr.textured("Track_Concrete", t["concrete"], tint=(.98, .96, .92)),
        slab=pbr.textured("Track_Slab", t["concrete"], tint=(1, 1, .98)),
        rust=P("RailRust", "rust", .82, .25), foot=P("RailFoot", "rust_foot", .88, .2), tread=P("RailTread", "tread", .22, 1.0),
        clip=P("Clip", "clip", .6, .55), bolt=P("Bolt", "bolt", .6, .6), pad=P("Pad", "pad", .9), plate=P("Plate", "plate", .7, .5),
        mortar=P("Mortar", "mortar", .95), synthetic=P("SyntheticSleeper", "synthetic", .85), box=P("MachineBox", "box", .55, .3), rod=P("Rod", "rod", .5, .7),
    )
