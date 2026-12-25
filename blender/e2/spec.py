"""E2 系新幹線 0 番台の寸法・位置・色と、編成の中身。

長さはすべてメートル。1 両ごとに寸法が違うので、use(号車, 塗装) で選ぶ。
  d  その車両の +X 側の端（先頭車では先端、中間車では連結面）からの距離。後ろ向きが正
  u  中間車の中心からの距離。東京方が正（u = 12.5 - d）
Blender の座標は x = X_TIP - d、y = 左が正、z = レール上面から。

編成は +X が東京方。左（y > 0）が海側、右が山側。長野・仙台方の先頭車だけは 180 度回して置くので、その車自身の左が山側になる。

  [公]   公表値
  [写真] 写真から復元した位置。先頭車は写真 11 枚の共通の解（photo.py）の曲面に、E223-9 の右側面と E224-9 の左側面を投影して読んだ。
         中間車は E225-9・E215-9 の山側を真横に直して読んだ
  [図]   鉄道模型の側面図・製品写真から読んだ（写真のない海側と J 編成の車両）
  [推]   資料がなく推定した値
出典は models/e2/REFERENCES.md。
"""

# ---- 全体 ----------------------------------------------------------------
WIDTH = 3.380                     # [公] 全幅
HEIGHT = 3.700                    # [公] 全高
GAUGE = 1.435                     # [公]
WHEEL_R = 0.430                   # [公] 車輪径 860 mm
WHEELBASE = 2.50                  # [公] 固定軸距
Z_FLOOR = 1.300                   # [公] 床の高さ（量産車）
END_GAP = .25                     # [写真] 車体の端から連結面まで。全周幌の半分

# ---- 塗装 ----------------------------------------------------------------
VARIANTS = {
    "n": dict(name="真紅レッドの帯・そよ風（N 編成）", unit="N3", stripe="red", emblem="breeze", train=("あさま", "501号", "長 野"), free=5),
    "j": dict(name="つつじピンクの帯・りんご（J 編成）", unit="J3", stripe="pink", emblem="apple", train=("やまびこ", "41号", "仙 台"), free=5),
}
WHITE = (234, 235, 230)           # 飛雲ホワイト
BLUE = (30, 37, 92)               # 紫苑ブルー
RED = (196, 24, 40)               # 真紅レッド
PINK = (214, 46, 122)             # つつじピンク
WALKWAY = (150, 153, 156)         # 屋根の灰色の帯
COVER = (150, 152, 150)           # パンタグラフのカバー

# ---- 編成 [公]。東京方（+X）から。kind は車体の種類で、同じ種類の車両は形を共有する --------------------------------
# panta = 東京方の端にパンタグラフ、cover = 長野方の端にカバーだけ、cable = 屋根の特高圧ケーブルが出る端（F = 東京方、R = 長野方）
_CAR = lambda form, kind, seats, **o: dict(form=form, kind=kind, seats=seats, **o)
CARS = {
    "n": {1: _CAR("E223-9", "e223", 55), 2: _CAR("E226-109", "e226", 100), 3: _CAR("E225-9", "e225", 85, cover=True), 4: _CAR("E226-209", "e226", 100, panta=True),
          5: _CAR("E225-409", "e225_400", 75, cover=True), 6: _CAR("E226-309", "e226", 100, panta=True), 7: _CAR("E215-9", "e215", 51), 8: _CAR("E224-9", "e224", 64)},
    "j": {1: _CAR("E223-3", "e223", 55), 2: _CAR("E226-103", "e226", 100), 3: _CAR("E225-3", "e225", 85, cover=True), 4: _CAR("E226-203", "e226", 100, panta=True),
          5: _CAR("E225-403", "e225_400", 75, cover=True), 6: _CAR("E226-303", "e226", 100, panta=True, cable="R"), 7: _CAR("E225-103", "e225_100", 85, cable="FR"),
          8: _CAR("E226-403", "e226_400", 100, cable="F"), 9: _CAR("E215-3", "e215", 51), 10: _CAR("E224-103", "e224_100", 64)},
}
KINDS = dict(e223="E223", e224="E224", e224_100="E224_100", e225="E225", e225_400="E225_400", e225_100="E225_100", e226="E226", e226_400="E226_400", e215="E215")

