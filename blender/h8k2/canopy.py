"""Cockpit canopy (風防) of the H8K2: a separate part standing on the flight deck.

Shape (aircraft frame s, y, z; dimensions in spec.CANOPY):
  * cross-section = hull.cabin_corners(): a side wall rising from the deck with
    a little tumblehome, a chamfer, and a low roof whose centre band
    (|y| < w_band) is skinned.  The fuselage behind the rear frame keeps the
    same section (hull.py), so the part fits flush.
  * windscreen = three flat panels a side forming a convex prow: the centre
    and outer front panels are raked like the deck-to-roof line (the outer one
    swept back more), the near-upright corner panel meets the raked front edge
    of the side wall.
  * glazing bars: windscreen edges and divisions, sill, wall top, roof edge,
    the pane divisions of the side wall, chamfer and roof rows, rear frame.

The solid is a loft of the cabin section (from inside the hull up to the
roof), minus one half-space box per windscreen panel, minus the hull (so its
foot follows the deck exactly).
  game : Canopy_Glass (open glass shell), Canopy_Frame (bars + skinned roof band)
  print: Canopy (closed solid with the bars as raised frames)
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
S_LOFT0 = 3.85        # cabin loft starts ahead of the windscreen (cut off by the panels)
Z_EMBED = 3.55        # bottom of the loft, inside the hull
GAP = 0.004           # canopy rear face this far ahead of the hull's rear-frame step
S_END = CK["s_rear"] - 0.004 - GAP


def V(s, y, z):
    return P(s, y, z)


def vec(ds, dy, dz):
    """Direction (s, y, z) -> Blender vector."""
    return Vector((dy, ds, dz))


# ---------------------------------------------------------------------------
# section and windscreen panels
# ---------------------------------------------------------------------------

def corners(s, inset=0.0):
    return H.cabin_corners(H.params(s, cabin=True), inset)


def _plane3(p, q, r):
    A = np.array([[1.0, p[1], p[2]], [1.0, q[1], q[2]], [1.0, r[1], r[2]]])
    return tuple(float(x) for x in np.linalg.solve(A, np.array([p[0], q[0], r[0]])))


def deck_at(s, y):
    return H.deck_z(H.params(s, cabin=True), y)


def _build_planes():
    (s0, z0), (s1, z1) = CK["base"], CK["top"]
    c = (s1 - s0) / (z1 - z0)
    a = s0 - c * z0
    b1, ym, b2 = CK["sweep_centre"], CK["y_mid"], CK["sweep_outer"]
    F1 = (a, b1, c)
    F2 = (a + (b1 - b2) * ym, b2, c)
    # foot of the outer front panel at y_corner (on the deck)
    yq = CK["y_corner"]
    z = 4.2
    for _ in range(40):
        s = F2[0] + F2[1] * yq + F2[2] * z
        z = deck_at(s, yq)
    Q1 = (F2[0] + F2[1] * yq + F2[2] * z, yq, z)
    sw0, sw1 = CK["wall_front"]
    W0 = (sw0, CK["w_base"], deck_at(sw0, CK["w_base"]))
    W1 = (sw1, CK["w_top"], CK["z_wall"])
    F3 = _plane3(Q1, W0, W1)
    return [F1, F2, F3]


PLANES = _build_planes()


def ws_s(y, z, planes=PLANES):
    """Station of the windscreen at (y, z) (max over the convex prow)."""
    y = abs(y)
    return max(a + b * y + c * z for a, b, c in planes)


def ws_facet(y, z):
    y = abs(y)
    v = [a + b * y + c * z for a, b, c in PLANES]
    return int(np.argmax(v))


def ws_normal(y, z, k=None):
    """Outward normal (Blender) of windscreen panel k at (y, z)."""
    if k is None:
        k = ws_facet(y, z)
    a, b, c = PLANES[k]
    sg = 1.0 if y >= 0 else -1.0
    return vec(-1.0, b * sg, c).normalized()


def inset_planes(t):
    """Panels moved aft (into the canopy) by t along their normals."""
    return [(a + t * math.sqrt(1 + b * b + c * c), b, c) for a, b, c in PLANES]


# ---------------------------------------------------------------------------
# cabin surface parametrisation
#   segment k: 0 wall, 1 chamfer, 2 roof (outer band), 3 roof centre band
# ---------------------------------------------------------------------------

def cab_yz(s, k, u, inset=0.0):
    cs = corners(s, inset)
    (y0, z0), (y1, z1) = cs[k], cs[k + 1]
    return y0 + (y1 - y0) * u, z0 + (z1 - z0) * u


def cab_point(s, k, u, sign=1, off=0.0):
    y, z = cab_yz(s, k, u)
    p = V(s, sign * y, z)
    if off:
        p = p + cab_normal(s, k, u, sign) * off
    return p


def cab_normal(s, k, u, sign=1):
    d = 0.01
    ps = cab_point(s + d, k, u, sign) - cab_point(s - d, k, u, sign)
    uu = min(max(u, 0.02), 0.98)
    pu = cab_point(s, k, uu + 0.01, sign) - cab_point(s, k, uu - 0.01, sign)
    n = ps.cross(pu) if sign > 0 else pu.cross(ps)
    n.normalize()
    # outward: away from the centre line / upwards
    y, z = cab_yz(s, k, u)
    ref = Vector((sign * y, 0.0, z - 4.2))
    if n.dot(ref) < 0:
        n = -n
    return n


def cab_ws_s(k, u):
    """Station where the cabin line (k, u) meets the windscreen."""
    lo, hi = 3.6, 5.6
    for _ in range(50):
        m = 0.5 * (lo + hi)
        y, z = cab_yz(m, k, u)
        if m < ws_s(y, z):
            lo = m
        else:
            hi = m
    return 0.5 * (lo + hi)


def upper_z(s, y):
    """Height of the cabin's upper surface (wall top / chamfer / roof) at half-width y."""
    cs = corners(s)
    for k in (3, 2, 1):
        (y0, z0), (y1, z1) = cs[k + 1], cs[k]      # y increasing
        if y <= y1 + 1e-9:
            u = 0.0 if y1 == y0 else (y - y0) / (y1 - y0)
            return z0 + (z1 - z0) * u
    return cs[1][1]


