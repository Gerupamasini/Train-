"""屋根上の機器: 下枠交差形パンタグラフ PS201A、特高圧ケーブルを受ける碍子、車間のケーブル。

ひじ・交差点・枠の位置は、E458-12 と E455-12 の真横写真から読んだ（上げた状態）。奥行き方向の寸法、
碍子と機器の細部は推定。
"""
import math

import numpy as np

import spec as S
from details import UP, box, lathe, tube
from mesh import Soup, unit

EYE = np.eye(3)
Z_FLOOR = S.E_PIT[2]
Z_BOW = 5.00                                               # すり板の上面。標準のトロリ線の高さ
ELBOW = (.42, 4.76)                                        # ひじの位置（中心からの x, z）[写真]
CROSS_Z = 4.41                                             # 下枠が交差する高さ [写真]
Y_POST, Z_POST = .20, 4.400                                # 車端の碍子: 中心からの横のずれ、導線の付く高さ [写真]


def insulator(s, p, h, r=.085, n=5):
    """ひだのある白い碍子（縦置き）"""
    prof = [(r * .55, 0.0)]
    for i in range(n):
        z = h * (i + .5) / n
        prof += [(r * .55, z - h * .30 / n), (r, z - h * .10 / n), (r, z + h * .06 / n), (r * .55, z + h * .30 / n)]
    prof += [(r * .55, h), (0, h)]
    lathe(s, p, UP, prof, "insulator", 14)


