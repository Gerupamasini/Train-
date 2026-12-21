"""Cabin body of the gondola: one closed mesh lofted through the horizontal
sections of spec.BODY (rounded rectangles), with the paint, black frames,
glass, door seams, roof and bumper laid out on the loft grid.  The grid
lines are placed exactly on the band and door edges, so every colour
boundary is a mesh edge.  In LOD0 the glass is recessed into its frame and
the door seams are grooves.  Also the roof fittings (hanger mount, door
drive housing with its lever, drip rail over the door)."""
import math

import bmesh
import numpy as np

import spec as S
from lib import bl

CORNERS = {"C1": (1, 1, 0.0), "C2": (-1, 1, 90.0), "C3": (-1, -1, 180.0), "C4": (1, -1, 270.0)}
MAT_ORDER = ("paint", "frame", "glass", "roof", "bumper", "gap")


def section(z):
    """(A, B, R) of the body section at height z (linear between table rows)."""
    zs = [r[0] for r in S.BODY]
    return tuple(float(np.interp(z, zs, [r[k] for r in S.BODY])) for k in (1, 2, 3))


def door_u():
    """Door-side stations: fractions of the half straight length at the belt."""
    A, B, R = section(S.Z["belt"])
    L = A - R
    D = S.DOOR
    du, s, f, g, p = D["half"] / L, D["seam"] / L, D["frame"] / L, D["seam"] / 2 / L, D["post"] / L
    half = [g, g + f, du - f, du, du + s, du + s + p]
    return du, s, f, g, p, [-1.0] + [-x for x in reversed(half)] + half


def stations(lod):
    """Perimeter stations (segment, parameter), counter-clockwise from the
    front centre (+X) seen from above."""
    corner = S.CORNER_DEG[lod]
    st = [("F", 0.0)]
    st += [("C1", a) for a in corner]
    st += [("L", -1.0)]
    st += [("C2", a) for a in corner]
    st += [("Rr", -1.0)]
    st += [("C3", a) for a in corner]
    st += [("Rt", u) for u in door_u()[-1]]
    st += [("C4", a) for a in corner]
    st += [("F", -1.0)]
    return st


def point(seg, p, A, B, R, z):
    a, b = A - R, B - R
    if seg == "F":
        return (A, p * b, z)
    if seg == "L":
        return (-p * a, B, z)
    if seg == "Rr":
        return (-A, -p * b, z)
    if seg == "Rt":
        return (p * a, -B, z)
    sx, sy, a0 = CORNERS[seg]
    t = math.radians(a0 + p)
    return (sx * a + R * math.cos(t), sy * b + R * math.sin(t), z)


def rows():
    zs = {r[0] for r in S.BODY} | set(S.Z.values())
    return sorted(zs)


def column_kinds(st):
    """Kind of each column of the grid (between station j and j+1)."""
    du, s, f, g, p, _ = door_u()
    kinds = []
    n = len(st)
    for j in range(n):
        seg, p0 = st[j]
        seg1, p1 = st[(j + 1) % n]
        if seg1 != seg:
            p1 = 90.0 if seg in CORNERS else 1.0
        mid = (p0 + p1) / 2
        k = "plain"
        if seg in CORNERS:
            if abs(mid - 45.0) < S.PILLAR_DEG / 2 + 1e-6:
                k = "pillar"
        elif seg == "Rt":
            m = abs(mid)
            if m < g:
                k = "seam"
            elif m < g + f:
                k = "leafframe"
            elif m < du - f:
                k = "leaf"
            elif m < du:
                k = "leafframe"
            elif m < du + s:
                k = "seam"
            elif m < du + s + p:
                k = "post"
        kinds.append(k)
    return kinds


def face_mat(kind, z):
    Z = S.Z
    if z < Z["bumper"]:
        return "bumper"
    if kind in ("seam", "leafframe", "leaf"):          # the door
        if z < Z["door0"]:
            return "gap"
        if z > Z["roof"]:
            return "gap" if z < Z["door1"] else "roof"
        if kind == "seam":
            return "gap"
        if z < Z["belt"]:
            return "paint"
        if kind == "leafframe" or z < Z["glass0"] or z > Z["glass1"]:
            return "frame"
        return "glass"
    if z < Z["belt"]:
        return "paint"
    if z > Z["roof"]:
        return "roof"
    if z < Z["glass0"] or z > Z["glass1"] or kind in ("pillar", "post"):
        return "frame"
    return "glass"


