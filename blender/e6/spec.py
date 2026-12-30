"""E6 系新幹線（量産車・Z 編成 7 両）の寸法・位置・色と、編成の中身。

形を作る部品は E5 系 (blender/e5/) と共通で、このファイルの数値と shape.json だけが違う。
座標と [公]・[写真]・[推] の意味は blender/e5/spec.py と同じ。編成は +X が東京方（11 号車）、秋田方の先頭車（17 号車）は 180 度回して置く。
[写真] は、写真 5 枚の共通の解（photo.py）の曲面に投影して読んだ位置。出典は models/e6/REFERENCES.md。
"""
import cars

ID, NAME, SERIES = "e6", "E6", "E6 系"

# ---- 全体 ----------------------------------------------------------------
WIDTH = 2.945                     # [公]
HEIGHT = 3.650                    # [公]
GAUGE = 1.435
WHEEL_R = 0.430                   # [公]
WHEELBASE = 2.50                  # [公]
BOGIE_CC = 14.15                  # [公]
Z_FLOOR = 1.300                   # [推]
END_GAP = .25                     # [推]
HEAD_LEN, CAR_LEN = 23.075, 20.50  # [公]
Z_WIDE = 1.20
BOGIE = {False: "TR7009", True: "DT210"}       # [公]
YAW_Y = 1.20                      # [推]

# ---- 塗装 ----------------------------------------------------------------
VARIANTS = {"z": dict(name="茜色・飛雲ホワイト（Z 編成）", unit="Z 16", train=("こまち", "5号", "秋 田"), reserved=True)}
DEFAULT = "z"
PAINTS = {"white": (233, 235, 234), "red": (206, 14, 52), "silver": (150, 154, 160), "belt": (112, 116, 122)}      # 飛雲ホワイト、茜色、アローシルバー [写真から決めた画面の色]
HOOD = "white"
SEAT_COLOURS = {"seat_a": ((196, 142, 44), (222, 176, 76), (164, 112, 30)), "seat_g": ((70, 66, 66), (96, 92, 92), (52, 48, 50)), "seat_x": ((70, 66, 66), (96, 92, 92), (52, 48, 50))}      # 普通車は稲穂の色

# ---- 塗り分け [写真 R1〜R5 の投影の平均。(d, |y|, z)] ------------------------------------------
BAND_D = 2.72
FLASH = 10.10                                             # 赤い矢の先
RS = [(2.72, 1.030, 1.605), (3.25, .905, 1.700), (4.10, .815, 1.825), (4.80, .765, 1.985), (5.38, .775, 2.170), (5.98, .800, 2.375), (6.78, .885, 2.610), (7.86, 1.050, 2.795), (9.65, 1.190, 3.015),
      (12.70, 1.300, 3.235), (13.50, 1.310, 3.265), (15.0, 1.310, 3.270)]               # 赤い屋根と銀の境
SW = [(4.60, 1.035, 1.780), (5.55, 1.050, 1.950), (6.05, 1.045, 2.130), (6.95, 1.115, 2.375), (7.95, 1.180, 2.560), (8.85, 1.230, 2.710), (10.2, 1.330, 2.870), (12.0, 1.390, 3.045), (13.50, 1.405, 3.070), (15.0, 1.405, 3.070)]   # 銀と白の境（上）
FT = [(2.72, 1.030, 1.605), (4.07, 1.090, 1.665), (5.53, 1.200, 1.755), (8.07, 1.310, 1.895), (10.10, 1.425, 1.985)]        # 赤い矢の上端
WL = [(4.60, 1.035, 1.780), (5.81, 1.170, 1.845), (8.18, 1.300, 1.945), (10.10, 1.425, 1.993)]                             # 白い頬の下端
BELT = (12.95, 1.970, .088)                               # 側面の灰色の帯: 先頭車での始まり、中心の高さ、半分の幅


