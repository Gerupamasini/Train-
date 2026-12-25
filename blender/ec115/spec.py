"""国鉄 115 系 1000 番台（JR 東日本 新潟車両センター N 編成、3 両）の寸法・位置・塗り分け。

単位は m。1 両の座標は、+X が前、+Y が左、Z = 0 がレール上面、車体の中心が x = 0。
部品の前後の位置は「前の連結面からの距離」d（0〜20）で書く。x = 10 - d。
塗り分けは、展開面 (p, z) の多角形で書く。p は前面の中心からの距離で、側面では p = d + P0。

出どころ: 公表値（全長・全幅・台車中心間など）のほかは、写真から計測した
（models/ec115/REFERENCES.md）。
"""
VARIANTS = {   # 塗装: (名前, 編成番号, 車番 (クモハ, モハ, クハ), 前面の幌)
    "niigata1": dict(label="1次新潟色", unit="N37", cars=("115-1006", "114-1011", "115-1006"), hood=False),
    "niigata2": dict(label="2次新潟色", unit="N35", cars=("115-1068", "114-1164", "115-1211"), hood=True),
    "niigata3": dict(label="3次新潟色", unit="N34", cars=("115-1008", "114-1013", "115-1008"), hood=False),
    "natsukashi": dict(label="懐かしの新潟色", unit="N40", cars=("115-1079", "114-1185", "115-1227"), hood=True),
}
CARS = ("Mc", "M", "T")                                    # 新潟方からクモハ・モハ・クハ
FORM = {"Mc": "クモハ", "M": "モハ", "T": "クハ"}
LENGTH, BODY_END = 20.0, 0.25                              # 連結面間、連結面から妻面まで

# ---- 断面 -----------------------------------------------------------------------
HALF, HALF_LOW = 1.45, 1.385                               # 側板の半幅、裾の半幅
Z_BOT, Z_TUCK, Z_TOP = 1.025, 1.85, 3.654                  # 裾、裾絞りの始まり、屋根の上端
R_ROOF, R_SHOULDER = 5.0, 0.20
Z_GUTTER, Z_FLOOR = 3.335, 1.225
Z_IN = 3.18                                                # 内張りの上端（ここから天井）

# ---- 前面 -----------------------------------------------------------------------
FACE, BOW = 0.30, 0.03                                     # 連結面から前面まで、前面の丸み
CORNER_Y, CORNER_X = 0.30, 0.36                            # 隅柱の丸み（左右、前後）
SETBACK = [(1.0, 0.0), (3.19, 0.0), (3.28, .012), (3.36, .042), (3.44, .095), (3.50, .155), (3.56, .255), (3.61, .40), (3.64, .60), (3.654, .95)]
U1 = HALF - CORNER_Y                                       # p のうち、平らな前面の幅
U2 = U1 + 0.52                                             # 隅柱の丸みの終わり
P0 = U2 - (FACE + BOW + CORNER_X)                          # 側面での p - d
D_BLEND = 2.6                                              # ここより後ろは p = d + P0

FW = (0.49, 0.70 + P0, 2.555, 3.14)                        # 前面窓: p の範囲、z の範囲
FW_POST = (1.250, 1.284)
FDOOR = dict(half=.488, z0=1.18, z1=3.248, proud=.075)     # 貫通扉の額縁
FLEAF = dict(half=.418, z0=1.235, z1=3.163)                # 貫通扉
FDOOR_WIN = (-.372, .372, 2.524, 3.120)
ROUTE = dict(half=.40, z0=3.252, z1=3.606, glass=(.34, 3.291, 3.541))
HEADLIGHT, TAILLIGHT, HORN = (1.020, 2.170), (1.018, 1.632), (0.648, 2.170)

