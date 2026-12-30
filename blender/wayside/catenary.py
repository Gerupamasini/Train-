"""架線柱: 鋼管柱、可動ブラケット（がいし 2 個）、曲線引金具、き電線の腕金。

z = 0 はレール上面、y = 0 は軌道中心、柱は左 (+y)。電線はシミュレーターが柱の間に張る。
"""
import math

import spec as S
from lib import bl


def _insulator(name, coll, a, b, m, lod):
    """a から b へ向かう長幹がいし。"""
    from mathutils import Vector
    a, b = Vector(a), Vector(b)
    L = (b - a).length
    if lod:
        return [bl.curve_mesh(name, coll, [tuple(a), tuple(b)], .045, m["insulator"], 4)]
    prof = [(.0001, 0), (.035, 0), (.035, .05)]
    n = int((L - .10) / .035)
    for i in range(n):
        z = .05 + i * .035
        prof += [(.030, z + .004), (.062, z + .016), (.062, z + .020), (.030, z + .030)]
    prof += [(.035, L - .05), (.035, L), (.0001, L)]
    o = bl.revolve(name, coll, prof, (0, 0, 0), "Z", 14, m["insulator"], 40)
    q = (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
    q.translation = a
    return [bl.transform_mesh(o, q)]


def mast(name, coll, m, side, lod=0):
    """side: 電線の左右の振り（+1 柱側へ引く / -1 反対側へ押す）。"""
    q = S.MAST
    Y, r, zc, zm = q["y"], q["r"], q["contact"], q["messenger"]
    ys = side * q["stagger"]
    seg = 8 if lod else 20
    p = [bl.cyl(name + "_pole", coll, r, q["top"] - q["foot"], (0, Y, (q["top"] + q["foot"]) / 2), "Z", seg, m["steel"], r2=r * .82)]
    tube = lambda n, pts, rad, mat="steel": p.append(bl.curve_mesh(f"{name}_{n}", coll, pts, rad, m[mat], 4 if lod else 8))
    face = Y - r
    # 水平パイプ（引き）と斜めパイプ（支え）。がいしは柱側
    z_top, z_low = zm + .12, zc + .35
    p += _insulator(name + "_ins1", coll, (0, face - .10, z_top + .02), (0, face - .62, z_top + .01), m, lod)
    p += _insulator(name + "_ins2", coll, (0, face - .10, z_low), (0, face - .55, z_low + .20), m, lod)
    tube("pull", [(0, face - .60, z_top + .01), (0, ys - .28, z_top)], .024)
    tube("strut", [(0, face - .53, z_low + .19), (0, ys + .02, z_top - .02)], .030)
    tube("reg", [(0, face - .90, z_low + .33), (0, ys - .62 if side > 0 else ys - .30, zc + .42)], .017)
    # 曲線引金具: 電車線を横から押さえる腕
    a = ys + (.95 if side > 0 else -.0)
    if side > 0:
        tube("steady", [(0, a - .10, zc + .40), (0, a - .35, zc + .22), (0, ys, zc + .02)], .011)
    else:
        tube("steady", [(0, ys - .28, zc + .42), (0, ys - .26, zc + .26), (0, ys + .0, zc + .02)], .011)
    if not lod:
        for z in (z_top + .02, z_low):
            p.append(bl.box(f"{name}_band{z:.2f}", coll, (.38, .38, .08), (0, Y, z), m["dark"], bevel=.01, seg=1))
            p.append(bl.box(f"{name}_lug{z:.2f}", coll, (.05, .14, .06), (0, face - .05, z), m["dark"], bevel=.006, seg=1))
        p.append(bl.cyl(name + "_clamp", coll, .03, .07, (0, ys, zm + .03), "X", 10, m["dark"]))
        p.append(bl.cyl(name + "_cap", coll, r * .86, .03, (0, Y, q["top"] + .015), "Z", seg, m["dark"]))
        p.append(bl.box(name + "_plate", coll, (.56, .56, .04), (0, Y, q["foot"] + .02), m["dark"], bevel=.006, seg=1))
        for i in range(8):
            t = math.pi * (i + .5) / 4
            p.append(bl.cyl(f"{name}_bolt{i}", coll, .018, .07, (.23 * math.cos(t), Y + .23 * math.sin(t), q["foot"] + .07), "Z", 6, m["dark"]))
    # き電線の腕金
    z = q["top"] - .35
    p.append(bl.box(name + "_arm", coll, (.075, 1.15, .075), (0, Y + .45, z), m["steel"]))
    for y in (Y + .95, Y + .45):
        p += _insulator(f"{name}_ins{y:.2f}", coll, (0, y, z + .04), (0, y, z + .36), m, lod)
    return bl.join(p, name)


def gantry_column(name, coll, m, lod=0):
    """門形の柱。y = 0 が柱の中心。"""
    g = S.GANTRY
    p = [bl.cyl(name + "_pole", coll, g["r"], g["top"] - g["foot"], (0, 0, (g["top"] + g["foot"]) / 2), "Z", 8 if lod else 20, m["steel"])]
    if not lod:
        p.append(bl.cyl(name + "_cap", coll, g["r"] * 1.05, .03, (0, 0, g["top"] + .015), "Z", 20, m["dark"]))
        p.append(bl.box(name + "_plate", coll, (.62, .62, .04), (0, 0, g["foot"] + .02), m["dark"], bevel=.006, seg=1))
        for z in g["beam"]:
            p.append(bl.box(f"{name}_band{z:.2f}", coll, (.46, .46, .10), (0, 0, z), m["dark"], bevel=.01, seg=1))
    return bl.join(p, name)


def gantry_beam(name, coll, m, lod=0):
    """門形の梁 1 m 分（y = -0.5〜0.5）。上弦 1 本・下弦 2 本の三角トラス。"""
    g = S.GANTRY
    z0, z1 = g["beam"]
    h, n, k = g["half"], 4 if lod else 8, "steel"
    p = [bl.cyl(f"{name}_c{i}", coll, .055, 1.0, (x, 0, z), "Y", n, m[k]) for i, (x, z) in enumerate(((0, z1), (-h, z0), (h, z0)))]
    rod = lambda i, a, b: p.append(bl.curve_mesh(f"{name}_r{i}", coll, [a, b], .022, m[k], 3 if lod else 6))
    for s in (-1, 1):
        rod(f"a{s}", (s * h, -.5, z0), (0, 0, z1))
        rod(f"b{s}", (0, 0, z1), (s * h, .5, z0))
    if not lod:
        rod("c", (-h, -.5, z0), (h, 0, z0))
        rod("d", (h, 0, z0), (-h, .5, z0))
    return bl.join(p, name)


def gantry_drop(name, coll, m, lod=0):
    """梁から吊る束と可動ブラケット。y = 0 は軌道中心、束は左。"""
    g, q = S.GANTRY, S.MAST
    Y, zc, zm = g["drop_y"], q["contact"], q["messenger"]
    top, low = g["beam"][0], zc + .25
    p = [bl.cyl(name + "_post", coll, .07, top - low, (0, Y, (top + low) / 2), "Z", 6 if lod else 12, m["steel"])]
    tube = lambda n, pts, rad: p.append(bl.curve_mesh(f"{name}_{n}", coll, pts, rad, m["steel"], 4 if lod else 8))
    z_top, z_low = zm + .12, zc + .35
    p += _insulator(name + "_ins1", coll, (0, Y - .07, z_top), (0, Y - .52, z_top), m, lod)
    p += _insulator(name + "_ins2", coll, (0, Y - .07, z_low), (0, Y - .48, z_low + .16), m, lod)
    tube("pull", [(0, Y - .50, z_top), (0, -.25, z_top)], .024)
    tube("strut", [(0, Y - .47, z_low + .16), (0, .02, z_top - .02)], .030)
    tube("steady", [(0, .75, zc + .52), (0, .55, zc + .26), (0, 0, zc + .02)], .011)
    if not lod:
        p.append(bl.box(name + "_plate", coll, (.30, .30, .03), (0, Y, top + .01), m["dark"]))
    return bl.join(p, name)
