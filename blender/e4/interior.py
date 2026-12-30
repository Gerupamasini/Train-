"""室内: 2 階・1 階・平屋の客室、出入り台と階段、車端の部屋、運転台。

車両ごとに違うのは先頭車だけで、中間車の客室と車端の部屋は種類ごとに 1 つ作って複製する。
座席の並び・柄・色・天井・扉は公開写真と定員に合わせた。寸法は写真計測ではなく、窓と扉の位置から
割り付けた推定（models/e4/REFERENCES.md）。
"""
import math

import numpy as np

import seats
import spec as S
from body import side_rows
from details import box, disc, lathe, tube
from mesh import Patch, Soup, inside, offset_loop, rrect, unit
from surf import SMEAN

UP = np.array([0, 0, 1.0])
EYE = np.eye(3)
X = lambda d: S.X_TIP - d

WALL = WALL_CAB = S.WALL                         # 外板から内張りまで
D_CAB, D_CREW, D_STAIR = 7.128, 8.818, 10.265   # 先頭車: 運転室の後ろの壁、乗務員室の後ろの壁、前の出入り台の後ろの壁
D_SHARE = 10.0                                  # これより前の室内は E444 と E453 で共通
Z_CAB = 1.80
Z_CEIL_LOW, Z_CEIL_UP, Z_CEIL_ENT = 2.31, 4.34, 3.58
# 台車中心からの位置（車端へ向かって正）: 客室の端の壁、出入り台の前後の壁
B_SAL, B_VEST, B_VEST2 = -3.20, -2.142, -.300
B_ROOM = (.02, 3.28)                            # 平屋客室の前後の壁


def zones():
    """選ばれている車両の (客室の範囲, 1 階の床の範囲)。d の小さい順"""
    r = S.BOGIE_D[1]
    if S.HEAD:
        sal = {1: (11.72, r + B_SAL), 8: (11.449, 18.027)}[S.NO]
        return sal, (D_STAIR, r + B_VEST)
    f = S.BOGIE_D[0]
    return (f - B_SAL, r + B_SAL), (f - B_VEST, r + B_VEST)


# ---- 内張り ---------------------------------------------------------------------
def lining(b, soup, d0, d1, floors, ztop=9.0):
    """窓と扉の開口がある内張り（b の側の片面）。面は室内を向く。floors = [(d の終わり, 床の高さ), ...]"""
    sh = b.sh
    if S.HEAD and d0 < 10:
        ds, vs = np.concatenate([np.arange(d0, 11.0, .13), np.arange(11.0, d1 - .05, .9), [d1]]), np.linspace(0, SMEAN * .86, 46)
    else:
        ds = np.linspace(d0, d1, max(3, int((d1 - d0) / .9)))
        vs = side_rows(sh, .35, 7.0)
        vs = np.append(vs[vs < SMEAN * .85], SMEAN * .86)
    us = sh.uv(np.stack([ds, ds * 0], 1))[:, 0]
    patch, holes = Patch(us, vs, .02), []

    def cut(loop, closed=True):
        uv = sh.uv(loop)
        patch.line(uv, closed)
        holes.append(uv)
    wins = [(x0, x1, z0, z1, r, .026, -.03) for x0, x1, z0, z1, r, _m, sides in S.WINDOWS if b.on(sides)]
    wins += [(*w, .022, -.045) for _box, w in S.DOORS]
    for x0, x1, z0, z1, r, f, o in wins:
        if d0 < x0 and x1 < d1:
            c = sh.shift(b.rr(x0, x1, z0, z1, r, 5, .4), f)
            cut(c)
            sh.wall(soup, c, c, o, -WALL - .002, "reveal")
    if "screen" in b.loops and d0 < 5:
        cut(sh.pt(b.clip(sh.uv(b.loops["screen"]))), False)
    ends = np.array([e for e, _z in floors])
    zf = lambda d: np.array([z for _e, z in floors])[np.minimum(np.searchsorted(ends, d), len(floors) - 1)] - .03
    a = d0
    for e, z in floors:
        if e < d1 - 1e-6:
            patch.line(sh.uv(np.array([(e, 0.0), (e, .86)])))
        if z == S.Z_FLOOR_ENT:                                        # 出入り台の床のすぐ下で切る
            patch.line(sh.uv(sh.side([(d, z - .085) for d in np.linspace(a + .02, min(e, d1) - .02, 14 if S.HEAD else 2)])))
        a = e
    uv, tri = patch.triangulate(lambda q: sh.pos(sh.pt(q)))
    c = uv[tri].mean(1)
    keep = np.ones(len(c), bool)
    for p in holes:
        keep &= ~inside(p, c)
    pc = sh.pt(c)
    z = sh.pos(pc)[:, 2]
    keep &= (z > zf(pc[:, 0]) - .06) & (z < ztop)
    tri, pc = tri[keep], pc[keep]
    pt = sh.pt(uv)
    cab_ = pt[:, 0] < D_CAB + .01 if S.HEAD else np.zeros(len(pt), bool)
    P, N = sh.pos(pt) - sh.nor(pt) * np.where(cab_, WALL_CAB, WALL)[:, None], -sh.nor(pt)
    soup.add(P[tri], N[tri], None, np.where(pc[:, 0] < D_CAB, "liner_cab", "liner") if S.HEAD else "liner")


