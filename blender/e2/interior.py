"""室内: 運転台、乗務員室、出入り台、客室（普通車 3 + 2 席、11 列 55 席）、洗面所の仕切り。

座席の色と柄・白い枕カバー・天井の光る板と 2 列の蛍光灯・木目調の幕板は、0 番台 E226-301 の車内写真を見て作った。
寸法は写真計測ではなく、窓と扉の位置から割り付けた推定（models/e2/REFERENCES.md）。
"""
import math

import numpy as np

import spec as S
from lib import parts
from lib.shapes import EYE, UP, box, disc, extrude, lathe, pad, tube
from lib.soup import Patch, Soup, inside, offset_loop, rrect, unit
from surf import SMEAN

WALL, WALL_CAB = .090, .055                     # 外板から内張りまで
D_FRONT = 2.66                                  # 運転台の前端
D_CAB, D_CREW = 6.30, 8.02                      # 運転室の後ろの壁、乗務員室の後ろの壁
D_SAL = (9.34, 20.46)                           # 客室の前後の仕切り
D_LAV = 22.12                                   # 後ろの扉の後ろ（洗面所・便所）の仕切り
D_BACK = S.D_END - .06
Z_F, Z_CAB, Z_ENT = S.Z_FLOOR, 1.55, 3.22       # 床、運転室の床、出入り台の天井
ROWS = [10.02 + S.SEAT_PITCH * i for i in range(S.SEAT_ROWS)]
SEATS = ("seat_p", "seat_g", "seat_b")
SEAT_W, ARM = .436, .040
RACK = .985                                     # 荷棚の前縁の半幅


def X(d):
    return S.X_TIP - d


# ---- 内張り ---------------------------------------------------------------------
def floor_z(d):
    return np.where(np.asarray(d, float) < D_CAB, Z_CAB, Z_F) - .03


def lining(b, soup):
    """窓と扉の開口がある内張り。面は室内を向く"""
    sh = b.sh
    ds = np.concatenate([np.arange(D_FRONT, 9.5, .13), np.arange(9.5, 25.0, .9), [D_BACK]])
    us, vs = sh.uv(np.stack([ds, ds * 0], 1))[:, 0], np.linspace(0, SMEAN * .80, 50)
    patch, holes = Patch(us, vs, .02), []

    def cut(loop, closed=True):
        uv = sh.uv(loop)
        patch.line(uv, closed)
        holes.append(uv)
    wins = [(c - S.WIN_W / 2, c + S.WIN_W / 2, *S.WIN_Z, S.WIN_R, .018) for c in S.WINDOWS] + [(*w, .018) for w in (S.CREW_WIN, S.DOOR_F_WIN, S.DOOR_R_WIN)]
    for i, (x0, x1, z0, z1, r, f) in enumerate(wins):
        c = sh.shift(b.rr(x0, x1, z0, z1, r, 9, .12), f)
        o = sh.shift(b.rr(x0, x1, z0, z1, r, 9, .12), -.030) if i < S.N_WIN else c      # 客窓の内側は少し広がった丸い枠
        cut(o)
        P, Q = sh.pos(c, -.02), sh.pos(o, -WALL - .002)
        soup.quads(P, Q, unit(sh.pos(sh.shift(c, .02)) - sh.pos(c)), None, "reveal", True)
    cut(sh.pt(b.clip(sh.uv(b.loops["screen"]))), False)
    patch.line(sh.uv(np.stack([np.full(50, D_CAB), np.linspace(0, .80, 50)], 1)), False)
    uv, tri = patch.triangulate()
    c = uv[tri].mean(1)
    keep = np.ones(len(c), bool)
    for p in holes:
        keep &= ~inside(p, c)
    pc = sh.pt(c)
    keep &= sh.pos(pc)[:, 2] > floor_z(pc[:, 0]) - .06
    tri, pc = tri[keep], pc[keep]
    pt = sh.pt(uv)
    P, N = sh.pos(pt) - sh.nor(pt) * np.where(pt[:, 0] < D_CAB + .01, WALL_CAB, WALL)[:, None], -sh.nor(pt)
    soup.add(P[tri], N[tri], None, np.where(pc[:, 0] < D_CAB, "liner_cab", "liner"))