# ---- 側面 -----------------------------------------------------------------------
DOORS = (3.78, 10.0, 16.22)                                # 客用扉の中心
DOOR = (0.65, 1.235, 3.10)                                 # 半幅、下端、上端
DOOR_WIN = (0.130, 0.520, 2.10, 2.93, .085)                # 扉の窓: 中心からの範囲、高さ、角の丸み
Z_WIN = (2.058, 2.913)                                     # ユニット窓のガラスの見える範囲
Z_POCKET = (2.10, 2.91)
_U = [6.145, 7.635, 12.365, 13.855]                        # 扉の間の 2 連窓（中心）
_P = [d + s * 1.2175 for d in DOORS for s in (-1, 1)]      # 戸袋窓（中心）
UNIT_W, POCKET_W, SMALL_W, NARROW_W = 1.10, .655, .60, .40


def side(car, s):
    """1 両の片側の窓割り。s = "L" か "R"（その車両の進行方向に向かって）。
    unit = [(中心, 幅)], pocket = [(中心, 幅)], crew = (前, 後) 乗務員扉, louver = [(前, 後, 筋の有無)]"""
    o = dict(unit=[(d, UNIT_W) for d in _U], pocket=[], crew=None, cabwin=None, louver=[], dest=18.52, wc=None)
    if car == "M":
        o["unit"] += [(1.40, UNIT_W), (18.60, UNIT_W)]
        o["pocket"] = [(d, POCKET_W) for d in _P]
        o["louver"] = [(19.20, 19.66)] if s == "L" else [(.34, .80)]
        return o
    o["crew"] = (1.36, 1.92) if s == "L" else (.82, 1.38)
    if s == "L":
        o["cabwin"] = (.85, 1.16)
    if car == "Mc":
        o["unit"] += [(18.60, UNIT_W)]
        o["pocket"] = [(d, POCKET_W) for d in _P]
        o["louver"] = [(19.20, 19.66)] if s == "L" else [(1.62, 2.10)]
        return o
    o["pocket"] = [(d, POCKET_W) for d in _P[1:-1]] + [(2.635, NARROW_W), (17.365, NARROW_W)]
    o["unit"] += [(17.90, SMALL_W)] + ([(1.93, SMALL_W)] if s == "R" else [])
    o["dest"], o["wc"] = 19.05, (18.84, 19.26, 2.67, 2.91)
    return o


DEST = (.62, 3.030, 3.275)                                 # 側面の行先表示: 幅、下端、上端

# ---- 台車 -----------------------------------------------------------------------
GAUGE, WHEELBASE, BOGIES = 1.067, 2.10, (3.0, 17.0)
WHEEL_R = {"DT21": .455, "TR62": .430}

# ---- 塗り分け -------------------------------------------------------------------
W1, W2, W3 = (240, 240, 233), (234, 234, 224), (229, 231, 231)
COLORS = {   # 塗装ごとの色（sRGB）
    "niigata1": dict(base=W1, blue=(26, 62, 146), red=(206, 34, 40), skirt=(66, 69, 78)),
    "niigata2": dict(base=W2, leaf=(66, 170, 58), deep=(36, 84, 70)),
    "niigata3": dict(base=W3, sky=(158, 203, 230), blue=(50, 80, 186)),
    "natsukashi": dict(base=(229, 178, 58), red=(142, 28, 50)),
}


def _band(role, a, b, z0, z1, sa=0.0, sb=0.0):
    """帯: 下端の範囲 a〜b、上端では a + sa 〜 b + sb"""
    return role, [(a, z0), (b, z0), (b + sb, z1), (a + sa, z1)]


