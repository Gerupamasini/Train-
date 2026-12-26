"""客室と運転台。セミクロスシート（扉の間にボックス席 2 組、扉の横と車端はロングシート）。

配置は公式の座席間隔 1,490 mm と窓割りから、形と色は N 編成と同じ 1000 番台の車内写真から。
座席・つり手は同じ形を 1 つだけ作り、build.py が並べる（メッシュの共有）。
"""
import math

import numpy as np

import shell as H
import spec as S
from lib.shapes import EYE, box, disc, lathe, pad, tube
from lib.soup import Patch, Soup, inside, resample, round_corners, rrect, unit

DEEP = .10                                                 # 内張りの深さ（外板から）
YW = S.HALF - DEEP
ZF = S.Z_FLOOR
Z1 = 3.16                                                  # 側の内張りの上端
CEIL = [(YW, Z1), (YW - .03, 3.24), (1.20, 3.32), (1.02, 3.37), (.80, 3.395), (.44, 3.405)]      # 天井の断面（中央のダクトの縁まで）
D_CAB = 2.15                                               # 乗務員室の仕切り
D_END = 19.64
PITCH = 1.49
AISLE = .40                                                # 通路側の座席の端


def flat(s, x, n, outer, holes, mat, uv=None):
    """x = 一定の壁。outer, holes = (y, z) の輪郭"""
    o = np.asarray(outer, float)
    lo, hi = o.min(0), o.max(0)
    pt = Patch([lo[0], hi[0]], [lo[1], hi[1]], .001).line(o, True)
    for h in holes:
        pt.line(np.asarray(h, float), True)
    q, tri = pt.triangulate()
    q = q[tri]
    c = q.mean(1)
    k = inside(o, c)
    for h in holes:
        k &= ~inside(np.asarray(h, float), c)
    T = None if uv is None else uv(q[k])
    s.add(np.stack([np.full(q[k].shape[:2], x), q[k][..., 0], q[k][..., 1]], -1), [n, 0, 0], T, mat)


def section(lo=ZF):
    """室内の断面の輪郭（左右とも）"""
    h = np.array([(YW, lo)] + CEIL)
    return np.vstack([h, (h * [-1, 1])[::-1]])


def side_wall(s, w, d0, d1):
    """側の内張りと客用扉の内側。左側の座標"""
    x = lambda d: 10 - d
    pt = Patch([d0, d1], [ZF, Z1], .004)
    holes = []

    def hole(a, b, z0, z1, r):
        if a > d0 and b < d1:
            holes.append(pt_line(pt, resample(rrect(a, b, z0, z1, r, 4), .3, True)))
    for d, wd in w["unit"]:
        hole(d - wd / 2, d + wd / 2, S.Z_WIN[0] - .012, S.Z_WIN[1], .006)
    for d, wd in w["pocket"]:
        hole(d - wd / 2 + .022, d + wd / 2 - .022, S.Z_POCKET[0] + .022, S.Z_POCKET[1] - .022, .07)
    h, z0, z1 = S.DOOR
    for d in S.DOORS:
        holes.append(pt_line(pt, np.array([(d - h, ZF - .01), (d + h, ZF - .01), (d + h, z1 - .02), (d - h, z1 - .02)])))
    uv, tri = pt.triangulate()
    q = uv[tri]
    c = q.mean(1)
    k = np.ones(len(c), bool)
    for lp in holes:
        k &= ~inside(lp, c)
    s.add(np.stack([10 - q[k][..., 0], np.full(q[k].shape[:2], YW), q[k][..., 1]], -1), [0, -1, 0], None, "wall")
    for d in S.DOORS:                                        # 扉の内側（ステンレス）
        yd = S.HALF - .089
        a, b, w0, w1, r = S.DOOR_WIN
        for sg in (-1, 1):
            o = np.array(sorted([(d + sg * .006, ZF), (d + sg * h, ZF), (d + sg * h, z1 - .02), (d + sg * .006, z1 - .02)]))[[0, 2, 3, 1]]
            p0, p1 = sorted((d + sg * a, d + sg * b))
            win = resample(rrect(p0 + .018, p1 - .018, w0 + .018, w1 - .018, r - .018, 4), .3, True)
            f = Patch([o[:, 0].min(), o[:, 0].max()], [ZF, z1 - .02], .001).line(win, True)
            uv, tri = f.triangulate()
            q = uv[tri]
            c = q.mean(1)
            q = q[~inside(win, c)]
            s.add(np.stack([10 - q[..., 0], np.full(q.shape[:2], yd), q[..., 1]], -1), [0, -1, 0], None, "door_steel")
            box(s, (x(d + sg * .085), yd - .010, 2.16), EYE, (.020, .012, .085), "steel", .005)
        box(s, (x(d), yd - .002, .5 * (ZF + z1)), EYE, (.006, .003, (z1 - ZF) / 2 - .01), "gasket")
        for sg in (-1, 1):                                   # 開口の縁
            xx = x(d + sg * h)
            s.quads(np.array([(xx, YW, ZF), (xx, YW, z1 - .02)]), np.array([(xx, yd, ZF), (xx, yd, z1 - .02)]), np.repeat([[sg, 0, 0.0]], 2, 0), None, "steel")
        s.quads(np.array([(x(d - h), YW, z1 - .02), (x(d + h), YW, z1 - .02)]), np.array([(x(d - h), yd, z1 - .02), (x(d + h), yd, z1 - .02)]), np.repeat([[0, 0, -1.0]], 2, 0), None, "steel")
        box(s, (x(d), YW - .016, 3.115), EYE, (h + .10, .018, .040), "panel_gray", .006)      # かもいの点検ぶた
        box(s, (x(d), YW - .05, ZF + .004), EYE, (h, .075, .004), "steel")          # くつずり


