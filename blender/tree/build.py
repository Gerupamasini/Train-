"""樹木を組み立てる。幹はロフト、葉はカード。葉の法線は樹冠の外向きにして、なめらかな陰影にする。"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from lib import bl          # noqa: E402
import foliage as F         # noqa: E402
import spec as S            # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
TEX = os.path.join(ROOT, "models", "tree", "textures")


def card_material(name, path, rough=.8):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(path, check_existing=True)
    g = nt.nodes.new("ShaderNodeMath")
    g.operation = "GREATER_THAN"
    g.inputs[1].default_value = .4
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], g.inputs[0])
    nt.links.new(g.outputs[0], b.inputs["Alpha"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Specular IOR Level"].default_value = .25
    return m


def cards_mesh(name, coll, quads, mat, centre, flat=.35):
    """quads: [(4 点, UV 4 点)]。法線は centre から外向き（上寄り）。"""
    vs, uv, nr = [], [], []
    for pts, uvs in quads:
        for p, t in zip(pts, uvs):
            vs.append(tuple(p))
            uv.append(t)
            c = Vector((centre[0], centre[1], centre[2] if centre[2] < p[2] else p[2] - .4))
            d = (Vector(p) - c)
            d.z = d.z * .8 + flat
            nr.append(tuple(d.normalized()))
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], [tuple(range(i, i + 4)) for i in range(0, len(vs), 4)])
    lay = me.uv_layers.new(name="UVMap")
    for i, t in enumerate(uv):
        lay.data[i].uv = t
    me.shade_smooth()
    me.normals_split_custom_set_from_vertices(nr)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def tube(name, coll, pts, rad, mat, seg=7):
    """太さの変わる枝。pts: 中心線、rad: 半径。"""
    from lib import sweep
    secs = []
    for i, (p, r) in enumerate(zip(pts, rad)):
        a, b = Vector(pts[max(0, i - 1)]), Vector(pts[min(len(pts) - 1, i + 1)])
        q = (b - a).to_track_quat("Z", "Y")
        secs.append([tuple(Vector(p) + q @ Vector((r * math.cos(t), r * math.sin(t), 0))) for t in (2 * math.pi * k / seg for k in range(seg))])
    return sweep.loft(name, coll, secs, mat, 80, caps=False)


def quad(origin, u, v, w, h, u0=0.0):
    """origin を左辺の中央にして、u 方向へ w、v 方向へ h の板。"""
    o, u, v = Vector(origin), Vector(u).normalized(), Vector(v).normalized()
    a = o + u * (u0 * w)
    return ([a - v * h / 2, a + u * w - v * h / 2, a + u * w + v * h / 2, a + v * h / 2], [(0, 0), (1, 0), (1, 1), (0, 1)])


def sugi(coll, tex):
    q, rng = S.SUGI, np.random.default_rng(S.SUGI["seed"])
    bark = bl.principled("Tree_BarkSugi", S.C["bark_sugi"], .95, srgb=True)
    leaf = card_material("Tree_Sugi", tex["sugi"])
    h = q["h"]
    trunk = tube("Trunk", coll, [(0, 0, -.3), (.02, 0, .5), (.05, .03, h * .5), (.02, 0, h * .97)], [q["trunk_r"] * 1.35, q["trunk_r"], q["trunk_r"] * .55, .02], bark)
    quads = []
    for i in range(q["whorls"]):
        t = i / (q["whorls"] - 1)
        z = q["crown_z"] + (h - q["crown_z"]) * t ** .92
        r = q["crown_r"] * (1 - t) ** .78 * (.72 + .28 * min(1, t * 6)) + .30
        for k in range(q["cards"]):
            a = 2 * math.pi * (k + .5 * (i % 2)) / q["cards"] + rng.normal(0, .22)
            rr = r * rng.uniform(.85, 1.15)
            droop = -.30 + .62 * t + rng.normal(0, .09)
            u = Vector((math.cos(a), math.sin(a), droop))
            side = Vector((-math.sin(a), math.cos(a), 0))
            tilt = rng.uniform(-.95, .95)
            v = side * math.cos(tilt) + u.cross(side).normalized() * math.sin(tilt)
            quads.append(quad((0, 0, z), u, v, rr, rr * 1.02))
    for a in (0, math.pi / 2):                                   # 梢
        quads.append(quad((0, 0, h - 1.5), (0, 0, 1), (math.cos(a), math.sin(a), 0), 1.75, .75))
    return [trunk, cards_mesh("Leaves", coll, quads, leaf, (0, 0, h * .35))]


def broadleaf(coll, tex):
    q, rng = S.BROAD, np.random.default_rng(S.BROAD["seed"])
    bark = bl.principled("Tree_BarkBroad", S.C["bark_broad"], .95, srgb=True)
    leaf = card_material("Tree_Broadleaf", tex["broadleaf"])
    h, cz = q["h"], q["crown_z"]
    out = [tube("Trunk", coll, [(0, 0, -.3), (.03, .02, .6), (.12, .05, cz + .4), (.05, .10, h * .62)], [q["trunk_r"] * 1.45, q["trunk_r"], q["trunk_r"] * .75, .08], bark)]
    mid = Vector((0, 0, (h + cz) / 2 + .1))
    for i in range(7):
        a = 2 * math.pi * i / 7 + rng.normal(0, .2)
        z0 = cz + rng.uniform(-.2, 1.7)
        e = Vector((math.cos(a) * q["crown_r"] * .72, math.sin(a) * q["crown_r"] * .72, z0 + rng.uniform(1.6, 3.4)))
        s = Vector((.10, .05, z0))
        out.append(tube(f"Branch{i}", coll, [tuple(s), tuple(s.lerp(e, .5) + Vector((0, 0, -.25))), tuple(e)], [.10, .065, .025], bark, 5))
    quads = []
    n = q["clusters"]
    for i in range(n):                                          # 樹冠の表面近くに、らせん状にまんべんなく
        zc = 1 - 2 * (i + .5) / n
        a = i * 2.399963 + rng.normal(0, .12)
        s = math.sqrt(1 - zc * zc)
        lump = 1 + .16 * math.sin(3 * a + 1.3) + .12 * math.sin(5 * a + 4 * zc)
        r = rng.uniform(.62, 1.0) * lump
        c = mid + Vector((math.cos(a) * s * q["crown_r"] * r, math.sin(a) * s * q["crown_r"] * r, zc * (h - cz) / 2 * r * (.98 if zc > 0 else .80)))
        nrm = (c - mid).normalized()
        nrm = (nrm + Vector(rng.normal(0, .55, 3))).normalized()
        u = nrm.orthogonal().normalized()
        u = Matrix.Rotation(rng.uniform(0, 6.28), 3, nrm) @ u
        w = q["card"] * rng.uniform(.8, 1.25)
        quads.append(quad(c, u, nrm.cross(u), w, w, -.5))
    return out + [cards_mesh("Leaves", coll, quads, leaf, tuple(mid - Vector((0, 0, 1.0))))]


def grass(coll, tex):
    q, rng = S.GRASS, np.random.default_rng(S.GRASS["seed"])
    leaf = card_material("Tree_Grass", tex["grass"], .9)
    quads = []
    for i in range(q["cards"]):
        a = math.pi * i / q["cards"] + rng.normal(0, .15)
        o = Vector((rng.normal(0, .16), rng.normal(0, .16), -.04))
        d = Vector((math.cos(a), math.sin(a), 0))
        w, h = q["w"] * rng.uniform(.85, 1.15), q["h"] * rng.uniform(.8, 1.15)
        lean = Vector((-d.y, d.x, 0)) * rng.normal(0, .12)
        quads.append(([o - d * w / 2, o + d * w / 2, o + d * w / 2 + Vector((0, 0, h)) + lean, o - d * w / 2 + Vector((0, 0, h)) + lean], [(0, 0), (1, 0), (1, 1), (0, 1)]))
    return [cards_mesh("Leaves", coll, quads, leaf, (0, 0, -1.2), .8)]


MAKE = {"sugi": sugi, "broadleaf": broadleaf, "grass": grass}


def build(variant):
    bl.reset_scene()
    tex = F.make(TEX)
    c = bl.collection("Tree")
    root = bpy.data.objects.new("Tree", None)
    c.objects.link(root)
    for o in MAKE[variant](c, tex):
        o.parent = root
    return root


def impostor(variant, image):
    """遠景用: 詳細版を真横から撮った絵を貼った、十字の板 2 枚。"""
    bl.reset_scene()
    c = bl.collection("Tree")
    root = bpy.data.objects.new("Tree_LOD1", None)
    c.objects.link(root)
    w, h = SIZE[variant]
    m = card_material("Tree_Far_" + variant, image, .9)
    quads = []
    for a in (0, math.pi / 2):
        d = Vector((math.cos(a), math.sin(a), 0))
        quads.append(([-d * w / 2, d * w / 2, d * w / 2 + Vector((0, 0, h)), -d * w / 2 + Vector((0, 0, h))], [(0, 0), (1, 0), (1, 1), (0, 1)]))
    o = cards_mesh("Leaves_LOD1", c, quads, m, (0, 0, h * .3), .6)
    o.parent = root
    return root


SIZE = {"sugi": (6.4, 17.6), "broadleaf": (11.0, 11.6), "grass": (1.5, .8)}   # 撮る範囲 (幅, 高さ)


def shoot(variant, path, px=512, samples=24):
    """いまのシーンの木を、一様な光で真横から撮る（色 × 遮蔽だけの絵にする）。"""
    sc = bpy.context.scene
    w, h = SIZE[variant]
    world = bpy.data.worlds.new("Flat")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    sc.collection.objects.link(cam)
    cam.data.type, cam.data.ortho_scale = "ORTHO", max(w, h)
    cam.location, cam.rotation_euler = (0, -60, h / 2), (math.pi / 2, 0, 0)
    sc.camera = cam
    sc.render.engine, sc.cycles.samples, sc.render.film_transparent = "CYCLES", samples, True
    sc.view_settings.view_transform = "Standard"
    k = px / max(w, h)
    sc.render.resolution_x, sc.render.resolution_y = int(w * k), int(h * k)
    sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGBA"
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    from PIL import Image
    im = Image.open(path).convert("RGBA")
    F._finish(im, path, (256 if w < h * .6 else 512, 512 if h > w * .6 else 256))
