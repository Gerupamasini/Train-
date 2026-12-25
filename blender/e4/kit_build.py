"""印刷キットの全部品を作り、個数・色・印刷の向き・組み立て位置をまとめる。

  python3 blender/e4/kit_build.py        書き出さずに部品の一覧を出す

部品は「組み立てたときの位置」で作る。Item.up は印刷台で上を向く方向、Item.places は組み立てたときの
置き場所（同じ部品を何か所かで使うもの）、Item.explode は分解図でずらす量。
"""
import os
import sys
import time
from dataclasses import dataclass, field

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import bpy                      # noqa: E402,F401
import numpy as np              # noqa: E402

import kit_body as KB           # noqa: E402
import kit_bogie as KG          # noqa: E402
import kit_geom as G            # noqa: E402
import kit_parts as KP          # noqa: E402
import kit_spec as Q            # noqa: E402
from lib import bl              # noqa: E402

I3 = np.eye(3)
TURN = np.diag([-1.0, -1.0, 1.0])                 # 上から見て半回転


@dataclass
class Item:
    name: str
    ob: object
    label: str
    mat: str                                      # 材料・色の区分
    up: tuple                                     # 印刷台で上になる向き
    explode: tuple = (0, 0, 0)
    places: list = field(default_factory=lambda: [(I3, np.zeros(3), (0, 0, 0))])     # (回転, 位置, 分解図の追加のずれ)

    @property
    def qty(self):
        return len(self.places)


def upright(up):
    """up を +z に向ける回転"""
    w = np.asarray(up, float)
    w = w / np.linalg.norm(w)
    if abs(w[2]) > .999:
        return np.diag([1.0, w[2], w[2]]).round(9) if w[2] < 0 else I3
    a = np.array([1.0, 0, 0]) if abs(w[0]) < .9 else np.array([0, 1.0, 0])
    u = a - w * (a @ w)
    u /= np.linalg.norm(u)
    return np.stack([u, np.cross(w, u), w])