# ---- 前面窓 [写真]。外周は shape.json の式。中の区切りは正面図 (|y|, z) の線 ---------------------
RIM = .016                                                # 外周の黒いゴムの幅
BAR = ((0.0, 3.189, 3.129), (.61, 3.194, 3.121), (.95, 3.200, 3.118))      # 灯室の窓と下のガラスの間の桟: (|y|, 上縁 z, 下縁 z)
BAR_JOINT = (3.171, 3.147)                                # 桟の中の目地
PILLAR_TOP = (((.575, 3.385), (.605, 3.195)), ((.632, 3.372), (.660, 3.210)))              # 上段の柱: 内側・外側の縁 (|y|, z)
PILLAR_LOW = (((.608, 3.120), (.640, 2.700)), ((.695, 3.120), (.730, 2.700)))              # 下段の柱
GLASS_R = .018                                            # ガラスの角の丸み
LAMPS = [(.335, .180), (.112, .176)]                      # 前照灯の中心 |y| と幅
LAMP_Z, LAMP_H, LAMP_BACK = 3.252, .118, .055             # 中心の高さ・高さ・ガラス面からの奥まり
TAIL_Y = (.432, .463, .499, .535)                         # 尾灯の列の境。外側の 1 列は 1 段低い
TAIL_Z = (3.196, 3.335, 3.305)
UNIT_MARK = (-.475, 3.035, .265, .058)                    # 編成番号の札（右側のガラス）: y, z, 幅, 高さ
WIPER = dict(pivot=(2.546, .200), plate=(.105, .280), joint=(3.241, .580), tip=(3.614, .512), heel=(3.041, .592))        # [写真] (d, y)
COWL_LOW = [(2.699, 0.0), (2.760, .30), (2.914, .565), (3.108, .725), (3.343, .865)]        # 窓の下の化粧板の継ぎ目 (d, |y|)
COWL_TOP = [(4.182, 0.0), (4.264, .30), (4.427, .590)]    # 窓の上の継ぎ目

# ---- 側面の決まった大きさ [写真] ---------------------------------------------------------
CREW_DOOR = (7.058, 7.634, 1.352, 3.138, .070)            # 乗務員扉の開口
CREW_SLOT = (7.022, 7.695, 1.462, 2.622)                  # 握り棒の逃げ。開口の両脇を広げた範囲
CREW_DEEP = .037                                          # 扉板の奥まり
CREW_WIN = (7.166, 7.511, 2.383, 2.905, .072)             # 金枠の外側
CREW_KEY = (7.309, 7.389, 2.247, 2.328)
CREW_HANDLE = (7.440, 7.585, 2.130, 2.306)
CREW_RAIL_D = (7.049, 7.668)                              # 握り棒
CREW_DRIP = (7.027, 7.640, 3.158)
ROUND_MARK = (6.926, 1.372)                               # 小さな丸印
DOOR_Z = (1.346, 3.204)                                   # 客用扉（プラグドア）
DOOR_W, DOOR_WIDE = .736, 1.080                           # 普通の扉と、8 号車後ろ・グリーン車の広い扉
DOOR_WIN = (.376, 2.418, 3.009, .085)                     # 扉の窓: 幅、下端、上端、角の丸み
DRIP_Z = 3.239                                            # 水切り
WIN_PITCH = .980                                          # [公] 座席の間隔と同じ
WIN_W, WIN_Z, WIN_R = .700, (2.006, 2.674), .125
WIN_BIG = (1.600, .120)                                   # 大窓（J 編成の 7・8 号車）: 幅、角の丸み。中央に縦の桟 [図]
WIN_G = (.900, 1.160)                                     # グリーン車の窓の幅と間隔
DEST_W, DEST_Z = .540, (2.954, 3.122)                     # 行先表示器
LED_W, LED_Z = .222, (2.942, 3.031)                       # 座席種別の小さな表示器
CAR_NO_W, CAR_NO_Z, NOSMOKE_Z = .120, (2.993, 3.112), 3.072     # 号車札・禁煙マーク
COVER_Z = (1.382, 1.618)                                  # ボルト 4 本の点検ふた
CAR_MARK_Z = (1.338, 1.400)                               # 車号
SIDE_LAMP_Z = 3.148                                       # 車側灯

