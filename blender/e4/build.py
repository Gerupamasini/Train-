"""E4 系「Max」8 両編成を、開いている Blender ファイルに組み立てる。

  python3 blender/e4/build.py [yamabuki|toki]      書き出さずに確かめる

編成の中心が原点、+X が新潟方。1 両ごとに空オブジェクト Car<号車>_<形式> があり、その下に部品が付く。
妻面・台車・座席・室内・先頭部は、同じ形のものがメッシュを共有する。
"""
import copy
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
import interior                     # noqa: E402
import materials                    # noqa: E402
import roofgear                     # noqa: E402
import seats                        # noqa: E402
import spec as S                    # noqa: E402
import textures                     # noqa: E402
from lib import bl, parts           # noqa: E402
from mesh import Soup               # noqa: E402
from surf import Shell              # noqa: E402

TEX = os.path.join(ROOT, "models", "e4", "textures")
ORDER = (8, 7, 6, 5, 4, 3, 2, 1)                            # 新潟方（+X）から
TURN = Matrix.Rotation(math.pi, 4, "Z")


def shells():
    """{号車: Shell}。先頭車 2 両と中間車 6 両は、それぞれ同じ曲面を使う"""
    out = {}
    for no in S.CARS:
        S.use(no)
        src = next((s for n, s in out.items() if bool(S.CARS[n].get("head")) == S.HEAD), None)
        out[no] = copy.copy(src) if src else Shell()
        out[no].row = no - 1
    return out


def centres():
    """{号車: 車体の中心の x}"""
    total = sum(25.70 if S.CARS[n].get("head") else 25.00 for n in S.CARS)
    x, out = total / 2, {}
    for no in ORDER:
        S.use(no)
        out[no] = x - S.LENGTH / 2
        x -= S.LENGTH
    return out


def car_soups(no, shell, k=1.0):
    """1 両の外装 {skin, glass, fit}（車両自身の座標）と、左右の Builder"""
    S.use(no)
    bs = [body.Builder(side, k, shell).build() for side in "LR"]
    skin, glass = Soup(), Soup()
    for b in bs:
        for o, s in ((skin, b.skin), (glass, b.glass)):
            o.merge(s if b.side == "L" else s.mirrored())
    fit = details.build(*bs, None).merge(roofgear.heads(shell))
    return dict(skin=skin, glass=glass, fit=fit), bs


class Train:
    """組み立て中の編成"""

    def __init__(self, variant, coll, name):
        self.coll, self.variant = coll, variant
        self.root = bpy.data.objects.new(name, None)
        coll.objects.link(self.root)
        self.cars, self.meshes = {}, {}
        for no, x in centres().items():
            e = bpy.data.objects.new(f"Car{no}_{S.CARS[no]['form'].replace('-', '_')}", None)
            coll.objects.link(e)
            e.parent = self.root
            e.matrix_local = Matrix.Translation((x, 0, 0)) @ (TURN if no == 1 else Matrix.Identity(4))
            self.cars[no] = e

    def mesh(self, key, make, M):
        """メッシュを作って覚えておく。make は Soup か オブジェクトを返す"""
        if key not in self.meshes:
            o = make()
            if isinstance(o, Soup):
                o = o.to_object(key, self.coll, M)
            o.data.name = key
            self.meshes[key] = o.data
            bpy.data.objects.remove(o)
        return self.meshes[key]

    def put(self, no, name, mesh, matrix=None):
        o = bpy.data.objects.new(f"Car{no}_{name}", mesh)
        self.coll.objects.link(o)
        o.parent = self.cars[no]
        o.matrix_local = matrix or Matrix.Identity(4)
        return o


def end_matrix(f, sg):
    """車端に付ける部品（-X を向く）の置き方。f, sg は spec.ENDS の値"""
    return Matrix.Translation((S.X_TIP - f(S.B_END), 0, 0)) @ (TURN if sg < 0 else Matrix.Identity(4))


def jumpers(t, M):
    """3 号車新潟方から 7 号車東京方までの、車間の特高圧ケーブル"""
    for no in (4, 5, 6, 7):                                 # 東京方の車端（隣は no - 1 の新潟方）
        S.use(no)
        za = roofgear.head_z(S.ENDS[-1][1])
        x = -S.LENGTH / 2
        S.use(no - 1)
        zb = roofgear.head_z(S.ENDS[0][1])
        # jumper は +x 側が za
        t.put(no, "Jumper", t.mesh(f"Jumper_{za:.2f}_{zb:.2f}", lambda: roofgear.jumper(za, zb), M), Matrix.Translation((x, 0, 0)))


