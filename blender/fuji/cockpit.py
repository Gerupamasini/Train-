"""Cockpit of the Fuji after the Hughes H-4 Hercules: a flight-deck house
standing on the hull top as a separate part ('Cockpit'; fspec.COCKPIT).

The H-4 (Evergreen museum photos): a long, low house on the forebody top,
its flat sides set in from the hull sides, the roof flat across and rounded
at the edges, running back to the wing; at its front a cab with a raked
windscreen, V-shaped in plan (centre post, a front pane and a corner pane
each side, the corner panes swept back to the walls), a short cowl sloping
down into the bow dome below it, side panes on the walls behind the corner
panes, then groups of windows along the house sides wrapping over the roof
edge; a loop-aerial plate on the cab roof.

house       box (walls, rounded roof, parallel to the hull top line; a rear
            fairing sinking into the hull top before the wing) intersected
            with the cab front (a polyhedron: cowl and windscreen planes,
            swept back in plan), minus the hull: the part stands on the hull
            roof, its bottom face the hull skin
cavity()    flight deck (game): the house inset by the skin, from the floor
            up; it also opens the hull roof under the house
windows     windscreen panes on the cab facets in (y, z), side panes on the
            walls in (s, z), house windows in (s, t) round the house section
            (t: arc length from the top of the wall, - over the roof edge)
interior()  floor, pilots' seats, columns, instrument panel, engineer /
            navigator / radio stations, rear bulkhead
"""
import math

import numpy as np
from mathutils import Vector

import spec as S
import glazing as G
import interior as I
import mk
from geom import P
from lib import bl
import fspec as F

CK = F.COCKPIT
_HULL_TOP = []          # S.TOP of the hull while on_roof() replaces it


def hull_top(s):
    """Hull top line (also inside on_roof())."""
    return float((_HULL_TOP[-1] if _HULL_TOP else S.TOP)(s))


def _smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# ---------------------------------------------------------------------------
# shape
# ---------------------------------------------------------------------------

def sweep(ay):
    """Aft offset of the cab front at half-width |y| (V plan: front panes to
    y1, corner panes from there to the walls and on)."""
    y1 = CK["y1"]
    k1, k2 = CK["sweep"]
    ay = np.abs(ay)
    return np.where(ay <= y1, k1 * ay, k1 * y1 + k2 * (ay - y1))


def rear_t(s):
    r0, r1 = CK["rear"]
    return float(_smooth((s - r0) / (r1 - r0)))


def roof_z(s):
    """Roof centre height of the house box at s (rear fairing included)."""
    t = rear_t(s)
    return hull_top(s) + CK["roof"] * (1.0 - t) - CK["sink"] * t


def half_w(s):
    return CK["w"] * (1.0 - CK["rear_w"] * rear_t(s))


def box_z(s, y):
    """Height of the house box top at (s, y), |y| <= half_w(s)."""
    w, zr, h = half_w(s), roof_z(s), CK["edge"]
    p, q = CK["pq"]
    u = min(abs(y) / w, 1.0)
    return zr - h + h * (1.0 - u ** p) ** (1.0 / q)


def top_curve(s, n=400):
    """Port half of the box top, dense, from the roof centre (0, zr) to the
    top of the wall (w, zr - h): sampled in y over the roof, in z down the
    edge."""
    w, zr, h = half_w(s), roof_z(s), CK["edge"]
    p, q = CK["pq"]
    z0 = zr - h
    ua = 0.80
    u = np.linspace(0.0, ua, n)
    a = np.stack([w * u, z0 + h * (1.0 - u ** p) ** (1.0 / q)], 1)
    va = (1.0 - ua ** p) ** (1.0 / q)
    v = np.linspace(va, 0.0, n)[1:]
    b = np.stack([w * (1.0 - v ** q) ** (1.0 / p), z0 + h * v], 1)
    return np.concatenate([a, b])


def _resample(pts, n):
    a = np.asarray(pts, float)
    L = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(a, axis=0), axis=1))])
    t = np.linspace(0.0, L[-1], n)
    return np.stack([np.interp(t, L, a[:, 0]), np.interp(t, L, a[:, 1])], 1)


