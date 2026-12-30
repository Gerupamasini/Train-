"""室内: 運転台、乗務員室、出入り台、客室（普通車・グリーン車・グランクラス）、洗面所の仕切り。E5 系・E6 系共通。

席数・横の並び（E5 系 3 + 2、E6 系 2 + 2、グリーン車 2 + 2、グランクラス 2 + 1）・座席の間隔は公表値、色は資料の説明による。
室内の写真計測はしていないので、天井・荷棚・座席の形と寸法、設備の並びは推定（models/<形式>/REFERENCES.md）。
座席はどの車両でも東京方を向く。新青森・秋田方の先頭車は 180 度回して置くので、車両自身の座標では後ろ向きになる。
"""
import math

import numpy as np

import spec as S
from lib.shapes import EYE, UP, box, disc, extrude, lathe, pad, tube
from lib.soup import Patch, Soup, inside, rrect, unit
from surf import SMEAN

WALL, WALL_CAB = .090, .055                     # 外板から内張りまで
D_FRONT, D_CAB, D_CREW = S.CAB["front"], S.CAB["back"], S.CAB["crew"]        # 運転台の前端、運転室と乗務員室の後ろの壁
Z_F, Z_CAB, Z_ENT = S.Z_FLOOR, 1.55 + S.CAB["dz"], 3.17                       # 床、運転室の床、出入り台の天井
DZ = .05                                        # 天井まわりの部品を下げる量（部品の寸法は、屋根の高さ 3.70 m の断面で決めてある）
KY = min(1.0, (S.WIDTH / 2 - .115) / 1.513)     # 天井まわりの部品の幅の倍率
SEAT_W, ARM = .436, .040                        # 普通車の座席の幅とひじ掛け
GREEN_W, GREEN_ARM = (.470, .090) if S.WIDTH > 3.2 else (.455, .070)          # グリーン車 [推]
GRAN_W, GRAN_ARM = .520, .150                   # グランクラス [推]
RACK = .985 * KY                                # 荷棚の前縁の半幅
MID = 18.0                                      # 客室の断面を測る d


def ends():
    """客室の前後の端の区画 [(仕切りの d, 外の端の d, 客室を向く向き, 便所などの始まりの d か None)]"""
    a, b = S.STYLE["saloon"]
    out = []
    for w, e, s in ((a, D_CREW if S.HEAD else S.D0 + .06, -1), (b, S.D_END - .06, 1)):
        q = [x for d in S.STYLE["doors"] for x in d["box"][:2] if min(w, e) < x < max(w, e)]
        lav = (max(q) if s > 0 else min(q)) + .17 * s if q else w + .10 * s
        out.append((w, e, s, lav if abs(e - lav) > .9 and not (S.HEAD and s < 0) else None))
    return out


def X(d):
    return S.X_TIP - d


# ---- 内張り ---------------------------------------------------------------------
def floor_z(d):
    return np.where(S.HEAD & (np.asarray(d, float) < D_CAB), Z_CAB, Z_F) - .03