def outline(sh, d, off):
    """d での内張りの半断面 (y, z)。屋根の中心から床の中心へ"""
    q = np.linspace(0, 1, 90)
    pt = np.stack([q * 0 + d, q], 1)
    p = sh.pos(pt) - sh.nor(pt) * off
    p[0, 1] = p[-1, 1] = 0
    return p[:, 1:]


def half_width(sh, d, z, off=WALL):
    o = outline(sh, d, off)
    k = np.where(o[:, 1] >= z)[0][-1]
    f = (o[k, 1] - z) / (o[k, 1] - o[k + 1, 1])
    return float(o[k, 0] * (1 - f) + o[k + 1, 0] * f)


def wall(sh, soup, d, z0, z1, door=None, mat="partition", off=WALL, t=.05):
    """横の仕切り壁（z0〜z1）。door = (半幅, 上端)"""
    o = outline(sh, d, off + .001)
    o = o[(o[:, 1] > z0) & (o[:, 1] < z1)]
    lo = [(half_width(sh, d, z0, off), z0)]
    top = [(0, z1), (half_width(sh, d, z1, off), z1)] if z1 < outline(sh, d, off)[0, 1] else []
    path = np.vstack([p for p in (top, o, lo) if len(p)])
    if door:
        w, h = door
        path = np.vstack([path, [(w, z0), (w, h), (0, h)]])
        a = np.array([(X(d) - t / 2, w, z0), (X(d) - t / 2, w, h), (X(d) - t / 2, 0, h)])
        soup.quads(a[:2], a[:2] + [t, 0, 0], [0, -1, 0], None, mat)
        soup.quads(a[1:], a[1:] + [t, 0, 0], [0, 0, -1], None, mat)
    else:
        path = np.vstack([path, [(0, z0)]])
    for s in (-1, 1):
        soup.polygon(np.c_[np.full(len(path), X(d) + s * t / 2), path], [s, 0, 0], None, mat)


def slab(sh, soup, d0, d1, z, up, mat, y0=0.0, off=WALL):
    """床（up=1）または天井（up=-1）"""
    g = np.linspace(d0, d1, 2 if d0 > 11 or not S.HEAD else 8)
    e = np.array([(X(d), half_width(sh, d, z, off) + .01, z) for d in g])
    i = e.copy()
    i[:, 1] = y0
    soup.quads(i, e, [0, 0, up], None, mat)


def extrude(soup, d0, d1, prof, mat, toward):
    """(y, z) の折れ線を車の長さ方向に伸ばす。面は点 toward の側を向く"""
    a = np.array([(X(d1), y, z) for y, z in prof])
    t = np.gradient(a, axis=0)
    n = unit(np.cross(t, [1.0, 0, 0]))
    n *= np.sign(np.einsum("ij,ij->i", n, np.array([0, *toward]) - a))[:, None]
    soup.quads(a, a + [d1 - d0, 0, 0], n, None, mat)


