"""Car body shell, openings, doors, glazing for KiHa 101."""
import math

import bmesh
import bpy
from mathutils import Vector

from lib import bl
from kiha101 import spec as S


# ---------------------------------------------------------------------------
# solids
# ---------------------------------------------------------------------------

def _solid_from_rings(name, coll, rings):
    bm = bmesh.new()
    vr = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(rings[0])
    for a, b in zip(vr[:-1], vr[1:]):
        for j in range(n):
            k = (j + 1) % n
            bm.faces.new((a[j], a[k], b[k], b[j]))
    bm.faces.new(vr[0])
    bm.faces.new(vr[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bl.from_bm(name, bm, coll)


def _end_rings(loop, xe, samples, extra=()):
    """Rings of a body solid: end A edge shape, straight middle rings at the
    x positions `extra`, end B edge shape (S.end_samples per profile point)."""

    def ring(sgn, i):
        out = []
        for p, (d, uv) in zip(loop, samples):
            u, v = uv[i]
            out.append((sgn * (xe - v), p[0] + d[0] * u, p[1] + d[1] * u))
        return out

    k = S.END_K
    rings = [ring(-1, i) for i in range(k, -1, -1)]
    rings += [[(x, p[0], p[1]) for p in loop] for x in sorted(extra)]
    rings += [ring(1, i) for i in range(0, k + 1)]
    return rings


# straight cuts through the end faces, laid through every end opening, so
# that no face of a boolean operand gets a hole punched into it (MANIFOLD
# rebuilds a face with a hole as one self-touching n-gon -> shading spikes)
END_SPLIT_Y = (0.0, -(S.FRONT_WIN[1][0] + S.FRONT_WIN[1][1]) / 2, (S.FRONT_WIN[1][0] + S.FRONT_WIN[1][1]) / 2)
END_SPLIT_Z = ((S.FRONT_WIN_Z[0] + S.FRONT_WIN_Z[1]) / 2,)


def split_end_faces(ob, x_min):
    """Bisect the faces facing along +-X that lie at |x| >= x_min."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    planes = [((0, y, 0), (0, 1, 0)) for y in END_SPLIT_Y] + [((0, 0, z), (0, 0, 1)) for z in END_SPLIT_Z]
    for co, no in planes:
        fs = [f for f in bm.faces if abs(f.normal.x) > 0.95 and abs(f.calc_center_median().x) >= x_min]
        if not fs:
            continue
        geom = fs + list({e for f in fs for e in f.edges}) + list({v for f in fs for v in f.verts})
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=no)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def outer_solid(coll, extra_x=()):
    loop = S.full_profile()
    ob = _solid_from_rings("body_outer", coll, _end_rings(loop, S.XE, S.end_samples(), extra=extra_x))
    return split_end_faces(ob, S.XE - 0.001)


def inner_solid(coll, wall=S.WALL, end_wall=S.END_WALL, open_bottom=None, name="body_inner"):
    """Cavity solid.  Its end edges follow the outer ones keeping `wall`
    (chamfered corners: parallel chamfer; hood: radius r - wall), so the
    shell never gets thinner than `wall`.  open_bottom=z extends the floor
    points down to z (used for the 3D-print shell)."""
    base = S.full_profile()
    loop = S.offset_loop(base, wall)
    if open_bottom is not None:
        zmin = min(p[1] for p in loop)
        loop = [(y, open_bottom if z < zmin + 0.02 else z) for y, z in loop]
    rings = _end_rings(loop, S.XE - end_wall, S.end_samples(wall, end_wall))
    ob = _solid_from_rings(name, coll, rings)
    return split_end_faces(ob, S.XE - end_wall - 0.001)


# ---------------------------------------------------------------------------
# cutters
# ---------------------------------------------------------------------------

def side_windows_x():
    pitch = (S.WIN_X1 - S.WIN_X0) / S.WIN_N
    gap = pitch - S.WIN_W
    out = []
    for i in range(S.WIN_N):
        x0 = S.WIN_X0 + i * pitch + gap / 2
        out.append((x0, x0 + S.WIN_W))
    return out


def side_openings():
    """List of (name, side, x0, x1, z0, z1, r) for both sides."""
    ops = []
    for nm, (x0, x1, z0, z1, r) in S.SIDE_OPEN.items():
        ops.append((nm, +1, x0, x1, z0, z1, r))
        ops.append((nm, -1, -x1, -x0, z0, z1, r))
    for i, (x0, x1) in enumerate(side_windows_x()):
        ops.append((f"window{i}", +1, x0, x1, S.WIN_Z0, S.WIN_Z1, S.WIN_R))
        ops.append((f"window{i}", -1, -x1, -x0, S.WIN_Z0, S.WIN_Z1, S.WIN_R))
    return ops


def end_openings():
    """(name, end_sign, y0, y1, z0, z1, r). Same y layout at both ends."""
    ops = []
    for e in (+1, -1):
        for i, (y0, y1) in enumerate(S.FRONT_WIN):
            ops.append((f"front_window{i}", e, y0, y1, S.FRONT_WIN_Z[0], S.FRONT_WIN_Z[1], S.FRONT_WIN_R))
        gy, gz0, gz1 = S.GANG_IN
        ops.append(("gangway", e, -gy, gy, gz0, gz1, 0.03))
    return ops


def _cutter_side(coll, x0, x1, z0, z1, r, side):
    pts = bl.rrect(x1 - x0, z1 - z0, r, 4, (x0 + x1) / 2, (z0 + z1) / 2)
    y0, y1 = (1.15, 1.9) if side > 0 else (-1.9, -1.15)
    return bl.prism("cut", coll, pts, "XZ", y0, y1)


def _cutter_end(coll, y0, y1, z0, z1, r, e):
    pts = bl.rrect(y1 - y0, z1 - z0, r, 4, (y0 + y1) / 2, (z0 + z1) / 2)
    x0, x1 = (S.XE - 0.4, S.XE + 0.4) if e > 0 else (-S.XE - 0.4, -S.XE + 0.4)
    return bl.prism("cut", coll, pts, "YZ", x0, x1)


# ---------------------------------------------------------------------------
# shell
# ---------------------------------------------------------------------------

def band_top_profile():
    """(y, z) of the outer roof polyline across the centre band."""
    hw = S.COLUMN_HW
    return sorted((p for p in S.full_profile() if abs(p[0]) <= hw + 1e-6 and p[1] > 3.0), key=lambda p: p[0])


def centre_band(coll, name="band"):
    """Centre band of end B: the full-height raised panel carrying the
    gangway and the headlights.  It stands S.BAND_D proud of the window
    panels from the bottom of the gangway frame up to the roof, where it
    turns back into the roof with radius COLUMN_R, filling the hood over the
    gangway (photos 101-2, 101-7: the band continues unbroken from the
    headlights down past the gangway door)."""
    xf = S.XE + S.BAND_D
    xb = S.XE - 0.42
    r = S.COLUMN_R
    z0 = S.BAND_Z0
    lift = 0.0012                      # sit a hair above the roof polyline

    def slice_(y, zr):
        zt = zr + lift
        prof = [(xb, z0), (xf, z0), (xf, zt - r)]
        for i in range(1, 8):
            a = math.radians(90 * i / 8)
            prof.append((xf - r + r * math.cos(a), zt - r + r * math.sin(a)))
        prof += [(S.XE - S.TOP_RX - 0.02, zt), (S.XE - S.TOP_RX - 0.08, zr - 0.02), (xb, zr - 0.02)]
        return [(x, y, z) for x, z in prof]

    tops = band_top_profile()
    bm = bmesh.new()
    sl = [[bm.verts.new(p) for p in slice_(y, z)] for y, z in tops]
    n = len(sl[0])
    for a, b in zip(sl[:-1], sl[1:]):
        for j in range(n):
            k = (j + 1) % n
            bm.faces.new((a[j], a[k], b[k], b[j]))
    bm.faces.new(sl[0])
    bm.faces.new(sl[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # soften the visible outer edges of the band: the two front vertical
    # edges and the edges along the top arc
    hw = S.COLUMN_HW
    side_vis = set()
    for j in (0, -1):
        ring = sl[j]
        for i in range(1, 10):          # (xf, z0) -> up the front -> arc -> flat top
            side_vis.add(frozenset((ring[i], ring[i + 1])))
    es = [e for e in bm.edges if frozenset(e.verts) in side_vis]
    bmesh.ops.bevel(bm, geom=es, offset=0.015, segments=3, affect="EDGES", profile=0.5, clamp_overlap=True)
    ob = bl.from_bm(name, bm, coll)
    return split_end_faces(ob, xf - 0.001)


column_block = centre_band   # old name (export.py)


def _surface_bvh(objs):
    from mathutils.bvhtree import BVHTree
    bm = bmesh.new()
    for o in objs:
        bm.from_mesh(o.data)
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    return bvh


def build_shell(coll, mat_body, mat_inner):
    xs = []
    for (_, side, x0, x1, *_r) in side_openings():
        xs += [x0 - 0.02, x1 + 0.02]
    xs += [i * 0.75 - 7.5 for i in range(21)]
    xs = sorted(set(round(x, 3) for x in xs if abs(x) < S.XE - 0.25))
    shell = outer_solid(coll, extra_x=xs)
    colB = centre_band(coll)
    colA = centre_band(coll, "bandA")
    bl.transform_mesh(colA, _rotz180())
    bl.boolean(shell, [colB, colA], "UNION")
    # the exterior surface before hollowing/cutting: faces of the final
    # shell lying on it are painted, everything else (cavity, reveals) is
    # interior finish
    outer_bvh = _surface_bvh([shell])
    inner = inner_solid(coll)
    bl.boolean(shell, [inner], "DIFFERENCE")
    cutters = []
    for (_, side, x0, x1, z0, z1, r) in side_openings():
        cutters.append(_cutter_side(coll, x0, x1, z0, z1, r, side))
    for (_, e, y0, y1, z0, z1, r) in end_openings():
        cutters.append(_cutter_end(coll, y0, y1, z0, z1, r, e))
    bl.boolean(shell, cutters, "DIFFERENCE")
    shell.name = "Body_Shell"
    me = shell.data
    me.materials.clear()
    me.materials.append(mat_body)
    me.materials.append(mat_inner)
    for f in me.polygons:
        hit = outer_bvh.find_nearest(f.center)
        f.material_index = 0 if (hit[0] is not None and hit[3] < 0.004) else 1
    bl.shade(shell, 32)
    return shell


# ---------------------------------------------------------------------------
# door leaves / glazing
# ---------------------------------------------------------------------------

def _conform_side(ob, side, inset, zcuts=(1.0, 1.06, 1.12, 1.18, 1.25, 1.32)):
    """Map local y (0 = outer face, negative inward) onto the curved body side."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for z in zcuts:
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=(0, 0, z), plane_no=(0, 0, 1))
    for v in bm.verts:
        y = S.side_y(v.co.z) - inset + v.co.y
        v.co.y = y * side
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def side_leaf(name, coll, side, x0, x1, z0, z1, r, win, mat, inset=0.014, thick=0.03, gap=0.006):
    """Door leaf filling a side opening (x0..x1, z0..z1) with a window hole."""
    w, h = x1 - x0 - 2 * gap, z1 - z0 - 2 * gap
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    outer = bl.rrect(w, h, max(0.004, r - gap), 4, cx, cz)
    wx0, wx1, wz0, wz1, wr = win
    inner = bl.rrect(wx1 - wx0, wz1 - wz0, wr, 4, (wx0 + wx1) / 2, (wz0 + wz1) / 2)
    ob = bl.ring_prism(name, coll, outer, inner, "XZ", -thick, 0.0, mat)
    _conform_side(ob, side, inset)
    bl.shade(ob, 40)
    return ob


def side_plate(name, coll, side, pts, d0, d1, inset, mat):
    ob = bl.prism(name, coll, pts, "XZ", d0, d1, mat)
    _conform_side(ob, side, inset)
    bl.shade(ob, 40)
    return ob


def side_gasket(name, coll, side, x0, x1, z0, z1, r, mat, width=0.022, depth=0.045, inset=0.0):
    outer = bl.rrect(x1 - x0 + 0.004, z1 - z0 + 0.004, r + 0.002, 4, (x0 + x1) / 2, (z0 + z1) / 2)
    inner = bl.rrect(x1 - x0 - 2 * width, z1 - z0 - 2 * width, max(0.005, r - width), 4,
                     (x0 + x1) / 2, (z0 + z1) / 2)
    ob = bl.ring_prism(name, coll, outer, inner, "XZ", -depth, -0.001, mat)
    _conform_side(ob, side, inset)
    bl.shade(ob, 50)
    return ob


def side_glass(name, coll, side, x0, x1, z0, z1, r, mat, inset=0.03, thick=0.008, grow=0.03):
    pts = bl.rrect(x1 - x0 + 2 * grow, z1 - z0 + 2 * grow, r + grow, 4, (x0 + x1) / 2, (z0 + z1) / 2)
    ob = bl.prism(name, coll, pts, "XZ", -thick, 0.0, mat)
    _conform_side(ob, side, inset)
    bl.shade(ob, 50)
    return ob


def end_gasket(name, coll, e, y0, y1, z0, z1, r, mat, width=0.03, depth=0.06):
    outer = bl.rrect(y1 - y0 + 0.004, z1 - z0 + 0.004, r + 0.002, 4, (y0 + y1) / 2, (z0 + z1) / 2)
    inner = bl.rrect(y1 - y0 - 2 * width, z1 - z0 - 2 * width, max(0.005, r - width), 4,
                     (y0 + y1) / 2, (z0 + z1) / 2)
    x = S.XE
    ob = bl.ring_prism(name, coll, outer, inner, "YZ", x - depth, x - 0.001, mat)
    if e < 0:
        bl.transform_mesh(ob, _rotz180())
    bl.shade(ob, 50)
    return ob


def end_glass(name, coll, e, y0, y1, z0, z1, r, mat, inset=0.025, grow=0.03):
    pts = bl.rrect(y1 - y0 + 2 * grow, z1 - z0 + 2 * grow, r + grow, 4, (y0 + y1) / 2, (z0 + z1) / 2)
    x = S.XE - inset
    ob = bl.prism(name, coll, pts, "YZ", x - 0.01, x, mat)
    if e < 0:
        bl.transform_mesh(ob, _rotz180())
    bl.shade(ob, 50)
    return ob


def _rotz180():
    from mathutils import Matrix
    return Matrix.Rotation(math.pi, 4, "Z")


def build_doors_and_glass(coll, M):
    """Passenger doors, crew doors, glazing and gaskets for both sides."""
    objs = {"doors": [], "glass": [], "gasket": [], "frames": []}
    for (nm, side, x0, x1, z0, z1, r) in side_openings():
        cx = (x0 + x1) / 2
        if nm.startswith("door"):
            ww = 0.58
            win = (cx - ww / 2, cx + ww / 2, 1.96, 2.89, 0.06)
            leaf = side_leaf(f"Door_{nm}_{'L' if side > 0 else 'R'}", coll, side, x0, x1, z0, z1, r, win, M["body"])
            gl = side_glass("glass", coll, side, *win, M["glass_side"], inset=0.03)
            gk = side_gasket("gasket", coll, side, *win, M["rubber"], width=0.018, depth=0.03, inset=0.014)
            objs["doors"].append(bl.join([leaf, gl, gk], leaf.name))
            # door edge rubber (centre vertical seal on the leading edge) + threshold plate
            seal_x = x0 + 0.004 if (side > 0) == (cx < 0) else x1 - 0.004
            objs["gasket"].append(side_plate("seal", coll, side, bl.rrect(0.012, z1 - z0 - 0.02, 0.0, 1, seal_x, (z0 + z1) / 2),
                                             -0.04, -0.004, 0.0, M["rubber"]))
        elif nm == "crew_door":
            ww = 0.30
            win = (cx - ww / 2, cx + ww / 2, 2.07, 2.86, 0.05)
            leaf = side_leaf(f"CrewDoor_{'L' if side > 0 else 'R'}", coll, side, x0, x1, z0, z1, r, win, M["body"])
            gl = side_glass("glass", coll, side, *win, M["glass_side"], inset=0.03)
            gk = side_gasket("gasket", coll, side, *win, M["rubber"], width=0.016, depth=0.03, inset=0.014)
            objs["doors"].append(bl.join([leaf, gl, gk], leaf.name))
        else:
            objs["glass"].append(side_glass("glass", coll, side, x0, x1, z0, z1, r, M["glass_side"], inset=0.032))
            objs["gasket"].append(side_gasket("gasket", coll, side, x0, x1, z0, z1, r, M["rubber"], width=0.024))
            if nm.startswith("window"):
                # sash divider: these windows are fixed double glazing; add the
                # thin inner aluminium frame line visible through the glass
                cx_, cz_ = (x0 + x1) / 2, (z0 + z1) / 2
                sash = bl.ring_prism("sash", coll,
                                     bl.rrect(x1 - x0 - 0.04, z1 - z0 - 0.04, max(0.01, r - 0.02), 4, cx_, cz_),
                                     bl.rrect(x1 - x0 - 0.075, z1 - z0 - 0.075, max(0.008, r - 0.035), 4, cx_, cz_),
                                     "XZ", -0.052, -0.044, M["alu"])
                _conform_side(sash, side, 0.0)
                bl.shade(sash, 40)
                objs["frames"].append(sash)
    for (nm, e, y0, y1, z0, z1, r) in end_openings():
        if nm.startswith("front_window"):
            objs["glass"].append(end_glass("glass", coll, e, y0, y1, z0, z1, r, M["glass_front"]))
            objs["gasket"].append(end_gasket("gasket", coll, e, y0, y1, z0, z1, r, M["rubber"],
                                             width=S.FRONT_FRAME_W))
    # gangway doors
    XB = S.XE + S.BAND_D      # gangway is set in the raised centre band
    for e in (+1, -1):
        hw, gz0, gz1 = S.GANG_DOOR
        ww, wz0, wz1 = S.GANG_WIN
        wc = (wz0 + wz1) / 2
        outer = bl.rrect(2 * hw, gz1 - gz0, 0.03, 4, 0.0, (gz0 + gz1) / 2)
        inner = bl.rrect(2 * ww, wz1 - wz0, 0.07, 4, 0.0, wc)
        leaf = bl.ring_prism(f"GangwayDoor_{'B' if e > 0 else 'A'}", coll, outer, inner, "YZ",
                             XB - 0.075, XB - 0.035, M["gangdoor"])
        g = bl.prism("glass", coll, bl.rrect(2 * ww + 0.04, wz1 - wz0 + 0.04, 0.09, 4, 0.0, wc), "YZ",
                     XB - 0.065, XB - 0.058, M["glass_side"])
        gk = bl.ring_prism("gasket", coll, bl.rrect(2 * ww + 0.02, wz1 - wz0 + 0.02, 0.08, 4, 0.0, wc),
                           bl.rrect(2 * ww - 0.02, wz1 - wz0 - 0.02, 0.06, 4, 0.0, wc), "YZ",
                           XB - 0.07, XB - 0.03, M["rubber"])
        # folded gangway foot plate (渡り板, hinged at the bottom, painted blue,
        # with a rounded top edge), handle, hinges
        fp = bl.rrect(0.60, 0.34, 0.05, 4, 0.0, gz0 + 0.20)
        plate = bl.prism("footplate", coll, fp, "YZ", XB - 0.04, XB - 0.005, M["gangdoor"])
        bl.bevel_mod(plate, 0.006, 2, 40)
        bolts = [bl.cyl("fp_bolt", coll, 0.009, 0.008, (XB - 0.002, y, gz0 + 0.30), "X", 8, M["steel_dark"])
                 for y in (-0.24, -0.08, 0.08, 0.24)]
        hinge = bl.cyl("hinge", coll, 0.018, 0.6, (XB - 0.02, 0.0, gz0 + 0.04), "Y", 12, M["steel_dark"])
        handle = bl.box("handle", coll, (0.03, 0.03, 0.16), (XB - 0.02, hw - 0.075, 2.25), M["chrome"],
                        bevel=0.008)
        dh = [bl.cyl("doorhinge", coll, 0.014, 0.12, (XB - 0.03, -hw + 0.01, z), "Z", 10, M["steel_dark"])
              for z in (1.5, 2.9)]
        dh += bolts
        parts = [leaf, g, gk, plate, hinge, handle] + dh
        if e < 0:
            for p in parts:
                bl.transform_mesh(p, _rotz180())
        objs["doors"].append(bl.join(parts, leaf.name))
    return objs
