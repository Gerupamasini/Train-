"""Fittings on the shell: lamps, wipers, snowplough, skirt hardware, roof,
decals, gangway hoods and the closed underside.  Everything is placed on the
parametric skin.  Pieces are Soups for the left half unless noted."""
import math

import numpy as np

import spec as S
import textures as T
from body import headlight_loop
from lib import bl
from mesh import Soup, offset_loop, resample, rrect, unit
from surf import p_of_x

UP, DOWN = np.array([0, 0, 1.0]), np.array([0, 0, -1.0])


def disc(soup, c, n, r, mat, seg=12, h=0.0, dome=0.0):
    """Round head standing h proud of the surface point c with normal n."""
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
    soup.add(np.stack([top[i], top[i + 1], np.repeat(ctr[None], seg, 0)], 1),
             np.stack([nr[i], nr[i + 1], np.repeat(n[None], seg, 0)], 1), None, mat)


def box(soup, c, ax, half, mat, bevel=0.0):
    """Oriented box: centre, 3 axes (rows), half sizes; optional chamfer."""
    c, ax, h = np.asarray(c, float), unit(ax), np.asarray(half, float)
    for i in range(3):
        j, k = (i + 1) % 3, (i + 2) % 3
        for s in (-1, 1):
            o = c + ax[i] * h[i] * s
            u, v = ax[j] * (h[j] - bevel), ax[k] * (h[k] - bevel)
            q = np.array([o - u - v, o + u - v, o + u + v, o - u + v])
            soup.add(q[[[0, 1, 2], [0, 2, 3]]], ax[i] * s, None, mat)
            if bevel > 0:                              # chamfers on the 4 edges with axis j
                for t in (-1, 1):
                    a = c + ax[i] * h[i] * s + ax[k] * (h[k] - bevel) * t
                    b = c + ax[i] * (h[i] - bevel) * s + ax[k] * h[k] * t
                    L = ax[j] * (h[j] - bevel)
                    q = np.array([a - L, a + L, b + L, b - L])
                    soup.add(q[[[0, 1, 2], [0, 2, 3]]], ax[i] * s + ax[k] * t, None, mat)


def tube(soup, pts, r, mat, seg=8, caps=True):
    """Round bar along a polyline; r scalar or per point."""
    p = np.asarray(pts, float)
    r = np.broadcast_to(r, len(p))
    t = unit(np.gradient(p, axis=0))
    a = unit(np.cross(t[0], [0.12, 0.31, 1.0]))
    th = np.linspace(0, 2 * np.pi, seg + 1)
    rows = []
    for i in range(len(p)):
        a = unit(a - t[i] * (a @ t[i]))
        b = np.cross(t[i], a)
        rows.append(np.cos(th)[:, None] * a + np.sin(th)[:, None] * b)
    rows = np.array(rows)
    P = p[:, None] + rows * r[:, None, None]
    for i in range(len(p) - 1):
        for k in range(seg):
            q = P[[i, i + 1, i + 1, i], [k, k, k + 1, k + 1]]
            n = rows[[i, i + 1, i + 1, i], [k, k, k + 1, k + 1]]
            soup.add(q[[[0, 1, 2], [0, 2, 3]]], n[[[0, 1, 2], [0, 2, 3]]], None, mat)
    if caps:
        for i, s in ((0, -1), (-1, 1)):
            soup.add(np.stack([np.repeat(p[i][None], seg, 0), P[i, :-1], P[i, 1:]], 1), t[i] * s, None, mat)


def lathe(soup, c, axis, prof, mat, seg=28, flip=False):
    """Surface of revolution: prof [(r, a)] with a along the axis."""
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
        n = d * n2[0] + w * n2[1]
        soup.quads(c + d * r0 + w * a0, c + d * r1 + w * a1, n, None, mat)


# ---------------------------------------------------------------------------
# nose
# ---------------------------------------------------------------------------

