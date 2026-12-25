"""室内: 運転台、乗務員室、出入り台、客室（普通車 3 + 2 席、13 列 65 席）。

座席の色と柄・荷棚・天井の 2 本の光の帯・床の市松は、783-1010 の車内写真を見て作った。
寸法は写真計測ではなく、窓と扉の位置から割り付けた推定（models/n700a/REFERENCES.md）。
"""
import math

import numpy as np

import spec as S
from lib import parts
from lib.shapes import EYE, UP, box, disc, extrude, lathe, pad, tube
from lib.soup import Patch, Soup, inside, offset_loop, rrect, unit
from body import grid_q
from surf import SMEAN

WALL, WALL_CAB = .090, .055                     # 外板から内張りまで
D_FRONT = 3.90                                  # 運転台の前端
D_CAB, D_CREW = 7.20, 8.52                      # 運転室の後ろの壁、乗務員室の後ろの壁
D_SAL = (9.82, 23.50)                           # 客室の前後の仕切り
D_LAV = 24.66                                   # 後ろの扉の後ろ（洗面所・トイレ）の仕切り
D_BACK = S.D_END - .06
Z_F, Z_CAB, Z_ENT = S.Z_FLOOR, 1.55, 3.18       # 床、運転室の床、出入り台の天井
ROWS = [10.74 + S.SEAT_PITCH * i for i in range(S.SEAT_ROWS)]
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
    ds = np.concatenate([np.arange(D_FRONT - .12, 8.0, .10), np.arange(8.0, 10.6, .16), np.arange(10.6, 21.8, .9), np.linspace(21.9, 23.5, 9), [24.4, 25.4, D_BACK]])
    us, vs = sh.uv(np.stack([ds, ds * 0], 1))[:, 0], SMEAN * (g := grid_q(sh, 1.7))[g < .81]      # 外板の谷を弦で横切らない細かさ
    patch, holes = Patch(us, vs, .02), []

    def cut(loop, closed=True):
        uv = sh.uv(loop)
        patch.line(uv, closed)
        holes.append(uv)
    wins = [(c - S.WIN_W / 2, c + S.WIN_W / 2, *S.WIN_Z, S.WIN_R, .018) for c in S.WINDOWS] + [(*w, .018) for w in (S.CREW_WIN, S.DOOR_F_WIN, S.DOOR_R_WIN)]
    for i, (x0, x1, z0, z1, r, f) in enumerate(wins):
        c = sh.shift(b.rr(x0, x1, z0, z1, r, 9, .12), f)
        o = sh.shift(b.rr(x0, x1, z0, z1, r, 9, .12), -.030) if i < 13 else c      # 客窓の内側は少し広がった丸い枠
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
        slab(sh, soup, d0, d1, Z_ENT, -1, "ceiling")
    wall(sh, soup, D_CAB, Z_F, 5, None, "liner_cab", WALL_CAB)
    wall(sh, soup, D_CREW, Z_F, 5, None)
    wall(sh, soup, D_LAV, Z_F, 5, (.45, 3.05))
    wall(sh, soup, D_BACK, Z_F, 5, (.40, 3.10), "end_white")
    soup.polygon(np.array([(X(D_LAV), .47, Z_F), (X(D_BACK), .47, Z_F), (X(D_BACK), .47, Z_ENT), (X(D_LAV), .47, Z_ENT)]), [0, -1, 0], None, "partition")
    for d, s in ((a, -1), (b, 1)):                                    # 客室の仕切り。s = 客室を向く側
        wall(sh, soup, d, Z_F, 5, (.38, 3.02))
        for k in (s, -s):                                             # 引き戸（縦長の黒い窓）
            x = X(d) + k * .012
            box(full, (x, 0, .5 * (Z_F + 3.02)), EYE, (.012, .378, .5 * (3.02 - Z_F) - .004), "door_in", .003)
            o = rrect(-.062, .062, 1.90, 2.80, .060, 8)
            full.polygon(np.c_[np.full(len(o), x + k * .0126), o], [k, 0, 0], None, "gap")
            box(full, (x + k * .020, -.31, 2.30), EYE, (.008, .010, .13), "seat_side", .003)
        x = X(d) + s * .025
        # 扉の上の表示器: 号車番号と文字
        box(full, (x + s * .024, 0, 3.110), EYE, (.024, .66, .058), "sign_dark", .010)
        q = lambda y0, y1, h: np.array([(x + s * .0486, y, 3.110 + z) for y, z in ((y0, -h), (y1, -h), (y1, h), (y0, h))])
        full.polygon(q(-.36, .36, .034), [s, 0, 0], None, "screen_led")
        for y in (-.92, .92):                                         # 案内のポスターと、その上の表示板
            panel(full, x, s, y - .20, y + .20, 2.42, 2.70, "alu")
            panel(full, x + s * .004, s, y - .185, y + .185, 2.435, 2.685, "sign" if y * s > 0 else "poster")
        for y in (-.62, .62, 1.1):
            panel(full, x, s, y - .08, y + .08, 2.86, 2.92, "sign_dark" if y < 1 else "sign")
    for d in (9.15, 24.10, 25.70):
        box(soup, (X(d), 0, Z_ENT - .004), EYE, (.30, .07, .006), "light")