def top_edge(y):
    """Windscreen top edge (meets the roof / chamfer) at half-width y -> (s, z)."""
    lo, hi = 3.6, 5.6
    for _ in range(50):
        m = 0.5 * (lo + hi)
        z = upper_z(m, y)
        if m < ws_s(y, z):
            lo = m
        else:
            hi = m
    s = 0.5 * (lo + hi)
    return s, upper_z(s, y)


def base_edge(y):
    """Windscreen foot on the deck at half-width y -> (s, z)."""
    lo, hi = 3.6, 4.9
    for _ in range(50):
        m = 0.5 * (lo + hi)
        s = ws_s(y, m)
        if m < deck_at(s, y):
            lo = m
        else:
            hi = m
    z = 0.5 * (lo + hi)
    return ws_s(y, z), z


# ---------------------------------------------------------------------------
# solids
# ---------------------------------------------------------------------------

def _section(s, inset=0.0, z_bottom=Z_EMBED):
    """Closed section ring [(y, z)] and per-edge kind ('cap', 'glass', 'band')."""
    cs = corners(s, inset)
    wb, zb = cs[0]
    wt, zw = cs[1]
    # wall continued 5 cm below the deck, then inwards and down (inside the hull)
    ext = (wb + (wb - wt) * 0.05 / (zw - zb), zb - 0.05)
    port = [(0.0, z_bottom), (wb - 0.035, z_bottom), (wb - 0.035, zb - 0.10), ext] + list(cs)
    # edge kinds along the port half (bottom centre -> top centre)
    pk = ["cap", "cap", "cap", "glass", "glass", "glass", "glass", "band"]
    # ring: port bottom->top, then starboard from the band corner back down
    ring = port + [(-y, z) for (y, z) in reversed(port[1:-1])]
    kinds = pk + list(reversed(pk))
    assert len(kinds) == len(ring)
    return ring, kinds


