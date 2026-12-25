"""The outer skin as one smooth parametric surface S(p, t), numpy only.

p runs along the car (p = 0 at the nose tip, sqrt spacing over the blunt
nose, linear further back), t across the half section: t = 0 centre line of
the roof, 0..1 the upper part, 1 the crease, 1..2 waist band, chin and skirt
down to the lower edge.  Tables come from spec.py; they are interpolated and
lightly smoothed along p so that reflections run without kinks.
"""
import numpy as np

import spec as S

P1 = 2.0                                  # nose x = X_TIP - p^2 up to here
_X1 = S.X_TIP - P1 ** 2


def p_of_x(x):
    x = np.asarray(x, float)
    return np.where(x > _X1, np.sqrt(np.maximum(S.X_TIP - x, 0.0)), P1 + (_X1 - x) / (2 * P1))


def x_of_p(p):
    p = np.asarray(p, float)
    return np.where(p < P1, S.X_TIP - p ** 2, _X1 - (p - P1) * 2 * P1)


P_END = float(p_of_x(S.X_END))


def pchip(x, y):
    """Monotone cubic interpolant (Fritsch-Carlson); x ascending."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    h, d = np.diff(x), np.diff(y) / np.diff(x)
    m = np.zeros_like(y)
    w1, w2 = 2 * h[1:] + h[:-1], h[1:] + 2 * h[:-1]
    ok = d[:-1] * d[1:] > 0
    with np.errstate(divide="ignore", invalid="ignore"):
        m[1:-1] = np.where(ok, (w1 + w2) / (w1 / d[:-1] + w2 / d[1:]), 0.0)

    def end(h0, h1, d0, d1):
        e = ((2 * h0 + h1) * d0 - h0 * d1) / (h0 + h1)
        if e * d0 <= 0:
            return 0.0
        return 3 * d0 if d0 * d1 <= 0 and abs(e) > 3 * abs(d0) else e
    if len(x) > 2:
        m[0], m[-1] = end(h[0], h[1], d[0], d[1]), end(h[-1], h[-2], d[-1], d[-2])
    else:
        m[:] = d[0]

    def f(q):
        q = np.clip(np.asarray(q, float), x[0], x[-1])
        i = np.clip(np.searchsorted(x, q, side="right") - 1, 0, len(h) - 1)
        s = (q - x[i]) / h[i]
        return (y[i] * (1 + 2 * s) * (1 - s) ** 2 + h[i] * m[i] * s * (1 - s) ** 2 +
                y[i + 1] * s * s * (3 - 2 * s) + h[i] * m[i + 1] * s * s * (s - 1))
    return f


def table(rows, col=1):
    """Interpolant over x of a table given with ascending x."""
    r = sorted(rows)
    return pchip([a[0] for a in r], [a[col] for a in r])


def _smooth(a, sigma, dp, odd=False):
    """Gaussian smoothing along axis 0; mirrored at p = 0 (odd: y values)."""
    n = int(4 * sigma / dp) + 1
    k = np.exp(-0.5 * (np.arange(-n, n + 1) * dp / sigma) ** 2)
    k /= k.sum()
    lead = (-a[1:n + 1][::-1] if odd else a[1:n + 1][::-1])
    b = np.concatenate([lead, a, np.repeat(a[-1:], n, 0)], 0)
    out = np.zeros_like(a)
    for i, w in enumerate(k):
        out += w * b[i:i + len(a)]
    if odd:
        out[0] = 0.0
    return out


def _nat_spline(tk, Y, tq, sym):
    """C2 cubic interpolating spline over knots tk, for many sections at once:
    Y (n, k) -> (n, q).  First end: zero slope (sym) or odd extension
    (curvature zero); last end natural."""
    k = len(tk)
    h = np.diff(tk)
    A = np.zeros((k, k))
    B = np.zeros((k, k))
    if sym:
        A[0, 0], A[0, 1] = 2 * h[0], h[0]
        B[0, 0], B[0, 1] = -6 / h[0], 6 / h[0]
    else:
        A[0, 0] = 1
    A[-1, -1] = 1
    for i in range(1, k - 1):
        A[i, i - 1], A[i, i], A[i, i + 1] = h[i - 1], 2 * (h[i - 1] + h[i]), h[i]
        B[i, i - 1], B[i, i], B[i, i + 1] = 6 / h[i - 1], -6 / h[i - 1] - 6 / h[i], 6 / h[i]
    M = Y @ np.linalg.solve(A, B).T
    i = np.clip(np.searchsorted(tk, tq, side="right") - 1, 0, k - 2)
    a, b = (tk[i + 1] - tq) / h[i], (tq - tk[i]) / h[i]
    return (a * Y[:, i] + b * Y[:, i + 1] +
            ((a ** 3 - a) * M[:, i] + (b ** 3 - b) * M[:, i + 1]) * h[i] ** 2 / 6)


class Skin:
    NT_U, NT_F, NT_L = 420, 9, 300

    def __init__(self, sigma=0.055, np_=3600):
        self.p = np.linspace(0.0, P_END, np_)
        dp = self.p[1] - self.p[0]
        x = self.x = x_of_p(self.p)
        rows = sorted(S.SECTIONS)
        pk = p_of_x([r[0] for r in rows])[::-1]
        K = np.zeros((np_, 8, 2))
        for j in range(8):
            for c in range(2):
                K[:, j, c] = pchip(pk, [r[1 + j][c] for r in rows][::-1])(self.p)
        K[:, :, 0] = _smooth(K[:, :, 0], sigma, dp, odd=True)
        K[:, :, 1] = _smooth(K[:, :, 1], sigma, dp)
        K[:, 0, 0] = 0.0
        rows = sorted(S.CHIN)
        pk = p_of_x([r[0] for r in rows])[::-1]
        C = np.zeros((np_, 5, 2))
        for j in range(5):
            for c in range(2):
                C[:, j, c] = pchip(pk, [r[1 + j][c] for r in rows][::-1])(self.p)
                C[:, j, c] = _smooth(C[:, j, c], sigma, dp)
        self.K, self.C = K, C
        tk = np.array(S.SECTION_T)
        tu = np.linspace(0, 1, self.NT_U)
        Uy = _nat_spline(tk, K[:, :, 0], tu, sym=False)
        Uz = _nat_spline(tk, K[:, :, 1], tu, sym=True)
        U = np.stack([np.repeat(x[:, None], self.NT_U, 1), Uy, Uz], 2)
        # chin: offsets along the plan normal of the crease
        cy = K[:, 7, 0]
        tx, ty = np.gradient(x, self.p), np.gradient(cy, self.p)
        nl = np.hypot(tx, ty)
        nx, ny = ty / nl, -tx / nl                       # outward plan normal
        self.plan_n = np.stack([nx, ny], 1)
        d = np.concatenate([np.zeros((np_, 1)), C[:, :, 0]], 1)
        z = np.concatenate([K[:, 7:8, 1], C[:, :, 1]], 1)
        tl = np.array([0, 0.17, 0.38, 0.60, 0.84, 1.0])
        q = np.linspace(0, 1, self.NT_L)
        D, Z = _nat_spline(tl, d, q, sym=False), _nat_spline(tl, z, q, sym=False)
        L = np.stack([x[:, None] - nx[:, None] * D, cy[:, None] - ny[:, None] * D, Z], 2)
        L[0, :, 1] = 0.0
        # rounded crease
        r = S.CREASE_R
        a, b, c0 = U[:, -1], L[:, 1], U[:, -1]
        du = U[:, -8] - a
        du /= np.maximum(np.linalg.norm(du, axis=1, keepdims=True), 1e-6)
        dl = L[:, 8] - a
        dl /= np.maximum(np.linalg.norm(dl, axis=1, keepdims=True), 1e-6)
        # trim both parts by r and join them with a quadratic arc
        Ul = np.cumsum(np.linalg.norm(np.diff(U[:, ::-1], axis=1), axis=2), 1)
        Ll = np.cumsum(np.linalg.norm(np.diff(L, axis=1), axis=2), 1)
        fu = np.minimum(r, 0.35 * Ul[:, -1])
        self.U = self._retrim(U[:, ::-1], fu)[:, ::-1]
        self.L = self._retrim(L, np.minimum(r, 0.35 * Ll[:, -1]))
        A, B = self.U[:, -1], self.L[:, 0]
        s = np.linspace(0, 1, self.NT_F + 2)[1:-1][None, :, None]
        F = (1 - s) ** 2 * A[:, None] + 2 * s * (1 - s) * c0[:, None] + s * s * B[:, None]
        self.G = np.concatenate([self.U, F, self.L], 1)
        self.t = np.concatenate([np.linspace(0, 1 - 1e-3, self.NT_U), 1 - 1e-3 + 2e-3 * s[0, :, 0], np.linspace(1 + 1e-3, 2, self.NT_L)])
        gp = np.gradient(self.G, self.p, axis=0)
        gt = np.gradient(self.G, self.t, axis=1)
        n = np.cross(gp, gt)
        ln = np.linalg.norm(n, axis=2, keepdims=True)
        n = np.where(ln > 1e-9, n / np.maximum(ln, 1e-12), 0)
        n[0] = n[1] * [1, 0, 1]                          # pole at the tip
        n[0] /= np.maximum(np.linalg.norm(n[0], axis=1, keepdims=True), 1e-9)
        n[:, 0, 1] = 0
        n[:, 0] /= np.linalg.norm(n[:, 0], axis=1, keepdims=True)
        if n[len(n) // 2, 5, 2] < 0:
            n = -n
        self.N = n
        # arc length across the section, for the UV map
        self.s = np.concatenate([np.zeros((np_, 1)), np.cumsum(np.linalg.norm(np.diff(self.G, axis=1), axis=2), 1)], 1)

    @staticmethod
    def _retrim(C, cut):
        """Curves C (n, m, 3) shortened by `cut` at their start, resampled to m."""
        n, m, _ = C.shape
        seg = np.linalg.norm(np.diff(C, axis=1), axis=2)
        s = np.concatenate([np.zeros((n, 1)), np.cumsum(seg, 1)], 1)
        out = np.empty_like(C)
        u = np.linspace(0, 1, m)
        for i in range(n):
            if s[i, -1] < 1e-9:
                out[i] = C[i]
                continue
            # keep the original parameter spacing away from the cut
            q = np.maximum(s[i], cut[i]) if False else cut[i] + (s[i] - 0) * (s[i, -1] - cut[i]) / s[i, -1]
            for c in range(3):
                out[i, :, c] = np.interp(q, s[i], C[i, :, c])
        del u
        return out

    # -- evaluation ---------------------------------------------------------
    def _w(self, p, t):
        p, t = np.asarray(p, float), np.asarray(t, float)
        a = np.clip(p / (self.p[1] - self.p[0]), 0, len(self.p) - 1 - 1e-9)
        i = a.astype(int)
        j = np.clip(np.searchsorted(self.t, t, side="right") - 1, 0, len(self.t) - 2)
        b = np.clip((t - self.t[j]) / (self.t[j + 1] - self.t[j]), 0, 1)
        return i, (a - i), j, b

    def _bil(self, A, p, t):
        i, a, j, b = self._w(p, t)
        if A.ndim == 3:
            a, b = a[..., None], b[..., None]
        return (1 - a) * ((1 - b) * A[i, j] + b * A[i, j + 1]) + a * ((1 - b) * A[i + 1, j] + b * A[i + 1, j + 1])

    def pos(self, p, t):
        return self._bil(self.G, p, t)

    def nor(self, p, t):
        n = self._bil(self.N, p, t)
        return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)

    def arc(self, p, t):
        return self._bil(self.s, p, t)

    def t_of_z(self, x, z):
        """t of the point at height z on the side (outer flank) at x."""
        x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
        out = np.empty(x.shape)
        for k in np.ndindex(x.shape):
            i = int(np.clip(round(float(p_of_x(x[k])) / (self.p[1] - self.p[0])), 0, len(self.p) - 1))
            zz = self.G[i, :, 2]
            out[k] = np.interp(-z[k], -zz, self.t)
        return out

    def side(self, x, z, off=0.0):
        """Point on the flank at (x, z), moved out along the normal by `off`."""
        p, t = p_of_x(x), self.t_of_z(x, z)
        return self.pos(p, t) + self.nor(p, t) * off

    def t_of_y(self, x, y):
        """t of the point at half width y on the hood / roof at x."""
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        out = np.empty(x.shape)
        for k in np.ndindex(x.shape):
            i = int(np.clip(round(float(p_of_x(x[k])) / (self.p[1] - self.p[0])), 0, len(self.p) - 1))
            yy = np.maximum.accumulate(self.G[i, :self.NT_U, 1])
            out[k] = np.interp(y[k], yy + np.arange(self.NT_U) * 1e-9, self.t[:self.NT_U])
        return out

    def top(self, x, y, off=0.0):
        p, t = p_of_x(x), self.t_of_y(x, abs(np.asarray(y, float)))
        q, n = self.pos(p, t) + 0, self.nor(p, t)
        sg = np.where(np.asarray(y, float) < 0, -1.0, 1.0)
        q[..., 1] *= sg
        n = n * np.stack([np.ones_like(sg), sg, np.ones_like(sg)], -1)
        return q + n * off