def lining(b, soup):
    """窓と扉の開口がある内張り。面は室内を向く"""
    sh = b.sh
    a, e = D_FRONT if S.HEAD else S.D0 + .06, S.D_END - .06
    ds = np.concatenate([np.arange(D_FRONT, 15.6, .13), np.arange(15.6, e - .2, .9), [e]]) if S.HEAD else np.linspace(a, e, 28)
    us, vs = sh.uv(np.stack([ds, ds * 0], 1))[:, 0], np.linspace(0, SMEAN * .80, 50)
    patch, holes = Patch(us, vs, .02), []

    def cut(loop, closed=True):
        uv = sh.uv(loop)
        patch.line(uv, closed)
        holes.append(uv)
    wins = [(*w[:5], .018) for w in S.WINDOWS]
    n = len(wins)
    wins += [(*w, .018) for w in ([S.CREW_WIN] if S.HEAD else []) + [q["win"] for q in S.STYLE["doors"]]]
    for i, (x0, x1, z0, z1, r, f) in enumerate(wins):
        c = sh.shift(b.rr(x0, x1, z0, z1, r, 9, .12), f)
        o = sh.shift(b.rr(x0, x1, z0, z1, r, 9, .12), -.030) if i < n else c      # 客窓の内側は少し広がった丸い枠
        cut(o)
        P, Q = sh.pos(c, -.02), sh.pos(o, -WALL - .002)
        soup.quads(P, Q, unit(sh.pos(sh.shift(c, .02)) - sh.pos(c)), None, "reveal", True)
    if S.HEAD:
        cut(sh.pt(b.clip(sh.uv(b.loops["screen"]))), False)
        patch.line(sh.uv(np.stack([np.full(50, D_CAB), np.linspace(0, .80, 50)], 1)), False)
    uv, tri = patch.triangulate()
    c = uv[tri].mean(1)
    keep = np.ones(len(c), bool)
    for p in holes:
        keep &= ~inside(p, c)
    pc = sh.pt(c)
    keep &= sh.pos(pc)[:, 2] > floor_z(pc[:, 0]) - .02
    keep &= sh.pos(pt := sh.pt(uv))[:, 2][tri].min(1) > floor_z(pc[:, 0]) - .12
    tri, pc = tri[keep], pc[keep]
    P, N = sh.pos(pt) - sh.nor(pt) * np.where(S.HEAD & (pt[:, 0] < D_CAB + .01), WALL_CAB, WALL)[:, None], -sh.nor(pt)
    soup.add(P[tri], N[tri], None, np.where(S.HEAD & (pc[:, 0] < D_CAB), "liner_cab", "liner"))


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


def wall(sh, soup, d, z0, z1, door=None, mat="partition", off=WALL, t=.05, back=None):
    """横の仕切り壁（z0〜z1）。door = (半幅, 上端)。back = (向き, 材質): その向きの面だけ材質を変える"""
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
        soup.polygon(np.c_[np.full(len(path), X(d) + s * t / 2), path], [s, 0, 0], None, back[1] if back and back[0] == s else mat)


def slab(sh, soup, d0, d1, z, up, mat, off=WALL):
    """床（up = 1）または天井（up = -1）"""
    g = np.linspace(d0, d1, 8 if S.HEAD and d0 < 11 else 2)
    e = np.array([(X(d), half_width(sh, d, z, off) + .01, z) for d in g])
    soup.quads(e * [1, 0, 1], e, [0, 0, up], None, mat)


# ---- 部屋 -----------------------------------------------------------------------
def panel(s, x, side, y0, y1, z0, z1, mat, t=.004):
    """横の壁に貼る板"""
    box(s, (x + side * t, .5 * (y0 + y1), .5 * (z0 + z1)), EYE, (t, .5 * (y1 - y0), .5 * (z1 - z0)), mat, .0015)