# ---- 屋根 ----------------------------------------------------------------------------------
# 左右 2 本の灰色の帯 [写真 100・102、図]。先頭車では、帯の始まりが黒い長方形になっている編成がある [写真 P01・P02・P03・P09・P10 の三角測量、±3 cm]
WALK_Y = (.39, .71)
WALK_D = 8.03                                             # 先頭車での帯の始まり
ROOF_PAD = (8.03, 9.15, .39, .71)                         # d0, d1, 内側と外側の |y|

# ---- 床下カバー [写真] ----------------------------------------------------------------------
GROOVE_LINE = [(.74, .664), (.98, .662), (1.29, .702), (1.83, .754), (2.65, .781), (3.36, .797), (4.00, .800)]          # 車体とスカートの継ぎ目（前方の細い線）
GROOVE_Z, STEP_Z = (.748, .796), (.960, 1.008)            # 車体とスカートのすき間。車端では一段上がる
GROOVE_D = 4.00                                           # 先頭車でのすき間の始まり
STEP = 1.73                                               # すき間の段の位置（連結面から）
LOUVER_Z = (.310, .645)                                   # 吸気口
FLANGE_Z = (.196, .246)                                   # スカート下端の、ボルトの並ぶ縁
# 先頭車の前の台車の切り欠き (d, z)。最初と最後の点から先は床の中心まで抜く。前縁は P02・P03 の三角測量
ARCH_NOSE = [(2.733, .218), (2.786, .369), (2.899, .483), (2.997, .545), (3.168, .582), (3.45, .588), (5.40, .583), (5.71, .557), (5.90, .485), (5.99, .400), (6.10, .310), (6.24, .245)]
# 車端の作り。外から見て左の端 L と右の端 R で違う。w = 車体の中心から右向きの距離 [写真 E225-9・E215-9]
ARCH = dict(L=[(-10.23, .245), (-10.21, .305), (-10.16, .400), (-10.09, .490), (-10.01, .545), (-9.82, .576), (-7.33, .576), (-7.18, .556), (-7.04, .505), (-6.89, .420), (-6.74, .335), (-6.60, .278), (-6.48, .245)],
            R=[(7.03, .245), (7.05, .275), (7.085, .325), (7.16, .430), (7.235, .505), (7.36, .555), (7.56, .576), (10.10, .576), (10.27, .540), (10.43, .455), (10.59, .350), (10.70, .280), (10.74, .245)])
HOLES = dict(L=[(-8.78, -8.49, .955, 1.005), (-8.14, -7.98, .850, 1.002)], R=[(8.15, 8.29, .850, 1.002), (8.65, 8.94, .955, 1.005)])           # 小さな角穴
LID = (11.50, 11.99, .815)                                # 右の端の、段の中のふた: w0, w1, 上端
HOLES_NOSE = [(4.250, 4.540, .960, 1.015), (4.885, 5.020, .856, 1.012), (7.280, 7.470, .885, .990), (7.262, 7.445, .360, .460)]                 # 先頭部 (d)

# 車種ごとの継ぎ目と吸気口。M = 山側、S = 海側。中間車は w、先頭車は d
SKIRT = {
    "e225": dict(M=dict(seams=[-5.07, -3.54, -2.08, -.60, .87, 2.33, 3.80, 5.26], louvers=[(-6.47, -5.12), (-.53, .84), (2.45, 3.63), (5.47, 6.66)]),       # [写真]
                 S=dict(seams=[-5.08, -3.55, -2.08, -1.26, .23, 1.70, 3.80, 5.29, 6.76], louvers=[(-6.47, -5.12), (-3.38, -2.36), (-.98, -.09), (.50, 1.40)])),    # [図]
    "e226": dict(M=dict(seams=[-5.07, -3.60, -2.09, -.60, .90, 2.37, 4.28, 5.23], louvers=[(-6.47, -5.12), (-2.02, -.67), (0.0, .82), (5.40, 6.59)]),        # [図]、右端の吸気口は E225 と同じ [推]
                 S=dict(seams=[-5.05, -3.56, -2.09, 0.0, .84, 2.32, 3.81, 5.30, 6.77], louvers=[(-6.47, -5.12), (-.93, -.25), (1.08, 1.98), (2.58, 3.50)])),        # [図]
    "e223": dict(M=dict(seams=[6.32, 7.94, 9.30, 10.91, 12.43, 13.96, 15.44, 16.97, 18.36, 19.90], louvers=[(8.10, 9.28), (18.45, 19.73)]),                    # [写真]
                 S=dict(seams=[6.32, 7.80, 9.80, 10.78, 12.30, 13.81, 15.34, 16.88, 18.36, 19.85], louvers=[(8.36, 9.68)], panels=[(10.78 + 1.52 * i + .075 + .49 * j, .36) for i in range(3) for j in range(3)])),    # [図] 9 枚並ぶふた
    "e224": dict(M=dict(seams=[6.34, 7.95, 9.84, 11.32, 12.81, 14.31, 15.81, 17.32, 18.53], louvers=[(8.36, 9.68), (18.65, 19.80)]),                           # [写真]
                 S=dict(seams=[6.34, 7.75, 9.97, 11.00, 12.15, 13.33, 14.50, 15.69, 16.87, 18.05, 19.80], louvers=[(8.40, 9.72), (18.27, 19.62)])),             # [図]
}

