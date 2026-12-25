"""E2 系 0 番台のフル編成（N 編成 8 両・J 編成 10 両）を、開いている Blender ファイルに組み立てる。

  python3 blender/e2/build.py [n|j]      書き出さずに確かめる

編成の中心が原点、+X が東京方（1 号車）。1 両ごとに空オブジェクト Car<号車>_<形式> があり、その下に部品が付く。
車体・妻面・台車・座席・室内は、同じ形のものがメッシュを共有する。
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
import spec as S                    # noqa: E402
import textures                     # noqa: E402
from lib import bl, parts           # noqa: E402
from lib.soup import Soup           # noqa: E402
from surf import Shell              # noqa: E402

TEX = os.environ.get("E2_TEX", os.path.join(ROOT, "models", "e2", "textures"))
DEFAULT = "n"
TURN = Matrix.Rotation(math.pi, 4, "Z")
I4 = Matrix.Identity(4)


def shells(variant):
    """{号車: Shell}。曲面は先頭車と中間車の 2 種類だけ。汚れの画像の段は、車体の種類ごとに違う"""
    out, kinds = {}, []
    for no, car in S.CARS[variant].items():
        S.use(no, variant)
        src = next((s for s in out.values() if s.head == S.HEAD), None)
        out[no] = copy.copy(src) if src else Shell()
        if car["kind"] not in kinds:
            kinds.append(car["kind"])
        out[no].row = kinds.index(car["kind"])
    return out


def centres(variant):
    """{号車: 車体の中心の x}"""
    length = {}
    for no in S.CARS[variant]:
        S.use(no, variant)
        length[no] = S.LENGTH
    x, out = sum(length.values()) / 2, {}
    for no in sorted(length):
        out[no] = x - length[no] / 2
        x -= length[no]
    return out


def turned():
    """選ばれている車両を 180 度回して置くか（長野・仙台方の先頭車）"""
    return S.HEAD and not S.FIRST


def _mirror_glass(g):
    """右側のガラス。表示器は右側面でも読める向きに直す"""
    m = g.mirrored()
    for t, mat in zip(m.T, m.M):
        k = np.isin(mat, body.SCREENS)
        t[k, :, 0] = 1 - t[k, :, 0]
    return m


def car_soups(shell, k=1.0):
    """選ばれている車両の外装 {skin, glass, fit}（車両自身の座標）と、左右の Builder"""
    bs = [body.Builder(side, k, shell).build() for side in "LR"]
    skin, glass = Soup(), Soup()
    for b in bs:
        skin.merge(b.skin if b.side == "L" else b.skin.mirrored())
        glass.merge(b.glass if b.side == "L" else _mirror_glass(b.glass))
    return dict(skin=skin, glass=glass, fit=details.fittings(*bs)), bs


def renamed(s, table):
    """材質名を置き換えた写し"""
    o = Soup()
    o.P, o.N, o.T, o.M = s.P, s.N, s.T, [np.array([table.get(m, m) for m in a], object) for a in s.M]
    return o


class Train:
    """組み立て中の編成"""

    def __init__(self, variant, coll, name):
        self.coll, self.variant = coll, variant
        self.root = bpy.data.objects.new(name, None)
        coll.objects.link(self.root)
        self.cars, self.meshes = {}, {}
        for no, x in centres(variant).items():
            S.use(no, variant)
            e = bpy.data.objects.new(f"Car{no}_{S.CAR['form'].replace('-', '_')}", None)
            coll.objects.link(e)
            e.parent = self.root
            e.matrix_local = Matrix.Translation((x, 0, 0)) @ (TURN if turned() else I4)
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

    def put(self, name, mesh, matrix=None):
        """選ばれている車両に部品を置く"""
        o = bpy.data.objects.new(f"Car{S.NO}_{name}", mesh)
        self.coll.objects.link(o)
        o.parent = self.cars[S.NO]
        o.matrix_local = matrix or I4
        return o


def ends():
    """選ばれている車両の、連結される端 [(名前, 部品（連結面が原点・車両が +X 側）の置き方)]。F = 東京方、R = 長野・仙台方（車両自身の後ろ）"""
    rear = ("R", Matrix.Translation((S.X_TIP - S.LENGTH, 0, 0)))
    return [rear] if S.HEAD else [("F", Matrix.Translation((S.X_TIP, 0, 0)) @ TURN), rear]


def roof(t, M, sh, thin=lambda o, ratio: o):
    """選ばれている車両の屋根上の機器"""
    c = S.CAR
    m = lambda key, make: t.mesh(key, lambda: thin(make().to_object("g", t.coll, M), .45), M)
    for e, at in ends():
        if e == "F" and c.get("panta"):
            t.put("PantographCover", m("PantographCover", lambda: roofgear.cover(sh, S.PC_SHIFT)), at)
            t.put("Pantograph", m("Pantograph", roofgear.pantograph), at @ Matrix.Translation((S.PANTA, 0, 0)))
            t.put("PantographPost", m("PantographPost", roofgear.post), at)
        if e == "R" and c.get("cover"):
            t.put("PantographCover", m("PantographCoverShort", lambda: roofgear.cover(sh)), at)
            t.put("PantographPost", m("PantographPost", roofgear.post), at)
            t.put("Jumper", m("Jumper", roofgear.jumper), at)
        if e in c.get("cable", ""):
            t.put("CableFairing" + e, m("CableFairing", lambda: roofgear.fairing(sh)), at)
    if c.get("cable") == "FR":
        t.put("RoofCable", m("RoofCable", lambda: roofgear.roof_cable(sh, roofgear.FAIR[1] - .2, S.LENGTH - roofgear.FAIR[1] + .2)))


def start(variant, name, reuse):
    """空の場面に、曲面・材質・全車両の親を用意する"""
    bl.reset_scene()
    sh = shells(variant)
    M = materials.build(textures.build(variant, sh, TEX, reuse))
    coll = bl.collection("E2")
    return Train(variant, coll, name), M, sh, coll


def glass_key(variant):
    """座席種別の表示が違うと、ガラスのメッシュも別になる"""
    return S.KINDS[S.KIND] + ("" if S.NO <= S.VARIANTS[variant]["free"] else "_Reserved")


def build(variant=DEFAULT, reuse=False):
    """(編成, 材質, 曲面 {号車: Shell})"""
    t, M, sh, coll = start(variant, f"E2_{variant.upper()}_{len(S.CARS[variant])}cars", reuse)
    bogie = bogies.templates(coll, M)
    for no in S.CARS[variant]:
        S.use(no, variant)
        kind = S.KINDS[S.KIND]
        if "Body_" + kind not in t.meshes:                  # 同じ種類の車体は 1 度だけ作る
            q, bs = car_soups(sh[no])
            t.mesh("Body_" + kind, lambda: q["skin"].merge(q["fit"]), M)
            t.mesh("Interior_" + kind, lambda: interior.build(*bs), M)
            glass = {kind: q["glass"]}
        g = glass_key(variant)
        if "Glass_" + g not in t.meshes:
            s = glass.get(kind) or car_soups(sh[no])[0]["glass"]
            t.mesh("Glass_" + g, lambda: renamed(s, {"led_small": "led_res"} if g != kind else {}), M)
        for name, key in (("Body", kind), ("Glass", g), ("Interior", kind)):
            t.put(name, t.meshes[f"{name}_{key}"])
        t.put("Decals", t.mesh("Decals_" + S.CAR["form"].replace("-", "_"), lambda: details.decals(sh[no]), M))
        for e, at in ends():
            def gear():
                return bl.join([details.end_gear(sh[no], S.VARIANTS[variant]["stripe"]).to_object("g", coll, M)] + details.coupler(coll, M), "EndGear")
            t.put("EndGear" + e, t.mesh("EndGear", gear, M), at)
        roof(t, M, sh[no])
        for i, (name, d) in enumerate(interior.seat_rows()):
            m = t.mesh(name, lambda: interior.seat_row(sh[no], name), M)
            t.put(f"Seats_{i + 1:02d}", m, Matrix.Translation((S.X_TIP - d, 0, S.Z_FLOOR)) @ (TURN if turned() else I4))
        for o in bogies.place(bogie, coll, f"Car{no}"):
            if o.parent is None:
                m = o.matrix_world.copy()
                o.parent = t.cars[no]
                o.matrix_local = m
    bpy.context.view_layer.update()
    return t, M, sh


DARK = {"glass_side": "glass_dark", "glass_cab": "glass_dark"}


def _colour_borders(o):
    """材質の変わる辺の頂点と、その隣の頂点の重みを 0 にした頂点グループを作る。両端の重みが 0 の辺は Decimate で消えない"""
    me, first, edge = o.data, {}, set()
    for p in me.polygons:
        for k in p.edge_keys:
            if first.setdefault(k, p.material_index) != p.material_index:
                edge.update(k)
    near = edge | {v for e in me.edges if not edge.isdisjoint(e.vertices) for v in e.vertices}
    g = o.vertex_groups.new(name="thin")
    g.add([v.index for v in me.vertices if v.index not in near], 1.0, "REPLACE")
    return g.name


def build_light(variant=DEFAULT, reuse=False):
    """外装だけの軽量版 (LOD1)。車体は粗い格子で作り直し、部品は三角形を減らして共有する。窓は黒いガラス"""
    t, M, sh, coll = start(variant, f"E2_{variant.upper()}_{len(S.CARS[variant])}cars_LOD1", reuse)

    def thin(o, ratio, keep=True):
        """三角形を減らす。keep = 色の境目の線を動かさない（境目の頂点とその隣は減らさない）"""
        m = o.modifiers.new("dec", "DECIMATE")
        m.ratio, m.use_collapse_triangulate = ratio, True
        if keep:
            m.vertex_group = _colour_borders(o)
        bl.apply_modifiers(o)
        o.vertex_groups.clear()
        return o

    def gear(shell):
        """車端の部品。ボルトは省き、ほかは間引く"""
        s = details.end_gear(shell, S.VARIANTS[variant]["stripe"])
        return thin(s.pick(lambda m: m != "bolt").to_object("g", coll, M), .35)
    bogie = bogies.templates(coll, M)
    for pair in bogie.values():                             # 間引く前のメッシュ（書き出さない）
        for me in pair:
            me.name = "Full_" + me.name

    def one_bogie():
        fm, wm = bogie[S.POWER, False]
        obs = [bpy.data.objects.new("b", fm.copy())]
        for x in (S.WHEELBASE / 2, -S.WHEELBASE / 2):
            obs.append(bpy.data.objects.new("w", wm.copy()))
            obs[-1].matrix_world = parts.at((x, 0, S.WHEEL_R), 0)
        for o in obs:
            coll.objects.link(o)
        o = thin(bl.join(obs, "b"), .13, False)
        bl.shade(o, 32)
        return o
    glass = {}
    for no in S.CARS[variant]:
        S.use(no, variant)
        kind, g = S.KINDS[S.KIND], glass_key(variant)
        if "Body_" + kind not in t.meshes:
            q, _bs = car_soups(sh[no], 2.0)
            t.mesh("Body_" + kind, lambda: q["skin"], M)
            t.mesh("Fittings_" + kind, lambda: thin(q["fit"].to_object("f", coll, M), .30), M)
            glass[kind] = q["glass"]
        t.put("Body", t.meshes["Body_" + kind])
        t.put("Fittings", t.meshes["Fittings_" + kind])
        t.put("Glass", t.mesh("Glass_" + g, lambda: renamed(glass[kind], {**DARK, **({"led_small": "led_res"} if g != kind else {})}), M))
        t.put("Decals", t.mesh("Decals_" + S.CAR["form"].replace("-", "_"), lambda: details.decals(sh[no]), M))
        for e, at in ends():
            t.put("EndGear" + e, t.mesh("EndGear", lambda: gear(sh[no]), M), at)
        roof(t, M, sh[no], thin)
        for i, d in enumerate(S.BOGIE_D):
            t.put(f"Bogie{i + 1}", t.mesh("Bogie_" + bogies.KIND[S.POWER], one_bogie, M), parts.at((S.X_TIP - d, 0, 0), 180 * i))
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
    v = next((a for a in sys.argv[1:] if a in S.VARIANTS), DEFAULT)
    t_, _m, _s = (build_light if "light" in sys.argv else build)(v, "reuse" in sys.argv)
    objs_ = list(t_.root.children_recursive)
    lo_, hi_ = bounds(objs_)
    print("[e2]", v, len(objs_), "objects, triangles / draws", stats(objs_), "bounds", np.round(lo_, 3), np.round(hi_, 3), f"{time.time() - t0:.0f} s")
    for k_, me_ in sorted(t_.meshes.items(), key=lambda q: -len(q[1].polygons)):
        print("   ", k_, len(me_.polygons), len(me_.materials), "x", me_.users)
