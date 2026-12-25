"""駅: ホーム（曲げて並べる断面と端の壁）、上屋、ベンチ、駅名標。z = 0 がホーム面、y = 0 が縁端。"""
import spec as S
from lib import bl, sweep


def _profile(lod):
    q = S.PLATFORM
    w, z = q["w"], -q["wall"]
    l0, l1 = q["line"]
    t0, t1 = q["tactile"]
    pts = [(.10, z), (.10, -.24), (.0, -.20), (0, -.02), (.02, 0), (l0, 0), (l1, 0), (q["coping"], 0), (t0, 0), (t1, 0), (w - .10, .0), (w, -.02), (w, z)]
    mat = [0, 0, 0, 0, 0, 1, 0, 2, 3, 2, 0, 0]
    return pts, mat


def body(name, coll, m, lod=0):
    pts, mat = _profile(lod)
    mats = [m["concrete"], m["white"], m["asphalt"], m["tactile"]]
    o = sweep.strip(name, coll, pts, S.MODULE, mats, tile=2.0, seg_mats=mat, smooth=30)
    # 点字ブロックだけは 1 枚 30 cm の実寸にする（モジュールの長さで割り切れるように 2.5 m に 8 枚）
    uv = o.data.uv_layers.active.data
    for f in o.data.polygons:
        if f.material_index == 3:
            for li in f.loop_indices:
                v = o.data.vertices[o.data.loops[li].vertex_index].co
                uv[li].uv = (v.x / S.MODULE * 8, (v.y - S.PLATFORM["tactile"][0]) / .30)
    parts = [o]
    if not lod:
        h, y = S.PLATFORM["fence_h"], S.PLATFORM["w"] - .12
        for z in (h, h * .62, h * .28):
            parts.append(sweep.strip(f"{name}_r{z:.2f}", coll, bl.rrect(.045, .045, .018, 2, y, z)[::-1], S.MODULE, m["steel"], closed=True, smooth=50))
        parts.append(bl.box(name + "_post", coll, (.05, .05, h), (S.MODULE / 2, y, h / 2), m["steel"]))
    return bl.join(parts, name)


def end(name, coll, m, lod=0):
    """端の壁。向きは +x（反対の端では裏返す）。"""
    pts, _ = _profile(lod)
    o = bl.prism(name, coll, pts, "YZ", -.02, .02, m["concrete"], smooth=20)
    return sweep.box_uv(o, 2.0)


def canopy(name, coll, m, lod=0):
    """上屋 1 スパン（10 m）。x は 0〜10。V 形の屋根を中央の柱で支える。"""
    q = S.CANOPY
    L, yc, h, c = q["L"], q["col_y"], q["h"], q["col"]
    y0, y1, up = q["y0"], q["y1"], q["rise"]
    p = []
    n = 1 if lod else 40                                       # 折板の山
    prof = lambda y: h + .12 + up * abs(y - yc) / (yc - y0)
    ridge = [] if lod else [(0, 0), (.045, .05), (.125, .05), (.17, 0)]
    if lod:
        for a, b in ((y0, yc), (yc, y1)):
            p.append(bl.prism(f"{name}_roof{a:.1f}", coll, [(a, prof(a)), (b, prof(b)), (b, prof(b) + .06), (a, prof(a) + .06)], "YZ", 0, L, m["roof"], smooth=20))
    else:
        step = L / n
        xs = [(i * step + dx * step / .25, dz) for i in range(n) for dx, dz in ridge] + [(L, 0)]
        for a, b in ((y0, yc), (yc, y1)):
            top = [(x, a, prof(a) + dz) for x, dz in xs] + [(x, a, prof(a) + dz - .012) for x, dz in xs[::-1]]
            bot = [(x, b, z - prof(a) + prof(b)) for x, _, z in top]
            p.append(sweep.loft(f"{name}_roof{a:.1f}", coll, [top, bot], m["roof"], 10, caps=False))
    for x in (2.5, 7.5):
        p.append(bl.box(f"{name}_col{x}", coll, (c, c, h), (x, yc, h / 2), m["white"], bevel=0 if lod else .012, seg=2))
        for a in (y0 + .1, y1 - .1):
            p.append(bl.prism(f"{name}_arm{x}{a:.1f}", coll, [(yc, h - .22), (yc, h + .10), (a, prof(a) - .02), (a, prof(a) - .10)], "YZ", x - .05, x + .05, m["white"], smooth=20))
    for y in ((y0 + yc) / 2, (y1 + yc) / 2, y0 + .06, y1 - .06, yc):
        p.append(bl.box(f"{name}_purlin{y:.2f}", coll, (L, .06, .10), (L / 2, y, prof(y) - .06), m["white"]))
    p.append(bl.box(name + "_gutter", coll, (L, .16, .08), (L / 2, yc, h + .16), m["steel"]))
    for x in (1.25, 3.75, 6.25, 8.75):
        y = 1.75
        p.append(bl.box(f"{name}_lampcase{x}", coll, (1.25, .16, .05), (x, y, h - .02), m["white"]))
        p.append(bl.box(f"{name}_lamp{x}", coll, (1.20, .10, .03), (x, y, h - .058), m["lamp"]))
        if not lod:
            p.append(bl.box(f"{name}_hang{x}", coll, (.03, .03, .30), (x, y, h + .12), m["white"]))
    return bl.join(p, name)


def bench(name, coll, m, lod=0):
    """4 人がけのベンチ。線路 (-y) を向く。"""
    p = [bl.box(name + "_beam", coll, (2.1, .06, .06), (0, 0, .36), m["steel"])]
    for i in range(4):
        x = (i - 1.5) * .53
        p.append(bl.box(f"{name}_seat{i}", coll, (.45, .42, .045), (x, -.03, .42), m["bench"], bevel=0 if lod else .018, seg=2, rot=(.06, 0, 0)))
        p.append(bl.box(f"{name}_back{i}", coll, (.45, .045, .38), (x, .21, .64), m["bench"], bevel=0 if lod else .018, seg=2, rot=(-.16, 0, 0)))
    for x in (-.8, .8):
        p.append(bl.box(f"{name}_leg{x}", coll, (.05, .05, .36), (x, 0, .18), m["steel"]))
        p.append(bl.box(f"{name}_foot{x}", coll, (.06, .42, .03), (x, 0, .015), m["steel"]))
    return bl.join(p, name)


def board(name, coll, m, lod=0):
    """駅名標の枠と脚。面（文字）は board_face に分け、シミュレーターが駅名を描く。"""
    p = [bl.box(name + "_case", coll, (1.86, .10, 1.06), (0, 0, 1.62), m["white"], bevel=0 if lod else .02, seg=2)]
    for x in (-.78, .78):
        p.append(bl.box(f"{name}_leg{x}", coll, (.07, .07, 1.10), (x, 0, .55), m["steel"]))
    return bl.join(p, name)


def _plane(name, coll, w, h, y, z, mat):
    """(-y) を向いた四角い面。UV は 0〜1。"""
    import bmesh
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    vs = [bm.verts.new((sx * w / 2, y, z + sz * h / 2)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    f = bm.faces.new(vs)
    for lp, c in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lp[uv].uv = c
    return bl.from_bm(name, bm, coll, mat, 0)


def board_face(name, coll, m, lod=0):
    return _plane(name, coll, 1.76, .96, -.0515, 1.62, m["white"])
