"""室内: 2 階（グリーン席 2+2）、1 階（普通席 3+2）、出入り台、運転台。

座席の柄・色・天井の形は公開写真を見て作った。席数は 2 階 18 席・1 階 25 席に合わせてある。
寸法は写真計測ではなく、窓と扉の位置から割り付けた推定（models/e4/REFERENCES.md）。
"""
import math

import numpy as np

import spec as S
from details import box, disc, grid, lathe, tube
from lib import bl, parts
from mesh import Patch, Soup, inside, offset_loop, rrect, unit
from surf import SMEAN

UP = np.array([0, 0, 1.0])
EYE = np.eye(3)
X = lambda d: S.X_TIP - d

WALL, WALL_CAB = .095, .055                     # 外板から内張りまで
D_CAB, D_CREW, D_STAIR = 7.05, 8.72, 10.15      # 運転室の後ろの壁、乗務員室の後ろの壁、前の出入り台の後ろの壁
D_SAL = (11.32, 17.82)                          # 客室
D_REAR = 19.58                                  # 後ろの出入り台の前の壁。台車の空間（19.66 から）より前に置く
Z_CAB = 1.80
Z_CEIL_LOW, Z_CEIL_UP, Z_CEIL_ENT = 2.31, 4.34, 3.58
ROWS_UP = [12.42 + 1.16 * i for i in range(5)]
ROWS_LOW = [12.36 + .98 * i for i in range(5)]


# ---- 内張り ---------------------------------------------------------------------
def floor_z(d):
    d = np.asarray(d, float)
    return np.where(d < D_CAB, Z_CAB, np.where((d > D_STAIR) & (d < D_REAR), S.Z_FLOOR_LOW, S.Z_FLOOR_ENT)) - .03


def lining(b, soup):
    """窓と扉の開口がある内張り。面は室内を向く"""
    sh = b.sh
    ds = np.concatenate([np.arange(3.72, 11.0, .13), np.arange(11.0, S.D_END - .05, .9), [S.D_END - .06]])
    us, vs = sh.uv(np.stack([ds, ds * 0], 1))[:, 0], np.linspace(0, SMEAN * .86, 46)
    patch, holes = Patch(us, vs, .02), []

    def cut(loop, closed=True):
        uv = sh.uv(loop)
        patch.line(uv, closed)
        holes.append(uv)
    wins = [(x0, x1, *z, S.WIN_R, .026) for row, z in ((S.WINDOWS_UP, S.WIN_UP_Z), (S.WINDOWS_LOW, S.WIN_LOW_Z)) for x0, x1 in row]
    wins += [(*w, .022) for w in (S.CREW_WIN, S.DOOR_F_WIN, S.DOOR_R_WIN)]
    for i, (x0, x1, z0, z1, r, f) in enumerate(wins):
        c = sh.shift(b.rr(x0, x1, z0, z1, r, 8, .12), f)
        cut(c)
        sh.wall(soup, c, c, -.03 if i < 6 else -.07, -WALL - .002, "reveal")
    scr = b.loops["screen"]
    cut(sh.pt(b.clip(sh.uv(scr))), False)
    for d in (D_CAB, D_STAIR, D_REAR):                                # 床の高さが変わる所
        patch.line(sh.uv(np.array([(d, 0.0), (d, .86)])))
    for d0, d1 in ((D_CAB, D_STAIR), (D_REAR, S.D_END - .06)):        # 出入り台の床のすぐ下で切る
        patch.line(sh.uv(sh.side([(d, S.Z_FLOOR_ENT - .085) for d in np.linspace(d0 + .02, d1 - .02, 14)])))
    uv, tri = patch.triangulate()
    c = uv[tri].mean(1)
    keep = np.ones(len(c), bool)
    for p in holes:
        keep &= ~inside(p, c)
    pc = sh.pt(c)
    keep &= sh.pos(pc)[:, 2] > floor_z(pc[:, 0]) - .06
    tri, pc = tri[keep], pc[keep]
    pt = sh.pt(uv)
    off = np.where(pt[:, 0] < D_CAB + .01, WALL_CAB, WALL)
    P, N = sh.pos(pt) - sh.nor(pt) * off[:, None], -sh.nor(pt)
    soup.add(P[tri], N[tri], None, np.where(pc[:, 0] < D_CAB, "liner_cab", "liner"))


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
    g = np.linspace(d0, d1, 2 if d0 > 11 else 8)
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
def slide_doors(full, d, z0, z1, side):
    """木目の両引き戸（長円の窓つき）"""
    x = X(d) + side * .030
    for s in (-1, 1):
        y = s * .205
        box(full, (x, y, .5 * (z0 + z1)), EYE, (.010, .200, .5 * (z1 - z0) - .004), "partition", .003)
        o = rrect(y - s * .055 - .055, y - s * .055 + .055, z0 + .78, z0 + 1.62, .054, 8)
        full.polygon(np.c_[np.full(len(o), x + side * .0108), o], [side, 0, 0], None, "gap")
        r = offset_loop(o, -.010)
        full.quads(np.c_[np.full(len(o), x + side * .0112), o], np.c_[np.full(len(r), x + side * .0112), r], [side, 0, 0], None, "gasket", True)
        tube(full, [(x + side * .022, s * .035, z0 + .92), (x + side * .022, s * .035, z0 + 1.16)], .006, "handrail", 6)


