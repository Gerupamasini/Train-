"""屋根上の機器: AU75 集中式冷房装置、押込形の通風器、PS35A シングルアームパンタグラフ、アンテナ、信号炎管、配管。

寸法と並びは写真（N40・N38 編成）から。車両の座標で作る。
"""
import math

import numpy as np

import spec as S
from lib.shapes import EYE, box, disc, lathe, tube
from lib.soup import Soup, round_corners, unit

ROOF = lambda y: S.Z_TOP - S.R_ROOF + math.sqrt(S.R_ROOF ** 2 - y * y)


def cooler(s, lite=False):
    """AU75: 半円筒形のおおい。中央に吸い込み口、両わきに吹き出し口の箱"""
    L, W, z0, z1 = 1.98, 1.13, 3.50, 4.075                    # 長さの半分、幅の半分、すその高さ、上端
    n = 9 if lite else 21
    y = np.linspace(-W, W, n)
    top = 3.72 + (z1 - 3.72) * np.sqrt(np.clip(1 - (y / (W * 1.02)) ** 2, 0, 1)) ** 1.15
    zc = top[0]
    prof = np.stack([y, top], 1)
    prof = np.vstack([[(-W, z0)], prof, [(W, z0)]])
    t = unit(np.gradient(prof[1:-1], axis=0))
    N = np.stack([0 * t[:, 0], -t[:, 1], t[:, 0]], 1)
    P = lambda x: np.stack([np.full(n, x), prof[1:-1, 0], prof[1:-1, 1]], 1)
    m = "cooler"
    cuts = [-L, -.92, .92, L]
    for a, b in zip(cuts[:-1], cuts[1:]):
        s.quads(P(a), P(b), N, None, m)
    for sg in (-1, 1):
        s.add([[(-L, sg * W, z0), (L, sg * W, z0), (L, sg * W, zc)], [(-L, sg * W, z0), (L, sg * W, zc), (-L, sg * W, zc)]], [0, sg, 0], None, m)
        s.polygon(np.array([(sg * L, a, b) for a, b in prof]), [sg, 0, 0], None, m)
        if not lite:
            for z in (3.80, 3.92, 4.02):                     # 妻のリブ
                w = W * math.sqrt(max(0, 1 - ((z - zc) / (z1 - zc)) ** 1.74)) - .05
                box(s, (sg * (L + .004), 0, z), EYE, (.005, w, .009), m, .003)
            q = [(sg * (L + .002), a, b - .004) for a, b in prof[1:-1]]
            tube(s, q, .012, m, 6)
        # 吹き出し口（片側 4 つずつの四角い出っ張り）
        for x in (-1.20, -.40, .40, 1.20) if not lite else (-.8, .8):
            box(s, (x, sg * (W + .015), 3.665), EYE, (.15 if not lite else .5, .070, .075), "cooler_vent", .012)
            if not lite:
                box(s, (x, sg * (W + .086), 3.655), EYE, (.115, .002, .045), "gap")
        box(s, (0, sg * (W - .01), 3.545), EYE, (L + .04, .055, .035), "cooler_base", .008)
    if lite:
        for sg in (-1, 1):
            q = [(x, sg * .40, 0) for x in (-.8, .8)]
            s.quads(np.array([(a, sg * .15, np.interp(.15, y, top) + .006) for a, _b, _c in q]), np.array([(a, sg * .70, np.interp(.70, y, top) + .006) for a, _b, _c in q]), np.repeat([[0, 0, 1.0]], 2, 0), None, "gap")
        return
    for x in cuts[1:-1] + [0]:                               # おおいの継ぎ目の押さえ
        tube(s, P(x) + N * .003, .008, m, 5)
    # 上面の吸い込み口: 細長い穴の列
    f = lambda a: np.interp(a, y, top)
    for sg in (-1, 1):
        for x0 in (-.86, .06):
            for k in range(13):
                a = sg * (.20 + .045 * k)
                da = .012
                z = f(a) + .003
                nn = unit([0, -(f(a + .02) - f(a - .02)) / .04, 1.0])
                box(s, (x0 + .40, a, z), np.array([[1, 0, 0], unit(np.cross(nn, [1.0, 0, 0])), nn]), (.36, da, .002), "gap")
        for x0 in (-.92, 0, .92):
            for a in (.35, .75):
                disc(s, (x0 + .02, sg * a, f(a) + .006), [0, 0, 1], .013, "bolt", 6, .005)
    for x in (-1.45, 1.45):                                  # 前後の点検ぶたと取手
        for a in (-.55, .55):
            nn = unit([0, -(f(a + .02) - f(a - .02)) / .04, 1.0])
            c = np.array([x, a, f(a)])
            u = unit(np.cross(nn, [1.0, 0, 0]))
            tube(s, [c - u * .07, c - u * .07 + nn * .035, c + u * .07 + nn * .035, c + u * .07], .008, m, 6)


