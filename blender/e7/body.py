"""Body shell: painted skin, panel gaps, doors, windows, liner.

Everything is cut out of the parametric skin (surf.Skin).  Loops are given on
the flank as (x, z) or on the roof as (x, |y|); the left half is built and
mirrored.
"""
import numpy as np

import spec as S
from mesh import Patch, Soup, inside, offset_loop, resample, round_corners, rrect, unit
from surf import P_END, Skin, p_of_x, pchip, table, x_of_p

TEX_X0, TEX_LEN, TEX_S = -12.55, 26.10, 4.70       # extent of the paint texture


class Shell:
    def __init__(self):
        sk = self.sk = Skin()
        j = int(np.argmin(np.abs(sk.t - 0.55)))
        self._U = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(sk.G[:, j], axis=0), axis=1))])
        self._V = sk.s[int(len(sk.p) * 0.55)] / 1.0
        self._V = self._V + np.arange(len(self._V)) * 1e-7
        self.zc_low = None

    # -- maps ---------------------------------------------------------------
    def uv(self, pt):
        return np.stack([np.interp(pt[:, 0], self.sk.p, self._U), np.interp(pt[:, 1], self.sk.t, self._V)], 1)

    def pt(self, uv):
        uv = np.asarray(uv, float)
        return np.stack([np.interp(uv[..., 0], self._U, self.sk.p), np.interp(uv[..., 1], self._V, self.sk.t)], -1)

    def side(self, xz):
        xz = np.asarray(xz, float)
        return np.stack([p_of_x(xz[:, 0]), self.sk.t_of_z(xz[:, 0], xz[:, 1])], 1)

    def top(self, xy):
        xy = np.asarray(xy, float)
        return np.stack([p_of_x(xy[:, 0]), self.sk.t_of_y(xy[:, 0], xy[:, 1])], 1)

    def pos(self, pt, off=0.0):
        return self.sk.pos(pt[..., 0], pt[..., 1]) + self.sk.nor(pt[..., 0], pt[..., 1]) * off

    def nor(self, pt):
        return self.sk.nor(pt[..., 0], pt[..., 1])

    def tex(self, pt):
        x = x_of_p(pt[..., 0])
        s = self.sk.arc(pt[..., 0], pt[..., 1])
        return np.stack([(x - TEX_X0) / TEX_LEN, 1 - s / TEX_S], -1)

    # -- pieces ---------------------------------------------------------------
    def wall(self, soup, a, b, d0, d1, mat, closed=True):
        """Wall standing on loop a (pt), from offset d0 to d1; its normal
        points towards loop b (pt, same count)."""
        A = self.pos(a)
        n = unit(self.pos(b) - A)
        soup.quads(self.pos(a, d0), self.pos(a, d1), n, self.tex(a), mat, closed)

    def ring(self, soup, a, b, d, mat, closed=True, face=1.0):
        """Annulus between loops a and b at offset d."""
        A, B = self.pos(a, d), self.pos(b, d)
        soup.quads(A, B, self.nor(a) * face, self.tex(a), mat, closed)


# ---------------------------------------------------------------------------
# borders of the paint
# ---------------------------------------------------------------------------

