"""Cockpit canopy (操縦席風防) of the H6K5: a separate part on the deck.

The H6K flight deck is a flat-paned greenhouse.  It is modelled exactly as
a convex polyhedron, the intersection of half-spaces:
  * the cabin section extruded along the hull (spec.CANOPY['section']):
    a sill band flush with the hull side at the shoulder, the leaning side
    wall that carries the side panes, a chamfer and the flat roof
  * the windscreen: a V of two inner facets (centre post on the deck at
    s 3.27, rising to the roof front at s 3.60) and two steep outer facets
    swept back to the corner posts at s ~3.95 (the quarter lights seen in
    the side view)
  * the sloping rear fairing (roof end s 5.65 down to the deck at 6.10)
Every pane is the part of its facet that lies at least one bar width inside
all the other facets (Sutherland-Hodgman clipping in the facet plane), so
the frame bars are what is left of the solid between the panes.
"""
import math

import bmesh
import numpy as np
from mathutils import Vector

import spec as S
from geom import P
import mk

C = S.CANOPY
SKIN = 0.03                     # shell thickness (game)
FLOOR_Z = 1.80                  # cockpit floor (cavity bottom)
CAV_S0, CAV_S1 = 3.25, 6.05     # cavity: instrument bulkhead .. rear of the canopy
CAV_HALF = 1.00                 # cavity half-width (inside the hull walls)


