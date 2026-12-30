"""台車 DT21B（電動車）と TR62（制御車）。写真から読んだ形（ウイングばね式の軸箱、揺れ枕、防雪のカバー）を numpy で組む。

1 台車の座標: 中心が原点、+X が前、Z = 0 がレール上面。
"""
import math

import numpy as np

import spec as S
from lib import bl, parts
from lib.parts.wheelset import wheelset
from lib.shapes import EYE, box, disc, lathe, tube
from lib.soup import Soup, round_corners, unit

YF = .985                                                  # 側ばりの中心
A = S.WHEELBASE / 2


def plate(s, prof, y0, y1, mat, bevel=0.0):
    """(x, z) の輪郭を y0〜y1 の厚みにした板"""
    p = np.asarray(prof, float)
    P = lambda y: np.stack([p[:, 0], np.full(len(p), y), p[:, 1]], 1)
    t = unit(np.roll(p, -1, 0) - np.roll(p, 1, 0))
    ar = np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1])
    n = np.stack([t[:, 1], 0 * t[:, 0], -t[:, 0]], 1) * (1 if ar > 0 else -1)
    s.quads(P(y0), P(y1), n, None, mat, True)
    s.polygon(P(y0), [0, -1, 0], None, mat)
    s.polygon(P(y1), [0, 1, 0], None, mat)


def coil(s, c, r, z0, z1, wire, turns, mat="spring", seg=14, tube_seg=6):
    """コイルばね"""
    n = int(turns * seg)
    a = np.linspace(0, 2 * math.pi * turns, n + 1)
    z = np.linspace(z0 + wire, z1 - wire, n + 1)
    tube(s, np.stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a), z], 1), wire, mat, tube_seg)