def pt_line(pt, lp):
    pt.line(np.asarray(lp, float), True)
    return np.asarray(lp, float)


def ceiling(s, d0, d1):
    """丸い天井、中央の冷房のダクト、吹き出し口、蛍光灯"""
    x0, x1 = 10 - d1, 10 - d0
    c = np.array(CEIL)
    t = unit(np.gradient(c, axis=0))
    n = np.stack([0 * t[:, 0], -t[:, 1], t[:, 0]], 1)
    n *= np.sign(n @ [0, -.3, -1])[:, None]
    P = lambda x: np.stack([np.full(len(c), x), c[:, 0], c[:, 1]], 1)
    s.quads(P(x0), P(x1), n, None, "ceiling")
    zd = 3.350                                              # ダクトの下面
    s.quads(np.array([(x0, .44, 3.405), (x0, .40, zd)]), np.array([(x1, .44, 3.405), (x1, .40, zd)]), np.repeat([[0, .9, -.3]], 2, 0), None, "ceiling_mid")
    s.quads(np.array([(x0, .40, zd), (x0, 0, zd)]), np.array([(x1, .40, zd), (x1, 0, zd)]), np.repeat([[0, 0, -1.0]], 2, 0), None, "ceiling_mid")
    for d in np.arange(d0 + .55, d1 - .3, .93):               # 吹き出し口
        box(s, (10 - d, .23, zd - .006), EYE, (.17, .095, .008), "grille", .003)
        for k in range(5):
            box(s, (10 - d, .23 - .064 + .032 * k, zd - .016), EYE, (.155, .004, .004), "gap")
    for d in np.arange(d0 + .95, d1 - .6, 1.55):              # 蛍光灯
        box(s, (10 - d, .66, 3.375), EYE, (.64, .045, .022), "ceiling_mid", .008)
        tube(s, [(10 - d - .60, .66, 3.330), (10 - d + .60, .66, 3.330)], .0165, "light", 8)
        for e in (-1, 1):
            box(s, (10 - d + e * .615, .66, 3.338), EYE, (.014, .020, .026), "wall", .004)


