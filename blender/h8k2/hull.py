"""Hull of the H8K2: a lofted solid built from analytic cross-sections.

Cross-section (half, y >= 0), from the keel round to the top centre line:
  bottom  keel -> chine      y = bc*t,           z = zk + (zc-zk)*t^p   (hollow V)
  side    chine -> shoulder  y = bs+(bc-bs)(1-u)^q, z = zc + (zs-zc)*u (flare)
  roof    shoulder -> top    superellipse, exponent n

Forward of the bow bulkhead ring (s < S_RING) the hull is only the raked chin
under the glazed bow cap: its top is the flat shelf the cap stands on, whose
plan outline is the cap's bottom outline (chin_halfwidth).  The chin face (the
section's "bottom") is narrower than the shelf and narrows on to the
forefoot (S_FOREFOOT); its sides flare out up to the shelf.  Behind the
forefoot the chines spread aft and, up to s ~2.6, the side flares out above
the chine (bs > bc) like a ship's prow.

Flight deck (S_DECK0 <= s < CANOPY s_rear): the roof is the low, rounded
deck the separate canopy (canopy.py) stands on.  Behind the canopy the roof is
the cabin section (cabin_roof: deck shoulder, then the superellipse cabin arch
of cabin_arch: near-upright side wall rounding into a flat roof) so the
canopy fits flush; it blends into the normal superellipse roof by
CANOPY s_blend[1].
"""
import math

import bmesh
import numpy as np

import spec as S
from geom import P, loft

NB, NS, NT = 18, 26, 22        # points per half-section segment (loft)
CK = S.CANOPY
S_DECK0 = 3.78                 # nose deck -> flight deck (DECK_TOP meets TOP here)
S_FLARE = 2.6                  # ahead of this the side may flare out above the chine


_ring_w = {}


def ring_halfwidth(z):
    """Half-width of the hull section at the bow ring S_RING at height z."""
    key = round(z, 5)
    if key not in _ring_w:
        _ring_w[key] = surface_y(S.S_RING, z)
    return _ring_w[key]


def chin_halfwidth(s):
    """Plan outline of the shelf under the bow cap: the cap's bottom outline,
    a superellipse quadrant (exponent plan_n; 2 = ellipse)."""
    B = S.BOW_TURRET
    m = B.get("plan_n", 2.0)
    t = min(1.0, max(0.0, (S.S_RING - s) / B["depth_bottom"]))
    return ring_halfwidth(B["z_bottom"]) * (1.0 - t ** m) ** (1.0 / m)


def cabin_weight(s):
    """1 on the cabin section just behind the canopy, easing to 0 (normal hull)."""
    a, b = CK["s_blend"]
    if s <= a:
        return 1.0
    if s >= b:
        return 0.0
    u = (s - a) / (b - a)
    return 1.0 - u * u * (3.0 - 2.0 * u)


def params(s, region=None, cabin=False):
    """Section parameters at station s. region: 'fwd','aft','tail' (auto).
    cabin=True gives the full cabin section anywhere on the flight deck (used
    for the canopy and the cockpit cavity)."""
    if region is None:
        region = "fwd" if s <= S.S_STEP1 else ("aft" if s <= S.S_STEP2 else "tail")
    if region == "fwd" and s < S.S_RING:
        zb = S.BOW_TURRET["z_bottom"]
        zk, zc, bc = S.KEEL_FWD(s), S.CHINE_FWD(s), S.BEAM_FWD(s)
        zc = min(zc, zb - 0.02)
        zk = min(zk, zc - 0.002)
        bs = max(chin_halfwidth(s), 0.004)
        bc = min(bc, bs - 0.004)
        return dict(zk=zk, zc=zc, bc=max(bc, 0.004), zs=zb - 0.012, bs=bs, zt=zb, n=5.0,
                    p=S.BOTTOM_P(s), q=S.SIDE_Q(s), region="chin")
    if region == "fwd":
        zk, zc, bc = S.KEEL_FWD(s), S.CHINE_FWD(s), S.BEAM_FWD(s)
    elif region == "aft":
        zk, zc, bc = S.KEEL_AFT(s), S.CHINE_AFT(s), S.BEAM_AFT(s)
    else:
        zk, zc, bc = S.KEEL_TAIL(s), S.CHINE_TAIL(s), S.BEAM_TAIL(s)
    zt = S.TOP(s)
    if region == "fwd" and s < S_FLARE:
        bs = S.SHOULDER_B(s)                   # flared bow: wider than the chine
    else:
        bs = min(S.SHOULDER_B(s), bc - 0.005)
    pr = dict(zk=zk, zc=zc, bc=bc, bs=bs, zt=zt, n=S.ROOF_N(s),
              p=S.BOTTOM_P(s), q=S.SIDE_Q(s), region=region)
    if region == "fwd" and s >= S_DECK0:
        zd = S.DECK_TOP(s)
        pr["zt_deck"] = zd
        if s < CK["s_rear"] and not cabin:
            pr["zt"] = zd                      # flight deck under the canopy
        else:
            pr["cabin"] = 1.0 if cabin else cabin_weight(s)
        pr["zs"] = min(S.SHOULDER_Z(s), zd - 0.12)
    else:
        pr["zs"] = min(S.SHOULDER_Z(s), zt - 0.12)
    return pr


