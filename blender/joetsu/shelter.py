"""トンネルの間のスノーシェルター: 赤さび色の丸い屋根と壁、両端はコンクリートの覆い [写]。"""
import numpy as np

import spec as S
from materials import TILE
from lib.civil import Model

C = S.SPACING / 2                                          # 複線の中心（下り線から右へ）


def section(half, eave, ridge, n=10):
    """左の壁の下から右の壁の下まで（右への距離, 高さ）。"""
    a = np.linspace(-1, 1, n + 1)
    return np.r_[[[C - half, -S.FORM - .5]], np.c_[C + half * a, eave + (ridge - eave) * np.sqrt(np.clip(1 - (a * .97) ** 2, 0, 1))], [[C + half, -S.FORM - .5]]]


def add(m, line, a, b, o, lod=0):
    q = S.SHELTER
    t = Model(TILE)
    n = max(2, round((b - a) / 5) + 1)
    l = np.linspace(a, b, n)
    X, Y, z, th = line.at(l)
    P, R = np.c_[X, Y, z], np.c_[np.sin(th), -np.cos(th), 0 * th]
    hood = np.minimum(l - a, b - l) < 8.1
    k = np.where(~hood)[0]
    out, inn = section(q["half"], q["eave"], q["ridge"], 6 if lod else 12), section(q["half"] - .14, q["eave"] - .1, q["ridge"] - .14, 6 if lod else 12)
    m1 = ["panel"] + ["roofred"] * (len(out) - 3) + ["panel"]
    t.sweep("roofred", out, P[k], R[k], mats=["rust"] + m1[1:-1] + ["rust"])
    t.sweep("rust", inn[::-1], P[k], R[k])
    if not lod:
        t.sweep("lamp", [(C + 4.9, 4.2), (C + 4.9, 4.28)], P[k], R[k])
        for i in k:                                        # 鉄骨のアーチ
            p = P[i] + R[i] * inn[:, :1] + np.array([0, 0, 1.]) * inn[:, 1:]
            t.beam("rust", p[:-1], p[1:], .16, .24, up=(np.cos(th[i]), np.sin(th[i]), 0), caps=False)
    for side in (0, 1):                                    # 端のコンクリートの覆い
        i = np.where(hood & ((l < (a + b) / 2) == (side == 0)))[0]
        i = np.r_[i, k[0]] if side == 0 else np.r_[k[-1], i]
        o1, i1 = section(q["half"] + .25, q["eave"] + .05, q["ridge"] + .45, 6 if lod else 12), section(q["half"] - .25, q["eave"] - .15, q["ridge"] - .2, 6 if lod else 12)
        t.sweep("concrete", o1, P[i], R[i]).sweep("concrete2", i1[::-1], P[i], R[i])
        e = i[-1] if side == 0 else i[0]                   # 内側の端面
        s = 1 if side == 0 else -1
        up = np.array([0, 0, 1.])
        A, B = P[e] + R[e] * o1[:, :1] + up * o1[:, 1:], P[e] + R[e] * i1[:, :1] + up * i1[:, 1:]
        f = np.stack([A[:-1], A[1:], B[1:], B[:-1]], 1)
        t.quads("concrete", f if s > 0 else f[:, ::-1])
    m.merge(t, -np.asarray(o, float))
