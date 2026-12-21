"""Cabin body of the gondola: one closed mesh lofted through the horizontal
sections of spec.BODY (rounded rectangles), with the paint, black frames,
glass, door seams, roof and bumper laid out on the loft grid.  The grid
lines are placed exactly on the band and door edges, so every colour
boundary is a mesh edge.  In LOD0 the glass is recessed into its frame and
the door seams are grooves.  Also the roof fittings (hanger mount, door
drive housing with its lever, drip rail over the door).

mode 'lod0' / 'lod1' : display model (game glTF)
mode 'print'         : 1/200 print (spec.PRINT): bottom chamfer, windows
                       recessed 0.3 mm with 45 deg walls, V-groove door
                       outline, door posts as 0.8 mm ribs from the door to
                       the corners, no corner pillars, no small fittings
"""
import math

import bmesh
import numpy as np

import spec as S
from lib import bl

CORNERS = {"C1": (1, 1, 0.0), "C2": (-1, 1, 90.0), "C3": (-1, -1, 180.0), "C4": (1, -1, 270.0)}
MAT_ORDER = ("paint", "frame", "glass", "roof", "bumper", "gap")


def config(mode):
    if mode == "print":
        return {"mode": mode, "body": S.BODY_PRINT, "Z": S.Z_PRINT, "door": S.DOOR_PRINT,
                "corner": S.CORNER_DEG["print"], "pillar": 0.0,
                "glass": S.GLASS_INSET_PRINT, "seam": S.GROOVE_INSET_PRINT}
    return {"mode": mode, "body": S.BODY, "Z": S.Z, "door": S.DOOR, "corner": S.CORNER_DEG[mode],
            "pillar": S.PILLAR_DEG,
            "glass": None if mode == "lod1" else S.GLASS_INSET,
            "seam": None if mode == "lod1" else {"thickness": 0.0, "depth": S.SEAM_DEPTH}}


def section(z, body=None):
    """(A, B, R) of the body section at height z (linear between table rows)."""
    body = body or S.BODY
    zs = [r[0] for r in body]
    return tuple(float(np.interp(z, zs, [r[k] for r in body])) for k in (1, 2, 3))


def door_u(cfg):
    """Door-side stations: fractions of the half straight length at the belt."""
    A, B, R = section(cfg["Z"]["belt"], cfg["body"])
    L = A - R
    D = cfg["door"]
    du, s, f, g, p = D["half"] / L, D["seam"] / L, D["frame"] / L, D["seam"] / 2 / L, D["post"] / L
    half = sorted({round(x, 9) for x in (g, g + f, du - f, du, du + s, du + s + p)})
    assert half[-1] < 1.0, "door wider than the straight side"
    return du, s, f, g, p, [-1.0] + [-x for x in reversed(half)] + half


def stations(cfg):
    """Perimeter stations (segment, parameter), counter-clockwise from the
    front centre (+X) seen from above."""
    corner = cfg["corner"]
    st = [("F", 0.0)]
    st += [("C1", a) for a in corner]
    st += [("L", -1.0)]
    st += [("C2", a) for a in corner]
    st += [("Rr", -1.0)]
    st += [("C3", a) for a in corner]
    st += [("Rt", u) for u in door_u(cfg)[-1]]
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


def rows(cfg):
    zs = {r[0] for r in cfg["body"]} | set(cfg["Z"].values())
    return sorted(z for z in zs if z <= cfg["body"][-1][0])


def column_kinds(st, cfg):
    """Kind of each column of the grid (between station j and j+1)."""
    du, s, f, g, p, _ = door_u(cfg)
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
            if abs(mid - 45.0) < cfg["pillar"] / 2 + 1e-6:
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
            elif m < du + s + p or cfg["mode"] == "print":
                k = "post"          # print: door post from the door edge to the corner
        kinds.append(k)
    return kinds