def outline(sh, d, off):
    """d での内張りの半断面 (y, z)。屋根の中心から床の中心へ"""
    q = np.linspace(0, 1, 120)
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
    top = [(0, z1), (half_width(sh, d, z1, off), z1)] if z1 < o[0, 1] else []
    o = o[(o[:, 1] > z0) & (o[:, 1] < z1)]
    path = np.vstack([p for p in (top, o, [(half_width(sh, d, z0, off), z0)]) if len(p)])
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


def slab(sh, soup, d0, d1, z, up, mat, off=WALL):
    """床（up = 1）または天井（up = -1）"""
    g = np.linspace(d0, d1, 2 if d0 > 11 else 8)
    e = np.array([(X(d), half_width(sh, d, z, off) + .01, z) for d in g])
    soup.quads(e * [1, 0, 1], e, [0, 0, up], None, mat)


# ---- 部屋 -----------------------------------------------------------------------
def panel(s, x, side, y0, y1, z0, z1, mat, t=.004):
    """横の壁に貼る板"""
    box(s, (x + side * t, .5 * (y0 + y1), .5 * (z0 + z1)), EYE, (t, .5 * (y1 - y0), .5 * (z1 - z0)), mat, .0015)


def rooms(sh, soup, full):
    a, b = D_SAL
    slab(sh, soup, D_CAB, a, Z_F, 1, "floor_deck")
    slab(sh, soup, b, D_BACK, Z_F, 1, "floor_deck")
    slab(sh, soup, D_FRONT + .3, D_CAB, Z_CAB, 1, "floor_cab", WALL_CAB)
    slab(sh, soup, a, b, Z_F, 1, "floor_side")
    for d0, d1 in ((D_CREW, a), (b, D_BACK)):
        slab(sh, soup, d0, d1, Z_ENT, -1, "ceiling_dark")
    wall(sh, soup, D_CAB, Z_F, 5, None, "liner_cab", WALL_CAB)
    wall(sh, soup, D_CREW, Z_F, 5, None, "panel_grey")
    wall(sh, soup, D_LAV, Z_F, 5, (.45, 3.05), "panel_grey")
    wall(sh, soup, D_BACK, Z_F, 5, (.40, 3.10), "end_white")
    soup.polygon(np.array([(X(D_LAV), .47, Z_F), (X(D_BACK), .47, Z_F), (X(D_BACK), .47, Z_ENT), (X(D_LAV), .47, Z_ENT)]), [0, -1, 0], None, "panel_grey")
    for d in (22.75, 23.85, 24.75):                                   # 便所・洗面所の扉と把手
        box(soup, (X(d), .468, 2.22), EYE, (.34, .006, .90), "liner", .003)
        box(soup, (X(d) - .26, .456, 2.25), EYE, (.012, .010, .09), "alu", .003)
    for d, s in ((a, -1), (b, 1)):                                    # 客室の仕切り。s = 客室を向く側
        wall(sh, soup, d, Z_F, 5, (.38, 3.05))
        for k in (s, -s):                                             # 引き戸（中央に縦長の丸い窓）[写真]
            x = X(d) + k * .012
            box(full, (x, 0, .5 * (Z_F + 3.05)), EYE, (.012, .378, .5 * (3.05 - Z_F) - .004), "door_in", .003)
            for r, m, o_ in ((.082, "alu", .0124), (.068, "gap", .0130)):
                o = rrect(-r, r, 2.02 - (r - .068), 2.72 + (r - .068), r * .98, 10)
                full.polygon(np.c_[np.full(len(o), x + k * o_), o], [k, 0, 0], None, m)
        x = X(d) + s * .025
        # 扉の上の表示器: 号車番号と文字
        box(full, (x + s * .024, 0, 3.135), EYE, (.024, .56, .055), "rack", .010)
        q = lambda y0, y1, h: np.array([(x + s * .0486, y, 3.135 + z) for y, z in ((y0, -h), (y1, -h), (y1, h), (y0, h))])
        full.polygon(q(-.34, .34, .036), [s, 0, 0], None, "gap")
        full.polygon(q(-.30, .22, .024) + [s * .0004, 0, 0], [s, 0, 0], None, "screen_led")
        for y in (-.80, .80):                                         # 広告
            panel(full, x, s, y - .21, y + .21, 2.50, 2.80, "alu")
            panel(full, x + s * .004, s, y - .195, y + .195, 2.515, 2.785, "sign" if y * s > 0 else "poster")
    for d in (8.70, 21.30, 23.60):
        box(soup, (X(d), 0, Z_ENT - .004), EYE, (.30, .09, .006), "light")


