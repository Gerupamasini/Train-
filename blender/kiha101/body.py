"""Car body shell, openings, doors, glazing for KiHa 101."""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from lib import bl, parts
from lib.parts import front as F
from lib.parts import glazing as G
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


def foot_cutters(coll, r, n=12):
    """Prisms (along Y, full width) removing the bottom edge of both car
    ends outside a radius-r arc centred at (XE - FOOT_R, ZB + FOOT_R):
    r = FOOT_R rounds the outer body, r = FOOT_R - wall keeps a cavity
    parallel to it."""
    R = S.FOOT_R
    cx, cz = S.XE - R, S.ZB + R
    arc = [(cx + r * math.cos(math.radians(-90 * i / n)), cz + r * math.sin(math.radians(-90 * i / n)))
           for i in range(n + 1)]                      # (cx + r, cz) ... (cx, cz - r)
    lo, far = S.ZB - 0.6, S.XE + 0.6
    pts = [(far, lo), (far, cz), (cx + r, cz)] + arc[1:] + [(cx, lo)]
    out = []
    for sgn in (1, -1):
        ob = bl.prism("foot_cut", coll, [(sgn * x, z) for x, z in pts], "XZ", -2.0, 2.0)
        out.append(ob)
    return out


def outer_solid(coll, extra_x=()):
    loop = S.full_profile()
    ob = _solid_from_rings("body_outer", coll, _end_rings(loop, S.XE, S.end_samples(), extra=extra_x))
    bl.boolean(ob, foot_cutters(coll, S.FOOT_R), "DIFFERENCE")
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
    bl.boolean(ob, foot_cutters(coll, S.FOOT_R - wall), "DIFFERENCE")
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


def _rotz180():
    return Matrix.Rotation(math.pi, 4, "Z")


# ---------------------------------------------------------------------------
# windows and doors as separate parts (lib.parts.glazing); built on the +Y
# side / end B and point-mirrored
# ---------------------------------------------------------------------------

TUMBLE_CUTS = (1.0, 1.06, 1.12, 1.18, 1.25, 1.32)


def _side_conform(zc):
    """Bend a side part (origin at height zc on the W2 plane) onto the body
    side, including the tumble-home at the bottom."""
    return (lambda z: S.side_y(zc + z) - S.W2), [z - zc for z in TUMBLE_CUTS]


def _window(car, base, sfx, w, h, r, m, glass_inset=0.032, frame_width=0.024, frame_depth=0.045, sash=False,
            glass_role="glass_side", refs=None):
    """Window = frame (gasket) with the glass (and sash) as children; names
    <base>_Frame<sfx> etc.  `refs` holds the parts of an earlier window of
    the same size, whose meshes are shared."""
    M, C = car.M, car.coll("windows")
    size = f"{w * 1000:.0f}x{h * 1000:.0f}"
    out = {}
    if refs is None:
        out["frame"] = car.part(f"{base}_Frame{sfx}", G.gasket(C, M, w, h, r, frame_width, frame_depth), "windows", m,
                                kind=f"WindowFrame_{size}")
        out["glass"] = car.part(f"{base}_Glass{sfx}", G.glass(C, M, w, h, r, glass_inset, role=glass_role), "windows",
                                m, kind=f"WindowGlass_{size}", parent=out["frame"])
        if sash:
            out["sash"] = car.part(f"{base}_Sash{sfx}", G.sash(C, M, w, h, r), "windows", m, kind=f"WindowSash_{size}",
                                   parent=out["frame"])
    else:
        out["frame"] = car.copy(refs["frame"], f"{base}_Frame{sfx}", m)
        for k in ("glass", "sash"):
            if k in refs:
                out[k] = car.copy(refs[k], f"{base}_{k.title()}{sfx}", m, parent=out["frame"])
    return out


def glazing(car):
    """Side windows, cab/small windows and front windows."""
    first = {}
    for nm, (x0, x1, z0, z1, r) in list(S.SIDE_OPEN.items()) + \
            [(f"window{i}", (a, b, S.WIN_Z0, S.WIN_Z1, S.WIN_R)) for i, (a, b) in enumerate(side_windows_x())]:
        if nm.startswith("door") or nm == "crew_door":
            continue
        w, h = x1 - x0, z1 - z0
        m = parts.at(((x0 + x1) / 2, S.W2, (z0 + z1) / 2))
        key = (round(w, 3), round(h, 3), r)
        base = {"cab_window": "CabWindow", "small_window": "SmallWindow"}.get(nm, f"Window{nm[6:]}")
        src = _window(car, base, "_L", w, h, r, m, sash=nm.startswith("window"), refs=first.get(key))
        first.setdefault(key, src)
        _window(car, base, "_R", w, h, r, parts.point_sym(m), refs=src)
    # front windows: the same part turned to face +X (end B) / -X (end A)
    src = None
    w, h = S.FRONT_WIN[0][1] - S.FRONT_WIN[0][0], S.FRONT_WIN_Z[1] - S.FRONT_WIN_Z[0]
    for e, tag in ((1, "B"), (-1, "A")):
        for (y0, y1) in S.FRONT_WIN:
            m = parts.at((S.XE, (y0 + y1) / 2, sum(S.FRONT_WIN_Z) / 2), -90)
            if e < 0:
                m = parts.point_sym(m)
            lr = "L" if (y0 + y1) * e > 0 else "R"
            got = _window(car, "FrontWindow", f"_{lr}_{tag}", w, h, S.FRONT_WIN_R, m, glass_inset=0.025,
                          frame_width=S.FRONT_FRAME_W, frame_depth=0.06, glass_role="glass_front", refs=src)
            src = src or got


