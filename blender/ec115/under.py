"""床下機器。写真（N34・N38 編成とモハ114-1067、クハ115-1052）で見える箱の並びを、車両ごと・側ごとの表にして組む。

写真に写らない側と奥の機器は、同じ形式の一般的な並びで補った推定。
"""
import math

import numpy as np

from lib.shapes import EYE, box, disc, lathe, tube
from lib.soup import Soup

TOP = .955                                                  # 機器の箱の上端（吊りの金具はこの上）
B = "under_box"


class Side:
    """片側の機器。y は外向きが正（左側）。右側は鏡像にする"""

    def __init__(self, lite):
        self.s, self.lite = Soup(), lite

    def case(self, d0, d1, z0, z1=TOP - .05, y0=.55, y1=1.27, doors=(1,), chamfer=0.0, tag=True, hang=True, mat=B, vents=()):
        """吊り箱: ふた（doors = 幅の比）、ちょうつがい、取っ手、黄色い札"""
        s, x0, x1 = self.s, 10 - d1, 10 - d0
        c, h = np.array([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]), np.array([(x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2])
        box(s, c, EYE, h, mat, 0 if self.lite else .010)
        if self.lite:
            return
        if chamfer:
            box(s, (c[0], y0 - .02, z0 + .10), EYE, (h[0], .03, .10), mat, .01)
        w = np.cumsum([0, *doors]) / sum(doors) * (x1 - x0)
        for i, (a, b) in enumerate(zip(w[:-1], w[1:])):
            xa, xb = x1 - a - .018, x1 - b + .018              # ふた 1 枚: 薄い板を張り出す
            zc, hz = (z0 + z1) / 2, (z1 - z0) / 2 - .020
            box(s, ((xa + xb) / 2, y1 + .008, zc), EYE, ((xa - xb) / 2, .010, hz), mat, .004)
            if i in vents:                                   # 風の入るよろい戸
                n = int(2 * hz / .045) - 1
                for k in range(n):
                    z = zc - hz + .05 + k * .045
                    box(s, ((xa + xb) / 2, y1 + .024, z), np.array([[1, 0, 0], [0, .8, -.6], [0, .6, .8]]), ((xa - xb) / 2 - .04, .013, .003), mat)
                continue
            for x in (xa - .06, xb + .06):                   # 上のちょうつがい
                box(s, (x, y1 + .016, z1 - .012), EYE, (.016, .012, .030), mat, .003)
            for x in ((xb + .035,) if xa - xb < .5 else (xa - .035, xb + .035)):
                tube(s, [(x, y1 + .018, zc - .07), (x, y1 + .038, zc - .06), (x, y1 + .038, zc + .06), (x, y1 + .018, zc + .07)], .006, "steel_dark", 5)
            if tag and xa - xb > .22:
                box(s, ((xa + xb) / 2, y1 + .019, z1 - .15), EYE, (.038, .0015, .055), "tag_yellow")
        for x in (x0 + .035, x1 - .035, (x0 + x1) / 2):       # すその留めボルト
            disc(s, (x, y1 + .006, z0 + .022), [0, 1, 0], .010, "bolt", 6, .016)
        if hang:
            for x in np.linspace(x0 + .10, x1 - .10, max(2, int((x1 - x0) / .55) + 1)):
                box(s, (x, y1 - .10, (z1 + 1.02) / 2), EYE, (.022, .045, (1.02 - z1) / 2 + .01), "under", .003)
                tube(s, [(x, y1 - .04, z1 - .01), (x, y1 - .04, 1.03)], .010, "steel_dark", 6)

    def tank(self, d0, d1, z, r, y=.98, mat="under"):
        """空気だめ: 両端が丸い円筒、締め帯"""
        x0, x1 = 10 - d1, 10 - d0
        e = r * .45
        prof = [(0, 0)] + [(r * math.sin(a), e * (1 - math.cos(a))) for a in np.radians([25, 50, 75, 90])]
        prof += [(q, x1 - x0 - t) for q, t in prof[::-1]]
        lathe(self.s, (x0, y, z), [1, 0, 0], prof, mat, 12 if self.lite else 24)
        if self.lite:
            return
        for x in (x0 + e + .10, x1 - e - .10):
            lathe(self.s, (x - .02, y, z), [1, 0, 0], [(r + .006, 0), (r + .006, .04)], "steel_dark", 24)
            for dy in (-1, 1):
                tube(self.s, [(x, y + dy * (r + .004), z), (x, y + dy * (r + .004), 1.02)], .010, "steel_dark", 6)
        tube(self.s, [(x0 + .02, y, z), (x0 - .10, y, z), (x0 - .14, y - .05, z + .10), (x0 - .14, y - .05, 1.0)], .013, "conduit", 6)
        lathe(self.s, ((x0 + x1) / 2, y, z - r - .05), [0, 0, 1], [(0, 0), (.018, 0), (.018, .06)], "brass", 8)

    def resistor(self, d0, d1, n):
        """主抵抗器: 縦のすきまの並んだ箱を n 個"""
        s = self.s
        w = (d1 - d0) / n
        for i in range(n):
            x = 10 - d0 - (i + .5) * w
            box(s, (x, .92, .64), EYE, (w / 2 - .035, .30, .255), "gap")
            for z in (.385, .895):
                box(s, (x, .92, z), EYE, (w / 2 - .02, .34, .018), B, .003)
            for e in (-1, 1):
                box(s, (x + e * (w / 2 - .035), .92, .64), EYE, (.014, .34, .255), B, .003)
            if self.lite:
                continue
            m = int((w - .10) / .042)
            for k in range(m):
                box(s, (x - (m - 1) * .021 + k * .042, 1.235, .64), EYE, (.0055, .014, .24), "resistor")
            for z in (.55, .73):
                box(s, (x, 1.250, z), EYE, (w / 2 - .04, .004, .010), B)
            for e in (-1, 1):                                # 吊りがいし
                lathe(s, (x + e * (w / 2 - .10), 1.16, .905), [0, 0, 1], [(.028, 0), (.040, .02), (.028, .035), (.040, .055), (.028, .07), (.018, .13)], "insulator_br", 10)

    def fan(self, d, z=.62, r=.27, y0=.70, y1=1.22):
        """電動送風機: 渦巻きの胴と丸い吸い込み口"""
        x = 10 - d
        seg = 14 if self.lite else 32
        lathe(self.s, (x, y0, z), [0, 1, 0], [(0, 0), (r, 0), (r + .02, .02), (r + .02, y1 - y0 - .02), (r, y1 - y0), (r * .62, y1 - y0), (r * .55, y1 - y0 - .10), (0, y1 - y0 - .10)], B, seg)
        if self.lite:
            return
        lathe(self.s, (x, y1 - .10, z), [0, 1, 0], [(r * .28, 0), (r * .28, .07), (r * .18, .09), (0, .09)], "steel_dark", 20)
        for k in range(3):
            a = math.radians(120 * k + 90)
            tube(self.s, [(x + r * .25 * math.cos(a), y1 - .03, z + r * .25 * math.sin(a)), (x + r * .62 * math.cos(a), y1 - .01, z + r * .62 * math.sin(a))], .010, "steel_dark", 6)
        for rr in (.40, .52):
            t = np.linspace(0, 2 * math.pi, 25)
            tube(self.s, np.stack([x + r * rr * np.cos(t), np.full(25, y1 + .004), z + r * rr * np.sin(t)], 1), .005, "steel_dark", 5, False)
        box(self.s, (x, (y0 + y1) / 2, z + r + .06), EYE, (.13, .15, .06), B, .01)

    def ladder(self, d0, d1, z=.985, y=1.30):
        """車体のすぐ下を通る電線の棚（2 本の管とつなぎ金具）"""
        if self.lite:
            box(self.s, (10 - (d0 + d1) / 2, y, z), EYE, ((d1 - d0) / 2, .02, .02), "conduit")
            return
        for dz in (0, -.045):
            tube(self.s, [(10 - d1, y, z + dz), (10 - d0, y, z + dz)], .012, "conduit", 6)
        for d in np.arange(d0 + .2, d1, .46):
            box(self.s, (10 - d, y, z - .022), EYE, (.012, .016, .034), "under", .003)
            box(self.s, (10 - d, y - .05, z + .03), EYE, (.030, .040, .018), "under", .004)

    def hoses(self, d0, d1, n=4):
        """機器の間の蛇腹のホースと空気管"""
        if self.lite:
            return
        for i in range(n):
            x = 10 - d0 - (d1 - d0) * (i + .5) / n
            z = .38 + .07 * (i % 3)
            tube(self.s, [(x, 1.10, 1.0), (x + .02, 1.16, .80), (x - .02, 1.15, .60), (x - .06, 1.10, z), (x - .16, 1.06, z - .03), (x - .28, 1.02, z)], .020 if i % 2 else .028, "hose" if i % 2 else "conduit", 7)

    def cocks(self, ds):
        """側ばりの下のコックと札"""
        if self.lite:
            return
        for d in ds:
            x = 10 - d
            tube(self.s, [(x, 1.18, 1.02), (x, 1.24, .97), (x, 1.24, .90)], .012, "conduit", 6)
            lathe(self.s, (x - .03, 1.24, .905), [1, 0, 0], [(0, 0), (.022, 0), (.022, .06), (0, .06)], "brass", 8)
            box(self.s, (x + .05, 1.255, .905), EYE, (.045, .005, .010), "tag_red", .002)


def _mc(L, R):
    L.ladder(4.9, 13.4)
    L.case(4.86, 6.16, .43, doors=(1, 1.1), chamfer=1)
    L.case(6.34, 6.86, .56, .93)
    L.case(6.88, 7.22, .50, .92, y1=1.20, tag=False)
    L.case(7.42, 10.36, .315, doors=(1.15, 1.15, .55, .45), y1=1.31)
    L.case(10.46, 10.74, .60, .94, tag=False)
    L.case(10.86, 11.96, .33, .92, y1=1.18, tag=False)
    L.case(12.10, 13.42, .33, .95, y1=1.28, doors=(.8, 1))
    L.cocks((4.7, 13.6, 14.3))
    L.hoses(13.5, 14.6, 3)
    R.ladder(4.9, 14.8)
    R.case(4.86, 5.70, .43, tag=False)
    R.resistor(5.85, 11.6, 6)
    R.case(11.75, 12.75, .36, doors=(1, 1))
    R.tank(12.95, 14.6, .63, .20)
    R.cocks((4.6, 12.85, 14.8))


def _m(L, R):
    L.ladder(4.9, 14.9)
    L.case(4.90, 6.20, .36, doors=(1, 1), vents=(1,))        # MG
    L.tank(6.40, 8.00, .62, .21)
    L.case(6.26, 6.34, .62, .94, tag=False, hang=False)
    L.case(8.20, 10.05, .315, y1=1.30, tag=False)
    L.case(10.20, 11.35, .42, doors=(1, 1))
    L.case(11.50, 12.10, .55, .93)
    L.case(12.30, 14.40, .36, doors=(1, 1, 1), vents=(2,))
    L.cocks((4.7, 8.1, 14.7))
    L.hoses(14.4, 15.0, 2)
    R.ladder(4.9, 14.9)
    R.case(4.95, 5.60, .45, tag=False)
    R.case(5.75, 6.75, .36, doors=(1,), tag=False)
    R.case(6.95, 7.90, .42, doors=(1, .8))
    R.case(8.20, 9.25, .34, y1=1.29, doors=(1, 1))
    R.case(9.45, 10.05, .50, .92)
    R.fan(10.85)                                             # 送風機
    R.case(11.28, 11.86, .36, .93, vents=(0,), tag=False)
    R.hoses(12.0, 13.1, 5)
    R.case(13.20, 14.05, .33, .95, y1=1.30, tag=False)
    R.case(14.07, 14.80, .33, .95, y1=1.27, doors=(1,), tag=False)
    R.cocks((4.75, 8.05, 13.1))


def _t(L, R):
    for q, o in ((L, 0), (R, 1)):
        q.ladder(5.0, 14.6)
        q.case(5.05, 6.25, .36, y1=1.25, doors=(1.3, 1), tag=False)
        q.tank(8.10 + .4 * o, 9.80 + .4 * o, .66, .19)
        q.case(11.4 - .6 * o, 12.5 - .6 * o, .58, .93, tag=False)
        q.cocks((7.6, 10.4, 14.8))
    L.tank(12.9, 14.4, .66, .17)
    R.case(12.6, 14.4, .52, .93, doors=(1, 1, 1))
    R.case(6.6, 7.5, .62, .93, tag=False)


def build(car, lite=False):
    L, R = Side(lite), Side(lite)
    {"Mc": _mc, "M": _m, "T": _t}[car](L, R)
    out = Soup().merge(L.s).merge(R.s.mirrored())
    if not lite:                                             # 中央を通る管
        for y, r in ((-.18, .025), (.12, .018), (.24, .016), (-.32, .016)):
            tube(out, [(-6.6 + 1.8, y, .90), (4.9, y, .90)], r, "conduit", 6)
        if car == "T":                                       # 便所の汚物処理装置
            box(out, (-9.0, .62, .70), EYE, (.40, .42, .24), "tank_gray", .03)
            tube(out, [(-8.62, .9, .62), (-8.45, .95, .62), (-8.45, .95, 1.0)], .03, "conduit", 8)
    return out