def cabin_loft(name, coll, s0, s1, mats_k, inset=0.0, z_bottom=Z_EMBED, step=0.04):
    """Closed loft of the cabin section; faces get material index by kind."""
    n = max(3, int(round((s1 - s0) / step)) + 1)
    ss = np.linspace(s0, s1, n)
    bm = bmesh.new()
    rings, kinds = [], None
    for s in ss:
        r, kinds = _section(s, inset, z_bottom)
        rings.append([bm.verts.new(V(s, y, z)) for (y, z) in r])
    m = len(rings[0])
    idx = {"glass": 0, "band": 1, "cap": 2}
    for A, B in zip(rings[:-1], rings[1:]):
        for i in range(m):
            j = (i + 1) % m
            f = bm.faces.new((A[i], A[j], B[j], B[i]))
            f.material_index = idx[kinds[i]]
    for ring, rev in ((rings[0], True), (rings[-1], False)):
        f = bm.faces.new(list(reversed(ring)) if rev else ring)
        f.material_index = 2
    ob = mk.to_object(name, bm, coll)
    for mt in mats_k:
        ob.data.materials.append(mt)
    return ob


def panel_box(name, coll, plane, sign, mat, y0=-1.6, y1=1.6, z0=3.2, z1=5.8, s_far=-4.0):
    """Half-space box in front of windscreen panel `plane` (mirrored by sign)."""
    a, b, c = plane
    bm = bmesh.new()
    corners_yz = [(y0, z0), (y1, z0), (y1, z1), (y0, z1)]
    back = [bm.verts.new(V(a + b * sign * y + c * z, y, z)) for (y, z) in corners_yz]
    front = [bm.verts.new(V(s_far, y, z)) for (y, z) in corners_yz]
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((back[i], back[j], front[j], front[i]))
    bm.faces.new(back)
    bm.faces.new(list(reversed(front)))
    ob = mk.to_object(name, bm, coll)
    ob.data.materials.append(mat)
    return ob


def panel_boxes(coll, mat, planes=PLANES, tag="ws"):
    out = []
    for k, pl in enumerate(planes):
        for sign in (1, -1):
            out.append(panel_box(f"cut_{tag}{k}{'L' if sign > 0 else 'R'}", coll, pl, sign, mat))
    return out


def cavity_half(s, z_floor, skin=0.035):
    """Port half of the flight-deck cavity section at s, [(y, z)] from the
    floor on the centre line up to the roof on the centre line: the cabin
    section inset by the skin (under the canopy) or the hull's own blend back
    into the fuselage roof behind it, so it always stays inside the skin."""
    pr = dict(H.params(s, cabin=s < CK["s_rear"]))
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
    """Cockpit cavity under and inside the canopy (game), from the floor up,
    its front following the (inset) windscreen panels."""
    n = max(3, int(round((s1 - s0) / 0.05)) + 1)
    ss = np.linspace(s0, s1, n)
    rings = [cavity_half(s, z_floor, skin) for s in ss]
    L = min(len(r) for r in rings)
    rings = [r if len(r) == L else _resample(r, L) for r in rings]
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
    cav = mk.to_object("cut_cockpit", bm, coll)
    mk.boolean(cav, panel_boxes(coll, None, inset_planes(skin), "wsi"))
    return cav


def _resample(h, n):
    a = np.asarray(h, float)
    seg = np.linalg.norm(np.diff(a, axis=0), axis=1)
    L = np.concatenate([[0], np.cumsum(seg)])
    t = np.linspace(0, L[-1], n)
    return [(float(np.interp(x, L, a[:, 0])), float(np.interp(x, L, a[:, 1]))) for x in t]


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


def _lin(a, b, n):
    return [a + (b - a) * i / (n - 1) for i in range(n)]