def face_mat(kind, z, cfg):
    Z = cfg["Z"]
    if z < Z["bumper"]:
        return "bumper"
    if cfg["mode"] == "print":
        # door outline: V grooves below the windows, ribs between the glass
        if kind == "seam" and Z["groove0"] < z < Z["belt"]:
            return "gap"
        if z < Z["belt"]:
            return "paint"
        if z > Z["roof"]:
            return "roof"
        if Z["glass0"] < z < Z["glass1"] and kind not in ("seam", "post"):
            return "glass"
        return "frame"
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


def body(coll, mats, mode="lod0"):
    cfg = config(mode)
    st = stations(cfg)
    zs = rows(cfg)
    kinds = column_kinds(st, cfg)
    n = len(st)
    bm = bmesh.new()
    grid = []
    for z in zs:
        A, B, R = section(z, cfg["body"])
        grid.append([bm.verts.new(point(seg, p, A, B, R, z)) for seg, p in st])
    idx = {k: i for i, k in enumerate(MAT_ORDER)}
    for i in range(len(zs) - 1):
        zm = (zs[i] + zs[i + 1]) / 2
        for j in range(n):
            k = (j + 1) % n
            f = bm.faces.new((grid[i][j], grid[i][k], grid[i + 1][k], grid[i + 1][j]))
            f.material_index = idx[face_mat(kinds[j], zm, cfg)]
    bm.faces.new(list(reversed(grid[0]))).material_index = idx["bumper"]
    bm.faces.new(grid[-1]).material_index = idx["roof"]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    if cfg["glass"]:
        # glass recessed into the frame (print: 45 deg walls)
        glass = [f for f in bm.faces if f.material_index == idx["glass"]]
        r = bmesh.ops.inset_region(bm, faces=glass, thickness=cfg["glass"]["thickness"],
                                   depth=cfg["glass"]["depth"], use_even_offset=True)
        for f in r["faces"]:
            f.material_index = idx["frame"]
    if cfg["seam"]:
        # door seams as grooves (print: V grooves with 45 deg walls)
        seams = [f for f in bm.faces if f.material_index == idx["gap"]]
        bmesh.ops.inset_region(bm, faces=seams, thickness=cfg["seam"]["thickness"],
                               depth=cfg["seam"]["depth"], use_even_offset=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    ob = bl.from_bm("CabinBody", bm, coll)
    for k in MAT_ORDER:
        ob.data.materials.append(mats[k])
    bl.shade(ob, 35.0)
    return ob


def roof_fittings(coll, mats, mode="lod0"):
    parts = {}
    H = S.HEIGHT
    lite = mode == "lod1"
    if mode == "print":
        P = S.ROOF_PRINT
        mount, boss_r, boss_h = P["mount"], P["boss_r"], P["boss_h"]
    else:
        rm = S.ROOF_MOUNT
        mount, boss_r, boss_h = rm["size"], rm["boss_r"], rm["boss_h"]
    sz = mount[2]
    parts["RoofMount"] = bl.box("RoofMount", coll, mount, (0, 0, H + sz / 2 - 0.012),
                                mats["steel"], bevel=0.0 if mode == "print" else 0.02, seg=2)
    parts["RoofBoss"] = bl.cyl("RoofBoss", coll, boss_r, boss_h,
                               (0, 0, H + sz - 0.012 + boss_h / 2 - 0.005),
                               seg=12 if lite else 24, mat=mats["steel"], bevel=0.0 if lite else 0.01)
    d = S.DOOR_DRIVE
    if mode == "print":
        P = S.ROOF_PRINT
        parts["DoorDrive"] = bl.box("DoorDrive", coll, P["drive"], (0, P["drive_y"], P["drive_z"]),
                                    mats["frame"], bevel=0.025, seg=2)
        return parts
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


def build(coll, mats, mode="lod0"):
    parts = {"CabinBody": body(coll, mats, mode)}
    parts.update(roof_fittings(coll, mats, mode))
    return parts