def deck_z(pr, y):
    """Height of the flight-deck surface (superellipse roof of the deck
    section) at half-width y; pr from params()."""
    bs, zs, zd, n = pr["bs"], pr["zs"], pr.get("zt_deck", pr["zt"]), pr["n"]
    c = min(max(y / bs, 0.0), 1.0) ** (n / 2.0)
    sn = math.sqrt(max(0.0, 1.0 - c * c))
    return zs + (zd - zs) * sn ** (2.0 / n)


def cabin_base(pr):
    """Cabin section at a station (pr from params(..., cabin=True)):
    half-width wb and height zb of the wall base on the deck, roof centre R."""
    wb = min(CK["w_base"], pr["bs"] - 0.004)
    return wb, deck_z(pr, wb), pr["zt"]


def arch_dense(wb, zb, R, n=300):
    """Dense superellipse arch (port half) from the wall base (wb, zb) up to
    the roof centre (0, R):  (y/wb)^p + ((z-zb)/(R-zb))^q = 1.  Sampled in z
    on the wall and in y on the roof so both ends are resolved."""
    p, q = CK["p"], CK["q"]
    h = R - zb
    us = 0.85
    u = np.linspace(0.0, us, n)
    a = np.stack([wb * (1.0 - u ** q) ** (1.0 / p), zb + h * u], 1)
    vs = (1.0 - us ** q) ** (1.0 / p)
    v = np.linspace(vs, 0.0, n)[1:]
    b = np.stack([wb * v, zb + h * (1.0 - v ** p) ** (1.0 / q)], 1)
    return np.concatenate([a, b])


def resample(pts, n):
    """n points evenly spaced by arc length along the polyline pts (k, 2)."""
    a = np.asarray(pts, float)
    L = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(a, axis=0), axis=1))])
    t = np.linspace(0.0, L[-1], n)
    return np.stack([np.interp(t, L, a[:, i]) for i in range(a.shape[1])], 1)


def arch_points(wb, zb, R, n, inset=0.0):
    """n points (y, z) of the cabin arch by arc length, wall base first and
    roof centre last; inset > 0 offsets the arch inwards along its normals."""
    a = arch_dense(wb, zb, R)
    if inset > 0.0:
        t = np.gradient(a, axis=0)
        t /= np.linalg.norm(t, axis=1)[:, None]
        nrm = np.stack([-t[:, 1], t[:, 0]], 1)        # left of travel = inwards
        a = a + nrm * inset
        a[-1, 0] = 0.0
    out = resample(a, n)
    out[-1, 0] = 0.0
    return [(float(y), float(z)) for y, z in out]


def cabin_arch(pr, n, inset=0.0):
    wb, zb, R = cabin_base(pr)
    return arch_points(wb, zb, R, n, inset)


def cabin_roof(pr, nt):
    """nt-1 points (y, z) of the cabin roof after the shoulder (bs, zs):
    deck shoulder curve to the wall base, then the cabin arch."""
    bs, zs, n = pr["bs"], pr["zs"], pr["n"]
    m = nt - 1
    c0 = max(1, int(round(0.14 * m)))
    arch = cabin_arch(pr, m - c0 + 1, pr.get("inset", 0.0))
    wb, zb = arch[0]
    th_b = math.acos(min(1.0, (min(wb, bs) / bs) ** (n / 2.0)))
    pts = []
    for i in range(1, c0 + 1):
        th = th_b * i / c0
        pts.append((bs * math.cos(th) ** (2.0 / n), zs + (pr["zt_deck"] - zs) * math.sin(th) ** (2.0 / n)))
    pts[-1] = (wb, zb)
    return pts + arch[1:]


