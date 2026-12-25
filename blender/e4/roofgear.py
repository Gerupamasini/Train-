"""屋根上の機器: 下枠交差形パンタグラフ PS201A、特高圧ケーブルの頭、車間のケーブル。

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
    # 台の下の横長の碍子 2 組（写真で薄桃色のだ円に見えるもの）
    for x in (-.25, .25):
        for y in (-.90, .90):
            lathe(s, (x - .19, y, Z_FLOOR + .15), (1, 0, 0), [(0, 0), (.055, .005), (.080, .05), (.105, .12), (.112, .19), (.105, .26), (.080, .33), (.055, .375), (0, .38)], "insulator", 16)
            box(s, (x, y, Z_FLOOR + .03), EYE, (.10, .05, .03), "panta_dark", .006)
    # 箱（避雷器と断路器のまわり）。+x が新潟方
    box(s, (.70, .78, Z_FLOOR + .15), EYE, (.11, .22, .15), "panta_dark", .015)
    insulator(s, (.72, .20, Z_FLOOR), .30, .070, 6)
    box(s, (.72, .20, Z_FLOOR + .33), EYE, (.05, .05, .03), "panta", .008)
    tube(s, [(.72, .20, Z_FLOOR + .35), (.62, .12, Z_FLOOR + .33), (.52, 0, zb + .02)], .012, "cable", 6)
    # 台枠から車端のケーブルの頭への導線
    tube(s, [(-.52, 0, zb + .02), (-.68, 0, zb + .06), (-.84, 0, zb + .11)], .014, "cable", 6)
    return s


def cable_head(sh, d_end, sign, length, pit):
    """屋根中央のケーブルの頭。d_end = 車体の端、sign = +1 東京方 / -1 新潟方"""
    s = Soup()
    X = lambda d: S.X_TIP - d
    ax = np.array([float(sign), 0, 0])                     # 車端から車体の中央へ（x の向き。東京方の端では +x）
    x0 = X(d_end)
    top = Z_CABLE - .03 if pit else float(sh.pos(sh.top([(d_end, 0.0)]))[0, 2]) + .06
    c = np.array([x0, 0, top])
    if pit:                                                # 落とし込みの中: 短い碍子と支え
        lathe(s, c + ax * .04, ax, [(0, 0), (.050, .005), (.070, .05), (.050, .09), (.085, .13), (.050, .17), (.080, .21), (.050, .25), (.070, .29), (.030, .33), (.014, .46), (0, .47)], "cable_head", 16)
        for x in (.10, .30):
            box(s, c + ax * x + [0, 0, -.5 * (top - Z_FLOOR)], EYE, (.018, .10, .5 * (top - Z_FLOOR) - .03), "panta_dark", .004)
    else:
        lathe(s, c + ax * .03, ax, [(0, 0), (.060, .004), (.075, .03), (.075, .10), (.062, .12), (.066, .16), (.060, .35 * length), (.040, .70 * length), (.012, .97 * length), (0, length)], "cable_head", 18)
        for x in np.arange(.14, length - .1, .42):
            box(s, c + ax * x + [0, 0, -.045], EYE, (.030, .095, .030), "alu", .006)
    return s


Z_CABLE = 4.47                                             # 車間のケーブルの付け根の高さ


def jumper(za, zb):
    """車間に U 字にたるんだケーブル。原点 = 連結面。za, zb = 新潟方・東京方の付け根の高さ"""
    s = Soup()
    n = 17
    u = np.linspace(-1, 1, n)
    x = -.235 * u
    z = np.where(u < 0, za, zb) - .33 * np.exp(-(u / .52) ** 2) + .02 * (1 - u ** 2)
    tube(s, np.c_[x, u * 0, z], .021, "cable", 9)
    return s


def heads(sh):
    """その車両のケーブルの頭すべて"""
    s = Soup()
    for f, e, sg in S.ENDS:
        if e.get("cable"):
            s.merge(cable_head(sh, f(S.B_END), sg, e["cable"], bool(e.get("panta"))))
    return s


def head_z(e):
    """車端 e のケーブルの付け根の高さ。なければ None"""
    if not e.get("cable"):
        return None
    return Z_CABLE - .03 if e.get("panta") else S.HEIGHT + .06