def rooms(sh, soup, full):
    a, b = S.STYLE["saloon"]
    if S.HEAD:
        slab(sh, soup, D_CAB, D_CREW, Z_F, 1, "floor_deck")
        slab(sh, soup, D_FRONT + .3, D_CAB, Z_CAB, 1, "floor_cab", WALL_CAB)
        wall(sh, soup, D_CAB, Z_F, 5, None, "liner_cab", WALL_CAB)
        wall(sh, soup, D_CREW, Z_F, 5, None, "panel_grey")
    slab(sh, soup, a, b, Z_F, 1, "carpet" if S.GREEN else "floor_side")
    for d, e, s, lav in ends():                                       # 客室の仕切りと、その外側。s = 客室を向く側（x の向き）
        d0, d1 = sorted((d, e))
        slab(sh, soup, d0, d1, Z_F, 1, "floor_deck")
        slab(sh, soup, d0, d1, Z_ENT, -1, "ceiling_dark")
        if not S.HEAD or s > 0:
            wall(sh, soup, e, Z_F, 5, (.40, 3.05), "end_white")
        if lav is not None:                                           # 便所・洗面所・乗務員室: 通路の両側の壁と扉
            if abs(lav - d) > .2:
                wall(sh, soup, lav, Z_F, 5, (.45, 3.00), "panel_grey")
            soup.polygon(np.array([(X(lav), .47, Z_F), (X(e), .47, Z_F), (X(e), .47, Z_ENT), (X(lav), .47, Z_ENT)]), [0, -1, 0], None, "panel_grey")
            n = max(1, int(abs(e - lav) / 1.02))
            for q in lav + (e - lav) * (np.arange(n) + .5) / n:
                box(soup, (X(q), .468, 2.22), EYE, (.34, .006, .90), "liner", .003)
                box(soup, (X(q) - .26, .456, 2.25), EYE, (.012, .010, .09), "alu", .003)
        for q in np.arange(d0 + .55, d1 - .3, 1.6):
            box(soup, (X(q), 0, Z_ENT - .004), EYE, (.30, .09, .006), "light")
        wall(sh, soup, d, Z_F, 5, (.38, 3.00), back=(-s, "panel_grey"))
        for k in (s, -s):                                             # 引き戸（中央に縦長の丸い窓）[写真]
            x = X(d) + k * .012
            box(full, (x, 0, .5 * (Z_F + 3.00)), EYE, (.012, .378, .5 * (3.00 - Z_F) - .004), "door_in", .003)
            for r, m, o_ in ((.082, "alu", .0124), (.068, "gap", .0130)):
                o = rrect(-r, r, 2.02 - (r - .068), 2.72 + (r - .068), r * .98, 10)
                full.polygon(np.c_[np.full(len(o), x + k * o_), o], [k, 0, 0], None, m)
        x = X(d) + s * .025
        # 扉の上の表示器: 号車番号と文字
        box(full, (x + s * .024, 0, 3.085), EYE, (.024, .56, .055), "rack", .010)
        q = lambda y0, y1, h: np.array([(x + s * .0486, y, 3.085 + z) for y, z in ((y0, -h), (y1, -h), (y1, h), (y0, h))])
        full.polygon(q(-.34, .34, .036), [s, 0, 0], None, "gap")
        full.polygon(q(-.30, .22, .024) + [s * .0004, 0, 0], [s, 0, 0], None, "screen_led")
        for y in (-.80 * KY, .80 * KY):                               # 広告
            panel(full, x, s, y - .21, y + .21, 2.50, 2.80, "alu")
            panel(full, x + s * .004, s, y - .195, y + .195, 2.515, 2.785, "sign" if y * s > 0 else "poster")


