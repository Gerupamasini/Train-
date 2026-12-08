"""Hull of the H-4: a lofted solid built from analytic cross-sections.

Cross-section (half, y >= 0), from the keel round to the top centre line:
  bottom  keel -> chine      y = bc*t,               z = zk + (zc-zk)*t^p   (hollow V)
  side    chine -> shoulder  y = bs+(bc-bs)(1-u)^q,  z = zc + (zs-zc)*u     (near-vertical)
  roof    shoulder -> top    superellipse, exponent n

The forebody (bow -> main step) and the afterbody (step -> tail) use their
own keel and chine tables, so the step comes out as a sharp break of the
bottom.  The flight-deck cab (cab.py) is a separate part on the deck.
"""
import math

import bmesh
import numpy as np

import spec as S
from geom import P, loft

NB, NS, NT = 20, 30, 28        # points per half-section segment (loft)
TAN_AFT = math.tan(math.radians(S.DEADRISE_AFT))


_pcache = {}


def params(s, region=None):
    """Section parameters at station s. region: 'fwd' or 'aft' (auto)."""
    key = (round(float(s), 6), region)
    pr = _pcache.get(key)
    if pr is None:
        pr = _params(s, region)
        _pcache[key] = pr
    return pr


def _params(s, region=None):
    if region is None:
        region = "fwd" if s <= S.S_STEP else "aft"
    bc = max(float(S.BEAM(s)), 0.004)
    if region == "fwd":
        zk, zc = float(S.KEEL_FWD(s)), float(S.CHINE_FWD(s))
    else:
        zk = float(S.KEEL_AFT(s))
        zc = zk + bc * TAN_AFT * min(1.0, 0.35 + 0.65 * (s - S.S_STEP) / 3.0)
    zt = float(S.TOP(s))
    bs = max(min(bc * float(S.TUMBLE(s)), bc - 0.004), 0.003)
    zc = min(zc, zt - 0.06)
    zs = zc + float(S.SHOULDER_F(s)) * (zt - zc)
    zk = min(zk, zc - 0.002)
    return dict(zk=zk, zc=zc, bc=bc, bs=bs, zs=zs, zt=zt, n=float(S.ROOF_N(s)),
                p=float(S.BOTTOM_P(s)), q=float(S.SIDE_Q(s)), region=region)


def half_section(pr, nb=NB, ns=NS, nt=NT, extra_z=()):
    """List of (y, z) from keel (y=0) to top centre (y=0).
    extra_z: side heights that must be present as exact vertices (seams)."""
    zk, zc, bc, zs, bs, zt = pr["zk"], pr["zc"], pr["bc"], pr["zs"], pr["bs"], pr["zt"]
    pts = []
    for i in range(nb):
        t = i / (nb - 1)
        pts.append((bc * t, zk + (zc - zk) * t ** pr["p"]))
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


def roof_z(s, y):
    """Height of the deck (roof superellipse) at half-width y (None if outside)."""
    pr = params(s)
    bs, zs, zt, n = pr["bs"], pr["zs"], pr["zt"], pr["n"]
    if abs(y) > bs:
        return None
    c = (abs(y) / bs) ** (n / 2.0)
    sn = math.sqrt(max(0.0, 1.0 - c * c))
    return zs + (zt - zs) * sn ** (2.0 / n)


def surface_y(s, z, region=None):
    """Half-width of the hull at station s and height z (side or roof)."""
    h = half_section(params(s, region), 60, 120, 80)
    best = None
    for (y0, z0), (y1, z1) in zip(h[:-1], h[1:]):
        if (z0 - z) * (z1 - z) <= 0 and abs(z1 - z0) > 1e-9:
            t = (z - z0) / (z1 - z0)
            y = y0 + (y1 - y0) * t
            if best is None or y > best:
                best = y
    return best if best is not None else 0.0


def bottom_z(s, y):
    pr = params(s)
    t = min(max(abs(y), 0.0) / pr["bc"], 1.0)
    return pr["zk"] + (pr["zc"] - pr["zk"]) * t ** pr["p"]


def chine_z(s):
    return params(s)["zc"]


def stations():
    """Loft stations with extra density at the bow and the step."""
    fwd = list(np.concatenate([
        0.004 + (0.9 - 0.004) * (1 - np.cos(np.linspace(0, math.pi / 2, 18))),
        np.linspace(0.9, 3.0, 16)[1:],
        np.linspace(3.0, 8.0, 26)[1:],
        np.linspace(8.0, S.S_STEP, 44)[1:],
    ]))
    aft = list(np.linspace(S.S_STEP + 0.03, 60.0, 74)) + list(np.linspace(60.0, S.S_HULL_END, 18)[1:])
    return fwd, aft


def ring_uv(ring):
    a = np.asarray(ring)
    seg = np.linalg.norm(np.diff(np.vstack([a, a[:1]]), axis=0), axis=1)
    L = np.concatenate([[0], np.cumsum(seg)])
    return L[:-1] / L[-1]


def build(coll, mat, name="Hull"):
    import bpy
    st_f, st_a = stations()
    rings, ss = [], []
    for region, sts in (("fwd", st_f), ("aft", st_a)):
        for s in sts:
            h = half_section(params(s, region), extra_z=S.SIDE_SEAMS_Z)
            rings.append(full_ring(h))
            ss.append(s)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    s_min, s_max = ss[0], ss[-1]
    vr = [[P(s, y, z) for (y, z) in r] for s, r in zip(ss, rings)]
    uvs = []
    for s, r in zip(ss, rings):
        u = ring_uv(r)
        v = (s - s_min) / (s_max - s_min)
        uvs.append([(v, float(uu)) for uu in u])
    grid = loft(bm, vr, closed_u=True, uv=uvs, uv_layer=uvl)
    # bow: fan to the stem point
    first = grid[0]
    tip = bm.verts.new(P(0.0, 0.0, 0.5 * (S.TOP(0.0) + S.KEEL_FWD(0.0))))
    nu = len(first)
    for j in range(nu):
        k = (j + 1) % nu
        f = bm.faces.new((first[k], first[j], tip))
        for loop in f.loops:
            loop[uvl].uv = (0.0, 0.5)
    # tail: fan to the centre of the last section (under the rudder)
    last = grid[-1]
    c = sum((v.co for v in last), last[0].co * 0) / len(last)
    c.y += 0.06
    tv = bm.verts.new(c)
    for j in range(nu):
        k = (j + 1) % nu
        f = bm.faces.new((last[j], last[k], tv))
        for loop in f.loops:
            loop[uvl].uv = (1.0, 0.5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if mat is not None:
        me.materials.append(mat)
    return ob