def paint_polys(sh):
    """Closed polygons in (p, t): blue hood, white flank, blue waist line,
    black canopy; the rest above the band line is copper, below it white."""
    sk = sh.sk
    xs = np.concatenate([np.arange(S.X_END, 3.0, 1.5), np.arange(3.0, 12.4, 0.10), np.arange(12.4, 13.19, 0.03)])
    bi = table(S.BAND_IN)
    inner = sh.top(np.stack([xs, bi(xs)], 1))
    # through the waist band to its lower edge
    low_t = lambda x: _low_t(sk, x)
    xa, xb = 13.20, 13.09
    k = np.linspace(0, 1, 7)[1:]
    drop = [(p_of_x(xa + (xb - xa) * q), 1.0 + (low_t(xb) - 1.0) * q) for q in k]
    inner = np.vstack([inner[inner[:, 1] < 0.97], [(p_of_x(xa), 0.999)], drop])
    # lower edge of the waist band
    xl = np.concatenate([np.arange(S.X_END, 3.0, 1.5), np.arange(3.0, 12.4, 0.06), x_of_p(np.linspace(p_of_x(12.4), 0.0, 40))])
    low = np.stack([p_of_x(xl), low_t(xl)], 1)
    up = np.stack([p_of_x(xl), np.full(len(xl), 1.0)], 1)
    # white flank: outer band edge, rounded tip, crease
    bo = table(S.BAND_OUT_Z)
    xo = np.concatenate([np.arange(S.X_END, 3.0, 1.5), np.arange(3.0, 12.4, 0.10), np.arange(12.4, S.APEX[0] - 0.05, 0.04)])
    outer = sh.side(np.stack([xo, bo(xo)], 1))
    ax = S.APEX[0]
    zcr = float(sk.K[int(np.argmin(np.abs(sk.x - ax))), 7, 1])
    z0 = float(bo(ax - 0.05))
    tip = [(ax - 0.022, float(bo(ax - 0.028))), (ax - 0.004, 0.5 * (z0 + zcr) + 0.01), (ax + 0.001, zcr + 0.030),
           (ax - 0.010, zcr + 0.012), (ax - 0.035, zcr + 0.003)]
    tip = sh.side(np.array(tip))
    xc = xl[xl < 12.82][::-1]
    white = np.vstack([outer, tip, np.stack([p_of_x(xc), np.full(len(xc), 1.0)], 1)])
    white[:, 1] = np.minimum(white[:, 1], 1.0)
    # blue hood
    end = inner[-1]
    front = low[low[:, 0] < end[0] - 1e-6]
    blue = np.vstack([inner, front, [(0.0, 0.0), (P_END, 0.0)]])
    # blue line under the waist band
    z0, z1 = S.BLUE_LINE
    xt, xe = S.BLUE_LINE_X
    line = sh.side(resample([(S.X_END, z0), (xt, z0), (xe, 0.5 * (z0 + z1) - 0.028), (xt, z1), (S.X_END, z1)], 1.5))
    # canopy
    c = np.array(S.CANOPY)
    f = pchip(c[:, 0], c[:, 1])
    can = sh.top(even(lambda q: f(q), c[0, 0], c[-1, 0], 0.045))
    can[0, 1] = can[-1, 1] = 0.0
    x0, x1, yb = S.ROOF_YELLOW
    yb = sh.top(np.array([(x0, yb), (x1, yb)]))[:, 1]
    yellow = np.array([(p_of_x(x0), 0.0), (p_of_x(x0), yb[0]), (p_of_x(x1), yb[1]), (p_of_x(x1), 0.0)])
    return dict(yellow=yellow, blue=blue, white=white, line=line, canopy=can, low=low, up=up)


def even(f, x0, x1, step):
    """Points of the curve y = f(x), evenly spaced along its length (steep
    ends included)."""
    a = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, 4000))
    x = x0 + (x1 - x0) * a
    q = np.stack([x, f(x)], 1)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    g = np.linspace(0, d[-1], int(d[-1] / step) + 1)
    return np.stack([np.interp(g, d, q[:, 0]), np.interp(g, d, q[:, 1])], 1)


def _low_t(sk, x):
    """t of the lower edge of the waist band (table row CHIN 1) at x."""
    x = np.atleast_1d(np.asarray(x, float))
    out = np.empty(len(x))
    for k, a in enumerate(x):
        i = int(np.clip(round(float(p_of_x(a)) / (sk.p[1] - sk.p[0])), 0, len(sk.p) - 1))
        j = sk.t >= 1.0
        out[k] = np.interp(-sk.C[i, 0, 1], -sk.G[i, j, 2], sk.t[j])
    return out if len(out) > 1 else float(out[0])


# ---------------------------------------------------------------------------
# openings
# ---------------------------------------------------------------------------

def screen_loop(sh):
    """Half outline of the windscreen glass (x, |y|), from the rear centre
    along the frame and the canopy edge to the front centre."""
    c = np.array(S.CANOPY)
    f = pchip(c[:, 0], c[:, 1])
    x0 = S.SCREEN_FRAME_X + 0.055
    rear = [(x0 + 0.03, 0.0), (x0 + 0.028, 0.25), (x0 + 0.02, 0.50), (x0 + 0.01, 0.75)]
    ins = S.SCREEN_INSET
    side = [(x, float(f(x)) - ins) for x in np.arange(x0 + 0.05, 9.95, 0.1)]
    front = []
    for q in np.linspace(0.0, 1.0, 300):
        a = q * np.pi / 2
        y = (float(f(10.0)) - ins) * np.cos(a) ** 0.72
        front.append((10.0 + (S.SCREEN_FRONT - 10.0) * np.sin(a) ** 0.95, y))
    fr = np.array(front)
    fr[-1, 1] = 0.0
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(fr, axis=0), axis=1))])
    g = np.linspace(0, d[-1], int(d[-1] / 0.045) + 1)
    fr = np.stack([np.interp(g, d, fr[:, 0]), np.interp(g, d, fr[:, 1])], 1)
    return np.vstack([resample(np.array(rear + side + [tuple(fr[0])]), 0.06)[:-1], fr])


