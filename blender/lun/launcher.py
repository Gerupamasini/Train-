"""The six 3M-80 Moskit launch containers of the Lun, in three pairs on the
dorsal spine, raised to the launch angle as on display (side and top views,
photographs at Kaspiysk and Derbent).

Per container (pair k = 1..3 from the bow, side L / R):
  Launcher_k_X        the tube with its domed front cover and the flat rear
                      cover (the container pivots at the rear)
  LauncherBands_k_X   clamp bands, lifting lugs and the cover hinge, the two
                      round lights on the front cover
  LauncherRam_k_X     hydraulic jack from the deck to the container
Per pair: LauncherCradle_k (the blast fairing on the deck under the rear
ends, pivot brackets).
"""
import math

import numpy as np
from mathutils import Vector

import spec as S
from geom import P
import mk

L = S.LAUNCHER


def axis(k, sign):
    """(rear point, unit direction to the front) of container k, Blender."""
    ang = math.radians(L["angle"])
    s_front = S.LAUNCHER_FRONT_S[k]
    s_rear = s_front + L["length"] * math.cos(ang)
    rear = P(s_rear, sign * L["b"], L["z_pivot"])
    front = P(s_front, sign * L["b"], L["z_pivot"] + L["length"] * math.sin(ang))
    d = (front - rear).normalized()
    return rear, d, front


def tube_profile():
    """(x from the rear along the axis, r): flat rear cover with a rim, the
    tube, a ring at the front and the domed front cover."""
    R = 0.5 * L["d"]
    Ln = L["length"]
    prof = [(0.0, 0.0), (0.0, R - 0.10), (0.02, R - 0.06), (0.06, R - 0.02), (0.10, R + 0.03), (0.32, R + 0.03),
            (0.34, R)]
    prof += [(Ln - 1.05, R), (Ln - 1.03, R + 0.035), (Ln - 0.86, R + 0.035), (Ln - 0.84, R)]
    # domed front cover (flattened hemisphere)
    dome = 0.62
    c0 = Ln - dome
    for a in np.linspace(0.0, 0.5 * math.pi, 12)[1:]:
        prof.append((c0 + dome * math.sin(a), R * math.cos(a) ** 0.85))
    prof[-1] = (Ln, 0.0)
    return prof


def bands(name, coll, mat, k, sign):
    rear, d, front = axis(k, sign)
    R = 0.5 * L["d"]
    objs = []
    for j, f in enumerate(S.LAUNCHER_BANDS):
        x = f * L["length"]
        prof = [(x - 0.09, R - 0.01), (x - 0.08, R + 0.04), (x + 0.08, R + 0.04), (x + 0.09, R - 0.01)]
        objs.append(mk.revolve_profile(f"{name}_b{j}", coll, prof, rear, d, mat, seg=40, smooth=50.0, closed=True))
    # lifting lugs on top of the bands and lights on the front cover
    up = Vector((0, 0, 1))
    side = d.cross(up).normalized()
    upn = side.cross(d).normalized()
    from lib import bl
    for j, f in enumerate((S.LAUNCHER_BANDS[0], S.LAUNCHER_BANDS[-1])):
        c = rear + d * (f * L["length"]) + upn * (R + 0.08)
        lug = bl.box(f"{name}_lug{j}", coll, (0.06, 0.20, 0.12), c, mat, bevel=0.015)
        objs.append(lug)
    out = side * (1 if sign > 0 else -1)
    for j, (ox, oz) in enumerate(((0.42, 0.18), (-0.30, -0.36))):
        c = rear + d * (L["length"] - 0.62 + 0.62 * 0.55) + out * (R * ox) + upn * (R * oz)
        objs.append(mk.revolve_profile(f"{name}_light{j}", coll, [(0, 0), (0, 0.11), (0.08, 0.11), (0.1, 0.08), (0.1, 0)],
                                       c - d * 0.05, d, mat, seg=20, smooth=40.0))
    return bl.join(objs, name)


def ram(name, coll, mat, k, sign):
    """Hydraulic jack from the deck up to the container (two telescopic
    tubes)."""
    rear, d, front = axis(k, sign)
    top = rear + d * (0.55 * L["length"]) - Vector((0, 0, 0.5 * L["d"] - 0.05))
    base = Vector((top.x, top.y + 1.2, 0.0))
    import hull as H
    from geom import S0
    sb = base.y + S0
    base.z = H.roof_z(sb, abs(base.x)) or float(S.TOP(sb))
    base.z -= 0.05
    from lib import bl
    a = mk.tube(name + "_a", coll, [base, base + (top - base) * 0.55], 0.10, mat, seg=14)
    b = mk.tube(name + "_b", coll, [base + (top - base) * 0.45, top], 0.065, mat, seg=14)
    return bl.join([a, b], name)


def cradle(name, coll, mat, k):
    """Blast fairing on the deck under the rear of pair k: a low hump the
    width of the pair, with the two pivot brackets."""
    import hull as H
    rear, d, front = axis(k, 1)
    from geom import S0
    s_r = rear.y + S0
    s0, s1 = s_r - 4.2, s_r + 0.55
    rings = []
    W = L["b"] + 0.5 * L["d"] + 0.10
    for s in np.linspace(s0, s1, 22):
        t = (s - s0) / (s1 - s0)
        h = 0.05 + 0.62 * math.sin(0.5 * math.pi * min(1.0, t / 0.82)) ** 1.6
        if t > 0.9:
            h *= max(0.0, 1.0 - (t - 0.9) / 0.1) ** 0.5 * 0.85 + 0.15
        ring = []
        n = 24
        for j in range(n):
            a = 2 * math.pi * j / n
            c, sn = math.cos(a), math.sin(a)
            y = W * c * (0.85 + 0.15 * abs(sn))
            zr = H.roof_z(s, abs(y)) or float(S.TOP(s))
            zt = float(S.TOP(s))
            z = (zr - 0.25) if sn < 0 else (zt + h - (zt - zr) * 0.3)
            z = z * abs(sn) + (zr - 0.02) * (1 - abs(sn))
            ring.append(P(s, y, z))
        rings.append(ring)
    from lib import bl
    hump = mk.solid_loft(name + "_hump", coll, rings, mat, cap0="fan", cap1="fan", smooth=40.0)
    objs = [hump]
    for sign in (1, -1):
        r, dd, _ = axis(k, sign)
        c = r + Vector((0, 0.05, -0.35))
        objs.append(bl.box(f"{name}_brk{sign}", coll, (0.22, 0.45, 0.75), c, mat, bevel=0.04))
    return bl.join(objs, name)


def build(coll, mats, game=True):
    out = {}
    prof = tube_profile()
    for k in range(3):
        for sign, sx in ((1, "L"), (-1, "R")):
            rear, d, front = axis(k, sign)
            nm = f"Launcher_{k + 1}_{sx}"
            out[nm] = mk.revolve_profile(nm, coll, prof, rear, d, mats["launcher"], seg=48, smooth=40.0)
            out[f"LauncherBands_{k + 1}_{sx}"] = bands(f"LauncherBands_{k + 1}_{sx}", coll, mats["launcher"], k, sign)
            out[f"LauncherRam_{k + 1}_{sx}"] = ram(f"LauncherRam_{k + 1}_{sx}", coll, mats["metal"], k, sign)
        out[f"LauncherCradle_{k + 1}"] = cradle(f"LauncherCradle_{k + 1}", coll, mats["skin"], k)
    return out