def half_section(pr, nb=NB, ns=NS, nt=NT, extra_z=()):
    """List of (y, z) from keel (y=0) to top centre (y=0).
    extra_z: side heights that must be present as exact vertices (seams)."""
    zk, zc, bc, zs, bs, zt = pr["zk"], pr["zc"], pr["bc"], pr["zs"], pr["bs"], pr["zt"]
    pts = []
    for i in range(nb):
        t = i / (nb - 1)
        pts.append((bc * t, zk + (zc - zk) * t ** pr["p"]))
    # side, sample u so that seam heights are hit exactly
    us = list(np.linspace(0, 1, ns))
    for ze in extra_z:
        u = (ze - zc) / (zs - zc)
        if 0.02 < u < 0.98:
            k = int(np.argmin([abs(x - u) for x in us[1:-1]])) + 1
            us[k] = u
    us = sorted(us)
    for u in us[1:]:
        y = bs + (bc - bs) * (1 - u) ** pr["q"]
        pts.append((y, zc + (zs - zc) * u))
    n = pr["n"]
    w = pr.get("cabin", 0.0)
    roof = []
    for i in range(1, nt):
        th = (math.pi / 2) * i / (nt - 1)
        c, s_ = math.cos(th), math.sin(th)
        y = bs * (c ** (2.0 / n)) if c > 1e-9 else 0.0
        z = zs + (zt - zs) * (s_ ** (2.0 / n))
        roof.append((y, z))
    roof[-1] = (0.0, zt)
    if w > 0.0:
        cab = cabin_roof(pr, nt)
        roof = [((1 - w) * a[0] + w * b[0], (1 - w) * a[1] + w * b[1]) for a, b in zip(roof, cab)]
    pts += roof
    pts[-1] = (0.0, zt)
    return pts


def full_ring(half):
    """Closed ring: port half (y>0) keel->top, then starboard top->keel."""
    port = [(y, z) for y, z in half]
    stbd = [(-y, z) for y, z in reversed(half[1:-1])]
    return port + stbd


def surface_y(s, z, region=None):
    """Half-width of the hull at station s and height z (side or roof)."""
    pr = params(s, region)
    h = half_section(pr, 60, 120, 80)
    best = None
    for (y0, z0), (y1, z1) in zip(h[:-1], h[1:]):
        if (z0 - z) * (z1 - z) <= 0 and abs(z1 - z0) > 1e-9:
            t = (z - z0) / (z1 - z0)
            y = y0 + (y1 - y0) * t
            if best is None or y > best:
                best = y
    return best if best is not None else 0.0


def surface_normal_y(s, z, region=None):
    """Outward normal of the side in the (y,z) plane at (s, z): (ny, nz)."""
    dz = 0.02
    y0 = surface_y(s, z - dz, region)
    y1 = surface_y(s, z + dz, region)
    ty, tz = y1 - y0, 2 * dz
    L = math.hypot(ty, tz)
    return (tz / L, -ty / L)


def stations():
    """Loft stations with extra density at the bow, windshield and steps."""
    st = list(np.concatenate([
        S.S_NOSE + (S.S_RING - 0.001 - S.S_NOSE) * (1 - np.cos(np.linspace(0, math.pi / 2, 13))),
        np.linspace(S.S_RING, 1.0, 9),
        np.linspace(1.0, 3.9, 24)[1:],
        np.linspace(3.9, 4.9, 12)[1:],
        np.linspace(4.9, S.S_STEP1, 50)[1:],
    ]))
    sr = CK["s_rear"]
    st = [s for s in st if abs(s - sr) > 0.03] + [sr - 0.004, sr]
    st.sort()
    aft = list(np.linspace(S.S_STEP1 + 0.03, S.S_STEP2, 34))
    tail = list(np.linspace(S.S_STEP2 + 0.03, S.S_HULL_END, 64))
    return st, aft, tail


def ring_uv(ring):
    a = np.asarray(ring)
    seg = np.linalg.norm(np.diff(np.vstack([a, a[:1]]), axis=0), axis=1)
    L = np.concatenate([[0], np.cumsum(seg)])
    return L[:-1] / L[-1]


def build(coll, mat, name="Hull"):
    from geom import P as _P
    st_f, st_a, st_t = stations()
    rings, ss = [], []
    for region, sts in (("fwd", st_f), ("aft", st_a), ("tail", st_t)):
        for s in sts:
            pr = params(s, region)
            h = half_section(pr, extra_z=S.SIDE_SEAMS_Z)
            rings.append(full_ring(h))
            ss.append(s)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    s_min, s_max = ss[0], ss[-1]
    vr = [[_P(s, y, z) for (y, z) in r] for s, r in zip(ss, rings)]
    uvs = []
    for s, r in zip(ss, rings):
        u = ring_uv(r)
        v = (s - s_min) / (s_max - s_min)
        uvs.append([(v, float(uu)) for uu in u])
    grid = loft(bm, vr, closed_u=True, uv=uvs, uv_layer=uvl)
    # nose cap: fan to a point slightly ahead of the first ring
    first = grid[0]
    c = sum((v.co for v in first), first[0].co * 0) / len(first)
    c.y -= 0.005
    tip = bm.verts.new(c)
    nu = len(first)
    for j in range(nu):
        k = (j + 1) % nu
        f = bm.faces.new((first[k], first[j], tip))
        for loop in f.loops:
            loop[uvl].uv = (0.0, 0.5)
    # tail cap (flat, the tail turret sits on it)
    last = grid[-1]
    f = bm.faces.new(last)
    for loop in f.loops:
        loop[uvl].uv = (1.0, 0.5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy_mesh(name, bm)
    import bpy
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if mat is not None:
        me.materials.append(mat)
    return ob


def bpy_mesh(name, bm):
    import bpy
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    return me
