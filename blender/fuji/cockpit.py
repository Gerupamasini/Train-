"""Cockpit of the Fuji (bunko vol. 3 cover): instead of the H8K2's stepped
canopy standing on a flight deck, the nose top runs in one smooth line from
the bow cap up to the cabin roof, and the windscreen is a band of flush panes
wrapped round it (fspec.COCKPIT).

install()     hull top line <- profile(); hull deck / cabin branch off (plain
              roof sections all along); denser loft stations round the
              windscreen
roof coords   (s, t): station s, arc length t over the roof from the top
              centre line (+ port, - starboard); roof_point(s, t, off)
windscreen()  panes as (s, t) outlines: cut through the skin into the flight
              deck (game, with glass a little under the skin) or recessed
              (print); the frames are the skin left between them
cavity()      flight-deck cavity (game): the hull section inset by the skin
interior()    seats, columns, instrument panel and glare shield, engineer /
              navigator stations, rear bulkhead
"""
import math

import numpy as np
from mathutils import Vector

import spec as S
import hull as H
import glazing as G
import interior as I
import mk
from geom import P
from lib import bl
import fspec as F

CK = F.COCKPIT
_ORIG = {}


# ---------------------------------------------------------------------------
# nose top line
# ---------------------------------------------------------------------------

def _hermite(knots):
    ss = np.array([k[0] for k in knots], float)
    zz = np.array([k[1] for k in knots], float)
    mm = np.array([k[2] for k in knots], float)

    def f(s):
        s = np.asarray(s, float)
        i = np.clip(np.searchsorted(ss, s) - 1, 0, len(ss) - 2)
        h = ss[i + 1] - ss[i]
        t = (s - ss[i]) / h
        return ((2 * t ** 3 - 3 * t ** 2 + 1) * zz[i] + (t ** 3 - 2 * t ** 2 + t) * h * mm[i] +
                (3 * t ** 2 - 2 * t ** 3) * zz[i + 1] + (t ** 3 - t ** 2) * h * mm[i + 1])
    return f


def profile(top0):
    """New hull top line from the H8K2 one (top0): the Hermite of
    COCKPIT['top'] from the cap ring to the last knot, top0 behind it."""
    kn = list(CK["top"])
    s1 = kn[-1][0]
    kn[-1] = (s1, top0(s1), (top0(s1 + 0.01) - top0(s1 - 0.01)) / 0.02)
    f = _hermite(kn)
    a = kn[0][0]

    def top(s):
        if np.ndim(s) == 0:
            return float(f(s)) if a <= s <= s1 else top0(s)
        s = np.asarray(s, float)
        return np.where((s >= a) & (s <= s1), f(s), top0(s))
    return top


def _stations():
    st, aft, tail = _ORIG["stations"]()
    sr = S.CANOPY["s_rear"]
    a, b = 2.5, 5.8
    st = [s for s in st if not (a - 0.02 < s < b + 0.02) and abs(s - sr) > 0.03 and abs(s - sr + 0.004) > 0.03]
    st += list(np.arange(a, b + 1e-9, 0.04))
    return sorted(st), aft, tail


def install():
    """Patch the H8K2 hull for the Fuji cockpit (idempotent)."""
    _ORIG.setdefault("TOP", S.TOP)
    _ORIG.setdefault("stations", H.stations)
    S.TOP = profile(_ORIG["TOP"])
    H.S_DECK0 = 1e9                   # no flight deck: plain roof sections
    H.stations = _stations
    G._cache.clear()
    H._ring_w.clear()
    _GRID.clear()


# ---------------------------------------------------------------------------
# roof coordinates (s, t)
# ---------------------------------------------------------------------------

_GRID = {}
GS = (2.0, 7.6, 0.01)            # s grid
GT = (0.0, 3.0, 0.005)           # t grid


