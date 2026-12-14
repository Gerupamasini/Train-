"""Mod 2 gunhouse: the rounded "helmet" shield of the Mk 45 Mod 0-2, its gun
slot with the raised rim, side doors and the front door.

The shield is lofted through horizontal sections.  A section at height z
runs from the rear edge to the front edge of the side view (M2_REAR /
M2_FRONT).  Its half width is the plan envelope of the sides (M2_PLAN_SIDE),
capped by the half width of the front view at that height (M2_HALF); the
nose closes as a superellipse (M2_NOSE) and the corners of the flat rear
face are rounded (M2_REAR_CORNER).  The side, front and plan silhouettes of
the loft therefore follow drawing D2.
"""
import math

import bmesh
import numpy as np
from mathutils import Vector

import spec as S
from geom import Pchip, loft_mesh
from lib import bl

MM = S.MM
_rear = Pchip([z for x, z in S.M2_REAR], [x for x, z in S.M2_REAR])
_front = Pchip([z for x, z in S.M2_FRONT], [x for x, z in S.M2_FRONT])
_half = Pchip([z for z, w in S.M2_HALF], [w for z, w in S.M2_HALF])
_side = Pchip([x for x, y in S.M2_PLAN_SIDE], [y for x, y in S.M2_PLAN_SIDE])
_ps = S.M2_PLAN_SIDE
_slope0 = (_ps[1][1] - _ps[0][1]) / (_ps[1][0] - _ps[0][0])
Z0 = S.M2["shield_bottom"]
Z1 = S.M2["height"]
W0 = S.M2_HALF[0][1]


def extents(z):
    """Rear x, front x and half width (mm) of the section at height z (mm)."""
    return float(_rear(z)), float(_front(z)), float(_half(z))


def side_env(x):
    x = np.asarray(x, float)
    y = _side(np.clip(x, _ps[0][0], _ps[-1][0]))
    return np.where(x < _ps[0][0], _ps[0][1] + (x - _ps[0][0]) * _slope0, y)


def half_width(x, z):
    """Half width (mm) of the shield at (x, z) (array of x); 0 outside."""
    x = np.asarray(x, float)
    xr, xf, w = extents(z)
    y = np.minimum(side_env(x), w)
    L = min(S.M2_NOSE["length"] * w / W0, 0.8 * (xf - xr))
    n = S.M2_NOSE["n"]
    t = np.clip((x - (xf - L)) / L, 0.0, 1.0)
    y = y * (1.0 - t ** n) ** (1.0 / n)
    rx, ry = S.M2_REAR_CORNER
    d = np.clip(x - xr, 0.0, rx)
    y = y - ry * (1.0 - np.sqrt(np.clip(1.0 - ((rx - d) / rx) ** 2, 0.0, 1.0)))
    y = np.where((x < xr) | (x > xf), 0.0, np.maximum(y, 0.0))
    return y


def y_surface(x, z):
    return float(half_width([x], z)[0])


def x_front(y, z):
    """Forward surface x (mm) at (|y|, z) on the nose (bisection)."""
    xr, xf, w = extents(z)
    L = min(S.M2_NOSE["length"] * w / W0, 0.8 * (xf - xr))
    lo, hi = xf - L, xf
    if y_surface(lo, z) <= abs(y):
        return lo
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if y_surface(mid, z) > abs(y):
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def ring(z, n_side=64, n_rear=8):
    xr, xf, w = extents(z)
    t = np.linspace(0.0, 1.0, n_side)
    xs = xr + (xf - xr) * (0.5 - 0.5 * np.cos(np.pi * t))
    ys = half_width(xs, z)
    ys[0] = half_width([xr + 1e-6], z)[0]
    pts = [Vector((x * MM, y * MM, z * MM)) for x, y in zip(xs, ys)]                     # port, rear -> nose
    pts += [Vector((x * MM, -y * MM, z * MM)) for x, y in zip(xs[::-1][1:], ys[::-1][1:])]  # starboard
    y0 = ys[0]
    for k in range(1, n_rear):                                                             # flat rear face
        pts.append(Vector((xr * MM, (-y0 + 2 * y0 * k / n_rear) * MM, z * MM)))
    return pts


def z_levels():
    """Section heights: even below the shoulder, closer towards the roof."""
    lo = list(np.linspace(Z0, 2600.0, 18))
    u = np.linspace(0.0, 1.0, 16)[1:]
    hi = [2600.0 + (Z1 - 2600.0) * (1 - (1 - v) ** 1.8) for v in u]
    return lo + hi


def shell(coll, mats):
    rings = [ring(z) for z in z_levels()]
    ob = loft_mesh("Shield", coll, rings, mats["paint"], smooth=40.0)
    return ob


def slot_cutter(coll, mats):
    h = S.M2_SLOT_HALF * MM
    x0 = S.M2_SLOT_BACK * MM
    z0 = S.M2_SLOT_Z0 * MM
    return bl.box_minmax("slot_cut", coll, (x0, -h, z0), (2.5, h, 4.0), mats["slot"], smooth=0.0)


def rim_path(y, n=40):
    """Path (metres) round the slot edge along the outer surface at half
    width |y| (mm): up the nose, back over the roof, across, and down."""
    zs = np.linspace(S.M2_SLOT_Z0, Z1 - 5.0, n)
    up = [(x_front(y, z), z) for z in zs]
    xt = up[-1][0]
    over = [(x, Z1) for x in np.linspace(xt - 60.0, S.M2_SLOT_BACK, 8)]
    side = up + over
    pts = [Vector((x * MM, y * MM, z * MM)) for x, z in side]
    pts += [Vector((x * MM, -y * MM, z * MM)) for x, z in side[::-1]]
    return pts