# ---- 部屋 -----------------------------------------------------------------------
def slide_doors(full, d, z0, z1, side, mat):
    """両引き戸（長円の窓つき）。2 階は青、1 階と平屋は黄、グリーン車の 2 階は木目"""
    x = X(d) + side * .030
    for s in (-1, 1):
        y = s * .205
        box(full, (x, y, .5 * (z0 + z1)), EYE, (.010, .200, .5 * (z1 - z0) - .004), mat, .003)
        o = rrect(y - s * .055 - .055, y - s * .055 + .055, z0 + .72, z0 + 1.62, .054, 6)
        full.polygon(np.c_[np.full(len(o), x + side * .0108), o], [side, 0, 0], None, "gap")
        r = offset_loop(o, -.010)
        full.quads(np.c_[np.full(len(o), x + side * .0112), o], np.c_[np.full(len(r), x + side * .0112), r], [side, 0, 0], None, "gasket", True)
        tube(full, [(x + side * .022, s * .035, z0 + .88), (x + side * .022, s * .035, z0 + 1.12)], .006, "gasket", 6)


def ceiling(sh, soup, d0, d1, z, mat, ye, drop):
    """通路の上の色付きの波板、その両脇の大きな白い照明、壁までの板。約 2 m ごとに横の梁"""
    c = (.3, z - 1.0)
    extrude(soup, d0, d1, [(0, z), (.42, z)], mat, c)
    for d in np.arange(d0 + .08, d1 - .04, .10):
        soup.quads(np.array([(X(d), 0, z - .001), (X(d), .42, z - .001)]), np.array([(X(d + .012), 0, z - .001), (X(d + .012), .42, z - .001)]), [0, 0, -1], None, "seam")
    extrude(soup, d0, d1, [(.42, z), (.44, z - .012)], "ceiling", c)
    extrude(soup, d0, d1, [(.44, z - .012), (.60, z - .030), (.74, z - .066)], "light", c)
    extrude(soup, d0, d1, [(.74, z - .066), (.76, z - .054)], "ceiling", c)
    extrude(soup, d0, d1, [(.76, z - .054), (.95, z - .054 - drop * .28), (ye - .10, z - .054 - drop * .8), (ye, z - .054 - drop)], "ceiling", c)
    n = max(1, int(round((d1 - d0) / 2.0)))
    for d in np.linspace(d0, d1, n + 1)[1:-1]:
        box(soup, (X(d), .37, z - .040), EYE, (.055, .40, .032), "ceiling", .008)


def rack(sh, soup, d0, d1, z, yw):
    """荷棚"""
    extrude(soup, d0, d1, [(1.205, z), (1.195, z - .012), (1.195, z - .030), (1.215, z - .042)], "rack", (0, z - .02))
    extrude(soup, d0, d1, [(1.215, z - .042), (1.34, z - .054), (yw, z - .062)], "rack", (1.2, z - .9))
    extrude(soup, d0, d1, [(1.205, z), (yw, z - .020)], "rack", (1.2, z + .4))


def saloon_up(sh, soup, d0, d1, green):
    c = (0.4, 3.3)
    dm = .5 * (d0 + d1)
    yw = half_width(sh, dm, 3.9)
    if green:
        extrude(soup, d0, d1, [(0, 4.345), (.36, 4.342), (.43, 4.330)], "ceiling", c)
        extrude(soup, d0, d1, [(.43, 4.330), (.44, 4.372), (.47, 4.375)], "ceiling", (0, 4.0))
        extrude(soup, d0, d1, [(.455, 4.366), (.555, 4.352)], "light", c)
        extrude(soup, d0, d1, [(.555, 4.310), (.70, 4.285), (.90, 4.215), (1.08, 4.115), (1.20, 4.030)], "ceiling", c)
        for d in np.arange(d0 + .8, d1 - .3, 1.16):                   # 天井の横の梁と小さな灯
            box(soup, (X(d), .20, 4.338), EYE, (.030, .24, .012), "ceiling", .004)
            disc(soup, (X(d + .58), .80, 4.248), (0, -.30, -1), .045, "light", 12, .004)
        extrude(soup, d0, d1, [(1.205, 4.028), (1.255, 3.985)], "light", c)
    else:
        ceiling(sh, soup, d0, d1, 4.335, "ceiling_up", 1.205, .250)
        extrude(soup, d0, d1, [(1.205, 4.028), (1.255, 3.985)], "gap", c)
    extrude(soup, d0, d1, [(1.255, 3.980), (1.262, 3.930), (yw, 3.900)], "liner", c)
    rack(sh, soup, d0, d1, 3.862, 1.52)
    for d in np.arange(d0 + .8, d1 - .3, .98):                        # 座席番号の札
        box(soup, (X(d), 1.193, 3.842), EYE, (.09, .003, .011), "sign")
    # 窓の下の台、床の縁
    y = half_width(sh, dm, 3.08)
    box(soup, (X(dm), y - .012, 3.078), EYE, (.5 * (d1 - d0), .022, .010), "partition", .004)
    y = half_width(sh, dm, 2.50)
    box(soup, (X(dm), y - .030, S.Z_FLOOR_UP + .055), EYE, (.5 * (d1 - d0), .034, .055), "seat_side", .008)