def racks(s, w, d0, d1):
    """荷棚（ステンレスの管と網）、その下の帽子掛け、上の広告枠。扉の前にはない"""
    edge = [d0] + [q for d in S.DOORS for q in (d - .70, d + .70)] + [d1]
    for a, b in zip(edge[::2], edge[1::2]):
        if b - a < .5:
            continue
        x0, x1 = 10 - b + .03, 10 - a - .03
        yo, z = 1.00, 2.985
        tube(s, [(x0, yo, z), (x1, yo, z)], .016, "steel", 8)
        for y in np.linspace(yo + .045, YW - .03, 6):
            tube(s, [(x0, y, z - .004 + .02 * (y - yo)), (x1, y, z - .004 + .02 * (y - yo))], .0045, "steel", 4, False)
        for x in np.linspace(x0, x1, max(2, round((x1 - x0) / .75) + 1)):
            tube(s, [(x, YW, z - .10), (x, YW - .10, z - .035), (x, yo, z)], .010, "steel", 6)
            box(s, (x, YW - .008, z - .06), EYE, (.018, .010, .075), "steel", .004)
        n = int((x1 - x0) / .80)                             # 荷棚の上の広告
        for i in range(n):
            xc = x0 + (i + .5) * (x1 - x0) / n
            k = (i + int(a * 3)) % 4
            c = np.array([xc, 1.262, 3.270])
            u, v = np.array([.30, 0, 0]), unit(np.array([0, -.62, .60])) * .105
            nn = unit(np.cross(u, v))
            nn = nn * np.sign(nn @ [0, -1, -1])
            q = np.array([c - u - v, c + u - v, c + u + v, c - u + v]) + nn * .012
            U = np.array([(1, 0), (0, 0), (0, 1), (1, 1)]) * [.25, .5] + [.25 * k, 0]
            s.polygon(q, nn, U, "poster")


def poles(s, d0, d1):
    """扉のわきの握り棒とそで仕切り、通路の上のつり手の棒。左側"""
    y, z = .56, 3.055
    m = "steel"
    tube(s, [(10 - d1, y, z), (10 - d0, y, z)], .0145, m, 8)
    for d in np.arange(d0 + .35, d1, 1.24):
        tube(s, [(10 - d, y, z), (10 - d, y + .02, z + .20), (10 - d, y + .06, 3.38)], .012, "wall", 6)
    for dc in S.DOORS:
        for sg in (-1, 1):
            d = dc + sg * .735
            if not d0 < d < d1:
                continue
            x = 10 - d
            tube(s, [(x, .83, ZF), (x, .83, 2.90), (x, .74, 3.02), (x, y, z)], .0165, m, 8)
            for zz in (1.98, 1.62):
                tube(s, [(x, .83, zz), (x, YW, zz)], .0125, m, 6)
            tube(s, [(x, YW - .05, ZF + .20), (x, YW - .05, 2.75)], .0125, m, 6)


def strap():
    """つり手: 帯と三角の握り。原点は棒の中心"""
    s = Soup()
    box(s, (0, 0, -.055), EYE, (.010, .0035, .075), "strap_belt")
    box(s, (0, 0, -.140), EYE, (.013, .010, .022), "strap", .003)
    a = round_corners([(0, -.150), (.070, -.272), (-.070, -.272)], .018, 2)
    a = np.vstack([a, a[:1]])
    tube(s, [(x, 0, z) for x, z in a], .0085, "strap", 6, False)
    return s


def straps():
    """つり手の位置 [(d, y の向き)]"""
    out = []
    for dc in S.DOORS:
        out += [dc + q for q in (-1.32, -1.08, -.84, -.42, -.14, .14, .42, .84, 1.08, 1.32)]
    return out


# ---- 座席（床が Z = 0、壁側の端が y = 0、通路は -Y の側） -----------------------------------
W_BOX = YW - AISLE


def _frame(sg):
    return np.array([[sg, 0, 0], [0, 1.0, 0], [0, 0, 1.0]])


def cushion(s, sg, y0, y1):
    """1 人分の幅ではなく 2 人がけ 1 脚: 座ぶとん、背、枕のおおい、脚の台"""
    yc, w = -(y0 + y1) / 2, y1 - y0
    ax = np.array([[0, 0, 1.0], [0, 1, 0], [sg, 0, 0]])
    pad(s, (sg * .295, yc, .385), ax, (.13, w, .47), "seat", .05, .035, .40)
    lean = math.radians(9)
    ax = np.array([[sg * math.cos(lean), 0, math.sin(lean)], [0, 1, 0], [-sg * math.sin(lean), 0, math.cos(lean)]])
    pad(s, (sg * .092, yc, .660), ax, (.085, w, .60), "seat", .04, .03, .40)
    pad(s, (sg * .080, yc, .850), ax, (.100, w - .10, .24), "seat_head", .04, .03)
    box(s, (sg * .29, yc, .175), EYE, (.17, w / 2 - .02, .145), "seat_base", .01)