def arch_line(a, z_top, zb0, zb1):
    """Bogie cut-out (x, z): rear bottom, curved up to the top, front."""
    b0, t0, t1, b1 = a
    k = np.linspace(0, 1, 12)
    # straight flank from the bottom, then an arc running into the top edge
    P0, P1, P2 = np.array([b0 + 0.45 * (t0 - b0), zb0 + 0.62 * (z_top - zb0)]), None, np.array([t0, z_top])
    d = np.array([b0, zb0])
    dirv = P0 - d
    s = (z_top - d[1]) / dirv[1]
    P1 = d + dirv * s
    arc = [(1 - q) ** 2 * P0 + 2 * q * (1 - q) * P1 + q * q * P2 for q in k]
    left = [tuple(d)] + [tuple(p) for p in arc]
    Q0 = np.array([b1 + 0.45 * (t1 - b1), zb1 + 0.62 * (z_top - zb1)])
    e = np.array([b1, zb1])
    dv = Q0 - e
    s = (z_top - e[1]) / dv[1]
    Q1, Q2 = e + dv * s, np.array([t1, z_top])
    arc = [(1 - q) ** 2 * Q0 + 2 * q * (1 - q) * Q1 + q * q * Q2 for q in k]
    right = [tuple(p) for p in arc[::-1]] + [tuple(e)]
    return resample(np.array(left + right), 0.10)


def headlight_loop(grow=0.0, n=6):
    h = np.array(S.HEADLIGHT)
    lo = offset_loop(round_corners(h, S.HEADLIGHT_R, n), -grow)
    return lo


def _slot(pts, w):
    """Thin closed polygon around an open polyline: rows left, right."""
    p = np.asarray(pts, float)
    t = unit(np.gradient(p, axis=0))
    n = np.stack([-t[:, 1], t[:, 0]], 1)
    return p + n * w / 2, p - n * w / 2


