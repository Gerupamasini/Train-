"""Bow of the Fuji after the Hughes H-4 Hercules: the forebody swells out
of a blunt, round bullet nose instead of the H8K2's raked chin under a
glazed bow cap (fspec.BOW).

install()   hull lines ahead of the join stations <- sheared superellipse
            quadrants from a small front face at the nose tip (top, keel,
            chine, shoulder height, chine half-beam, shoulder half-width);
            bow sections of their own (no chin / bow cap; convex spoon
            bottom, topsides capped smoothly at the chine beam behind the
            flare) up to s_end; loft stations clustered at the tip
nose_gun()  the framed glazed ball set into the front face, with a mounting
            ring along the line where the ball leaves the skin

Every line X(s) of the hull (keel, chine and top heights, half-widths)
ahead of its join station s1 is

    X = X_tip + A * E(u) + B * u,   u = (s - s_tip) / (s1 - s_tip),
    E(u) = (1 - (1 - u)^m)^(1/m)     (m = 2: quarter ellipse)

X_tip: the tip height (zero half-width) plus the line's own 'at_tip' offset
(the front face); A, B such that X meets the hull line at s1 with its value
and slope, or a design value / slope (x1, d1) from which a Hermite runs on
to the hull line at s2: a vertical tangent at the face (round nose) easing
into the line behind.
"""
import math

import bmesh
import numpy as np
from mathutils import Vector

import spec as S
import hull as H
import glazing as G
import mk
from geom import P
import fspec as F

BW = F.BOW
_ORIG = {}
_MADE = {}                            # the lines install() made (S.* is still ours)


def _E(u, m):
    u = np.clip(u, 0.0, 1.0)
    return (1.0 - (1.0 - u) ** m) ** (1.0 / m)


def _eval(f, s):
    """f at s; f may be scalar-only (the widened tables)."""
    if np.ndim(s) == 0:
        return float(f(float(s)))
    try:
        return np.asarray(f(s), float)
    except (TypeError, ValueError):
        return np.array([float(f(float(x))) for x in np.ravel(s)]).reshape(np.shape(s))


def bow_line(f, x_tip, s1, m, x1=None, d1=None):
    """f with its part ahead of s1 replaced by the sheared superellipse
    quadrant from the tip (value x1 / slope d1 at s1: f's unless given)."""
    st = BW["tip"][0]
    if x1 is None:
        x1 = _eval(f, s1)
    if d1 is None:
        d1 = (_eval(f, s1 + 1e-3) - _eval(f, s1 - 1e-3)) / 2e-3
    L = s1 - st
    B = d1 * L
    A = x1 - x_tip - B

    def g(s):
        if np.ndim(s) == 0:
            s = float(s)
            if s >= s1:
                return float(f(s))
            u = (s - st) / L
            return float(x_tip + A * _E(u, m) + B * min(max(u, 0.0), 1.0))
        s = np.asarray(s, float)
        u = (s - st) / L
        out = x_tip + A * _E(u, m) + B * np.clip(u, 0.0, 1.0)
        aft = s >= s1
        if aft.any():
            out = np.where(aft, _eval(f, np.where(aft, s, s1)), out)
        return out
    return g


def _hermite(s0, z0, m0, s1, z1, m1):
    def f(s):
        h = s1 - s0
        t = (np.asarray(s, float) - s0) / h
        return ((2 * t ** 3 - 3 * t ** 2 + 1) * z0 + (t ** 3 - 2 * t ** 2 + t) * h * m0 +
                (3 * t ** 2 - 2 * t ** 3) * z1 + (t ** 3 - t ** 2) * h * m1)
    return f


def line(f0, x_tip, c):
    """Hull line f0 with the bow of spec c: a sheared quadrant from the tip
    to s1, joining f0 there (value / slope), or the design value / slope
    (x1, d1) and a Hermite from there on to f0 at s2."""
    if "x1" not in c:
        return bow_line(f0, x_tip, c["s1"], c["m"])
    s1, s2 = c["s1"], c["s2"]
    d2 = (_eval(f0, s2 + 1e-3) - _eval(f0, s2 - 1e-3)) / 2e-3
    mid = _hermite(s1, c["x1"], c["d1"], s2, _eval(f0, s2), d2)

    def behind(s):
        if np.ndim(s) == 0:
            return float(mid(s)) if s <= s2 else float(f0(s))
        s = np.asarray(s, float)
        return np.where(s <= s2, mid(s), _eval(f0, np.maximum(s, s2)))
    return bow_line(behind, x_tip, s1, c["m"], c["x1"], c["d1"])


