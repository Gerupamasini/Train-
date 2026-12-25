"""印刷キットの STL を、FDM の印刷と同じように 1 層ずつ輪切りにして調べる（kit_verify.py の fdm が使う）。

  thin   ノズルの線 1 本分より細くて、印刷で消えるところの面積
  float  下の層に支えられていないところ。張り出しの長さ（下の層からいちばん遠い点までの距離）で表す。
         両端が支えられた橋では、橋の長さの半分になる
"""
import numpy as np
from scipy import ndimage as nd

LAYER = 0.2                         # 調べる層の高さ [mm]
LINE = 0.42                         # 線の幅（0.4 mm ノズル）
PX = 0.06                           # 輪切りの画素 [mm]


def read_stl(path):
    r = np.fromfile(path, dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")], offset=84)
    return r["v"].astype(float)


class Slicer:
    def __init__(self, V, pad=4):
        self.V = V
        self.lo, self.hi = V.reshape(-1, 3).min(0), V.reshape(-1, 3).max(0)
        self.org = self.lo[:2] - pad * PX
        self.shape = tuple((np.ceil((self.hi[:2] - self.lo[:2]) / PX).astype(int) + 2 * pad)[::-1])
        self.z0, self.z1 = V[:, :, 2].min(1), V[:, :, 2].max(1)
        self.zs = np.arange(LAYER / 2, self.hi[2] - self.lo[2], LAYER) + self.lo[2]

    def layer(self, z):
        """高さ z の断面（画素の並び。y, x の順）"""
        z = z + 1.37e-5                                           # 頂点とちょうど重なるのを避ける
        T = self.V[(self.z0 < z) & (self.z1 > z)]
        out = np.zeros(self.shape[0] * (self.shape[1] + 1), np.int32)
        if len(T):
            up = T[..., 2] > z
            k = np.where(up.sum(1) == 1, np.argmax(up, 1), np.argmin(up, 1))      # 1 つだけ反対側にある角
            i = np.arange(len(T))
            A, B, C = T[i, k], T[i, (k + 1) % 3], T[i, (k + 2) % 3]
            f = lambda P, Q: P[:, :2] + (Q[:, :2] - P[:, :2]) * ((z - P[:, 2]) / (Q[:, 2] - P[:, 2]))[:, None]
            p, q = (f(A, B) - self.org) / PX - .5, (f(A, C) - self.org) / PX - .5
            s = p[:, 1] > q[:, 1]
            p[s], q[s] = q[s], p[s].copy()
            r0, r1 = np.ceil(p[:, 1]).astype(int), np.ceil(q[:, 1]).astype(int)      # 半開区間 [r0, r1)
            n = r1 - r0
            j = np.repeat(np.arange(len(n)), n)
            row = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n) + r0[j]
            x = p[j, 0] + (q[j, 0] - p[j, 0]) * (row - p[j, 1]) / (q[j, 1] - p[j, 1])
            np.add.at(out, row * (self.shape[1] + 1) + np.clip(np.ceil(x).astype(int), 0, self.shape[1]), 1)
        return (np.cumsum(out.reshape(self.shape[0], -1), 1)[:, :-1] & 1).astype(bool)


def crop(m, pad):
    r, c = np.where(m.any(1))[0], np.where(m.any(0))[0]
    return slice(max(r[0] - pad, 0), r[-1] + pad + 1), slice(max(c[0] - pad, 0), c[-1] + pad + 1)


def analyse(path, thin_every=1):
    """(消える面積の割合, 消えるところの例, 支えのないところの一覧 [(張り出し, 面積, 位置)])"""
    s = Slicer(read_stl(path))
    prev = None
    thin = total = 0.0
    where, floats = [], []
    for i, z in enumerate(s.zs):
        L = s.layer(z)
        if not L.any():
            prev = L
            continue
        at = lambda m, sl=(slice(0, 1), slice(0, 1)): ((np.argwhere(m).mean(0) + [sl[0].start, sl[1].start])[::-1] * PX + s.org).round(1).tolist() + [round(float(z), 1)]
        if i % thin_every == 0:
            sl = crop(L, 4)
            M = L[sl]
            E = nd.distance_transform_edt(np.pad(M, 1))[1:-1, 1:-1] * PX > LINE / 2 - PX * .75
            t = M & (nd.distance_transform_edt(~E) * PX > LINE / 2 + .16) if E.any() else M
            thin += t.sum()
            total += M.sum()
            if t.sum() * PX * PX > .08:
                where.append((round(float(t.sum() * PX * PX), 2), at(t, sl)))
        if prev is not None:
            new = L & ~prev
            if new.any():
                sl = crop(new, int(1.0 / PX))
                P = prev[sl]
                D = nd.distance_transform_edt(~P) * PX if P.any() else np.full(P.shape, 99.0)
                u = L[sl] & (D > LAYER * 1.3 + PX)
                if u.any():
                    lb, n = nd.label(L[sl] & ~P)
                    for j in np.unique(lb[u]):
                        m = lb == j
                        a = m.sum() * PX * PX
                        reach = D[m].max()
                        if not (nd.binary_dilation(m) & P & L[sl]).any():
                            reach = 99.0                          # 宙に浮いた島
                        if a > .25 and reach > .5:
                            floats.append((round(float(reach), 1), round(float(a), 1), at(m, sl)))
        prev = L
    return thin / max(total, 1), sorted(where, reverse=True), sorted(floats, reverse=True)


if __name__ == "__main__":
    import sys
    for p in sys.argv[1:]:
        t, w, f = analyse(p, 4 if "body_" in p else 1)
        print(p.split("1-87_")[-1], f"細くて消える {t * 100:.2f} %", w[:3])
        for q in f[:9]:
            print("    張り出し", q)