def build(only_skin=False):
    """Returns dict of Soups (left half): skin, glass, liner."""
    sh = Shell()
    sk = sh.sk
    pol = paint_polys(sh)
    # grid of the triangulation, dense where the surface bends
    ps = np.concatenate([np.arange(0, 2.0, 0.030), np.linspace(2.0, p_of_x(3.2), 60)[0:], p_of_x(np.arange(2.7, S.X_END, -0.75)), [P_END]])
    ts = np.concatenate([np.linspace(0, 0.36, 15), np.linspace(0.385, 0.56, 9), np.linspace(0.60, 0.985, 20), [0.999, 0.9995, 1.0, 1.0005, 1.001],
                         np.linspace(1.02, 1.9, 24), np.linspace(1.92, 2.0, 4)])
    us, vs = np.interp(ps, sk.p, sh._U), np.interp(ts, sk.t, sh._V)
    us, vs = np.unique(np.round(us, 6)), np.unique(np.round(vs, 7))
    patch = Patch(us, vs, 0.010)
    vmax = vs[-1]
    regions = []                                     # (uv polygon, group)
    skin, glass, dark = Soup(), Soup(), Soup()

    def clampv(uv):
        uv[:, 1] = np.clip(uv[:, 1], 0.0, vmax)
        uv[:, 0] = np.clip(uv[:, 0], 0.0, us[-1])
        return uv

    def border(pt, closed=False):
        uv = clampv(sh.uv(pt))
        patch.line(uv, closed)
        return uv

    # paint ------------------------------------------------------------------
    U = {k: clampv(sh.uv(v)) for k, v in pol.items()}
    for k in ("white", "line", "blue", "yellow"):
        q = U[k]
        # polygon edges lying on the domain boundary are fine as constraints
        patch.line(q, True)
    patch.line(U["canopy"])
    patch.line(U["low"])
    patch.line(U["up"])
    for q in (0.999, 0.9995, 1.0005, 1.001):         # rounded edge of the crease
        r_ = U["up"].copy()
        r_[:, 1] = np.interp(q, sk.t, sh._V)
        patch.line(r_)

    def paint(c):
        lo = np.interp(c[:, 0], U["low"][::-1, 0], U["low"][::-1, 1]) if U["low"][0, 0] > U["low"][-1, 0] else \
            np.interp(c[:, 0], U["low"][:, 0], U["low"][:, 1])
        m = np.full(len(c), "copper", dtype=object)
        m[c[:, 1] > lo] = "white"
        m[inside(U["white"], c)] = "white"
        m[inside(U["line"], c)] = "blue"
        m[inside(U["blue"], c)] = "blue"
        m[inside(U["canopy"], c)] = "canopy"
        m[inside(U["yellow"], c)] = "yellow"
        return m

    paint_at = paint

    # openings ---------------------------------------------------------------
    def hole(loop_pt, group, closed=True):
        uv = border(loop_pt, closed)
        regions.append((uv, group))
        return uv

    def ring_gap(outer, inner, depth, mat="gap", dl=0.0, closed=True, group="void"):
        """Gap between two loops; the inner piece sits dl below the skin."""
        o, i = border(outer, closed), border(inner, closed)
        if closed:
            regions.append((o, group))
            regions.append((i, "skin" if dl == 0 else ("offset", dl)))
        sh.wall(skin, outer, inner, 0.0, -depth, mat, closed)
        sh.wall(skin, inner, outer, -dl, -depth, mat, closed)
        sh.ring(skin, outer, inner, -depth, mat, closed)

    def slot(line, w, depth, mapper, mat="gap"):
        """Open groove along a line."""
        a, b = _slot(line, w)
        a, b = mapper(a), mapper(b)
        loop = np.vstack([a, b[::-1]])
        hole(loop, "void")
        sh.wall(skin, a, b, 0.0, -depth, mat, False)
        sh.wall(skin, b, a, 0.0, -depth, mat, False)
        sh.ring(skin, a, b, -depth, mat, False)

    def window(loop, frame, depth, gmat, fmat="gasket", reveal=0.10, rmat="reveal", d_frame=0.004):
        """Opening with a rubber / metal frame of width `frame` and a pane."""
        a, b = sh.side(loop), sh.side(offset_loop(loop, frame))
        hole(a, "void")
        hole(b, (gmat, depth))
        sh.wall(skin, a, b, 0.0, -d_frame, fmat)
        sh.ring(skin, a, b, -d_frame, fmat)
        sh.wall(skin, b, sh.side(offset_loop(loop, frame + 0.01)), -d_frame, -depth - 0.002, fmat)
        sh.wall(skin, b, sh.side(offset_loop(loop, frame + 0.01)), -depth - 0.004, -reveal, rmat)

    w, h, r = S.WIN
    for x in S.windows():
        window(rrect(x - w / 2, x + w / 2, S.WIN_ZC - h / 2, S.WIN_ZC + h / 2, r, 8), 0.020, 0.012, "glass_side")
    # passenger doors: recessed leaf in a frame with a dark seal
    for x0, x1, z0, z1, r in (S.DOOR_F, S.DOOR_R):
        o = rrect(x0 - 0.085, x1 + 0.085, z0 - 0.075, z1 + 0.070, r + 0.075, 8)
        o2 = offset_loop(o, 0.028)
        s = rrect(x0 - 0.011, x1 + 0.011, z0 - 0.011, z1 + 0.011, r + 0.011, 8)
        i = offset_loop(s, 0.011)
        A, A2, B, C = sh.side(o), sh.side(o2), sh.side(s), sh.side(i)
        # frame: rounded slope into a shallow recess, rubber gap, leaf
        border(A, True)
        border(A2, True)
        regions.append((clampv(sh.uv(A)), "void"))
        regions.append((clampv(sh.uv(A2)), ("offset", 0.012)))
        for k0, k1 in ((0.0, 0.34), (0.34, 0.67), (0.67, 1.0)):
            f = lambda q: sh.pos(A) + (sh.pos(A2) - sh.pos(A)) * q - sh.nor(A) * 0.012 * (3 * q * q - 2 * q ** 3)
            sl = lambda q: unit(sh.nor(A) + unit(sh.pos(A2) - sh.pos(A)) * 0.43 * 6 * q * (1 - q) * 0.7)
            nn = np.stack([sl(k0), sl(k1)])
            Q0, Q1 = f(k0), f(k1)
            j = np.arange(len(Q0))
            jn = np.roll(j, -1)
            tx = sh.tex(A)
            mt = paint_at(sh.uv(A))
            skin.add(np.stack([Q0[j], Q0[jn], Q1[jn]], 1), np.stack([nn[0][j], nn[0][jn], nn[1][jn]], 1), np.stack([tx[j], tx[jn], tx[jn]], 1), mt)
            skin.add(np.stack([Q0[j], Q1[jn], Q1[j]], 1), np.stack([nn[0][j], nn[1][jn], nn[1][j]], 1), np.stack([tx[j], tx[jn], tx[j]], 1), mt)
        border(B, True)
        border(C, True)
        regions.append((clampv(sh.uv(B)), "void"))
        regions.append((clampv(sh.uv(C)), ("offset", 0.020)))
        sh.wall(skin, B, C, -0.012, -0.045, "gap")
        sh.wall(skin, C, B, -0.020, -0.045, "gap")
        sh.ring(skin, B, C, -0.045, "gap")
        w, h, r2, zc = S.DOOR_WIN
        xc = 0.5 * (x0 + x1)
        l = rrect(xc - w / 2, xc + w / 2, zc - h / 2, zc + h / 2, r2, 8)
        a, b = sh.side(l), sh.side(offset_loop(l, 0.016))
        hole(a, "void")
        hole(b, ("glass_side", 0.028))
        sh.wall(skin, a, b, -0.020, -0.026, "gasket")
        sh.ring(skin, a, b, -0.026, "gasket")
        sh.wall(skin, b, sh.side(offset_loop(l, 0.03)), -0.026, -0.09, "reveal")
    # crew door with black rubber edge
    x0, x1, z0, z1, r = S.CREW_DOOR
    o = rrect(x0, x1, z0, z1, r, 8)
    ring_gap(sh.side(o), sh.side(offset_loop(o, 0.022)), 0.012, "gasket", 0.004)
    x0, x1, z0, z1, r = S.CREW_WIN
    l = rrect(x0, x1, z0, z1, r, 5)
    a, b = sh.side(l), sh.side(offset_loop(l, 0.016))
    hole(a, "void")
    hole(b, ("glass_side", 0.012))
    sh.wall(skin, a, b, -0.004, -0.010, "gasket")
    sh.ring(skin, a, b, -0.010, "gasket")
    sh.wall(skin, b, sh.side(offset_loop(l, 0.03)), -0.010, -0.09, "liner_cab")
    # LED displays: flush glass over the panel
    for box, name in ((S.LED, "led"), (S.LED_SMALL, "led_small")):
        x0, x1, z0, z1, r = box
        l = rrect(x0, x1, z0, z1, r, 5)
        a, b = sh.side(l), sh.side(offset_loop(l, 0.010))
        hole(a, "void")
        hole(b, (name, 0.004))
        sh.wall(skin, a, b, 0.0, -0.004, "gasket")
        sh.ring(skin, a, b, -0.004, "gasket")
    # headlight: rim gap, housing opening, cover glass
    rim = headlight_loop(0.030)
    rg = headlight_loop(0.0265)
    ring_gap(sh.side(rim), sh.side(rg), 0.006)
    l = headlight_loop(0.0)
    a, b = sh.side(l), sh.side(offset_loop(l, 0.008))
    hole(a, "void")
    hole(b, ("glass_lamp", 0.004))
    sh.wall(skin, a, b, 0.0, -0.005, "gasket")
    sh.ring(skin, a, b, -0.005, "gasket")
    # windscreen and side panes in the canopy
    scr = screen_loop(sh)
    a = sh.top(scr)
    a[0, 1] = a[-1, 1] = 0.0
    hole(a, ("glass_cab", 0.004), closed=False)
    inner = scr.copy()
    inner[:, 0] = 9.75 + (scr[:, 0] - 9.75) * 0.97
    inner[:, 1] *= 0.97
    b = sh.top(inner)
    sh.wall(skin, a, b, 0.0, -0.004, "gasket", False)
    sh.wall(skin, a, b, -0.006, -0.05, "liner_cab", False)
    pane = round_corners(np.array(S.SIDE_PANE), 0.12, 5)
    a, b = sh.top(pane), sh.top(offset_loop(pane, 0.02))
    hole(a, ("glass_cab", 0.004))
    sh.wall(skin, a, b, 0.0, -0.004, "gasket")
    sh.wall(skin, a, b, -0.006, -0.05, "liner_cab")
    # silver trim lines around the panes and across the frame
    for loop, cl in ((offset_loop(pane, -0.022), True),):
        lo2 = offset_loop(loop, 0.007)
        A, B = sh.top(loop), sh.top(lo2)
        ring_gap(A, B, 0.0015, "trim")
    fr = np.array([(S.SCREEN_FRAME_X + 0.03 - 0.025 * (y / 0.95) ** 2, y) for y in np.linspace(0.0, 0.985, 14)])
    slot(fr, 0.010, 0.002, sh.top, "trim")
    # coupler cover: outer gap over the hood, through the bands and the chin
    _slot_pt(sh, coupler_seam(sh), 0.006, 0.012, hole, skin)
    # small holes ------------------------------------------------------------
    def pocket(loop, depth, wall="gap", floor="gap"):
        a = sh.side(loop)
        ctr = np.mean(loop, 0)
        b = sh.side(ctr + (np.asarray(loop) - ctr) * 0.8)
        hole(a, ("pocket", depth, floor))
        sh.wall(skin, a, b, 0.0, -depth, wall)

    for sgn, bx in ((1, S.BOGIE_X), (-1, -S.BOGIE_X)):
        u = lambda x: bx + sgn * (x - S.BOGIE_X)
        q = sorted((u(8.11), u(8.25)))
        pocket(rrect(q[0], q[1], 0.830, 0.945, 0.012, 3), 0.05)
        q = sorted((u(8.665), u(8.912)))
        pocket(rrect(q[0], q[1], 0.902, 0.930, 0.013, 4), 0.05)
    for zc in (0.625, 0.375):
        pocket(rrect(5.855, 6.005, zc - 0.045, zc + 0.045, 0.012, 3), 0.05)
    # service hatches beside the doors
    for x0, x1 in ((-9.66, -9.27), (3.30, 3.66)):
        l = rrect(x0, x1, 1.335, 1.555, 0.02, 3)
        ring_gap(sh.side(l), sh.side(offset_loop(l, 0.004)), 0.006)
    # skirt: groove, bolted rail, panel gaps ----------------------------------
    zg = S.Z_GROOVE
    xa, xb = S.GROOVE_X
    slot(resample([(xa, zg), (xb, zg)], 0.5), 0.010, 0.014, sh.side)
    slot(np.array([(xb + 0.003, zg - 0.006), (xb + 0.003, 0.70), (xb + 0.003, 0.60), (xb + 0.003, S.ARCH_Z + 0.004)]), 0.006, 0.012, sh.side)
    slot(np.array([(xa - 0.01, 0.94), (xa - 0.01, 0.80), (xa - 0.018, 0.72), (xa - 0.05, 0.655), (xa - 0.10, 0.625)]), 0.006, 0.010, sh.side)
    inarch = lambda x: any(a[0] + 0.1 < x < a[3] - 0.1 for a in (S.ARCH_F, S.ARCH_R))
    for x in S.SEAMS_X:
        zb = S.ARCH_Z + 0.02 if inarch(x) else S.Z_SKIRT + 0.004
        slot(resample([(x, zg - 0.008), (x, zb)], 0.2), 0.006, 0.012, sh.side)
    # louvres
    louvres = []
    for x0, x1, z0, z1 in S.LOUVRES:
        n = 1
        for i in range(n):
            a0, a1 = x0 + 0.03, x1 - 0.03
            pocket(rrect(a0, a1, z0 + 0.02, z1 - 0.02, 0.015, 3), 0.035)
            louvres.append((a0, a1, z0 + 0.02, z1 - 0.02))
    # bogie cut-outs
    arches = []
    for a in (S.ARCH_F, S.ARCH_R):
        zb = [float(sk.G[int(np.argmin(np.abs(sk.x - q))), -1, 2]) for q in (a[0], a[3])]
        ln = arch_line(a, S.ARCH_Z, zb[0], zb[1])
        pt = sh.side(ln)
        pt[0, 1] = pt[-1, 1] = 2.0
        uv = border(pt)
        regions.append((uv, "void"))
        ctr = np.array([0.5 * (a[0] + a[3]), 0.15])
        sh.wall(skin, pt, sh.side(ctr + (ln - ctr) * 0.95), 0.0, -0.030, "white", False)
        arches.append(ln)
    # front flap seam and the notch in the chin
    slot(resample(np.array(S.FLAP), 0.08), 0.005, 0.010, sh.side)
    nw0, nw1, nz = S.NOTCH
    notch = notch_line(sh)
    uv = border(notch)
    regions.append((np.vstack([uv, [(0.0, vmax), (0.0, uv[0, 1])]]), "void"))
    ctrp = notch + np.array([0.0, 0.03])
    ctrp[:, 1] = np.minimum(ctrp[:, 1], 2.0)
    n = unit(np.gradient(sh.pos(notch), axis=0))
    q = sh.pos(notch)
    back = q - sh.nor(notch) * 0.030
    w = np.cross(n, sh.nor(notch))
    w *= np.sign(w[:, 2:3] * -1 + 1e-9)
    skin.quads(q, back, w, sh.tex(notch), "white")
    # chin holes (coupler guides)
    y, z, r = S.CHIN_HOLE
    x = 13.28
    ang = np.linspace(0, 2 * np.pi, 17)[:-1]
    ctr = chin_pt(sh, y, z)
    loop = np.array([_chin_step(sh, ctr, r * np.cos(a) * (1.15 if np.cos(a) > 0 else 0.9), r * 1.1 * np.sin(a)) for a in ang])
    hole(loop, ("pocket", 0.05, "gap"))
    sh.wall(skin, loop, ctr + (loop - ctr) * 0.8, 0.0, -0.05, "gap")

    # triangulate --------------------------------------------------------------
    uv, tri = patch.triangulate()
    c = uv[tr_ok(uv, tri)].mean(1)
    tri = tri[_ok(uv, tri)]
    c = uv[tri].mean(1)
    m = paint(c)
    group = np.empty(len(c), dtype=object)
    group[:] = "skin"
    for poly, g in regions:
        k = inside(poly, c)
        for i in np.where(k)[0]:
            group[i] = g
    pt = sh.pt(uv)
    # snap the domain edges
    P0, N0, T0 = sh.pos(pt), sh.nor(pt), sh.tex(pt)
    keys = {}
    for i, g in enumerate(group):
        keys.setdefault(g, []).append(i)
    for g, ix in keys.items():
        f = tri[np.array(ix)]
        mm = m[np.array(ix)]
        if g == "void":
            continue
        if g == "skin":
            skin.add(P0[f], N0[f], T0[f], mm)
        elif g[0] == "offset":
            skin.add(P0[f] - N0[f] * g[1], N0[f], T0[f], mm)
        elif g[0] == "pocket":
            skin.add(P0[f] - N0[f] * g[1], N0[f], T0[f], g[2])
        elif g[0] in ("led", "led_small"):
            x0, x1, z0, z1, _ = S.LED if g[0] == "led" else S.LED_SMALL
            q = P0[f]
            t = np.stack([(q[..., 0] - x0) / (x1 - x0), (q[..., 2] - z0) / (z1 - z0)], -1)
            glass.add(q - N0[f] * g[1], N0[f], t, g[0])
        else:
            glass.add(P0[f] - N0[f] * g[1], N0[f], T0[f], g[0])
    # lower edge of the skirt: folded inwards
    pe = np.linspace(0, P_END, 260)
    e = np.stack([pe, np.full(len(pe), 2.0)], 1)
    xe = x_of_p(pe)
    keep = np.ones(len(pe), bool)
    for a in (S.ARCH_F, S.ARCH_R):
        keep &= ~((xe > a[0]) & (xe < a[3]))
    yy = sh.pos(e)[:, 1]
    keep &= ~((xe > 12.5) & (yy < S.NOTCH[1]))
    q, nn = sh.pos(e), sh.nor(e)
    dn = np.array([0, 0, -1.0])
    A, B = q, q - nn * 0.030
    for i in range(len(pe) - 1):
        if keep[i] and keep[i + 1]:
            skin.quads(A[i:i + 2], B[i:i + 2], np.repeat(dn[None], 2, 0), sh.tex(e[i:i + 2]), "white")
    return dict(shell=sh, skin=skin, glass=glass, polys=pol, arches=arches, louvres=louvres, windscreen=scr, pane=pane)