def saloon(sh, soup, full):
    d0, d1 = D_SAL[0] + .025, D_SAL[1] - .025
    x0, x1 = X(d1), X(d0)
    c = (.3, 2.2)
    yw = half_width(sh, 14, 2.90)
    ex = lambda prof, mat, to=c: extrude(soup, x0, x1, prof, mat, to)
    # 天井: 中央の明るい板、両側の蛍光灯、外へ下がる暗い板、木目調の幕板
    ex([(0, 3.425), (.25, 3.420), (.44, 3.405)], "ceiling")
    ex([(.44, 3.405), (.455, 3.385), (.50, 3.368), (.56, 3.364), (.605, 3.378), (.62, 3.396)], "light")
    ex([(.62, 3.396), (.82, 3.352), (1.02, 3.300)], "ceiling_dark")
    ex([(1.02, 3.300), (1.14, 3.245), (1.24, 3.165), (1.31, 3.075), (half_width(sh, 14, 2.985), 2.985)], "wood", (0, 2.9))
    for d in np.arange(d0 + .70, d1 - .2, 2 * S.SEAT_PITCH):          # 蛍光灯の継ぎ目の受けと、板の継ぎ目
        box(soup, (X(d), .53, 3.378), np.array([[1, 0, 0], unit([0, 1, -.06]), unit([0, .06, 1])]), (.045, .115, .026), "panel_grey", .010)
        box(soup, (X(d), .83, 3.345), np.array([[1, 0, 0], unit([0, 1, -.235]), unit([0, .235, 1])]), (.016, .20, .008), "panel_grey", .003)
    for d in np.arange(d0 + 1.68, d1 - .3, 2 * S.SEAT_PITCH):         # 暗い板の中の光る窓
        box(soup, (X(d), .83, 3.3495), np.array([[1, 0, 0], unit([0, 1, -.235]), unit([0, .235, 1])]), (.42, .06, .003), "wood", .002)
    # 荷棚: 金属の上の面、丸い前縁、下面
    ex([(RACK + .02, 2.990), (yw + .02, 2.965)], "rack", (1.2, 4.0))
    ex([(RACK + .02, 2.990), (RACK + .004, 2.984), (RACK, 2.970), (RACK + .004, 2.956), (RACK + .02, 2.950)], "rack", (0, 2.97))
    ex([(RACK + .02, 2.950), (1.34, 2.905)], "rack", (.8, 2.0))
    ex([(1.34, 2.905), (1.365, 2.880)], "sign_dark", (.8, 2.4))         # 黒い格子の吹き出し口が続く
    ex([(1.365, 2.880), (1.46, 2.835), (yw + .02, 2.790)], "liner", (.8, 2.0))
    for i, w in enumerate(S.WINDOWS):
        x = X(w)
        for k in range(8):
            box(soup, (x - .28 + .08 * k, 1.352, 2.891), np.array([[1, 0, 0], unit([0, 1, -1.0]), unit([0, 1.0, 1])]), (.020, .017, .003), "rack")
        yn = half_width(sh, 14, 2.755)
        box(soup, (x - .02, yn - .004, 2.752), EYE, (.115, .004, .022), "sign", .002)         # 座席番号の札
        if i < len(S.WINDOWS) - 1:                                    # 窓の間の帽子掛けと、縦の継ぎ目
            xx = X(w + S.WIN_PITCH / 2)
            y = half_width(sh, 14, 2.45)
            box(soup, (xx, y - .010, 2.45), EYE, (.010, .014, .030), "alu", .005)
            for g in (-.10, .10):
                z = np.array([1.42, 2.0, 2.5, 2.78])
                y = np.array([half_width(sh, 14, q) for q in z]) - .0015
                soup.quads(np.c_[np.full(4, xx + g - .002), y, z], np.c_[np.full(4, xx + g + .002), y, z], [0, -1, 0], None, "seam")
    y = min(half_width(sh, 14, q) for q in (Z_F, 1.38))               # 床の縁の暖房のふた
    box(soup, (.5 * (x0 + x1), y - .030, Z_F + .06), EYE, (.5 * (x1 - x0), .034, .06), "seat_side", .008)
    # 通路の床。3 列席が左なので右へ寄る
    ya, yb = aisle(sh)
    g = np.linspace(x0, x1, 38)
    A, B = np.c_[g, np.full(len(g), ya), np.full(len(g), Z_F + .002)], np.c_[g, np.full(len(g), yb), np.full(len(g), Z_F + .002)]
    for i in range(len(g) - 1):
        q = np.array([A[i], A[i + 1], B[i + 1], B[i]])
        uv = (q[:, :2] - [0, ya]) / .55
        full.add(q[[[0, 1, 2], [0, 2, 3]]], UP, uv[[[0, 1, 2], [0, 2, 3]]], "floor")