def saloon_low(sh, soup, full, d0, d1, aisle):
    z, dm = Z_CEIL_LOW, .5 * (d0 + d1)
    ceiling(sh, soup, d0, d1, z, "ceiling_low", half_width(sh, dm, 2.1) + .01, .186)
    y = half_width(sh, dm, 1.26)
    box(soup, (X(dm), y - .012, 1.258), EYE, (.5 * (d1 - d0), .022, .010), "partition_low", .004)
    y = half_width(sh, dm, .66)
    box(soup, (X(dm), y - .030, S.Z_FLOOR_LOW + .055), EYE, (.5 * (d1 - d0), .034, .055), "seat_side", .008)
    for y in aisle:                                                   # 通路の両側の床の線
        box(full, (X(dm), y, S.Z_FLOOR_LOW + .001), EYE, (.5 * (d1 - d0), .012, .0012), "coupling")


def end_wall(sh, soup, full, d, side, z0, z1, h, mat):
    """客室の端の仕切り: 木目の壁、引き戸、上の表示器、両脇のポスター"""
    wall(sh, soup, d, z0, z1, (.41, h), "partition")
    slide_doors(full, d, z0, h, side, mat)
    x, z, w = X(d) + side * .034, h + .075, .42 if z1 > 4 else .34
    box(full, (x, 0, z), EYE, (.012, w, .045), "desk_dark", .004)
    q = np.array([(x + side * .0128, y, z + k) for y, k in ((-w + .04, -.026), (w - .04, -.026), (w - .04, .026), (-w + .04, .026))])
    full.polygon(q, [side, 0, 0], None, "screen_led")
    zp = min(z0 + 1.13, h - .55)
    for y in (-.86, .86):
        box(full, (x - side * .004, y, zp), EYE, (.006, .19, .13), "handrail", .002)
        box(full, (x + side * .002, y, zp), EYE, (.003, .175, .115), "sign", .001)


def stairs(full, dv, ds):
    """出入り台 (dv) と客室 (ds) の間の階段。左が 2 階へ、右が 1 階へ。段の縁と手すりは黄色"""
    zu, zl, ze = S.Z_FLOOR_UP, S.Z_FLOOR_LOW, S.Z_FLOOR_ENT
    n, sg = 6, np.sign(dv - ds)                                       # sg: 出入り台の側の向き（d の増える向きが正）
    for i in range(n):
        q0, q1 = dv + (ds - dv) * i / n, dv + (ds - dv) * (i + 1) / n
        z = ze + (zu - ze) * (i + 1) / n
        box(full, (X(.5 * (q0 + q1)), .42, .5 * (z + ze)), EYE, (.5 * abs(q1 - q0), .40, .5 * (z - ze)), "floor", .004)
        box(full, (X(q0) + sg * .012, .42, z - .004), EYE, (.016, .40, .006), "yellow")
        z = ze - (ze - zl) * (i + 1) / n
        box(full, (X(.5 * (q0 + q1)), -.42, .5 * (z + zl) - .004), EYE, (.5 * abs(q1 - q0), .40, .5 * (z - zl) + .004), "floor", .004)
        box(full, (X(q1) - sg * -.012, -.42, z - .002), EYE, (.016, .40, .006), "yellow")
    for y in (.02, -.86, .86):
        tube(full, [(X(dv), y, ze + .85), (X(ds), y, (zu if y > 0 else zl) + .85)], .016, "yellow", 8)