def handles(s, sg):
    """通路側のひじ掛けと背の握り"""
    y = -W_BOX + .012
    tube(s, [(sg * .02, y, .98), (sg * .06, y - .016, 1.00), (sg * .10, y - .016, .92), (sg * .09, y, .80)], .013, "strap", 7)
    box(s, (sg * .30, y, .560), EYE, (.17, .024, .017), "strap", .010)
    tube(s, [(sg * .45, y, .555), (sg * .47, y, .44), (sg * .44, y, .33)], .013, "steel", 6)


def seat_double():
    """背中合わせの 2 脚。板の仕切りをはさむ"""
    s = Soup()
    for sg in (-1, 1):
        cushion(s, sg, .02, W_BOX - .03)
        handles(s, sg)
    box(s, (0, -W_BOX / 2, .50), EYE, (.012, W_BOX / 2, .48), "partition", .004)
    tube(s, [(0, -.02, .985), (0, -W_BOX + .05, .985), (0, -W_BOX - .002, .93), (0, -W_BOX - .002, .02)], .015, "steel", 8)
    return s


def seat_single():
    """ボックスの端の 1 脚。+X を向き、背は仕切り板"""
    s = Soup()
    cushion(s, 1, .02, W_BOX - .03)
    handles(s, 1)
    box(s, (-.005, -W_BOX / 2, .50), EYE, (.016, W_BOX / 2, .49), "partition", .005)
    box(s, (-.024, -W_BOX / 2, .11), EYE, (.004, W_BOX / 2 - .01, .10), "steel", .001)
    tube(s, [(-.005, -.02, 1.0), (-.005, -W_BOX + .05, 1.0), (-.005, -W_BOX - .002, .95), (-.005, -W_BOX - .002, .02)], .016, "steel", 8)
    return s


def bench(length):
    """壁に背を付けたロングシート。原点は長さの中心"""
    s = Soup()
    n = max(1, round(length / .85))
    w = (length - .02) / n
    for i in range(n):
        x = -length / 2 + .01 + (i + .5) * w
        ax = np.array([[0, 0, 1.0], [1, 0, 0], [0, 1, 0]])
        pad(s, (x, -.300, .385), ax, (.13, w - .006, .46), "seat", .045, .035, .40)
        lean = math.radians(12)
        ax = np.array([[0, -math.cos(lean), math.sin(lean)], [1, 0, 0], [0, math.sin(lean), math.cos(lean)]])
        pad(s, (x, -.085, .640), ax, (.10, w - .006, .44), "seat", .045, .035, .40)
    a = [(-.02, .02), (-.36, .02), (-.44, .30), (-.02, .30)]
    P = lambda x: np.array([(x, y, z) for y, z in a])
    L = length / 2 - .03
    s.quads(P(-L)[1:3], P(L)[1:3], np.repeat([[0, -.96, -.27]], 2, 0), None, "seat_base")
    for sg in (-1, 1):
        s.polygon(P(sg * L), [sg, 0, 0], None, "seat_base")
    s.quads(P(-L)[2:], P(L)[2:], np.repeat([[0, 0, 1.0]], 2, 0), None, "seat_base")
    box(s, (0, -.405, .16), unit([[1, 0, 0], [0, .96, -.27], [0, .27, .96]]), (.10, .006, .06), "steel", .003)
    return s


def layout(car):
    """[(種類, d, 向き)]。左右とも同じ。向き +1 = 前向き"""
    out = []
    mids = [(a + b) / 2 for a, b in zip(S.DOORS[:-1], S.DOORS[1:])]
    for m in mids:
        out += [("single", m - PITCH, -1), ("double", m, 1), ("single", m + PITCH, 1)]
        h = S.DOORS[1] - m - .75
        for sg in (-1, 1):
            out.append(("bench2", m + sg * (PITCH + .03 + (h - PITCH - .03) / 2), 1))
    a = D_CAB + .04 if car != "M" else 20 - D_END + .04
    out.append((f"bench{'2' if car != 'M' else '5'}f", (a + S.DOORS[0] - .75) / 2, 1))
    b = 18.42 if car == "T" else D_END - .04
    out.append((f"bench{'3' if car == 'T' else '5'}r", (S.DOORS[2] + .75 + b) / 2, 1))
    return out


