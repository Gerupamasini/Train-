"""前照灯と尾灯（後部標識灯）: 形と、点灯・消灯の切り替え。

灯は車体から分けて、先頭部ごとに 1 つのメッシュ Lights_<端> にする。
  N  新潟方の端（8 号車、16 両編成では 16 号車）    T  東京方の端（1 号車）    A・B  16 両編成の中間の先頭部（8・9 号車）
点け方は glTF の標準の拡張 KHR_materials_variants で持たせる。STATES の名前を選ぶと、材質だけが入れ替わる。
書き出したままの姿（切り替えを使わないソフトで見える姿）は最初の Forward。

光のにじみや照らす光を置くための目印として、空のノード <号車>_Lamp_<役割>_<L|R> も入れる。原点 = 灯の中心、
+X = 光の向き、大きさ = 灯の半径 [m]。役割は材質の名前で、その灯が点いているときの材質は <役割>_on。

前照灯は外側がシールドビーム（電球色）、内側が HID（白）。尾灯は赤い LED を長方形に敷き詰めたもの [公]。
灯の位置と大きさは spec.py（写真計測）。LED の数、反射鏡とレンズの細部、光の強さは推定。
"""
import math

import bpy
import numpy as np

import spec as S
from details import UP, X, box, disc, lathe
from mesh import Soup, unit

FWD = unit(np.array([1.0, 0.03, 0.01]))                     # 灯の向き
LED = (17, 6)                                               # LED の数（横、縦）[推]

# 灯の材質 {消灯のときの名前: {点き方: 名前}}。書いていない点き方では、消灯のときの材質のまま
MATS = {
    "beam_bowl": {"head": "beam_bowl_on"},
    "beam_core": {"head": "beam_core_on"},
    "beam_glass": {"head": "beam_glass_on"},
    "hid": {"head": "hid_on"},
    "hid_ring": {"head": "hid_ring_on"},
    "led_red": {"tail": "led_red_on"},
    "led_base": {"tail": "led_base_on"},
    "lamp_house": {"head": "lamp_house_head", "tail": "lamp_house_tail"},
    "glass_lamp": {"head": "glass_lamp_on", "tail": "glass_lamp_on"},
    "lamp_rim": {},
}
COVER = ("lamp_house", "glass_lamp")                        # 車体の側で作る、灯室の内側とカバーのガラス
# 切り替えの名前: それぞれの端の点き方（書いていない端は消灯）。Join と Split は 16 両編成だけ
STATES = {
    "Forward": dict(N="head", T="tail"),                    # 新潟方へ走る。中間の先頭部は消灯 [公]
    "Reverse": dict(N="tail", T="head"),                    # 東京方へ走る
    "Off": {},
    "Join": dict(N="tail", B="head", A="tail", T="head"),   # 9〜16 号車が、止まっている 1〜8 号車へ近づく [推]
    "Split": dict(N="head", B="tail", A="tail", T="tail"),  # 切り離すと、8・9 号車の尾灯が点く [公]
}
PAIR = ("Join", "Split")


def _ribbed(soup, c, r, h, pitch, mat, n=64, m=8):
    """縦筋の入った丸いガラス。筋は法線だけで表す"""
    side = unit(np.cross(UP, FWD))
    up = np.cross(FWD, side)
    u = np.linspace(-r, r, n + 1)
    v = np.sqrt(np.maximum(r * r - u * u, 0))[:, None] * np.linspace(-1, 1, m + 1)
    U = np.broadcast_to(u[:, None], v.shape)
    P = c + side * U[..., None] + up * v[..., None] + FWD * (h * (1 - (U ** 2 + v ** 2) / r ** 2))[..., None]
    N = unit(FWD + (side * U[..., None] + up * v[..., None]) * 2 * h / r ** 2 + side * (.45 * np.cos(2 * np.pi * U / pitch))[..., None])
    i, k = [q.ravel() for q in np.mgrid[0:n, 0:m]]
    for t in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
        soup.add(np.stack([P[i + a, k + b] for a, b in t], 1), np.stack([N[i + a, k + b] for a, b in t], 1), None, mat)


def _dome(c, r, h, mat, soup, seg, n=6, at=0.0):
    """半球に近い、丸いふくらみ"""
    a = np.linspace(0, math.pi / 2, n + 1)
    lathe(soup, c, FWD, [(r * math.cos(q), at + h * math.sin(q)) for q in a], mat, seg)