def ventilator(s, d, y, lite=False):
    """押込形の通風器: 前後が開いた箱に、縦の仕切り板"""
    x = 10 - d
    z = ROOF(abs(y)) - .01
    L, W, h = .30, .275, .235                                 # 長さの半分、幅の半分、高さ
    m = "vent"
    o = round_corners([(-W, 0), (W, 0), (W, h), (-W, h)], [.0, .0, .07, .07], 2 if lite else 5)
    P = lambda q, xx: np.stack([np.full(len(q), xx), y + q[:, 0], z + .03 + q[:, 1]], 1)
    t = unit(np.roll(o, -1, 0) - np.roll(o, 1, 0))
    N = np.stack([0 * t[:, 0], t[:, 1], -t[:, 0]], 1)
    s.quads(P(o, x - L), P(o, x + L), N, None, m, True)
    if lite:
        for sg in (-1, 1):
            s.polygon(P(o, x + sg * L), [sg, 0, 0], None, "gap")
        return
    i = o * [.955, .93] + [0, .008]
    for sg in (-1, 1):
        a, b = P(o, x + sg * L), P(i, x + sg * L)
        s.quads(a, b, np.repeat([[sg, 0, 0]], len(o), 0), None, m, True)
        s.quads(P(i, x + sg * L), P(i, x + sg * .05), -N, None, "vent_in", True)
        s.polygon(P(i, x + sg * .05), [sg, 0, 0], None, "gap")
        for k in range(4):
            yy = y + (k - 1.5) * .105
            box(s, (x + sg * (L - .11), yy, z + .03 + h / 2), EYE, (.105, .004, h / 2 - .014), m)
    box(s, (x, y, z + .016), EYE, (L - .03, W - .02, .022), "cooler_base", .004)


def front_gear(s, car):
    """先頭部の屋根: 台に載った円筒形のアンテナ、信号炎管、配線"""
    x, y = 10 - 1.28, .0
    z = S.Z_TOP
    m = "roof_metal"
    for dx in (-.16, .16):
        for dy in (-.36, .36):
            box(s, (x + dx, y + dy, z + .035), EYE, (.022, .018, .070), m, .003)
    box(s, (x, y, z + .110), EYE, (.24, .42, .014), m, .004)
    box(s, (x + .235, y, z + .092), EYE, (.006, .42, .030), m, .002)
    box(s, (x - .235, y, z + .092), EYE, (.006, .42, .030), m, .002)
    lathe(s, (x, y, z + .124), [0, 0, 1], [(.120, 0), (.120, .016), (.088, .020), (.084, .05), (.072, .270), (.064, .284), (0, .288)], "antenna", 28)
    for k in range(8):
        a = math.radians(45 * k)
        disc(s, (x + .104 * math.cos(a), y + .104 * math.sin(a), z + .140), [0, 0, 1], .010, "bolt", 6, .010)
    tube(s, [(x - .10, .10, z + .12), (x - .30, .12, z + .05), (x - .55, .10, z + .018), (x - 1.0, .14, z + .012)], .012, "hose", 6)
    # 信号炎管（+Y 側。写真では向かって右）
    q = np.array([10 - 1.05, .72, ROOF(.72) - .02])
    lathe(s, q, [0, 0, 1], [(.075, 0), (.070, .02), (.043, .03), (.040, .165), (.078, .170), (.078, .232), (.055, .236), (.055, .262), (.036, .265), (.034, .30), (.014, .305), (0, .308)], "roof_metal", 20)
    for k in range(6):
        a = math.radians(60 * k)
        box(s, q + [.066 * math.cos(a), .066 * math.sin(a), .245], EYE, (.006, .006, .012), "gap")
    # 吊り上げ用の金具
    for d in (1.55, 1.95, 2.35):
        yy = 1.10
        c = np.array([10 - d, yy, ROOF(yy)])
        tube(s, [c + [-.035, 0, -.01], c + [-.03, 0, .045], c + [0, 0, .062], c + [.03, 0, .045], c + [.035, 0, -.01]], .011, "roof_metal", 6)
    if car == "Mc":                                          # 助士側の小さな台
        box(s, (10 - 1.75, -.62, ROOF(.62) + .035), EYE, (.10, .13, .035), "vent", .008)


