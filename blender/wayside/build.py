"""沿線設備のキットを組み立てる。

GLB は表示用に組んだ見本で、部品の名前（数字の前まで）がキットの名前になる。
シミュレーターは名前の先頭が一致する最初のメッシュを取り出して使う。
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
import viaduct as V         # noqa: E402
import catenary as K        # noqa: E402
import station as ST        # noqa: E402
import tunnel as T          # noqa: E402
import misc as X            # noqa: E402

PI = 3.141592653589793


def build(variant, lod=0):
    bl.reset_scene()
    m = M.build()
    c, tmp = bl.collection("Wayside"), bl.collection("_src")
    sfx = "_LOD1" if lod else ""
    root = bpy.data.objects.new(f"Wayside_{variant}{sfx}", None)
    c.objects.link(root)
    root["module"], root["pair"] = S.MODULE, S.PAIR
    count = {}

    def put(ob, loc=(0, 0, 0), rot=0.0, scale=(1, 1, 1)):
        base = ob.data.name = ob.name.split(".")[0]
        count[base] = count.get(base, 0) + 1
        o = bpy.data.objects.new(f"{base}_{count[base]:02d}{sfx}", ob.data)
        c.objects.link(o)
        o.location, o.rotation_euler, o.scale, o.parent = loc, (0, 0, rot), scale, root
        return o

    if variant == "viaduct":                                   # 複線 20 m
        do, di = V.deck_outer("DeckOuter", tmp, m, lod), V.deck_inner("DeckInner", tmp, m, lod)
        co, ci = V.cap("CapOuter", tmp, m, S.DECK["beam_y"] + .40, lod), V.cap("CapInner", tmp, m, S.PAIR / 2, lod)
        cl, ft = V.column("Column", tmp, m, lod), V.footing("Footing", tmp, m, lod)
        root["column_y"], root["cap_bottom"], root["pier_pitch"], root["edge"] = S.DECK["beam_y"], S.DECK["slab"] + S.PIER["cap_h"], S.PIER["pitch"], S.DECK["edge"]
        h, zc = 7.0, S.DECK["slab"] + S.PIER["cap_h"]
        for s in (1, -1):
            rot, yc = (0, S.PAIR / 2) if s > 0 else (PI, -S.PAIR / 2)
            for i in range(8):
                x = -10 + i * S.MODULE if s > 0 else 10 - i * S.MODULE
                put(do, (x, yc, 0), rot)
                put(di, (-x, yc, 0), rot + PI)
            for x in (-7.5, 2.5):
                put(co, (x, yc, 0), rot)
                put(ci, (x, yc, 0), rot + PI)
                put(cl, (x, yc + s * S.DECK["beam_y"], -zc), 0, (1, 1, h - zc))
                put(ft, (x, yc + s * S.DECK["beam_y"], -h), 0)
        # 長い径間の橋（1 線分の見本）
        gi, wa, hd = V.girder("Girder", tmp, m, lod), V.wall("PierWall", tmp, m, lod), V.head("PierHead", tmp, m, lod)
        g, w = S.GIRDER, S.WALL
        root["girder"], root["girder_pitch"], root["wall_top"], root["wall_y"] = S.DECK["slab"] + g["h"], g["pitch"], S.DECK["slab"] + g["h"] + w["head_h"], w["y"]
        for rot in (0, PI):
            for i in range(4):
                put(gi, (20 + i * S.MODULE if not rot else 30 - i * S.MODULE, 0, 0), rot)
                put(do, (20 + i * S.MODULE if not rot else 30 - i * S.MODULE, 0, 0), rot)
            put(hd, (25, 0, 0), rot)
            put(wa, (25, 0, -root["wall_top"]), rot, (1, 1, 6.0))
    elif variant == "catenary":
        a, b = K.mast("MastPull", tmp, m, 1, lod), K.mast("MastPush", tmp, m, -1, lod)
        q = S.MAST
        for k in ("contact", "messenger", "stagger", "y", "top"):
            root[k] = q[k]
        root["feeder"] = [q["y"] + .95, q["y"] + .45, q["top"] - .35 + .36]
        put(a, (-3, 0, 0))
        put(b, (3, 0, 0))
        gc, gb, gd = K.gantry_column("GantryColumn", tmp, m, lod), K.gantry_beam("GantryBeam", tmp, m, lod), K.gantry_drop("GantryDrop", tmp, m, lod)
        for y in (-6, 6):
            put(gc, (12, y, 0))
        for i in range(12):
            put(gb, (12, i - 5.5, 0))
        for y in (-2.15, 2.15):
            put(gd, (12, y, 0))
    elif variant == "station":
        b, e, cn = ST.body("Platform", tmp, m, lod), ST.end("PlatformEnd", tmp, m, lod), ST.canopy("Canopy", tmp, m, lod)
        bn, nb, nf = ST.bench("Bench", tmp, m, lod), ST.board("NameBoard", tmp, m, lod), ST.board_face("NameFace", tmp, m, lod)
        root["width"], root["canopy"] = S.PLATFORM["w"], S.CANOPY["L"]
        for i in range(8):
            put(b, (-10 + i * S.MODULE, 0, 0))
        put(e, (-10, 0, 0), 0)
        put(e, (10, 0, 0), 0)
        put(cn, (-5, 0, 0))
        put(bn, (-2.4, 3.45, 0))
        put(bn, (3.0, 3.45, 0))
        put(nb, (6.6, 3.3, 0))
        put(nf, (6.6, 3.3, 0))
    elif variant == "tunnel":
        l1, l2 = T.lining("Lining", tmp, m, False, lod), T.lining("LiningPair", tmp, m, True, lod)
        p1, p2 = T.portal("Portal", tmp, m, False, lod), T.portal("PortalPair", tmp, m, True, lod)
        q = S.TUNNEL
        root["single_w"], root["pair_w"], root["side"] = q["single_w"], q["pair_w"], q["portal_side"]
        root["single_top"], root["pair_top"], root["up"] = q["single_top"], q["pair_top"], q["portal_up"]
        for yc, lin, por, off in ((9.5, l1, p1, 0), (-9.5, l2, p2, S.PAIR / 2)):
            for s in (1, -1):
                y = yc + s * off
                o = put(por, (0, y, 0), 0, (1, s, 1))
                o.data.materials[0].use_backface_culling = False
                for i in range(4):
                    put(lin, (i * S.MODULE, y, 0), 0, (1, s, 1))
    else:
        put(X.buffer_stop("BufferStopNarrow", tmp, m, 1.067, lod), (0, 2.2, 0))
        put(X.buffer_stop("BufferStopStandard", tmp, m, 1.435, lod), (0, -2.2, 0))
        put(X.sign_post("SignPost", tmp, m, lod), (-1.4, 0, -.6))
        put(X.sign_face("SignFace", tmp, m, lod), (-1.4, 0, -.6))
    for o in list(tmp.objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(tmp)
    bpy.context.view_layer.update()
    return root


def stats(root):
    one = {}
    for o in root.children:
        one[o.data.name] = sum(len(p.vertices) - 2 for p in o.data.polygons)
    return sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in root.children), one