def zones(line, d, v):
    import numpy as np
    out = np.full(len(d), "white", dtype=object)
    head = d if HEAD else d * 0 + 99.0
    flash = head < FLASH
    if HEAD:
        out[flash & (v < line("BL"))] = "red"
        k = flash & (head > BAND_D) & (v < line("FT"))
        out[k] = "silver"
        out[k & (head > SW[0][0]) & (v < line("WL")) & (v > line("SW"))] = "white"
    out[~flash & (v < line("SW"))] = "silver"
    out[(head > BAND_D) & (v < line("RS"))] = "red"
    out[(head > BELT[0]) & (v > line("GT")) & (v < line("GB"))] = "belt"
    return out


def borders():
    """境目の線 {名前: [(d, y または None, z)]}"""
    import numpy as np
    from scipy.interpolate import PchipInterpolator
    import hull
    out = {}
    _, zc, w = BELT
    if not HEAD:
        for n, z in (("RS", RS[-1][2]), ("SW", SW[-1][2]), ("GT", zc + w), ("GB", zc - w)):
            out[n] = [(D0, None, z), (D_END, None, z)]
        return out
    j = hull.shape()
    L = j["lines"]["BL"]
    d = np.concatenate([np.linspace(0, 1, 60)[:-1] ** 2 * .8, np.arange(.8, FLASH, .06), [FLASH]])
    f = PchipInterpolator(L["k"][:-1] + [FLASH], L["v"][:-1] + [FT[-1][2]])
    out["BL"] = [(a, None, float(z)) for a, z in zip(d, f(d))]
    for n, p in (("RS", RS), ("SW", SW), ("FT", FT), ("WL", WL)):
        p = np.array(p)
        t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        q = PchipInterpolator(t, p)(np.linspace(0, t[-1], int(t[-1] / .05)))
        out[n] = [tuple(a) for a in q]
        if p[-1, 0] > 14:
            out[n].append((D_END, p[-1, 1], p[-1, 2]))
    a = BELT[0]
    d = np.concatenate([np.linspace(a, a + 2.2, 40), [D_END]])
    k = np.clip((d - a) / 2.2, 0, 1)
    h = np.maximum(w * np.sqrt(k * (2 - k)), .0006)
    out["GT"] = [(p, None, zc + q) for p, q in zip(d, h)]
    out["GB"] = [(p, None, zc - q) for p, q in zip(d, h)]
    return out


# ---- 前面窓 [写真]。正面図 (|y|, z) ---------------------------------------------------------
RIM = .012
FRONT_GLASS = [(0, 2.270), (.40, 2.270), (.530, 2.335), (.550, 2.540), (.540, 2.850), (.50, 2.880), (0, 2.880)]
LAMP_GLASS = None
SIDE_GLASS = [(.590, 2.890), (.615, 2.540), (.635, 2.255), (.95, 2.235), (.95, 2.930)]
SIDE_INSET = .030
GLASS_R = .030
LAMPS, LAMP_R, LAMP_BACK, TAILS = [], .058, .05, []
UNIT_MARK = (-.390, 2.846, .250, .044)
WIPERS = dict(pivot=(5.36, .565), tip=(6.28, .500), side=(1, -1))
# 頬の前照灯: カバーガラスの外周と、レンズの中心 (d, |y|, z)
HEADLIGHT = dict(outline=[(6.02, .990, 2.205), (5.40, .785, 2.170), (4.95, .785, 2.020), (4.15, .855, 1.835), (3.50, .915, 1.745), (3.86, .960, 1.750), (4.56, 1.010, 1.785), (5.94, 1.030, 2.130)],
                 lens=[(5.29, .873, 2.070), (4.57, .880, 1.870)], back=.060, r=.072)

