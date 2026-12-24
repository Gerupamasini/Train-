"""基本形状: 丸い頭、面取りした箱、丸棒、回転体、格子の面、押し出し、クッション。soup.Soup に三角形を足す。"""
import math

import numpy as np

from lib.soup import rrect, unit

UP = np.array([0, 0, 1.0])
EYE = np.eye(3)


def disc(soup, c, n, r, mat, seg=12, h=0.0, dome=0.0):
    """面の点 c に立つ、高さ h の丸い頭"""
    c, n = np.asarray(c, float), unit(n)
    a = unit(np.cross(n, [0.3, 0.2, 1.0]))
    b = np.cross(n, a)
    th = np.linspace(0, 2 * np.pi, seg + 1)
    ring = c + r * (np.cos(th)[:, None] * a + np.sin(th)[:, None] * b)
    rad = unit(ring - c)
    top = ring + n * h
    if h > 0:
        soup.quads(ring, top, rad, None, mat)
    ctr = c + n * (h + dome)
    nr = unit(n + rad * (0.6 if dome > 0 else 0.0))
    i = np.arange(seg)
    soup.add(np.stack([top[i], top[i + 1], np.repeat(ctr[None], seg, 0)], 1), np.stack([nr[i], nr[i + 1], np.repeat(n[None], seg, 0)], 1), None, mat)


def box(soup, c, ax, half, mat, bevel=0.0):
    """向きの付いた箱: 中心、3 本の軸（行）、半分の寸法、面取り"""
    c, ax, h = np.asarray(c, float), unit(ax), np.asarray(half, float)
    for i in range(3):
        j, k = (i + 1) % 3, (i + 2) % 3
        for s in (-1, 1):
            o = c + ax[i] * h[i] * s
            u, v = ax[j] * (h[j] - bevel), ax[k] * (h[k] - bevel)
            q = np.array([o - u - v, o + u - v, o + u + v, o - u + v])
            soup.add(q[[[0, 1, 2], [0, 2, 3]]], ax[i] * s, None, mat)
            if bevel > 0:
                for t in (-1, 1):
                    a = c + ax[i] * h[i] * s + ax[k] * (h[k] - bevel) * t
                    b = c + ax[i] * (h[i] - bevel) * s + ax[k] * h[k] * t
                    L = ax[j] * (h[j] - bevel)
                    q = np.array([a - L, a + L, b + L, b - L])
                    soup.add(q[[[0, 1, 2], [0, 2, 3]]], ax[i] * s + ax[k] * t, None, mat)


def tube(soup, pts, r, mat, seg=8, caps=True):
    """折れ線に沿う丸棒。r は定数か点ごとの値"""
    p = np.asarray(pts, float)
    r = np.broadcast_to(r, len(p))
    t = unit(np.gradient(p, axis=0))
    a = unit(np.cross(t[0], [0.12, 0.31, 1.0]))
    th = np.linspace(0, 2 * np.pi, seg + 1)
    rows = []
    for i in range(len(p)):
        a = unit(a - t[i] * (a @ t[i]))
        rows.append(np.cos(th)[:, None] * a + np.sin(th)[:, None] * np.cross(t[i], a))
    rows = np.array(rows)
    P = p[:, None] + rows * r[:, None, None]
    i, k = [q.ravel() for q in np.mgrid[0:len(p) - 1, 0:seg]]
    for tri in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
        soup.add(np.stack([P[i + u, k + v] for u, v in tri], 1), np.stack([rows[i + u, k + v] for u, v in tri], 1), None, mat)
    if caps:
        for i, s in ((0, -1), (-1, 1)):
            soup.add(np.stack([np.repeat(p[i][None], seg, 0), P[i, :-1], P[i, 1:]], 1), t[i] * s, None, mat)