def section(s, inset=0.0, z_bottom=None, n_top=48, n_wall=8):
    """Port half of the house box section at s, [(y, z)]: roof centre, over
    the edge, down the wall to z_bottom (the hull top line - depth)."""
    top = top_curve(s)
    if inset:
        tg = np.gradient(top, axis=0)
        tg /= np.linalg.norm(tg, axis=1)[:, None]
        top = top + np.stack([tg[:, 1], -tg[:, 0]], 1) * inset     # right of travel = inwards
        top[0, 0] = 0.0
    top = _resample(top, n_top + 1)
    zb = z_bottom if z_bottom is not None else hull_top(s) - CK["depth"]
    wy, wz = top[-1]
    wall = [(wy, wz + (zb - wz) * k / n_wall) for k in range(1, n_wall + 1)]
    return [tuple(p) for p in top] + wall


def ring(s, half):
    """Closed ring from a port half section (centre first, bottom last)."""
    return [P(s, -y, z) for (y, z) in reversed(half[1:])] + [P(s, y, z) for (y, z) in half]


def box(coll, name, s0, s1, ds=0.05, inset=0.0, z_bottom=None, mat=None):
    ss = list(np.arange(s0, s1, ds)) + [s1]
    rings = [ring(float(s), section(float(s), inset, z_bottom)) for s in ss]
    return mk.solid_loft(name, coll, rings, mat, "flat", "flat", smooth=None)


def front_ring(y, dz=0.0):
    """Cab front polygon (s, z) at y: cowl and windscreen lines through the
    knuckle, swept aft by sweep(|y|), closed far aft."""
    xk, zk = CK["knuckle"]
    zk -= dz
    tc, tw = math.tan(math.radians(CK["cowl_angle"])), math.tan(math.radians(CK["ws_angle"]))
    g = float(sweep(y))
    zl, zh, sf = 2.0, 7.5, 14.0
    pts = [(xk + g - (zk - zl) / tc, zl), (xk + g, zk), (xk + g + (zh - zk) / tw, zh), (sf, zh), (sf, zl)]
    return [P(s, y, z) for (s, z) in pts]


def front(coll, name, dz=0.0):
    w = CK["w"]
    ys = [-(w + 0.8), -w, -CK["y1"], 0.0, CK["y1"], w, w + 0.8]
    return mk.solid_loft(name, coll, [front_ring(y, dz) for y in ys], None, "flat", "flat", smooth=None)


def s_front():
    """First station of the house box: far enough ahead for the cowl to be
    inside the hull there."""
    return CK["knuckle"][0] - 2.2


def house_solid(coll, mat, name="Cockpit"):
    """The house before the hull is taken away: box ∩ cab front."""
    b = box(coll, name, s_front(), CK["rear"][1], mat=mat)
    mk.boolean(b, [front(coll, "cut_front")], "INTERSECT")
    return b


def cavity(coll, mat=None, name="cut_cockpit"):
    """Flight deck: the house inset by the skin, from the floor up, between
    the cavity stations; cuts the house and opens the hull roof."""
    sk = CK["skin"]
    s0, s1 = CK["cavity"]
    b = box(coll, name, s0, s1, inset=sk, z_bottom=CK["floor"], mat=mat)
    mk.boolean(b, [front(coll, "cut_front_in", dz=2.0 * sk)], "INTERSECT")
    return b


# ---------------------------------------------------------------------------
# windows
# ---------------------------------------------------------------------------

def _round(pts, r, sharp=150.0):
    """Fillet the corners of an outline (angles sharper than `sharp` deg)."""
    a = [np.asarray(p, float) for p in pts]
    m = len(a)
    out = []
    for i in range(m):
        p0, p1, p2 = a[i - 1], a[i], a[(i + 1) % m]
        u, v = p0 - p1, p2 - p1
        lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        if lu < 1e-9 or lv < 1e-9:
            continue
        u, v = u / lu, v / lv
        ang = math.acos(max(-1.0, min(1.0, float(u @ v))))
        if ang > math.radians(sharp):
            out.append((float(p1[0]), float(p1[1])))
            continue
        d = min(r / math.tan(ang / 2), 0.45 * lu, 0.45 * lv)
        q0, q2 = p1 + u * d, p1 + v * d
        for k in range(7):
            tt = k / 6
            q = (1 - tt) ** 2 * q0 + 2 * tt * (1 - tt) * p1 + tt * tt * q2
            out.append((float(q[0]), float(q[1])))
    return out


def _dense(pts, n=6):
    """Closed polygon with n - 1 points per side."""
    out = []
    for a, b in zip(pts, pts[1:] + pts[:1]):
        for u in np.linspace(0, 1, n)[:-1]:
            out.append((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u))
    return out


def ws_s(y, z):
    """s of the windscreen plane at (y, z)."""
    xk, zk = CK["knuckle"]
    return xk + float(sweep(y)) + (z - zk) / math.tan(math.radians(CK["ws_angle"]))