def zones(variant, car, s):
    """[(色の役割, 多角形 [(p, z)])]。あとの物が上に重なる"""
    E, z = P0 + LENGTH, []
    head = car != "M"
    c0, c1 = side(car, s)["crew"] or (0, 0)
    c0, c1 = c0 + P0, c1 + P0
    D = lambda d: d + P0
    if variant == "niigata2":
        t0, t1 = (3.130, 3.269), (1.025, 1.138)
        hi, lo = 1.944, 1.538
        if not head:
            return [_band("leaf", 0, E, *t0), _band("leaf", 0, E, *t1), _band("leaf", 0, E, lo + .139, hi), _band("deep", 0, E, lo, lo + .113)]
        z += [_band("deep", 0, c1 + .02, *t0, sb=.10), _band("leaf", c1 + .18, E, *t0, sa=.10)]
        z += [_band("deep", 0, c1 + .13, *t1, sb=-.10), _band("leaf", c1 + .29, E, *t1, sa=-.10)]
        m, k = D(6.89) + .10, -.22                          # 段違いの所（N の意匠）: 下端の位置、上端までの傾き
        z += [_band("leaf", 0, m - .145, lo, hi - .139, sb=k * .66), _band("leaf", m + .145 + k * .34, E, lo + .139, hi, sa=k * .66)]
        z += [_band("deep", 0, m + k * .8, hi - .113, hi, sb=k * .2), _band("deep", m, E, lo, lo + .113), _band("deep", m - .115, m + .115, lo, hi, k, k)]
        return z
    if variant == "niigata3":
        sky, b1, b2, b3 = (2.149, 2.438), (1.879, 2.024), (1.568, 1.821), (1.025, 1.535)
        if not head:
            return [_band("sky", 0, E, *sky)] + [_band("blue", 0, E, *q) for q in (b1, b2, b3)]
        f = lambda z: D(4.27) + (z - 1.025) * .967           # 前の斜めの切れ目
        r = lambda z: D(13.65) + (z - 1.025) * 1.068         # 後ろの斜めの切れ目
        z += [_band("sky", 0, D(5.44), *sky), _band("sky", D(14.42), E, *sky), _band("blue", 0, E, *b1)]
        for a, b in (b2, b3):
            z += [_band("blue", 0, f(a), a, b, sb=f(b) - f(a)), _band("blue", r(a), E, a, b, sa=r(b) - r(a))]
        z.append(_band("sky", f(1.025), r(1.025), 1.025, 1.555, f(1.555) - f(1.025), r(1.555) - r(1.025)))
        return z
    if variant == "niigata1":
        win, line, foot = (2.0, 2.97), (1.700, 1.765), (1.025, 1.125)
        if not head:
            return [_band("blue", 0, E, *win), _band("red", 0, E, *line), _band("skirt", 0, E, *foot)]
        a0, a1 = max(D(.74), c0 - .50), max(D(.78), c0 - .06)
        z.append(("blue", [(0, 2.36), (a0, 2.36), (a1, 1.80), (c1 + .08, 1.80), (c1 + .46, 2.0), (E, 2.0), (E, 2.97), (c1 + .22, 2.97), (c1 + .14, 3.26), (0, 3.26)]))
        z += [_band("blue", 1.02, a1, 2.18, 2.29), _band("blue", 1.0, a1, 1.99, 2.09), _band("blue", .50, a1 + .1, 1.80, 1.91, sa=.10)]
        z += [_band("red", .490, c1 + .06, 1.446, 1.517, sb=.08), _band("red", c1 + .72, E, *line, sa=.05)]
        for a, b in ((.11, .235), (.275, .375), (.415, .68)):
            z.append(_band("red", c1 + a, c1 + b, 1.446, 1.765, sa=.32, sb=.32))
        z += [_band("skirt", D(.76), E, *foot), _band("blue", 1.13, D(.76), 1.025, 1.15, sa=.10)]
        return z
    top = _band("red", 0, E, 3.27, 3.70)
    if not head:
        return [top, _band("red", 0, E, 1.0, 1.80)]
    import math
    arc = [(.69 - .16 * math.sin(math.radians(a)), 1.64 + .16 * math.cos(math.radians(a))) for a in range(0, 91, 15)]
    return [top, ("red", [(E, 1.80)] + arc + [(.53, 1.0), (E, 1.0)])]


ROOF_EDGE = [(P0 + 1.10, 3.335), (P0 + 1.06, 3.40), (P0 + .95, 3.49), (P0 + .62, 3.57), (P0 + .10, 3.615), (.70, 3.632), (0, 3.638)]     # 屋根の灰色の前の端
