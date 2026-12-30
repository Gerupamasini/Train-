"""E5 系新幹線（量産車・U 編成 10 両）の寸法・位置・色と、編成の中身。

長さはすべてメートル。1 両ごとに寸法が違うので、use(号車) で選ぶ（計算は cars.py）。
  d  その車両の +X 側の端（先頭車では先端、中間車では連結面）からの距離。後ろ向きが正
Blender の座標は x = X_TIP - d、y = 左が正、z = レール上面から。
編成は +X が東京方（1 号車）。新青森方の先頭車（10 号車）は 180 度回して置く。

  [公]   公表値
  [写真] 写真から復元した位置。先頭車は写真 7 枚の共通の解（photo.py）の曲面に、写真の点を投影して読んだ
  [推]   資料がなく推定した値
出典は models/e5/REFERENCES.md。
"""
import cars

ID, NAME, SERIES = "e5", "E5", "E5 系"

# ---- 全体 ----------------------------------------------------------------
WIDTH = 3.350                     # [公] 全幅
HEIGHT = 3.650                    # [公] 全高
GAUGE = 1.435                     # [公]
WHEEL_R = 0.430                   # [公] 車輪径 860 mm
WHEELBASE = 2.50                  # [公]
BOGIE_CC = 17.50                  # [公] 台車中心間
Z_FLOOR = 1.300                   # [推]
END_GAP = .25                     # [推] 車体の端から連結面まで。全周幌の半分
HEAD_LEN, CAR_LEN = 26.50, 25.00  # [公]
Z_WIDE = 1.20                     # 全幅を測る高さ
BOGIE = {False: "TR7008", True: "DT209"}       # [公]
YAW_Y = 1.40                      # ヨーダンパの位置（半幅）[推]

# ---- 塗装 ----------------------------------------------------------------
VARIANTS = {"u": dict(name="常盤グリーン・はやてピンク（U 編成）", unit="U 3", train=("はやぶさ", "5号", "新青森"), reserved=True)}
DEFAULT = "u"
PAINTS = {"white": (233, 235, 234), "green": (0, 122, 108), "pink": (222, 44, 132)}        # 飛雲ホワイト、常盤グリーン、はやてピンク [写真から決めた画面の色]
HOOD = "green"                    # 全周幌の色 [写真]
SEAT_COLOURS = {"seat_a": ((92, 94, 98), (128, 130, 134), (70, 72, 78)), "seat_g": ((86, 66, 52), (120, 96, 74), (66, 50, 42)), "seat_x": ((206, 190, 164), (222, 208, 186), (190, 172, 146))}

# ---- 塗り分け -------------------------------------------------------------
# 白の上端 BL と、帯の上端 BU は shape.json の線（写真から解いたもの）。帯は BAND_D から始まる
BAND_D = 4.75


def zones(line, d, v):
    """塗装の名前を決める。line(名前) = その位置での境目の v（大きいほど下）、d, v = 三角形の重心"""
    import numpy as np
    out = np.full(len(d), "green", dtype=object)
    out[(v > line("BU")) & ((d > BAND_D) | (not HEAD))] = "pink"
    out[v > line("BL")] = "white"
    return out


def borders():
    """境目の線 {名前: [(d, y または None, z)] }。中間車は先頭車の後ろの端の高さが続く"""
    import numpy as np
    import hull
    L = hull.shape()["lines"]
    if not HEAD:
        return {n: [(D0, None, L[n]["v"][-1]), (D_END, None, L[n]["v"][-1])] for n in ("BL", "BU")}
    from scipy.interpolate import PchipInterpolator
    end = hull.shape()["end"]
    out = {}
    for n, a in (("BL", 0.0), ("BU", BAND_D)):
        f = PchipInterpolator(L[n]["k"], L[n]["v"])
        d = np.concatenate([a + np.linspace(0, 1, 60)[:-1] ** 2 * (max(a, .8) + (.4 if a else 0) - a), np.arange(max(a, .8) + (.4 if a else 0), end, .06), [end, D_END]])
        z = f(np.clip(d, L[n]["k"][0], L[n]["k"][-1]))
        if n == "BU":                                      # 帯の先は、白の上端にぴったり付く点で終わる
            g = PchipInterpolator(L["BL"]["k"], L["BL"]["v"])(np.clip(d, 0, L["BL"]["k"][-1]))
            z = np.maximum(z, g + .001)
            t = np.clip((d - a) / .55, 0, 1)
            z = g + (z - g) * t * (2 - t)
        out[n] = [(p, None, q) for p, q in zip(d, z)]
    return out