def frame(kind, lite=False):
    s = Soup()
    m = "bogie"
    zr = S.WHEEL_R[kind]
    # 側ばり: 中央が低く、両端が軸ばねの上へ上がるプレス鋼板の箱
    top = [(-1.62, .80), (-1.50, .86), (-.62, .86), (-.42, .70), (.42, .70), (.62, .86), (1.50, .86), (1.62, .80)]
    bot = [(1.62, .69), (1.42, .665), (.66, .665), (.44, .50), (-.44, .50), (-.66, .665), (-1.42, .665), (-1.62, .69)]
    o = round_corners(top + bot, .06, 3)
    plate(s, o, YF - .085, YF + .085, m)
    for x0, z0, x1, z1 in ((-1.45, .862, -.62, .862), (.62, .862, 1.45, .862), (-.42, .702, .42, .702)):
        box(s, ((x0 + x1) / 2, YF, z0), EYE, ((x1 - x0) / 2, .105, .008), m, .003)
    box(s, (0, YF, .497), EYE, (.46, .105, .008), m, .003)
    if not lite:
        for x in (-.52, .52):                                # 肩の継ぎ板とリベット
            for k in range(3):
                disc(s, (x + .05 * (k - 1), YF + .086, .70 + .03 * k * (1 if x < 0 else -1)), [0, 1, 0], .013, m, 8, .006)
    # 横ばり
    for x in (-.40, .40):
        box(s, (x, YF / 2, .66), EYE, (.085, YF / 2, .095), m, .012)
    # 揺れ枕（上揺れ枕、枕ばね、下揺れ枕、吊りリンク）
    box(s, (0, .55, .90), EYE, (.20, .62, .055), m, .012)
    box(s, (0, .98, .885), EYE, (.24, .20, .050), m, .012)
    box(s, (0, YF + .13, .30), EYE, (.40, .13, .030), m, .010)
    if lite:
        lathe(s, (0, YF + .12, .33), [0, 0, 1], [(.125, 0), (.125, .50)], "spring", 12)
    else:
        coil(s, (0, YF + .12), .118, .335, .835, .026, 5.2)
        coil(s, (0, YF + .12), .062, .335, .835, .014, 8.0, seg=10, tube_seg=5)
        lathe(s, (0, YF + .12, .325), [0, 0, 1], [(.155, 0), (.155, .018), (.09, .022)], m, 20)
        lathe(s, (0, YF + .12, .845), [0, 0, -1], [(.160, 0), (.160, .030), (.09, .034)], m, 20)
    box(s, (0, YF + .12, .862), EYE, (.17, .16, .018), m, .006)
    for x in (-.32, .32):                                    # 吊りリンク
        for dy in (.045, .21):
            box(s, (x, YF + dy, .475), EYE, (.026, .011, .205), m, .005)
        for z in (.665, .305):
            tube(s, [(x, YF + .02, z), (x, YF + .245, z)], .023, "steel_dark", 10)
            disc(s, (x, YF + .245, z), [0, 1, 0], .032, m, 10, .010)
        box(s, (x, YF + .12, .705), EYE, (.055, .13, .030), m, .008)
    # 防雪のおおい（枕ばねの下の、波形に折った板。写真で目立つ）
    if not lite:
        w = [(-.44, .300), (-.37, .245), (-.30, .245), (-.24, .212), (-.15, .245), (-.06, .212), (.06, .245), (.15, .212), (.24, .245), (.30, .245), (.37, .245), (.44, .300)]
        plate(s, w + [(x, z + .008) for x, z in w[::-1]], YF + .01, YF + .30, m)
        for x in (-.37, .37):
            box(s, (x, YF + .155, .262), EYE, (.030, .13, .012), m, .003)
    # オイルダンパー（枕ばねのわき、斜め）
    d0, d1 = np.array([.235, YF + .17, .34]), np.array([.265, YF + .17, .84])
    u = unit(d1 - d0)
    lathe(s, d0, u, [(0, 0), (.036, 0), (.036, .24), (.046, .245), (.046, .43), (.018, .435), (.018, .50)], "damper", 8 if lite else 16)
    # 軸箱: 左右の翼に軸ばね、中央に丸いふた
    for x in (-A, A):
        c = np.array([x, YF, zr])
        if lite:
            box(s, c, EYE, (.13, .12, .13), m, .02)
        else:
            w = round_corners([(-.33, -.20), (-.16, -.205), (-.12, -.155), (.12, -.155), (.16, -.205), (.33, -.20), (.33, -.165), (.18, -.155), (.150, .06), (.10, .140), (-.10, .140), (-.150, .06), (-.18, -.155), (-.33, -.165)], .02, 2)
            plate(s, w + [x, zr], YF - .10, YF + .10, m)
            f = lambda y: c + [0, y, 0]
            lathe(s, f(.10), [0, 1, 0], [(.132, 0), (.132, .020), (.118, .030), (.095, .034), (.090, .044), (0, .050)], m, 24)
            for k in range(6):
                a = math.radians(60 * k + 30)
                disc(s, f(.128) + [.107 * math.cos(a), 0, .107 * math.sin(a)], [0, 1, 0], .012, "bolt", 6, .010)
        for dx in (-.245, .245):                             # 軸ばね（二重コイル）と、上下の受け
            z0, z1 = zr - .165, .668
            if lite:
                lathe(s, (x + dx, YF, z0), [0, 0, 1], [(.085, 0), (.085, z1 - z0)], "spring", 10)
            else:
                coil(s, (x + dx, YF), .078, z0 + .01, z1, .017, 4.6, seg=12)
                lathe(s, (x + dx, YF, z0), [0, 0, 1], [(.108, -.012), (.108, .010), (.030, .012), (.030, .30)], m, 16)
                lathe(s, (x + dx, YF, z1), [0, 0, -1], [(.112, 0), (.112, .055), (.094, .060)], m, 16)
        for dx in (-.13, .13):                               # 軸箱守（すり板）
            box(s, (x + dx * 1.22, YF - .02, .60), EYE, (.016, .075, .10), m, .004)
    # ブレーキ
    if kind == "DT21":                                       # 踏面の両抱き。てこと制輪子
        for x in (-A, A):
            for sg in (-1, 1):
                xx = x + sg * (zr + .035)
                if lite and abs(xx) > 1.5:
                    continue
                th = np.radians(np.linspace(-24, 24, 7))
                r0, r1 = zr + .006, zr + .052
                arc = [(x + sg * r0 * math.cos(t), zr - .03 + r0 * math.sin(t)) for t in th] + [(x + sg * r1 * math.cos(t), zr - .03 + r1 * math.sin(t)) for t in th[::-1]]
                plate(s, arc, .555, .635, "brake_shoe")
                box(s, (xx + sg * .045, .595, zr), EYE, (.028, .05, .14), m, .008)
                box(s, (xx + sg * .040, .70, .60), EYE, (.022, .018, .22), m, .006)
        if not lite:
            tube(s, [(-A + .52, .70, .40), (A - .52, .70, .40)], .016, "steel_dark", 8)
            tube(s, [(-A - .50, .70, .36), (-A - .50, -.70, .36)], .020, "steel_dark", 8)
            tube(s, [(A + .50, .70, .36), (A + .50, -.70, .36)], .020, "steel_dark", 8)
            lathe(s, (.0, .72, .74), [1, 0, 0], [(0, -.16), (.075, -.16), (.075, .10), (.02, .12), (.02, .28)], m, 16)
    else:                                                    # 車軸のディスクをはさむキャリパー
        for x in (-A, A):
            sg = -1 if x > 0 else 1
            for y in (.29,):
                box(s, (x + sg * .40, y, .60), EYE, (.10, .10, .075), m, .012)
                for dy in (-.075, .075):
                    box(s, (x + sg * .27, y + dy, .50), EYE, (.13, .014, .035), m, .006)
                    box(s, (x + sg * .20, y + dy * .92, zr + .02), EYE, (.05, .012, .10), "brake_shoe", .004)
    # 端ばり、雪かき
    for x in (-1.60, 1.60):
        box(s, (x, YF / 2, .745), EYE, (.045, YF / 2, .055), m, .010)
    # 配管
    if not lite:
        tube(s, [(-1.50, YF - .11, .80), (-.70, YF - .11, .80), (-.50, YF - .11, .66), (.50, YF - .11, .66), (.70, YF - .11, .80), (1.50, YF - .11, .80)], .014, "conduit", 6)
        for x in (-.45, .45):
            tube(s, [(x, .86, .78), (x + .03, .95, .93), (x - .02, .99, 1.03)], .016, "hose", 6)
    out = Soup().merge(s).merge(s.mirrored())
    # 心皿、側受け
    lathe(out, (0, 0, .84), [0, 0, 1], [(.20, 0), (.20, .12), (.14, .13), (.14, .19)], m, 12 if lite else 24)
    if kind == "DT21":                                       # 主電動機 2 台と歯車箱
        for x in (-A, A):
            sg = -1 if x > 0 else 1
            c = np.array([x + sg * .40, .0, .50])
            lathe(out, c - [0, .36, 0], [0, 1, 0], [(0, 0), (.20, 0), (.255, .05), (.255, .52), (.225, .56), (.225, .62), (.12, .66), (0, .66)], "motor", 12 if lite else 28)
            if not lite:
                box(out, c + [0, -.05, .235], EYE, (.12, .20, .05), "motor", .015)
                for k in range(8):
                    a = math.radians(45 * k + 22)
                    disc(out, c + [.185 * math.cos(a), .275, .185 * math.sin(a)], [0, 1, 0], .022, "gap", 8, .001)
                lathe(out, (x + sg * .40, .30, .50), [0, 1, 0], [(.10, 0), (.10, .07), (.05, .075), (.05, .14)], "steel_dark", 16)
            lathe(out, (x, .385, zr), [0, 1, 0], [(0, 0), (.24, 0), (.27, .02), (.27, .09), (.24, .11), (0, .11)], "motor", 12 if lite else 24)
            lathe(out, (x + sg * .40, .385, .50), [0, 1, 0], [(0, 0), (.13, 0), (.15, .02), (.15, .09), (.13, .11), (0, .11)], "motor", 10 if lite else 20)
    return out