def _grid():
    if not _GRID:
        ss = np.arange(GS[0], GS[1] + 1e-9, GS[2])
        tt = np.arange(GT[0], GT[1] + 1e-9, GT[2])
        Y = np.zeros((len(ss), len(tt)))
        Z = np.zeros_like(Y)
        for i, s in enumerate(ss):
            h = np.array(H.half_section(H.params(float(s)), 20, 60, 160))[::-1]     # top centre first
            L = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(h, axis=0), axis=1))])
            Y[i] = np.interp(tt, L, h[:, 0])
            Z[i] = np.interp(tt, L, h[:, 1])
        _GRID.update(ss=ss, tt=tt, Y=Y, Z=Z)
    return _GRID


def roof_yz(s, t):
    """(y, z) of the roof at (s, t), vectorised; t < 0 on the starboard side."""
    g = _grid()
    s = np.asarray(s, float)
    t = np.asarray(t, float)
    fi = np.clip((s - GS[0]) / GS[2], 0, len(g["ss"]) - 1.001)
    fj = np.clip(np.abs(t) / GT[2], 0, len(g["tt"]) - 1.001)
    i, j = fi.astype(int), fj.astype(int)
    a, b = fi - i, fj - j
    out = []
    for A in (g["Y"], g["Z"]):
        out.append((1 - a) * (1 - b) * A[i, j] + a * (1 - b) * A[i + 1, j] +
                   (1 - a) * b * A[i, j + 1] + a * b * A[i + 1, j + 1])
    return np.sign(t + 1e-12) * out[0], out[1]


def roof_point(s, t, off=0.0):
    """(s, y, z) of the roof at (s, t), moved by off along the outward normal."""
    y, z = roof_yz(s, t)
    p = np.array([s, float(y), float(z)])
    if off:
        d = 0.02
        ps = np.array([2 * d, *(np.array(roof_yz(s + d, t)) - np.array(roof_yz(s - d, t)))])
        pt = np.array([0.0, *(np.array(roof_yz(s, t + d)) - np.array(roof_yz(s, t - d)))])
        n = np.cross(ps, pt)
        n /= np.linalg.norm(n)
        p = p + n * off
    return p


def roof_mapper(s, t, off):
    return P(*roof_point(s, t, off))


# ---------------------------------------------------------------------------
# windscreen
# ---------------------------------------------------------------------------

def sill(t):
    return CK["sill"][0] + CK["sill"][1] * np.asarray(t) ** 2


def head(t):
    return CK["head"][0] + CK["head"][1] * np.asarray(t) ** 2


def _post_t(k, s):
    """t of frame centre line k at station s (leaning: dt/ds)."""
    return CK["posts"][k] + CK["lean"][k] * (s - CK["sill"][0])


def pane_outlines():
    """[(name, outline in (s, t))] for the port half (k = 0.. from the centre)."""
    posts, wd = CK["posts"], CK["post_w"]
    out = []
    for k in range(len(posts) - 1):
        # pane between frame lines k and k+1; edges: t of the inner / outer
        # frame side as a function of s
        def ta(s, k=k):
            return _post_t(k, s) + 0.5 * wd[k]

        def tb(s, k=k):
            return _post_t(k + 1, s) - 0.5 * wd[k + 1]

        def edge_s(fn_t, s_of_t, s0):
            s = s0                       # solve s = s_of_t(fn_t(s))
            for _ in range(30):
                s = float(s_of_t(fn_t(s)))
            return s
        sa0, sb0 = edge_s(ta, sill, CK["sill"][0]), edge_s(tb, sill, CK["sill"][0])
        sa1, sb1 = edge_s(ta, head, CK["head"][0]), edge_s(tb, head, CK["head"][0])
        n = 10
        pts = []
        for u in np.linspace(0, 1, n):                       # bottom edge, inner -> outer
            t = (1 - u) * ta(sa0) + u * tb(sb0)
            pts.append((float(sill(t)), float(t)))
        for u in np.linspace(0, 1, 5)[1:-1]:                 # outer side, up
            s = (1 - u) * sb0 + u * sb1
            pts.append((s, tb(s)))
        for u in np.linspace(0, 1, n):                       # top edge, outer -> inner
            t = (1 - u) * tb(sb1) + u * ta(sa1)
            pts.append((float(head(t)), float(t)))
        for u in np.linspace(0, 1, 5)[1:-1]:                 # inner side, down
            s = (1 - u) * sa1 + u * sa0
            pts.append((s, ta(s)))
        out.append((f"Windscreen_{k}", _round(pts, CK["corner_r"])))
    return out