def rim(coll, mats):
    """Raised rounded lip round the gun slot (photos seaforces -006/-067)."""
    r = 0.045
    y = S.M2_SLOT_HALF + 40.0
    pts = rim_path(y)
    ob = bl.curve_mesh("SlotRim", coll, pts, r, mats["paint"], res=8, closed=True, smooth=60.0)
    return ob


# ---------------------------------------------------------------------------
# conformal plates (doors) on the curved surface
# ---------------------------------------------------------------------------

def rr_rings(cx, cz, w, h, r, n=5, seg=6):
    """Concentric rounded rectangles (equal point counts), outermost first."""
    rings = []
    for k in range(n):
        d = min(w, h) * 0.5 * k / n
        rings.append(bl.rrect(w - 2 * d, h - 2 * d, max(r - d, 0.004), seg, cx, cz))
    return rings


def conformal_plate(name, coll, mat, rings2d, place, off0, off1):
    """rings2d: concentric loops of (u, v) (mm); place(u, v, off) -> Vector.
    A shell between offsets off0 and off1 (mm) along the surface normal."""
    bm = bmesh.new()
    layers = []
    for off in (off0, off1):
        layers.append([[bm.verts.new(place(u, v, off)) for u, v in rg] for rg in rings2d])
    n = len(rings2d[0])
    for li, L in enumerate(layers):
        for a, b in zip(L[:-1], L[1:]):
            for j in range(n):
                k = (j + 1) % n
                f = (a[j], a[k], b[k], b[j])
                bm.faces.new(f if li else f[::-1])
        bm.faces.new(L[-1] if li else L[-1][::-1])
    o0, o1 = layers[0][0], layers[1][0]
    for j in range(n):
        k = (j + 1) % n
        bm.faces.new((o0[j], o0[k], o1[k], o1[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bl.from_bm(name, bm, coll, mat, 40.0)


def side_place(sy):
    def place(x, z, off):
        y = y_surface(x, z)
        # outward normal of the side ~ along Y, tilted by the front-view taper
        dz = 20.0
        dw = (y_surface(x, z + dz) - y_surface(x, z - dz)) / (2 * dz)
        dx = 20.0
        dwx = (y_surface(x + dx, z) - y_surface(x - dx, z)) / (2 * dx)
        n = Vector((-dwx, 1.0, -dw)).normalized()
        p = Vector((x, y, z)) + n * off
        return Vector((p.x * MM, sy * p.y * MM, p.z * MM))
    return place


def front_place(x_back=0.0):
    def place(y, z, off):
        x = x_front(y, z)
        dz = 20.0
        dxz = (x_front(y, z + dz) - x_front(y, z - dz)) / (2 * dz)
        dy = 20.0
        dxy = (x_front(y + dy, z) - x_front(y - dy, z)) / (2 * dy)
        n = Vector((1.0, -dxy, -dxz)).normalized()
        p = Vector((x, y, z)) + n * off
        return Vector((p.x * MM, p.y * MM, p.z * MM))
    return place


def side_door(coll, mats, sy):
    tag = "L" if sy > 0 else "R"
    d = S.M2_DOOR
    cx, cz = (d["x0"] + d["x1"]) / 2, (d["z0"] + d["z1"]) / 2
    w, h = d["x1"] - d["x0"], d["z1"] - d["z0"]
    place = side_place(sy)
    out = {}
    out["DoorSeam_" + tag] = conformal_plate("DoorSeam_" + tag, coll, mats["gap"],
                                             rr_rings(cx, cz, w + 16, h + 16, d["r"] + 8), place, -3.0, 1.5)
    out["Door_" + tag] = conformal_plate("Door_" + tag, coll, mats["paint"], rr_rings(cx, cz, w, h, d["r"]),
                                         place, -3.0, 6.0)
    # triangular latch recess with handle, forward of centre
    lx, lz = d["x1"] - 260.0, cz - 60.0
    tri = [[(lx - 50, lz - 45), (lx + 55, lz), (lx - 50, lz + 45)]]
    out["DoorLatch_" + tag] = conformal_plate("DoorLatch_" + tag, coll, mats["gap"], tri, place, 0.0, 7.5)
    return out


def front_door(coll, mats):
    """Door on the lower nose with vertical louver slits (photo -006)."""
    d = S.M2_FRONT_DOOR
    place = front_place()
    cz = (d["z0"] + d["z1"]) / 2
    w, h = 2 * d["half"], d["z1"] - d["z0"]
    out = {}
    out["FrontDoorSeam"] = conformal_plate("FrontDoorSeam", coll, mats["gap"],
                                           rr_rings(0.0, cz, w + 16, h + 16, 40.0), place, -3.0, 1.5)
    out["FrontDoor"] = conformal_plate("FrontDoor", coll, mats["paint"], rr_rings(0.0, cz, w, h, 32.0),
                                       place, -3.0, 6.0)
    slits = []
    for k in range(6):
        y = -d["half"] + 120.0 + k * (2 * d["half"] - 240.0) / 5
        slits.append(conformal_plate("slit", coll, mats["gap"],
                                     [bl.rrect(26.0, 300.0, 12.0, 4, y, d["z0"] + 0.62 * h)], place, 0.0, 7.5))
    out["FrontLouvers"] = bl.join(slits, "FrontLouvers")
    return out


def build(coll, mats, tmp):
    sh = shell(coll, mats)
    bl.boolean(sh, [slot_cutter(tmp, mats)])
    bl.shade(sh, 40.0)
    parts = {"Shield": sh, "SlotRim": rim(coll, mats)}
    parts.update(side_door(coll, mats, 1.0))
    parts.update(side_door(coll, mats, -1.0))
    parts.update(front_door(coll, mats))
    return parts