def pantograph(raise_to=5.05):
    """PS35A 形シングルアームパンタグラフ。台枠の中心が原点、Z は車両と同じ。ひざは +X（前）側"""
    s = Soup()
    m, dk = "panta", "panta_dark"
    zb = S.Z_TOP + .235
    for x in (-.52, .52):                                    # がいし（緑）
        for y in (-.52, .52):
            z0 = ROOF(y) - .02
            prof = [(.055, 0), (.055, .03), (.036, .035)]
            for k in range(4):
                a = .045 + .042 * k
                prof += [(.036, a), (.074, a + .010), (.070, a + .020), (.036, a + .032)]
            prof += [(.034, zb - z0 - .03), (.045, zb - z0 - .028), (.045, zb - z0 - .005), (0, zb - z0 - .005)]
            lathe(s, (x, y, z0), [0, 0, 1], prof, "insulator", 18)
    for y in (-.52, .52):                                    # 台枠
        box(s, (0, y, zb + .022), EYE, (.62, .028, .024), dk, .004)
    for x in (-.52, .52, .10):
        box(s, (x, 0, zb + .022), EYE, (.030, .52, .024), dk, .004)
    piv = np.array([-.36, 0, zb + .13])
    box(s, (-.36, 0, zb + .075), EYE, (.085, .13, .055), dk, .010)
    tube(s, [piv - [0, .24, 0], piv + [0, .24, 0]], .042, dk, 14)
    zh = raise_to
    knee_h = (zh - .16 - piv[2]) * .50
    l1 = 1.42
    knee = piv + np.array([math.sqrt(max(l1 ** 2 - knee_h ** 2, .05)), 0, knee_h])
    l2 = 1.62
    dz = zh - .13 - knee[2]
    head = knee + np.array([-math.sqrt(max(l2 ** 2 - dz ** 2, .05)), 0, dz])
    tube(s, [piv, knee], [.048, .036], m, 14)                # 下枠
    tube(s, [piv + [.13, .11, -.075], knee + [-.055, .055, -.075]], .013, dk, 8)      # つり合い棒
    tube(s, [knee - [0, .11, 0], knee + [0, .11, 0]], .030, dk, 12)
    for sg in (-1, 1):                                       # 上枠（先で開く 2 本）
        tube(s, [knee + [0, sg * .06, 0], knee * .45 + head * .55 + [0, sg * .15, 0], head + [0, sg * .33, -.02]], [.022, .018, .015], m, 10)
    tube(s, [knee * .55 + head * .45 - [0, .135, 0], knee * .55 + head * .45 + [0, .135, 0]], .011, m, 8)
    tube(s, [knee + [-.02, 0, .045], head + [.06, 0, -.05]], .008, dk, 6)
    tube(s, [head - [0, .40, .02], head + [0, .40, -.02]], .014, m, 10)
    for x in (-.17, .17):                                    # すり板 2 本と、両端のホーン
        y = np.linspace(-.57, .57, 9)
        for a, b in zip(y[:-1], y[1:]):
            box(s, (head[0] + x, .5 * (a + b), zh - .018), EYE, (.026, (b - a) / 2 + .001, .018), "slider", 0)
        box(s, (head[0] + x, 0, zh - .046), EYE, (.022, .60, .010), m, .003)
        for sg in (-1, 1):
            q = [(head[0] + x, sg * .57, zh - .03), (head[0] + x, sg * .70, zh - .045), (head[0] + x * .9, sg * .82, zh - .11), (head[0] + x * .8, sg * .90, zh - .22)]
            tube(s, q, .013, m, 8)
    for sg in (-1, 1):
        tube(s, [(head[0] - .17, sg * .34, zh - .06), (head[0], sg * .34, zh - .085), (head[0] + .17, sg * .34, zh - .06)], .010, dk, 8)
        lathe(s, (head[0], sg * .34, zh - .15), [0, 0, 1], [(.026, 0), (.026, .075)], dk, 10)
    # 上げばね、降下シリンダー、かぎ
    lathe(s, piv + [.16, -.20, -.02], [1, 0, 0], [(0, 0), (.050, 0), (.050, .42), (.018, .43), (.018, .56)], dk, 16)
    lathe(s, piv + [.12, .20, -.03], [1, 0, 0], [(0, 0), (.036, 0), (.036, .50), (0, .50)], "spring", 14)
    box(s, (.40, 0, zb + .10), EYE, (.035, .05, .06), dk, .006)
    return s