def saloon_up(sh, soup, full):
    d0, d1 = D_SAL[0] + .025, D_SAL[1] - .025
    c = (0.4, 3.3)
    yw = half_width(sh, 14, 3.9)
    extrude(soup, d0, d1, [(0, 4.345), (.36, 4.342), (.43, 4.330)], "ceiling", c)
    extrude(soup, d0, d1, [(.43, 4.330), (.44, 4.372), (.47, 4.375)], "ceiling", (0, 4.0))
    extrude(soup, d0, d1, [(.455, 4.366), (.555, 4.352)], "light", c)
    extrude(soup, d0, d1, [(.555, 4.310), (.70, 4.285), (.90, 4.215), (1.08, 4.115), (1.20, 4.030)], "ceiling", c)
    extrude(soup, d0, d1, [(1.205, 4.028), (1.255, 3.985)], "light", c)
    extrude(soup, d0, d1, [(1.255, 3.980), (1.262, 3.930), (yw, 3.900)], "liner", c)
    # 荷棚
    extrude(soup, d0, d1, [(1.205, 3.862), (1.195, 3.850), (1.195, 3.832), (1.215, 3.820)], "rack", (0, 3.84))
    extrude(soup, d0, d1, [(1.215, 3.820), (1.34, 3.808), (1.52, 3.800)], "rack", (1.2, 3.0))
    extrude(soup, d0, d1, [(1.205, 3.862), (1.52, 3.842)], "rack", (1.2, 4.2))
    for d in np.arange(d0 + .8, d1 - .3, 1.16):                       # 天井の横の梁と小さな灯
        box(soup, (X(d), .20, 4.338), EYE, (.030, .24, .012), "ceiling", .004)
        disc(soup, (X(d + .58), .80, 4.248), (0, -.30, -1), .045, "light", 14, .004)
        box(soup, (X(d), 1.193, 3.842), EYE, (.09, .003, .011), "sign")
    # 窓の下の台、床の縁
    y = half_width(sh, 14, 3.08)
    box(soup, (X(.5 * (d0 + d1)), y - .012, 3.078), EYE, (.5 * (d1 - d0), .022, .010), "partition", .004)
    y = half_width(sh, 14, 2.50)
    box(soup, (X(.5 * (d0 + d1)), y - .030, S.Z_FLOOR_UP + .055), EYE, (.5 * (d1 - d0), .034, .055), "seat_side", .008)