# ---- 前面窓 [写真]。外周は shape.json の W。中の窓は正面図 (|y|, z) の点。外側の黒い部分も同じ 1 枚のガラス ---------------
RIM = .012
FRONT_GLASS = [(0, 2.446), (.40, 2.452), (.54, 2.480), (.605, 2.560), (.610, 2.800), (.560, 2.862), (0, 2.882)]
LAMP_GLASS = [(0, 2.904), (.50, 2.900), (.545, 2.935), (.500, 3.000), (.38, 3.052), (.20, 3.080), (0, 3.088)]
SIDE_GLASS = [(.640, 2.930), (.668, 2.730), (.690, 2.500), (.98, 2.470), (.98, 2.950)]     # 外側は外周に沿わせる
SIDE_INSET = .035
GLASS_R = .030
LAMPS = [(.078, 2.978), (.235, 2.974)]                    # 前照灯の中心 (|y|, z)。4 灯が横に並ぶ
LAMP_R, LAMP_BACK = .058, .060
TAILS = [(.405, 2.966, .095, .034)]                       # 尾灯 (|y|, z, 幅, 高さ)。前照灯と同じ列の両端
UNIT_MARK = (-.440, 2.822, .210, .042)                    # 編成番号（向かって左の上）: y, z, 幅, 高さ
WIPERS = dict(pivot=(6.12, .535), tip=(7.12, .530), side=(1, -1))       # (d, |y|)
HEADLIGHT = None

# ---- 側面 [写真 U3・U2・U13] ----------------------------------------------------
DOOR_Z, DOOR_R, DOOR_LEAF, DOOR_FRAME = (1.335, 3.215), .045, .050, .030
DOOR_WIN = (.360, 2.440, 3.020, .110)                     # 扉の窓 [写真 J1]
CREW_DOOR = (12.97, 13.63, 1.370, 3.060, .060)
CREW_WIN = (13.13, 13.47, 2.410, 2.980, .070)
CREW_STEP = None
CREW_SLOTS = [(12.835, 12.890, 1.560, 2.740), (13.705, 13.760, 1.560, 2.740)]
DRIP = .035
PITCH, PITCH_GREEN = 1.040, 1.160                         # [公] 座席の間隔
WIN_W, WIN_GREEN, WIN_Z, WIN_R = .440, .600, (2.150, 2.615), .105       # 高さは写真、幅は [写真 ±3 cm]
DEST_W, DEST_Z = .560, (2.965, 3.165)
LED_W, LED_Z = .210, (3.020, 3.125)
CAR_NO_W, CAR_NO_Z, NOSMOKE_Z = .130, (3.000, 3.130), 3.068
COVER_Z = (1.330, 1.590)
CAR_MARK_Z = (1.560, 1.625)
SIDE_LAMP_Z = 3.145
LOGO_Z = (2.395, 3.120)                                   # はやぶさのシンボルマーク

# ---- 床下カバー [写真、割り付けは推] ---------------------------------------------------
GROOVE_D, GROOVE_Z = 3.62, (.918, .932)
LOUVER_Z = (.340, .720)
BOTTOM_Z = .235
FLANGE_Z = (.196, .240)
HOOD_Z = (.990, 3.220)
PLOW = dict(d=(1.20, 2.95), y=1.16, z=(.190, .440))       # 排障器 [写真 M4・G1・F1。厚みと奥は推]


def plow_d(y):
    """排障器の前の面の d（下端）。中央がいちばん前の、浅い V 字"""
    (a, b), w = PLOW["d"], PLOW["y"]
    return a + (b - a) * (abs(y) / w) ** 1.25


