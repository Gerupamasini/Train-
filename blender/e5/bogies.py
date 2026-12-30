"""台車。先頭車・中間車の形式名と、動力のある車両は spec.BOGIE にある。共通の新幹線台車部品 (lib.parts.hsr_bogie) を E5 系・E6 系の寸法で置く。

車輪径 860 mm・軸距 2,500 mm は公表値。側面のカバーにほとんど隠れるので、軸箱まわりの形は共通部品のままにしている。枠と輪軸のメッシュは、
同じ種類の台車すべてで共有する。
"""
import bmesh
import bpy
import numpy as np

import hull
import spec as S
from lib import bl, parts
from lib.parts import hsr_bogie as HB

KIND = S.BOGIE


class _Car:
    """hsr_bogie.build が使う最小限の口"""

    def __init__(self, coll, mats):
        self.c, self.M = coll, mats

    def coll(self, cat):
        return self.c

    def part(self, name, pieces, cat, matrix, kind="", parent=None, **meta):
        ob = parts.make(name, pieces, self.c, matrix, kind)
        if parent is not None:
            bl.parent(ob, parent)
        return ob

    def copy(self, src, name, matrix, parent=None, **meta):
        ob = parts.instance(src, name, matrix, self.c)
        ob.parent = None
        ob.matrix_world = matrix
        if parent is not None:
            bl.parent(ob, parent)
        return ob


def thin(o, ratio):
    """三角形の数を減らす（材質の境は残す）"""
    m = o.modifiers.new("dec", "DECIMATE")
    m.ratio, m.use_collapse_triangulate, m.delimit = ratio, True, {"MATERIAL"}
    bl.apply_modifiers(o)
    bl.shade(o, 32)


def trim(o, gap=.045):
    """先頭寄りの台車: 細くなっていく鼻のカバーの外へ出る部品（ダンパーの受けなど、つながった面のまとまり）を取り除く"""
    b = bmesh.new()
    b.from_mesh(o.data)
    b.verts.ensure_lookup_table()
    P = np.array([v.co for v in b.verts])
    d = (S.HEAD_LEN - .5 * (S.CAR_LEN - S.BOGIE_CC) - S.BOGIE_CC) - P[:, 0]
    out = (hull.load().inside(d, np.abs(P[:, 1]) + gap, P[:, 2]) <= 0) & (P[:, 2] > S.BOTTOM_Z + .02)
    seen, kill = set(), []
    for v in b.verts:
        if v.index in seen:
            continue
        part, todo = [], [v]
        seen.add(v.index)
        while todo:
            a = todo.pop()
            part.append(a)
            for e in a.link_edges:
                w = e.other_vert(a)
                if w.index not in seen:
                    seen.add(w.index)
                    todo.append(w)
        if any(out[a.index] for a in part):
            kill += part
    bmesh.ops.delete(b, geom=kill, context="VERTS")
    b.to_mesh(o.data)
    b.free()


def templates(coll, M):
    """{(電動か, 先頭台車か): (枠のメッシュ, 輪軸のメッシュ)}。原点は台車の中心・レール上面"""
    car = _Car(coll, M)
    P = HB.params(gauge=S.GAUGE, wheel_r=S.WHEEL_R, wheelbase=S.WHEELBASE, axle_discs=(-0.26, 0.26), yaw_z=0.43, yaw_y=S.YAW_Y, airspring_y=S.YAW_Y - .24)
    out, wheels = {}, {}
    for powered, atc in ((False, True), (False, False), (True, False), (True, True)):
        kind = KIND[powered]
        fr = HB.build(car, "T_" + kind, parts.at((0, 0, 0), 0), P, {}, powered=powered, atc=atc, kind=kind)
        obs = [fr] + list(fr.children_recursive)
        ws = [o for o in obs if "Wheelset" in o.name]
        rest = [o for o in obs if o not in ws]
        if powered not in wheels:
            thin(ws[0], .45)
            wheels[powered] = ws[0].data                   # 原点は車軸の中心
            wheels[powered].name = "Wheelset_" + kind
        for o in rest:                                     # 複製のメッシュを実体にしてから 1 つにまとめる
            o.data = o.data.copy()
            w = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = w
        j = bl.join(rest, "Bogie_" + kind)
        j.data.transform(j.matrix_world)
        if atc:
            trim(j)
        thin(j, .42)
        j.data.name = "Bogie_" + kind + ("_ATC" if atc else "")
        out[powered, atc] = (j.data, wheels[powered])
        for o in [j] + ws:
            bpy.data.objects.remove(o)
    return out


def place(T, coll, name):
    """選ばれている車両の台車を置く（車両自身の座標）"""
    out = []
    for i, (d, rot) in enumerate(zip(S.BOGIE_D, (0, 180))):
        fm, wm = T[S.POWER, S.HEAD and i == 0]
        fr = bpy.data.objects.new(f"{name}_Bogie{i + 1}", fm)
        coll.objects.link(fr)
        fr.matrix_world = parts.at((S.X_TIP - d, 0, 0), rot)
        fr["bogie_type"] = KIND[S.POWER]
        out.append(fr)
        for k, x in enumerate((S.WHEELBASE / 2, -S.WHEELBASE / 2)):
            w = bpy.data.objects.new(f"{name}_Wheelset{2 * i + k + 1}", wm)
            coll.objects.link(w)
            w.parent = fr
            w.matrix_local = parts.at((x, 0, S.WHEEL_R), 0)
            out.append(w)
    return out
