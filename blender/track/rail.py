"""レール: JIS の断面を x 方向に押し出す。上面が z = 0、中心が y = 0。"""
import math

import spec as S
from lib import bl, sweep


def profile(kind, lod=0):
    """右の足の外側から、頭を越えて左の足の外側まで（底面は省く）。(y, z)。"""
    R = S.RAILS[kind]
    h, f, hd, w = R["h"], R["foot"] / 2, R["head"] / 2, R["web"] / 2
    zt, zh = 0.0, -R["head_h"]                       # 頭頂、頭部の下端
    zf, ze = -h + R["foot_h"], -h + R["foot_edge"]   # 足の付け根、足先の上面
    if lod:
        half = [(f, -h), (f, ze), (w, zf), (w, zh), (hd, zh + .010), (hd, zt - .010), (S.TREAD, zt - .001)]
    else:
        half = [(f, -h), (f, ze - .001), (f - .003, ze), (w + .022, zf - .006), (w + .008, zf + .004), (w + .001, zf + .018), (w, (zf + zh) / 2),
                (w + .001, zh - .012), (w + .008, zh - .002), (hd - .003, zh + .006), (hd, zh + .010), (hd, zt - .014)]
        r = .013
        half += [(hd - r + r * math.cos(a), zt - .0145 + r * math.sin(a)) for a in (math.radians(d) for d in (25, 50, 70))]
        half += [(S.TREAD, zt - .0009)]
    right = [(-y, z) for y, z in half]
    return right + [(-S.TREAD * .4, 0.0), (S.TREAD * .4, 0.0)] + half[::-1] if not lod else right + half[::-1]


def rail(name, coll, kind, length, mats, lod=0):
    p = profile(kind, lod)
    zf = -S.RAILS[kind]["h"] + S.RAILS[kind]["foot_h"] + .002
    seg = []
    for a, b in zip(p, p[1:]):
        if max(abs(a[0]), abs(b[0])) <= S.TREAD + 1e-6 and min(a[1], b[1]) > -.004:
            seg.append(1)
        elif max(a[1], b[1]) < zf:
            seg.append(2)
        else:
            seg.append(0)
    return sweep.strip(name, coll, p, length, [mats["rust"], mats["tread"], mats["foot"]], tile=1.0, seg_mats=seg, smooth=32)


def joint(name, coll, kind, mats):
    """継目板: 内外 2 枚と、ボルト 4 本。x = 0 が継目。"""
    R, F = S.RAILS[kind], S.FISH
    w = R["web"] / 2
    z0, z1 = -R["h"] + R["foot_h"] + .004, -R["head_h"] - .004
    out = []
    for s in (-1, 1):
        zc = (z0 + z1) / 2
        prof = [(s * w, z0), (s * (w + .024), z0 + .002), (s * (w + .019), z0 + .020), (s * (w + .016), zc), (s * (w + .019), z1 - .016), (s * (w + .022), z1 - .001), (s * w, z1)]
        sec = [[(x, y, z) for y, z in prof] for x in (-F["L"] / 2, F["L"] / 2)]
        out.append(sweep.loft(f"{name}_plate{s}", coll, sec, mats["plate"], 25))
        for i in range(F["bolts"]):
            x = (i - (F["bolts"] - 1) / 2) * F["pitch"]
            out.append(bl.cyl(f"{name}_nut{s}{i}", coll, .019, .024, (x, s * (w + .028), zc), "Y", 6, mats["bolt"]))
            out.append(bl.cyl(f"{name}_end{s}{i}", coll, .011, .050, (x, s * (w + .036), zc), "Y", 8, mats["bolt"]))
    gap = bl.box(f"{name}_gap", coll, (.006, R["head"] + .001, R["head_h"]), (0, 0, -R["head_h"] / 2 + .0004), mats["pad"])
    return bl.join(out + [gap], name)
