"""Mod 4 gunhouse: the faceted (low-RCS) shield, its gun port, side doors,
front louver door and hinges.

The shield is one closed polyhedron built from the named vertices in
spec.M4_PTS (port half, mirrored to starboard) and an explicit face list,
so every facet stays where the drawing puts it.  Facets: bottom, two sides,
two rear chamfers, rear face (lower/upper, kinked at z 2155), flat roof,
two roof chamfers, two forward roof slopes, two front upper faces, two front
chamfers (folded once along bottom corner -> front bend), the front lower
face and the gun port (walls, floor, back).
"""
import math

import bmesh
from mathutils import Vector

import spec as S
from geom import V, Frame, plate, rect, poly_mesh
from lib import bl

NAMES = ("b_front", "b_fside", "b_rside", "b_rear", "k_rear", "t_rear", "t_mid", "t_slot", "t_front",
         "s_rear", "s_front", "f_mid", "f_slot", "p_back")


def points():
    p = dict(S.M4_PTS)
    p["p_back"] = (S.M4_SLOT_BACK, S.M4_SLOT_HALF, S.M4_SLOT_FLOOR)   # bottom of the gun-port back wall
    return p


def shell_geometry():
    """Vertices (metres) and faces of the closed shield."""
    p = points()
    verts, idx = [], {}
    for side, sy in (("L", 1.0), ("R", -1.0)):
        for k in NAMES:
            x, y, z = p[k]
            idx[k + side] = len(verts)
            verts.append(V((x, sy * y, z)))

    def F(*names):
        return tuple(idx[n] for n in names)

    faces = [
        F("b_frontL", "b_fsideL", "b_rsideL", "b_rearL", "b_rearR", "b_rsideR", "b_fsideR", "b_frontR"),  # bottom
        F("t_rearL", "t_rearR", "t_midR", "t_slotR", "t_slotL", "t_midL"),                                 # roof
        F("b_rearL", "b_rearR", "k_rearR", "k_rearL"),                                                     # rear lower
        F("k_rearL", "k_rearR", "t_rearR", "t_rearL"),                                                     # rear upper
        F("b_frontL", "f_midL", "f_slotL", "f_slotR", "f_midR", "b_frontR"),                               # front lower
        F("f_slotL", "p_backL", "p_backR", "f_slotR"),                                                     # port floor
        F("p_backL", "t_slotL", "t_slotR", "p_backR"),                                                     # port back
    ]
    for s in ("L", "R"):
        faces += [
            F("b_fside" + s, "b_rside" + s, "s_rear" + s, "s_front" + s),                     # side
            F("b_rside" + s, "b_rear" + s, "k_rear" + s, "t_rear" + s, "s_rear" + s),       # rear chamfer
            F("s_rear" + s, "t_rear" + s, "t_mid" + s, "s_front" + s),                        # roof chamfer
            F("t_mid" + s, "t_slot" + s, "t_front" + s, "s_front" + s),                       # forward roof slope
            F("s_front" + s, "t_front" + s, "f_slot" + s, "f_mid" + s),                       # front upper
            F("b_fside" + s, "b_front" + s, "f_mid" + s),                                     # front chamfer, lower
            F("b_fside" + s, "f_mid" + s, "s_front" + s),                                     # front chamfer, upper
            F("t_slot" + s, "t_front" + s, "f_slot" + s, "p_back" + s),                       # port wall
        ]
    # the port floor and the back of the port are dark (J1: floor #333337,
    # a grating over the opening into the gunhouse); the port walls are
    # painted like the outside (J1: lit wall #A2A2AC, as bright as the
    # front upper face)
    port = [5, 6]
    return verts, faces, port


def shell(coll, mats, bevel=0.012):
    verts, faces, port = shell_geometry()
    bm = bmesh.new()
    bv = [bm.verts.new(v) for v in verts]
    for i, f in enumerate(faces):
        fc = bm.faces.new([bv[k] for k in f])
        fc.material_index = 1 if i in port else 0      # gun port: dark interior
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel > 0:
        bl.bevel_bm(bm, bevel, 2, angle_deg=6.0)
    ob = bl.from_bm("Shield", bm, coll)
    ob.data.materials.append(mats["paint"])
    ob.data.materials.append(mats["slot"])
    bl.shade(ob, 20.0)
    return ob


# ---------------------------------------------------------------------------
# facet frames
# ---------------------------------------------------------------------------

def side_frame(sy):
    """Side face (sy = +1 port, -1 starboard): u forward, v up the face."""
    p = points()
    a = V((p["b_fside"][0], sy * p["b_fside"][1], p["b_fside"][2]))
    b = V((p["b_rside"][0], sy * p["b_rside"][1], p["b_rside"][2]))
    c = V((p["s_rear"][0], sy * p["s_rear"][1], p["s_rear"][2]))
    n = (b - a).cross(c - a).normalized()
    if n.y * sy < 0:
        n = -n
    o = Vector((0.0, a.y, a.z))
    return Frame(o, (1, 0, 0), n)


def side_y(z_mm):
    p = points()
    y0, z0 = p["b_fside"][1], p["b_fside"][2]
    y1, z1 = p["s_front"][1], p["s_front"][2]
    return y0 + (z_mm - z0) * (y1 - y0) / (z1 - z0)