def bottom_p(p0):
    """Convex spoon V at the bow (p_tip) easing into the H8K2 bottom."""
    st, p_tip, s1 = BW["tip"][0], BW["p_tip"], BW["p_s1"]

    def f(s):
        t = np.clip((np.asarray(s, float) - st) / (s1 - st), 0.0, 1.0)
        w = t * t * (3 - 2 * t)
        out = p_tip + (_eval(p0, s) - p_tip) * w
        return float(out) if np.ndim(out) == 0 else out
    return f


def params(s, region=None, cabin=False):
    """hull.params without the chin under a bow cap: the plain V bottom /
    side / roof section all the way to the tip."""
    if region is None:
        region = "fwd" if s <= S.S_STEP1 else ("aft" if s <= S.S_STEP2 else "tail")
    if region != "fwd" or s >= BW["s_end"]:
        return _ORIG["params"](s, region, cabin)
    zk, zc, bc = S.KEEL_FWD(s), S.CHINE_FWD(s), S.BEAM_FWD(s)
    zs, bs, zt = S.SHOULDER_Z(s), S.SHOULDER_B(s), S.TOP(s)
    # the topsides may stand out over the chine at the bow; behind flare[0]
    # they ease into a smooth minimum with the chine beam (hull.params takes
    # a hard minimum there, a crease where the two cross)
    f0, f1 = BW["flare"]
    t = min(1.0, max(0.0, (s - f0) / (f1 - f0)))
    w = t * t * (3 - 2 * t)
    if w > 0:
        c, k = bc - 0.006, 0.03
        h = min(1.0, max(0.0, 0.5 + 0.5 * (c - bs) / k))
        bs = (1 - w) * bs + w * (c + (bs - c) * h - k * h * (1.0 - h))
    e = 1e-4
    zc = max(zc, zk + e)
    zs = min(max(zs, zc + e), zt - 0.05)
    return dict(zk=zk, zc=zc, bc=max(bc, e), bs=max(bs, e), zs=zs, zt=zt, n=S.ROOF_N(s),
                p=S.BOTTOM_P(s), q=S.SIDE_Q(s), region="fwd")


def stations():
    st_f, aft, tail = _ORIG["stations"]()
    s_tip = BW["tip"][0]
    a = BW["dense_to"]
    th = np.linspace(0.0, math.pi / 2, BW["n_tip"])
    bow = s_tip + (a - s_tip) * (1.0 - np.cos(th))      # first ring: the front face
    rest = [s for s in st_f if s > a + 0.03]
    mid = np.linspace(a, 3.9, int((3.9 - a) / 0.06))[1:]
    rest = [s for s in rest if s > 3.9 + 0.02]
    return sorted(list(bow) + list(mid) + rest), aft, tail


def install():
    """Patch the H8K2 hull tables / sections for the H-4 bow (idempotent;
    after assemble.widen_hull, whose widened lines it joins)."""
    for k in ("KEEL_FWD", "CHINE_FWD", "BEAM_FWD", "SHOULDER_Z", "SHOULDER_B", "TOP", "BOTTOM_P"):
        cur = getattr(S, k)
        if _MADE.get(k) is not cur:       # not our own line: a fresh base (assemble.widen_hull)
            _ORIG[k] = cur
    _ORIG.setdefault("params", H.params)
    _ORIG.setdefault("stations", H.stations)
    zt = BW["tip"][1]
    for k, x0 in (("TOP", zt), ("KEEL_FWD", zt), ("CHINE_FWD", zt), ("SHOULDER_Z", zt),
                  ("BEAM_FWD", 0.0), ("SHOULDER_B", 0.0)):
        c = BW[k.lower()]
        setattr(S, k, line(_ORIG[k], x0 + c["at_tip"], c))
        _MADE[k] = getattr(S, k)
    S.BOTTOM_P = _MADE["BOTTOM_P"] = bottom_p(_ORIG["BOTTOM_P"])
    H.params = params
    H.stations = stations
    H.S_DECK0 = 1e9                   # no H8K2 flight deck: plain roof sections
    H._ring_w.clear()
    G._cache.clear()