def start(variant, name, reuse):
    """空の場面に、曲面・材質・8 両の親を用意する"""
    bl.reset_scene()
    sh = shells()
    M = materials.build(variant, textures.build(variant, sh, TEX, reuse))
    coll = bl.collection("E4")
    return Train(variant, coll, name), M, sh, coll


def build(variant="toki", reuse=False):
    """(編成, 材質, 曲面 {号車: Shell})"""
    t, M, sh, coll = start(variant, "E4_Max_8cars", reuse)
    cut = lambda s: s.cut_x(S.X_TIP - S.CUT)
    gear = {}
    S.use(8)
    for pit in (False, True):
        def make(pit=pit):
            o = details.end_gear(sh[8], pit).to_object("g", coll, M)
            return bl.join([o] + details.coupler(coll, M, -(S.LENGTH - S.D_END)), "EndGear")
        gear[pit] = t.mesh("EndGear_Pantograph" if pit else "EndGear", make, M)
    bogie = bogies.templates(coll, M)
    for no in (8, 1, 7, 2, 3, 4, 5, 6):
        q, bs = car_soups(no, sh[no])
        q["skin"].merge(q.pop("fit"))
        form = S.CAR["form"].replace("-", "_")
        for key, name in (("skin", "Body"), ("glass", "Glass")):
            rest = q[key]
            if S.HEAD:                                      # 先頭部は 2 両で共通
                front, rest = cut(rest)
                t.put(no, "Nose" + name, t.mesh("Nose" + name, lambda: front, M))
            t.put(no, name, t.mesh(f"{name}_{form}", lambda: rest, M))
        t.put(no, "Decals", t.mesh(f"Decals_{form}", lambda: details.decals(sh[no], variant), M))
        for f, e, sg in S.ENDS:
            m = end_matrix(f, sg)
            end = "N" if sg < 0 else "T"
            t.put(no, "EndGear" + end, gear[bool(e.get("panta"))], m)
            kind = {3: "flat3", 1: "window"}.get(e.get("flat"), "window" if no == 8 else "eq")
            key = "EndRoom_" + (kind if kind != "window" else f"window{no}")
            if key not in t.meshes and sg > 0:
                t.mesh(key, lambda: interior.end_room(bs, kind), M)
            gear.setdefault("rooms", []).append((no, "EndRoom" + end, key, m))
            if e.get("panta"):
                t.put(no, "Pantograph", t.mesh("Pantograph", roofgear.pantograph, M), Matrix.Translation((S.X_TIP - f(S.E_PANTA), 0, 0)))
        # 客室
        if S.HEAD:
            front, rest = interior.head(bs[0]).cut_x(S.X_TIP - interior.D_SHARE)
            t.put(no, "CabInterior", t.mesh("CabInterior", lambda: front, M))
            t.put(no, "Interior", t.mesh(f"Interior_{form}", lambda: rest, M))
        else:
            t.put(no, "Interior", t.mesh("Interior_Green" if S.GREEN else "Interior_Middle", lambda: interior.middle(bs[0]), M))
        # 座席。どの車両でも新潟方を向く
        for i, (kind, nl, nr, d, z) in enumerate(interior.seat_rows()):
            m = t.mesh(f"Seats_{kind}_{nl}{nr}_{int(z * 100)}", lambda: seats.row(kind, nl, nr, interior.seat_yw(sh[no], z))[0], M)
            fl = {S.Z_FLOOR_UP: "Up", S.Z_FLOOR_LOW: "Low"}.get(z, "Flat")
            t.put(no, f"Seats{fl}_{i + 1:02d}", m, Matrix.Translation((S.X_TIP - d, 0, z)) @ (TURN if no == 1 else Matrix.Identity(4)))
        for o in bogies.place(bogie, coll, f"Car{no}"):
            if o.parent is None:
                m = o.matrix_world.copy()
                o.parent = t.cars[no]
                o.matrix_local = m
    for no, name, key, m in gear["rooms"]:
        t.put(no, name, t.meshes[key], m)
    jumpers(t, M)
    bpy.context.view_layer.update()
    return t, M, sh


DARK = {"glass_side": "glass_dark", "glass_cab": "glass_dark"}


