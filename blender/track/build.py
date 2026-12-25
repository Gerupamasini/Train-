"""線路キットを組み立てる。

GLB の中身は、並べる部品（Rail, Bed, Sleeper, SlabPanel, Joint）を表示用に 8 モジュール分置いたもの。
シミュレーターは、名前の先頭が一致する最初のメッシュを取り出し、線形に沿って曲げて使う。
"""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from lib import bl          # noqa: E402
import spec as S            # noqa: E402
import materials as M       # noqa: E402
import rail as RL           # noqa: E402
import sleeper as SL        # noqa: E402
import bed as BD            # noqa: E402


def _put(root, coll, src, name, loc=(0, 0, 0), rot=0.0):
    o = bpy.data.objects.new(name, src.data)
    coll.objects.link(o)
    o.location, o.rotation_euler = loc, (0, 0, rot)
    o.parent = root
    return o


def build(variant, lod=0, reset=True):
    if reset:
        bl.reset_scene()
    m = M.build()
    c, tmp = bl.collection("Track"), bl.collection("_src")
    sfx = "_LOD1" if lod else ""
    root = bpy.data.objects.new("Track" + sfx, None)
    c.objects.link(root)
    src = {}
    if variant == "turnout":
        for key, v in (("Narrow", S.VARIANTS["narrow"]), ("Standard", S.VARIANTS["standard"])):
            zt = -S.RAILS[v["rail"]]["h"] - S.PAD - .016
            src["TurnoutSleeper" + key] = SL.turnout_sleeper("TurnoutSleeper" + key + sfx, tmp, m, zt, lod)
            src["Seat" + key] = SL.seat("Seat" + key + sfx, tmp, v, m, lod)
            src["PointMachine" + key] = SL.point_machine("PointMachine" + key + sfx, tmp, v, m, lod)
        for i, (k, o) in enumerate(src.items()):
            _put(root, c, o, k + sfx, (0.8 * (i % 3) + (3.0 if i > 2 else 0), 0, .4))
    else:
        v = S.VARIANTS[variant]
        L = v["pitch"] * S.PER_MODULE
        root["gauge"], root["pitch"], root["module"], root["per_module"] = v["gauge"], v["pitch"], L, S.PER_MODULE
        root["rail_y"] = SL.rail_y(v)
        root["bed"] = v["bed"]
        src["Rail"] = RL.rail("Rail" + sfx, tmp, v["rail"], L, m, lod)
        if v["bed"] == "ballast":
            src["Bed"] = BD.ballast("Bed" + sfx, tmp, variant, v, m, L, lod)
            src["Sleeper"] = SL.pc("Sleeper" + sfx, tmp, v, m, lod)
        else:
            src["Bed"] = BD.slab_base("Bed" + sfx, tmp, v, m, L)
            src["Sleeper"] = SL.slab_fastening("Sleeper" + sfx, tmp, v, m, lod)
            src["SlabPanel"] = BD.slab_panel("SlabPanel" + sfx, tmp, v, m, lod)
            root["slab"] = S.SLAB["L"]
        n = S.DISPLAY_MODULES
        root["formation"] = -min(q.co.z for q in src["Bed"].data.vertices)
        for i in range(n):
            x = (i - n / 2) * L
            for s, tag in ((1, "L"), (-1, "R")):
                _put(root, c, src["Rail"], f"Rail_{tag}{i:02d}{sfx}", (x, s * SL.rail_y(v), 0))
            _put(root, c, src["Bed"], f"Bed_{i:02d}{sfx}", (x, 0, 0))
            for k in range(S.PER_MODULE):
                _put(root, c, src["Sleeper"], f"Sleeper_{i:02d}{k}{sfx}", (x + (k + .5) * v["pitch"], 0, 0))
        if v["bed"] == "slab":
            for i in range(int(n * L / S.SLAB["L"])):
                _put(root, c, src["SlabPanel"], f"SlabPanel_{i:02d}{sfx}", (-n * L / 2 + i * S.SLAB["L"], 0, 0))
        if variant == "narrow":
            src["Joint"] = RL.joint("Joint" + sfx, tmp, v["rail"], m)
            for s, tag in ((1, "L"), (-1, "R")):
                _put(root, c, src["Joint"], f"Joint_{tag}{sfx}", (0, s * SL.rail_y(v), 0))
    for o in list(tmp.objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(tmp)
    bpy.context.view_layer.update()
    return root


def stats(root):
    n = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in root.children)
    one = {o.data.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in root.children}
    return n, one


if __name__ == "__main__":
    for k in list(S.VARIANTS) + ["turnout"]:
        for lod in (0, 1):
            print(k, lod, *stats(build(k, lod)))