def saloon(b, half, full):
    """客室と両側の階段・出入り台（左右対称の部分は half に左半分だけ）"""
    sh = b.sh
    zu, zl, ze = S.Z_FLOOR_UP, S.Z_FLOOR_LOW, S.Z_FLOOR_ENT
    (a, e), (v0, v1) = zones()
    w0 = D_CAB if S.HEAD else S.BOGIE_D[0] - B_VEST2
    w1 = S.BOGIE_D[1] + B_VEST2
    slab(sh, half, w0, v0, ze, 1, "floor")
    slab(sh, half, v1, w1, ze, 1, "floor")
    slab(sh, half, a, e, zu, 1, "floor")
    slab(sh, half, v0, v1, zl, 1, "floor")
    slab(sh, half, 9.101 if S.HEAD else w0, v0, Z_CEIL_ENT, -1, "ceiling")
    slab(sh, half, v1, w1, Z_CEIL_ENT, -1, "ceiling")
    for d in (v0, v1):
        wall(sh, half, d, zl, 5, (.42, 3.30), "vestibule")
    for d in (w1,) if S.HEAD else (w0, w1):
        wall(sh, half, d, ze, 5, (.42, 3.25), "vestibule")
    for d, s in ((a, -1), (e, 1)):
        end_wall(sh, half, full, d, s, zu, 5, 4.03, "partition" if S.GREEN else "door_blue")
        end_wall(sh, half, full, d, s, zl, Z_CEIL_LOW, 2.16, "door_yellow")
    for d in (.5 * (w0 + v0) if not S.HEAD else 9.543, .5 * (v1 + w1)):
        box(half, (X(d), 0, Z_CEIL_ENT - .004), EYE, (.32, .07, .006), "light")
    stairs(full, v0, a)
    stairs(full, v1, e)
    saloon_up(sh, half, a + .025, e - .025, S.GREEN)
    saloon_low(sh, half, full, a + .025, e - .025, aisle_low(sh))


def floors():
    """内張りを切る床の高さ [(d の終わり, 高さ)]"""
    _s, (v0, v1) = zones()
    r = [(v0, S.Z_FLOOR_ENT), (v1, S.Z_FLOOR_LOW), (99.0, S.Z_FLOOR_ENT)]
    return [(D_CAB, Z_CAB)] + r if S.HEAD else r


def mirror_add(out, half, full):
    return out.merge(half).merge(half.mirrored()).merge(full)


def middle(b):
    """中間車の客室と出入り台（d = 4.05〜20.95）"""
    half, full = Soup(), Soup()
    lining(b, half, S.BOGIE_D[0] - B_VEST2, S.BOGIE_D[1] + B_VEST2, floors())
    saloon(b, half, full)
    return mirror_add(Soup(), half, full)


def head(bL):
    """先頭車の運転室から後ろの出入り台まで"""
    sh = bL.sh
    half, full = Soup(), Soup()
    lining(bL, half, 3.758, S.BOGIE_D[1] + B_VEST2, floors())
    saloon(bL, half, full)
    slab(sh, half, 4.092, D_CAB, Z_CAB, 1, "floor_cab", off=WALL_CAB)
    wall(sh, half, D_CAB, S.Z_FLOOR_ENT, 5, None, "liner_cab", WALL_CAB)
    wall(sh, half, D_CREW, S.Z_FLOOR_ENT, 5, None, "vestibule")
    cab(sh, full)
    return mirror_add(Soup(), half, full)