def bar_paths():
    """[(name, points, normals, width)] in Blender coordinates."""
    out = []
    W = CK["bar"]
    Wm = W * 1.35                 # main frames, sill
    s_end = S_END
    ym = CK["y_mid"]

    def ws_pt(y, z, off=0.0):
        s = ws_s(y, z)
        return V(s, y, z) + ws_normal(y, z) * off

    # --- windscreen ---------------------------------------------------------
    # foot on the deck and top edge (roof front, chamfer front), port+stbd
    wb = corners(4.6)[0][0]
    ys = _lin(0.0, wb, 26)
    for sign, sx in ((1, "L"), (-1, "R")):
        pts, nr = [], []
        for y in ys:
            s, z = base_edge(y)
            z += 0.022
            pts.append(V(ws_s(y, z), sign * y, z))
            nr.append(ws_normal(sign * y, z))
        out.append((f"Canopy_Bar_WsFoot_{sx}", pts, nr, Wm))
        pts, nr = [], []
        for y in _lin(0.0, CK["w_top"] - 0.002, 30):
            s, z = top_edge(y)
            n = ws_normal(sign * y, z)
            k = 3 if y < CK["w_band"] else (2 if y < CK["w_roof"] else 1)
            nc = cab_normal(s, k, 0.5, sign)
            pts.append(V(s, sign * y, z))
            nr.append((n + nc).normalized())
        out.append((f"Canopy_Bar_WsTop_{sx}", pts, nr, W))
        # panel division centre/outer (vertical in plan at y_mid)
        s0, z0 = base_edge(ym)
        s1, z1 = top_edge(ym)
        zz = _lin(z0, z1, 8)
        out.append((f"Canopy_Bar_WsMid_{sx}", [V(ws_s(ym, z), sign * ym, z) for z in zz],
                    [ws_normal(sign * ym, z, 0) + ws_normal(sign * ym, z, 1) for z in zz], W))
        # outer front / corner panel division (F2 = F3)
        (a2, b2, c2), (a3, b3, c3) = PLANES[1], PLANES[2]
        pts, nr = [], []
        for z in np.linspace(3.9, 4.9, 60):
            y = ((a2 - a3) + (c2 - c3) * z) / (b3 - b2)
            if y < 0 or y > CK["w_base"]:
                continue
            s = a2 + b2 * y + c2 * z
            if z < deck_at(s, y) - 0.005:
                continue
            if z > upper_z(s, y) + 0.005:
                break
            if y > corners(s)[0][0] + 0.002 and z < CK["z_wall"]:
                break
            pts.append(V(s, sign * y, z))
            nr.append(ws_normal(sign * y, z, 1) + ws_normal(sign * y, z, 2))
        if len(pts) >= 2:
            out.append((f"Canopy_Bar_WsCorner_{sx}", pts, nr, W))
        # raked front edge of the side wall (corner panel meets the wall)
        pts, nr = [], []
        for u in _lin(0.0, 1.0, 10):
            s = cab_ws_s(0, u)
            pts.append(cab_point(s, 0, u, sign))
            nr.append(cab_normal(s, 0, u, sign) + ws_normal(sign * cab_yz(s, 0, u)[0], cab_yz(s, 0, u)[1], 2))
        out.append((f"Canopy_Bar_WallFront_{sx}", pts, nr, W))
        # transom across the windscreen at the height of the wall top
        zw = CK["z_wall"]
        pts, nr = [], []
        for y in _lin(0.0, 1.3, 40):
            s = ws_s(y, zw)
            if y > corners(s)[0][0] - 0.01 or y > upper_y(s, zw):
                break
            pts.append(V(s, sign * y, zw))
            nr.append(ws_normal(sign * y, zw))
        if len(pts) >= 2:
            out.append((f"Canopy_Bar_WsTransom_{sx}", pts, nr, W))
    # centre post
    s0, z0 = base_edge(0.0)
    s1, z1 = top_edge(0.0)
    zz = _lin(z0, z1, 6)
    out.append(("Canopy_Bar_WsCentre", [V(ws_s(0, z), 0, z) for z in zz],
                [ws_normal(0.001, z) + ws_normal(-0.001, z) for z in zz], W))

    # --- cabin: longitudinal bars ------------------------------------------
    def along(nm, k, u, sign, w, s_from=None):
        s0 = cab_ws_s(k, u) if s_from is None else s_from
        ss = _lin(s0, s_end, max(4, int((s_end - s0) / 0.15)))
        return (nm, [cab_point(s, k, u, sign) for s in ss], [cab_normal(s, k, u, sign) for s in ss], w)

    for sign, sx in ((1, "L"), (-1, "R")):
        out.append(along(f"Canopy_Bar_Sill_{sx}", 0, 0.05, sign, Wm))
        out.append(along(f"Canopy_Bar_WallTop_{sx}", 1, 0.0, sign, W))
        out.append(along(f"Canopy_Bar_RoofEdge_{sx}", 2, 0.0, sign, W))
        out.append(along(f"Canopy_Bar_RoofBand_{sx}", 3, 0.0, sign, W))
        for j, yr in enumerate(CK["roof_rows"]):
            u = (CK["w_roof"] - yr) / (CK["w_roof"] - CK["w_band"])
            out.append(along(f"Canopy_Bar_RoofRow{j}_{sx}", 2, u, sign, W * 0.8))

        # --- cabin: transverse bars (pane divisions) ---------------------------
        def across(nm, s, k, w, u0=0.0, u1=1.0):
            uu = _lin(u0, u1, 6)
            return (nm, [cab_point(s, k, u, sign) for u in uu], [cab_normal(s, k, u, sign) for u in uu], w)

        lo = CK["lower"]
        for i in range(len(lo) - 1):
            s = 0.5 * (lo[i][1] + lo[i + 1][0])
            w = Wm if abs(s - 5.805) < 0.01 else W * 0.9
            out.append(across(f"Canopy_Bar_Wall{i}_{sx}", s, 0, w))
        up = CK["upper"]
        for i in range(len(up) - 1):
            s = 0.5 * (up[i][1] + up[i + 1][0])
            out.append(across(f"Canopy_Bar_Chamfer{i}_{sx}", s, 1, W * 0.9))
        rf = CK["roof"]
        for i in range(len(rf) - 1):
            s = 0.5 * (rf[i][1] + rf[i + 1][0])
            out.append(across(f"Canopy_Bar_Roof{i}_{sx}", s, 2, W * 0.8))
    # rear frame: the whole outline at the back
    s = s_end - Wm * 0.5
    pts, nr = [], []
    for sign in (1, -1):
        seq = [(k, u) for k in range(4) for u in _lin(0.0, 1.0, 5)[:-1]] + [(3, 1.0)]
        if sign < 0:
            seq = list(reversed(seq))[1:]
        for k, u in seq:
            pts.append(cab_point(s, k, u, sign))
            nr.append(cab_normal(s, k, u, sign))
    out.append(("Canopy_Bar_Rear", pts, nr, Wm))
    return out