def _round(pts, r):
    """Fillet only the four real corners of a pane outline (the others are
    points along curved edges)."""
    a = [np.asarray(p, float) for p in pts]
    m = len(a)
    out = []
    for i in range(m):
        p0, p1, p2 = a[i - 1], a[i], a[(i + 1) % m]
        u, v = p0 - p1, p2 - p1
        lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        u, v = u / lu, v / lv
        ang = math.acos(max(-1.0, min(1.0, float(u @ v))))
        if ang > math.radians(150):
            out.append((float(p1[0]), float(p1[1])))
            continue
        d = min(r / math.tan(ang / 2), 0.45 * lu, 0.45 * lv)
        q0, q2 = p1 + u * d, p1 + v * d
        for k in range(7):
            tt = k / 6
            q = (1 - tt) ** 2 * q0 + 2 * tt * (1 - tt) * p1 + tt * tt * q2
            out.append((float(q[0]), float(q[1])))
    return out


def windscreen(coll, mats, game=True):
    """(cutters, glass objects) for the windscreen band, both halves."""
    cutters, glass = [], []
    depth = CK["skin"] + 0.08 if game else 0.025
    for nm, ol in pane_outlines():
        for sx, sg in (("L", 1), ("R", -1)):
            o = [(s, sg * t) for (s, t) in ol]
            if sg < 0:
                o = o[::-1]
            cutters.append(G.opening_cutter(f"cut_{nm}_{sx}", coll, o, roof_mapper, depth,
                                            mat_bottom=mats["interior"]))
            if game:
                glass.append(G.glass_patch(f"{nm}_{sx}_Glass", coll, o, roof_mapper, 0.010, mats["glass"]))
    return cutters, glass


def glare_mask(s, y, z):
    """Anti-glare panel on the nose deck ahead of the windscreen (vectorised,
    hull-local coordinates; for the paint)."""
    g = CK["glare"]
    s1 = sill(0.0)
    u = np.clip((s - g["s0"]) / (s1 - g["s0"]), 0.0, 1.0)
    w = g["w0"] + (g["w1"] - g["w0"]) * u
    return (s >= g["s0"]) & (s <= sill(np.minimum(np.abs(y), w)) + 0.004) & (np.abs(y) <= w) & (z > 3.4)


# ---------------------------------------------------------------------------
# flight deck (game)
# ---------------------------------------------------------------------------

def cavity_half(s, z_floor, skin):
    """Port half of the flight-deck section at s: the hull section inset by
    the skin, from the floor up."""
    pr = dict(H.params(s))
    pr["bc"] -= skin
    pr["bs"] -= skin
    pr["zs"] -= skin * 0.5
    pr["zt"] -= skin / math.cos(math.atan((S.TOP(s + 0.01) - S.TOP(s - 0.01)) / 0.02))
    h = H.half_section(pr, 10, 20, 24)
    h = [(y, max(z, z_floor)) for (y, z) in h if z >= z_floor - 0.3]
    h = [(0.0, z_floor)] + [p for p in h if p[1] > z_floor + 1e-3]
    h[-1] = (0.0, h[-1][1])
    return h


def cavity(coll):
    s0, s1 = CK["cavity"]
    zf, sk = CK["floor"], CK["skin"]
    ss = np.arange(s0, s1 + 1e-9, 0.05)
    rings = [cavity_half(float(s), zf, sk) for s in ss]
    L = max(len(r) for r in rings)
    rings = [[tuple(x) for x in H.resample(r, L)] for r in rings]
    rs = [[P(s, y, z) for (y, z) in h] + [P(s, -y, z) for (y, z) in reversed(h[1:-1])] for s, h in zip(ss, rings)]
    return mk.solid_loft("cut_cockpit", coll, rs, None, "flat", "flat", smooth=None)