# ---- 排障器（スノープラウ）[写真 5 枚]。カバーの下縁のすぐ内側から、V 字に前へ張り出す板 (d, |y|, z) ---------
PLOW_TOP = [(.695, .000, .541), (.826, .22, .500), (1.010, .45, .455), (1.276, .70, .420), (1.560, .93, .385), (1.843, 1.12, .330), (2.065, 1.24, .265)]
PLOW_LOW = [(.581, .000, .204), (.785, .22, .204), (1.062, .47, .203), (1.399, .76, .202), (1.703, .98, .201), (1.965, 1.16, .200), (2.145, 1.255, .200)]
PLOW_PLATE = ((.475, .400), (.815, .395), (.545, .118), (.805, .118))      # ボルト板の四隅 (|y|, z): 内上, 外上, 内下, 外下
PLOW_BOLT_Z = .285
MOUTH = [(.564, .000, .598), (.621, .40, .575), (.744, .72, .540), (.960, .92, .505), (1.286, 1.10, .455), (1.560, 1.18, .390), (1.742, 1.215, .310)]     # カバー下縁の口 (d, |y|, z)
FOOT = [(1.833, .245), (1.924, .212), (2.096, .198), (2.348, .196), (2.599, .199), (2.733, .218)]            # 口の後ろの端から台車の開口までの、スカートの下端 (d, z)

# ---- エンブレム [写真]。図柄の座標 (s, z) を、外から見て右へ k s、z = z0 + k (z - 2.6) に置く。box = 画像の範囲 (s0, s1, z0, z1) ----------
EMBLEM = dict(breeze=dict(k=.950, z0=2.555, box=(-1.995, .185, 2.000, 3.480)), apple=dict(k=1.0, z0=2.570, box=(-1.100, .870, 2.045, 3.3825)))

# ---- 屋根上の機器 [写真 060・100、図]。連結面からの距離 ------------------------------------------------
PC_Y, PC_EDGE, PC_WALL = 1.33, .16, .07                   # カバーの外面の半幅、上の縁の丸み、側壁の板の厚み
PC_TOP, PC_CREASE = 4.53, 2.06                            # 上端の高さと、段の下の折れ目の位置
PC_SLOPE = [(2.06, 4.195), (2.75, 4.12), (3.25, 4.005), (3.73, 3.87), (4.30, 3.70), (4.62, 3.585), (4.95, 3.455)]        # 段から屋根へ下りる坂 (s, z)
PC_FLAT, PC_START, PC_FLANGE = 1.60, .12, 3.60            # 側壁の上端が平らな範囲、カバーの端、取り付け金具の終わり
PC_SHIFT = 2.70                                           # パンタグラフ側のカバーは、この分だけ長い
PANTA = 1.50                                              # パンタグラフの中心
Z_BOW = 5.09                                              # すり板の上面（駅で上げている写真 060・100 の高さ）

HEAD_LEN, CAR_LEN = 25.70, 25.00                          # [公] 先頭車と中間車の全長（貫通幌を含む）
N_WIN = {"e223": 11, "e224": 13, "e225": 17, "e225_400": 15, "e226": 20, "e215": 13}             # [公] 普通車は座席の列数と同じ
WIN_1 = 10.220                                            # 先頭車の 1 枚目の窓の中心 (d)


def _rect(c, w, z, r):
    return (c - w / 2, c + w / 2, *z, r)