def _ok(uv, tri):
    a, b, c = uv[tri[:, 0]], uv[tri[:, 1]], uv[tri[:, 2]]
    ar = np.abs((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0])
    return ar > 1e-12


def tr_ok(uv, tri):
    return tri[_ok(uv, tri)]


def coupler_seam(sh):
    """Gap of the coupler cover: arc over the hood from the centre line,
    down through both bands and the chin to the lip (p, t)."""
    up = sh.top(np.array(S.SEAM_TOP))
    up[0, 1] = 0.0
    lo = np.array([(p_of_x(x), 1.0 if z is None else (2.0 if z == 0 else float(sh.sk.t_of_z(x, z)))) for x, z in S.SEAM_LOW])
    q = np.vstack([up, lo])
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(sh.pos(q), axis=0), axis=1))])
    g = np.unique(np.concatenate([np.linspace(0, d[-1], 70), d[len(up):len(up) + 1]]))
    return np.stack([pchip(d, q[:, 0])(g), pchip(d, q[:, 1])(g)], 1)


def _edge_y(sk):
    return np.maximum.accumulate(sk.G[:, -1, 1]) + np.arange(len(sk.p)) * 1e-9


def _slot_pt(sh, line, w, depth, hole, soup, mat="gap"):
    """Groove along a (p, t) line, width measured on the surface."""
    P = sh.pos(line)
    t = unit(np.gradient(P, axis=0))
    n = sh.nor(line)
    b = unit(np.cross(n, t))
    # surface derivatives to turn an offset vector into (dp, dt)
    h = 1e-3
    Pp = (sh.pos(line + [h, 0]) - sh.pos(np.maximum(line - [h, 0], 0))) / (2 * h)
    tt0, tt1 = np.maximum(line - [0, h], [0, 0]), np.minimum(line + [0, h], [99, 2.0])
    Pt = (sh.pos(tt1) - sh.pos(tt0)) / np.maximum((tt1 - tt0)[:, 1:2], 1e-9)
    # keep clear of the short crease parameter range
    d = b * w / 2
    out = []
    for s in (1, -1):
        q = line.copy()
        for i in range(len(line)):
            A = np.stack([Pp[i], Pt[i]], 1)
            q[i] += np.linalg.lstsq(A, s * d[i], rcond=None)[0]
        q[:, 1] = np.clip(q[:, 1], 0, 2.0)
        out.append(q)
    a, b = out
    a[0, 1] = b[0, 1] = 0.0
    a[-1, 1] = b[-1, 1] = 2.0
    hole(np.vstack([a, b[::-1]]), "void")
    sh.wall(soup, a, b, 0.0, -depth, mat, False)
    sh.wall(soup, b, a, 0.0, -depth, mat, False)
    sh.ring(soup, a, b, -depth, mat, False)