def seat_makers():
    h = S.DOORS[1] - (S.DOORS[0] + S.DOORS[1]) / 2 - .75 - PITCH - .03
    return {"single": seat_single, "double": seat_double, "bench2": lambda: bench(h),
            "bench2f": lambda: bench(S.DOORS[0] - .75 - D_CAB - .04), "bench5f": lambda: bench(S.DOORS[0] - .75 - (20 - D_END) - .04),
            "bench3r": lambda: bench(18.42 - S.DOORS[2] - .75), "bench5r": lambda: bench(D_END - .04 - S.DOORS[2] - .75)}


# ---- 仕切り --------------------------------------------------------------------------
def end_wall(s, sign):
    """車端の仕切り: 中央に窓つきの引き戸、上に広告"""
    x, n = sign * (D_END - 10), -sign
    way = rrect(-.42, .42, ZF, 3.06, .04, 3)
    flat(s, x, n, section(), [way], "wall")
    for sg in (-1, 1):
        box(s, (x + n * .004, sg * .435, 2.14), EYE, (.010, .018, .925), "steel", .003)
    box(s, (x + n * .004, 0, 3.075), EYE, (.010, .45, .018), "steel", .003)
    win = rrect(-.22, .22, 2.18, 2.86, .05, 4)
    o = rrect(-.42, .42, ZF, 3.06, .04, 3)
    for k, xx in ((1, x - n * .02), (-1, x - n * .055)):
        flat(s, xx, n * k, o, [win], "door_cream")
    front_ring(s, win, x - n * .02, x - n * .055)
    s.polygon(np.array([(x - n * .0375, y, z) for y, z in win]), [n, 0, 0], None, "glass_in")
    box(s, (x - n * .008, .33, 2.13), EYE, (.012, .020, .085), "steel", .005)
    box(s, (x + n * .006, 0, 3.23), EYE, (.008, .34, .10), "panel_gray", .004)
    for sg in (-1, 1):
        box(s, (x + n * .05, sg * .62, 1.55), EYE, (.055, .055, .24), "tag_red" if sg > 0 else "panel_gray", .03)     # 消火器と箱


def front_ring(s, lp, x0, x1, mat="gasket"):
    t = unit(np.roll(lp, -1, 0) - np.roll(lp, 1, 0))
    n = np.stack([0 * t[:, 0], -t[:, 1], t[:, 0]], 1)
    c = lp.mean(0)
    n *= np.sign(np.einsum("ij,ij->i", n[:, 1:], c - lp))[:, None]
    f = lambda x: np.stack([np.full(len(lp), x), lp[:, 0], lp[:, 1]], 1)
    s.quads(f(x0), f(x1), n, None, mat, True)


def cab_back(s):
    """乗務員室との仕切り: 中央の戸、左右の窓（遮光幕つき）"""
    x = 10 - D_CAB
    wd = rrect(-.20, .20, 2.12, 2.86, .04, 3)
    wl, wr = rrect(.46, 1.16, 2.12, 2.86, .04, 3), rrect(-1.16, -.46, 2.12, 2.86, .04, 3)
    for n, xx, m in ((-1, x, "wall"), (1, x + .05, "cab_wall")):
        o = section() if n < 0 else np.array([(-1.34, ZF), (1.34, ZF), (1.34, 3.20), (1.1, 3.32), (-1.1, 3.32), (-1.34, 3.20)])
        flat(s, xx, n, o, [wd, wl, wr], m)
        for sg in (-1, 1):
            box(s, (xx + n * .003, sg * .34, 2.11), EYE, (.006, .012, .89), "steel" if n < 0 else m, .002)
        box(s, (xx + n * .003, 0, 3.01), EYE, (.006, .35, .012), "steel" if n < 0 else m, .002)
        box(s, (xx + n * .015, .26, 2.05), EYE, (.014, .030, .012), "steel", .004)
    for w in (wd, wl, wr):
        front_ring(s, w, x, x + .05)
    box(s, (x + .030, .81, 2.49), EYE, (.004, .35, .37), "blind")     # 運転士の後ろは幕を下ろしている
    for w in (wd, wr):
        s.polygon(np.array([(x + .025, y, z) for y, z in w]), [-1, 0, 0], None, "glass_in")