# ---- 座席 -----------------------------------------------------------------------
def seat_y(sh):
    return min(half_width(sh, 14, Z_F + h) for h in (.15, .62, 1.1)) - .035


def aisle(sh):
    y = seat_y(sh)
    L = lambda n: ARM + n * (SEAT_W + ARM)
    return -y + L(2) - .06, y - L(3) + .06


def seat(n, mats):
    """n 席並び。mats = 壁側からのモケットの色。原点 = 床の上・壁側の端、+X を向き、-Y へ並ぶ"""
    s = Soup()
    W, h, k = SEAT_W, .78, math.radians(11)
    up = np.array([-math.sin(k), 0, math.cos(k)])
    ax = np.array([(math.cos(k), 0, math.sin(k)), (0, 1.0, 0), up])
    piv = np.array([-.17, 0, .40])
    at = lambda f, y, u: piv + ax[0] * f + up * u + [0, y, 0]
    a2 = math.radians(5)
    cu = np.array([[-math.sin(a2), 0, math.cos(a2)], [0, 1.0, 0], [math.cos(a2), 0, math.sin(a2)]])
    for i in range(n):
        y = -(ARM + W / 2 + i * (W + ARM))
        m = mats[i]
        pad(s, (.075, y, .385), cu, (.150, W - .004, .50), m, .05, .045, .30)
        pad(s, at(0, y, h / 2), ax, (.115, W + .012, h), m, .075, .040, .30, .07)
        pad(s, at(.050, y, .17), ax, (.045, W - .09, .26), m, .06, .022, .30)           # 腰の当たり
        pad(s, at(0, y, h - .140), ax, (.126, .285, .300), "cover_white", .012, .046)        # 上から前後に垂れる白い枕カバー
        pad(s, at(-.064, y, .33), ax, (.018, W - .08, .24), "seat_side", .02, .006)          # 背面のテーブル
        pad(s, at(-.066, y, .11), ax, (.022, W - .12, .13), "seat_arm", .02, .008)           # 網袋
    for i in range(n + 1):
        y = -(ARM / 2 + i * (W + ARM))
        end_ = i in (0, n)
        pad(s, (.055, y, .605), np.array([UP, [0, 1, 0], [1, 0, 0]]), (.044, ARM + (.014 if end_ else 0), .43), "seat_arm", .022, .018)
        if end_:
            pad(s, (.02, y, .420), np.array([[0, 1.0, 0], [1, 0, 0], UP]), (ARM - .012, .40, .32), "seat_side", .06, .014)
        else:
            box(s, (-.10, y, .49), EYE, (.030, .013, .11), "seat_side", .004)
    L = ARM + n * (W + ARM)
    box(s, (.03, -L / 2, .275), EYE, (.17, L / 2 - .05, .030), "seat_side", .008)
    box(s, (.03, -L / 2, .13), EYE, (.12, .13, .13), "seat_side", .012)
    box(s, (.03, -L / 2, .018), EYE, (.24, .15, .014), "seat_side", .006)
    # 通路側の肩の黒い取っ手（後ろへ曲がった角のような形）[写真]
    c = -L + ARM + .050
    tube(s, [at(.004, c, h - .035), at(.002, c, h + .010), at(-.004, c - .002, h + .040), at(-.022, c - .006, h + .060), at(-.050, c - .012, h + .066)], np.array([.021, .019, .017, .014, .010]), "seat_side", 10)
    return s


