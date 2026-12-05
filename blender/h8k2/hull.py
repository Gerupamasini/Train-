"""Hull of the H8K2: a lofted solid built from analytic cross-sections.

Cross-section (half, y >= 0), from the keel round to the top centre line:
  bottom  keel -> chine      y = bc*t,           z = zk + (zc-zk)*t^p   (hollow V)
  side    chine -> shoulder  y = bs+(bc-bs)(1-u)^q, z = zc + (zs-zc)*u (flare)
  roof    shoulder -> top    superellipse, exponent n

Forward of the bow bulkhead ring (s < S_RING) the hull is only the raked chin
under the glazed bow cap: its top is the flat shelf the cap stands on, whose
plan outline is the cap's bottom outline (chin_halfwidth).
"""
import math

import bmesh
import numpy as np

import spec as S
from geom import P, loft

NB, NS, NT = 18, 26, 22        # points per half-section segment (loft)


_ring_w = {}


def ring_halfwidth(z):
    """Half-width of the hull section at the bow ring S_RING at height z."""
    key = round(z, 5)
    if key not in _ring_w:
        _ring_w[key] = surface_y(S.S_RING, z)
    return _ring_w[key]


def chin_halfwidth(s):
    """Plan outline of the shelf under the bow cap (an ellipse quadrant)."""
    B = S.BOW_TURRET
    t = (S.S_RING - s) / B["depth_bottom"]
    return ring_halfwidth(B["z_bottom"]) * math.sqrt(max(0.0, 1.0 - t * t))


def params(s, region=None):
    """Section parameters at station s. region: 'fwd','aft','tail' (auto)."""
    if region is None:
        region = "fwd" if s <= S.S_STEP1 else ("aft" if s <= S.S_STEP2 else "tail")
    if region == "fwd" and s < S.S_RING:
        zb = S.BOW_TURRET["z_bottom"]
        zk, zc, bc = S.KEEL_FWD(s), S.CHINE_FWD(s), S.BEAM_FWD(s)
        zc = min(zc, zb - 0.02)
        zk = min(zk, zc - 0.002)
        bs = max(chin_halfwidth(s), 0.004)
        return dict(zk=zk, zc=zc, bc=max(bc, 0.004), zs=zb - 0.012, bs=bs, zt=zb, n=5.0,
                    p=S.BOTTOM_P(s), q=S.SIDE_Q(s), region="chin")
    if region == "fwd":
        zk, zc, bc = S.KEEL_FWD(s), S.CHINE_FWD(s), S.BEAM_FWD(s)
    elif region == "aft":
        zk, zc, bc = S.KEEL_AFT(s), S.CHINE_AFT(s), S.BEAM_AFT(s)
    else:
        zk, zc, bc = S.KEEL_TAIL(s), S.CHINE_TAIL(s), S.BEAM_TAIL(s)
    zt = S.TOP(s)
    zs = min(S.SHOULDER_Z(s), zt - 0.12)
    bs = min(S.SHOULDER_B(s), bc - 0.005)
    return dict(zk=zk, zc=zc, bc=bc, zs=zs, bs=bs, zt=zt, n=S.ROOF_N(s),
                p=S.BOTTOM_P(s), q=S.SIDE_Q(s), region=region)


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
    for i in range(1, nt):
        th = (math.pi / 2) * i / (nt - 1)
        c, s_ = math.cos(th), math.sin(th)
        y = bs * (c ** (2.0 / n)) if c > 1e-9 else 0.0
        z = zs + (zt - zs) * (s_ ** (2.0 / n))
        pts.append((y, z))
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
