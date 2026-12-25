"""外板の曲面（hull.py の式）を表にして、展開面 (u, v) と行き来する。

点は (d, q) で表す: d = 先端からの距離、q = 半断面の弧長の割合（0 = 屋根の中心、1 = 床の中心）。
(u, v) は三角形分割に使う平面で、1 目盛がほぼ 1 m になるようにしてある。
"""
import numpy as np

import hull
import spec as S

SMEAN = 6.6                                   # v の全長（後ろの半断面の弧長とほぼ同じ）
ROWS, TEX_L, TEX_S = 8, 25.8, 7.0             # 汚れの画像: 1 両 1 行、横 = 車長、縦 = 屋根の中心からの弧長
TEX_M = .03                                   # 行の上下の余白の割合（縮小表示で隣の車両の色がにじまないように）
_NEAR = 1.5                                   # ここまでは sqrt(d) の間隔


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


class Shell:
    """spec.use() で選ばれている車両の外板。中間車は、先頭車の後ろの断面をそのまま全長に通す"""

    def __init__(self, n_near=420, n_far=560, nq=420):
        self.h = hull.load()
        self.row = S.NO - 1
        if S.HEAD:
            t = np.concatenate([np.linspace(0, 1, n_near) ** 2 * _NEAR, np.linspace(_NEAR, hull.END, n_far)[1:], [S.D_END + .2]])
            sec = hull.section(self.h, np.maximum(t, 1e-6), nq, rays=521)
        else:
            t = np.array([S.D0 - .2, S.D_END + .2])
            sec = np.repeat(hull.section(self.h, [hull.END + 1.0], nq, rays=521), 2, 0)
        self.d = t
        G = np.empty((len(t), nq, 3))
        G[..., 0] = S.X_TIP - t[:, None]
        G[..., 1:] = sec
        if S.HEAD:
            G[0, :, 1], G[0, :, 2] = 0.0, sec[0, :, 1].mean()
        self.G, self.q = G, np.linspace(0, 1, nq)
        self.N = self._normals(G)
        s = np.concatenate([np.zeros((len(t), 1)), np.cumsum(np.linalg.norm(np.diff(G, axis=1), axis=2), 1)], 1)
        self.s = s
        step = np.linalg.norm(np.diff(G, axis=0), axis=2).mean(1)
        k = SMEAN / np.clip(.5 * (s[1:, -1] + s[:-1, -1]), SMEAN / 5, None)
        self._u = np.concatenate([[0], np.cumsum(step * k)])
        self.cz = self.h.par("zw", t if S.HEAD else np.full(len(t), hull.END))

    def _normals(self, G):
        e = 5e-4
        d, y, z = S.X_TIP - G[..., 0], G[..., 1], G[..., 2]
        d = np.maximum(d, 2e-3) if S.HEAD else np.full(d.shape, hull.END + 1.0)
        g = np.zeros(G.shape)
        for i, off in enumerate(((e, 0, 0), (0, e, 0), (0, 0, e))):
            g[..., i] = self.h.inside(d + off[0], y + off[1], z + off[2]) - self.h.inside(d - off[0], y - off[1], z - off[2])
        n = unit(np.stack([g[..., 0], -g[..., 1], -g[..., 2]], -1))      # x は -d
        n[:, 0, 1] = n[:, -1, 1] = 0.0
        if S.HEAD:                                             # 先端のごく近くは式の微分が乱れるので、傾きを半径に比例させる
            k = int(np.searchsorted(self.d, .0055))
            t = n[k, :, 1:] / n[k, :, :1]
            n[:k, :, 0], n[:k, :, 1:] = 1, t * np.sqrt(self.d[:k] / self.d[k])[:, None, None]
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
        """汚れの画像の UV: 横 = 車長、縦 = 屋根の中心からの弧長"""
        return np.stack([np.asarray(pt)[..., 0] / TEX_L, 1 - (self.row + TEX_M + (1 - 2 * TEX_M) * np.minimum(self.arc(pt) / TEX_S, 1)) / ROWS], -1)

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
