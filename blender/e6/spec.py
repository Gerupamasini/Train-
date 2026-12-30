"""E6 系新幹線（量産車・Z 編成 7 両）の寸法・位置・色と、編成の中身。

形を作る部品は E5 系 (blender/e5/) と共通で、このファイルの数値と shape.json だけが違う。
座標と [公]・[写真]・[推] の意味は blender/e5/spec.py と同じ。編成は +X が東京方（11 号車）、秋田方の先頭車（17 号車）は 180 度回して置く。
[写真] は、写真 9 枚の共通の解（photo.py）の曲面に投影して読んだ位置。主に K1（E621-1 の左側面）と K5（E611-1 の右側面）の平均。出典は models/e6/REFERENCES.md。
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

# ---- 塗り分け [写真 K1・K3・K5 の投影の平均。(d, |y|, z)] ------------------------------------------
BAND_D = 2.90
FLASH = 9.45                                              # 赤い矢の先
RS = [(2.90, 1.160, 1.625), (3.50, 1.000, 1.800), (3.90, .885, 1.965), (4.40, .835, 2.150), (4.90, .815, 2.300), (5.60, .815, 2.500), (6.25, .860, 2.660), (7.25, 1.050, 2.815), (8.20, 1.175, 2.950),
      (9.60, 1.245, 3.105), (11.10, 1.275, 3.240), (12.30, 1.310, 3.268), (13.50, 1.320, 3.270), (15.0, 1.320, 3.270)]               # 赤い屋根と銀の境
SW = [(3.15, 1.158, 1.645), (3.68, 1.120, 1.712), (4.09, 1.095, 1.767), (4.51, 1.065, 1.865), (4.97, 1.055, 2.000), (5.40, 1.065, 2.150), (5.75, 1.070, 2.290), (6.15, 1.090, 2.430), (7.00, 1.150, 2.600),
      (8.05, 1.260, 2.760), (9.30, 1.370, 2.900), (10.95, 1.400, 3.050), (13.50, 1.405, 3.070), (15.0, 1.405, 3.070)]   # 銀と白の境（上）
FT = [(2.90, 1.160, 1.625), (3.45, 1.165, 1.640), (3.92, 1.160, 1.682), (4.75, 1.185, 1.748), (5.63, 1.250, 1.812), (6.63, 1.320, 1.870), (7.78, 1.375, 1.924), (8.80, 1.440, 1.972), (9.45, 1.460, 1.995)]        # 赤い矢の上端
WL = [(3.15, 1.158, 1.645), (3.60, 1.140, 1.690), (4.10, 1.125, 1.742), (4.75, 1.150, 1.792), (5.50, 1.200, 1.850), (6.65, 1.285, 1.915), (7.80, 1.365, 1.965), (9.45, 1.460, 1.999)]                             # 白い頬の下端
BELT = (11.95, 1.950, .066)                               # 側面の灰色の帯: 先頭車での始まり、中心の高さ、半分の幅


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
    k = [a for a in L["k"] if a < FLASH - 1.0]
    f = PchipInterpolator(k + [FLASH], L["v"][:len(k)] + [FT[-1][2]])
    up = max(j["coef"]["TA"][0] + .006 - float(f(0)), 0)      # 鼻先の点が線より上にあるので、ごく先端だけ線を持ち上げて中心線につなぐ
    out["BL"] = [(a, None, float(z)) for a, z in zip(d, f(d) + up * np.exp(-d / .25))]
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
FRONT_GLASS = [(0, 2.377), (.40, 2.377), (.545, 2.390), (.565, 2.640), (.570, 2.900), (.520, 2.955), (0, 2.976)]
LAMP_GLASS = None
SIDE_GLASS = [(.625, 2.990), (.635, 2.640), (.640, 2.340), (.98, 2.300), (.98, 3.020)]
SIDE_INSET = .030
GLASS_R = .030
LAMPS, LAMP_R, LAMP_BACK, TAILS = [], .058, .05, []
UNIT_MARK = (-.385, 2.924, .250, .044)
WIPERS = dict(pivot=(4.42, .615), tip=(5.24, .520), side=(1, -1))
# 頬の前照灯: カバーガラスの外周と、レンズの中心 (d, |y|, z)
HEADLIGHT = dict(outline=[(3.57, 1.000, 1.805), (3.97, .900, 1.970), (4.40, .875, 2.120), (4.75, .880, 2.215), (5.14, .950, 2.258), (5.44, 1.040, 2.255), (5.46, 1.065, 2.205), (5.24, 1.060, 2.115), (4.75, 1.042, 1.965), (4.30, 1.045, 1.850), (3.96, 1.045, 1.800)],
                 lens=[(4.92, .985, 2.125), (4.36, .990, 1.930)], back=.060, r=.072)

# ---- 側面 [写真 S12・Z1] ------------------------------------------------------------
DOOR_Z, DOOR_R, DOOR_LEAF, DOOR_FRAME = (1.360, 3.015), .045, .045, .028
DOOR_WIN = (.340, 2.390, 2.960, .100)
CREW_DOOR = (10.98, 11.60, 1.360, 3.030, .070)
CREW_WIN = (11.11, 11.47, 2.390, 2.950, .080)
CREW_STEP = (10.85, 11.42, .985, 1.250)                    # 乗務員扉の下の足掛けのくぼみ
CREW_SLOTS = [(10.830, 10.890, 1.535, 2.610), (11.710, 11.770, 1.535, 2.610)]
DRIP = .030
PITCH, PITCH_GREEN = .980, 1.160                          # [公]
WIN_W, WIN_GREEN, WIN_Z, WIN_R = .420, .580, (2.120, 2.590), .105
DEST_W, DEST_Z = .560, (2.925, 3.130)
LED_W, LED_Z = .190, (2.800, 2.900)
CAR_NO_W, CAR_NO_Z, NOSMOKE_Z = .120, (2.800, 2.920), 2.860
COVER_Z = (1.330, 1.590)
CAR_MARK_Z = (1.330, 1.395)
SIDE_LAMP_Z = 3.030

# ---- 床下カバー [写真 Z1] ---------------------------------------------------------------
GROOVE_D, GROOVE_Z = 3.70, (.958, .972)
LOUVER_Z = (.385, .690)
BOTTOM_Z = .235
FLANGE_Z = (.196, .240)
HOOD_Z = (.940, 3.090)
PLOW = dict(d=(1.20, 2.95), y=1.10, z=(.190, .440))       # 排障器 [写真 K1。厚みと奥は推]


def plow_d(y):
    """排障器の前の面の d（下端）。中央がいちばん前の、浅い V 字"""
    (a, b), w = PLOW["d"], PLOW["y"]
    return a + (b - a) * (abs(y) / w) ** 1.25


# ---- 屋根上 -----------------------------------------------------------------------
Z_ROOF = 3.650
PANEL = dict(y=1.14, base=(1.00, 6.20), top=(2.00, 5.20), z=4.490)         # [公] パンタグラフのある車両の全高 4,490 mm。形は写真、前後の寸法は推
PANEL_COLOUR = (196, 198, 198)          # [写真]
PANTA = 3.60
Z_BOW = 5.000
RAISED = (12,)

CAB = dict(shift=1.86, dz=-.33, front=4.26, back=8.66, crew=11.85)
SEATS = {"ord": (2, 2), "green": (2, 2), "gran": (2, 2)}

# ---- 編成 [公] --------------------------------------------------------------------
SET = 16
_C = lambda form, kind, seats, **o: dict(form=f"{form}-{o.pop('n', 0) + SET}", kind=kind, seats=seats, **o)
CARS = {"z": {11: _C("E611", "e611", 22), 12: _C("E628", "e628", 34, panta="F"), 13: _C("E625", "e625", 60), 14: _C("E625", "e625", 60, n=100), 15: _C("E627", "e627", 68), 16: _C("E629", "e629", 60, panta="R"), 17: _C("E621", "e621", 32)}}
KINDS = {k: k.upper() for k in ("e611", "e628", "e625", "e627", "e629", "e621")}
LAYOUT = {
    "e611": dict(head=True, power=True, cls="green", windows=(13.75, 6), doors=[(20.95, .75)], dest=[19.55], leds=[], covers=[(21.95, 22.30)], lamp=15.2, mark=15.6, clover=20.15),
    "e621": dict(head=True, power=True, windows=(12.80, 8), doors=[(20.85, .75)], dest=[19.55], leds=[13.25], covers=[(21.95, 22.30)], lamp=14.64, mark=15.6),
    "e628": dict(power=False, windows=(7.10, 9), doors=[(17.05, 1.05)], dest=[14.45], leds=[7.60], covers=[(15.95, 16.30)], lamp=10.25, mark=8.0, extra=[(4.6, .42)]),
    "e625": dict(power=True, windows=(3.05, 15), doors=[(1.55, .75)], dest=[3.55], leds=[16.75], covers=[(2.35, 2.70)], lamp=10.25, mark=4.6),
    "e627": dict(power=True, windows=(3.05, 17), doors=[(1.55, .75)], dest=[3.55], leds=[18.70], covers=[(2.35, 2.70)], lamp=10.25, mark=4.6),
    "e629": dict(power=False, windows=(3.05, 15), doors=[(1.55, .75)], dest=[3.55], leds=[16.75], covers=[(2.35, 2.70)], lamp=10.25, mark=4.6),
}

SHAPE_W, STYLE_D, LOGO_D = 5.0, 11.3, 17.6      # レンダーの視点の目安: 前面窓、先頭車の扉、ロゴの d

VARIANT = DEFAULT


def use(no, variant=None):
    cars.use(__import__("sys").modules[__name__], no, variant)


use(11)