def saloon_low(sh, soup, full):
    d0, d1 = D_SAL[0] + .025, D_SAL[1] - .025
    c, z = (.4, 1.4), Z_CEIL_LOW
    yw = half_width(sh, 14, 2.1)
    extrude(soup, d0, d1, [(0, z), (.40, z)], "ceiling_low", c)
    extrude(soup, d0, d1, [(.40, z - .010), (.62, z - .022)], "light", c)
    extrude(soup, d0, d1, [(.62, z - .012), (1.10, z - .035), (1.36, z - .090), (yw + .01, z - .240)], "ceiling", c)
    for d in np.arange(d0 + .6, d1 - .2, .98):
        box(soup, (X(d), .31, z - .012), EYE, (.028, .33, .010), "ceiling", .003)
    y = half_width(sh, 14, 1.26)
    box(soup, (X(.5 * (d0 + d1)), y - .012, 1.258), EYE, (.5 * (d1 - d0), .022, .010), "partition_low", .004)
    y = half_width(sh, 14, .66)
    box(soup, (X(.5 * (d0 + d1)), y - .030, S.Z_FLOOR_LOW + .055), EYE, (.5 * (d1 - d0), .034, .055), "seat_side", .008)
    for y in (-.02, -.47):                                            # 通路の両側の床の線（3 列席が左なので右へ寄る）
        box(full, (X(.5 * (d0 + d1)), y, S.Z_FLOOR_LOW + .001), EYE, (.5 * (d1 - d0), .012, .0012), "coupling")


def rooms(sh, soup, full):
    zu, zl, ze = S.Z_FLOOR_UP, S.Z_FLOOR_LOW, S.Z_FLOOR_ENT
    a, b = D_SAL
    # 床と天井
    slab(sh, soup, D_CAB, D_STAIR, ze, 1, "floor")
    slab(sh, soup, D_REAR, S.D_END - .06, ze, 1, "floor")
    slab(sh, soup, 4.05, D_CAB, Z_CAB, 1, "floor_cab", off=WALL_CAB)
    slab(sh, soup, a, b, zu, 1, "floor")
    slab(sh, soup, D_STAIR, D_REAR, zl, 1, "floor")
    slab(sh, soup, 9.0, D_STAIR, Z_CEIL_ENT, -1, "ceiling")
    slab(sh, soup, D_REAR, S.D_END - .06, Z_CEIL_ENT, -1, "ceiling")
    # 仕切り壁
    wall(sh, soup, D_CAB, ze, 5, None, "liner_cab", WALL_CAB)
    wall(sh, soup, D_CREW, ze, 5, None, "partition_low")
    wall(sh, soup, D_STAIR, zl, 5, (.42, 3.30), "partition_low")
    wall(sh, soup, D_REAR, zl, 5, (.42, 3.30), "partition_low")
    wall(sh, soup, 22.05, ze, 5, (.42, 3.25), "partition_low")
    for d, s in ((a, -1), (b, 1)):
        wall(sh, soup, d, zu, 5, (.41, 4.03), "partition")
        wall(sh, soup, d, zl, Z_CEIL_LOW, (.41, 2.16), "partition_low")
        slide_doors(full, d, zu, 4.03, s)
        slide_doors(full, d, zl, 2.16, s)
        # 仕切りの上の表示器とポスター
        for z, w in ((4.105, .42), (2.215, .34)):
            box(full, (X(d) + s * .034, 0, z), EYE, (.012, w, .045), "desk_dark", .004)
            q = np.array([(X(d) + s * .0468, y, z + h) for y, h in ((-w + .04, -.026), (w - .04, -.026), (w - .04, .026), (-w + .04, .026))])
            full.polygon(q, [s, 0, 0], None, "screen_led")
        for y in (-.86, .86):
            box(full, (X(d) + s * .030, y, 3.55), EYE, (.006, .19, .13), "handrail", .002)
            box(full, (X(d) + s * .036, y, 3.55), EYE, (.003, .175, .115), "sign", .001)
    # 出入り台の灯、階段、後ろの通路の壁
    for d in (9.43, 20.75, 22.9, 24.2):
        box(soup, (X(d), 0, Z_CEIL_ENT - .004), EYE, (.32, .07, .006), "light")
    for d0, d1 in ((D_STAIR, a), (D_REAR, b)):
        n = 6
        for i in range(n):
            q0, q1 = d0 + (d1 - d0) * i / n, d0 + (d1 - d0) * (i + 1) / n
            z = ze + (zu - ze) * (i + 1) / n
            box(full, (X(.5 * (q0 + q1)), .42, .5 * (z + ze)), EYE, (.5 * abs(q1 - q0), .40, .5 * (z - ze)), "floor", .004)
            z = ze - (ze - zl) * (i + 1) / n
            box(full, (X(.5 * (q0 + q1)), -.42, .5 * (z + zl) - .004), EYE, (.5 * abs(q1 - q0), .40, .5 * (z - zl) + .004), "floor", .004)
        for y in (.02, -.86, .86):
            tube(full, [(X(d0), y, ze + .85), (X(d1), y, (zu if y > 0 else zl) + .85)], .014, "handrail", 8)
    q = np.array([(X(22.05), .46, ze), (X(25.14), .46, ze), (X(25.14), .46, Z_CEIL_ENT), (X(22.05), .46, Z_CEIL_ENT)])
    soup.polygon(q, [0, -1, 0], None, "partition_low")