def upper_y(s, z):
    """Half-width of the cabin at height z (wall / chamfer / roof)."""
    cs = corners(s)
    for k in range(4):
        (y0, z0), (y1, z1) = cs[k], cs[k + 1]
        if z0 - 1e-9 <= z <= z1 + 1e-9 and z1 > z0:
            return y0 + (y1 - y0) * (z - z0) / (z1 - z0)
    return 0.0


# ---------------------------------------------------------------------------
# assembly
# ---------------------------------------------------------------------------

def build(coll, mats, hull, game=True):
    """hull: the clean hull solid (used to trim the canopy foot; not modified)."""
    cap = bpy.data.materials.get("H8K_CanopyCap") or bl.principled("H8K_CanopyCap", (0.2, 0.2, 0.2), 0.8)
    glass = mats["glass"] if game else mats["frame"]
    sol = cabin_loft("Canopy" if not game else "Canopy_Glass", coll, S_LOFT0, S_END,
                     [glass, mats["frame"], cap])
    mk.boolean(sol, panel_boxes(coll, glass))
    bars = []
    for nm, pts, nr, w in bar_paths():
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
    objs = []
    if game:
        # open glass shell: drop the foot and rear faces; the skinned roof band
        # goes with the frame
        bm = bmesh.new()
        bm.from_mesh(sol.data)
        names = [m.name if m else "" for m in sol.data.materials]
        kill = [f for f in bm.faces if names[f.material_index].startswith(("H8K_CanopyCap", "H8K_Skin"))]
        bmesh.ops.delete(bm, geom=kill, context="FACES")
        band = [f for f in bm.faces if names[f.material_index] == mats["frame"].name]
        bm2 = bm.copy()
        bmesh.ops.delete(bm, geom=band, context="FACES")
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
        mk.shade(sol, 20.0)
        frame = bl.join(bars + [rob], "Canopy_Frame")
        mk.shade(frame, 30.0)
        objs = [sol, frame]
    else:
        mk.shade(sol, 20.0)
        objs = [sol] + bars
    return objs


def _solidify(ob, t):
    m = ob.modifiers.new("solid", "SOLIDIFY")
    m.thickness = t
    m.offset = -1.0
    bl.apply_modifiers(ob)
