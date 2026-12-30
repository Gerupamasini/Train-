"""車体の曲面。(p, z) の展開面と、車両の座標を行き来する。

水平に切った断面（前面の中心 → 隅の丸み → 側面）を下から上へ重ねたもので、屋根の前端の丸みも同じ式で続く。
p は前面の中心からの長さ、v は裾からの断面に沿った長さ。z から v は一意に決まる。
"""
import numpy as np
from scipy.interpolate import PchipInterpolator

import spec as S
from lib.soup import offset_loop, unit


def section():
    """(y, z) の点列: 裾 → 側板 → 肩 → 屋根の中心"""
    q = S.Z_TUCK - np.linspace(S.Z_TUCK - S.Z_BOT, 0, 25)
    y = S.HALF - (S.HALF - S.HALF_LOW) * ((S.Z_TUCK - q) / (S.Z_TUCK - S.Z_BOT)) ** 2
    pts = [np.stack([y, q], 1)]
    c = S.Z_TOP - S.R_ROOF
    zc = c + np.sqrt((S.R_ROOF - S.R_SHOULDER) ** 2 - (S.HALF - S.R_SHOULDER) ** 2)
    e = np.arctan2(S.HALF - S.R_SHOULDER, zc - c)            # 肩と屋根の丸みが接する角度（鉛直から）
    pts.append(np.stack([np.full(30, S.HALF), np.linspace(S.Z_TUCK, zc, 30)], 1))
    a = np.linspace(0, np.pi / 2 - e, 40)
    pts.append(np.stack([S.HALF - S.R_SHOULDER + S.R_SHOULDER * np.cos(a), zc + S.R_SHOULDER * np.sin(a)], 1))
    b = np.linspace(e, 0, 120)
    pts.append(np.stack([S.R_ROOF * np.sin(b), c + S.R_ROOF * np.cos(b)], 1))
    p = np.concatenate(pts)
    keep = np.r_[True, np.linalg.norm(np.diff(p, axis=0), axis=1) > 1e-7]
    return p[keep]


SEC = section()
V = np.r_[0, np.cumsum(np.linalg.norm(np.diff(SEC, axis=0), axis=1))]
VMAX = V[-1]
_set = PchipInterpolator(*np.array(S.SETBACK).T)


def v_of(z):
    return np.interp(z, SEC[:, 1], V)


def z_of(v):
    return np.interp(v, V, SEC[:, 1])


def half(z):
    """高さ z での車体の半幅"""
    return np.interp(z, SEC[:, 1], SEC[:, 0])


class Shell:
    def __init__(self, head):
        self.head = head

    def base(self, p, v):
        p, v = np.broadcast_arrays(np.asarray(p, float), np.asarray(v, float))
        z, w = np.interp(v, V, SEC[:, 1]), np.interp(v, V, SEC[:, 0])
        if not self.head:
            return np.stack([10 - (p - S.P0), w, z], -1)
        sg, u = np.where(p < 0, -1.0, 1.0), np.abs(p)
        t = np.clip((z - 3.19) / (S.Z_TOP - 3.19), 0, 1)
        k = t * t * (3 - 2 * t)
        b = np.minimum(S.CORNER_Y + (.85 * w - S.CORNER_Y) * k, .95 * w)
        a = S.CORNER_X + .55 * k
        yf = w - b
        front = S.FACE + _set(z)
        bow = lambda y: S.BOW * (y / S.U1) ** 2
        th = np.clip((u - S.U1) / (S.U2 - S.U1), 0, 1) * np.pi / 2
        y1 = yf * np.minimum(u, S.U1) / S.U1
        d = front + bow(y1) + a * (1 - np.cos(th))
        y = y1 + b * np.sin(th)
        d2 = front + bow(yf) + a
        U3 = S.D_BLEND + S.P0
        d = np.where(u > S.U2, d2 + (S.D_BLEND - d2) * (u - S.U2) / (U3 - S.U2), d)
        d = np.where(u > U3, u - S.P0, d)
        return np.stack([10 - d, y * sg, z], -1)

    def nor(self, p, v, h=.004):
        p, v = np.broadcast_arrays(np.asarray(p, float), np.asarray(v, float))
        v = np.minimum(v, VMAX - .02)
        a = self.base(p + h, v) - self.base(p - h, v)
        b = self.base(p, np.minimum(v + h, VMAX)) - self.base(p, np.maximum(v - h, 0))
        n = np.cross(a, b)
        n = np.where((np.linalg.norm(n, axis=-1) < 1e-12)[..., None], [0, 0, 1.0], n)
        return unit(n)

    def pos(self, p, v, depth=0.0):
        return self.base(p, v) - self.nor(p, v) * np.asarray(depth, float)[..., None] if np.ndim(depth) or depth else self.base(p, v)

    # (p, z) の点で使う入口
    def at(self, pz, depth=0.0):
        pz = np.asarray(pz, float)
        return self.pos(pz[..., 0], v_of(pz[..., 1]), depth)

    def normal(self, pz):
        pz = np.asarray(pz, float)
        return self.nor(pz[..., 0], v_of(pz[..., 1]))


def tex(car, p, v):
    """汚れの画像の UV。3 両分を縦に並べてある（上からクモハ・モハ・クハ）"""
    row = S.CARS.index(car)
    return np.stack([np.clip((np.asarray(p) + .1) / 21.2, 0, 1), 1 - (row + 1 - np.clip(np.asarray(v) / VMAX, 0, 1) * .98 - .01) / 3], -1)


inset = offset_loop