# ---- 側面 [写真 S12・Z1] ------------------------------------------------------------
DOOR_Z, DOOR_R, DOOR_LEAF, DOOR_FRAME = (1.360, 3.015), .045, .045, .028
DOOR_WIN = (.320, 2.250, 2.800, .100)
CREW_DOOR = (11.78, 12.42, 1.360, 2.985, .070)
CREW_WIN = (11.90, 12.30, 2.330, 2.880, .080)
CREW_STEP = (11.72, 12.48, .995, 1.300)                    # 乗務員扉の下の足掛けのくぼみ
CREW_SLOTS = [(11.600, 11.670, 1.530, 2.700), (12.530, 12.600, 1.530, 2.700)]
DRIP = .030
PITCH, PITCH_GREEN = .980, 1.160                          # [公]
WIN_W, WIN_GREEN, WIN_Z, WIN_R = .420, .580, (2.120, 2.590), .105
DEST_W, DEST_Z = .480, (2.775, 2.950)
LED_W, LED_Z = .190, (2.800, 2.900)
CAR_NO_W, CAR_NO_Z, NOSMOKE_Z = .120, (2.800, 2.920), 2.860
COVER_Z = (1.330, 1.590)
CAR_MARK_Z = (1.330, 1.395)
SIDE_LAMP_Z = 2.965

# ---- 床下カバー [写真 Z1] ---------------------------------------------------------------
GROOVE_D, GROOVE_Z = 4.35, (.958, .972)
LOUVER_Z = (.385, .690)
BOTTOM_Z = .235
FLANGE_Z = (.196, .240)
HOOD_Z = (.940, 3.090)
PLOW = dict(d=(2.35, 3.15), y=1.04, z=(.125, .330))

# ---- 屋根上 -----------------------------------------------------------------------
Z_ROOF = 3.650
PANEL = dict(y=1.14, base=(1.00, 6.20), top=(2.00, 5.20), z=4.490)         # [公] パンタグラフのある車両の全高 4,490 mm。形は写真、前後の寸法は推
PANEL_COLOUR = (196, 198, 198)          # [写真]
PANTA = 3.60
Z_BOW = 5.000
RAISED = (12,)

CAB = dict(shift=2.80, dz=-.42, front=5.20, back=9.60, crew=12.62)
SEATS = {"ord": (2, 2), "green": (2, 2), "gran": (2, 2)}

# ---- 編成 [公] --------------------------------------------------------------------
SET = 16
_C = lambda form, kind, seats, **o: dict(form=f"{form}-{o.pop('n', 0) + SET}", kind=kind, seats=seats, **o)
CARS = {"z": {11: _C("E611", "e611", 22), 12: _C("E628", "e628", 34, panta="F"), 13: _C("E625", "e625", 60), 14: _C("E625", "e625", 60, n=100), 15: _C("E627", "e627", 68), 16: _C("E629", "e629", 60, panta="R"), 17: _C("E621", "e621", 32)}}
KINDS = {k: k.upper() for k in ("e611", "e628", "e625", "e627", "e629", "e621")}
LAYOUT = {
    "e611": dict(head=True, power=True, cls="green", windows=(14.65, 6), doors=[(21.78, .75)], dest=[19.60], leds=[], covers=[(20.95, 21.30)], lamp=16.1, mark=14.3, clover=21.05),
    "e621": dict(head=True, power=True, windows=(13.65, 8), doors=[(21.78, .75)], dest=[20.45], leds=[14.10], covers=[(20.95, 21.30)], lamp=17.1, mark=14.3),
    "e628": dict(power=False, windows=(7.10, 9), doors=[(17.05, 1.05)], dest=[14.45], leds=[7.60], covers=[(15.95, 16.30)], lamp=10.25, mark=8.0, extra=[(4.6, .42)]),
    "e625": dict(power=True, windows=(3.05, 15), doors=[(1.55, .75)], dest=[3.55], leds=[16.75], covers=[(2.35, 2.70)], lamp=10.25, mark=4.6),
    "e627": dict(power=True, windows=(3.05, 17), doors=[(1.55, .75)], dest=[3.55], leds=[18.70], covers=[(2.35, 2.70)], lamp=10.25, mark=4.6),
    "e629": dict(power=False, windows=(3.05, 15), doors=[(1.55, .75)], dest=[3.55], leds=[16.75], covers=[(2.35, 2.70)], lamp=10.25, mark=4.6),
}

SHAPE_W, STYLE_D, LOGO_D = 6.2, 12.1, 17.6      # レンダーの視点の目安: 前面窓、先頭車の扉、ロゴの d

VARIANT = DEFAULT


def use(no, variant=None):
    cars.use(__import__("sys").modules[__name__], no, variant)


use(11)