# ---- 座席 -----------------------------------------------------------------------
def pad(soup, c, ax, size, mat, r=.06, e=.03, uv=None, taper=0.0):
    """丸い縁のクッション。ax = (厚み, 幅, 高さ) の軸、size = (厚み, 幅, 高さ)、taper = 上端の幅の減り"""
    c, ax = np.asarray(c, float), unit(ax)
    t, w, h = size
    o = rrect(-w / 2, w / 2, -h / 2, h / 2, r, 5)
    m = unit(np.roll(o, -1, 0) - np.roll(o, 1, 0))
    m = np.stack([m[:, 1], -m[:, 0]], 1)
    m *= np.sign(np.sum(m * o, 1).mean())
    th = np.radians([-90, -60, -30, 0, 30, 60, 90])
    e = min(e, t / 2)

    def ring(a):
        p = o * (1 - e * (1 - math.cos(a)) / np.array([w / 2, h / 2]))
        p = p * np.stack([1 - taper * np.clip(p[:, 1] / h + .1, 0, 1) ** 2, 1 + 0 * p[:, 1]], 1)
        k = (t / 2 - e) * np.sign(a) + e * math.sin(a)
        n = np.stack([np.full(len(o), math.sin(a)), m[:, 0] * math.cos(a), m[:, 1] * math.cos(a)], 1)
        T = None if uv is None else np.stack([p[:, 0] + .13, p[:, 1] + .3 * k], 1) / uv
        return c + k * ax[0] + p[:, :1] * ax[1] + p[:, 1:] * ax[2], unit(n @ ax), T
    R = [ring(a) for a in th]
    i, j = np.arange(len(o)), (np.arange(len(o)) + 1) % len(o)
    for (A, na, ta), (B, nb, tb) in zip(R[:-1], R[1:]):
        for q in ((A, A, B, na, na, nb, ta, ta, tb, i, j, j), (A, B, B, na, nb, nb, ta, tb, tb, i, j, i)):
            T = None if uv is None else np.stack([q[6][q[9]], q[7][q[10]], q[8][q[11]]], 1)
            soup.add(np.stack([q[0][q[9]], q[1][q[10]], q[2][q[11]]], 1), np.stack([q[3][q[9]], q[4][q[10]], q[5][q[11]]], 1), T, mat)
    for (P, _, T), s in ((R[0], -1), (R[-1], 1)):
        soup.polygon(P, ax[0] * s, T, mat)