def body(coll, mats, lite=False):
    lod = "lod1" if lite else "lod0"
    st = stations(lod)
    zs = rows()
    kinds = column_kinds(st)
    n = len(st)
    bm = bmesh.new()
    grid = []
    for z in zs:
        A, B, R = section(z)
        grid.append([bm.verts.new(point(seg, p, A, B, R, z)) for seg, p in st])
    idx = {k: i for i, k in enumerate(MAT_ORDER)}
    for i in range(len(zs) - 1):
        zm = (zs[i] + zs[i + 1]) / 2
        for j in range(n):
            k = (j + 1) % n
            f = bm.faces.new((grid[i][j], grid[i][k], grid[i + 1][k], grid[i + 1][j]))
            f.material_index = idx[face_mat(kinds[j], zm)]
    bm.faces.new(list(reversed(grid[0]))).material_index = idx["bumper"]
    bm.faces.new(grid[-1]).material_index = idx["roof"]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    if not lite:
        # glass recessed into a thin black frame
        glass = [f for f in bm.faces if f.material_index == idx["glass"]]
        r = bmesh.ops.inset_region(bm, faces=glass, thickness=S.GLASS_INSET["thickness"],
                                   depth=S.GLASS_INSET["depth"], use_even_offset=True)
        for f in r["faces"]:
            f.material_index = idx["frame"]
        # door seams as grooves
        seams = [f for f in bm.faces if f.material_index == idx["gap"]]
        bmesh.ops.inset_region(bm, faces=seams, thickness=0.0, depth=S.SEAM_DEPTH,
                               use_even_offset=True)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    ob = bl.from_bm("CabinBody", bm, coll)
    for k in MAT_ORDER:
        ob.data.materials.append(mats[k])
    bl.shade(ob, 35.0)
    return ob


def roof_fittings(coll, mats, lite=False):
    parts = {}
    H = S.HEIGHT
    rm = S.ROOF_MOUNT
    sx, sy, sz = rm["size"]
    parts["RoofMount"] = bl.box("RoofMount", coll, rm["size"], (0, 0, H + sz / 2 - 0.012),
                                mats["steel"], bevel=0.02, seg=2)
    parts["RoofBoss"] = bl.cyl("RoofBoss", coll, rm["boss_r"], rm["boss_h"],
                               (0, 0, H + sz - 0.012 + rm["boss_h"] / 2 - 0.005),
                               seg=12 if lite else 24, mat=mats["steel"], bevel=0.0 if lite else 0.01)
    d = S.DOOR_DRIVE
    parts["DoorDrive"] = bl.box("DoorDrive", coll, d["size"], (0, d["y"], d["z"]), mats["frame"],
                                bevel=0.025, seg=1 if lite else 3)
    if not lite:
        yl = d["y"] - d["size"][1] / 2 - 0.012
        parts["DoorLever"] = bl.box("DoorLever", coll, (0.035, 0.025, 0.13),
                                    (d["lever_x"], yl, d["z"] + 0.055), mats["steel"], bevel=0.006)
        parts["DoorRoller"] = bl.cyl("DoorRoller", coll, d["roller_r"], d["roller_w"],
                                     (d["lever_x"], yl - 0.03, d["z"] + 0.12), axis="Y", seg=20,
                                     mat=mats["rubber"], bevel=0.006)
        dr = S.DRIP_RAIL
        A, B, R = section(dr["z"])
        parts["DripRail"] = bl.box("DripRail", coll, (dr["length"], *dr["size"]),
                                   (0, -(B + dr["size"][0] / 2 - 0.006), dr["z"]), mats["frame"],
                                   bevel=0.005)
    return parts


def build(coll, mats, lite=False):
    parts = {"CabinBody": body(coll, mats, lite)}
    parts.update(roof_fittings(coll, mats, lite))
    return parts
