"""外板の曲面（hull.py の式）を表にして、展開面 (u, v) と行き来する。

点は (d, q) で表す: d = 先端からの距離、q = 半断面の上の位置（0 = 屋根の中心、1 = 床の中心）。
肩の稜線 A・谷 B・翼の肩 C・裾の角 D がいつも同じ q（QK）に来るように目盛りを振るので、
三角形の列は先端から後ろまで稜線と谷に沿って並ぶ。
(u, v) は三角形分割に使う平面で、1 目盛がほぼ 1 m になるようにしてある。
"""
import numpy as np
from scipy.interpolate import PchipInterpolator

import hull
import spec as S
from lib.soup import unit

SMEAN = 6.0                                   # v の全長（後ろの半断面の弧長とほぼ同じ）
TEX_D, TEX_S = 27.4, 6.4                     # 汚れの画像 1 枚が覆う車長と弧長
_NEAR = 1.5                                   # ここまでは sqrt(d) の間隔
QK = np.array([0, .25, .37, .52, .76, 1.])    # 中心の上端, A, B, C, D, 中心の下端の q


class Shell:
    def __init__(self, n_near=420, n_far=620, nq=600, rays=1801):
        g = (420, 1441)
        self.h, self.bare = hull.load(grid=g), hull.load(skirt=False, grid=g)       # bare = 裾板のない船体
        t = np.concatenate([np.linspace(0, 1, n_near) ** 2 * _NEAR, np.linspace(_NEAR, hull.END, n_far)[1:], [hull.RISE[0]], np.linspace(*hull.RISE[:2], 24)[1:], [S.D_END + .5]])
        self.d, self.q = t, np.linspace(0, 1, nq)
        e, th = np.maximum(t, 1e-6), np.linspace(0, np.pi, rays)
        self.cz = self.h.zp(np.clip(t, 0, hull.END))                                # 断面を放射状に求めた中心
        R = self.h.radius(e, th, 2 * rays)
        Y, Z = R * np.sin(th), self.cz[:, None] + R * np.cos(th)
        a = np.concatenate([np.zeros((len(t), 1)), np.cumsum(np.hypot(np.diff(Y), np.diff(Z)), 1)], 1)
        p = [self.h.feature(k, np.clip(e, .004, hull.END)) for k in "ABCD"]
        K = np.stack([np.arctan2(v[:, 0], v[:, 1] - self.h.zp(np.clip(e, .004, hull.END))) for v in p], 1)       # 稜線・谷の角度
        G = np.empty((len(t), nq, 3))
        G[..., 0] = S.X_TIP - t[:, None]
        for i in range(len(t)):
            c = np.minimum(i, np.searchsorted(t, hull.END))                         # 断面が一定の所では、割合も一定
            f = np.interp(K[c], th, a[c]) / a[c, -1]
            x = PchipInterpolator(QK, np.concatenate([[0], np.maximum.accumulate(np.maximum(f, 1e-3 * np.arange(1, 5))), [1]]))(self.q) * a[i, -1]
            G[i, :, 1], G[i, :, 2] = np.interp(x, a[i], Y[i]), np.interp(x, a[i], Z[i])
        G[:, [0, -1], 1] = 0.
        G[0, :, 1], G[0, :, 2] = 0.0, self.h.c["zO"][0]
        self.G = G
        self.N = self._normals(G)
        s = np.concatenate([np.zeros((len(t), 1)), np.cumsum(np.linalg.norm(np.diff(G, axis=1), axis=2), 1)], 1)
        self.s = s
        step = np.linalg.norm(np.diff(G, axis=0), axis=2).mean(1)
        k = SMEAN / np.clip(.5 * (s[1:, -1] + s[:-1, -1]), SMEAN / 5, None)
        self._u = np.concatenate([[0], np.cumsum(step * k)])

    def _normals(self, G):
        e = 5e-4
        d, y, z = S.X_TIP - G[..., 0], G[..., 1], G[..., 2]
        d, y = np.maximum(d, 2e-3), np.maximum(y, 2 * e)                     # 中心線では左側だけを見る（稜線の折れ目を残す）
        g = np.zeros(G.shape)
        for i, off in enumerate(((e, 0, 0), (0, e, 0), (0, 0, e))):
            g[..., i] = self.h.inside(d + off[0], y + off[1], z + off[2]) - self.h.inside(d - off[0], y - off[1], z - off[2])
        n = unit(np.stack([g[..., 0], -g[..., 1], -g[..., 2]], -1))      # x は -d
        for j, k in ((0, "wO"), (-1, "wE")):                                 # 中心の稜線が丸い所では、左右をなめらかにつなぐ
            n[self.h.par(k, self.d) > .02, j, 1] = 0.0
        n[0] = [1, 0, 0]
        return unit(n)

    # ---- 表の補間 -------------------------------------------------------------
    def _ij(self, pt):
        d, q = np.asarray(pt[..., 0], float), np.asarray(pt[..., 1], float)
        i = np.clip(np.searchsorted(self.d, d, side="right") - 1, 0, len(self.d) - 2)
        a = np.clip((d - self.d[i]) / (self.d[i + 1] - self.d[i]), 0, 1)
        f = np.clip(q, 0, 1) * (len(self.q) - 1)
        j = np.minimum(f.astype(int), len(self.q) - 2)
        return i, a, j, f - j

    def _at(self, T, pt):
        i, a, j, b = self._ij(np.asarray(pt, float))
        if T.ndim == 3:
            a, b = a[..., None], b[..., None]
        return (T[i, j] * (1 - a) + T[i + 1, j] * a) * (1 - b) + (T[i, j + 1] * (1 - a) + T[i + 1, j + 1] * a) * b

    def pos(self, pt, off=0.0):
        p = self._at(self.G, pt)
        return p if np.ndim(off) == 0 and off == 0 else p + self.nor(pt) * np.asarray(off)[..., None]

    def nor(self, pt):
        return unit(self._at(self.N, pt))

    def arc(self, pt):
        return self._at(self.s, pt)

    # ---- (d, q) <-> (u, v) ------------------------------------------------------
    def uv(self, pt):
        pt = np.asarray(pt, float)
        return np.stack([np.interp(pt[..., 0], self.d, self._u), pt[..., 1] * SMEAN], -1)

    def pt(self, uv):
        uv = np.asarray(uv, float)
        return np.stack([np.interp(uv[..., 0], self._u, self.d), uv[..., 1] / SMEAN], -1)

    def tex(self, pt):
        """汚れの画像の UV: 横 = 車長、縦 = 屋根の中心からの弧長。端の画素が反対の端と混ざらないよう、半画素だけ内側に収める"""
        return np.clip(np.stack([np.asarray(pt)[..., 0] / TEX_D, 1 - self.arc(pt) / TEX_S], -1), .0003, [.9997, .9990])

    # ---- 3D の点から q を求める ----------------------------------------------------
    def _row(self, d):
        i = int(np.clip(np.searchsorted(self.d, d, side="right") - 1, 0, len(self.d) - 2))
        a = float(np.clip((d - self.d[i]) / (self.d[i + 1] - self.d[i]), 0, 1))
        return self.G[i, :, 1:] * (1 - a) + self.G[i + 1, :, 1:] * a, self.cz[i] * (1 - a) + self.cz[i + 1] * a

    def side(self, dz):
        """側面の点 (d, z) → (d, q)。下から見て最初に高さ z になるところ"""
        out = []
        for d, z in np.asarray(dz, float):
            r, _ = self._row(d)
            k = np.where(r[:, 1] >= z)[0]
            if not len(k):
                out.append((d, 0.0))
                continue
            i = k[-1]
            if i == len(r) - 1:
                out.append((d, 1.0))
                continue
            f = (r[i, 1] - z) / max(r[i, 1] - r[i + 1, 1], 1e-12)
            out.append((d, self.q[i] + f * (self.q[1])))
        return np.array(out)

    def top(self, dy):
        """上面の点 (d, |y|) → (d, q)"""
        out = []
        for d, y in np.asarray(dy, float):
            r, _ = self._row(d)
            k = np.where(r[:, 0] >= y)[0]
            i = k[0] if len(k) else int(np.argmax(r[:, 0]))
            if i == 0 or y <= 0:
                out.append((d, 0.0))
                continue
            f = (y - r[i - 1, 0]) / max(r[i, 0] - r[i - 1, 0], 1e-12)
            out.append((d, self.q[i - 1] + min(f, 1) * self.q[1]))
        return np.array(out)

    def near(self, P):
        """曲面の近くの点 (d, |y|, z) → (d, q)（断面の中心から見た角度で決める）"""
        out = []
        for d, y, z in np.asarray(P, float):
            r, cz = self._row(d)
            th = np.arctan2(r[:, 0], r[:, 1] - cz)
            th[0], th[-1] = 0.0, np.pi
            out.append((d, float(np.interp(np.arctan2(max(y, 0.0), z - cz), th, self.q))))
        return np.array(out)

    def drop(self, P):
        """三角測量した点 (d, |y|, z) を曲面に下ろす → (d, q)。前を向いた面では前後に動かす（正面の写真に写る位置を変えない）"""
        P = np.array(P, float)
        for _ in range(12):
            n = self.nor(self.near(P)) * [-1, 1, 1]                                  # (d, y, z) の向き
            w = np.clip((abs(n[:, :1]) - .3) / .25, 0, 1)
            v = unit(np.array([-1., 0, 0]) * w + n * (1 - w))
            P -= v * (-self.h.inside(*P.T) / np.maximum((v * n).sum(1), .3))[:, None]
            P[:, 1] = np.maximum(P[:, 1], 0)
        return self.near(P)

    def shift(self, pt, w, closed=True):
        """曲線を面に沿って w だけ平行移動する。閉曲線では内向きが正"""
        pt = np.asarray(pt, float)
        P, n = self.pos(pt), self.nor(pt)
        if closed:
            a, b = unit(P - np.roll(P, 1, 0)), unit(np.roll(P, -1, 0) - P)
        else:
            e = unit(np.diff(P, axis=0))
            a, b = np.vstack([e[:1], e]), np.vstack([e, e[-1:]])
        t = unit(a + b)
        m = unit(np.cross(n, t))
        c = np.maximum(np.einsum("ij,ij->i", m, unit(np.cross(n, b))), .4)
        sg = 1.0
        if closed:
            uv = self.uv(pt)
            ar = np.sum(uv[:, 0] * np.roll(uv[:, 1], -1) - np.roll(uv[:, 0], -1) * uv[:, 1])
            sg = 1.0 if ar > 0 else -1.0
        # (u, v) は (後ろ, 下) なので n x t の向きは面積の符号と逆になる
        Q = P + m * (sg * w / c)[:, None] * self._hand
        return self.near(np.stack([S.X_TIP - Q[:, 0], Q[:, 1], Q[:, 2]], 1))

    _hand = -1.0

    # ---- 面に沿った壁と帯 ------------------------------------------------------------
    def wall(self, soup, a, b, d0, d1, mat, closed=True):
        """曲線 a に立つ壁。深さ d0〜d1（外向きが正）、法線は曲線 b の側を向く"""
        n = unit(self.pos(b) - self.pos(a))
        soup.quads(self.pos(a, d0), self.pos(a, d1), n, self.tex(a), mat, closed)

    def ring(self, soup, a, b, d, mat, closed=True):
        """曲線 a と b の間の帯（深さ d）"""
        soup.quads(self.pos(a, d), self.pos(b, d), self.nor(a), self.tex(a), mat, closed)