def _shape(lite):
    """片側の灯（左）"""
    s = Soup()
    seg = 16 if lite else 40
    (a, r), (b, q) = ((np.array([X(p[0]), p[1], p[2]]), rad) for p, rad in S.LAMPS)
    # 外側: シールドビーム。奥の壁から出る筒、押さえの輪、放物面の反射鏡、フィラメント、縦筋の入った前面ガラス
    back = lambda c: -(S.LAMP_BACK - (S.X_TIP - c[0]))
    lathe(s, a, FWD, [(r * 1.05, back(a)), (r * 1.05, .002), (r * 1.12, .006), (r * 1.12, .014), (r * 1.06, .019), (r * .985, .016)], "lamp_rim", seg)
    lathe(s, a, FWD, [(r * k, .012 - .056 * (1 - k * k)) for k in ((.985, .75, .45, .16, 0) if lite else (.985, .92, .84, .74, .62, .48, .34, .20, .10, 0))], "beam_bowl", seg)
    _dome(a, .013, .017, "beam_core", s, 8 if lite else 14, 2 if lite else 5, -.040)
    if not lite:
        lathe(s, a, FWD, [(.017, -.022), (.017, -.018), (.006, -.014), (0, -.013)], "lamp_rim", 16)      # フィラメントの前の遮光板
        for k in (.6, 2.7, 4.8):                                        # 遮光板の支え
            o = np.cross(FWD, UP) * math.cos(k) + UP * math.sin(k)
            p0, p1 = a + o * .016 - FWD * .020, a + o * r * .86 - FWD * .003
            box(s, (p0 + p1) / 2, [p1 - p0, np.cross(p1 - p0, FWD), np.cross(np.cross(p1 - p0, FWD), p1 - p0)], [np.linalg.norm(p1 - p0) / 2, .0012, .0012], "lamp_rim")
        _ribbed(s, a + FWD * .014, r * .985, .010, .0090, "beam_glass")
    # 内側: HID。筒、黒い輪、丸く出た集光レンズ
    lathe(s, b, FWD, [(q * 1.04, back(b)), (q * 1.04, .000), (q * 1.12, .005), (q * 1.12, .012), (q * 1.02, .017), (q * .98, .010)], "lamp_rim", seg)
    lathe(s, b, FWD, [(q * .98, .010), (q * .90, -.012), (q * .80, -.016), (q * .74, -.016)], "hid_ring", seg)
    _dome(b, q * .76, .026, "hid", s, seg, 3 if lite else 8, -.016)
    # 尾灯: 赤い LED を敷き詰めた長方形の板
    d, y0, y1, z0, z1 = S.TAIL
    c, w, h = np.array([X(d), (y0 + y1) / 2, (z0 + z1) / 2]), (y1 - y0) / 2, (z1 - z0) / 2
    ax = np.array([[1.0, 0, 0], [0, 1, 0], [0, 0, 1]])
    box(s, c - [.030, 0, 0], ax, [.030, w + .007, h + .007], "lamp_rim", .003)
    box(s, c, ax, [.002, w, h], "led_red" if lite else "led_base")
    if not lite:
        for y in y0 + (np.arange(LED[0]) + .5) * (y1 - y0) / LED[0]:
            for z in z0 + (np.arange(LED[1]) + .5) * (z1 - z0) / LED[1]:
                disc(s, [c[0] + .002, y, z], [1, 0, 0], .0044, "led_red", 8, .003, .0022)
    return s


def build(soups, lite=False):
    """左右の灯。灯室の内側とカバーのガラスも、灯といっしょに切り替わるように、車体の soups から移す"""
    s = _shape(lite)
    s.merge(s.mirrored())
    for q in soups:
        s.merge(q.pick(lambda m: m in COVER))
        rest = q.pick(lambda m: m not in COVER)
        q.P, q.N, q.T, q.M = rest.P, rest.N, rest.T, rest.M
    return s


def sockets():
    """灯の目印 [(名前, 中心, 半径)]。車両の座標"""
    (a, r), (b, q) = S.LAMPS
    d, y0, y1, z0, z1 = S.TAIL
    at = [("beam_core", (X(a[0]), a[1], a[2]), r), ("hid", (X(b[0]), b[1], b[2]), q), ("led_red", (X(d), (y0 + y1) / 2, (z0 + z1) / 2), (y1 - y0) / 2)]
    return [(f"Lamp_{n}_{k}", (x, y * g, z), rad) for n, (x, y, z), rad in at for k, g in (("L", 1), ("R", -1))]


def end_of(car, sets):
    """号車 → 端の名前"""
    return "T" if car == 1 else "N" if car == 8 * sets else "A" if car == 8 else "B"


def material(role, state):
    return MATS[role].get(state, role)


def lit(state, end):
    return STATES[state].get(end, "off")


def states(sets):
    return [n for n in STATES if sets > 1 or n not in PAIR]


def mesh_for(base, end, sets, M):
    """灯のメッシュの写しに、その端の点け方を書き込む"""
    me = base.copy()
    me.name = f"Lights_{end}"
    names = states(sets)
    for i, role in enumerate([m.name[3:] for m in base.materials]):
        me.materials[i] = M[material(role, lit(names[0], end))]
        by = {}
        for k, n in enumerate(names):
            by.setdefault(material(role, lit(n, end)), []).append(k)
        if not MATS[role]:
            continue                                        # どの点け方でも同じ
        for name, ks in by.items():
            d = me.gltf2_variant_mesh_data.add()
            d.material_slot_index, d.material = i, M[name]
            for k in ks:
                d.variants.add().variant.variant_idx = k
    return me


def register(sets):
    """場面に、切り替えの名前を並べる（書き出しが使う）"""
    p = bpy.context.preferences.addons["io_scene_gltf2"].preferences
    if not p.KHR_materials_variants_ui:                     # 書き出しの機能を有効にする（2 度目の登録はエラーになる）
        p.KHR_materials_variants_ui = True
    v = bpy.data.scenes[0].gltf2_KHR_materials_variants_variants
    v.clear()
    for i, n in enumerate(states(sets)):
        o = v.add()
        o.variant_idx = i                                   # 名前より先に入れないと、名前が書き換えられる
        o.name = n


def show(name, objects):
    """Blender の中で点け方を変える（レンダー用）。objects = {号車: 灯のオブジェクト}"""
    sets = max(objects) // 8
    for car, o in objects.items():
        for i, m in enumerate(o.data.materials):
            role = next(r for r in MATS if m.name[3:] in (r, *MATS[r].values()))
            o.data.materials[i] = bpy.data.materials["E4_" + material(role, lit(name, end_of(car, sets)))]