# ---- 車端の部屋 -------------------------------------------------------------------
def end_room(bs, kind):
    """東京方の車端の部屋。kind: "flat3" 平屋客室、"window" 窓のある小部屋と通路、"eq" 窓のない通路。
    bs = 左右の body.Builder。原点は車体の端の中心・レール上面"""
    sh = bs[0].sh
    r, ze = S.BOGIE_D[1], S.Z_FLOOR_ENT
    d0, d1 = r + B_VEST2, r + S.B_END - .06
    half, full, out = Soup(), Soup(), Soup()
    slab(sh, half, d0, d1, ze, 1, "floor")
    if kind != "eq":
        for b in bs:
            s = Soup()
            lining(b, s, d0, d1, [(99.0, ze)], 3.72)
            out.merge(s if b.side == "L" else s.mirrored())
    if kind == "flat3":
        a, e = r + B_ROOM[0], r + B_ROOM[1]
        yw = half_width(sh, d1, 3.33)
        ceiling(sh, half, a, e, 3.55, "ceiling_low", yw, .16)
        rack(sh, half, a, e, 3.02, half_width(sh, d1, 2.97) - .005)
        end_wall(sh, half, full, a, -1, ze, 3.55, 3.20, "door_yellow")
        end_wall(sh, half, full, e, 1, ze, 3.55, 3.20, "door_yellow")
        slab(sh, half, d0, a, Z_CEIL_ENT, -1, "ceiling")
        return mirror_add(out, half, full).moved([-X(S.D_END), 0, 0])
    slab(sh, half, d0, d1, Z_CEIL_ENT, -1, "ceiling")
    g = .46
    q = np.array([(X(d0), g, ze), (X(d1), g, ze), (X(d1), g, Z_CEIL_ENT), (X(d0), g, Z_CEIL_ENT)])
    half.polygon(q, [0, -1, 0], None, "vestibule")
    if kind == "window":
        half.polygon(q + [0, .03, 0], [0, 1, 0], None, "vestibule")
    for u in (.62, 1.98):                                             # 機器室・便所などの扉
        box(half, (X(r + u), g - .008, ze + .98), EYE, (.33, .012, .96), "door_blue", .004)
        box(half, (X(r + u) + .25, g - .026, ze + .95), EYE, (.012, .010, .09), "handrail", .003)
    for u in (.5, 2.2):
        box(half, (X(r + u), 0, Z_CEIL_ENT - .004), EYE, (.32, .07, .006), "light")
    wall(sh, half, d1, ze, Z_CEIL_ENT, None, "vestibule")
    box(full, (X(d1) + .030, 0, ze + .98), EYE, (.008, .36, .97), "handrail", .003)
    box(full, (X(d1) + .040, 0, ze + 1.35), EYE, (.003, .10, .40), "gap", .002)
    return mirror_add(out, half, full).moved([-X(S.D_END), 0, 0])


# ---- 座席の並び --------------------------------------------------------------------
def seat_yw(sh, z):
    """床の高さ z で、座席の壁側の端の y"""
    d = 14 if S.HEAD else 12
    if z == S.Z_FLOOR_UP and S.NO < 4:                                # 3+3 列は壁ぎわまで使う（写真では背もたれの間が約 0.60 m）
        return half_width(sh, d, z + 1.02) - .004
    return min(half_width(sh, d, z + h) for h in (.15, .62, 1.1)) - .040


def aisle_low(sh):
    """1 階の通路の両側の y（左が 3 人掛け）"""
    yw = seat_yw(sh, S.Z_FLOOR_LOW)
    return yw - seats.width(3) - .02, -yw + seats.width(2) + .02


def ends3(d, z):
    """3+3 列の部屋の並び。d は新潟方の列から"""
    n = len(d)
    return [("up3" + {1: "F", n - 2: "R"}.get(i, ""), 2 if i in (0, n - 1) else 3, 3, q, z) for i, q in enumerate(d)]