def wc(s):
    """車端の便所（左）と機器室（右）"""
    for sg, y0, d0 in ((1, .46, 18.44), (-1, .46, 18.44)):
        x0, x1 = 10 - D_END, 10 - d0
        s.polygon(np.array([(x0, sg * y0, ZF), (x1, sg * y0, ZF), (x1, sg * y0, 3.40), (x0, sg * y0, 3.40)]), [0, -sg, 0], None, "wall")
        c = [(y, z) for y, z in CEIL if y > y0]
        s.polygon(np.array([(x1, sg * y, z) for y, z in [(y0, ZF), (YW, ZF)] + c + [(y0, 3.40)]]), [1, 0, 0], None, "wall")
        if sg > 0:
            box(s, (10 - 19.05, y0 - .004, 2.12), EYE, (.30, .008, .87), "door_cream", .003)
            box(s, (10 - 18.82, y0 - .018, 2.10), EYE, (.030, .012, .012), "steel", .004)
            box(s, (10 - 19.05, y0 - .014, 2.72), EYE, (.12, .003, .045), "panel_gray", .001)
        else:
            box(s, (10 - 19.05, -y0 + .004, 2.12), EYE, (.42, .008, .86), "panel_gray", .003)


def saloon(car, wl, wr):
    """1 両の客室（座席とつり手を除く）"""
    s = Soup()
    d0, d1 = (D_CAB if car != "M" else 20 - D_END), D_END
    for w, m in ((wl, False), (wr, True)):
        h = Soup()
        side_wall(h, w, d0, d1 if car != "T" else 18.44)
        ceiling(h, d0, d1)
        racks(h, w, d0, d1 if car != "T" else 18.40)
        poles(h, d0, d1 if car != "T" else 18.40)
        s.merge(h.mirrored() if m else h)
    x0, x1 = 10 - d1, 10 - d0
    s.quads(np.array([(x0, -YW - .03, ZF), (x0, YW + .03, ZF)]), np.array([(x1, -YW - .03, ZF), (x1, YW + .03, ZF)]), np.repeat([[0, 0, 1.0]], 2, 0), None, "floor")
    for d in (5.9, 13.4) + ((8.1, 11.9) if car != "T" else ()):      # 床の点検ぶた
        for a, b in (((-.24, -.32), (.24, -.32)), ((-.24, .32), (.24, .32)), ((-.24, -.32), (-.24, .32)), ((.24, -.32), (.24, .32))):
            tube(s, [(10 - d + a[0], a[1], ZF), (10 - d + b[0], b[1], ZF)], .006, "steel", 4, False)
        disc(s, (10 - d, .22, ZF), [0, 0, 1], .028, "steel", 12, .002)
    for d in S.DOORS:                                        # 扉のところのすべり止め
        for sg in (-1, 1):
            box(s, (10 - d, sg * 1.10, ZF + .001), EYE, (.66, .20, .002), "floor_mat")
    for d in np.arange(d0 + 2.6, d1 - 1.2, 2.95):             # 中づりの広告
        for sg in (-1, 1):
            x = 10 - d + sg * .003
            for k, y in enumerate((.27, -.27)):
                a, b = (y - .255, y + .255) if sg > 0 else (y + .255, y - .255)
                q = np.array([(x, a, 2.965), (x, b, 2.965), (x, b, 3.325), (x, a, 3.325)])
                u0 = .25 * ((k + int(d * 2)) % 4)
                s.polygon(q, [sg, 0, 0], np.array([(0, 0), (1, 0), (1, 1), (0, 1)]) * [.25, .5] + [u0, .5], "poster")
        tube(s, [(10 - d, -.54, 3.332), (10 - d, .54, 3.332)], .007, "steel", 5)
    end_wall(s, -1)
    if car == "M":
        end_wall(s, 1)
    else:
        cab_back(s)
    if car == "T":
        wc(s)
    return s