def saloon(sh, soup, full):
    d0, d1 = D_SAL[0] + .025, D_SAL[1] - .025
    x0, x1 = X(d1), X(d0)
    c = (.3, 2.2)
    yw = half_width(sh, 14, 2.90)
    ex = lambda prof, mat, to=c: extrude(soup, x0, x1, prof, mat, to)
    # 天井: 中央の灰色の帯、両側の光の帯、肩へ下がる曲面
    ex([(0, 3.362), (.105, 3.362)], "ceiling")
    ex([(.110, 3.352), (.300, 3.350)], "light")
    ex([(.305, 3.362), (.62, 3.344), (.92, 3.290), (1.16, 3.205), (1.32, 3.110), (yw, 3.045)], "ceiling")
    # 荷棚: 上の面、丸い前縁、吹き出し口のある下面
    ex([(RACK + .02, 3.012), (yw + .02, 2.985)], "rack", (1.2, 4.0))
    ex([(RACK + .02, 3.012), (RACK, 3.000), (RACK, 2.975), (RACK + .025, 2.955)], "rack", (0, 2.98))
    ex([(RACK + .025, 2.955), (1.18, 2.935), (1.36, 2.905), (1.46, 2.865), (yw + .02, 2.815)], "ceiling", (.8, 2.0))
    ex([(yw - .002, 2.835), (yw - .010, 2.820), (yw + .008, 2.805)], "rack", (0, 2.6))
    for d in np.arange(d0 + .35, d1 - .2, .62):                       # 天井の小さな丸い灯
        disc(full, (X(d), 0, 3.361), -UP, .048, "light", 18, .003)
    for d in np.arange(d0 + 1.28, d1 - .3, 2 * S.SEAT_PITCH):         # 天井の板の継ぎ目
        box(soup, (X(d), .62, 3.335), np.array([[1, 0, 0], unit([0, 1, -.10]), unit([0, .10, 1])]), (.002, .30, .004), "seam")
    yn = half_width(sh, 14, 2.74)
    for i, w in enumerate(S.WINDOWS):
        x = X(w)
        box(soup, (x, 1.24, 2.925), np.array([[1, 0, 0], unit([0, 1, -.15]), unit([0, .15, 1])]), (.13, .055, .006), "grille", .004)       # 吹き出し口
        for k in range(5):
            box(soup, (x - .10 + .05 * k, 1.24, 2.917), np.array([[1, 0, 0], unit([0, 1, -.15]), unit([0, .15, 1])]), (.004, .050, .004), "sign_dark")
        box(soup, (x - .02, yn - .004, 2.735), EYE, (.115, .004, .030), "sign", .002)         # 座席番号の札
        box(soup, (x + .075, yn - .008, 2.735), EYE, (.022, .004, .024), "sign_dark", .002)
        xx = X(w + S.WIN_PITCH / 2)                                   # 窓の間の縦の継ぎ目
        for g in (-.05, .05):
            z = np.array([1.42, 2.0, 2.5, 2.79])
            y = np.array([half_width(sh, 14, q) for q in z]) - .0015
            soup.quads(np.c_[np.full(4, xx + g - .002), y, z], np.c_[np.full(4, xx + g + .002), y, z], [0, -1, 0], None, "seam")
    y = half_width(sh, 14, 1.38)                                      # 床の縁の暖房のふた
    box(soup, (.5 * (x0 + x1), y - .030, Z_F + .06), EYE, (.5 * (x1 - x0), .034, .06), "seat_side", .008)
    # 通路の床の市松。3 列席が左なので右へ寄る
    ya, yb = aisle(sh)
    g = np.arange(x0, x1 + .01, .30)
    A, B = np.c_[g, np.full(len(g), ya), np.full(len(g), Z_F + .002)], np.c_[g, np.full(len(g), yb), np.full(len(g), Z_F + .002)]
    for i in range(len(g) - 1):
        q = np.array([A[i], A[i + 1], B[i + 1], B[i]])
        uv = (q[:, :2] - [0, ya]) / .43
        full.add(q[[[0, 1, 2], [0, 2, 3]]], UP, uv[[[0, 1, 2], [0, 2, 3]]], "floor")