def seat_rows():
    """選ばれている車両の座席の列 [(種類, 左の席数, 右の席数, d, 床の高さ)]。左右は新潟を向いたときの向き。

    [公] 定員、[写真] 3+3・2+3・2+2 の並び。2 階は右 (a) が 3 人掛け、1 階と平屋は左 (b) が 3 人掛け。
    3+3 列の部屋は、両端の列だけ左 (b) の通路側の席がなく 2+3 になる（仕切り扉が 2+3 列用の位置にあるため）[写真]。
    その隣の列は、左のひじ掛けにカップホルダーが付く（F = 前、R = 後ろ。新潟を向いた座席から見て）
    列の位置は、写真で背もたれが窓の桟のすぐ後ろに見えることから決めた"""
    zu, zl, ze = S.Z_FLOOR_UP, S.Z_FLOOR_LOW, S.Z_FLOOR_ENT
    no, r = S.NO, S.BOGIE_D[1]
    if no == 1:                                                       # d は自分の先端（東京方）から
        d = [12.290 + .984 * i for i in range(7)]
        return ends3(d[::-1], zu)[::-1] + [("low", 3, 2, q, zl) for q in d]
    if no == 8:
        return [("green", 2, 2 if i < 4 else 0, 12.300 + 1.170 * i, zu) for i in range(5)] + [("low", 3, 2, 12.180 + .980 * i, zl) for i in range(5)]
    d = [7.530 + .984 * i for i in range(11)]
    low = [("low", 3, 2, q, zl) for q in d]
    if no == 7:
        return [("green", 2, 2, 7.740 + 1.164 * i, zu) for i in range(9)] + low
    up = ends3(d, zu) if no < 4 else [("up", 2, 3, q, zu) for q in d]
    flat = {2: [("low", 3, 2, r + .660, ze), ("low", 3, 2, r + 1.640, ze), ("low", 2, 2, r + 2.620, ze)],
            4: [("low", 3, 2, S.BOGIE_D[0] - 2.740, ze), ("low", 3, 2, S.BOGIE_D[0] - 1.780, ze), ("low", 2, 2, S.BOGIE_D[0] - .800, ze)],
            6: [("low", 2, 2, r + b, ze) for b in (.660, 1.640, 2.620)]}.get(no, [])
    return up + low + flat


# ---- 運転台 ----------------------------------------------------------------------
def cushion(soup, c, ax, size, mat, r=.06, e=.03):
    """運転席のクッション（丸い縁の箱）"""
    c, ax = np.asarray(c, float), unit(ax)
    t, w, h = size
    o = rrect(-w / 2, w / 2, -h / 2, h / 2, r, 5)
    m = unit(np.roll(o, -1, 0) - np.roll(o, 1, 0))
    m = np.stack([m[:, 1], -m[:, 0]], 1)
    m *= np.sign(np.sum(m * o, 1).mean())
    e = min(e, t / 2)

    def ring(a):
        p = o * (1 - e * (1 - math.cos(a)) / np.array([w / 2, h / 2]))
        k = (t / 2 - e) * np.sign(a) + e * math.sin(a)
        n = np.stack([np.full(len(o), math.sin(a)), m[:, 0] * math.cos(a), m[:, 1] * math.cos(a)], 1)
        return c + k * ax[0] + p[:, :1] * ax[1] + p[:, 1:] * ax[2], unit(n @ ax)
    R = [ring(a) for a in np.radians([-90, -60, -30, 0, 30, 60, 90])]
    for (A, na), (B, _nb) in zip(R[:-1], R[1:]):
        soup.quads(A, B, na, None, mat, True)
    for (P, _), s in ((R[0], -1), (R[-1], 1)):
        soup.polygon(P, ax[0] * s, None, mat)


