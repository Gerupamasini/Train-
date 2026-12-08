"""Gun positions of the Lun: two UKU-9K-502-II mounts, each with twin
GSh-23 cannon (side view of the three-view, photographs).

Fore: a stand rises from the deck under the front of the first launcher
pair (GunStand_Fwd); its rounded head is the gunner's cabin
(GunnerCabin_Fwd, a separate part with a front window and two side windows
a side); the ball mount (Turret_Fwd) sits at the front lower corner of the
head, the guns (Guns_Fwd) point forward.
Aft: the top of the hull end rises into the tail gunner's cabin
(TailCabin, two windows a side); the ball mount (Turret_Tail, Guns_Tail)
is at the very end of the hull above a small shelf (TailShelf).  Two leaf
shaped fairings sit on the hull sides at the fin root (TailBlister_L/R).
"""
import math

import bmesh
import numpy as np
from mathutils import Vector

import spec as S
import hull as H
import surf as U
from geom import P, S0
import mk


def _roof(s, y):
    z = H.roof_z(s, y)
    if z is None:
        z = H.params(s)["zs"]
    return z


def body_ring(half_pts):
    port = list(half_pts)
    stbd = [(-y, z) for y, z in reversed(half_pts[1:-1])]
    return port + stbd


def rounded_half(w, zb, zt, n=3.0, k=22):
    """Half section (y, z) of a rounded box from the bottom centre round to
    the top centre: superellipse of exponent n."""
    zc = 0.5 * (zb + zt)
    hh = 0.5 * (zt - zb)
    out = []
    for i in range(k):
        th = -0.5 * math.pi + math.pi * i / (k - 1)
        c, s_ = math.cos(th), math.sin(th)
        y = w * (abs(c) ** (2.0 / n))
        z = zc + hh * math.copysign(abs(s_) ** (2.0 / n), s_)
        out.append((y, z))
    out[0] = (0.0, zb)
    out[-1] = (0.0, zt)
    return out


def loft_body(name, coll, ss, half_fn, mat, cap0="fan", cap1="fan", tip0=None, tip1=None):
    rings = [[P(s, y, z) for y, z in body_ring(half_fn(s))] for s in ss]
    return mk.solid_loft(name, coll, rings, mat, cap0=cap0, cap1=cap1, tip0=tip0, tip1=tip1, smooth=40.0)


# ---------------------------------------------------------------------------
# forward stand and cabin
# ---------------------------------------------------------------------------

FS = S.FWD_STAND


def stand_half(s):
    t = (s - FS["s0"]) / (FS["s1"] - FS["s0"])
    w = FS["half"] * (0.80 + 0.20 * math.sin(math.pi * min(1.0, max(0.0, t * 1.4))))
    zb = _roof(s, w) - 0.30
    zt = float(FS["top"](s))
    return rounded_half(w, zb, zt, 3.2)


def stand_stations():
    return list(FS["s0"] + (FS["s1"] - FS["s0"]) * (0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, 40))))


stand_side_point = U.make_side_point(lambda s: np.array(stand_half(min(max(s, FS["s0"] + 0.02), FS["s1"] - 0.02)),
                                                        float))


def stand_front_mapper():
    """Plane on the raked front face of the cabin (outward normal forward
    and up)."""
    F = S.FWD_CABIN_FRONT
    zm = 0.5 * (F["z0"] + F["z1"])
    # front face of the stand at height zm: smallest s whose top is above zm
    ss = np.linspace(FS["s0"], FS["s0"] + 1.0, 200)
    s_f = float(next(s for s in ss if float(FS["top"](s)) >= zm))
    s_a = float(next(s for s in ss if float(FS["top"](s)) >= zm + 0.25))
    s_b = float(next(s for s in ss if float(FS["top"](s)) >= zm - 0.25))
    ev = Vector((0.0, s_a - s_b, 0.5)).normalized()
    nrm = Vector((0.0, -ev.z, ev.y)).normalized()
    origin = P(s_f, 0.0, zm)
    return U.plane_mapper(origin, Vector((1, 0, 0)), ev, nrm), zm


def turret(name, coll, mat, c, r, back=False):
    """Ball mount: sphere with a flat-faced front plate and the slot for the
    guns."""
    from lib import bl
    sgn = 1.0 if back else -1.0
    prof = []
    for a in np.linspace(0.0, math.pi, 20):
        prof.append((r * math.cos(a), r * math.sin(a)))
    prof[0] = (r, 0.0)
    prof[-1] = (-r, 0.0)
    ball = mk.revolve_profile(name + "_ball", coll, prof, c, Vector((0, 1, 0)), mat, seg=32, smooth=60.0)
    plate = bl.box(name + "_plate", coll, (0.36, 0.08, 0.30), c + Vector((0, sgn * (r - 0.02), 0.0)), mat, bevel=0.03)
    return bl.join([ball, plate], name)


