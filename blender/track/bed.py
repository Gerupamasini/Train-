"""道床: 砕石（狭軌・標準軌）と、スラブ軌道（路盤コンクリート・CA モルタル・軌道スラブ・突起）。"""
import math

import spec as S
from lib import bl, sweep


def ballast(name, coll, key, v, mats, length, lod=0):
    b, R, q = S.BALLAST[key], S.RAILS[v["rail"]], S.SLEEPERS[v["sleeper"]]
    zt = -R["h"] - S.PAD - b["drop"]                       # 砕石の上面（まくらぎの上面より少し下）
    zb = -R["h"] - S.PAD - q["h_seat"] - b["depth"]
    w = b["top"]
    foot = w + (zt - zb) * b["slope"]
    ry = v["gauge"] / 2 + .03
    if lod:
        half = [(foot, zb), (w, zt), (0.0, zt - .02)]
    else:                                                  # 肩の丸み、レールの下の低いところ、中央のくぼみ
        half = [(foot + .18, zb - .02), (foot, zb + .03), (w + (zt - zb) * b["slope"] * .5, (zt + zb) / 2 + .012), (w + .07, zt - .016), (w - .06, zt + .022),
                (q["L"] / 2 + .02, zt + .018), (ry + .16, zt), (ry, zt - .030), (ry - .16, zt - .004), (.2, zt - .010)]
    right = [(-y, z) for y, z in half]
    left = half[::-1] if half[-1][0] > 0 else half[-2::-1]
    return sweep.strip(name, coll, right + left, length, mats["stones"], tile=S.STONE_TILE, nx=1 if lod else 2, smooth=60)


def slab_base(name, coll, v, mats, length):
    """路盤コンクリート（連続）。"""
    q = S.SLAB
    top = _slab_top(v) - q["t"] - q["mortar"]
    w = q["base_w"] / 2
    prof = [(-w, top - q["base_t"]), (-w, top - .015), (-w + .015, top), (w - .015, top), (w, top - .015), (w, top - q["base_t"])]
    return sweep.strip(name, coll, prof, length, mats["concrete"], tile=2.0, smooth=30)


def _slab_top(v):
    return -S.RAILS[v["rail"]]["h"] - S.PAD - .030


def slab_panel(name, coll, v, mats, lod=0):
    """軌道スラブ 1 枚と、すき間の突起。x = 0 はスラブとスラブのすき間の中央。"""
    q = S.SLAB
    top = _slab_top(v)
    L, w, g, r = q["L"], q["w"], q["gap"], q["stopper_r"] + .035
    n = 1 if lod else 7
    # 両端に突起をよける半円の切り欠き
    arc = [] if lod else [(r * math.cos(a), r * math.sin(a)) for a in (math.pi / 2 - math.pi * i / n for i in range(n + 1))]
    x0, x1 = g / 2, L - g / 2
    pts = [(x0, w / 2)] + [(max(x, x0), y) for x, y in arc] + [(x0, -w / 2), (x1, -w / 2)] + [(min(L - x, x1), -y) for x, y in arc] + [(x1, w / 2)]
    body = bl.prism(name + "_slab", coll, pts[::-1], "XY", top - q["t"], top, mats["slab"], bevel=0 if lod else .012, seg=1, smooth=30)
    mort = bl.prism(name + "_mortar", coll, [(x + (.02 if x < L / 2 else -.02), y * .985) for x, y in pts[::-1]], "XY", top - q["t"] - q["mortar"], top - q["t"], mats["mortar"], smooth=30)
    stop = bl.cyl(name + "_stopper", coll, q["stopper_r"], q["stopper_h"], (0, 0, top - q["t"] - q["mortar"] + q["stopper_h"] / 2), "Z", 10 if lod else 24, mats["concrete"], bevel=0 if lod else .012)
    for o in (body, mort, stop):
        sweep.box_uv(o, 2.0)
    return bl.join([body, mort, stop], name)