def seat(n, green):
    """n 席並び。原点 = 床の上・壁側の端、+X を向き、-Y へ並ぶ"""
    s = Soup()
    W, ARM = (.470, .066) if green else (.436, .040)
    cloth = "seat_green" if green else "seat_ord"
    side, arm = ("seat_side", "seat_side") if green else ("seat_side_low", "seat_arm")
    h, lean = (.80, 13) if green else (.76, 11)
    k = math.radians(lean)
    fw, up = np.array([math.cos(k), 0, math.sin(k)]), np.array([-math.sin(k), 0, math.cos(k)])
    ax = np.array([fw, [0, 1.0, 0], up])
    piv = np.array([-.17, 0, .40])
    at = lambda f, y, u: piv + fw * f + up * u + [0, y, 0]
    a2 = math.radians(5)
    cu = np.array([[-math.sin(a2), 0, math.cos(a2)], [0, 1.0, 0], [math.cos(a2), 0, math.sin(a2)]])
    for i in range(n):
        y = -(ARM + W / 2 + i * (W + ARM))
        pad(s, (.075, y, .385), cu, (.150, W - .006, .50), cloth, .05, .045, .30)
        pad(s, at(0, y, h / 2), ax, (.120, W - .004, h), cloth, .085, .045, .30, .10)
        pad(s, at(.052, y, .17), ax, (.050, W - .09, .26), cloth, .06, .024, .30)            # 腰の当たり
        if green:                                                     # 頭の両脇の張り出し
            for g in (-1, 1):
                pad(s, at(.055, y + g * (W / 2 - .045), h - .20), ax, (.085, .075, .30), cloth, .035, .035, .30)
        # 白・黄の枕カバー（背もたれの上から前後に垂れる）
        cw, cm = (.285, "cover_yellow") if green else (.290, "cover_white")
        pad(s, at(0, y, h - .135), ax, (.130, cw, .285), cm, .012, .050)
        # 背面のテーブルと網袋
        pad(s, at(-.066, y, .33), ax, (.018, W - .08, .24), side, .02, .006)
        pad(s, at(-.068, y, .11), ax, (.022, W - .12, .13), "seat_arm", .02, .008)
    for i in range(n + 1):
        y = -(ARM / 2 + i * (W + ARM))
        end = i in (0, n)
        pad(s, (.055, y, .610), np.array([UP, [0, 1, 0], [1, 0, 0]]), (.040, ARM + (.012 if end else 0), .43), arm, .022, .018)
        if green or end:
            pad(s, (.02, y, .420), np.array([[0, 1.0, 0], [1, 0, 0], UP]), (ARM - .012, .40, .34), side, .06, .014)
        else:
            box(s, (-.10, y, .49), EYE, (.030, .013, .11), "seat_arm", .004)
    L = ARM + n * (W + ARM)
    box(s, (.03, -L / 2, .275), EYE, (.17, L / 2 - .05, .030), "seat_side", .008)
    box(s, (.03, -L / 2, .13), EYE, (.12, .13, .13), "seat_side", .012)
    box(s, (.03, -L / 2, .018), EYE, (.24, .15, .014), "seat_side", .006)
    if not green:                                                     # 通路側の取っ手
        pad(s, at(-.015, -L + ARM + .05, h - .035), ax, (.06, .11, .05), "seat_side", .02, .02)
    return s, L