def guns(name, coll, mat, c, r, back=False, elev=4.0):
    """Twin GSh-23 barrels with muzzle brakes and the cradle between them."""
    from lib import bl
    sgn = 1.0 if back else -1.0
    e = math.radians(elev)
    d = Vector((0.0, sgn * math.cos(e), math.sin(e)))
    objs = []
    for k, x in enumerate((-0.085, 0.085)):
        p0 = c + Vector((x, 0, 0)) + d * (r - 0.05)
        p1 = p0 + d * S.GUN_LEN
        objs.append(mk.tube(f"{name}_bar{k}", coll, [p0, p1], 0.028, mat, seg=12))
        objs.append(mk.tube(f"{name}_jkt{k}", coll, [p0, p0 + d * 0.45], 0.048, mat, seg=12))
        objs.append(mk.tube(f"{name}_mz{k}", coll, [p1 - d * 0.12, p1 + d * 0.02], 0.040, mat, seg=12))
    objs.append(bl.box(f"{name}_cradle", coll, (0.14, 0.30, 0.10), c + d * (r + 0.10), mat, bevel=0.02))
    return bl.join(objs, name)


def build_fwd(coll, mats, game=True):
    """Returns (objects, cutters for the cabin, glass)."""
    from lib import bl
    out = {}
    stand = loft_body("GunStand_Fwd", coll, stand_stations(), stand_half, mats["skin"])
    # the cabin: the head of the stand above z 8.75 forward of s 16.9
    cab = bl.duplicate(stand, "GunnerCabin_Fwd")
    tmp = bl.collection("_tmp_turret")
    box = bl.box_minmax("c_cab", tmp, (-2, FS["s0"] - 1 - S0, 8.75), (2, 16.9 - S0, 12.0))
    bl.boolean(cab, [box], "INTERSECT")
    box = bl.box_minmax("c_cab2", tmp, (-2, FS["s0"] - 1 - S0, 8.75), (2, 16.9 - S0, 12.0))
    bl.boolean(stand, [box], "DIFFERENCE")
    out["GunStand_Fwd"] = stand
    out["GunnerCabin_Fwd"] = cab
    # windows
    cuts, glass = [], []
    depth = 0.10 if game else 0.03
    for sign, sx in ((1, "L"), (-1, "R")):
        m = U.side_mapper(sign, stand_side_point)
        for k, (s0, s1, z0, z1) in enumerate(S.FWD_CABIN_WINDOWS):
            ol = U.rrect(s0, s1, z0, z1, 0.06)
            cuts.append(U.opening_cutter(f"cut_fc{k}{sx}", tmp, ol, m, depth))
            if game:
                glass.append(U.glass_patch(f"CabinWindow_Fwd_{k}_{sx}_Glass", coll, ol, m, 0.04, mats["glass"]))
    fm, zm = stand_front_mapper()
    F = S.FWD_CABIN_FRONT
    ol = U.rrect(-F["y"], F["y"], -0.24, 0.24, 0.06)
    cuts.append(U.opening_cutter("cut_ffront", tmp, ol, fm, depth + 0.08, out=0.14))
    if game:
        glass.append(U.glass_patch("CabinWindow_Fwd_Front_Glass", coll, ol, fm, 0.04, mats["glass"]))
    for c in cuts:
        c.data.materials[0] = mats["skin"]
        if c.data.materials[1] is None:
            c.data.materials[1] = mats["dark"]
    mk.boolean(cab, cuts)
    for g in glass:
        out[g.name] = g
    # ball mount and guns
    T = S.FWD_TURRET
    c = P(T["s"], 0.0, T["z"])
    out["Turret_Fwd"] = turret("Turret_Fwd", coll, mats["metal_dark"], c, T["r"])
    out["Guns_Fwd"] = guns("Guns_Fwd", coll, mats["gun"], c, T["r"])
    import bpy
    for o in list(tmp.objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(tmp)
    return out


# ---------------------------------------------------------------------------
# tail cabin, mount, shelf and blisters
# ---------------------------------------------------------------------------

TC = S.TAIL_CABIN
_ZB = [(59.4, 6.70), (60.6, 6.30), (61.6, 5.55), (62.4, 5.05), (TC["s1"], 5.00)]
_HW = [(59.4, 0.55), (60.4, 0.88), (61.2, 0.95), (TC["s1"], 0.95)]


def tail_half(s):
    zb = float(np.interp(s, *zip(*_ZB)))
    w = float(np.interp(s, *zip(*_HW)))
    zt = float(TC["top"](min(s, TC["s1"])))
    return rounded_half(w, zb, zt, 3.4)


def tail_stations():
    a = list(np.linspace(TC["s0"], 63.3, 34))
    b = [63.3 + (TC["s1"] - 0.004 - 63.3) * math.sin(0.5 * math.pi * i / 8) for i in range(1, 9)]
    return a + b


tail_side_point = U.make_side_point(lambda s: np.array(tail_half(min(max(s, TC["s0"] + 0.02), TC["s1"] - 0.02)),
                                                       float))


def blister(name, coll, mat, sign):
    B = S.TAIL_BLISTER
    zm = 0.5 * (B["z0"] + B["z1"])
    hz = 0.5 * (B["z1"] - B["z0"])
    rings = []
    ss = np.linspace(B["s0"], B["s1"], 26)
    for s in ss:
        t = (s - B["s0"]) / (B["s1"] - B["s0"])
        f = max(math.sin(0.5 * math.pi * min(1.0, t / 0.75)) ** 0.9, 0.04)
        if t > 0.85:
            f *= math.sqrt(max(0.0, 1 - ((t - 0.85) / 0.15) ** 2)) * 0.9 + 0.1
        ys = H.surface_y(s, zm)
        ring = []
        for j in range(20):
            a = 2 * math.pi * j / 20
            y = ys - 0.15 + (B["bulge"] + 0.15) * f * max(0.0, math.cos(a)) - 0.15 * f * max(0.0, -math.cos(a))
            z = zm + hz * f * math.sin(a)
            ring.append(P(s, sign * y, z))
        if sign < 0:
            ring = list(reversed(ring))
        rings.append(ring)
    return mk.solid_loft(name, coll, rings, mat, cap0="fan", cap1="fan", smooth=40.0)


def build_tail(coll, mats, game=True):
    from lib import bl
    out = {}
    tip1 = P(TC["s1"] + 0.02, 0.0, 6.55)
    cab = loft_body("TailCabin", coll, tail_stations(), tail_half, mats["skin"], tip1=tip1)
    tmp = bl.collection("_tmp_tturret")
    cuts, glass = [], []
    depth = 0.10 if game else 0.03
    for sign, sx in ((1, "L"), (-1, "R")):
        m = U.side_mapper(sign, tail_side_point)
        for k, (s0, s1, z0, z1) in enumerate(S.TAIL_WINDOWS):
            ol = U.rrect(s0, s1, z0, z1, 0.06)
            cuts.append(U.opening_cutter(f"cut_tw{k}{sx}", tmp, ol, m, depth))
            if game:
                glass.append(U.glass_patch(f"CabinWindow_Tail_{k}_{sx}_Glass", coll, ol, m, 0.04, mats["glass"]))
    for c in cuts:
        c.data.materials[0] = mats["skin"]
        if c.data.materials[1] is None:
            c.data.materials[1] = mats["dark"]
    mk.boolean(cab, cuts)
    out["TailCabin"] = cab
    for g in glass:
        out[g.name] = g
    T = S.TAIL_TURRET
    c = P(T["s"], 0.0, T["z"])
    out["Turret_Tail"] = turret("Turret_Tail", coll, mats["metal_dark"], c, T["r"], back=True)
    out["Guns_Tail"] = guns("Guns_Tail", coll, mats["gun"], c, T["r"], back=True, elev=-2.0)
    Sh = S.TAIL_SHELF
    # shelf: a thin plate with a rounded rear edge under the mount
    pts = [(Sh["s0"], Sh["half"] * 0.6), (Sh["s1"] - 0.35, Sh["half"])]
    prof = []
    for a in np.linspace(-0.5 * math.pi, 0.5 * math.pi, 13):
        prof.append((Sh["s1"] - 0.35 + 0.35 * math.cos(a), Sh["half"] * math.sin(a)))
    outline = [(Sh["s0"], -Sh["half"] * 0.6)] + prof + [(Sh["s0"], Sh["half"] * 0.6)]
    bm = bmesh.new()
    lo = [bm.verts.new(P(s, y, Sh["z"] - 0.08)) for s, y in outline]
    hi = [bm.verts.new(P(s, y, Sh["z"])) for s, y in outline]
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bm.faces.new(list(reversed(lo)))
    bm.faces.new(hi)
    out["TailShelf"] = mk.to_object("TailShelf", bm, coll, mats["skin"], 40.0)
    for sign, sx in ((1, "L"), (-1, "R")):
        out[f"TailBlister_{sx}"] = blister(f"TailBlister_{sx}", coll, mats["skin"], sign)
    import bpy
    for o in list(tmp.objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(tmp)
    return out


def build(coll, mats, game=True):
    out = build_fwd(coll, mats, game)
    out.update(build_tail(coll, mats, game))
    return out
