"""Cockpit canopy (風防) of the H8K2: a separate part standing on the flight deck,
built from smooth surfaces (dimensions in spec.CANOPY).

Shape (aircraft frame s, y, z):
  * cabin: the superellipse arch of hull.cabin_arch (near-upright side wall
    rounding into a flat roof), the same section the fuselage keeps behind
    the canopy, so the part fits flush at the rear frame.
  * windscreen prow: s >= F(y, z), a raked surface that is rounded in plan
    (centre line raked from the foot, corners raked back more).
  * the two are joined by a smooth maximum of their (approximate) signed
    distances, so the windscreen rounds into the roof and the side walls.

The body is the implicit solid field() <= 0.  Its surface is meshed by casting
rays: in sections behind S_A from a centre line, and over a hemisphere from
a point on that line in front of it, which gives a structured quad mesh with
one pole (inside the hull, under the deck).

Glazing bars are curves on that surface (sill, wall top, windscreen top
edge, A-pillars, roof lines continuing down the windscreen, centre post,
pane divisions, rear frame), swept as flat bars along the surface normal.
  game : Canopy_Glass (open glass shell), Canopy_Frame (bars + skinned roof band)
  print: Canopy (closed solid with raised frames, trimmed to the deck)
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector

import spec as S
import hull as H
from geom import P
import mk
from lib import bl

CK = S.CANOPY
Z_EMBED = 3.80        # bottom of the solid, inside the hull
GAP = 0.004           # canopy rear face this far ahead of the hull's rear-frame step
S_END = CK["s_rear"] - 0.004 - GAP
S_A = 5.15            # behind this the canopy is the plain cabin section
Z_A = 4.15            # height of the ray centre line (pole of the front hemisphere under the deck)


def V(s, y, z):
    return P(s, y, z)


def vec(ds, dy, dz):
    """Direction (s, y, z) -> Blender vector."""
    return Vector((dy, ds, dz))


# ---------------------------------------------------------------------------
# section tables (vectorised lookups along s)
# ---------------------------------------------------------------------------

def _tables():
    sg = np.arange(3.0, 7.21, 0.01)
    cols = {k: [] for k in ("wb", "zb", "top", "bs", "zs", "zd", "n")}
    for s in sg:
        pr = H.params(float(s), cabin=True)
        wb, zb, R = H.cabin_base(pr)
        cols["wb"].append(wb)
        cols["zb"].append(zb)
        cols["top"].append(R)
        cols["bs"].append(pr["bs"])
        cols["zs"].append(pr["zs"])
        cols["zd"].append(pr.get("zt_deck", pr["zt"]))
        cols["n"].append(pr["n"])
    tb = {k: np.asarray(v, float) for k, v in cols.items()}
    # cabin roof: TOP behind the windscreen, carried forward with its slope
    # (the windscreen itself comes from the prow)
    s0 = 4.60
    i0 = int(np.searchsorted(sg, s0))
    slope = (tb["top"][i0 + 35] - tb["top"][i0]) / (sg[i0 + 35] - sg[i0])
    R = tb["top"].copy()
    front = sg < s0
    R[front] = tb["top"][i0] + slope * (sg[front] - sg[i0])
    tb["R"] = R
    return sg, tb


SG, TB = _tables()


def sec(s):
    s = np.asarray(s, float)
    return (np.interp(s, SG, TB["wb"]), np.interp(s, SG, TB["zb"]), np.interp(s, SG, TB["R"]))


def deck(s, y):
    """Flight-deck height at (s, y), vectorised (hull.deck_z)."""
    s = np.asarray(s, float)
    bs, zs, zd, n = (np.interp(s, SG, TB[k]) for k in ("bs", "zs", "zd", "n"))
    c = np.clip(np.abs(y) / bs, 0.0, 1.0) ** (n / 2.0)
    sn = np.sqrt(np.clip(1.0 - c * c, 0.0, None))
    return zs + (zd - zs) * sn ** (2.0 / n)


# ---------------------------------------------------------------------------
# implicit body
# ---------------------------------------------------------------------------

def f_cab(s, y, z):
    """Approximate signed distance to the cabin (superellipse arch over
    upright walls), negative inside."""
    wb, zb, R = sec(s)
    p, q = CK["p"], CK["q"]
    h = R - zb
    ay = np.abs(y) / wb
    uz = np.clip((z - zb) / h, 0.0, None)
    g = ay ** p + uz ** q - 1.0
    gy = p * ay ** (p - 1.0) / wb
    gz = q * uz ** (q - 1.0) / h
    return g / np.maximum(np.sqrt(gy * gy + gz * gz), 1.0)


_ZC = float(sec(CK["corner"][0])[1])        # deck height at the windscreen corner


def prow_F(y, z):
    ts, tz = CK["tip"]
    cs, cr = CK["corner"]
    W, m, rk = CK["w_base"], CK["plan_m"], CK["rake"]
    sc = ts + rk * (z - tz)
    sw = cs + cr * (z - _ZC)
    ay = np.abs(y) / W
    F = sc + (sw - sc) * ay ** m
    Fy = (sw - sc) * m * ay ** (m - 1.0) / W
    Fz = rk + (cr - rk) * ay ** m
    return F, Fy, Fz


def f_prow(s, y, z):
    F, Fy, Fz = prow_F(y, z)
    return (F - s) / np.sqrt(1.0 + Fy * Fy + Fz * Fz)


def smax(a, b, k):
    h = np.clip(0.5 + 0.5 * (a - b) / k, 0.0, 1.0)
    return b + (a - b) * h + k * h * (1.0 - h)


def field(pts, inset=0.0, s_end=S_END, z_bot=Z_EMBED, s_front=None):
    """Signed field of the canopy body at points (N, 3) in (s, y, z)."""
    s, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
    f = smax(f_cab(s, y, z), f_prow(s, y, z), CK["fillet"]) + inset
    f = np.maximum(f, s - s_end)
    f = np.maximum(f, z_bot - z)
    if s_front is not None:
        f = np.maximum(f, s_front - s)
    return f


def grad(pts, fn=field, e=1e-4):
    g = np.zeros_like(pts)
    for i in range(3):
        d = np.zeros(3)
        d[i] = e
        g[:, i] = (fn(pts + d) - fn(pts - d)) / (2 * e)
    return g


def project(pts, fn=field, it=6):
    """Move points onto the surface fn = 0 (Newton steps along the gradient)."""
    p = np.array(pts, float)
    for _ in range(it):
        g = grad(p, fn)
        p = p - (fn(p) / np.maximum((g * g).sum(1), 1e-9))[:, None] * g
    return p


def normals(pts, fn=field):
    g = grad(pts, fn)
    return g / np.linalg.norm(g, axis=1)[:, None]


def cast(org, dirs, fn=field, rmax=4.0, step=0.02, outside=False):
    """Distance along each ray (org + r*dir) to the first crossing of fn = 0.
    org inside (fn < 0) unless outside=True.  NaN where nothing is found."""
    dirs = np.asarray(dirs, float)
    org = np.broadcast_to(np.asarray(org, float), dirs.shape)
    n = len(dirs)
    lo = np.zeros(n)
    hi = np.full(n, np.nan)
    r = step
    sgn = -1.0 if outside else 1.0
    while r <= rmax and np.isnan(hi).any():
        v = sgn * fn(org + r * dirs)
        todo = np.isnan(hi)
        hit = todo & (v > 0)
        hi[hit] = r
        lo[todo & ~hit] = r
        r += step
    ok = ~np.isnan(hi)
    a, b = lo[ok], hi[ok]
    o, d = org[ok], dirs[ok]
    for _ in range(36):
        m = 0.5 * (a + b)
        v = sgn * fn(o + m[:, None] * d)
        a = np.where(v > 0, a, m)
        b = np.where(v > 0, m, b)
    out = np.full(n, np.nan)
    out[ok] = 0.5 * (a + b)
    return out


# ---------------------------------------------------------------------------
# mesh: section rings behind S_A, a hemisphere of rays in front
# ---------------------------------------------------------------------------

def ring_dirs(n_arch=60):
    """In-section ray directions (dy, dz) from (0, Z_A): through the cabin
    ring at S_A (bottom, wall, arch), port bottom -> top -> starboard bottom."""
    wb, zb, R = (float(x) for x in sec(S_A))
    arch = H.arch_points(wb, zb, R, n_arch)
    port = [(0.0, Z_EMBED), (0.5 * wb, Z_EMBED), (wb, Z_EMBED), (wb, 0.5 * (Z_EMBED + zb))] + arch
    ring = port + [(-y, z) for (y, z) in reversed(port[1:-1])]
    d = np.array([(0.0, y, z - Z_A) for (y, z) in ring])
    return d / np.linalg.norm(d, axis=1)[:, None]


def body_mesh(name, coll, fn, s_end, n_beta=36, ds=0.025, mat_fn=None, mats=()):
    """Closed mesh of the body fn <= 0 (rear cap at s_end)."""
    D = ring_dirs()
    m = len(D)
    rows = []
    # front hemisphere: beta = pi/2 (pole, straight forward) ... 0 (section at S_A)
    A0 = np.array([S_A, 0.0, Z_A])
    fwd = np.array([-1.0, 0.0, 0.0])
    for k in range(n_beta - 1, 0, -1):
        b = 0.5 * math.pi * k / n_beta
        d = math.cos(b) * D + math.sin(b) * fwd
        d /= np.linalg.norm(d, axis=1)[:, None]
        r = cast(A0, d, fn)
        rows.append(A0 + r[:, None] * d)
    pole = A0 + cast(A0, fwd[None, :], fn)[0] * fwd
    ns = max(2, int(round((s_end - S_A) / ds)) + 1)
    for s in np.linspace(S_A, s_end - 1e-6, ns):
        o = np.array([s, 0.0, Z_A])
        r = cast(o, D, fn)
        rows.append(o + r[:, None] * D)
    rows = np.array(rows)
    if np.isnan(rows).any() or np.isnan(pole).any():
        raise RuntimeError(f"{name}: ray cast missed the surface")
    bm = bmesh.new()
    vp = bm.verts.new(V(*pole))
    vr = [[bm.verts.new(V(*p)) for p in row] for row in rows]
    faces = []
    for i in range(m):
        j = (i + 1) % m
        faces.append(bm.faces.new((vp, vr[0][i], vr[0][j])))
    for A, B in zip(vr[:-1], vr[1:]):
        for i in range(m):
            j = (i + 1) % m
            faces.append(bm.faces.new((A[i], A[j], B[j], B[i])))
    cap = bm.faces.new(list(reversed(vr[-1])))
    if mat_fn is not None:
        for f in faces:
            c = f.calc_center_median()
            f.material_index = mat_fn(c.y + 10.0, c.x, c.z)
        cap.material_index = mat_fn(None, None, None)
    ob = mk.to_object(name, bm, coll)
    for mt in mats:
        ob.data.materials.append(mt)
    return ob


# ---------------------------------------------------------------------------
# curves on the surface
# ---------------------------------------------------------------------------

def _resample3(p, n):
    p = np.asarray(p, float)
    L = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    t = np.linspace(0.0, L[-1], n)
    return np.stack([np.interp(t, L, p[:, i]) for i in range(3)], 1)


def _run(p, keep):
    """Longest contiguous run of points where keep is True."""
    best, cur = (0, 0), None
    for i, k in enumerate(list(keep) + [False]):
        if k and cur is None:
            cur = i
        elif not k and cur is not None:
            if i - cur > best[1] - best[0]:
                best = (cur, i)
            cur = None
    return p[best[0]:best[1]]


def section_curve(s, a0=-1.2, a1=0.5 * math.pi, n=240):
    """Port half of the surface section at station s, from the angle a0
    (below the deck) up to the top centre, as rays from (s, 0, Z_A)."""
    a = np.linspace(a0, a1, n)
    d = np.stack([np.zeros(n), np.cos(a), np.sin(a)], 1)
    o = np.array([s, 0.0, Z_A])
    r = cast(o, d)
    return o + r[:, None] * d


def foot_curve(n_front=40, ds=0.08):
    """Port half of the canopy foot on the deck: windscreen foot from the
    centre line out to the corner, then along the side wall to the rear."""
    pts = []
    W = float(sec(S_A)[0])
    for y in np.linspace(0.0, W - 0.004, n_front):
        lo, hi = 3.5, 5.2
        for _ in range(40):
            m = 0.5 * (lo + hi)
            v = field(np.array([[m, y, float(deck(m, y))]]))[0]
            lo, hi = (m, hi) if v > 0 else (lo, m)
        s = 0.5 * (lo + hi)
        pts.append((s, y, float(deck(s, y))))
    s0 = pts[-1][0]
    for s in np.arange(s0 + ds, S_END, ds).tolist() + [S_END]:
        wb, zb, _ = sec(s)
        pts.append((s, float(wb), float(zb)))
    return np.array(pts)


def wall_top_curve(z, n_front=50, ds=0.08):
    """Port half of the horizontal line z on the surface: round the front
    (rays in the plane z from (S_A, 0, z)), then along the side wall."""
    g = np.linspace(0.0, 0.5 * math.pi, n_front)
    d = np.stack([-np.cos(g), np.sin(g), np.zeros(n_front)], 1)
    o = np.array([S_A, 0.0, z])
    front = o + cast(o, d)[:, None] * d
    ss = np.arange(S_A + ds, S_END, ds).tolist() + [S_END - 1e-4]
    side = []
    for s in ss:
        o = np.array([s, 0.0, z])
        side.append(o + cast(o, np.array([[0.0, 1.0, 0.0]]))[0] * np.array([0.0, 1.0, 0.0]))
    return np.concatenate([front, np.array(side)])


def top_line(y, s0, s1, n=40):
    """Surface points seen from above at half-width y, s0..s1."""
    ss = np.linspace(s0, s1, n)
    o = np.stack([ss, np.full(n, y), np.full(n, 6.0)], 1)
    d = np.tile([0.0, 0.0, -1.0], (n, 1))
    r = cast(o, d, outside=True, rmax=3.0)
    return o + r[:, None] * d


def crease_curve(n=90):
    """Port half of the windscreen edge (where the prow meets the cabin):
    for rays in the section from (., 0, Z_A), the station where the cabin
    point on that ray reaches the prow surface; from the deck up to the top."""
    a = np.linspace(-0.6, 0.5 * math.pi, n)
    d = np.stack([np.zeros(n), np.cos(a), np.sin(a)], 1)
    s = np.full(n, 4.6)
    for _ in range(4):
        o = np.stack([s, np.zeros(n), np.full(n, Z_A)], 1)
        r = cast(o, d, fn=lambda p: np.maximum(f_cab(p[:, 0], p[:, 1], p[:, 2]), Z_EMBED - p[:, 2]))
        q = o + r[:, None] * d
        s = prow_F(q[:, 1], q[:, 2])[0]
    q[:, 0] = s
    q = project(q)
    keep = q[:, 2] >= deck(q[:, 0], q[:, 1]) - 0.002
    return _run(q, keep)


def chord(a, b, n=24):
    """Straight chord a -> b projected onto the surface."""
    t = np.linspace(0.0, 1.0, n)[:, None]
    return project(a[None, :] * (1 - t) + b[None, :] * t)


def _crease_at_y(cr, y):
    """Point of the (upper) crease at half-width y."""
    up = cr[cr[:, 2] > CK["z_wall"]]
    i = np.argsort(up[:, 1])
    return np.array([np.interp(y, up[i, 1], up[i, k]) for k in range(3)])


def _foot_at_y(ft, y):
    fr = ft[ft[:, 1] < float(sec(S_A)[0]) - 0.005]
    return np.array([np.interp(y, fr[:, 1], fr[:, k]) for k in range(3)])


# ---------------------------------------------------------------------------
# glazing bars
# ---------------------------------------------------------------------------

def bar(name, coll, pts, nrms, mat, w=None, h_out=None, h_in=None, ext=0.5):
    """Flat glazing bar along a polyline on the canopy surface (Blender points,
    outward normals). Extended by ext*w at both ends so bars overlap at joints."""
    w = CK["bar"] if w is None else w
    h_out = CK["bar_out"] if h_out is None else h_out
    h_in = CK["bar_in"] if h_in is None else h_in
    pts = [Vector(p) for p in pts]
    nrms = [Vector(n).normalized() for n in nrms]
    if len(pts) < 2:
        return None
    t0 = (pts[1] - pts[0]).normalized()
    t1 = (pts[-1] - pts[-2]).normalized()
    pts = [pts[0] - t0 * ext * w] + pts + [pts[-1] + t1 * ext * w]
    nrms = [nrms[0]] + nrms + [nrms[-1]]
    rings = []
    for i, p in enumerate(pts):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == len(pts) - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        t.normalize()
        n = nrms[i] - t * nrms[i].dot(t)
        n.normalize()
        sd = t.cross(n)
        rings.append([p + sd * (-w / 2) + n * h_out, p + sd * (w / 2) + n * h_out,
                      p + sd * (w / 2) - n * h_in, p + sd * (-w / 2) - n * h_in])
    return mk.solid_loft(name, coll, rings, mat, "flat", "flat", smooth=None)


def _bl(p):
    """(N, 3) surface points (s, y, z) -> Blender points and normals."""
    nr = normals(p)
    return [V(*q) for q in p], [vec(*n) for n in nr]


def _mirror(p):
    q = np.array(p, float)
    q[:, 1] *= -1.0
    return q


def _both(p):
    """Port half -> full curve across the centre line (starboard reversed)."""
    return np.concatenate([_mirror(p)[::-1][:-1], p])


def bar_paths():
    """[(name, points (N,3) s/y/z, width)] for the whole canopy, and the
    windscreen edge curve (port half)."""
    W = CK["bar"]
    Wm = W * 1.35                 # main frames, sill
    zw = CK["z_wall"]
    out = []
    ft = foot_curve()
    cr = crease_curve()
    # sill: just above the foot, all round
    sill = ft.copy()
    sill[:, 2] += 0.02
    sill = project(sill)
    out.append(("Canopy_Bar_Sill", _resample3(_both(sill), 140), Wm))
    # wall top: horizontal line round the front and along the sides
    out.append(("Canopy_Bar_WallTop", _resample3(_both(wall_top_curve(zw)), 140), W))
    # windscreen top edge (prow meets roof) and the A-pillar: the lower
    # windscreen edge, carried on over the shoulder to the roof edge at a_top
    i = int(np.argmax(cr[:, 2] >= zw))
    t = (zw - cr[i - 1, 2]) / (cr[i, 2] - cr[i - 1, 2])
    j = project((cr[i - 1] + t * (cr[i] - cr[i - 1]))[None, :])[0]
    out.append(("Canopy_Bar_WsTop", _resample3(_both(np.concatenate([[j], cr[i:]])), 80), W))
    a_top = top_line(CK["y_roof"], CK["a_top"], CK["a_top"] + 0.01, n=2)[0]
    pil = _resample3(np.concatenate([cr[:i], [j], chord(j, a_top, 16)[1:]]), 40)
    for sx, sg in (("L", 1), ("R", -1)):
        out.append((f"Canopy_Bar_APillar_{sx}", pil if sg > 0 else _mirror(pil), Wm))
    # roof lines from the rear frame forward to the windscreen edge; the band
    # and roof-edge lines continue down the windscreen to the foot
    yb, yr = CK["y_band"], CK["y_roof"]
    for nm, y, yf in (("Band", yb, CK["ws_foot"][0]), ("RoofEdge", yr, CK["ws_foot"][1])):
        c = _crease_at_y(cr, y)
        top = top_line(y, c[0], S_END - 1e-3)
        f = _foot_at_y(ft, yf)
        f[2] += 0.02
        ws = chord(project(f[None, :])[0], c)
        line = _resample3(np.concatenate([ws[:-1], top]), 70)
        for sx, sg in (("L", 1), ("R", -1)):
            out.append((f"Canopy_Bar_{nm}_{sx}", line if sg > 0 else _mirror(line), W))
    for j, y in enumerate(CK["roof_rows"]):
        c = _crease_at_y(cr, y)
        line = top_line(y, c[0], S_END - 1e-3)
        for sx, sg in (("L", 1), ("R", -1)):
            out.append((f"Canopy_Bar_RoofRow{j}_{sx}", line if sg > 0 else _mirror(line), W * 0.8))
    # centre post of the windscreen
    f = _foot_at_y(ft, 0.0)
    f[2] += 0.02
    c = _crease_at_y(cr, 0.0)
    out.append(("Canopy_Bar_WsCentre", chord(project(f[None, :])[0], c, 16), W))

    # side pane divisions (sections across the cabin)
    def division(nm, s, lo, hi, w):
        c = section_curve(s)
        keep = np.array([lo(q) and hi(q) for q in c])
        c = _run(c, keep)
        if len(c) >= 3:
            c = _resample3(c, 10)
            for sx, sg in (("L", 1), ("R", -1)):
                out.append((f"{nm}_{sx}", c if sg > 0 else _mirror(c), w))

    def above_deck(q):
        return q[2] >= float(deck(q[0], q[1])) - 0.01

    lo = CK["lower"]
    for i in range(len(lo) - 1):
        s = 0.5 * (lo[i][1] + lo[i + 1][0])
        heavy = abs(s - 5.805) < 0.01
        division(f"Canopy_Bar_Wall{i}", s, above_deck,
                 (lambda q: q[1] >= yb - 0.01) if heavy else (lambda q: q[2] <= zw + 0.01),
                 Wm if heavy else W * 0.9)
    up = CK["upper"]
    for i in range(len(up) - 1):
        s = 0.5 * (up[i][1] + up[i + 1][0])
        if abs(s - 5.81) < 0.02:
            continue                  # the heavy frame runs through
        division(f"Canopy_Bar_Upper{i}", s, lambda q: q[2] >= zw - 0.01, lambda q: q[1] >= yr - 0.01, W * 0.9)
    rf = CK["roof"]
    for i in range(len(rf) - 1):
        s = 0.5 * (rf[i][1] + rf[i + 1][0])
        if abs(s - 5.81) < 0.02:
            continue
        division(f"Canopy_Bar_Roof{i}", s, lambda q: q[1] <= yr + 0.01, lambda q: q[1] >= yb - 0.01, W * 0.8)
    # rear frame: the whole outline above the deck
    c = section_curve(S_END - Wm * 0.5)
    c = _run(c, np.array([above_deck(q) for q in c]))
    out.append(("Canopy_Bar_Rear", _resample3(_both(c), 60), Wm))
    return out, cr


# ---------------------------------------------------------------------------
# assembly
# ---------------------------------------------------------------------------

def _band_test(cr):
    """In the skinned roof band: |y| < y_band behind the windscreen edge."""
    up = cr[cr[:, 2] > CK["z_wall"]]
    i = np.argsort(up[:, 1])
    ys, ss = up[i, 1], up[i, 0]
    yb = CK["y_band"]

    def test(s, y, z):
        return abs(y) < yb and s > float(np.interp(abs(y), ys, ss)) + 0.01 and z > CK["z_wall"]
    return test


def build(coll, mats, hull, game=True):
    """hull: the clean hull solid (used to trim the canopy foot; not modified)."""
    cap = bpy.data.materials.get("H8K_CanopyCap") or bl.principled("H8K_CanopyCap", (0.2, 0.2, 0.2), 0.8)
    glass = mats["glass"] if game else mats["frame"]
    paths, cr = bar_paths()
    band = _band_test(cr)

    def mat_fn(s, y, z):
        if s is None:
            return 2                                  # rear cap
        if z < float(deck(s, y)) - 0.01:
            return 2
        return 1 if band(s, y, z) else 0

    sol = body_mesh("Canopy" if not game else "Canopy_Glass", coll, field, S_END,
                    mat_fn=mat_fn, mats=(glass, mats["frame"], cap))
    bars = []
    for nm, p, w in paths:
        pts, nr = _bl(p)
        b = bar(nm, coll, pts, nr, mats["frame"], w=w)
        if b is not None:
            bars.append(b)
    if not game:
        # print: one solid with raised frames, its foot trimmed to the deck and
        # its rear face clean so it seats against the hull
        mk.boolean(sol, bars, "UNION")
        bars = []
    trim = bl.duplicate(hull, "cut_canopy_hull")
    trim.data.materials.clear()
    trim.data.materials.append(cap)
    cutters = [trim]
    if not game:
        cutters.append(bl.box_minmax("cut_canopy_rear", coll, (-2.5, S_END - 10.0, 2.5),
                                     (2.5, S_END - 8.0, 6.5), cap))
    mk.boolean(sol, cutters)
    if game:
        # open glass shell: drop the foot and rear faces; the skinned roof band
        # goes with the frame
        bm = bmesh.new()
        bm.from_mesh(sol.data)
        names = [m.name if m else "" for m in sol.data.materials]
        kill = [f for f in bm.faces if names[f.material_index].startswith(("H8K_CanopyCap", "H8K_Skin"))]
        bmesh.ops.delete(bm, geom=kill, context="FACES")
        bm2 = bm.copy()
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if names[f.material_index] == mats["frame"].name],
                         context="FACES")
        bm.to_mesh(sol.data)
        bm.free()
        bmesh.ops.delete(bm2, geom=[f for f in bm2.faces if names[f.material_index] != mats["frame"].name],
                         context="FACES")
        roof = bpy.data.meshes.new("Canopy_RoofBand")
        bm2.to_mesh(roof)
        bm2.free()
        rob = bpy.data.objects.new("Canopy_RoofBand", roof)
        coll.objects.link(rob)
        for m in sol.data.materials:
            roof.materials.append(m)
        _solidify(rob, 0.02)
        sol.data.materials[0] = mats["glass"]
        mk.shade(sol, 60.0)
        frame = bl.join(bars + [rob], "Canopy_Frame")
        mk.shade(frame, 30.0)
        return [sol, frame]
    mk.shade(sol, 30.0)
    return [sol]


def _solidify(ob, t):
    m = ob.modifiers.new("solid", "SOLIDIFY")
    m.thickness = t
    m.offset = -1.0
    bl.apply_modifiers(ob)


# ---------------------------------------------------------------------------
# cockpit cavity (game)
# ---------------------------------------------------------------------------

def cavity_half(s, z_floor, skin=0.035):
    """Port half of the flight-deck cavity section at s >= s_rear: the hull's
    cabin section (blending back into the fuselage roof) inset by the skin."""
    pr = dict(H.params(s))
    pr["bc"] -= skin
    pr["bs"] -= skin
    pr["zs"] -= skin * 0.5
    pr["zt_deck"] -= skin
    pr["zt"] -= skin
    pr["inset"] = skin
    h = H.half_section(pr, 10, 20, 24)
    h = [(y, max(z, z_floor)) for (y, z) in h if z >= z_floor - 0.3]
    h = [(0.0, z_floor)] + [p for p in h if p[1] > z_floor + 1e-3]
    h[-1] = (0.0, h[-1][1])
    return h


def cavity_cutter(coll, s0, s1, z_floor, skin=0.035):
    """Cockpit cavity (game): under the canopy the canopy body inset by the
    skin, from the floor up (front clipped at s0); behind the canopy the
    hull's cabin section inset, to s1.  Returns the cutter objects."""
    s_mid = S_END + 0.06

    def fn(p):
        return field(p, inset=skin, s_end=s_mid, z_bot=z_floor, s_front=s0)

    a = body_mesh("cut_cockpit", coll, fn, s_mid)
    sr = CK["s_rear"] - 0.05
    n = max(3, int(round((s1 - sr) / 0.05)) + 1)
    ss = np.linspace(sr, s1, n)
    rings = [cavity_half(s, z_floor, skin) for s in ss]
    L = min(len(r) for r in rings)
    rings = [r if len(r) == L else [tuple(x) for x in H.resample(r, L)] for r in rings]
    bm = bmesh.new()
    vr = []
    for s, h in zip(ss, rings):
        vr.append([bm.verts.new(V(s, y, z)) for (y, z) in h] +
                  [bm.verts.new(V(s, -y, z)) for (y, z) in reversed(h[1:-1])])
    m = len(vr[0])
    for A, B in zip(vr[:-1], vr[1:]):
        for i in range(m):
            j = (i + 1) % m
            bm.faces.new((A[i], A[j], B[j], B[i]))
    bm.faces.new(list(reversed(vr[0])))
    bm.faces.new(vr[-1])
    b = mk.to_object("cut_cockpit_aft", bm, coll)
    return [a, b]
