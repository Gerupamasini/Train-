"""駅舎に共通の部品: 段割りの外壁、屋根、ひさし、階段、鉄塔。

外壁は a → b の線に沿って立て、進む向きの右側が外になる（時計と反対まわりにたどると外が右）。
"""
import numpy as np


def facade(m, a, b, rows, lod=0, seam=2.2, line="dark"):
    """外壁。rows: [(下端, 上端, 材質, {out, win: (窓の幅, 段数), frame, inner})]"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = float(np.linalg.norm(b - a))
    d = (b - a) / L
    n = np.array([d[1], -d[0]])                            # 外向き
    P = lambda u, z, o=0.0: np.r_[a + d * u + n * o, z]
    for z0, z1, mat, *opt in rows:
        q = opt[0] if opt else {}
        o = q.get("out", 0.0)
        m.quads(mat, [[P(0, z0, o), P(L, z0, o), P(L, z1, o), P(0, z1, o)]])
        if q.get("inner"):
            m.quads(q["inner"], [[P(L, z0, o - .15), P(0, z0, o - .15), P(0, z1, o - .15), P(L, z1, o - .15)]])
        if o > .05:                                        # 出っ張りの上下
            m.quads(mat, [[P(0, z1, o), P(L, z1, o), P(L, z1, 0), P(0, z1, 0)], [P(0, z0, 0), P(L, z0, 0), P(L, z0, o), P(0, z0, o)]])
        if lod:
            continue
        if q.get("win"):
            w, k = q["win"]
            f = q.get("frame", "alu")
            c = max(1, round(L / w))
            u = np.linspace(0, L, c + 1)
            m.beam(f, [P(v, z0, o + .03) for v in u], [P(v, z1, o + .03) for v in u], .07, .08, up=(*n, 0), caps=False)
            for z in np.linspace(z0, z1, k + 1):
                m.beam(f, P(0, z, o + .03), P(L, z, o + .03), .08, .07, caps=False)
        elif seam and z1 - z0 > .5 and mat not in ("glass", "glassdark"):
            u = np.arange(seam, L - .3, seam)
            if len(u):
                m.beam(line, [P(v, z0, o + .002) for v in u], [P(v, z1, o + .002) for v in u], .02, .012, up=(*n, 0), caps=False)
            m.beam(line, P(0, z0, o + .002), P(L, z0, o + .002), .012, .02, caps=False)


def gable(m, mat, p, eave, ridge, over=.4, wall=None, base=None, t=.18, flip=False):
    """切妻屋根。p: 四隅 (4, 2)（反時計回り。p0→p1 が棟と平行）。"""
    p = np.asarray(p, float)
    if flip:
        p = np.roll(p, -1, 0)
    r0, r1 = (p[0] + p[3]) / 2, (p[1] + p[2]) / 2
    d = (r1 - r0) / np.linalg.norm(r1 - r0)
    w = (p[3] - p[0]) / np.linalg.norm(p[3] - p[0])
    drop = over * (ridge - eave) / (np.linalg.norm(p[3] - p[0]) / 2)
    P = lambda q, z: np.r_[q, z]
    A, B, C, D = p[0] - d * over - w * over, p[1] + d * over - w * over, p[2] + d * over + w * over, p[3] - d * over + w * over
    R0, R1 = r0 - d * over, r1 + d * over
    e = eave - drop
    m.quads(mat, [[P(A, e), P(B, e), P(R1, ridge), P(R0, ridge)], [P(C, e), P(D, e), P(R0, ridge), P(R1, ridge)]])
    m.quads("louvre", [[P(B, e - t), P(A, e - t), P(R0, ridge - t), P(R1, ridge - t)], [P(D, e - t), P(C, e - t), P(R1, ridge - t), P(R0, ridge - t)]])
    m.quads(mat, [[P(A, e - t), P(B, e - t), P(B, e), P(A, e)], [P(C, e - t), P(D, e - t), P(D, e), P(C, e)]])
    for a, r, b, s in ((A, R0, D, 1), (B, R1, C, -1)):
        q = np.array([[P(b, e - t), P(r, ridge - t), P(r, ridge), P(b, e)], [P(r, ridge - t), P(a, e - t), P(a, e), P(r, ridge)]])
        m.quads(mat, q if s > 0 else q[:, ::-1])
    if wall:                                               # 妻の三角
        m.add(wall, [[P(p[1], eave), P(p[2], eave), P(r1, ridge)], [P(p[3], eave), P(p[0], eave), P(r0, ridge)]])


def slab(m, top, p, z0, z1, side=None, bottom=None):
    from shapely.geometry import Polygon
    m.solid(Polygon(p), z0, z1, top, side or top, bottom or side or top)


def posts(m, mat, xy, z0, z1, d):
    xy = np.atleast_2d(np.asarray(xy, float))
    z0, z1 = np.broadcast_to(z0, len(xy)), np.broadcast_to(z1, len(xy))
    m.box(mat, np.c_[xy - d / 2, z0], np.c_[xy + d / 2, z1], "b t")


def pylon(m, x, y, z0, h, yaw=0.0, w=6.5, arms=(.62, .74, .86), lod=0):
    """送電線の鉄塔（白く塗った山形鋼のラチス）。"""
    from lib.civil import Model
    t = Model(m.tile)
    half = lambda z: np.interp(z, [0, h * .55, h], [w / 2, w * .19, w * .07])
    zs = np.r_[np.linspace(0, h * .55, 6 if not lod else 3), np.linspace(h * .55, h, 9 if not lod else 3)[1:]]
    c = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]], float)
    for za, zb in zip(zs, zs[1:]):
        A, B = np.c_[c * half(za), np.full(4, za)], np.c_[c * half(zb), np.full(4, zb)]
        t.beam("white", A, B, .20, .20, caps=False)
        if not lod:
            t.beam("white", A, np.roll(B, -1, 0), .11, .11, caps=False).beam("white", np.roll(A, -1, 0), B, .11, .11, caps=False)
        t.beam("white", B, np.roll(B, -1, 0), .11, .11, caps=False)
    for k in arms:
        z, r = h * k, 3.6
        for s in (-1, 1):
            t.beam("white", [(0, s * half(z), z), (0, s * half(z), z + 1.1)], [(0, s * r, z + .2)] * 2, .1, .1, caps=False)
            t.tube("insul", (0, s * r, z + .2), (0, s * r, z - 1.1), .09, 6)
    m.merge(t, (x, y, z0), yaw)
    return [(x - np.sin(yaw) * s * 3.6, y + np.cos(yaw) * s * 3.6, z0 + h * k - 1.1) for k in arms for s in (-1, 1)]


def wire(m, p, q, sag=2.5, n=10, r=.018):
    u = np.linspace(0, 1, n + 1)[:, None]
    P = np.asarray(p, float) * (1 - u) + np.asarray(q, float) * u
    P[:, 2] -= 4 * sag * u[:, 0] * (1 - u[:, 0])
    m.tube("black", P[:-1], P[1:], r, 3)


def stairs(m, a, b, w, z0, z1, wall="wall", roof=None, h=2.7, lod=0):
    """階段室: a（下）から b（上）へ。壁と屋根は段に沿って斜めに上がる。"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    d = (b - a) / L
    n = np.array([-d[1], d[0]]) * w / 2
    P = lambda q, z: np.r_[q, z]
    for s in (1, -1):
        q = np.array([P(a + n * s, z0 - .3), P(b + n * s, z1 - .8), P(b + n * s, z1 + h), P(a + n * s, z0 + h)])
        m.quads(wall, [q[::-s]]).quads(wall, [q[::s] - np.r_[n * s * .06, 0]])
    m.quads("concrete", [[P(a + n, z0 - .3), P(b + n, z1 - .8), P(b - n, z1 - .8), P(a - n, z0 - .3)]])
    m.quads(roof or wall, [[P(a - n * 1.1, z0 + h), P(b - n * 1.1, z1 + h), P(b + n * 1.1, z1 + h), P(a + n * 1.1, z0 + h)]])
    m.quads("louvre", [[P(a + n * 1.1, z0 + h - .05), P(b + n * 1.1, z1 + h - .05), P(b - n * 1.1, z1 + h - .05), P(a - n * 1.1, z0 + h - .05)]])
    k = 4 if lod else max(4, int((z1 - z0) / .17))
    for i in range(k):
        u = d * L * (i + .5) / k
        z = z0 + (z1 - z0) * (i + 1) / k
        m.obox("concrete2", (*(a + u), z - .1), (L / k, w - .1, .2), np.arctan2(d[1], d[0]), "b y0 y1")