def _door(c, w=DOOR_W, slide=False):
    """客用扉。slide = 額縁のある引き戸（J 編成の 7・8 号車）[図]"""
    return dict(c=c, w=w, box=_rect(c, w, DOOR_Z, .070), win=_rect(c, DOOR_WIN[0], DOOR_WIN[1:3], DOOR_WIN[3]), leaf=.018 if slide else 0.0, frame=.050 if slide else 0.0)


def _head(kind):
    """先頭車の側面。E223 と E224 で後ろの扉と表示器の位置が違う"""
    first = kind == "e223"
    n = N_WIN[kind]
    wins = [WIN_1 + WIN_PITCH * i for i in range(n)]
    front, rear = _door(8.839), _door(21.710) if first else _door(23.505, DOOR_WIDE)
    dest, led = (wins[-1] - .03, wins[0] - .025) if first else (wins[0] - .03, wins[-1] + 0.0)
    return dict(windows=[(c, WIN_W, False) for c in wins], doors=[front, rear], dest=[dest], leds=[led], bars=True,
                plates=[(front["box"][1], 1), (rear["box"][0], -1)], covers=[(7.77, 8.175)] + ([(22.43, 22.84)] if first else [(24.42, 24.70), (24.87, 25.16)]),
                lamp=dict(M=12.94 if first else 13.39, S=12.94 if first else 13.39), mark=9.866, mark_w=.493,
                rows=[c + .10 for c in wins], saloon=(9.57, wins[-1] + .77), partitions=[] if first else [])


def _middle(kind):
    """中間車の側面。u で書いて d に直す"""
    big = kind in ("e225_100", "e226_400")
    base = {"e225_100": "e225", "e226_400": "e226"}.get(kind, kind)
    n = N_WIN[base]
    d = lambda u: CAR_LEN / 2 - u
    if base == "e215":
        w, p = WIN_G
        us = [-5.09 + p * i for i in range(n)]                        # 長野方の端の窓から
        door = _door(d(-7.108), DOOR_WIDE)
        return dict(windows=[(d(u), w, False) for u in us], doors=[door], dest=[d(-5.085)], leds=[], plates=[(door["box"][1], 1)], covers=[(d(-8.31), d(-8.64)), (d(-7.86), d(-8.18))],
                    lamp=dict(M=d(1.0), S=d(1.0)), mark=d(-5.42), mark_w=.33, clover=d(-6.08), crew=_rect(d(10.565), .63, (2.080, 2.755), .080),
                    small=_rect(d(-9.875), .69, (2.012, 2.680), .100), rows=[d(u) for u in us], saloon=(d(9.62), d(-5.87)))
    first = {"e225": -6.850, "e225_400": -6.850, "e226": -9.800}[base]          # 長野方の端の窓
    us = [first + WIN_PITCH * i for i in range(n)]
    t, r = {"e225": (10.190, -8.525), "e225_400": (8.215, -8.525), "e226": (10.505, -11.755)}[base]        # 扉: 東京方、長野方
    doors = [_door(d(t), slide=big), _door(d(r), slide=big)]
    f = doors[0]["frame"]
    wins = [(d(u), WIN_W, False) for u in us]
    if big:                                                           # 2 列に 1 枚の大窓。端数は長野方の 1 枚だけ小さい
        wins = [(d(us[0]), WIN_W, False)] * (n % 2) + [(d(.5 * (us[i] + us[i + 1])), WIN_BIG[0], True) for i in range(n % 2, n - 1, 2)]
    gap = {"e225": ((10.82, 11.23), (-9.61, -9.21)), "e225_400": ((8.85, 9.26), (-9.61, -9.21)), "e226": ((11.16, 11.58), (-11.09, -10.68))}[base]
    return dict(windows=wins, doors=doors, dest=[d(us[0] - .01)], leds=[d(us[-1] - .015)], plates=[(doors[0]["box"][1] + f, 1), (doors[1]["box"][0] - f, -1)],
                covers=[(d(b), d(a)) for a, b in gap], lamp=dict(M=d(.17), S=d(.17)), mark=d(us[0] - .34), mark_w=.33, rows=[d(u) for u in us], saloon=(d(us[-1] + .63), d(us[0] - .86)))