def seats(sh, coll, M):
    """座席の色は 1 席ごとに緑・紫・青がばらばらに並ぶ。並び方を数種類作り、列ごとに選ぶ（乱数の種は固定）"""
    rng = np.random.default_rng(223)
    out = []
    yw = seat_y(sh)
    for name, n, sd in (("Seat3", 3, 1), ("Seat2", 2, -1)):
        src = {}
        kinds = [tuple(rng.permutation(3)[:n]) for _ in range(3)]
        order = [int(k) for k in rng.permutation(np.arange(len(ROWS)) % len(kinds))]
        for i, d in enumerate(ROWS):
            m, nm, k = parts.at((X(d), sd * yw, Z_F)), f"{name}_{i + 1}", order[i]
            if k not in src:
                s = seat(n, [SEATS[c] for c in kinds[k]])
                s = s if sd > 0 else s.mirrored()
                src[k] = s.to_object(nm, coll, M)
                src[k].matrix_world = m
                out.append(src[k])
            else:
                out.append(parts.instance(src[k], nm, m, coll))
    return out


# ---- 運転台 ----------------------------------------------------------------------
def cab(sh, s):
    """計器盤、画面、ハンドル、運転席、後ろの壁の機器箱 [推]"""
    yd = .34                                                          # 運転席は左
    top = 2.385
    # 窓の下から計器盤へ続く覆い（外板の内側に沿う）
    d = np.concatenate([np.linspace(D_FRONT, 3.42, 9), [3.48, 3.52]])
    k = np.linspace(-1, 1, 25)
    P = np.empty((len(d), len(k), 3))
    for i, e in enumerate(d):
        o = outline(sh, e, .05)
        z = top if i < len(d) - 2 else (top - .010, top - .055)[i - len(d) + 2]
        y = k * half_width(sh, e, 2.20, .05)
        m = int(np.argmax(o[:, 0])) + 1
        P[i] = np.stack([np.full(len(k), X(e)), y, np.minimum(np.interp(np.abs(y), o[:m, 0], o[:m, 1]), z)], 1)
    N = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)))
    N *= np.sign(N[..., 2:].mean())
    i, j = [a.ravel() for a in np.mgrid[0:len(d) - 1, 0:len(k) - 1]]
    for t in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
        s.add(np.stack([P[i + u, j + v] for u, v in t], 1), np.stack([N[i + u, j + v] for u, v in t], 1), None, "desk_dark")
    edge = [np.array([(X(e), g * (half_width(sh, e, z, .06) - .01), z) for g in (-1, 1)])
            for e, z in ((3.52, 2.330), (3.66, 2.115), (4.06, 2.085), (4.06, 2.035), (3.94, 2.01), (3.84, Z_CAB))]
    A, B, C, D, E, F = edge
    for a, b, n, m in ((A, B, (-.87, 0, .48), "desk"), (B, C, (0, 0, 1), "desk"), (C, D, (-1, 0, 0), "desk_dark"), (D, E, (0, 0, -1), "desk_dark"), (E, F, (-1, 0, .1), "desk")):
        s.quads(a, b, n, None, m)
    pn = unit([-.84, 0, .545])
    pa = np.array([pn, [0, 1.0, 0], unit(np.cross(pn, [0, 1.0, 0]))])
    pt = lambda y, u: (A[0] * (1 - u) + B[0] * u) * [1, 0, 1] + [0, y, 0]
    for y, hw in ((yd, .145), (yd - .32, .145), (yd - .64, .145), (yd + .29, .10)):
        box(s, pt(y, .48) + pn * .008, pa, (.010, hw, .095), "desk_dark", .004)
        c = pt(y, .48) + pn * .0188
        q = np.array([c + pa[1] * a * (hw - .018) + pa[2] * b * .078 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        s.polygon(q, pn, None, "screen")
    for i in range(9):
        disc(s, pt(yd - .84 - .04 * (i % 5), .35 + .25 * (i // 5)), pn, .010, ("lever", "tail", "seat_arm")[i % 3], 10, .008)
    for y in (yd + .25, yd - .27):                                    # 左右のハンドル
        lathe(s, (X(3.84), y, 2.100), UP, [(.032, 0), (.030, .02), (.013, .03), (.013, .10)], "lever", 16)
        box(s, (X(3.85), y, 2.210), EYE, (.016, .062, .014), "desk_dark", .006)
    disc(s, (X(3.80), yd + .02, 2.105), UP, .030, "lever", 20, .008)
    box(s, (X(3.82), yd + .52, 2.125), EYE, (.030, .10, .022), "seat_arm", .008)
    for y, dd in ((yd, 4.62), (-.50, 4.90)):                          # 運転席と助士席
        x = X(dd)
        k = math.radians(10)
        ax = np.array([(math.cos(k), 0, math.sin(k)), (0, 1.0, 0), (-math.sin(k), 0, math.cos(k))])
        pad(s, (x, y, Z_CAB + .415), np.array([UP, [0, 1, 0], [1, 0, 0]]), (.12, .46, .46), "cab_seat", .07, .045)
        pad(s, (x - .275, y, Z_CAB + .74), ax, (.10, .45, .56), "cab_seat", .09, .045)
        pad(s, (x - .340, y, Z_CAB + 1.09), ax, (.08, .27, .15), "cab_seat", .05, .035)
        lathe(s, (x, y, Z_CAB), UP, [(.19, 0), (.19, .02), (.06, .035), (.055, .36)], "desk_dark", 24)
        for g in (-1, 1):
            box(s, (x - .04, y + g * .265, Z_CAB + .62), EYE, (.15, .024, .018), "seat_arm", .008)
    # 後ろの壁: 扉と機器箱
    box(s, (X(D_CAB) + .035, 0, 2.36), EYE, (.012, .30, .80), "desk", .006)
    box(s, (X(D_CAB) + .050, 0, 2.74), EYE, (.003, .15, .19), "gap", .001)
    for y in (-.82, .82):
        box(s, (X(D_CAB) + .20, y, 2.10), EYE, (.17, .40, .54), "desk", .012)


def build(b, coll, M):
    sh = b.sh
    half, full = Soup(), Soup()
    lining(b, half)
    rooms(sh, half, full)
    saloon(sh, half, full)
    cab(sh, full)
    half.merge(half.mirrored()).merge(full)
    return [half.to_object("Interior", coll, M)] + seats(sh, coll, M)