def interior(coll, mats):
    zf = CK["floor"]
    s0, s1 = CK["cavity"]
    sp, sp_ = CK["seat"], CK["panel"]
    objs = [bl.box("Cockpit_Floor", coll, (2.1, s1 - s0 - 0.5, 0.04), P(0.5 * (s0 + 0.4 + s1), 0, zf + 0.02),
                   mats["cockpit"])]
    for nm, y in (("Seat_Captain", 0.50), ("Seat_CoPilot", -0.50)):
        objs += I.seat(nm, coll, sp, y, mats)
        sc = sp - 0.42
        objs.append(mk.tube(nm.replace("Seat", "Column"), coll,
                            [P(sc, y, zf), P(sc + 0.03, y, zf + 0.50), P(sc - 0.03, y, zf + 0.76)],
                            0.03, mats["dark"], seg=10))
        objs.append(mk.tube(nm.replace("Seat", "Yoke"), coll,
                            [P(sc - 0.05, y - 0.17, zf + 0.83), P(sc - 0.03, y - 0.12, zf + 0.79),
                             P(sc - 0.03, y + 0.12, zf + 0.79), P(sc - 0.05, y + 0.17, zf + 0.83)],
                            0.018, mats["dark"], seg=8))
    # instrument panel under the sight line over the sill, glare shield on top
    zp = zf + 0.80
    objs.append(bl.box("Cockpit_InstrumentPanel", coll, (1.7, 0.05, 0.38), P(sp_, 0, zp), mats["dark"], bevel=0.01))
    for i in range(14):
        col, row = i % 7, i // 7
        objs.append(mk.revolve_profile(f"Cockpit_Gauge{i:02d}", coll, [(0, 0), (0, 0.045), (0.015, 0.045), (0.015, 0)],
                                       P(sp_ - 0.03, -0.66 + col * 0.22, zp + 0.08 - row * 0.16), Vector((0, -1, 0)),
                                       mats["gauge"], seg=16))
    objs.append(bl.box("Cockpit_GlareShield", coll, (1.5, 0.24, 0.04), P(sp_ - 0.06, 0, zp + 0.21),
                       mats["dark"], bevel=0.01))
    objs.append(bl.box("Cockpit_Throttles", coll, (0.22, 0.45, 0.55), P(sp - 0.27, 0, zf + 0.32),
                       mats["cockpit"], bevel=0.02))
    se = CK["engineer"]
    objs.append(bl.box("Cockpit_EngineerPanel", coll, (0.06, 0.9, 0.7), P(se + 0.40, -0.55, zf + 0.95),
                       mats["dark"], bevel=0.01))
    objs.append(bl.box("Cockpit_NavTable", coll, (0.7, 0.9, 0.04), P(se + 0.25, 0.62, zf + 0.75),
                       mats["cockpit"], bevel=0.01))
    objs += I.seat("Seat_Engineer", coll, se, -0.55, mats)
    sb = s1 - 0.04
    h = cavity_half(sb, zf, CK["skin"] + 0.005)
    ring = [(y, z) for (y, z) in h] + [(-y, z) for (y, z) in reversed(h[1:-1])]
    objs.append(bl.prism("Cockpit_RearBulkhead", coll, ring, "XZ", sb - 10 - 0.02, sb - 10 + 0.02,
                         mats["cockpit"]))
    return objs


def dome_gun(coll, mats):
    """Gun standing straight up out of the astrodome (cover)."""
    A = S.ASTRODOME
    g = CK["dome_gun"]
    c = P(A["s"], 0.0, S.TOP(A["s"]) - 0.045 + g["base"])
    return G.gun("Astrodome_Gun", coll, c, Vector((0, 0, 1)), g["length"], mats)