def doors(car):
    """Passenger doors, crew door (leaf with glass and gasket as children),
    door edge seals, gangway doors and foot plates."""
    M, C = car.M, car.coll("doors")
    glass_src = {}
    seal = None
    for nm, title in (("door_b", "Door_B"), ("door_a", "Door_A"), ("crew_door", "CrewDoor")):
        x0, x1, z0, z1, r = S.SIDE_OPEN[nm]
        cx, zc, w, h = (x0 + x1) / 2, (z0 + z1) / 2, x1 - x0, z1 - z0
        if nm == "crew_door":
            ww, (wz0, wz1, wr), gw = 0.30, (2.07, 2.86, 0.05), 0.016
        else:
            ww, (wz0, wz1, wr), gw = 0.58, (1.96, 2.89, 0.06), 0.018
        conf, cuts = _side_conform(zc)
        win = (-ww / 2, ww / 2, wz0 - zc, wz1 - zc, wr)
        md = parts.at((cx, S.W2, zc))
        mw = parts.at((cx, S.W2, (wz0 + wz1) / 2))
        leaf = car.part(title + "_L", G.door_leaf(C, M, w, h, r, win, conform=conf, cuts=cuts), "doors", md,
                        kind="CrewDoorLeaf" if nm == "crew_door" else "DoorLeaf", door=nm)
        leaf_r = car.copy(leaf, title + "_R", parts.point_sym(md))
        key = (ww, wz1 - wz0)
        for lf, m in ((leaf, mw), (leaf_r, parts.point_sym(mw))):
            sfx = lf.name[-2:]
            if key not in glass_src:
                glass_src[key] = (
                    car.part(f"{title}_Glass{sfx}", G.glass(C, M, ww, wz1 - wz0, wr, 0.03), "doors", m,
                             kind=f"DoorGlass_{ww * 1000:.0f}x{(wz1 - wz0) * 1000:.0f}", parent=lf),
                    car.part(f"{title}_Gasket{sfx}", G.gasket(C, M, ww, wz1 - wz0, wr, gw, 0.03, 0.014), "doors", m,
                             kind=f"DoorGasket_{ww * 1000:.0f}x{(wz1 - wz0) * 1000:.0f}", parent=lf))
            else:
                g, k = glass_src[key]
                car.copy(g, f"{title}_Glass{sfx}", m, parent=lf)
                car.copy(k, f"{title}_Gasket{sfx}", m, parent=lf)
        if nm != "crew_door":
            # rubber edge seal on the end-side edge of the door
            sx = x1 - 0.004 if cx > 0 else x0 + 0.004
            ms = parts.at((sx, S.W2, zc))
            if seal is None:
                seal = car.part(f"{title}_Seal_L", G.door_seal(C, M, h - 0.02, conform=conf, cuts=cuts), "doors", ms,
                                kind="DoorSeal", parent=leaf)
            else:
                car.copy(seal, f"{title}_Seal_L", ms, parent=leaf)
            car.copy(seal, f"{title}_Seal_R", parts.point_sym(ms), parent=leaf_r)
    # gangway doors in the raised centre band
    hw, gz0, gz1 = S.GANG_DOOR
    ww, wz0, wz1 = S.GANG_WIN
    d = F.gangway_door(C, M, hw, gz1 - gz0, ww, wz0 - gz0, wz1 - gz0)
    m = parts.at((S.XE + S.BAND_D, 0, gz0))
    lb, la = car.ends("GangwayDoor", d["leaf"], "doors", m)
    for k, kind in (("glass", "GangwayDoorGlass"), ("gasket", "GangwayDoorGasket")):
        b = car.part(f"{kind}_B", d[k], "doors", m, kind=kind, end="B", parent=lb)
        car.copy(b, f"{kind}_A", parts.point_sym(m), parent=la, end="A")
    car.ends("GangwayFootPlate", d["footplate"], "doors", m)
