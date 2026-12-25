"""印刷キット: 台車。中央のはり 1、側枠 2、車輪 4、車軸の筒 2、回転軸 1 で 1 台分。

車軸は φ2 mm の金属丸棒。側枠の内側の穴で受けるので、車輪は回る。側枠は内側の平らな面を下にして
印刷でき、細部が上を向く。形は lib.parts.hsr_bogie の側枠・軸箱・ばね・ヨーダンパを 1/87 で
割れない太さにしたもの。
"""
import numpy as np

import kit_spec as Q
import spec as S
from kit_geom import add, box, common, cut, cyl, prism, revolve
from lib.parts import hsr_bogie as HB
from mesh import rrect

MM = Q.MM
Y0, Y1 = Q.SIDE_Y
A, R = Q.AXLE_X, Q.WHEEL_R
TENON = (4.0, 5.2, 6.6, 1.5)               # 側枠へのほぞ: 半幅、下端、上端、深さ


def bolster():
    z0, z1 = Q.BOLSTER_Z
    o = prism(rrect(-6.5, 6.5, -Y0 + .05, Y0 - .05, 1.0, 5), "XY", z0, z1)
    w, a, b, h = TENON
    add(o, box(-w, w, -Y0 - h + .1, Y0 + h - .1, a, b))
    for s in (-1, 1):                         # 横はりの間のくぼみ（下面）
        for t in (-1, 1):
            cut(o, box(s * 1.6, s * 5.0, t * 5.2, t * 9.0, z0 - 1, z0 + .8))
    add(o, cyl((0, 0, 0), [0, 0, 1], 4.5, z1 - .5, Q.Z_DECK - .15, seg=48))              # 車体の重さを受ける輪
    cut(o, cyl((0, 0, 0), [0, 0, 1], Q.PIVOT_D / 2 + Q.FIT, 0, 20, seg=48))
    return o


def side():
    """側枠（左、外向き = +y）。前後対称なので 4 枚とも同じ"""
    P = HB.params(gauge=S.GAUGE, wheel_r=S.WHEEL_R, wheelbase=S.WHEELBASE)
    prof = np.array(HB._sideframe_outline(P)) * Q.K
    o = prism(prof, "XZ", Y0, Y1)
    c = lambda x, z, r, y0, y1, r1=None, n=32: cyl((x, 0, z), [0, 1, 0], r, y0, y1, r1, n)
    for s in (-1, 1):
        x = s * A
        add(o, box(x - 2.3, x + 2.3, Y0, Y0 + 1.6, R - 1.2, MM(.80)))                       # 裏打ち（軸箱と枠をつなぐ）
        add(o, box(x - 1.75, x + 1.75, Y0, Y1 + .1, R, MM(.62)), c(x, R, 2.05, Y0, Y1 + .6), c(x, R, 1.45, Y1, Y1 + 1.0))
        arm = [(x, R - 1.35), (x - s * 3.6, R - 1.1), (x - s * 6.4, R + .5), (x - s * 6.4, R + 2.0), (x - s * 3.6, R + 1.2), (x, R + .7)]
        add(o, prism(arm, "XZ", Y0, Y1 - .3), c(x - s * 6.0, R + 1.2, .85, Y0, Y1 + .25))
        # 軸ばね（らせんは輪の溝で表す）
        z0, z1 = MM(.60), MM(.785)
        sp = cyl((x, Y1 - 1.2, 0), [0, 0, 1], 1.35, z0, z1 + .2, seg=28)
        for z in np.arange(z0 + .45, z1 - .3, 1.0):
            ring = cyl((x, Y1 - 1.2, 0), [0, 0, 1], 2.2, z, z + .45, seg=28)
            cut(sp, cut(ring, cyl((x, Y1 - 1.2, 0), [0, 0, 1], 1.05, z - 1, z + 1, seg=28)))
        add(o, common(sp, box(-30, 30, Y0, 30, 0, 30)))
        # 軸ダンパ（外側）
        xd = x + s * 3.0
        add(o, cyl((xd, Y1 - .7, 0), [0, 0, 1], .62, R + .3, MM(.80), seg=20), box(x, xd, Y0, Y1 - .7, R + .2, R + 1.4), box(xd - .7, xd + .7, Y0, Y1 - .2, MM(.765), MM(.905) - .3))
    # 空気ばねと受け
    add(o, box(-MM(.36), MM(.36), Y0, Y1 + 2.4, MM(.565), MM(.665)))
    air = revolve((0, Y1 + .2, 0), [0, 0, 1], [(2.0, MM(.66)), (2.75, MM(.71)), (2.9, MM(.76)), (2.75, MM(.82)), (2.3, MM(.87)), (2.3, MM(.90))], 40)
    add(o, common(air, box(-30, 30, Y0, 30, 0, 30)))
    add(o, box(-5.3, 5.3, Y0, Y1, 4.0, MM(.665)))                 # ほぞ穴のまわりを厚くする（ヨーダンパの陰）
    # ヨーダンパ: 下端の高さの横棒。側枠に半分うめる
    zy, y = MM(.43), Y1 + .35
    add(o, cyl((0, y, zy), [1, 0, 0], .80, -9.6, -3.6, seg=24), cyl((0, y, zy), [1, 0, 0], .55, -4, .4, seg=24), c(.2, zy, .85, Y0, y + .8, n=24), c(-9.8, zy, .85, Y0, y + .8, n=24))
    add(o, box(-10.6, .9, Y0, Y0 + 1.6, zy - .7, MM(.50)))
    # 車軸の穴、はりのほぞ穴
    for s in (-1, 1):
        cut(o, c(s * A, R, Q.AXLE_D / 2 + Q.BORE[1], Y0 - 1, .5 * Q.AXLE_L + .12, n=28))
    w, a, b, h = TENON
    f = Q.FIT * .7
    cut(o, box(-w - f, w + f, Y0 - 1, Y0 + h, a - f, b + f))
    return o


