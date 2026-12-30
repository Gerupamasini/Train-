"""建物のキットを組み立てる。

手前に部品（4 倍の大きさ）を並べ、奥に、部品を伸ばして作った見本の街並みを置く。
シミュレーターは部品の名前（Wall_* / Gable / RoofGable / RoofHip / RoofFlat / Box）で形を取り出す。
"""
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from lib import bl          # noqa: E402
import materials as M       # noqa: E402
import parts as P           # noqa: E402
import spec as S            # noqa: E402


def build(variant="town", lod=0):
    bl.reset_scene()
    m = M.build()
    c = bl.collection("Building")
    sfx = "_LOD1" if lod else ""
    root = bpy.data.objects.new(f"Building_{variant}{sfx}", None)
    c.objects.link(root)
    root["module"], root["hip"], root["parapet"] = 1.0, S.HIP, S.PARAPET
    for k, v in S.FACADE.items():
        root[f"facade_{k}"] = list(map(float, v))
        root[f"color_{k}"] = [float(x) for q in S.PALETTE[k] for x in q]
    for k in S.PITCH:
        root[f"pitch_{k}"], root[f"eave_{k}"] = S.PITCH[k], S.EAVE[k]
    kit = {f"Wall_{k}": P.walls(f"Wall_{k}", c, m[k]) for k in S.FACADE}
    kit |= dict(Gable=P.gable("Gable", c, m["plain"]), RoofGable=P.roof_gable("RoofGable", c, m["tile"]), RoofHip=P.roof_hip("RoofHip", c, m["tile"]), RoofFlat=P.roof_flat("RoofFlat", c, m["flat"], lod), Box=P.box("Box", c, m["flat"]))
    for i, (k, o) in enumerate(kit.items()):
        o.parent, o.location, o.scale = root, ((i - 4) * 7, 0, 0), (4, 4, 4)
        o.name = o.data.name = k + sfx
    n = 0

    def put(k, mat, x, y, z, L, W, H, th, rep, tint):
        """部品を伸ばした見本。UV の繰り返しと色は、専用のメッシュに書き込む。"""
        nonlocal n
        n += 1
        me = kit[k].data.copy()
        me.name = f"Sample_{n:02d}{sfx}"
        o = bpy.data.objects.new(me.name, me)
        c.objects.link(o)
        o.parent, o.location, o.scale, o.rotation_euler = root, (x, y, z), (L, W, H), (0, 0, np.radians(th))
        for p in me.polygons:
            u = rep(L if abs(p.normal.x) < .7 else W)
            for l in p.loop_indices:
                q = me.uv_layers[0].data[l].uv
                q[0], q[1] = q[0] * u[0], q[1] * u[1]
        t = m[mat].copy()
        t.name = f"Building_{mat}_{n:02d}"
        b = t.node_tree.nodes["Principled BSDF"].inputs["Base Color"]
        if b.links:
            nt, src = t.node_tree, b.links[0].from_socket
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            nt.links.new(src, mix.inputs[6])
            mix.inputs[7].default_value = (*bl.srgb_to_lin(tint), 1)
            nt.links.new(mix.outputs[2], b)
        else:
            b.default_value = (*bl.srgb_to_lin(tint), 1)
        me.materials[0] = t

    for kind, L, W, H, roof, wall, x, y, th in S.SAMPLE:
        w = {"gable": "house", "hip": "house"}.get(kind, kind)
        fw, fh = S.FACADE[w]
        tint = S.PALETTE[w][wall]
        put(f"Wall_{w}", w, x, y, 0, L, W, H, th, lambda l: (max(1, round(l / fw)), max(1, round(H / fh)) if fh else 1), tint)
        if kind in S.PITCH:
            e = S.EAVE[kind]
            r = S.PITCH[kind] * W / 2
            if kind != "hip":
                put("Gable", "plain", x, y, H, L, W, r, th, lambda l: (1, 1), tint)
            dz = S.PITCH[kind] * e
            put("RoofHip" if kind == "hip" else "RoofGable", "tile", x, y, H - dz + .06, L + 2 * e, W + 2 * e, r + dz, th, lambda l: (max(1, round(l)), max(1, round(W / 2))), roof)
        else:
            put("RoofFlat", "flat", x, y, H, L, W, S.PARAPET, th, lambda l: (1, 1), roof)
            put("Box", "flat", x + L * .2, y, H, 5, 4, 2.8, th, lambda l: (1, 1), roof)
    bpy.context.view_layer.update()
    return root


def stats(root):
    return sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in root.children)
