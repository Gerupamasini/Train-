"""PC まくらぎと締結装置、スラブ用の締結装置、分岐器用の合成まくらぎ。原点は軌道中心・レール上面。"""
import math

import spec as S
from lib import bl, sweep


def rail_y(v):
    return v["gauge"] / 2 + S.RAILS[v["rail"]]["head"] / 2


def fastening(name, coll, v, y, mats, base_z):
    """板ばね式の締結装置 1 組（レール 1 本分）。base_z はレール座面の高さ。"""
    R = S.RAILS[v["rail"]]
    f, seat = R["foot"] / 2, -R["h"]
    out = [bl.box(f"{name}_pad", coll, (.140, R["foot"] + .006, seat - base_z), (0, y, (seat + base_z) / 2), mats["pad"])]
    for s in (-1, 1):
        ze = seat + R["foot_edge"]
        prof = [(f - .020, ze + .009), (f - .004, ze + .013), (f + .018, ze + .022), (f + .040, ze + .020), (f + .058, ze + .004), (f + .066, base_z + .002),
                (f + .058, base_z + .002), (f + .050, ze - .002), (f + .036, ze + .012), (f + .018, ze + .014), (f - .004, ze + .005), (f - .020, ze + .001)]
        sec = [[(x, y + s * a, z) for a, z in prof] for x in (-.050, .050)]
        out.append(sweep.loft(f"{name}_spring{s}", coll, sec, mats["clip"], 40))
        out.append(bl.box(f"{name}_block{s}", coll, (.100, .030, .022), (0, y + s * (f + .018), base_z + .011), mats["pad"]))
        out.append(bl.cyl(f"{name}_washer{s}", coll, .024, .006, (0, y + s * (f + .029), ze + .024), "Z", 12, mats["bolt"]))
        out.append(bl.cyl(f"{name}_nut{s}", coll, .018, .020, (0, y + s * (f + .029), ze + .037), "Z", 6, mats["bolt"]))
        out.append(bl.cyl(f"{name}_bolt{s}", coll, .011, .052, (0, y + s * (f + .029), ze + .048), "Z", 8, mats["bolt"]))
    return out


def _section(q, y, h, lod):
    """まくらぎの横断面（x-z）を位置 y に置く。h は底からの高さ。"""
    b, t, top = q["wb"] / 2, q["wt"] / 2, q["z_top"] - (q["h_seat"] - h)
    bot = q["z_top"] - q["h_seat"]
    c = .012
    if lod:
        p = [(-b, bot), (b, bot), (t, top), (-t, top)]
    else:
        p = [(-b, bot), (b, bot), (b, bot + .05), (t + .004, top - c), (t - c, top), (-t + c, top), (-t - .004, top - c), (-b, bot + .05)]
    return [(x, y, z) for x, z in p]


def pc(name, coll, v, mats, lod=0):
    q = dict(S.SLEEPERS[v["sleeper"]])
    R = S.RAILS[v["rail"]]
    ry = rail_y(v)
    q["z_top"] = -R["h"] - S.PAD                      # レール座面
    L, m = q["L"] / 2, R["foot"] / 2 + .085
    st = [(L, q["h_end"] - .012), (L - .015, q["h_end"]), (ry + m, q["h_seat"]), (ry - m, q["h_seat"]), (ry - m - .16, q["h_mid"] + .008), (.12, q["h_mid"])]
    if lod:
        st = [(L, q["h_end"]), (.12, q["h_mid"])]
    half = [_section(q, y, h, lod) for y, h in st]
    other = [_section(q, -y, h, lod) for y, h in st[::-1]]
    body = sweep.box_uv(sweep.loft(name + "_body", coll, half + other, mats["concrete"], 28), 2.0)
    parts = [body]
    if not lod:
        for s in (-1, 1):
            parts += fastening(f"{name}_f{s}", coll, v, s * ry, mats, q["z_top"])
    return bl.join(parts, name)


def slab_fastening(name, coll, v, mats, lod=0):
    """直結形締結装置: タイプレートと板ばね。"""
    R = S.RAILS[v["rail"]]
    seat = -R["h"] - S.PAD
    parts = []
    for s in (-1, 1):
        y = s * rail_y(v)
        parts.append(bl.box(f"{name}_plate{s}", coll, (.160, .360, .020), (0, y, seat - .010), mats["plate"], bevel=0 if lod else .003, seg=1))
        if not lod:
            parts.append(bl.box(f"{name}_mat{s}", coll, (.172, .372, .010), (0, y, seat - .025), mats["pad"]))
            parts += fastening(f"{name}_f{s}", coll, v, y, mats, seat)
            for sx in (-1, 1):
                parts.append(bl.cyl(f"{name}_anchor{s}{sx}", coll, .017, .034, (sx * .045, y + sx * .150, seat + .014), "Z", 6, mats["bolt"]))
    return bl.join(parts, name)


def turnout_sleeper(name, coll, mats, z_top, lod=0):
    """長さ 1 m（y = 0〜1）の合成まくらぎ。シミュレーターが横に伸ばして使う。"""
    q = S.TURNOUT_SLEEPER
    o = bl.box(name, coll, (q["w"], 1.0, q["h"]), (0, .5, z_top - q["h"] / 2), mats["synthetic"], bevel=0 if lod else .006, seg=1)
    return sweep.box_uv(o, 1.0)


def seat(name, coll, v, mats, lod=0):
    """分岐器の床板と締結（レール 1 本分）。原点はレールの中心。"""
    R = S.RAILS[v["rail"]]
    z = -R["h"] - S.PAD
    p = [bl.box(f"{name}_plate", coll, (.150, .330, .016), (0, 0, z - .008), mats["plate"], bevel=0 if lod else .003, seg=1)]
    if not lod:
        p += fastening(name, coll, v, 0.0, mats, z)
    return bl.join(p, name)


def point_machine(name, coll, v, mats, lod=0):
    """電気転てつ機（NS 形ふう）: 箱・ふた・転てつ棒。原点は軌道中心、箱は左 (+y) 側。"""
    y0 = v["gauge"] / 2 + .62
    zt = -S.RAILS[v["rail"]]["h"] + .06
    seg = 0 if lod else .018
    p = [bl.box(f"{name}_box", coll, (.38, .82, .23), (0, y0 + .41, zt - .115), mats["box"], bevel=seg, seg=2),
         bl.box(f"{name}_lid", coll, (.40, .50, .05), (0, y0 + .52, zt + .020), mats["box"], bevel=seg, seg=2),
         bl.cyl(f"{name}_motor", coll, .10, .30, (0, y0 + .20, zt + .02), "Y", 10 if lod else 20, mats["box"], bevel=0 if lod else .01)]
    if not lod:
        for dx in (-.06, .06):
            p.append(bl.box(f"{name}_rod{dx}", coll, (.034, y0 + v["gauge"] / 2 + .1, .034), (dx, (y0 - v["gauge"] / 2 - .1) / 2 + .02, zt - .165), mats["rod"], bevel=.004, seg=1))
        for a in (-.12, .12):
            p.append(bl.cyl(f"{name}_foot{a}", coll, .016, .03, (a, y0 + .78, zt - .21), "Z", 6, mats["bolt"]))
    return bl.join(p, name)
