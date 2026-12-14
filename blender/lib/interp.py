"""1-D tables for dimension curves (no scipy in the bpy environment).

`table(pts)`  monotone cubic (PCHIP) through the points, linear outside
`lin(pts)`    piecewise linear
Both return callables that take a float or a numpy array.
(The same PCHIP as blender/lun/geom.py, which keeps its own copy.)
"""
import numpy as np


class Pchip:
    def __init__(self, xs, ys):
        xs = np.asarray(xs, float)
        ys = np.asarray(ys, float)
        o = np.argsort(xs)
        self.x = xs[o]
        self.y = ys[o]
        n = len(self.x)
        h = np.diff(self.x)
        d = np.diff(self.y) / h
        m = np.zeros(n)
        if n == 2:
            m[:] = d[0]
        else:
            for k in range(1, n - 1):
                if d[k - 1] * d[k] <= 0:
                    m[k] = 0.0
                else:
                    w1 = 2 * h[k] + h[k - 1]
                    w2 = h[k] + 2 * h[k - 1]
                    m[k] = (w1 + w2) / (w1 / d[k - 1] + w2 / d[k])
            m[0] = self._end(h[0], h[1], d[0], d[1])
            m[-1] = self._end(h[-1], h[-2], d[-1], d[-2])
        self.m = m

    @staticmethod
    def _end(h0, h1, d0, d1):
        v = ((2 * h0 + h1) * d0 - h0 * d1) / (h0 + h1)
        if np.sign(v) != np.sign(d0):
            v = 0.0
        elif np.sign(d0) != np.sign(d1) and abs(v) > abs(3 * d0):
            v = 3 * d0
        return v

    def __call__(self, x):
        x = np.asarray(x, float)
        sc = x.ndim == 0
        x = np.atleast_1d(x)
        xc = np.clip(x, self.x[0], self.x[-1])
        k = np.clip(np.searchsorted(self.x, xc) - 1, 0, len(self.x) - 2)
        h = self.x[k + 1] - self.x[k]
        t = (xc - self.x[k]) / h
        y0, y1, m0, m1 = self.y[k], self.y[k + 1], self.m[k], self.m[k + 1]
        h00 = 2 * t ** 3 - 3 * t ** 2 + 1
        h10 = t ** 3 - 2 * t ** 2 + t
        h01 = -2 * t ** 3 + 3 * t ** 2
        h11 = t ** 3 - t ** 2
        r = h00 * y0 + h10 * h * m0 + h01 * y1 + h11 * h * m1
        lo = x < self.x[0]
        hi = x > self.x[-1]
        r[lo] = self.y[0] + self.m[0] * (x[lo] - self.x[0])
        r[hi] = self.y[-1] + self.m[-1] * (x[hi] - self.x[-1])
        return float(r[0]) if sc else r

    def deriv(self, x, h=1e-4):
        return (self(np.asarray(x, float) + h) - self(np.asarray(x, float) - h)) / (2 * h)


def table(pts):
    xs, ys = zip(*pts)
    return Pchip(xs, ys)


class Lin:
    def __init__(self, pts):
        xs, ys = zip(*sorted(pts))
        self.x = np.asarray(xs, float)
        self.y = np.asarray(ys, float)

    def __call__(self, x):
        r = np.interp(x, self.x, self.y)
        return float(r) if np.ndim(r) == 0 else r

    def deriv(self, x, h=1e-4):
        return (self(np.asarray(x, float) + h) - self(np.asarray(x, float) - h)) / (2 * h)


def lin(pts):
    return Lin(pts)


def softplus(x, k):
    """Smooth max(x, 0) with a knee of width ~k."""
    x = np.asarray(x, float)
    return k * np.logaddexp(0.0, x / k)


def sigmoid(x, k):
    return 0.5 * (1.0 + np.tanh(np.asarray(x, float) / (2.0 * k)))