def front_frame():
    """Front lower face: u = -Y (to starboard), v up the face, n forward."""
    p = points()
    a = V(p["b_front"])
    c = V(p["f_slot"])
    t = math.atan2(a.x - c.x, c.z - a.z)          # lean back from vertical
    n = Vector((math.cos(t), 0.0, math.sin(t)))
    o = Vector((a.x, 0.0, a.z))
    return Frame(o, (0, -1, 0), n)


def fb(frame, x_mm, z_mm, y_mm=None):
    """(a, b) frame coordinates of the facet point above (x, z)."""
    if y_mm is None:
        y_mm = 0.0
    q = V((x_mm, y_mm, z_mm)) - frame.o
    return q.dot(frame.u), q.dot(frame.v)


# ---------------------------------------------------------------------------
# fittings
# ---------------------------------------------------------------------------

def side_door(coll, mats, sy):
    """Rectangular door on a side face: hinges on the aft edge, latch and a
    small hole near the forward edge (photos J1/J3/J4, seaforces -041/-061)."""
    tag = "L" if sy > 0 else "R"
    fr = side_frame(sy)
    d = S.M4_DOOR

    def ab(x, z):
        q = V((x, sy * side_y(z), z)) - fr.o
        return q.dot(fr.u), q.dot(fr.v)

    a0, b0 = ab(d["x0"], d["z0"])
    a1, b1 = ab(d["x1"], d["z1"])
    a0, a1 = min(a0, a1), max(a0, a1)
    out = {}
    g = 0.008
    out["DoorSeam_" + tag] = plate("DoorSeam_" + tag, coll, fr, rect(a0 - g, a1 + g, b0 - g, b1 + g), -0.002, 0.0015,
                                   mats["gap"])
    out["Door_" + tag] = plate("Door_" + tag, coll, fr, rect(a0, a1, b0, b1), -0.002, 0.006, mats["paint"],
                               bevel=0.003)
    # hinges on the aft edge (aft = smaller X)
    aft = ab(d["x0"], d["z0"])[0]
    h = []
    for f in (0.2, 0.5, 0.8):
        b = b0 + f * (b1 - b0)
        h.append(plate("hinge", coll, fr, rect(aft - 0.035, aft + 0.035, b - 0.045, b + 0.045), 0.0, 0.022,
                       mats["paint"], bevel=0.004))
        h.append(plate("hinge_pin", coll, fr, rect(aft - 0.006, aft + 0.006, b - 0.05, b + 0.05), 0.0, 0.03,
                       mats["paint"]))
    out["DoorHinges_" + tag] = bl.join(h, "DoorHinges_" + tag)
    # latch: dark triangular recess with a handle, near the forward edge
    fwd = ab(d["x1"], d["z0"])[0]
    sgn = 1.0 if fwd > aft else -1.0
    la = fwd - sgn * 0.16
    lb = b0 + 0.52 * (b1 - b0)
    tri = [(la - sgn * 0.045, lb - 0.05), (la + sgn * 0.05, lb), (la - sgn * 0.045, lb + 0.05)]
    out["DoorLatch_" + tag] = plate("DoorLatch_" + tag, coll, fr, tri, 0.0, 0.0075, mats["gap"])
    # small round hole near the top forward corner
    import math as _m
    hole = [(fwd - sgn * 0.09 + 0.018 * _m.cos(t), b1 - 0.12 + 0.018 * _m.sin(t))
            for t in [2 * _m.pi * i / 16 for i in range(16)]]
    out["DoorHole_" + tag] = plate("DoorHole_" + tag, coll, fr, hole, 0.0, 0.0072, mats["gap"])
    return out


def louver_door(coll, mats):
    """Door with two horizontal slots on the front lower face (J1/J4/J5)."""
    fr = front_frame()
    lv = S.M4_LOUVER
    a0, a1 = -lv["half"] * S.MM, lv["half"] * S.MM
    b0 = (lv["z0"] - S.M4_PTS["b_front"][2]) * S.MM / fr.v.z
    b1 = (lv["z1"] - S.M4_PTS["b_front"][2]) * S.MM / fr.v.z
    out = {}
    g = 0.008
    out["LouverSeam"] = plate("LouverSeam", coll, fr, rect(a0 - g, a1 + g, b0 - g, b1 + g), -0.002, 0.0015,
                              mats["gap"])
    out["LouverDoor"] = plate("LouverDoor", coll, fr, rect(a0, a1, b0, b1), -0.002, 0.006, mats["paint"],
                              bevel=0.003)
    slots = []
    h = b1 - b0
    for f in (0.50, 0.66):
        b = b0 + f * h
        slots.append(plate("slot", coll, fr, rect(a0 + 0.12, a1 - 0.12, b - 0.016, b + 0.016), 0.0, 0.0075,
                           mats["gap"]))
        # the lip over each slot
        slots.append(plate("lip", coll, fr, rect(a0 + 0.11, a1 - 0.11, b + 0.016, b + 0.034), 0.0, 0.018,
                           mats["paint"]))
    out["LouverSlots"] = bl.join(slots, "LouverSlots")
    return out


def build(coll, mats, door_port=True):
    parts = {"Shield": shell(coll, mats)}
    parts.update(side_door(coll, mats, -1.0))
    if door_port:
        parts.update(side_door(coll, mats, 1.0))
    parts.update(louver_door(coll, mats))
    return parts