def wheel():
    """車輪（内側の面が y = 0、外側が y = 幅）"""
    w, rf = Q.WHEEL_W, R + Q.FLANGE_H
    tread = lambda y: R + (w * .5 - y) * .05                    # 踏面の勾配 1:20
    prof = [(rf - .25, 0), (rf, .22), (rf, .42), (rf - .3, .72), (tread(1.05), 1.05), (tread(w - .2), w - .2), (tread(w) - .2, w), (R - .95, w), (R - 1.2, w - .55), (1.95, w - .55), (1.7, w), (.3, w), (.3, 0)]
    o = revolve((0, 0, 0), [0, 1, 0], [(rf - .25, 0)] + prof[1:-2] + [(.3, w)], 72)
    for k in range(6):                                          # ブレーキ円板のボルト
        a = 2 * np.pi * k / 6
        cut(o, cyl((2.95 * np.cos(a), 0, 2.95 * np.sin(a)), [0, 1, 0], .32, w - .95, w + 1, seg=14))
    return cut(o, cyl((0, 0, 0), [0, 1, 0], Q.AXLE_D / 2 + Q.BORE[0], -1, 9, seg=32))


def sleeve():
    """車軸の筒。長さが車輪の間隔を決める。中央にブレーキ円板"""
    h = Q.BACK / 2
    o = cyl((0, 0, 0), [0, 1, 0], 2.4, -h, h, seg=36)
    add(o, revolve((0, 0, 0), [0, 1, 0], [(2.3, -1.8), (3.5, -.55), (3.5, .55), (2.3, 1.8)], 48))
    return cut(o, cyl((0, 0, 0), [0, 1, 0], Q.AXLE_D / 2 + Q.BORE[1], -20, 20, seg=32))


def pivot():
    """台車の回転軸。つばではりを下から支え、軸の上端が床に当たって止まる。皿ねじ M2 で床下に締める"""
    z1 = Q.BOLSTER_Z[0] - .1
    z0 = z1 - 1.3
    o = cyl((0, 0, 0), [0, 0, 1], 4.0, z0, z1, seg=48)
    add(o, cyl((0, 0, 0), [0, 0, 1], Q.PIVOT_D / 2, z1 - .5, Q.Z_DECK, seg=48))
    r = Q.CSK / 2
    return cut(o, cyl((0, 0, z0), [0, 0, 1], Q.HOLE / 2, -1, 20, seg=28), cyl((0, 0, z0), [0, 0, 1], r + .5, -.5, r - Q.HOLE / 2 + .2, Q.HOLE / 2 - .2, 28))
