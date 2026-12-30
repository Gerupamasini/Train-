"""上越新幹線の駅と、越後湯沢〜浦佐の高架橋・街並みを、種類（key）ごとに組み立てる。"""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from lib import bl          # noqa: E402
import materials as M       # noqa: E402
import viaduct              # noqa: E402
from stations_spec import STATIONS  # noqa: E402


def module(key):
    import importlib
    if key in ("yuzawa", "yuzawa_east", "gala", "urasa"):
        return importlib.import_module(key).build
    if key in STATIONS:
        import stations
        return lambda lod: stations.build(key, lod)
    if key.startswith("town"):
        import town
        return lambda lod: town.build(key, lod)
    return lambda lod: viaduct.build(key, lod)


def keys():
    import town
    return ["yuzawa", "yuzawa_east", "gala", "urasa", *STATIONS, *viaduct.keys(), *town.keys()]


def build(key, lod=0):
    """(空の親オブジェクト, シミュレーターに置く位置, Model)"""
    bl.reset_scene()
    model, item = module(key)(lod)
    root = model.finish(f"Joetsu_{key}{'_LOD1' if lod else ''}", bl.collection("Joetsu"), M.build())
    bpy.context.view_layer.update()
    return root, item, model