def ws_top(y):
    """Height where the windscreen at y meets the house top."""
    z = roof_z(ws_s(y, 5.0))
    for _ in range(40):
        z = box_z(ws_s(y, z), y)
    return z


def ws_mapper(kappa):
    """(y, z, off) -> point on the windscreen facet of sweep kappa (y signed),
    off along its outward normal."""
    tw = math.tan(math.radians(CK["ws_angle"]))

    def m(y, z, off):
        n = np.array([-1.0, math.copysign(kappa, y), 1.0 / tw])
        n /= np.linalg.norm(n)
        p = np.array([ws_s(y, z), y, z]) + n * off
        return P(*p)
    return m


def ws_panes():
    """[(name, outline (y, z) on the port side, sweep of its facet)]."""
    zk = CK["knuckle"][1]
    w, y1 = CK["w"], CK["y1"]
    fp, fs, fh = CK["ws_frames"]            # posts (centre, corner, wall end), sill, head
    spans = [(fp[0] / 2, y1 - fp[1] / 2, CK["sweep"][0])]
    a, b = y1 + fp[1] / 2, w - fp[2]
    if CK["corner_split"]:
        m = 0.5 * (a + b)
        spans += [(a, m - fp[1] / 2, CK["sweep"][1]), (m + fp[1] / 2, b, CK["sweep"][1])]
    else:
        spans.append((a, b, CK["sweep"][1]))
    out = []
    zb = zk + fs
    for k, (ya, yb, kap) in enumerate(spans):
        bot = [(ya + (yb - ya) * u, zb) for u in np.linspace(0, 1, 8)]
        top = [(yb + (ya - yb) * u, ws_top(yb + (ya - yb) * u) - fh) for u in np.linspace(0, 1, 12)]
        pts = bot[:-1]
        pts += [(yb, zb + (top[0][1] - zb) * u) for u in np.linspace(0, 1, 5)[:-1]]
        pts += top[:-1]
        pts += [(ya, top[-1][1] + (zb - top[-1][1]) * u) for u in np.linspace(0, 1, 5)[:-1]]
        out.append((f"Windscreen_{k}", _round(pts, CK["corner_r"]), kap))
    return out


def wall_mapper(sign):
    w = CK["w"]
    return lambda s, z, off: P(s, sign * (w + off), z)


def side_panes():
    """Cab side panes on the walls, (s, z): the first one's front edge along
    the corner facet, tops under the roof edge."""
    zk = CK["knuckle"][1]
    w = CK["w"]
    fp, fs, fh = CK["ws_frames"]
    sp = CK["side_pane"]
    zb = zk + fs
    zt = roof_z(ws_s(w, zk)) - CK["edge"] - sp["below_edge"]
    a0 = ws_s(w, zb) + sp["frame"]
    a1 = ws_s(w, zt) + sp["frame"]
    rear = a0 + sp["length"]
    out = [("SidePane_0", _round(_dense([(a0, zb), (rear, zb), (rear, zt), (a1, zt)]), CK["corner_r"]))]
    s2 = rear + sp["gap"]
    s3 = s2 + sp["length2"]
    out.append(("SidePane_1", _round(_dense([(s2, zb), (s3, zb), (s3, zt), (s2, zt)]), CK["corner_r"])))
    return out


_SEC = {}


def _sec(s):
    """(t, points, t of the wall top) of the port half house section at s:
    roof centre -> wall top -> down the wall."""
    key = round(float(s), 4)
    if key not in _SEC:
        top = top_curve(s)
        wy, wz = top[-1]
        wall = np.stack([np.full(40, wy), np.linspace(wz, wz - 1.2, 40)], 1)[1:]
        a = np.concatenate([top, wall])
        t = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(a, axis=0), axis=1))])
        if len(_SEC) > 20000:
            _SEC.clear()
        _SEC[key] = (t, a, t[len(top) - 1])
    return _SEC[key]


def sec_point(s, t):
    """House surface point (s, y, z) (port) at arc length t from the wall top."""
    tt, a, tw = _sec(s)
    return np.array([s, np.interp(tw + t, tt, a[:, 0]), np.interp(tw + t, tt, a[:, 1])])


def sec_mapper(sign):
    def m(s, t, off):
        p = sec_point(s, t)
        if off:
            d = 0.01
            ps = sec_point(s + d, t) - sec_point(s - d, t)
            pt = sec_point(s, t + d) - sec_point(s, t - d)
            n = np.cross(ps, pt)
            p = p + n / np.linalg.norm(n) * off
        return P(p[0], sign * p[1], p[2])
    return m