def build_light(variant="toki", reuse=False):
    """外装だけの軽量版 (LOD1)。車体は粗い格子で作り直し、部品は三角形を減らして共有する。窓は黒いガラス"""
    t, M, sh, coll = start(variant, "E4_Max_8cars_LOD1", reuse)

    def thin(o, ratio, keep=True):
        m = o.modifiers.new("dec", "DECIMATE")
        m.ratio, m.use_collapse_triangulate = ratio, True
        if keep:
            m.delimit = {"MATERIAL"}
        bl.apply_modifiers(o)
        return o
    S.use(8)
    gear = {}

    def light_gear(pit):
        """外幌の板は間引くと形が崩れるのでそのまま、ボルトは省き、ほかだけ間引く"""
        s = details.end_gear(sh[8], pit)
        o = thin(s.pick(lambda m: m != "bolt" and not m.startswith("strip")).to_object("g", coll, M), .30)
        return bl.join([o, s.pick(lambda m: m.startswith("strip")).to_object("s", coll, M)], "g")
    for pit in (False, True):
        gear[pit] = t.mesh("EndGear_Pantograph" if pit else "EndGear", lambda: light_gear(pit), M)
    bogie = bogies.templates(coll, M)
    for no in (8, 1, 7, 2, 3, 4, 5, 6):
        q, _bs = car_soups(no, sh[no], 2.0)
        q["glass"].M = [np.array([DARK.get(m, m) for m in a], object) for a in q["glass"].M]
        form = S.CAR["form"].replace("-", "_")
        t.put(no, "Fittings", t.mesh(f"Fittings_{form}", lambda: thin(q["fit"].to_object("f", coll, M), .20), M))
        rest = q["skin"].merge(q["glass"])
        if S.HEAD:
            front, rest = rest.cut_x(S.X_TIP - S.CUT)
            t.put(no, "NoseBody", t.mesh("NoseBody", lambda: front, M))
        t.put(no, "Body", t.mesh(f"Body_{form}", lambda: rest, M))
        t.put(no, "Decals", t.mesh(f"Decals_{form}", lambda: details.decals(sh[no], variant), M))
        for f, e, sg in S.ENDS:
            t.put(no, "EndGear" + ("N" if sg < 0 else "T"), gear[bool(e.get("panta"))], end_matrix(f, sg))
            if e.get("panta"):
                t.put(no, "Pantograph", t.mesh("Pantograph", lambda: thin(roofgear.pantograph().to_object("p", coll, M), .35), M),
                      Matrix.Translation((S.X_TIP - f(S.E_PANTA), 0, 0)))
        kind = "DT208" if S.CAR["power"] else "TR7007"

        def one_bogie():
            fm, wm = bogie[S.CAR["power"], False]
            obs = [bpy.data.objects.new("b", fm.copy())]
            for x in (S.WHEELBASE / 2, -S.WHEELBASE / 2):
                obs.append(bpy.data.objects.new("w", wm.copy()))
                obs[-1].matrix_world = parts.at((x, 0, S.WHEEL_R), 0)
            for o in obs:
                coll.objects.link(o)
            o = thin(bl.join(obs, "b"), .13, False)
            bl.shade(o, 32)
            return o
        for i, d in enumerate(S.BOGIE_D):
            t.put(no, f"Bogie{i + 1}", t.mesh("Bogie_" + kind, one_bogie, M), parts.at((S.X_TIP - d, 0, 0), 180 * i))
    jumpers(t, M)
    bpy.context.view_layer.update()
    return t, M, sh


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
            P = np.array([o.matrix_world @ v.co for v in o.data.vertices])
            lo, hi = np.minimum(lo, P.min(0)), np.maximum(hi, P.max(0))
    return lo, hi


if __name__ == "__main__":
    import time
    t0 = time.time()
    v = next((a for a in sys.argv[1:] if a in S.VARIANTS), "toki")
    t_, _m, _s = build(v)
    objs_ = list(t_.root.children_recursive)
    lo_, hi_ = bounds(objs_)
    print("[e4]", v, len(objs_), "objects, triangles / draws", stats(objs_), "bounds", np.round(lo_, 3), np.round(hi_, 3), f"{time.time() - t0:.0f} s")
    for k_, me_ in sorted(t_.meshes.items(), key=lambda q: -len(q[1].polygons)):
        print("   ", k_, len(me_.polygons), len(me_.materials), "x", me_.users)