# ---- 屋根上 -----------------------------------------------------------------------
Z_ROOF = 3.650
PANEL = dict(y=1.32, base=(1.10, 6.70), top=(2.20, 5.60), z=4.490)         # パンタグラフ脇の防音板: 半幅、下辺・上辺の範囲（連結面から）、上端 [写真で形、寸法は推]
PANEL_COLOUR = (150, 154, 152)          # [写真]
PANTA = 3.90                                              # パンタグラフの中心（連結面から）[推]
Z_BOW = 5.000                                             # 上げたときのすり板 [推]
RAISED = (3,)                                             # 上げている号車。もう 1 台は畳む

# ---- 運転台・室内 --------------------------------------------------------------------
CAB = dict(shift=3.05, dz=-.27, front=5.55, back=10.40, crew=13.92)        # E2 系の運転台を後ろと下へずらす量、内張りの前端、運転室の後ろの壁、乗務員室の後ろの壁 [推]
SEATS = {"ord": (3, 2), "green": (2, 2), "gran": (2, 1)}

# ---- 編成 [公]。東京方（+X）から。席数は登場時 -------------------------------------------------
SET = 3
_C = lambda form, kind, seats, **o: dict(form=f"{form}-{o.pop('n', 0) + SET}", kind=kind, seats=seats, **o)
CARS = {"u": {1: _C("E523", "e523", 29), 2: _C("E526", "e526", 100, n=100), 3: _C("E525", "e525", 85, panta="R"), 4: _C("E526", "e526", 100, n=200), 5: _C("E525", "e525_400", 59, n=400),
              6: _C("E526", "e526", 100, n=300), 7: _C("E525", "e525", 85, n=100, panta="R"), 8: _C("E526", "e526", 100, n=400), 9: _C("E515", "e515", 55), 10: _C("E514", "e514", 18)}}
KINDS = {k: k.upper() for k in ("e523", "e526", "e525", "e525_400", "e515", "e514")}
# windows = (1 枚目の窓の中心, 枚数)。先頭車は [写真]、中間車は席数・座席の間隔・写真の扉の並びから割り付けた [推]
LAYOUT = {
    "e523": dict(head=True, power=False, windows=(16.68, 6), doors=[(14.52, .75), (23.05, .75)], dest=[21.60], leds=[16.72], covers=[(18.6, 18.98), (24.2, 24.58)], lamp=17.75, mark=19.6, logo=(24.05, 26.10), saloon=(15.90, 22.62)),
    "e514": dict(head=True, power=False, cls="gran", windows=(16.70, 6), doors=[(14.52, .75)], dest=[22.60], leds=[16.72], covers=[(18.6, 18.98), (24.2, 24.58)], lamp=17.75, mark=19.6, logo=(24.05, 26.10), clover=15.85, saloon=(16.05, 24.0)),
    "e526": dict(power=True, windows=(2.62, 20), doors=[(1.10, .75), (23.90, .75)], dest=[22.10], leds=[3.05], covers=[(2.0, 2.38), (22.6, 22.98)], lamp=12.5, mark=4.2),
    "e525": dict(power=True, windows=(2.62, 17), doors=[(1.10, .75), (20.80, .75)], dest=[18.95], leds=[3.05], covers=[(2.0, 2.38), (19.5, 19.88)], lamp=12.5, mark=4.2),
    "e525_400": dict(power=True, windows=(4.90, 12), doors=[(3.30, .75), (18.05, 1.05)], dest=[15.95], leds=[5.35], covers=[(4.2, 4.58), (16.8, 17.18)], lamp=12.5, mark=6.4, extra=[(21.4, .44)]),
    "e515": dict(power=True, cls="green", windows=(5.45, 14), doors=[(3.25, 1.23)], dest=[6.60], leds=[], covers=[(4.15, 4.50), (4.62, 4.97)], lamp=12.5, mark=6.2, clover=5.02, extra=[(23.2, .44)]),
}

SHAPE_W, STYLE_D, LOGO_D = 6.7, 14.52, 25.0      # レンダーの視点の目安: 前面窓、先頭車の扉、ロゴの d

VARIANT = DEFAULT


def use(no, variant=None):
    cars.use(__import__("sys").modules[__name__], no, variant)


use(1)