def seats(sh, coll, M):
    out = []
    for name, n, green, rows, z in (("SeatGreen2", 2, True, ROWS_UP, S.Z_FLOOR_UP), ("SeatOrd3", 3, False, ROWS_LOW, S.Z_FLOOR_LOW),
                                    ("SeatOrd2", 2, False, ROWS_LOW, S.Z_FLOOR_LOW)):
        yw = min(half_width(sh, 14, z + h) for h in (.15, .62, 1.1)) - .045
        for sd in ((1, -1) if green else ((1,) if n == 3 else (-1,))):
            s, _ = seat(n, green)
            if sd < 0:
                s = s.mirrored()
            src = None
            for i, d in enumerate(rows[:-1] if green and sd < 0 else rows):       # 2 階は 18 席（最後の列は片側だけ）
                m, nm = parts.at((X(d), sd * yw, z)), f"{name}_{'L' if sd > 0 else 'R'}{i + 1}"
                if src is None:
                    src = s.to_object(nm, coll, M)
                    src.matrix_world = m
                    out.append(src)
                else:
                    out.append(parts.instance(src, nm, m, coll))
    return out


# ---- 運転台 ----------------------------------------------------------------------
def cab(sh, s):
    """計器盤、画面、ハンドル、運転席、後ろの壁の機器箱"""
    yd = .36                                                          # 運転席は左
    # 窓の下から計器盤へ続く覆い（外板の内側に沿う）
    d = np.concatenate([np.linspace(3.80, 4.42, 9), [4.47, 4.50]])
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
            for e, z in ((4.50, 2.615), (4.62, 2.40), (5.02, 2.375), (5.02, 2.325), (4.90, 2.30), (4.80, Z_CAB))]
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
        disc(s, pt(yd - .84 - .04 * (i % 5), .35 + .25 * (i // 5)), pn, .010, ("lever", "tail", "seat_arm")[i % 3], 10, .008)
    # マスコン（左）とブレーキ（右）、時計、電話
    for y, dd in ((yd + .25, 4.80), (yd - .27, 4.80)):
        lathe(s, (X(dd), y, 2.385), UP, [(.032, 0), (.030, .02), (.013, .03), (.013, .10)], "lever", 16)
        box(s, (X(dd + .01), y, 2.495), EYE, (.016, .062, .014), "desk_dark", .006)
    disc(s, (X(4.76), yd + .02, 2.390), UP, .030, "lever", 20, .008)
    box(s, (X(4.78), yd + .52, 2.415), EYE, (.030, .10, .022), "seat_arm", .008)
    # 運転席と助士席
    for y, dd in ((yd, 5.62), (-.55, 5.95)):
        x = X(dd)
        k = math.radians(10)
        ax = np.array([(math.cos(k), 0, math.sin(k)), (0, 1.0, 0), (-math.sin(k), 0, math.cos(k))])
        pad(s, (x, y, 2.215), np.array([UP, [0, 1, 0], [1, 0, 0]]), (.12, .46, .46), "cab_seat", .07, .045)
        pad(s, (x - .275, y, 2.56), ax, (.10, .45, .60), "cab_seat", .09, .045)
        pad(s, (x - .345, y, 2.945), ax, (.08, .27, .16), "cab_seat", .05, .035)
        lathe(s, (x, y, Z_CAB), UP, [(.19, 0), (.19, .02), (.06, .035), (.055, .36)], "desk_dark", 24)
        for g in (-1, 1):
            box(s, (x - .04, y + g * .265, 2.42), EYE, (.15, .024, .018), "seat_arm", .008)
    # 後ろの壁: 扉と機器箱
    box(s, (X(D_CAB) + .035, -.08, 2.62), EYE, (.012, .30, .80), "desk", .006)
    box(s, (X(D_CAB) + .050, -.08, 2.98), EYE, (.003, .15, .19), "gap", .001)
    for y in (-.88, .80):
        box(s, (X(D_CAB) + .20, y, 2.36), EYE, (.17, .42, .54), "desk", .012)


def build(b, coll, M):
    sh = b.sh
    half, full = Soup(), Soup()
    lining(b, half)
    rooms(sh, half, full)
    saloon_up(sh, half, full)
    saloon_low(sh, half, full)
    cab(sh, full)
    half.merge(half.mirrored()).merge(full)
    return [half.to_object("Interior", coll, M)] + seats(sh, coll, M)
