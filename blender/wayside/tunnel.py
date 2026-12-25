"""トンネル: 覆工（内側から見る面）と坑門。左半分だけ作り、右は裏返して使う。z = 0 はレール上面。

Lining / Portal          単線用（中心は軌道中心）
LiningPair / PortalPair  複線用（中心は軌道中心から右へ PAIR/2）
"""
import math

import spec as S
from lib import bl, sweep


def _arch(pair, n, extra=0.0):
    """中心の天井から左の壁の下までの点 (y, z)。"""
    q = S.TUNNEL
    w = (q["pair_w"] if pair else q["single_w"]) + extra
    top = (q["pair_top"] if pair else q["single_top"]) + extra
    y0 = -S.PAIR / 2 if pair else 0.0
    zs = q["spring"]
    pts = [(y0 + w * math.sin(a), zs + (top - zs) * math.cos(a)) for a in (math.pi / 2 * i / n for i in range(n + 1))]
    return pts + [(y0 + w * .97, q["invert"])]


def lining(name, coll, m, pair, lod=0):
    pts = _arch(pair, 5 if lod else 12)
    o = sweep.strip(name, coll, pts[::-1], S.MODULE, m["dark_concrete"], tile=2.0, smooth=35)
    if lod:
        return o
    y, z = pts[-1][0] - .07, 1.35                              # 壁のケーブルと照明
    parts = [o] + [sweep.strip(f"{name}_c{i}", coll, bl.rrect(.05, .05, .024, 2, y - .02, z + i * .11)[::-1], S.MODULE, m["dark"], closed=True, smooth=50) for i in range(3)]
    return bl.join(parts, name)


def portal(name, coll, m, pair, lod=0):
    """面壁（-x を向く）。厚み 0.8 m、アーチの縁取り・笠石・翼壁つき。"""
    q = S.TUNNEL
    y0 = -S.PAIR / 2 if pair else 0.0
    n = 5 if lod else 12
    inner = _arch(pair, n)[:-1]
    inner = inner + [(inner[-1][0], q["invert"] - 1.2)]
    w = q["pair_w"] if pair else q["single_w"]
    yw, zt = y0 + w + q["portal_side"], (q["pair_top"] if pair else q["single_top"]) + q["portal_up"]
    outer = [(y0, zt), (yw, zt), (yw, q["invert"] - 1.2)]
    face = bl.prism(name + "_wall", coll, inner[::-1] + outer, "YZ", 0, .8, m["concrete"], smooth=25)
    ring_o = _arch(pair, n, .42)[:-1]
    ring_o = ring_o + [(ring_o[-1][0], q["invert"] - 1.2)]
    ring = bl.prism(name + "_ring", coll, inner[::-1] + ring_o, "YZ", -.10, .02, m["dark_concrete"], smooth=25)
    cope = bl.box_minmax(name + "_cope", coll, (-.14, y0, zt - .02), (.94, yw + .12, zt + .26), m["dark_concrete"])
    # 翼壁: 坑門の前で、わきの斜面の土を押さえる
    L, (z0, z1), b = q["wing"], q["wing_z"], q["invert"] - 1.2
    wing = bl.prism(name + "_wing", coll, [(-L, b), (.02, b), (.02, z1), (-L, z0)], "XZ", yw - q["wing_t"], yw, m["concrete"], smooth=25)
    cap = bl.prism(name + "_cap", coll, [(-L - .06, z0 - .02), (.0, z1 - .02), (.0, z1 + .20), (-L - .06, z0 + .20)], "XZ", yw - q["wing_t"] - .06, yw + .06, m["dark_concrete"], smooth=25)
    parts = [face, ring, cope, wing, cap]
    for o in parts:
        sweep.box_uv(o, 2.0)
    return bl.join(parts, name)