def saloon(sh, soup, full):
    d0, d1 = S.STYLE["saloon"][0] + .025, S.STYLE["saloon"][1] - .025
    x0, x1 = X(d1), X(d0)
    c = (.3, 2.2)
    yw = half_width(sh, MID, 2.90)
    ex = lambda prof, mat, to=c: extrude(soup, x0, x1, [(y * KY, z - DZ) for y, z in prof], mat, to)
    # 天井: 中央の明るい板、両側の間接照明、外へ下がる板、荷棚の上の壁
    ex([(0, 3.425), (.25, 3.420), (.44, 3.405)], "ceiling")
    ex([(.44, 3.405), (.455, 3.385), (.50, 3.368), (.56, 3.364), (.605, 3.378), (.62, 3.396)], "light")
    ex([(.62, 3.396), (.82, 3.352), (1.02, 3.300)], "ceiling")
    ex([(1.02, 3.300), (1.14, 3.245), (1.24, 3.165), (1.31, 3.075), ((yw + .02) / KY, 2.985)], "liner", (0, 2.9))
    for d in np.arange(d0 + .70, d1 - .2, 2 * S.SEAT_PITCH):          # 照明の継ぎ目の受け
        box(soup, (X(d), .53 * KY, 3.378 - DZ), np.array([[1, 0, 0], unit([0, 1, -.06]), unit([0, .06, 1])]), (.045, .115 * KY, .026), "panel_grey", .010)
    # 荷棚: 金属の上の面、丸い前縁、下面。下面に読書灯と吹き出し口
    r, w_ = RACK, yw + .02
    raw = lambda prof, mat, to: extrude(soup, x0, x1, prof, mat, to)
    raw([(r + .02, 2.940), (w_, 2.915)], "rack", (1.0 * KY, 4.0))
    raw([(r + .02, 2.940), (r + .004, 2.934), (r, 2.920), (r + .004, 2.906), (r + .02, 2.900)], "rack", (0, 2.92))
    raw([(r + .02, 2.900), (1.34 * KY, 2.862)], "rack", (.8 * KY, 2.0))
    raw([(1.34 * KY, 2.862), (1.365 * KY, 2.840)], "sign_dark", (.8 * KY, 2.4))
    raw([(1.365 * KY, 2.840), (1.46 * KY, 2.800), (w_, 2.760)], "liner", (.8 * KY, 2.0))
    lou, yn, yh = np.array([[1, 0, 0], unit([0, 1, -1.0]), unit([0, 1.0, 1])]), half_width(sh, MID, 2.735), half_width(sh, MID, 2.45)
    for w in rows():
        for k in range(4 if S.GREEN else 8):
            box(soup, (X(w) - .28 + .08 * k * (2 if S.GREEN else 1), 1.352 * KY, 2.851), lou, (.020, .017, .003), "rack")
        box(soup, (X(w) - .02, yn - .004, 2.732), EYE, (.115, .004, .022), "sign", .002)         # 座席番号の札
    z = np.array([1.42, 2.0, 2.5, 2.75])
    y = np.array([half_width(sh, MID, q) for q in z]) - .0015
    for p, q in zip(S.WINDOWS[:-1], S.WINDOWS[1:]):                   # 窓の間の帽子掛けと、縦の継ぎ目
        xx = X(.5 * (p[1] + q[0]))
        box(soup, (xx, yh - .010, 2.45), EYE, (.010, .014, .030), "alu", .005)
        for g in (-.10, .10):
            soup.quads(np.c_[np.full(4, xx + g - .002), y, z], np.c_[np.full(4, xx + g + .002), y, z], [0, -1, 0], None, "seam")
    y = min(half_width(sh, MID, q) for q in (Z_F, 1.38))               # 床の縁の暖房のふた
    box(soup, (.5 * (x0 + x1), y - .030, Z_F + .06), EYE, (.5 * (x1 - x0), .034, .06), "seat_side", .008)
    # 通路の床。3 列席の反対側へ寄る
    ya, yb = aisle(sh)
    g = np.linspace(x0, x1, 38)
    A, B = np.c_[g, np.full(len(g), ya), np.full(len(g), Z_F + .002)], np.c_[g, np.full(len(g), yb), np.full(len(g), Z_F + .002)]
    for i in range(len(g) - 1):
        q = np.array([A[i], A[i + 1], B[i + 1], B[i]])
        uv = (q[:, :2] - [0, ya]) / .55
        full.add(q[[[0, 1, 2], [0, 2, 3]]], UP, uv[[[0, 1, 2], [0, 2, 3]]], "carpet" if S.GREEN else "floor")


# ---- 座席 -----------------------------------------------------------------------
def seat_y(sh):
    return min(half_width(sh, MID, Z_F + h) for h in (.15, .62, 1.1)) - .035


def facing():
    """車両自身の座標での、座席の向き。3 列席は、+1 なら左 (y > 0)、-1 なら右"""
    return -1 if S.HEAD and not S.FIRST else 1


def rows():
    """窓割りの基準になる、座席の列の中心 d"""
    return S.STYLE["rows"]


SIZE = {"ord": (SEAT_W, ARM), "green": (GREEN_W, GREEN_ARM), "gran": (GRAN_W, GRAN_ARM)}
FABRIC = {"ord": "seat_a", "green": "seat_g", "gran": "seat_x"}


def widths(n):
    w, a = SIZE[S.CLS]
    return a + n * (w + a)