def pantograph():
    """原点 = パンタグラフの中心・レール上面。左右対称の部品はそのまま両側を作る"""
    s = Soup()
    zb = Z_FLOOR + .19                                     # 台枠の高さ
    ex, ez = ELBOW
    slope = (ez - CROSS_Z) / ex                            # 下枠の傾き: 中央の交差点からひじまで
    px = -(CROSS_Z - (zb + .05)) / slope                   # 下枠の軸の位置（ひじの反対側）
    # 碍子と台枠
    for x in (-.52, .52):
        for y in (-.62, .62):
            insulator(s, (x, y, Z_FLOOR), .17)
        box(s, (x, 0, zb), EYE, (.030, .74, .028), "panta", .008)
    for y in (-.62, .62):
        box(s, (0, y, zb), EYE, (.66, .030, .026), "panta", .008)
    for sg in (-1, 1):
        x0 = sg * px
        tube(s, [(x0, -.62, zb + .05), (x0, .62, zb + .05)], .034, "panta_dark", 12)              # 主軸
        for y in (-.62, .62):
            box(s, (x0, y, zb + .045), EYE, (.050, .035, .045), "panta_dark", .008)
        # 下枠（主軸から反対側のひじへ。左右の枠は少しずらして交差させる）
        yo = .46 + .035 * sg
        E = [np.array([sg * ex, y, ez]) for y in (-yo, yo)]
        for e, y in zip(E, (-yo, yo)):
            tube(s, [(x0, y, zb + .05), e], .021, "panta", 10)
        tube(s, [E[0] + [0, -.05, 0], E[1] + [0, .05, 0]], .017, "panta", 10)
        # 上枠: ひじから集電舟の支えへ、すぼまる
        T = [np.array([sg * .055, y, Z_BOW - .085]) for y in (-.30, .30)]
        for e, t in zip(E, T):
            tube(s, [e, t], .015, "panta", 8)
        tube(s, [E[0], .5 * (T[0] + T[1]) + [0, -.06, -.02]], .008, "panta", 6)                   # 斜めの筋かい
        tube(s, [E[1], .5 * (T[0] + T[1]) + [0, .06, -.02]], .008, "panta", 6)
        tube(s, [T[0], T[1]], .013, "panta_dark", 8)
        # ばね
        tube(s, [(x0 * .9, .10 * sg, zb + .03), (sg * -.02, .10 * sg, zb + .03)], .032, "panta_dark", 12)
    # 集電舟: 2 本のすり板と、両端の下がったホーン
    for x in (-.115, .115):
        y = np.linspace(-.52, .52, 9)
        for a, b in zip(y[:-1], y[1:]):
            box(s, (x, .5 * (a + b), Z_BOW - .012), EYE, (.022, .5 * (b - a), .012), "panta_dark", .003)
        box(s, (x, 0, Z_BOW - .034), EYE, (.020, .56, .012), "panta", .004)
        for g in (-1, 1):
            h = np.array([(x, g * .54, Z_BOW - .014), (x, g * .66, Z_BOW - .024), (x, g * .77, Z_BOW - .060), (x, g * .85, Z_BOW - .120), (x, g * .90, Z_BOW - .200)])
            tube(s, h, .012, "panta", 8)
    for y in (-.40, 0, .40):
        box(s, (0, y, Z_BOW - .050), EYE, (.125, .016, .010), "panta", .003)
    for y in (-.30, .30):
        box(s, (0, y, Z_BOW - .070), EYE, (.060, .018, .022), "panta_dark", .004)
    # 台枠の下の白い覆い 2 枚（横から見るとレンズ形）[写真]
    a = np.linspace(-1, 1, 13)
    for x in (-.29, .29):
        up, lo = [np.stack([x + .27 * a, a * 0, Z_FLOOR + .115 + k * (1 - a * a)], 1) for k in (.060, -.055)]
        for P, g in ((up, 1), (lo, -1)):
            n = unit(np.stack([.25 * a, a * 0, a * 0 + g], 1))
            s.quads(P - [0, .45, 0], P + [0, .45, 0], n, None, "cover_cream")
        for g in (-1, 1):
            s.quads(up + [0, .45 * g, 0], lo + [0, .45 * g, 0], [0, g, 0], None, "cover_cream")
    # 箱（避雷器と断路器のまわり）。+x が新潟方
    box(s, (.70, .78, Z_FLOOR + .15), EYE, (.11, .22, .15), "panta_dark", .015)
    insulator(s, (.72, .20, Z_FLOOR), .30, .070, 6)
    box(s, (.72, .20, Z_FLOOR + .33), EYE, (.05, .05, .03), "panta", .008)
    tube(s, [(.72, .20, Z_FLOOR + .35), (.62, .12, Z_FLOOR + .33), (.52, 0, zb + .02)], .012, "cable", 6)
    # 台枠から車端の碍子への導線
    bx = S.E_PANTA - S.E_WELL[3]
    tube(s, [(-.52, 0, zb + .02), (bx + .14, -.08, zb + .10), (bx + .03, -Y_POST, Z_POST - .02)], .014, "cable", 6)
    # 車端寄りの背の高い碍子と、上の腕 [写真]
    insulator(s, (-.80, -.86, Z_FLOOR), .42, .100, 8)
    lathe(s, (-.80, -.86, Z_FLOOR + .42), UP, [(0, 0), (.060, 0), (.060, .045), (0, .045)], "panta_dark", 12)
    box(s, (-.80, -.98, Z_FLOOR + .480), np.array([[0, -.985, .174], [1, 0, 0], [0, .174, .985]]), (.20, .035, .010), "alu", .004)
    return s


def heads(sh):
    """その車両の車端の碍子すべて。向かい合う車両の碍子と左右にずれて立つ [写真]"""
    s = Soup()
    for f, e, sg in S.ENDS:
        if e.get("cable"):
            p = np.array([S.X_TIP - f(S.E_WELL[3]), -sg * Y_POST, Z_FLOOR])
            h = Z_POST - .05 - Z_FLOOR
            lathe(s, p, UP, [(0, 0), (.120, 0), (.120, .030), (.085, .040), (0, .040)], "panta_dark", 16)
            insulator(s, p + [0, 0, .03], h - .03, .115, 6)
            lathe(s, p + [0, 0, h], UP, [(0, 0), (.055, 0), (.055, .030), (.030, .050), (.030, .070), (0, .070)], "panta_dark", 12)
    return s


def jumper():
    """向かい合う 2 本の碍子の頭をつなぐケーブル。車間で U 字にたるむ [写真]。原点 = 連結面"""
    s = Soup()
    bx = 3.75 - S.E_WELL[3]
    u = np.concatenate([[-1.0], np.linspace(-.55, .55, 17), [1.0]])
    z = Z_POST + .015 * (np.abs(u) < .99) - .235 * np.exp(-(u / .235) ** 2)
    tube(s, np.c_[bx * u, -Y_POST * u, z], .021, "cable", 9)
    return s