def templates(coll, M, lite=False):
    """{形式: (台車枠のメッシュ, 輪軸のメッシュ)}"""
    out = {}
    for kind in S.WHEEL_R:
        o = frame(kind, lite).to_object("Bogie_" + kind, coll, M)
        fm = o.data
        fm.name = "Bogie_" + kind
        bpy_remove(o)
        r = S.WHEEL_R[kind]
        seg = 28 if lite else 64
        p = wheelset(coll, M, S.GAUGE, r, axle_r=.080, journal_y=.965, journal_r=.055, journal_w=.14, axle_discs=() if kind == "DT21" or lite else (.29, -.29), seg=seg)
        w = bl.join(p, "Wheelset_" + kind)
        bl.shade(w, 35)
        w.data.name = "Wheelset_" + kind
        out[kind] = (fm, w.data)
        bpy_remove(w)
    return out


def bpy_remove(o):
    import bpy
    bpy.data.objects.remove(o)


def place(train, no, kind, tpl):
    fm, wm = tpl[kind]
    for i, d in enumerate(S.BOGIES):
        m = parts.at((10 - d, 0, 0), 180 * i)
        train.put(no, f"Bogie{i + 1}", fm, m)
        for j, x in enumerate((A, -A)):
            train.put(no, f"Wheelset{2 * i + j + 1}", wm, m @ parts.at((x, 0, S.WHEEL_R[kind]), 0))