def panta_gear(s, d):
    """パンタグラフまわり: 避雷器、断路器、がいしと母線"""
    x = 10 - d
    z = S.Z_TOP
    # ヒューズ箱と避雷器の円筒（パンタグラフの前）
    lathe(s, (x + 1.10, .42, z - .02), [0, 0, 1], [(.205, 0), (.205, .215), (.190, .235), (0, .240)], "cooler", 28)
    box(s, (x + 1.12, -.48, z + .10), EYE, (.24, .17, .115), "roof_box", .014)
    box(s, (x + 1.12, -.48, z + .222), EYE, (.255, .185, .010), "roof_box", .004)
    zc = z + .30
    for dx, y in ((-.88, .40), (-.88, -.10), (-1.12, .40), (-1.12, -.40)):
        z0 = ROOF(y) - .02
        prof = [(.05, 0), (.05, .025), (.032, .03)]
        for k in range(4):
            a = .04 + .042 * k
            prof += [(.032, a), (.070, a + .010), (.066, a + .020), (.032, a + .032)]
        prof += [(.030, zc - z0 - .02), (.022, zc - z0 + .01), (0, zc - z0 + .015)]
        lathe(s, (x + dx, y, z0), [0, 0, 1], prof, "insulator", 18)
    tube(s, [(x - .52, .40, z + .25), (x - .70, .40, zc + .02), (x - .88, .40, zc), (x - 1.12, .40, zc)], .011, "copper", 8)
    tube(s, [(x - .52, -.30, z + .25), (x - .72, -.20, zc + .01), (x - .88, -.10, zc), (x - 1.0, -.26, zc - .02), (x - 1.12, -.40, zc)], .011, "copper", 8)
    tube(s, [(x - 1.12, .40, zc), (x - 1.22, .30, zc - .12), (x - 1.22, .10, z + .04), (x - 1.40, .08, z + .015)], .016, "hose", 8)
    tube(s, [(x - 1.12, -.40, zc), (x - 1.24, -.40, zc - .10), (x - 1.28, -.38, z + .02)], .014, "hose", 8)
    # 屋根の歩み板（パンタグラフの両わき）
    for sg in (-1, 1):
        for y in (.80, .93):
            zz = ROOF(y) + .045
            box(s, (x + .2, sg * y, zz), EYE, (1.10, .055, .012), "roof_box", .003)
        for dx in (-.8, .2, 1.2):
            box(s, (x + dx, sg * .865, ROOF(.865) + .012), EYE, (.02, .11, .028), "roof_box")


PANTA_D = 16.95
VENTS = {   # 車両: [(d, y)]。千鳥に並ぶ
    "Mc": [(3.05, .46), (4.55, -.46), (6.20, .46), (13.35, -.46), (14.75, .46)],
    "M": [(3.30, .46), (4.85, -.46), (6.40, .46), (13.60, -.46), (15.15, .46), (16.70, -.46)],
    "T": [(3.05, .46), (4.55, -.46), (6.20, .46), (13.60, -.46), (15.15, .46), (16.70, -.46)],
}


def build(car, lite=False):
    s = Soup()
    cooler(s, lite)
    for d, y in VENTS[car]:
        ventilator(s, d, y, lite)
    if car != "M":
        front_gear(s, car)
    if car == "Mc":
        panta_gear(s, PANTA_D)
    if not lite:                                             # 屋根布の継ぎ目の押さえ
        for d in (7.62, 12.38):
            y = np.linspace(-1.22, 1.22, 13)
            tube(s, [(10 - d, a, ROOF(a) + .001) for a in y], .008, "roof", 5)
        if car == "T":
            c = np.array([10 - 18.9, .55, ROOF(.55)])        # 便所の通風器
            lathe(s, c - [0, 0, .02], [0, 0, 1], [(.05, 0), (.05, .12), (.12, .13), (.12, .17), (.06, .20), (0, .205)], "vent", 18)
    return s