def aisle(sh):
    y, (m, n) = seat_y(sh), S.SEATS[S.CLS]
    a, b = -y + widths(n) - .06, y - widths(m) + .06
    return (a, b) if facing() > 0 else (-b, -a)


def seat(n, cls):
    """n 席並び。原点 = 床の上・壁側の端、+X を向き、-Y へ並ぶ"""
    s = Soup()
    (W, A), green, m = SIZE[cls], cls != "ord", FABRIC[cls]
    h, k = {"ord": .80, "green": .84, "gran": .90}[cls], math.radians({"ord": 11, "green": 14, "gran": 17}[cls])
    deep = {"ord": 1.0, "green": 1.12, "gran": 1.30}[cls]
    up = np.array([-math.sin(k), 0, math.cos(k)])
    ax = np.array([(math.cos(k), 0, math.sin(k)), (0, 1.0, 0), up])
    piv = np.array([-.17, 0, .40])
    at = lambda f, y, u: piv + ax[0] * f + up * u + [0, y, 0]
    a2 = math.radians(5)
    cu = np.array([[-math.sin(a2), 0, math.cos(a2)], [0, 1.0, 0], [math.cos(a2), 0, math.sin(a2)]])
    for i in range(n):
        y = -(A + W / 2 + i * (W + A))
        pad(s, (.075, y, .385), cu, (.150 * deep, W - .004, .50), m, .05, .045, .30)
        pad(s, at(0, y, h / 2), ax, (.115 * deep, W + .012, h), m, .075, .040, .30, .07)
        pad(s, at(.050, y, .17), ax, (.045, W - .09, .26), m, .06, .022, .30)           # 腰の当たり
        pad(s, at(0, y, h - .140), ax, (.126 * deep, .285, .300), "cover_white" if cls != "gran" else m, .012, .046)        # 枕
        pad(s, at(-.064 * deep, y, .33), ax, (.018, W - .08, .24), "seat_side", .02, .006)          # 背面のテーブル
        pad(s, at(-.066 * deep, y, .11), ax, (.022, W - .12, .13), "seat_arm", .02, .008)           # 網袋
        if cls == "gran":                                                               # 包み込む背もたれの殻と、足のせ
            pad(s, at(-.085, y, h * .47), ax, (.060, W + .13, h * .96), "shell_gran", .05, .025)
            pad(s, (.41, y, .27), np.array([UP, [0, 1, 0], [1, 0, 0]]), (.07, W - .06, .24), m, .04, .030)
        elif green:                                                                     # 前の席の足のせ
            tube(s, [(-.30, y - .15, .13), (-.30, y + .15, .13)], .022, "seat_side", 8)
    for i in range(n + 1):
        y = -(A / 2 + i * (W + A))
        end_ = i in (0, n)
        pad(s, (.055, y, .605), np.array([UP, [0, 1, 0], [1, 0, 0]]), (.044, A + (.014 if end_ else 0), .43), "seat_arm", .022, .018)
        if end_ or green:
            pad(s, (.02, y, .420), np.array([[0, 1.0, 0], [1, 0, 0], UP]), (A - .012, .40, .32), "seat_side", .06, .014)
        else:
            box(s, (-.10, y, .49), EYE, (.030, .013, .11), "seat_side", .004)
    L = A + n * (W + A)
    box(s, (.03, -L / 2, .275), EYE, (.17, L / 2 - .05, .030), "seat_side", .008)
    box(s, (.03, -L / 2, .13), EYE, (.12, .13, .13), "seat_side", .012)
    box(s, (.03, -L / 2, .018), EYE, (.24, .15, .014), "seat_side", .006)
    # 通路側の肩の黒い取っ手（後ろへ曲がった角のような形）[写真]
    c = -L + A + .050
    tube(s, [at(.004, c, h - .035), at(.002, c, h + .010), at(-.004, c - .002, h + .040), at(-.022, c - .006, h + .060), at(-.050, c - .012, h + .066)], np.array([.021, .019, .017, .014, .010]), "seat_side", 10)
    return s