def build(log=lambda *a: None):
    bl.reset_scene()
    t = time.time()
    F = G.Form()
    L, Rt = KB.Lines(F).collect(), KB.Lines(F, "R").collect()
    log(f"曲面と線 {time.time() - t:.0f} s")
    out = []

    def put(name, ob, label, mat, up, explode=(0, 0, 0), places=None):
        G.tidy(ob, name)
        out.append(Item(name, ob, label, mat, up, explode, *([places] if places else [])))

    sh = KB.shell(F, L, Rt)
    G.cut(sh, KP.wiper_hole(F, L))
    a, b = KB.halves(sh)
    log(f"車体 {time.time() - t:.0f} s")
    put("body_front", a, "車体 前", "body", (1, 0, 0), (45, 0, 45))
    put("body_rear", b, "車体 後", "body", (-1, 0, 0), (-20, 0, 45))
    put("joiner", KB.joiner(F), "継ぎ輪", "frame", (-1, 0, 0), (12, 0, 45))
    put("end_wall", KB.end_wall(F), "妻板", "body", (-1, 0, 0), (-60, 0, 45))
    a, b = KB.chassis(F)
    put("chassis_front", a, "床下 前", "frame", (0, 0, 1), (45, 0, 0))
    put("chassis_rear", b, "床下 後", "frame", (0, 0, 1), (-20, 0, 0))

    def pair(name, ob, label, mat, ex, up=(0, 1, 0)):
        """左側の部品と、その鏡像"""
        m = lambda v: (v[0], -v[1], v[2])
        r = G.mirrored(ob)
        put(name + "_L", ob, label + "（左）", mat, up, ex)
        put(name + "_R", r, label + "（右）", mat, m(up), m(ex))
    w = KP.windows(F)
    pair("windows_upper", w["windows_upper"], "2 階の窓", "clear", (-20, 42, 45))
    pair("windows_lower", w["windows_lower"], "1 階の窓", "clear", (-20, 42, 45))
    put("window_rear", G.mirrored(w["window_rear"]), "後ろの小窓（右）", "clear", (0, -1, 0), (-20, -42, 45))
    d = KP.doors(F)
    for n, lb, x in (("crew", "乗務員扉", 45), ("front", "客用扉 前", 45), ("rear", "客用扉 後", -20)):
        pair("door_" + n, d["door_" + n], lb, "body", (x, 30, 45))
        pair("glass_door_" + n, d["glass_door_" + n], lb + "の窓", "clear", (x, 46, 45))
    put("windscreen", KP.windscreen(F, L), "前面窓", "clear", tuple(KB.screen_frame(F, L)[0][3]), (45, 0, 75))
    pair("headlight", KP.headlight(F, L), "前照灯レンズ", "clear", (50, 12, 65), tuple(KB.lamp_frame(F, L)[0][3]))
    w, up = KP.wiper(F, L)
    put("wiper", w, "ワイパー", "black", tuple(up), (55, 0, 88))
    put("plow", KP.plow_part(F), "排障器", "blue", (0, 0, 1), (62, 0, 12))
    put("roof_ac", KP.roof_ac(F), "冷房の格子", "body", (0, 0, 1), (-20, 0, 72))
    put("gangway", KP.gangway(F), "幌", "black", (-1, 0, 0), (-82, 0, 45))
    put("coupler", KP.coupler(F), "連結器", "metal", (0, 1, 0), (-52, 0, 0))
    log(f"小物 {time.time() - t:.0f} s")
    # 台車 2 台
    B = [((-c, 0, 0), ex) for c, ex in zip(Q.BOGIES, (45, -20))]
    at = lambda c, p: np.array([c[0] + p[0], p[1], p[2]], float)
    put("bogie_frame", KG.bolster(), "台車のはり", "frame", (0, 0, 1), (0, 0, -30), [(I3, at(c, (0, 0, 0)), (e, 0, 0)) for c, e in B])
    put("bogie_side", KG.side(), "台車の側枠", "metal", (0, 1, 0), (0, 0, -30), [(R, at(c, (0, 0, 0)), (e, s * 14, 0)) for c, e in B for R, s in ((I3, 1), (TURN, -1))])
    z = Q.WHEEL_R
    put("wheel", KG.wheel(), "車輪", "metal", (0, 1, 0), (0, 0, -30), [(R, at(c, (x, s * Q.BACK / 2, z)), (e, s * 5, -12)) for c, e in B for x in (Q.AXLE_X, -Q.AXLE_X) for R, s in ((I3, 1), (TURN, -1))])
    put("axle_sleeve", KG.sleeve(), "車軸の筒", "metal", (0, 1, 0), (0, 0, -30), [(I3, at(c, (x, 0, z)), (e, 0, -12)) for c, e in B for x in (Q.AXLE_X, -Q.AXLE_X)])
    put("pivot", KG.pivot(), "台車の回転軸", "frame", (0, 0, 1), (0, 0, -44), [(I3, at(c, (0, 0, 0)), (e, 0, 0)) for c, e in B])
    log(f"台車 {time.time() - t:.0f} s")
    return F, L, out


def gauge(F, items):
    """試し刷り: 1 階の先頭側の窓のまわりだけを切り出した車体と、すきまを変えた窓 3 つ（下の縁の切り欠き 1〜3 個で見分ける）"""
    by = {i.name: i.ob for i in items}
    a, b = KB.window_boxes()[1][0][:2]
    d0, d1, z0, z1 = Q.MM(a) - 3.0, Q.MM(b) + 2.1, 11.5, 26.0
    a = G.common(G.dup(by["body_rear"]), G.box(-d1, -d0, 15.5, 25, 13.3, z1))
    G.tidy(a, "test_body")
    out = [Item("test_body", a, "試し刷り 車体", "body", (-1, 0, 0))]
    fit = Q.FIT
    for k, f in enumerate((fit - .05, fit, fit + .05)):
        Q.FIT = f
        b = G.common(KP.windows(F)["windows_lower"], G.box(-(d1 - .3), -d0, 5, 25, z0, z1))
        lo = G.tri_arrays(b)[0].min(0)
        n = f"test_window_{round(f * 100):02d}"
        G.cut(b, *[G.box(lo[0] + 2.0 + 1.6 * i, lo[0] + 2.8 + 1.6 * i, 0, 30, lo[2] - 1, lo[2] + .6) for i in range(k + 1)])
        G.tidy(b, n)
        out.append(Item(n, b, f"試し刷り 窓（すきま {f:.2f} mm、切り欠き {k + 1} 個）", "clear", (0, 1, 0)))
    Q.FIT = fit
    return out


if __name__ == "__main__":
    _F, _L, items_ = build(print)
    for it in items_:
        v, bad, n, tri = G.stats(it.ob)
        print(f"{it.name:22s} x{it.qty}  {v:6.2f} cm3  開いた辺 {bad}  かたまり {n}  {tri} 三角形")