def paving(m, mat, poly, frame, step=2.0, lift=.09):
    """地面に沿った舗装。poly: 局所座標の図形。"""
    from shapely.geometry import box
    from lib.civil import polygons
    x0, y0, x1, y1 = poly.bounds
    z = lambda p: frame.ground(p[:, 0], p[:, 1]) + lift
    for i in np.arange(x0, x1, step):
        for j in np.arange(y0, y1, step):
            for g in polygons(poly.intersection(box(i, j, i + step, j + step))):
                m.poly(mat, [np.array(g.exterior.coords)[:-1]] + [np.array(r.coords)[:-1] for r in g.interiors], z, True)


def lines(m, mat, segs, frame, w=.15, lift=.105, step=2.0):
    """舗装の上の白線。segs: [((x, y), (x, y)), ...]"""
    for a, b in segs:
        a, b = np.asarray(a, float), np.asarray(b, float)
        n = max(1, int(np.linalg.norm(b - a) / step))
        p = a + (b - a) * np.linspace(0, 1, n + 1)[:, None]
        d = (b - a) / np.linalg.norm(b - a)
        s = np.array([-d[1], d[0]]) * w / 2
        l, r = p + s, p - s
        z = frame.ground(p[:, 0], p[:, 1]) + lift
        m.quads(mat, np.stack([np.c_[r[:-1], z[:-1]], np.c_[r[1:], z[1:]], np.c_[l[1:], z[1:]], np.c_[l[:-1], z[:-1]]], 1))
