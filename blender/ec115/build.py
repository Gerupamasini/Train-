"""115 系 1000 番台 新潟車両センター N 編成（3 両）を、開いている Blender ファイルに組み立てる。

  python3 blender/ec115/build.py [niigata1|niigata2|niigata3|natsukashi]      書き出さずに確かめる

編成の中心が原点、+X がクモハの側（新潟方）。1 両ごとに空オブジェクト Car<号車>_<形式> があり、その下に部品が付く。
クハは後ろ向き。台車・座席・つり手は、同じ形のものがメッシュを共有する。
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
ROOT = os.path.dirname(os.path.dirname(HERE))

import bpy                          # noqa: E402
import numpy as np                  # noqa: E402
from mathutils import Matrix        # noqa: E402

import body                         # noqa: E402
import bogies                       # noqa: E402
import details                      # noqa: E402
import front                        # noqa: E402
import interior                     # noqa: E402
import materials                    # noqa: E402
import roofgear                     # noqa: E402
import spec as S                    # noqa: E402
import textures                     # noqa: E402
import under                        # noqa: E402
from lib import bl                  # noqa: E402
from lib.soup import Soup           # noqa: E402

TEX = os.path.join(ROOT, "models", "ec115", "textures")
TURN = Matrix.Rotation(math.pi, 4, "Z")
SHIFT = lambda x, y=0.0, z=0.0: Matrix.Translation((x, y, z))
DARK = {"glass_side": "glass_dark", "glass_cab": "glass_dark"}


class Train:
    """組み立て中の編成"""

    def __init__(self, variant, name):
        bl.reset_scene()
        self.variant = variant
        self.M = materials.build(variant, textures.build(variant, TEX, reuse=self.reuse))
        self.coll = bl.collection("EC115")
        self.root = bpy.data.objects.new(name, None)
        self.coll.objects.link(self.root)
        self.cars, self.meshes = {}, {}
        for i, car in enumerate(S.CARS):
            no = S.VARIANTS[variant]["cars"][i].replace("-", "_")
            e = bpy.data.objects.new(f"Car{i + 1}_{'Kumoha' if car == 'Mc' else 'Moha' if car == 'M' else 'Kuha'}{no}", None)
            self.coll.objects.link(e)
            e.parent = self.root
            e.matrix_local = SHIFT(S.LENGTH * (1 - i)) @ (TURN if car == "T" else Matrix.Identity(4))
            self.cars[car] = e

    reuse = False

    def mesh(self, key, soup):
        """メッシュを作って覚えておく。soup は Soup か、それを返す関数"""
        if key not in self.meshes:
            s = soup() if callable(soup) else soup
            o = materials.box_uv(s).to_object(key, self.coll, self.M)
            o.data.name = key
            self.meshes[key] = o.data
            bpy.data.objects.remove(o)
        return self.meshes[key]

    def put(self, car, name, mesh, matrix=None):
        o = bpy.data.objects.new(f"{car}_{name}", mesh)
        self.coll.objects.link(o)
        o.parent = self.cars[car]
        o.matrix_local = matrix or Matrix.Identity(4)
        return o


def shell_soups(car, variant, lite):
    """1 両の外装 {Body, Glass, Fittings, Roof, Under} と、左右の Skin"""
    L, R = (body.Skin(car, s, variant, lite).build() for s in "LR")
    skin, glass, fit = Soup(), Soup(), Soup()
    for b in (L, R):
        t = Soup()
        details.gutter(t, b, lite)
        if not lite:
            details.side_fittings(t, b)
        for o, s in ((skin, b.skin), (glass, b.glass), (fit, t)):
            o.merge(s if b is L else s.mirrored())
    out = dict(Body=skin, Glass=glass, Fittings=fit)
    if car != "M":
        a, g = front.build(L, variant, car, lite)
        out["Front"] = a
        glass.merge(g)
    for sg in (-1,) + ((1,) if car == "M" else ()):
        details.gable(fit, sg, lite=lite)
        details.rear_coupler(fit, sg)
    u = Soup()
    details.underframe(u, car)
    out["Under"] = u.merge(under.build(car, lite))
    out["Roof"] = roofgear.build(car, lite)
    return out, (L, R)


def build(variant="niigata2", reuse=False):
    """詳細版 (LOD0)。編成 (Train) を返す"""
    Train.reuse = reuse
    t = Train(variant, "EC115_N_" + S.VARIANTS[variant]["unit"])
    bogie = bogies.templates(t.coll, t.M)
    seats = interior.seat_makers()
    for car in S.CARS:
        q, sk = shell_soups(car, variant, False)
        for name, s in q.items():
            t.put(car, name, t.mesh(f"{name}_{car}", s))
        t.put(car, "Decals", t.mesh("Decals_" + car, details.decals(*sk, variant, car, textures.rect_uv)))
        t.put(car, "Interior", t.mesh("Interior_" + car, lambda: interior.saloon(car, S.side(car, "L"), S.side(car, "R"))))
        if car != "M":
            t.put(car, "Cab", t.mesh("Cab_" + car, lambda: interior.cab(*sk)))
        for i, (kind, d, sg) in enumerate(interior.layout(car)):
            m = t.mesh("Seat_" + kind, seats[kind]) if kind != "single" else None
            for side in (1, -1):                             # 右側は 180° 回して置く
                turn = side < 0
                if kind == "single":                         # 片向きの席だけは、右側用に鏡像を作る
                    m = t.mesh("Seat_single" + ("" if (side > 0) == (sg > 0) else "_mirror"), lambda: seats[kind]() if (side > 0) == (sg > 0) else flipped(seats[kind]()))
                t.put(car, f"Seat{'L' if side > 0 else 'R'}{i + 1:02d}", m, SHIFT(10 - d, side * interior.YW, S.Z_FLOOR) @ (TURN if turn else Matrix.Identity(4)))
        strap = t.mesh("Straps", straps)
        for j, dc in enumerate(S.DOORS):
            for side in (1, -1):
                t.put(car, f"Straps{j + 1}{'L' if side > 0 else 'R'}", strap, SHIFT(10 - dc, side * .56, 3.055))
        if car == "Mc":
            t.put(car, "Pantograph", t.mesh("Pantograph", roofgear.pantograph), SHIFT(10 - roofgear.PANTA_D))
        bogies.place(t, car, "TR62" if car == "T" else "DT21", bogie)
    bpy.context.view_layer.update()
    return t


def straps():
    """扉 1 か所分のつり手（片側）。棒の高さが原点"""
    s, one = Soup(), interior.strap()
    for x in (-1.32, -1.08, -.42, -.14, .14, .42, 1.08, 1.32):
        s.merge(moved(one, (x, 0, 0)))
    return s


def flipped(soup):
    """前後を入れ替えた形（x を反転）"""
    out = Soup()
    k = np.array([-1.0, 1, 1])
    out.P, out.N, out.T, out.M = [p[:, ::-1] * k for p in soup.P], [n[:, ::-1] * k for n in soup.N], [u[:, ::-1] for u in soup.T], list(soup.M)
    return out


def pick(soup, ok):
    """材質の名前が ok を満たす三角形だけ"""
    out = Soup()
    for p, n, u, m in zip(soup.P, soup.N, soup.T, soup.M):
        k = np.array([ok(a) for a in m], bool)
        if k.any():
            out.P.append(p[k]), out.N.append(n[k]), out.T.append(u[k]), out.M.append(m[k])
    return out


def moved(soup, v):
    out = Soup()
    out.P, out.N, out.T, out.M = [p + np.asarray(v, float) for p in soup.P], list(soup.N), list(soup.T), list(soup.M)
    return out


def build_light(variant="niigata2", reuse=False):
    """外装だけの軽量版 (LOD1)。車体は粗い格子で作り直し、部品は省くか三角形を減らす。窓は黒いガラス"""
    Train.reuse = reuse
    t = Train(variant, "EC115_N_" + S.VARIANTS[variant]["unit"] + "_LOD1")

    def thin(soup, key, ratio):
        o = materials.box_uv(soup).to_object(key, t.coll, t.M)
        m = o.modifiers.new("dec", "DECIMATE")
        m.ratio, m.use_collapse_triangulate, m.delimit = ratio, True, {"MATERIAL"}
        bl.apply_modifiers(o)
        o.data.name = key
        t.meshes[key] = o.data
        bpy.data.objects.remove(o)
        return t.meshes[key]
    bogie = bogies.templates(t.coll, t.M, True)
    for car in S.CARS:
        q, sk = shell_soups(car, variant, True)
        skin = q["Body"].merge(q["Glass"])
        if "Front" in q:                                     # 貫通扉や灯具は、三角形を減らすと形が崩れるのでそのまま
            rough = lambda m: m in ("hood", "hood_frame", "hose", "plug", "coupler", "under", "steel", "steel_dark", "brass", "bolt", "skirt_front", "plow")
            skin.merge(pick(q["Front"], lambda m: not rough(m)))
            q["Front"] = pick(q["Front"], rough)
        skin.M = [np.array([DARK.get(m, m) for m in a], object) for a in skin.M]
        t.put(car, "Body", t.mesh("Body_" + car, skin))
        for name, r in (("Fittings", .5), ("Front", .45), ("Roof", .7), ("Under", .8)):
            if name in q:
                t.put(car, name, thin(q[name], f"{name}_{car}", r))
        t.put(car, "Decals", t.mesh("Decals_" + car, details.decals(*sk, variant, car, textures.rect_uv)))
        if car == "Mc":
            t.put(car, "Pantograph", thin(roofgear.pantograph(), "Pantograph", .35), SHIFT(10 - roofgear.PANTA_D))
        bogies.place(t, car, "TR62" if car == "T" else "DT21", bogie)
    bpy.context.view_layer.update()
    return t


def stats(objs):
    """(三角形の合計, 描画の回数)。共有メッシュは置いた数だけ数える"""
    tri, draw, seen = 0, 0, {}
    for o in objs:
        if o.type == "MESH":
            me = o.data
            if me.name not in seen:
                me.calc_loop_triangles()
                seen[me.name] = (len(me.loop_triangles), len({p.material_index for p in me.polygons}))
            tri += seen[me.name][0]
            draw += seen[me.name][1]
    return tri, draw


def bounds(objs):
    lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    for o in objs:
        if o.type == "MESH":
            q = np.empty(len(o.data.vertices) * 3)
            o.data.vertices.foreach_get("co", q)
            m = np.array(o.matrix_world)
            q = q.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
            lo, hi = np.minimum(lo, q.min(0)), np.maximum(hi, q.max(0))
    return lo, hi


if __name__ == "__main__":
    import time
    t0 = time.time()
    v = next((a for a in sys.argv[1:] if a in S.VARIANTS), "niigata2")
    tr = (build_light if "lod1" in sys.argv else build)(v)
    objs_ = list(tr.root.children_recursive)
    lo_, hi_ = bounds(objs_)
    print("[ec115]", v, len(objs_), "objects, triangles / draws", stats(objs_), "bounds", np.round(lo_, 3), np.round(hi_, 3), f"{time.time() - t0:.0f} s")
    for k_, me_ in sorted(tr.meshes.items(), key=lambda q: -len(q[1].polygons)):
        print("   ", k_, len(me_.polygons), len(me_.materials), "x", me_.users)