def cab(sh, s):
    """計器盤、画面、ハンドル、運転席、後ろの壁の機器箱"""
    yd = .36                                                          # 運転席は左
    # 窓の下から計器盤へ続く覆い（外板の内側に沿う）
    d = np.concatenate([np.linspace(3.839, 4.467, 9), [4.517, 4.547]])
    k = np.linspace(-1, 1, 25)
    P = np.empty((len(d), len(k), 3))
    for i, e in enumerate(d):
        o = outline(sh, e, .05)
        z = 2.665 if i < len(d) - 2 else (2.655, 2.61)[i - len(d) + 2]
        w = half_width(sh, e, 2.42, .05)
        y = k * w
        P[i] = np.stack([np.full(len(k), X(e)), y, np.minimum(np.interp(np.abs(y), o[:np.argmax(o[:, 0]) + 1, 0], o[:np.argmax(o[:, 0]) + 1, 1]), z)], 1)
    N = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)))
    N *= np.sign(N[..., 2:].mean())
    i, j = [a.ravel() for a in np.mgrid[0:len(d) - 1, 0:len(k) - 1]]
    for t in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
        s.add(np.stack([P[i + u, j + v] for u, v in t], 1), np.stack([N[i + u, j + v] for u, v in t], 1), None, "desk_dark")
    # 計器盤の斜めの面と机
    edge = [np.array([(X(e), g * (half_width(sh, e, z, .06) - .01), z) for g in (-1, 1)])
            for e, z in ((4.547, 2.615), (4.669, 2.40), (5.074, 2.375), (5.074, 2.325), (4.952, 2.30), (4.851, Z_CAB))]
    A, B, C, D, E, F = edge
    for a, b, n, m in ((A, B, (-.87, 0, .48), "desk"), (B, C, (0, 0, 1), "desk"), (C, D, (-1, 0, 0), "desk_dark"), (D, E, (0, 0, -1), "desk_dark"), (E, F, (-1, 0, .1), "desk")):
        s.quads(a, b, n, None, m)
    pn = unit([-.87, 0, .485])
    pa = np.array([pn, [0, 1.0, 0], unit(np.cross(pn, [0, 1.0, 0]))])
    pt = lambda y, u: (A[0] * (1 - u) + B[0] * u) * [1, 0, 1] + [0, y, 0]
    for y, hw in ((yd, .145), (yd - .32, .145), (yd - .64, .145), (yd + .29, .10)):
        box(s, pt(y, .48) + pn * .008, pa, (.010, hw, .095), "desk_dark", .004)
        c = pt(y, .48) + pn * .0188
        q = np.array([c + pa[1] * a * (hw - .018) + pa[2] * b * .078 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        s.polygon(q, pn, None, "screen")
    for i in range(9):
        disc(s, pt(yd - .84 - .04 * (i % 5), .35 + .25 * (i // 5)), pn, .010, ("lever", "led_red", "seat_arm")[i % 3], 10, .008)
    # マスコン（左）とブレーキ（右）、時計、電話
    for y, dd in ((yd + .25, 4.851), (yd - .27, 4.851)):
        lathe(s, (X(dd), y, 2.385), UP, [(.032, 0), (.030, .02), (.013, .03), (.013, .10)], "lever", 16)
        box(s, (X(dd + .01), y, 2.495), EYE, (.016, .062, .014), "desk_dark", .006)
    disc(s, (X(4.811), yd + .02, 2.390), UP, .030, "lever", 20, .008)
    box(s, (X(4.831), yd + .52, 2.415), EYE, (.030, .10, .022), "seat_arm", .008)
    # 運転席と助士席
    for y, dd in ((yd, 5.681), (-.55, 6.015)):
        x = X(dd)
        k = math.radians(10)
        ax = np.array([(math.cos(k), 0, math.sin(k)), (0, 1.0, 0), (-math.sin(k), 0, math.cos(k))])
        cushion(s, (x, y, 2.215), np.array([UP, [0, 1, 0], [1, 0, 0]]), (.12, .46, .46), "cab_seat", .07, .045)
        cushion(s, (x - .275, y, 2.56), ax, (.10, .45, .60), "cab_seat", .09, .045)
        cushion(s, (x - .345, y, 2.945), ax, (.08, .27, .16), "cab_seat", .05, .035)
        lathe(s, (x, y, Z_CAB), UP, [(.19, 0), (.19, .02), (.06, .035), (.055, .36)], "desk_dark", 24)
        for g in (-1, 1):
            box(s, (x - .04, y + g * .265, 2.42), EYE, (.15, .024, .018), "seat_arm", .008)
    # 後ろの壁: 扉と機器箱
    box(s, (X(D_CAB) + .035, -.08, 2.62), EYE, (.012, .30, .80), "desk", .006)
    box(s, (X(D_CAB) + .050, -.08, 2.98), EYE, (.003, .15, .19), "gap", .001)
    for y in (-.88, .80):
        box(s, (X(D_CAB) + .20, y, 2.36), EYE, (.17, .42, .54), "desk", .012)