# ---- 乗務員室 -------------------------------------------------------------------------
def cab(skl, skr):
    """乗務員室: 内張り、機器のならぶ計器台、ブレーキ弁、主幹制御器、運転士席、助士席"""
    s = Soup()
    P0 = S.P0
    dp = .072
    f0 = S.FDOOR_WIN
    for sk in (skl, skr):                                    # 外板に沿った内張り
        h = Soup()
        end = P0 + D_CAB - .05
        ps = np.unique(np.r_[np.linspace(0, S.U1, 9), np.linspace(S.U1, S.U2, 9), np.linspace(S.U2, end, 6)])
        vs = H.v_of(np.array([ZF, 1.6, 2.0, 2.5, 3.0, 3.18]))
        pt = Patch(ps, vs, .006)
        holes = []
        a, b, z0, z1 = S.FW
        q = resample(rrect(a + .024, b - .024, z0 + .024, z1 - .024, .06, 5), .06, True)
        c0, c1 = sk.w["crew"]
        m = .5 * (c0 + c1) + P0
        lps = [q, rrect(m - .145, m + .145, 2.22, 3.0, .02, 3)]
        if sk.w["cabwin"]:
            a, b = sk.w["cabwin"]
            lps.append(rrect(P0 + a + .018, P0 + b - .018, 2.583, 3.112, .02, 3))
        lps.append(np.array([(-.01, f0[2] + .026), (f0[1] - .026, f0[2] + .026), (f0[1] - .026, f0[3] - .026), (-.01, f0[3] - .026)]))
        for lp in lps:
            uv = np.stack([np.clip(lp[:, 0], 0, end), H.v_of(lp[:, 1])], 1)
            pt.line(uv, True)
            holes.append(uv)
        uv, tri = pt.triangulate()
        q = uv[tri]
        c = q.mean(1)
        k = np.ones(len(c), bool)
        for lp in holes:
            k &= ~inside(lp, c)
        q = q[k]
        P, N = sk.sh.base(q[..., 0], q[..., 1]), sk.sh.nor(q[..., 0], q[..., 1])
        h.add(P - N * dp, -N, None, "cab_wall")
        s.merge(h if sk is skl else h.mirrored())
    x0 = 10 - D_CAB + .05
    ps = np.r_[np.linspace(0, S.U1, 5), np.linspace(S.U1, S.U2, 9)[1:], P0 + D_CAB - .05]          # 床: 外板に沿った形
    P = skl.sh.base(ps, H.v_of(ZF)) - skl.sh.nor(ps, H.v_of(ZF)) * dp
    P[:, 2] = ZF
    s.polygon(np.vstack([P[::-1], P[1:] * [1, -1, 1]]), [0, 0, 1], None, "floor_cab")
    n = 13
    y = np.linspace(-1.36, 1.36, n)                          # 天井
    z = 3.17 + .18 * np.sqrt(np.clip(1 - (y / 1.37) ** 2, 0, 1))
    A, B = np.stack([np.full(n, x0), y, z], 1), np.stack([9.45 + 0 * y, y * .97, z - .04], 1)
    C = np.stack([9.64 - .10 * (np.abs(y) / 1.36) ** 3, y * .95, np.minimum(z - .16, 3.16)], 1)
    dn = np.repeat([[0, 0, -1.0]], n, 0)
    s.quads(A, B, dn, None, "cab_ceiling")
    s.quads(B, C, unit(dn + [-.6, 0, 0]), None, "cab_ceiling")
    # 運転台は床より 1 段高い（高運転台）
    zp = ZF + .36
    box(s, (8.85, .88, (ZF + zp) / 2), EYE, (.60, .42, (zp - ZF) / 2), "cab_dark", .01)
    g, dk = "desk", "cab_dark"
    # 計器台
    box(s, (9.36, .86, 1.98), EYE, (.20, .43, .40), g, .015)
    lean = math.radians(24)
    ax = np.array([[-math.cos(lean), 0, math.sin(lean)], [0, 1, 0], [math.sin(lean), 0, math.cos(lean)]])
    c = np.array([9.26, .86, 2.42])
    box(s, c, ax, (.045, .43, .125), g, .012)
    q = c + ax[0] * .046
    u, v = np.array([0, -.42, 0]), ax[2] * .115              # 運転士から見て左が +Y
    s.polygon(np.array([q - u - v, q + u - v, q + u + v, q - u + v]), ax[0], np.array([(0, .5), (1, .5), (1, 1), (0, 1)]), "gauges")
    lean2 = math.radians(62)
    ay = np.array([[-math.cos(lean2), 0, math.sin(lean2)], [0, 1, 0], [math.sin(lean2), 0, math.cos(lean2)]])
    c2 = np.array([9.10, .86, 2.245])
    box(s, c2, ay, (.03, .43, .085), g, .008)
    q = c2 + ay[0] * .031
    v = ay[2] * .078
    s.polygon(np.array([q - u - v, q + u - v, q + u + v, q - u + v]), ay[0], np.array([(0, 0), (1, 0), (1, .5), (0, .5)]), "gauges")
    box(s, (9.24, .86, 2.555), EYE, (.12, .44, .008), dk, .004)
    # ブレーキ弁（左）
    c = np.array([8.98, 1.17, 0])
    lathe(s, c + [0, 0, zp], [0, 0, 1], [(.10, 0), (.10, .03), (.075, .05), (.075, .52), (.11, .54), (.11, .60), (.05, .61), (.05, .66), (0, .66)], g, 20)
    tube(s, [c + [0, 0, zp + .67], c + [-.05, -.06, zp + .685], c + [-.11, -.12, zp + .70]], .013, "steel", 8)
    disc(s, c + [-.11, -.12, zp + .69], [0, 0, 1], .025, "knob", 14, .035, .012)
    # 主幹制御器（右）
    c = np.array([9.00, .55, 0])
    box(s, c + [0, 0, zp + .28], EYE, (.12, .10, .28), g, .02)
    lathe(s, c + [0, 0, zp + .56], [0, 0, 1], [(.095, 0), (.095, .05), (.04, .06), (.04, .10), (0, .10)], g, 20)
    tube(s, [c + [0, 0, zp + .67], c + [-.09, .02, zp + .68]], .013, "steel", 8)
    lathe(s, c + [-.10, .02, zp + .66], [0, 0, 1], [(.018, 0), (.026, .04), (.024, .08), (0, .09)], "knob_dark", 14)
    # 運転士席、助士席
    for y, zz in ((.86, zp), (-.90, ZF)):
        c = np.array([8.42, y, zz])
        lathe(s, c, [0, 0, 1], [(.14, 0), (.14, .02), (.045, .03), (.045, .40)], "steel_dark", 14)
        pad(s, c + [0, 0, .45], np.array([[0, 0, 1.0], [0, 1, 0], [1, 0, 0]]), (.10, .44, .42), "cab_seat", .06, .04)
        pad(s, c + [-.24, 0, .75], np.array([[1, 0, .14], [0, 1, 0], [-.14, 0, 1]]), (.08, .42, .46), "cab_seat", .07, .035)
    # 上の機器: 無線、スイッチ箱、モニター、日よけ
    box(s, (9.30, .62, 3.06), EYE, (.10, .15, .11), "device_cream", .015)
    s.polygon(np.array([(9.199, .72, 2.99), (9.199, .52, 2.99), (9.199, .52, 3.13), (9.199, .72, 3.13)]), [-1, 0, 0], None, "screen")
    box(s, (9.12, -.05, 3.13), EYE, (.12, .22, .10), dk, .01)
    for k in range(6):
        box(s, (9.00, .10 - .06 * k, 3.12), EYE, (.012, .010, .020), "tag_yellow" if k % 3 else "tag_red", .003)
    for y in (.50, .72, .98):
        box(s, (9.52, y, 3.10), EYE, (.05, .07, .055), dk, .008)
    pad(s, (9.42, .80, 2.98), np.array([[1, 0, .35], [0, 1, 0], [-.35, 0, 1]]), (.012, .46, .13), "visor", .03, .005)
    box(s, (9.26, .30, 2.30), EYE, (.14, .07, .32), "device_green", .012)
    for k in range(3):
        disc(s, (9.12, .30, 2.18 + .09 * k), [-1, 0, 0], .020, ("tag_red", "device_cream", "knob_dark")[k], 12, .012)
    tube(s, [(9.16, .30, 2.62), (9.20, .32, 2.9), (9.24, .30, 3.12)], .014, "conduit", 6)
    # 助士側の棚と機器箱
    box(s, (9.38, -.86, 1.90), EYE, (.17, .42, .30), "cab_wall", .012)
    box(s, (9.36, -.86, 2.21), EYE, (.20, .44, .012), g, .004)
    box(s, (8.05, -1.12, 1.85), EYE, (.14, .19, .60), "device_green", .012)
    for y in (-.62, -.95):
        box(s, (9.50, y, 3.10), EYE, (.06, .11, .06), "device_green", .010)
    tube(s, [(8.35, 1.30, 2.9), (8.35, 1.31, 2.6), (8.33, 1.30, 2.3), (8.36, 1.31, 1.9)], .010, "conduit", 6)
    box(s, (8.52, 1.31, 2.42), EYE, (.045, .035, .12), "device_cream", .012)
    return s