# ---------------------------------------------------------------------------
# nose gun
# ---------------------------------------------------------------------------

def _inside(s, y, z):
    pr = H.params(s)
    if not (pr["zk"] < z < pr["zt"]):
        return False
    return abs(y) < H.surface_y(s, z)


def skin_line(c, R, n=72):
    """Points where the sphere (centre c (s, y, z), radius R) leaves the hull
    skin, round the forward axis."""
    out = []
    for k in range(n):
        ph = 2 * math.pi * k / n
        a, b = 0.0, math.pi * 0.75        # a: outside (ahead of the tip), b: inside
        for _ in range(30):
            m = 0.5 * (a + b)
            s = c[0] - R * math.cos(m)
            y = c[1] + R * math.sin(m) * math.cos(ph)
            z = c[2] + R * math.sin(m) * math.sin(ph)
            if _inside(s, y, z):
                b = m
            else:
                a = m
        m = 0.5 * (a + b)
        out.append((c[0] - R * math.cos(m), c[1] + R * math.sin(m) * math.cos(ph),
                    c[2] + R * math.sin(m) * math.sin(ph)))
    return out


def ring_tube(name, coll, pts, r, mat, seg=10):
    """Closed tube (torus-like, no caps) along a closed polyline of points
    in the aircraft frame."""
    bm = bmesh.new()
    pts = [Vector(P(*p)) for p in pts]
    n = len(pts)
    rings = []
    for i in range(n):
        t = (pts[(i + 1) % n] - pts[i - 1]).normalized()
        a = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        u = t.cross(a).normalized()
        v = t.cross(u).normalized()
        rings.append([bm.verts.new(pts[i] + r * (math.cos(2 * math.pi * j / seg) * u +
                                                 math.sin(2 * math.pi * j / seg) * v)) for j in range(seg)])
    for i in range(n):
        r0, r1 = rings[i], rings[(i + 1) % n]
        for j in range(seg):
            k = (j + 1) % seg
            bm.faces.new((r0[j], r0[k], r1[k], r1[j]))
    return mk.to_object(name, bm, coll, mat, 60.0)


def gun_centre():
    Ng = F.NOSE_GUN
    return (BW["tip"][0] + Ng["ds"], 0.0, BW["tip"][1] + Ng.get("dz", 0.0))


def nose_gun(coll, mats, game=True):
    """Framed glazed ball in the nose tip (cover: a ring with a barrel at the
    tip of each nose), its mounting ring along the skin line, the gun."""
    Ng = F.NOSE_GUN
    r = Ng["r"]
    cs = gun_centre()
    c = P(*cs)
    objs = [ring_tube("NoseGun_Ring", coll, skin_line(cs, r + 0.012), 0.032, mats["frame"])]
    objs.append(G.dome("NoseGun_Glass" if game else "NoseGun_Ball", coll, c, r,
                       mats["glass"] if game else mats["frame"], axis="Y"))
    tube = [(0.022 * math.cos(a), r + 0.012 + 0.022 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 9)[:-1]]
    for k, a in enumerate(math.radians(d) for d in Ng.get("meridians", ())):
        ax = Vector((math.cos(a), math.sin(a), 0.0))
        objs.append(mk.revolve_profile(f"NoseGun_Rib{k}", coll, tube, c, ax, mats["frame"], seg=48,
                                       closed=True, smooth=60.0))
    if "lat" in Ng:
        la = math.radians(Ng["lat"])
        rr = (r + 0.012) * math.cos(la)
        ring = [(0.022 * math.cos(a), rr + 0.022 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 9)[:-1]]
        objs.append(mk.revolve_profile("NoseGun_RibLow", coll, ring, c + Vector((0, 0, (r + 0.012) * math.sin(la))),
                                       Vector((0, 0, 1)), mats["frame"], seg=48, closed=True, smooth=60.0))
    objs.append(G.gun("NoseGun_Gun", coll, c + Vector((0, -0.05, 0)), Vector((0, -1, -0.03)), r + 0.85, mats))
    return objs