def use(no, variant=None):
    """以後の寸法を、その号車のものにする"""
    global NO, VARIANT, CAR, KIND, BASE, HEAD, FIRST, GREEN, POWER, LENGTH, X_TIP, D0, D_END, BOGIE_D, STYLE, SIDES, WINDOWS, SEAT_PITCH, SEAT_ROWS, SEATS
    VARIANT = variant or VARIANT
    NO, CAR = no, CARS[VARIANT][no]
    KIND = CAR["kind"]
    BASE = {"e224_100": "e224", "e225_100": "e225", "e225_400": "e225", "e226_400": "e226"}.get(KIND, KIND)
    HEAD, FIRST, GREEN = BASE in ("e223", "e224"), BASE == "e223", BASE == "e215"
    POWER = not HEAD                                      # [公] 先頭車はモーターのない車
    LENGTH = HEAD_LEN if HEAD else CAR_LEN
    X_TIP = LENGTH / 2                                    # 車の中心が x = 0
    D0, D_END = 0.0 if HEAD else END_GAP, LENGTH - END_GAP
    BOGIE_D = (4.45 if HEAD else 3.75, LENGTH - 3.75)     # [公] 台車中心。中心間 17.5 m、連結面から 3.75 m
    STYLE = _head(BASE) if HEAD else _middle(KIND)
    SEAT_PITCH, SEAT_ROWS = (1.160, 13) if GREEN else (WIN_PITCH, len(STYLE["rows"]))
    WINDOWS = [_rect(c, w, WIN_Z, WIN_BIG[1] if big else WIN_R) + (big,) for c, w, big in STYLE["windows"]]
    SIDES = {s: _side(s) for s in "LR"}


def sea(side):
    """車両自身の左 L・右 R が、海側かどうか。長野・仙台方の先頭車は回して置くので逆になる"""
    return (side == "L") != (HEAD and not FIRST)


def D(side, w):
    """外から見て中心から右へ w の位置を、その車両の d に直す（先頭車では後ろの半分だけで使う）"""
    return LENGTH - CAR_LEN / 2 + (w if side == "L" else -w)


def _side(side):
    """左右で違うもの: 吸気口、継ぎ目、角穴、台車の切り欠き、小窓、マーク"""
    where = "S" if sea(side) else "M"
    k = SKIRT["e225" if GREEN else BASE][where]
    span = lambda a, b: tuple(sorted((D(side, a), D(side, b))))
    rear, front = ("R", "L") if side == "L" else ("L", "R")          # 外から見て、その車の後ろの端はどちら側か
    ends = [rear] if HEAD else [front, rear]
    arches = [ARCH_NOSE] if HEAD else []
    holes = list(HOLES_NOSE) if HEAD else []
    for e in ends:
        a = [(D(side, w), z) for w, z in ARCH[e]]
        arches.append(a if a[0][0] < a[-1][0] else a[::-1])
        holes += [(*span(a_, b), z0, z1) for a_, b, z0, z1 in HOLES[e]]
    conv = (lambda w: w) if HEAD else (lambda w: D(side, w))
    louvers = [tuple(sorted((conv(a), conv(b)))) for a, b in k["louvers"]]
    seams = sorted(conv(a) for a in k["seams"])
    steps = [LENGTH - STEP] if HEAD else [STEP, LENGTH - STEP]
    lids = [(*span(*LID[:2]), LID[2], e == rear) for e in ends if e == "R"]
    small = [dict(box=STYLE["crew"], metal=True)] if GREEN else []
    if GREEN and where == "M":
        small.append(dict(box=STYLE["small"], metal=False))
    return dict(sea=where == "S", louvers=louvers, seams=seams, holes=holes, arches=arches, steps=steps, lids=lids, panels=k.get("panels", []), small=small, emblem=_emblem(side))


def _emblem(side):
    """エンブレムの基準点 s = 0 の d。付いていない側は None。
    そよ風は 1・7 号車の両側 [写真 051・102・057]。りんごは 1・9 号車の山側だけ [写真 155・195、J74 編成]、9 号車の海側は [推]"""
    breeze = VARIANTS[VARIANT]["emblem"] == "breeze"
    if FIRST:
        return ((22.57 if side == "R" else 24.29) if breeze else (23.12 if side == "R" else None))
    if GREEN:
        u = -10.24 if breeze else -11.13
        return CAR_LEN / 2 - u if side == "R" else (CAR_LEN / 2 + 8.53 + 1.68 if breeze else None)
    return None


VARIANT = "n"
use(1)