def seat_row(sh, name):
    """1 列分の座席。原点 = 床の上・車体の中心、+X を向く。名前は seat_rows() のもの。末尾の数字 = 右側で減らす席数"""
    y, (m, n) = seat_y(sh), S.SEATS[S.CLS]
    cut = int(name.split("_")[1]) if "_" in name else 0
    out = Soup()
    for k, sd in ((m, 1), (n - cut, -1)):
        if not k:
            continue
        s = seat(k, S.CLS)
        s = s if sd > 0 else s.mirrored()
        s.P = [p + [0, sd * y, 0] for p in s.P]
        out.merge(s)
    return out


def seat_rows():
    """[(名前, d)]。公表の席数に合わせて、扉に近い列で席を減らす（車いすの場所）[どの席かは推]"""
    n, f = len(S.STYLE["rows"]), facing()
    cut = n * sum(S.SEATS[S.CLS]) - S.CAR["seats"]
    base = {"ord": "Seats", "green": "Green", "gran": "Gran"}[S.CLS]
    return [(base + (f"_{cut}" if cut and i == n - 1 else ""), d + (.10 * f if S.HEAD else .06)) for i, d in enumerate(rows())]


# ---- 運転台 ----------------------------------------------------------------------
def cab(sh, s):
    """計器盤、画面、ハンドル、運転席、後ろの壁の機器箱 [推]"""
    CAB, dz = S.CAB["shift"], S.CAB["dz"]                             # 部品の寸法は E2 系の運転台の座標で書いてあり、最後にずらす
    soup, s, Z_CAB = s, Soup(), 1.55
    X = lambda d: S.X_TIP - d - CAB
    half = lambda d, z, o: half_width(sh, d + CAB, z + dz, o)
    yd = .34                                                          # 運転席は左
    top = 2.385
    # 窓の下から計器盤へ続く覆い（外板の内側に沿う）
    d = np.concatenate([np.linspace(D_FRONT - CAB, 3.42, 9), [3.48, 3.52]])
    k = np.linspace(-1, 1, 25)
    P = np.empty((len(d), len(k), 3))
    for i, e in enumerate(d):
        o = outline(sh, e + CAB, .05) - [0, dz]
        z = top if i < len(d) - 2 else (top - .010, top - .055)[i - len(d) + 2]
        y = k * half(e, 2.20, .05)
        m = int(np.argmax(o[:, 0])) + 1
        P[i] = np.stack([np.full(len(k), X(e)), y, np.minimum(np.interp(np.abs(y), o[:m, 0], o[:m, 1]), z)], 1)
    N = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)))
    N *= np.sign(N[..., 2:].mean())
    i, j = [a.ravel() for a in np.mgrid[0:len(d) - 1, 0:len(k) - 1]]
    for t in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
        s.add(np.stack([P[i + u, j + v] for u, v in t], 1), np.stack([N[i + u, j + v] for u, v in t], 1), None, "desk_dark")
    edge = [np.array([(X(e), g * (half(e, z, .06) - .01), z) for g in (-1, 1)])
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
    box(s, (X(D_CAB - CAB) + .035, 0, 2.36), EYE, (.012, .30, .80), "desk", .006)
    box(s, (X(D_CAB - CAB) + .050, 0, 2.74), EYE, (.003, .15, .19), "gap", .001)
    for y in (-.82, .82):
        box(s, (X(D_CAB - CAB) + .20, y, 2.10), EYE, (.17, .40, .54), "desk", .012)
    s.P = [p + [0, 0, dz] for p in s.P]
    soup.merge(s)


def build(b):
    """1 両の内装（座席を除く）。b = 左の Builder"""
    sh, half, full = b.sh, Soup(), Soup()
    lining(b, half)
    rooms(sh, half, full)
    saloon(sh, half, full)
    if S.HEAD:
        cab(sh, full)
    return half.merge(half.mirrored()).merge(full)