def lathe(soup, c, axis, prof, mat, seg=28, flip=False):
    """回転体: prof [(半径, 軸方向の位置)]"""
    c, w = np.asarray(c, float), unit(axis)
    a = unit(np.cross(w, [0.2, 0.1, 1.0]))
    b = np.cross(w, a)
    th = np.linspace(0, 2 * np.pi, seg + 1)
    d = np.cos(th)[:, None] * a + np.sin(th)[:, None] * b
    pr = np.asarray(prof, float)
    s = -1.0 if flip else 1.0
    for (r0, a0), (r1, a1) in zip(pr[:-1], pr[1:]):
        n2 = np.array([a1 - a0, -(r1 - r0)])
        n2 = n2 / max(np.linalg.norm(n2), 1e-12) * s
        soup.quads(c + d * r0 + w * a0, c + d * r1 + w * a1, d * n2[0] + w * n2[1], None, mat)


def grid(soup, P, mat, ref):
    """格子状の点 P (m, n, 3) を滑らかな面にする。法線は ref の側を向く"""
    N = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)))
    m, n = P.shape[:2]
    if np.sum(N[m // 2, n // 2] * ref) < 0:
        N = -N
    N[:, 0, 1] = np.where(np.abs(P[:, 0, 1]) < 1e-9, 0, N[:, 0, 1])
    N = unit(N)
    i, j = [a.ravel() for a in np.mgrid[0:m - 1, 0:n - 1]]
    for tri in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
        soup.add(np.stack([P[i + u, j + w] for u, w in tri], 1), np.stack([N[i + u, j + w] for u, w in tri], 1), None, mat)
    return N


def extrude(soup, x0, x1, prof, mat, toward):
    """(y, z) の折れ線を x 方向に x0〜x1 へ伸ばす。面は点 toward = (y, z) の側を向く"""
    a = np.array([(x0, y, z) for y, z in prof])
    n = unit(np.cross(np.gradient(a, axis=0), [1.0, 0, 0]))
    n *= np.sign(np.einsum("ij,ij->i", n, np.array([x0, *toward]) - a))[:, None]
    soup.quads(a, a + [x1 - x0, 0, 0], n, None, mat)


def pad(soup, c, ax, size, mat, r=.06, e=.03, uv=None, taper=0.0):
    """丸い縁のクッション。ax = (厚み, 幅, 高さ) の軸、size = (厚み, 幅, 高さ)、taper = 上端の幅の減り"""
    c, ax = np.asarray(c, float), unit(ax)
    t, w, h = size
    o = rrect(-w / 2, w / 2, -h / 2, h / 2, r, 5)
    m = unit(np.roll(o, -1, 0) - np.roll(o, 1, 0))
    m = np.stack([m[:, 1], -m[:, 0]], 1)
    m *= np.sign(np.sum(m * o, 1).mean())
    th = np.radians([-90, -60, -30, 0, 30, 60, 90])
    e = min(e, t / 2)

    def ring(a):
        p = o * (1 - e * (1 - math.cos(a)) / np.array([w / 2, h / 2]))
        p = p * np.stack([1 - taper * np.clip(p[:, 1] / h + .1, 0, 1) ** 2, 1 + 0 * p[:, 1]], 1)
        k = (t / 2 - e) * np.sign(a) + e * math.sin(a)
        n = np.stack([np.full(len(o), math.sin(a)), m[:, 0] * math.cos(a), m[:, 1] * math.cos(a)], 1)
        T = None if uv is None else np.stack([p[:, 0] + .13, p[:, 1] + .3 * k], 1) / uv
        return c + k * ax[0] + p[:, :1] * ax[1] + p[:, 1:] * ax[2], unit(n @ ax), T
    R = [ring(a) for a in th]
    i, j = np.arange(len(o)), (np.arange(len(o)) + 1) % len(o)
    for (A, na, ta), (B, nb, tb) in zip(R[:-1], R[1:]):
        for q in ((A, A, B, na, na, nb, ta, ta, tb, i, j, j), (A, B, B, na, nb, nb, ta, tb, tb, i, j, i)):
            T = None if uv is None else np.stack([q[6][q[9]], q[7][q[10]], q[8][q[11]]], 1)
            soup.add(np.stack([q[0][q[9]], q[1][q[10]], q[2][q[11]]], 1), np.stack([q[3][q[9]], q[4][q[10]], q[5][q[11]]], 1), T, mat)
    for (P, _, T), s in ((R[0], -1), (R[-1], 1)):
        soup.polygon(P, ax[0] * s, T, mat)