def house_windows():
    """House windows (s, t): groups of panes wrapping over the roof edge and
    small eyebrow windows on the edge over the cab side panes."""
    out = []
    Wn = CK["windows"]
    t0, t1 = Wn["t"]
    k = 0
    for (s0, s1, n) in Wn["groups"]:
        fw = Wn["frame"]
        pw = (s1 - s0 - (n - 1) * fw) / n
        for i in range(n):
            a = s0 + i * (pw + fw)
            out.append((f"Window_{k}", G.rrect(a, a + pw, t0, t1, Wn["r"], 24)))
            k += 1
    e0, e1 = Wn["eyebrow_t"]
    for i, (a, b) in enumerate(Wn["eyebrow"]):
        out.append((f"Eyebrow_{i}", G.rrect(a, b, e0, e1, 0.03, 20)))
    return out


def windows(coll, mats, game=True):
    """(cutters, glass) for every window of the house, both sides."""
    depth = CK["skin"] + 0.08 if game else 0.025
    cutters, glass = [], []

    def add(nm, outline, mapper, sx):
        c = G.opening_cutter(f"cut_{nm}_{sx}", coll, outline, mapper, depth, mat_bottom=mats["interior"])
        c.data.materials[0] = mats["skin"]
        cutters.append(c)
        if game:
            glass.append(G.glass_patch(f"CockpitGlass_{nm}_{sx}", coll, outline, mapper, 0.010, mats["glass"]))
    for nm, ol, kap in ws_panes():
        for sx, sg in (("L", 1), ("R", -1)):
            add(nm, [(sg * y, z) for (y, z) in ol], ws_mapper(kap), sx)
    for nm, ol in side_panes() + house_windows():
        mp = wall_mapper if nm.startswith("Side") else sec_mapper
        for sx, sg in (("L", 1), ("R", -1)):
            add(nm, ol, mp(sg), sx)
    return cutters, glass


# ---------------------------------------------------------------------------
# the part
# ---------------------------------------------------------------------------

def build(coll, mats, hull, game=True):
    """The house as one object 'Cockpit' (windows cut, glass separate) and
    its loop aerial; (game) the flight-deck cavity for the hull.
    `hull`: the plain hull (before any cut).  Returns (objects, hull cutters)."""
    house = house_solid(coll, mats["skin"])
    cutters, glass = windows(coll, mats, game)
    hc = bl.duplicate(hull, "cut_hull")
    if game:
        mk.boolean(house, [hc, cavity(coll, mats["cockpit"])] + cutters)
        hull_cut = [cavity(coll, mats["cockpit"])]
    else:
        mk.boolean(house, [hc] + cutters)
        hull_cut = []
    mk.shade(house, 30)
    return [house] + glass + [loop_aerial(coll, mats)], hull_cut


def loop_aerial(coll, mats):
    """Plate on the cab roof just behind the windscreen, leaning forward
    (H-4: a small rounded plate over the cab)."""
    L = CK["loop"]
    s = ws_s(0.0, ws_top(0.0)) + L["behind"]
    z = roof_z(s)
    return bl.box("CockpitLoop", coll, (0.05, L["length"], L["height"] + 0.05), P(s, 0, z + L["height"] / 2 - 0.025),
                  mats["skin"], bevel=0.02, rot=(math.radians(L["lean"]), 0.0, 0.0))


def top_at(s):
    """Top of the hull group on the centre line at s (house roof or hull)."""
    if s < CK["knuckle"][0] or s > CK["rear"][1]:
        return hull_top(s)
    return max(hull_top(s), roof_z(s))


class on_roof:
    """Context: S.TOP reads the house roof (for parts placed with S.TOP:
    the astrodome)."""
    def __enter__(self):
        _HULL_TOP.append(S.TOP)
        S.TOP = top_at

    def __exit__(self, *a):
        S.TOP = _HULL_TOP.pop()


def dome_gun(coll, mats):
    """Gun standing straight up out of the astrodome (cover)."""
    A = S.ASTRODOME
    g = CK["dome_gun"]
    c = P(A["s"], 0.0, top_at(A["s"]) - 0.045 + g["base"])
    return G.gun("Astrodome_Gun", coll, c, Vector((0, 0, 1)), g["length"], mats)