def _n(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def _plane3(a, b, c, outward_hint):
    a, b, c = (np.asarray(x, float) for x in (a, b, c))
    n = _n(np.cross(b - a, c - a))
    if n @ np.asarray(outward_hint, float) < 0:
        n = -n
    return (a, n)


def _mirror(pl):
    p, n = pl
    return (p * [1, -1, 1], n * [1, -1, 1])


def sec_wall_y(z):
    """Half-width of the side wall (sill band / upper wall) at height z."""
    sec = C["section"]
    for (y0, z0), (y1, z1) in zip(sec[:-1], sec[1:]):
        if z0 <= z <= z1:
            return y0 + (y1 - y0) * (z - z0) / (z1 - z0)
    return sec[0][0] if z < sec[0][1] else 0.0


def key_points():
    """Windscreen posts (aircraft coordinates s, y, z): centre post foot F0
    and top T0, mid post top Mt and foot Mf, corner post top Ct.  The inner
    facet holds the centre and mid posts; the outer facet the mid post and
    the corner post, so every post rakes back like the centre one."""
    zr = C["z_roof"]
    sec = C["section"]
    F0 = np.array([C["s_foot"], 0.0, C["z_foot"]])
    T0 = np.array([C["s_roof"], 0.0, zr])
    ym = C["mid"][1]
    Mt = np.array([C["mid"][0], ym, zr - (zr - sec[3][1]) * ym / sec[3][0]])
    n = _n(np.cross(T0 - F0, Mt - F0))
    # mid post foot: on the inner facet, 0.25 m below the roof
    zf = Mt[2] - 0.245
    s_f = F0[0] - (n[1] * (ym - F0[1]) + n[2] * (zf - F0[2])) / n[0]
    Mf = np.array([s_f, ym, zf])
    Ct = np.array([C["corner"][0], sec[2][0], sec[2][1]])
    return F0, T0, Mt, Mf, Ct


def planes(inset=0.0, cavity=False):
    """Dict name -> (point, outward normal) in aircraft coordinates."""
    sec = C["section"]
    pl = {}
    # cabin section edges (port) and their mirrors
    for k, ((y0, z0), (y1, z1)) in enumerate(zip(sec[:-1], sec[1:])):
        n = _n((0.0, z1 - z0, -(y1 - y0)))
        pl[f"sec{k}_L"] = (np.array([0.0, y0, z0]), n)
        pl[f"sec{k}_R"] = _mirror(pl[f"sec{k}_L"])
    pl["bottom"] = (np.array([0.0, 0.0, sec[0][1]]), np.array([0.0, 0.0, -1.0]))
    F0, T0, Mt, Mf, Ct = key_points()
    pl["ws_in_L"] = _plane3(F0, T0, Mt, (-1, 0.2, 0.5))
    pl["ws_in_R"] = _mirror(pl["ws_in_L"])
    pl["ws_out_L"] = _plane3(Mf, Mt, Ct, (-1, 0.6, 0.3))
    pl["ws_out_R"] = _mirror(pl["ws_out_L"])
    sr, zr, se, ze = C["s_roof_end"], C["z_roof"], C["s_rear"], C["z_rear"]
    pl["rear"] = (np.array([sr, 0.0, zr]), _n((zr - ze, 0.0, se - sr)))
    # hip planes: cut the rear corners of the box down to the hull shoulder,
    # from the wall top behind the last pane (side view) to the deck centre
    s_last = C["panes"][-1][1]
    pl["hip_L"] = _plane3((s_last + 0.05, sec[2][0], sec[2][1]), (se + 0.18, sec[1][0] + 0.01, 2.45),
                          (se, 0.0, ze), (1, 0.3, 1))
    pl["hip_R"] = _mirror(pl["hip_L"])
    pl["end"] = (np.array([se + 0.35, 0.0, 0.0]), np.array([1.0, 0.0, 0.0]))
    pl["front"] = (np.array([2.9, 0.0, 0.0]), np.array([-1.0, 0.0, 0.0]))
    # chin: below the windscreen the part must not run forward along the
    # narrowing hull side (keeps the corner post foot at the shoulder)
    pl["chin"] = (np.array([3.60, 0.0, 2.50]), _n((-1.0, 0.0, -1.2)))
    out = {}
    for k, (p, n) in pl.items():
        out[k] = (p - n * inset, n)
    if cavity:
        # inside the hull: no chin, bounded by the hull walls instead
        del out["chin"]
        out["wall_L"] = (np.array([0.0, CAV_HALF, 0.0]), np.array([0.0, 1.0, 0.0]))
        out["wall_R"] = (np.array([0.0, -CAV_HALF, 0.0]), np.array([0.0, -1.0, 0.0]))
        out["bottom"] = (np.array([0.0, 0.0, FLOOR_Z]), np.array([0.0, 0.0, -1.0]))
        out["front"] = (np.array([CAV_S0, 0.0, 0.0]), np.array([-1.0, 0.0, 0.0]))
        out["end"] = (np.array([CAV_S1, 0.0, 0.0]), np.array([1.0, 0.0, 0.0]))
    return out


def polyhedron_points(pls, eps=1e-7):
    """Vertices of the convex polyhedron {x : n.(x-p) <= 0 for all planes}."""
    items = list(pls.values())
    N = np.array([n for _, n in items])
    D = np.array([n @ p for p, n in items])
    pts = []
    m = len(items)
    for i in range(m):
        for j in range(i + 1, m):
            for k in range(j + 1, m):
                A = N[[i, j, k]]
                if abs(np.linalg.det(A)) < 1e-9:
                    continue
                x = np.linalg.solve(A, D[[i, j, k]])
                if np.all(N @ x - D <= 1e-6):
                    if not any(np.linalg.norm(x - q) < 1e-5 for q in pts):
                        pts.append(x)
    return pts


def convex_solid(name, coll, pls, mat=None):
    pts = polyhedron_points(pls)
    bm = bmesh.new()
    vs = [bm.verts.new(P(*p)) for p in pts]
    bmesh.ops.convex_hull(bm, input=vs)
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(0.05), verts=bm.verts[:], edges=bm.edges[:])
    return mk.to_object(name, bm, coll, mat)


# ---------------------------------------------------------------------------
# panes: convex polygons in a facet plane
# ---------------------------------------------------------------------------