# ---- 座席 -----------------------------------------------------------------------
def seat_y(sh):
    return min(half_width(sh, 14, Z_F + h) for h in (.15, .62, 1.1)) - .035


def aisle(sh):
    y = seat_y(sh)
    L = lambda n: ARM + n * (SEAT_W + ARM)
    return -y + L(2) - .06, y - L(3) + .06


def seat(n):
    """n 席並び。原点 = 床の上・壁側の端、+X を向き、-Y へ並ぶ"""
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
        pad(s, (.075, y, .385), cu, (.150, W - .004, .50), "seat", .05, .045, .30)
        pad(s, at(0, y, h / 2), ax, (.115, W + .012, h), "seat", .075, .040, .30, .07)
        pad(s, at(.050, y, .17), ax, (.045, W - .09, .26), "seat", .06, .022, .30)           # 腰の当たり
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
    # 通路側の肩の丸い取っ手
    c = at(-.005, -L + ARM + .035, h - .02)
    lathe(s, c, up, [(.020, -.02), (.018, .012), (.030, .026), (.036, .046), (.030, .068), (.016, .080), (0, .083)], "seat_arm", 16)
    return s


def seats(sh, coll, M):
    out = []
    yw = seat_y(sh)
    for name, n, sd in (("Seat3", 3, 1), ("Seat2", 2, -1)):
        s = seat(n)
        s = s if sd > 0 else s.mirrored()
        src = None
        for i, d in enumerate(ROWS):
            m, nm = parts.at((X(d), sd * yw, Z_F)), f"{name}_{i + 1}"
            if src is None:
                src = s.to_object(nm, coll, M)
                src.matrix_world = m
                out.append(src)
            else:
                out.append(parts.instance(src, nm, m, coll))
    return out


# ---- 運転台 ----------------------------------------------------------------------
def cab(sh, s):
    """計器盤、画面、ハンドル、運転席、後ろの壁の機器箱 [推]"""
    yd = .30                                                          # 運転席は左
    top = 2.385
    # 窓の下から計器盤へ続く覆い（外板の内側に沿う）
    d = np.concatenate([np.linspace(D_FRONT, 4.62, 9), [4.68, 4.72]])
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
            for e, z in ((4.72, 2.330), (4.86, 2.115), (5.26, 2.085), (5.26, 2.035), (5.14, 2.01))]
    A, B, C, D, E = edge
    low = [np.array([(X(5.14 - .10 * k), g * (half_width(sh, 5.14 - .10 * k, 2.01 + (Z_CAB - 2.01) * k, .06) - .01), 2.01 + (Z_CAB - 2.01) * k) for g in (-1, 1)]) for k in np.linspace(0, 1, 11)]
    for a, b, n, m in [(A, B, (-.87, 0, .48), "desk"), (B, C, (0, 0, 1), "desk"), (C, D, (-1, 0, 0), "desk_dark"), (D, E, (0, 0, -1), "desk_dark")] + [
            (a, b, (-1, 0, .1), "desk") for a, b in zip(low[:-1], low[1:])]:                     # 足元の板は、外板の谷に沿って段々に広がる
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
        lathe(s, (X(5.04), y, 2.100), UP, [(.032, 0), (.030, .02), (.013, .03), (.013, .10)], "lever", 16)
        box(s, (X(5.05), y, 2.210), EYE, (.016, .062, .014), "desk_dark", .006)
    disc(s, (X(5.0), yd + .02, 2.105), UP, .030, "lever", 20, .008)
    box(s, (X(5.02), yd + .52, 2.125), EYE, (.030, .10, .022), "seat_arm", .008)
    for y, dd in ((yd, 5.86), (-.52, 6.15)):                          # 運転席と助士席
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