def headlight(sh, soup):
    """Dark housing with two projector lamps in gold bezels and the red tail
    lamp at the rear tip, behind the flush cover."""
    sk = sh.sk
    lo = offset_loop(headlight_loop(0.0), 0.008)
    A = sh.side(lo)
    P, N = sh.pos(A), sh.nor(A)
    inward = unit(np.array([-0.35, -0.80, -0.25]))
    ctr2 = lo.mean(0)
    Q = sh.pos(sh.side(ctr2 + (lo - ctr2) * 0.86)) + inward * 0.16
    n = unit(P.mean(0) - P)
    soup.quads(P - N * 0.005, Q, n, None, "lamp_house", True)
    soup.polygon(Q, -inward, None, "lamp_house")
    fwd = unit(np.array([1.0, 0.10, -0.03]))
    for i, (x, z) in enumerate(S.LAMPS):
        c = sk.side(x, z) - sk.nor(p_of_x(x), sk.t_of_z(x, z)) * 0.085
        c = c - fwd * 0.035
        lathe(soup, c, fwd, [(0.060, -0.10), (0.062, 0.030), (0.0665, 0.036), (0.0665, 0.044), (0.060, 0.046)], "gold")
        lathe(soup, c, fwd, [(0.060, 0.046), (0.054, 0.030), (0.050, -0.005)], "gold", flip=True)
        r = 0.050
        a = np.linspace(0, math.pi / 2, 8)
        lathe(soup, c, fwd, [(r * math.cos(q), -0.005 + 0.026 * math.sin(q)) for q in a], "lens")
        lathe(soup, c, fwd, [(0.072, -0.12), (0.072, -0.02), (0.060, -0.02)], "lens_dark")
        # step reflector plate in front of the lamp, along the housing
        q = c + fwd * 0.11 + inward * 0.055
        box(soup, q, [fwd, np.cross(fwd, inward), -inward], (0.11, 0.030, 0.004), "lens_dark", 0.002)
    # tail lamp
    ln = resample(offset_loop(headlight_loop(0.0, 8), 0.014), 0.03, True)
    ln = np.roll(ln, len(ln) // 2, 0)                  # start at the front tip
    rear = ln[ln[:, 0] < S.TAIL_X]
    B = sh.side(rear)
    soup.polygon(sh.pos(B, -0.030), sh.nor(B).mean(0), None, "tail")
    # screws of the rim
    rim = headlight_loop(0.015, 4)
    L = resample(rim, 0.17, True)
    d = np.linalg.norm(np.diff(np.vstack([L, L[:1]]), axis=0), axis=1)
    acc, last = 0.0, -1.0
    for q, st in zip(L, d):
        if acc - last > 0.135:
            pt = sh.side(q[None])
            disc(soup, sh.pos(pt)[0], sh.nor(pt)[0], 0.006, "bolt", 8, 0.0008)
            last = acc
        acc += st


def wipers(sh, soup):
    """Both wipers (not mirrored: they park the same way they are seen)."""
    sk = sh.sk
    for (x0, y0), (x1, y1) in S.WIPERS:
        def on(q, off, side=0.0):
            x, y = x0 + (x1 - x0) * q, y0 + (y1 - y0) * q
            d = unit(np.array([x1 - x0, y1 - y0]))
            return sk.top(x - d[1] * side, y + d[0] * side, off)
        nrm = unit(on(0, 0.1) - on(0, 0.0))
        # pivot base
        lathe(soup, on(0, 0.0), nrm, [(0.0, 0.050), (0.030, 0.050), (0.040, 0.040), (0.042, 0.0)][::-1], "black_plastic", 18)
        fw = unit(on(0.1, 0.0) - on(0, 0.0))
        box(soup, on(0.0, 0.03), [fw, np.cross(nrm, fw), nrm], (0.062, 0.028, 0.022), "black_plastic", 0.010)
        # two parallel arms, blade
        for s in (0.0, 0.055 if y0 > 0 else -0.055):
            pts = [on(q, 0.045 + 0.045 * math.sin(math.pi * min(q * 1.55, 1.0)), s * (1 - 0.7 * min(q / 0.62, 1))) for q in np.linspace(0, 0.62, 12)]
            tube(soup, pts, np.linspace(0.012, 0.007, 12) if s == 0 else 0.006, "black_plastic", 6)
        q0, q1 = 0.26, 1.0
        mid = [on(q, 0.028) for q in np.linspace(q0, q1, 16)]
        tube(soup, mid, 0.007, "black_plastic", 6)
        k = np.linspace(q0, q1, 16)
        a, b = np.array([on(q, 0.026) for q in k]), np.array([on(q, 0.003) for q in k])
        side = np.cross(fw, nrm)
        for sg in (1, -1):
            soup.quads(a + side * 0.004 * sg, b + side * 0.002 * sg, side * sg, None, "rubber")
        tube(soup, [on(0.62, 0.052), on(0.62, 0.034)], 0.012, "black_plastic", 6)


def plough(sh, soup):
    """V shaped snowplough below and behind the lip."""
    P = np.array(S.PLOUGH)
    z0, z1 = S.PLOUGH_Z
    q = resample(P, 0.12)
    # straight along the flank, a round nose of small radius at the ridge
    bot = np.c_[q, np.full(len(q), z0)]
    top = np.c_[q[:, 0] - 0.05, q[:, 1] * 0.985, np.full(len(q), z1)]
    t = np.gradient(q, axis=0)
    n = unit(np.c_[t[:, 1], -t[:, 0], np.full(len(q), -0.10) * np.linalg.norm(t, axis=1)])
    n[:, :2] *= np.sign(n[:, :1] + 1e-9)
    soup.quads(bot, top, n, None, "plough")
    # lower edge and bottom
    inner = np.c_[q[:, 0] - 0.10, q[:, 1] * 0.90, np.full(len(q), z0)]
    soup.quads(bot, inner, np.repeat(DOWN[None], len(q), 0), None, "plough")
    soup.quads(inner, inner + UP * 0.20, unit(np.c_[-n[:, :2], np.zeros(len(q))]), None, "under_dark")
    # openings of the obstacle deflector: a panel with four holes a side
    xa, xb, za, zb = S.PLOUGH_BOX
    yq = lambda x: np.interp(-x, -P[:, 0], P[:, 1])
    f = lambda x, z, off: np.array([x - 0.05 * (z - z0) / (z1 - z0), float(yq(x)) * (1 - 0.015 * (z - z0) / (z1 - z0)), z]) + nn * off
    d = unit(np.array([xb - xa, float(yq(xb) - yq(xa)), 0.0]))
    nn = unit(np.array([d[1], -d[0], -0.1]))
    nn *= np.sign(nn[0])
    for x in (xa, xb):
        box(soup, f(x, 0.5 * (za + zb) - 0.01, 0.0), [d, nn, UP], (0.003, 0.0015, 0.5 * (zb - za) + 0.03), "gap")
    for k in range(4):
        x = xa + (xb - xa) * (0.14 + 0.24 * k)
        disc(soup, f(x, 0.225, 0.0015), nn, 0.030, "gap", 16)
        lathe(soup, f(x, 0.225, 0.0), nn, [(0.036, 0.0), (0.036, 0.005), (0.030, 0.005)], "plough", 16)


def closed_front(sh, soup):
    """Dark ceiling above the plough, so the shell is closed from below."""
    p = np.linspace(p_of_x(13.12), p_of_x(10.68), 40)
    e = sh.pos(np.stack([p, np.full(len(p), 2.0)], 1))
    e[:, 1] = np.maximum(e[:, 1] - 0.025, 0.0)
    e[:, 2] = np.where(e[:, 1] < 0.42, 0.50, 0.36)
    c = e.copy()
    c[:, 1] = 0.0
    soup.quads(e, c, np.repeat(DOWN[None], len(p), 0), None, "under_dark")


# ---------------------------------------------------------------------------
# sides
# ---------------------------------------------------------------------------

def side_fittings(sh, soup, louvres):
    sk = sh.sk
    # rain gutters over the doors
    for x0, x1, z in ((S.CREW_DOOR[0] - 0.04, S.CREW_DOOR[1] + 0.04, 3.150), (S.DOOR_F[0] - 0.115, S.DOOR_F[1] + 0.115, 3.215),
                      (S.DOOR_R[0] - 0.115, S.DOOR_R[1] + 0.115, 3.215)):
        xs = np.linspace(x0, x1, 9)
        a, b, c, d = (np.array([sk.side(x, z + dz, o) for x in xs]) for dz, o in ((0.009, 0.0), (0.009, 0.014), (-0.009, 0.014), (-0.009, 0.0)))
        n = np.array([sk.nor(p_of_x(x), sk.t_of_z(x, z)) for x in xs])
        soup.quads(a, b, np.repeat(UP[None], 9, 0), None, "handrail")
        soup.quads(b, c, n, None, "handrail")
        soup.quads(c, d, np.repeat(DOWN[None], 9, 0), None, "handrail")
    # handrails of the crew door
    x0, x1, z0, z1, _ = S.CREW_DOOR
    for x in (x0 - 0.050, x1 + 0.048):
        zs = np.linspace(1.430, 2.560, 7)
        pts = [sk.side(x, zs[0], 0.0)] + [sk.side(x, z, 0.034) for z in zs] + [sk.side(x, zs[-1], 0.0)]
        tube(soup, pts, 0.0125, "handrail", 8)
        for z in (1.43, 2.0, 2.56):
            n = sk.nor(p_of_x(x), sk.t_of_z(x, z))
            box(soup, sk.side(x, z, 0.012), [n, [1, 0, 0], np.cross(n, [1, 0, 0])], (0.014, 0.016, 0.016), "handrail", 0.003)
    # window frame and lock of the crew door
    w = S.CREW_WIN
    a = rrect(w[0] - 0.022, w[1] + 0.022, w[2] - 0.022, w[3] + 0.022, w[4] + 0.02, 5)
    b = offset_loop(a, 0.020)
    A, B = sh.side(a), sh.side(b)
    soup.quads(sh.pos(A, -0.0035), sh.pos(B, 0.0025), sh.nor(A), None, "trim", True)
    n = sk.nor(p_of_x(5.60), sk.t_of_z(5.60, 2.06))
    box(soup, sk.side(5.60, 2.06, 0.002), [n, [1, 0, 0], np.cross(n, [1, 0, 0])], (0.004, 0.012, 0.045), "alu", 0.002)
    # emergency handle of the passenger doors
    for d in (S.DOOR_F, S.DOOR_R):
        x = d[1] - 0.075
        n = sk.nor(p_of_x(x), sk.t_of_z(x, 1.62))
        box(soup, sk.side(x, 1.62, -0.018), [n, [1, 0, 0], np.cross(n, [1, 0, 0])], (0.003, 0.007, 0.055), "text_black", 0.001)
    # screws of the hatches
    for x0, x1 in ((-9.66, -9.27), (3.30, 3.66)):
        for x in (x0 + 0.03, x1 - 0.03):
            for z in (1.365, 1.525):
                disc(soup, sk.side(x, z), [0, 1, 0], 0.013, "bolt", 10, 0.002, 0.002)
    # side lamp
    c = sk.side(-3.03, 3.085)
    n = sk.nor(p_of_x(-3.03), sk.t_of_z(-3.03, 3.085))
    box(soup, c, [n, [1, 0, 0], np.cross(n, [1, 0, 0])], (0.018, 0.075, 0.030), "handrail", 0.006)
    box(soup, c + n * 0.016, [n, [1, 0, 0], np.cross(n, [1, 0, 0])], (0.008, 0.050, 0.018), "tail", 0.004)
    # bolts of the skirt: along the groove and the lower edge
    seams = sorted([S.GROOVE_X[0], S.GROOVE_X[1]] + list(S.SEAMS_X))
    out = lambda x: not any(a[0] - 0.06 < x < a[3] + 0.06 for a in (S.ARCH_F, S.ARCH_R))
    for a, b in zip(seams[:-1], seams[1:]):
        n = max(1, int(round((b - a) / 0.40)))
        for i in range(n + 1):
            x = a + 0.045 + (b - a - 0.09) * i / n
            for z in (S.Z_GROOVE + 0.022, S.Z_SKIRT + 0.045):
                if z < 0.5 and not out(x):
                    continue
                p, t = p_of_x(x), sk.t_of_z(x, z)
                disc(soup, sk.pos(p, t), sk.nor(p, t), 0.0135, "gasket", 10, 0.0)
                disc(soup, sk.pos(p, t), sk.nor(p, t), 0.0105, "bolt", 6, 0.004)
    for x in (S.ARCH_R[0] - 0.05, S.ARCH_R[3] + 0.05, S.ARCH_F[0] - 0.05):
        for z in (0.36, 0.52, 0.68):
            p, t = p_of_x(x), sk.t_of_z(x, z)
            disc(soup, sk.pos(p, t), sk.nor(p, t), 0.0135, "gasket", 10, 0.0)
            disc(soup, sk.pos(p, t), sk.nor(p, t), 0.0105, "bolt", 6, 0.004)
    # louvre blades
    for x0, x1, z0, z1 in louvres:
        cols = np.linspace(x0, x1, 5)
        n = 13
        for ca, cb in zip(cols[:-1], cols[1:]):
            for i in range(n):
                zt = z1 - (z1 - z0) * (i + 0.12) / n
                zb = zt - (z1 - z0) / n * 0.80
                q = np.array([sk.side(ca + 0.006, zt, -0.020), sk.side(cb - 0.006, zt, -0.020), sk.side(cb - 0.006, zb, -0.003), sk.side(ca + 0.006, zb, -0.003)])
                soup.add(q[[[0, 1, 2], [0, 2, 3]]], np.array([0, 0.8, 0.6]), None, "plough")
        for c in cols[1:-1]:
            a, b = sk.side(c, z0, -0.001), sk.side(c, z1, -0.001)
            box(soup, 0.5 * (a + b), [[1, 0, 0], [0, 1, 0], unit(b - a)], (0.006, 0.004, 0.5 * np.linalg.norm(b - a)), "plough")
    # yaw damper covers
    hb, ht, z0, z1, dep = S.YAW_COVER
    for bx in (S.BOGIE_X, -S.BOGIE_X):
        out4 = [(-hb, z0), (hb, z0), (ht, z1), (-ht, z1)]
        base = np.array([sk.side(bx + x, z, -0.004) for x, z in out4])
        fr = [(-hb + 0.055, z0), (hb - 0.055, z0), (ht - 0.030, z1 - 0.045), (-ht + 0.030, z1 - 0.045)]
        front = np.array([sk.side(bx + x, z, 0.0) + np.array([0, dep, 0]) for x, z in fr])
        soup.polygon(front, [0, 1, 0.05], None, "white")
        for i in range(4):
            j = (i + 1) % 4
            q = np.array([base[i], base[j], front[j], front[i]])
            nn = unit(np.cross(q[1] - q[0], q[3] - q[0]))
            nn = nn if nn @ (q.mean(0) - base.mean(0)) > 0 else -nn
            soup.add(q[[[0, 1, 2], [0, 2, 3]]], nn, None, "white")


def roof(sh, soup):
    """Roof fittings; full width pieces (not mirrored)."""
    sk = sh.sk
    # voltage detection antenna: raked fin, thinner towards the top
    f = np.array(S.ROOF_FIN)
    th = lambda z: 0.030 - 0.018 * (z - 3.55) / 0.36
    L = np.array([(x, th(z), z) for x, z in f])
    R = L * [1, -1, 1]
    soup.polygon(L, [0, 1, 0.05], None, "insulator")
    soup.polygon(R, [0, -1, 0.05], None, "insulator")
    soup.quads(L, R, None, None, "insulator", True)
    box(soup, (-11.27, 0, 3.655), np.eye(3), (0.33, 0.075, 0.012), "alu", 0.005)
    # non-slip pad near the front
    x0, x1, yb = S.ROOF_PAD
    xs, ys = np.linspace(x0, x1, 4), np.linspace(-yb, yb, 9)
    for a, b in zip(xs[:-1], xs[1:]):
        soup.quads(np.array([sk.top(a, y, 0.004) for y in ys]), np.array([sk.top(b, y, 0.004) for y in ys]), np.array([sk.nor(p_of_x(a), sk.t_of_y(a, abs(y))) * [1, np.sign(y) or 1, 1] for y in ys]), None, "roof_pad")


# ---------------------------------------------------------------------------
# decals
# ---------------------------------------------------------------------------

def decal(sh, soup, name, x_left, z_top, w, h, side, off=0.0012, nx=8, nz=6, roof=False):
    """Rectangle of the atlas on the flank.  side +1 / -1; x_left is the X of
    the edge that is on the left when looking at that side."""
    sk = sh.sk
    u0, v0, u1, v1 = T.rect_uv(name)
    dirx = -1.0 if side > 0 else 1.0
    a = np.linspace(0, 1, nx + 1)
    b = np.linspace(0, 1, nz + 1)
    G = np.empty((nx + 1, nz + 1, 3))
    N = np.empty_like(G)
    UV = np.empty((nx + 1, nz + 1, 2))
    for i, q in enumerate(a):
        x = x_left + dirx * w * q
        for j, r in enumerate(b):
            if roof:
                y = z_top + h * r
                p, t = p_of_x(x), sk.t_of_y(x, y)
            else:
                p, t = p_of_x(x), sk.t_of_z(x, z_top - h * r)
            n = sk.nor(p, t)
            G[i, j] = sk.pos(p, t) + n * off
            N[i, j] = n
            UV[i, j] = (u0 + (u1 - u0) * q, v1 - (v1 - v0) * r)
    if side < 0:
        G[..., 1] *= -1
        N[..., 1] *= -1
    i, j = np.meshgrid(np.arange(nx), np.arange(nz), indexing="ij")
    i, j = i.ravel(), j.ravel()
    for tri in (((0, 0), (1, 0), (1, 1)), ((0, 0), (1, 1), (0, 1))):
        ix = [(i + a_, j + b_) for a_, b_ in tri]
        soup.add(np.stack([G[k] for k in ix], 1), np.stack([N[k] for k in ix], 1), np.stack([UV[k] for k in ix], 1), "mark")


def decals(sh, soup):
    for side in (1, -1):
        m = side > 0
        w, h = T.RECT["emblem"][2] / T.SCALE * T.EMB_M, T.RECT["emblem"][3] / T.SCALE * T.EMB_M
        # the artwork is the same on both sides, so it points to the nose on the right side only
        x = -10.07 if m else -11.136 - 2.0 * T.EMB_M
        decal(sh, soup, "emblem", x, 3.068 + 7.0 * T.EMB_M, w, h, side, nx=6, nz=10)
        k = 0.52 / 700
        xl = 2.47 if m else 1.95
        decal(sh, soup, "number", xl, 1.300, 900 * k, 130 * k, side, nx=1, nz=1)
        k = 0.120 / 130
        for xc in (-8.015, 3.82):
            decal(sh, soup, "car1", xc - side * -0.5 * 300 * k, 3.020, 300 * k, 130 * k, side, nx=1, nz=2)
        k = 0.115 / 130
        at = lambda xc, w_: xc + side * 0.5 * w_
        decal(sh, soup, "crew", at(5.852, 90 * k), 2.265, 90 * k, 130 * k, side, off=-0.0028, nx=1, nz=1)
        k = 0.150 / 260
        decal(sh, soup, "plate_a", at(5.690, 220 * k), 2.175, 220 * k, 260 * k, side, off=-0.0028, nx=1, nz=1)
        decal(sh, soup, "plate_b", at(5.690, 220 * k), 1.890, 220 * k, 260 * k, side, off=-0.0028, nx=1, nz=1)
        decal(sh, soup, "brake", at(0.645, 0.34), 0.715, 0.34, 0.34 / 6, side, nx=1, nz=1)
        for xc in (-5.27, -4.95):
            decal(sh, soup, "jack", at(xc, 0.06), 1.43, 0.06, 0.055, side, nx=1, nz=1)
        decal(sh, soup, "roof1", at(-11.80, 0.26), 0.78, 0.26, 0.26, side, off=0.002, nx=2, nz=4, roof=True)


# ---------------------------------------------------------------------------
# underside, car end
# ---------------------------------------------------------------------------

def belly(sh, soup, arches):
    """Flat covers under the car, wheel houses above the bogies."""
    sk = sh.sk
    zc = S.Z_SKIRT + 0.010
    edge = lambda x: float(np.interp(p_of_x(x), sk.p, sk.G[:, -1, 1])) - 0.028
    for x0, x1 in ((S.X_END, S.ARCH_R[0]), (S.ARCH_R[3], S.ARCH_F[0])):
        xs = np.linspace(x0, x1, 2 + int((x1 - x0) / 1.2))
        e = np.array([(x, edge(x), zc) for x in xs])
        soup.quads(e, e * [1, 0, 1], np.repeat(DOWN[None], len(xs), 0), None, "under")
        for x in xs[1:-1]:
            box(soup, (x, 0.75, zc - 0.002), np.eye(3), (0.004, 0.80, 0.002), "gap")
    ztop = 1.02
    for a, ln in zip((S.ARCH_F, S.ARCH_R), arches):
        xs = np.linspace(a[0], a[3], 30)
        xi = np.array([np.clip(x, a[0], a[3]) for x in xs])
        inner = lambda x, z: sk.side(x, z, -0.032)
        top = np.array([inner(x, ztop) for x in xi])
        low = np.array([inner(x, max(float(np.interp(x, ln[:, 0], ln[:, 1])), 0.13)) for x in xi])
        soup.quads(top, low, np.repeat(np.array([[0, -1.0, 0]]), len(xs), 0), None, "under_dark")
        soup.quads(top, top * [1, 0, 1], np.repeat(DOWN[None], len(xs), 0), None, "under_dark")
        for x, s in ((a[0], 1.0), (a[3], -1.0)):
            zs = np.linspace(ztop, max(0.13, ln[0 if s > 0 else -1, 1]), 6)
            col = np.array([inner(x, z) for z in zs])
            soup.quads(col, col * [1, 0, 1], np.repeat(np.array([[s, 0, 0]]), 6, 0), None, "under")


def car_end(sh, soup):
    """End wall, passage opening, side folding hoods (left half)."""
    sk = sh.sk
    x = S.X_END
    j = np.arange(0, len(sk.t), 6)
    out = sk.G[-1, j]
    out = out[out[:, 2] > S.Z_SKIRT - 1e-6].copy()
    out[:, 0] = x
    hw, zt, zb = 0.44, 3.24, S.ZF
    hole = [(x, 0.0, zt), (x, hw - 0.10, zt), (x, hw - 0.03, zt - 0.03), (x, hw, zt - 0.10), (x, hw, zb), (x, 0.0, zb)]
    poly = np.vstack([out, [(x, 0.0, out[-1, 2])], np.array(hole)[::-1]])
    soup.polygon(poly, [-1, 0, 0], None, "end_white")
    # passage walls
    h = np.array(hole[:-1])
    n = unit(np.array([(0, 0, -1), (0, -0.3, -1), (0, -1, -1), (0, -1, -0.3), (0, -1, 0)], float))
    soup.quads(h, h + [0.35, 0, 0], n, None, "end_white")
    # inner gangway bellows
    for k in range(5):
        x1 = x - 0.03 * k
        r0, r1 = 0.02 + 0.09, 0.02
        a = np.array([(x1, 0.0, zt + r1), (x1, hw + r1 - 0.09, zt + r1), (x1, hw + r1, zt + r1 - 0.09), (x1, hw + r1, zb - 0.06), (x1, 0.0, zb - 0.06)])
        cc = np.array([x1, 0.0, 0.5 * (zt + zb)])
        b = cc + (a - cc) * [1, 1 + r0 / hw, 1 + r0 / 1.0]
        b[:, 0] = x1 - 0.015
        c = a.copy()
        c[:, 0] = x1 - 0.03
        soup.quads(a, b, [0.6, 0.6, 0.4], None, "hood")
        soup.quads(b, c, [-0.9, 0.3, 0.2], None, "hood")
    a = np.array([(x - 0.15, 0.0, zt), (x - 0.15, hw - 0.09, zt), (x - 0.15, hw, zt - 0.09), (x - 0.15, hw, zb - 0.02), (x - 0.15, 0.0, zb - 0.02)])
    b = np.array([(x - 0.15, 0.0, zt + 0.07), (x - 0.15, hw - 0.05, zt + 0.07), (x - 0.15, hw + 0.06, zt - 0.05), (x - 0.15, hw + 0.06, zb - 0.08), (x - 0.15, 0.0, zb - 0.08)])
    soup.quads(a, b, [-1, 0, 0], None, "hood_frame")
    soup.quads(b, b + [0.03, 0, 0], unit(np.array([(0, 0, 1), (0, 0.3, 1), (0, 1, 0.3), (0, 1, 0), (0, 0, -1.0)])), None, "hood_frame")
    soup.quads(a, a + [0.15, 0, 0], unit(np.array([(0, 0, -1), (0, -0.3, -1), (0, -1, -0.3), (0, -1, 0), (0, 0, 1.0)])), None, "hood")
    # outer side folding hood: continues the flank from z .95 to the shoulder
    jj = [k for k in range(0, len(sk.t), 4) if 0.95 < sk.G[-1, k, 2] < 3.42 and sk.G[-1, k, 1] > 1.2]
    P, N = sk.G[-1, jj] - sk.N[-1, jj] * 0.010, sk.N[-1, jj]
    P = P.copy()
    P[:, 0] = x
    D = np.array([-1.0, 0, 0])
    w = S.X_END - S.X_HOOD
    soup.quads(P, P + D * 0.085, N, None, "end_white")
    soup.quads(P + D * 0.085, P + D * 0.085 - N * 0.03, np.repeat(D[None], len(P), 0), None, "end_white")
    a0 = P + D * 0.085 - N * 0.018
    m = 4
    for k in range(m):                                   # soft folds
        b0 = P + D * (0.085 + (w - 0.095) * (k + 0.5) / m) - N * 0.002
        c0 = P + D * (0.085 + (w - 0.095) * (k + 1.0) / m) - N * 0.018
        soup.quads(a0, b0, unit(N + D * -0.35), None, "hood_side")
        soup.quads(b0, c0, unit(N + D * 0.35), None, "hood_side")
        a0 = c0
    f0 = P + D * (w - 0.010) - N * 0.004
    soup.quads(a0, f0, N, None, "hood_side")
    soup.quads(f0, f0 - N * 0.13, np.repeat(D[None], len(P), 0), None, "hood_side")
    soup.quads(P - N * 0.13, f0 - N * 0.13, -N, None, "hood_side")
    for i, s in ((0, UP), (-1, DOWN)):
        q = np.array([P[i], f0[i], f0[i] - N[i] * 0.13, P[i] - N[i] * 0.13])
        soup.add(q[[[0, 1, 2], [0, 2, 3]]], s, None, "hood_side")
    # coupler, jumpers
    box(soup, (x - 0.06, 0.62, 1.02), np.eye(3), (0.06, 0.09, 0.09), "under", 0.01)
    tube(soup, [(x - 0.10, 0.62, 0.97), (x - 0.15, 0.62, 0.80), (x - 0.17, 0.61, 0.66), (x - 0.19, 0.60, 0.60)], 0.030, "rubber", 10)
    tube(soup, [(x - 0.08, 0.80, 1.02), (x - 0.14, 0.81, 0.86), (x - 0.18, 0.80, 0.74)], 0.022, "rubber", 8)


def coupler(coll, M):
    """Tight-lock coupler of the car end (full, not mirrored)."""
    x = S.X_END
    return [bl.box_minmax("shank", coll, (x - 0.02, -0.09, 0.90), (x + 0.5, 0.09, 1.08), M["steel_dark"], 0.01),
            bl.box_minmax("head", coll, (x - 0.20, -0.17, 0.83), (x - 0.02, 0.17, 1.15), M["steel_dark"], 0.025),
            bl.cyl("cone", coll, 0.055, 0.10, (x - 0.24, 0.085, 0.99), "X", 20, M["steel_dark"], bevel=0.02),
            bl.cyl("air", coll, 0.030, 0.05, (x - 0.215, 0.0, 1.10), "X", 14, M["rubber"], bevel=0.005)]


def build(sh, res):
    half, full = Soup(), Soup()
    headlight(sh, half)
    plough(sh, half)
    closed_front(sh, half)
    side_fittings(sh, half, res["louvres"])
    belly(sh, half, res["arches"])
    car_end(sh, half)
    wipers(sh, full)
    roof(sh, full)
    dec = Soup()
    decals(sh, dec)
    return half, full, dec