def _basis(n):
    n = _n(n)
    a = np.array([0.0, 0.0, 1.0]) if abs(n[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    u = _n(np.cross(a, n))
    v = np.cross(n, u)
    return u, v


def clip_polygon(poly, keep):
    """Sutherland-Hodgman: keep(x) -> signed value (<= 0 inside)."""
    out = []
    m = len(poly)
    for i in range(m):
        a, b = poly[i], poly[(i + 1) % m]
        fa, fb = keep(a), keep(b)
        if fa <= 0:
            out.append(a)
        if (fa <= 0) != (fb <= 0):
            t = fa / (fa - fb)
            out.append(a + (b - a) * t)
    return out


def pane(facet, others, bar, extra=()):
    """Pane polygon (list of 3-D points) on plane `facet` = (p, n), inside all
    `others` planes by `bar`, and inside the `extra` half-spaces (p, n)."""
    p0, n0 = facet
    u, v = _basis(n0)
    big = 6.0
    poly = [p0 + u * a + v * b for a, b in ((-big, -big), (big, -big), (big, big), (-big, big))]
    for p, n in others:
        poly = clip_polygon(poly, lambda x, p=p, n=n: n @ (x - p) + bar)
        if len(poly) < 3:
            return []
    for p, n in extra:
        poly = clip_polygon(poly, lambda x, p=p, n=n: n @ (x - np.asarray(p, float)))
        if len(poly) < 3:
            return []
    return poly


def round_poly(poly, r, n=4):
    """Fillet the corners of a convex polygon (keeps it planar)."""
    a = [np.asarray(p, float) for p in poly]
    out = []
    m = len(a)
    for i in range(m):
        p0, p1, p2 = a[i - 1], a[i], a[(i + 1) % m]
        e0, e1 = p0 - p1, p2 - p1
        l0, l1 = np.linalg.norm(e0), np.linalg.norm(e1)
        if l0 < 1e-6 or l1 < 1e-6:
            continue
        d = min(r, 0.45 * l0, 0.45 * l1)
        q0, q2 = p1 + e0 / l0 * d, p1 + e1 / l1 * d
        for k in range(n + 1):
            t = k / n
            out.append((1 - t) ** 2 * q0 + 2 * t * (1 - t) * p1 + t * t * q2)
    return out


def prism(name, coll, poly, n, d_out, d_in, mat=None, mat_side=None):
    """Closed prism over a planar polygon from +d_out to -d_in along n."""
    n = _n(n)
    bm = bmesh.new()
    top = [bm.verts.new(P(*(p + n * d_out))) for p in poly]
    bot = [bm.verts.new(P(*(p - n * d_in))) for p in poly]
    m = len(poly)
    bm.faces.new(top)
    bm.faces.new(list(reversed(bot)))
    for i in range(m):
        j = (i + 1) % m
        f = bm.faces.new((top[i], bot[i], bot[j], top[j]))
        f.material_index = 1 if mat_side is not None else 0
    ob = mk.to_object(name, bm, coll, mat)
    if mat_side is not None:
        ob.data.materials.append(mat_side)
    return ob


def pane_list():
    """[(name, polygon, normal)] for every pane of the canopy.  Each pane is
    clipped one bar width inside the facets that frame it with a post or bar
    (steep dihedral angles); shallow joints (wall/chamfer/roof) use explicit
    bounds instead."""
    pl = planes()
    bar = C["bar"]
    out = []
    z_sill, z_head = C["pane_z"]
    for sx, sgn, ox in (("L", 1, "R"), ("R", -1, "L")):
        def get(*ks):
            return [pl[k.replace("#", sx).replace("@", ox)] for k in ks]
        # windscreen inner facet: centre post, mid post, roof front bar, sill
        k = f"ws_in_{sx}"
        poly = pane(pl[k], get("ws_in_@", "ws_out_#", "sec3_#"), 0.8 * bar,
                    extra=[((0, 0, 2.87), (0, 0, -1))])
        out.append((f"Windscreen_{sx}", poly, pl[k][1]))
        # outer facet: quarter light between the mid post and the corner post
        k = f"ws_out_{sx}"
        poly = pane(pl[k], get("ws_in_#", "sec1_#", "sec3_#"), bar,
                    extra=[((0, 0, 2.68), (0, 0, -1))])
        out.append((f"QuarterLight_{sx}", poly, pl[k][1]))
        # side panes on the upper wall: the triangular front pane behind the
        # raked corner post, then the pilots' pane and two smaller panes
        k = f"sec1_{sx}"
        s_q = C["panes"][0][0] - 2 * bar
        poly = pane(pl[k], get("ws_out_#"), bar,
                    extra=[((s_q, 0, 0), (1, 0, 0)), ((0, 0, z_sill), (0, 0, -1)), ((0, 0, z_head), (0, 0, 1))])
        out.append((f"SidePaneQ_{sx}", poly, pl[k][1]))
        for i, (s0, s1) in enumerate(C["panes"]):
            ex = [((s0, 0, 0), (-1, 0, 0)), ((s1, 0, 0), (1, 0, 0)),
                  ((0, 0, z_sill), (0, 0, -1)), ((0, 0, z_head), (0, 0, 1))]
            poly = pane(pl[k], get("ws_out_#", "rear", "hip_#"), bar, extra=ex)
            out.append((f"SidePane{i}_{sx}", poly, pl[k][1]))
        # glazed front part of the roof
        r0, r1 = C["roof_glass"]
        k = f"sec3_{sx}"
        poly = pane(pl[k], get("ws_in_#", "ws_out_#"), bar,
                    extra=[((r1, 0, 0), (1, 0, 0)), ((0, sgn * 0.025, 0), (0, -sgn, 0)),
                           ((0, sgn * 0.80, 0), (0, sgn, 0))])
        out.append((f"RoofPane_{sx}", poly, pl[k][1]))
    return [(nm, round_poly(p, 0.02), n) for nm, p, n in out if len(p) >= 3]


# ---------------------------------------------------------------------------
# details
# ---------------------------------------------------------------------------

def df_loop(coll, mats):
    """Direction-finder loop on a short stalk on the roof (side view)."""
    D = S.DF_LOOP
    zr = C["z_roof"]
    base = P(D["s"], 0, zr - 0.02)
    top = P(D["s"], 0, zr + D["h"])
    objs = [mk.tube("DFLoop_Stalk", coll, [base, top], lambda i: (0.035, 0.022)[i], mats["metal"], seg=10)]
    # ring in the s-z plane (closed torus)
    r = D["r"]
    c = top + Vector((0, 0, r))
    prof = [(0.016 * math.cos(a), r + 0.016 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 9)[:-1]]
    objs.append(mk.revolve_profile("DFLoop_Ring", coll, prof, c, Vector((1, 0, 0)), mats["metal"], seg=36,
                                   closed=True, smooth=60.0))
    # streamlined housing at the foot
    objs.append(mk.revolve_profile("DFLoop_Base", coll,
                                   [(0.0, 0.0), (0.03, 0.05), (0.12, 0.07), (0.24, 0.05), (0.30, 0.0)],
                                   P(D["s"] - 0.15, 0, zr - 0.01), Vector((0, 1, 0)), mats["metal"], seg=16))
    return objs


def roof_hatch_cutters(coll):
    """Shallow grooves outlining the roof escape hatches."""
    out = []
    zr = C["z_roof"]
    for k, (s0, s1, y0, y1) in enumerate(C["hatches"]):
        for sgn, sx in ((1, "L"), (-1, "R")):
            for (a0, a1, b0, b1) in ((s0, s1, y0, y0 + 0.012), (s0, s1, y1 - 0.012, y1),
                                     (s0, s0 + 0.012, y0, y1), (s1 - 0.012, s1, y0, y1)):
                bm = bmesh.new()
                vs = []
                for s in (a0, a1):
                    for y in (b0, b1):
                        for z in (zr - 0.006, zr + 0.05):
                            vs.append(bm.verts.new(P(s, sgn * y, z)))
                bmesh.ops.convex_hull(bm, input=vs)
                out.append(mk.to_object(f"cut_hatch{k}{sx}", bm, coll))
    return out


def cavity_cutter(coll):
    """Cockpit cavity under the canopy (game): canopy inset by SKIN, down to
    the floor and aft to the rear of the canopy."""
    return convex_solid("cut_cockpit", coll, planes(SKIN, cavity=True))


def build(coll, mats, game=True):
    """The canopy part: frame body with pane openings, glass, DF loop."""
    from lib import bl
    objs = []
    body = convex_solid("Canopy", coll, planes(), mats["frame"])
    panes_ = pane_list()
    tmp = bl.collection("_tmp_canopy")
    if game:
        mk.boolean(body, [convex_solid("c_cav", tmp, planes(SKIN))])
        cut = [prism(f"c_{nm}", tmp, p, n, 0.05, 0.10) for nm, p, n in panes_]
    else:
        cut = [prism(f"c_{nm}", tmp, p, n, 0.05, 0.008, None, mats["glass"]) for nm, p, n in panes_]
    cut += roof_hatch_cutters(tmp)
    mk.boolean(body, cut)
    mk.shade(body, 30.0)
    objs.append(body)
    if game:
        for nm, p, n in panes_:
            # glass a little larger than the opening (hidden under the bars)
            c = np.mean(p, axis=0)
            big = [c + (q - c) * 1.0 + _n(q - c) * 0.012 for q in p]
            g = prism(f"Canopy_{nm}_Glass", coll, big, n, -0.006, 0.012, mats["glass"])
            objs.append(g)
    for o in list(tmp.objects):
        import bpy
        bpy.data.objects.remove(o)
    import bpy
    bpy.data.collections.remove(tmp)
    objs += df_loop(coll, mats)
    return objs