def glare_mask(s, y, z):
    """Anti-glare panel (vectorised, hull-local): over the bow dome and the
    cowl up to the windscreen, narrowing forward (cover)."""
    gl = CK["glare"]
    xk = CK["knuckle"][0]
    u = np.clip((s - gl["s0"]) / (xk - gl["s0"]), 0.0, 1.0)
    w = gl["w0"] + (gl["w1"] - gl["w0"]) * u
    return (s >= gl["s0"]) & (s <= xk + sweep(y) + 0.004) & (np.abs(y) <= w) & (z > 3.6)


# ---------------------------------------------------------------------------
# flight deck (game)
# ---------------------------------------------------------------------------

def interior(coll, mats):
    zf = CK["floor"]
    I.FLOOR_Z = zf
    s0, s1 = CK["cavity"]
    sp, sp_ = CK["seat"], CK["panel"]
    w = CK["w"] - CK["skin"] - 0.01
    f0 = sp_ - 0.25
    objs = [bl.box("Cockpit_Floor", coll, (2 * w, s1 - f0 - 0.05, 0.04), P(0.5 * (f0 + s1 - 0.05), 0, zf + 0.02),
                   mats["cockpit"])]
    for nm, y in (("Seat_Captain", 0.45), ("Seat_CoPilot", -0.45)):
        objs += I.seat(nm, coll, sp, y, mats)
        sc = sp - 0.42
        objs.append(mk.tube(nm.replace("Seat", "Column"), coll,
                            [P(sc, y, zf), P(sc + 0.03, y, zf + 0.50), P(sc - 0.03, y, zf + 0.76)],
                            0.03, mats["dark"], seg=10))
        objs.append(mk.tube(nm.replace("Seat", "Yoke"), coll,
                            [P(sc - 0.05, y - 0.17, zf + 0.83), P(sc - 0.03, y - 0.12, zf + 0.79),
                             P(sc - 0.03, y + 0.12, zf + 0.79), P(sc - 0.05, y + 0.17, zf + 0.83)],
                            0.018, mats["dark"], seg=8))
    # instrument panel under the sight line, inside the V of the windscreen,
    # glare shield on top
    zp = zf + CK["panel_z"]
    objs.append(bl.box("Cockpit_InstrumentPanel", coll, (1.1, 0.05, 0.32), P(sp_, 0, zp), mats["dark"], bevel=0.01))
    for i in range(10):
        col, row = i % 5, i // 5
        objs.append(mk.revolve_profile(f"Cockpit_Gauge{i:02d}", coll, [(0, 0), (0, 0.045), (0.015, 0.045), (0.015, 0)],
                                       P(sp_ - 0.03, -0.42 + col * 0.21, zp + 0.07 - row * 0.14), Vector((0, -1, 0)),
                                       mats["gauge"], seg=16))
    objs.append(bl.box("Cockpit_GlareShield", coll, (1.1, 0.22, 0.04), P(sp_ - 0.06, 0, zp + 0.18),
                       mats["dark"], bevel=0.01))
    objs.append(bl.box("Cockpit_Pedestal", coll, (0.22, 0.45, 0.55), P(sp - 0.27, 0, zf + 0.32),
                       mats["cockpit"], bevel=0.02))
    se = CK["engineer"]
    objs.append(bl.box("Cockpit_EngineerPanel", coll, (0.06, 0.8, 0.7), P(se + 0.40, -0.48, zf + 0.85),
                       mats["dark"], bevel=0.01))
    objs.append(bl.box("Cockpit_NavTable", coll, (0.7, 0.8, 0.04), P(se + 0.25, 0.48, zf + 0.75),
                       mats["cockpit"], bevel=0.01))
    objs += I.seat("Seat_Engineer", coll, se, -0.48, mats)
    objs += I.seat("Seat_Navigator", coll, se - 0.25, 0.48, mats)
    sr = CK["radio"]
    objs.append(bl.box("Cockpit_RadioRack", coll, (0.06, 0.7, 0.9), P(sr + 0.35, 0.48, zf + 0.6),
                       mats["dark"], bevel=0.01))
    objs += I.seat("Seat_Radio", coll, sr, 0.48, mats)
    sb = s1 - 0.04
    h = section(sb, CK["skin"] + 0.005, zf)
    objs.append(bl.prism("Cockpit_RearBulkhead", coll, [(y, z) for (y, z) in h] +
                         [(-y, z) for (y, z) in reversed(h[1:])], "XZ", sb - 10 - 0.02, sb - 10 + 0.02,
                         mats["cockpit"]))
    return objs
