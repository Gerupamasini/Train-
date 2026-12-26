"""E4 系「Max」8 両編成と 16 両編成を、開いている Blender ファイルに組み立てる。

  python3 blender/e4/build.py [yamabuki|toki] [16]      書き出さずに確かめる

+X が新潟方。8 両編成は編成の中心、16 両編成は 2 本の編成の連結面が原点。
1 両ごとに空オブジェクト Car<号車>_<形式> があり、その下に部品が付く。
妻面・台車・座席・室内・先頭部は、同じ形のものがメッシュを共有する。2 本目の編成（9〜16 号車）も、
車両番号と号車の表示のほかは 1 本目と同じメッシュを使う。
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
import coupler                      # noqa: E402
import details                      # noqa: E402
import interior                     # noqa: E402
import lights                       # noqa: E402
import materials                    # noqa: E402
import motion                       # noqa: E402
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
    """組み立て中の編成。cars は {号車: 空オブジェクト}。2 本つなぐときは、同じ部品を 9〜16 号車にも置く"""

    def __init__(self, variant, coll, name, sets=1):
        self.coll, self.variant, self.sets = coll, variant, sets
        self.root = self.empty(name, None)
        self.cars, self.meshes, self.units = {}, {}, []
        half = sum(S.CARS[n].get("head") and 25.70 or 25.00 for n in S.CARS) / 2 - S.COUPLE_FACE
        for u in range(sets):
            up = self.root
            if sets > 1:                                     # 連結面が原点
                self.last = Matrix.Translation((half * (2 * u - 1), 0, 0))
                up = self.empty(f"Unit{u + 1}", self.root, self.last)
            self.units.append(up)
            for no, x in centres().items():
                self.cars[no + 8 * u] = self.empty(f"Car{no + 8 * u}_{S.CARS[no]['form'].replace('-', '_')}", up,
                                                   Matrix.Translation((x, 0, 0)) @ (TURN if no == 1 else Matrix.Identity(4)))

    def empty(self, name, parent, matrix=None):
        e = bpy.data.objects.new(name, None)
        self.coll.objects.link(e)
        e.parent = parent
        e.matrix_local = matrix or Matrix.Identity(4)
        return e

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
        """no 号車（と no + 8 号車）に部品を置く。mesh は、編成ごとに違うものを返す関数でもよい"""
        for u in range(self.sets):
            o = bpy.data.objects.new(f"Car{no + 8 * u}_{name}", mesh(u) if callable(mesh) else mesh)
            self.coll.objects.link(o)
            o.parent = self.cars[no + 8 * u]
            o.matrix_local = matrix or Matrix.Identity(4)

    def marks(self, no, sh, glass, M):
        """編成ごとに違うもの: 標記と、号車の表示"""
        form = S.CAR["form"].replace("-", "_")
        led = lambda u: textures.led_shift(glass.pick(lambda m: m == "led"), no, no + 8 * u)
        self.put(no, "Decals", lambda u: self.mesh(f"Decals_{form}" + "_2" * u, lambda: details.decals(sh, self.variant, bool(u)), M))
        self.put(no, "Led", lambda u: self.mesh(f"Led_{no + 8 * u}", lambda: led(u), M))

    def nose(self, no, b, M, lite=False):
        """動く部品: 連結器カバー（左右）と連結器"""
        left = lambda: coupler.cover(b)
        self.put(no, "CoverL", self.mesh("CoverL", left, M), coupler.cover_matrix(0))
        self.put(no, "CoverR", self.mesh("CoverR", lambda: left().mirrored(), M), coupler.cover_matrix(0, True))
        self.put(no, "Coupler", self.mesh("Coupler", lambda: coupler.coupler(lite), M), coupler.coupler_matrix(0))

    def lamps(self, no, soups, M, lite=False):
        """前照灯と尾灯。形は 2 両で共通で、点け方だけが端ごとに違う。soups（外板とガラス）から灯の部分を移す"""
        s = lights.build(soups, lite)
        if "Lights" not in self.meshes:
            lights.register(self.sets)
            self.mesh("Lights", lambda: s, M)
        end = lambda u: lights.end_of(no + 8 * u, self.sets)
        for u in range(self.sets):
            if f"Lights_{end(u)}" not in self.meshes:
                self.meshes[f"Lights_{end(u)}"] = lights.mesh_for(self.meshes["Lights"], end(u), self.sets, M)
        self.put(no, "Lights", lambda u: self.meshes[f"Lights_{end(u)}"])
        for u in range(self.sets):
            for name, p, r in lights.sockets():
                self.empty(f"Car{no + 8 * u}_{name}", self.cars[no + 8 * u], Matrix.Translation(p) @ Matrix.Diagonal((r, r, r, 1)))

    def animate(self):
        """動きを付け、静止しているときの姿にする（16 両編成は連結した姿）"""
        part = lambda no: {n: self.coll.objects[f"Car{no}_{n}"] for n in ("CoverL", "CoverR", "Coupler")}
        ends = (1, 8) if self.sets == 1 else (1, 16)
        S.use(8)                                             # 先頭部の寸法で置く
        for no in ends:
            motion.heads(part(no), "Couplers", motion.REACH[1])
            motion.pose(part(no), False)
        if self.sets > 1:
            for no in (8, 9):
                motion.heads(part(no), "Couple", motion.CLOSE[1])
                motion.pose(part(no), True)
            motion.approach_unit(self.units[1], "Couple", self.last)


def end_cut(e):
    """車端の屋根のくぼみの種類（妻板の上の切り方）"""
    return "Pantograph" if e.get("panta") else "Cable" if e.get("cable") else ""


def end_matrix(f, sg):
    """車端に付ける部品（-X を向く）の置き方。f, sg は spec.ENDS の値"""
    return Matrix.Translation((S.X_TIP - f(S.B_END), 0, 0)) @ (TURN if sg < 0 else Matrix.Identity(4))


def jumpers(t, M):
    """3 号車新潟方から 7 号車東京方までの、車間の特高圧ケーブル"""
    for no in (4, 5, 6, 7):                                 # 東京方の車端
        S.use(no)
        t.put(no, "Jumper", t.mesh("Jumper", roofgear.jumper, M), Matrix.Translation((-S.LENGTH / 2, 0, 0)))


def start(variant, name, reuse, sets):
    """空の場面に、曲面・材質・車両の親を用意する"""
    bl.reset_scene()
    sh = shells()
    M = materials.build(variant, textures.build(variant, sh, TEX, reuse))
    coll = bl.collection("E4")
    return Train(variant, coll, name, sets), M, sh, coll


def build(variant="toki", reuse=False, sets=1):
    """(編成, 材質, 曲面 {号車: Shell})。sets = つなぐ編成の数（1 = 8 両、2 = 16 両）"""
    t, M, sh, coll = start(variant, f"E4_Max_{8 * sets}cars", reuse, sets)
    cut = lambda s: s.cut_x(S.X_TIP - S.CUT)
    gear = {}
    S.use(8)
    for hollow in ("", "Pantograph", "Cable"):
        def make(hollow=hollow):
            o = details.end_gear(sh[8], hollow).to_object("g", coll, M)
            return bl.join([o] + details.coupler(coll, M, -(S.LENGTH - S.D_END)), "EndGear")
        gear[hollow] = t.mesh("EndGear" + ("_" + hollow if hollow else ""), make, M)
    bogie = bogies.templates(coll, M)
    for no in (8, 1, 7, 2, 3, 4, 5, 6):
        q, bs = car_soups(no, sh[no])
        q["skin"].merge(q.pop("fit"))
        form = S.CAR["form"].replace("-", "_")
        t.marks(no, sh[no], q["glass"], M)
        q["glass"] = q["glass"].pick(lambda m: m != "led")
        if S.HEAD:
            half = coupler.mouth(bs[0]) if "NoseBody" not in t.meshes else Soup()
            q["skin"].merge(half).merge(half.mirrored())
            t.nose(no, bs[0], M)
            t.lamps(no, (q["skin"], q["glass"]), M)
        for key, name in (("skin", "Body"), ("glass", "Glass")):
            rest = q[key]
            if S.HEAD:                                      # 先頭部は 2 両で共通
                front, rest = cut(rest)
                t.put(no, "Nose" + name, t.mesh("Nose" + name, lambda: front, M))
            t.put(no, name, t.mesh(f"{name}_{form}", lambda: rest, M))
        for f, e, sg in S.ENDS:
            m = end_matrix(f, sg)
            end = "N" if sg < 0 else "T"
            t.put(no, "EndGear" + end, gear[end_cut(e)], m)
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
        for car in range(no, 8 * sets + 1, 8):
            for o in bogies.place(bogie, coll, f"Car{car}"):
                if o.parent is None:
                    m = o.matrix_world.copy()
                    o.parent = t.cars[car]
                    o.matrix_local = m
    for no, name, key, m in gear["rooms"]:
        t.put(no, name, t.meshes[key], m)
    jumpers(t, M)
    t.animate()
    bpy.context.view_layer.update()
    return t, M, sh


DARK = {"glass_side": "glass_dark", "glass_cab": "glass_dark"}


def build_light(variant="toki", reuse=False, sets=1):
    """外装だけの軽量版 (LOD1)。車体は粗い格子で作り直し、部品は三角形を減らして共有する。窓は黒いガラス"""
    t, M, sh, coll = start(variant, f"E4_Max_{8 * sets}cars_LOD1", reuse, sets)

    def thin(o, ratio, keep=True):
        m = o.modifiers.new("dec", "DECIMATE")
        m.ratio, m.use_collapse_triangulate = ratio, True
        if keep:
            m.delimit = {"MATERIAL"}
        bl.apply_modifiers(o)
        return o
    S.use(8)
    gear = {}

    def light_gear(hollow):
        """外幌の板は間引くと形が崩れるのでそのまま、ボルトは省き、ほかだけ間引く"""
        s = details.end_gear(sh[8], hollow)
        o = thin(s.pick(lambda m: m != "bolt" and not m.startswith("strip")).to_object("g", coll, M), .30)
        return bl.join([o, s.pick(lambda m: m.startswith("strip")).to_object("s", coll, M)], "g")
    for hollow in ("", "Pantograph", "Cable"):
        gear[hollow] = t.mesh("EndGear" + ("_" + hollow if hollow else ""), lambda: light_gear(hollow), M)
    bogie = bogies.templates(coll, M)
    for no in (8, 1, 7, 2, 3, 4, 5, 6):
        q, bs = car_soups(no, sh[no], 2.0)
        q["glass"].M = [np.array([DARK.get(m, m) for m in a], object) for a in q["glass"].M]
        form = S.CAR["form"].replace("-", "_")
        t.put(no, "Fittings", t.mesh(f"Fittings_{form}", lambda: thin(q["fit"].to_object("f", coll, M), .20), M))
        t.marks(no, sh[no], q["glass"], M)
        rest = q["skin"].merge(q["glass"].pick(lambda m: m != "led"))
        if S.HEAD:
            half = coupler.mouth(bs[0]) if "NoseBody" not in t.meshes else Soup()
            rest.merge(half).merge(half.mirrored())
            t.nose(no, bs[0], M, True)
            t.lamps(no, (rest,), M, True)
            front, rest = rest.cut_x(S.X_TIP - S.CUT)
            t.put(no, "NoseBody", t.mesh("NoseBody", lambda: front, M))
        t.put(no, "Body", t.mesh(f"Body_{form}", lambda: rest, M))
        for f, e, sg in S.ENDS:
            t.put(no, "EndGear" + ("N" if sg < 0 else "T"), gear[end_cut(e)], end_matrix(f, sg))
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
    t.animate()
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
    t_, _m, _s = build(v, sets=2 if "16" in sys.argv else 1)
    objs_ = list(t_.root.children_recursive)
    lo_, hi_ = bounds(objs_)
    print("[e4]", v, len(objs_), "objects, triangles / draws", stats(objs_), "bounds", np.round(lo_, 3), np.round(hi_, 3), f"{time.time() - t0:.0f} s")
    for k_, me_ in sorted(t_.meshes.items(), key=lambda q: -len(q[1].polygons)):
        print("   ", k_, len(me_.polygons), len(me_.materials), "x", me_.users)