def chin_pt(sh, y, z):
    """(p, t) of the chin point at half width y and height z."""
    from math import hypot
    sk = sh.sk
    G = sk.G[:1000:4, sk.NT_U + sk.NT_F:]
    d = np.hypot(G[..., 1] - y, G[..., 2] - z)
    i, j = np.unravel_index(d.argmin(), d.shape)
    q = np.array([sk.p[i * 4], sk.t[sk.NT_U + sk.NT_F + j]])
    for _ in range(12):                                 # Newton on (y, z)
        f = sh.pos(q[None])[0][1:] - [y, z]
        if hypot(*f) < 1e-6:
            break
        h = 1e-3
        J = np.stack([(sh.pos((q + d)[None])[0][1:] - sh.pos((q - d)[None])[0][1:]) / (2 * h)
                      for d in (np.array([h, 0]), np.array([0, h]))], 1)
        q = q - np.linalg.lstsq(J, f, rcond=None)[0]
        q[0], q[1] = np.clip(q[0], 1e-3, 1.6), np.clip(q[1], 1.002, 2.0)
    return q


def _chin_step(sh, q, dy, dz):
    p = sh.pos(q[None])[0]
    return chin_pt(sh, p[1] + dy, p[2] + dz)


def notch_line(sh):
    """Edge of the notch in the lip, from the centre line to the lip (p, t)."""
    w0, w1, zt = S.NOTCH
    k = np.linspace(0, 1, 16)
    sk = sh.sk
    zl = float(sk.G[int(np.argmin(np.abs(_edge_y(sk)[:900] - w1))), -1, 2])
    out = [(0.0, None)]
    pts = []
    for q in k:
        y = max(0.012, w1 * q)
        s = np.clip((y - w0) / (w1 - w0), 0, 1)
        z = zt + (zl - zt) * (3 * s * s - 2 * s ** 3)
        pts.append(chin_pt(sh, y, z))
    pts = np.array(pts)
    pts[-1, 1] = 2.0
    del out
    return np.vstack([[(0.0, pts[0, 1])], pts])
