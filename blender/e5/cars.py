"""号車ごとの寸法を、形式の表 (spec.py) から組み立てる（E5 系・E6 系共通）。

spec.py は表（数値）だけを持ち、use(号車, 塗装) でここを呼ぶ。計算した結果は spec モジュールの変数として見える。
  d  その車両の +X 側の端（先頭車では先端、中間車では連結面）からの距離。後ろ向きが正。
"""


def rect(c, w, z, r):
    return (c - w / 2, c + w / 2, *z, r)


def door(S, c, w):
    """客用扉。外板から奥まった引き戸。枠の縁は外板と同じ色"""
    x = S.DOOR_WIN
    return dict(c=c, w=w, box=rect(c, w, S.DOOR_Z, S.DOOR_R), win=rect(c, x[0], x[1:3], x[3]), leaf=S.DOOR_LEAF, frame=S.DOOR_FRAME)


def style(S, k):
    """1 両の側面"""
    first, n = k["windows"]
    w, p = {"ord": (S.WIN_W, S.PITCH), "green": (S.WIN_GREEN, S.PITCH_GREEN), "gran": (S.WIN_GREEN, 1.300)}[k.get("cls", "ord")]
    wins = [first + p * i for i in range(n)]
    doors = [door(S, c, dw) for c, dw in k["doors"]]
    plates = []
    for q in doors:                                       # 号車札は、窓のある側に付く
        s = 1 if q["c"] < .5 * (wins[0] + wins[-1]) else -1
        plates.append((q["box"][1 if s > 0 else 0] + s * S.DOOR_FRAME, s))
    a, b = k.get("saloon", (wins[0] - .80, wins[-1] + .80))
    return dict(windows=[(c, w) for c in wins], extra=k.get("extra", []), doors=doors, dest=k["dest"], leds=k["leds"], plates=plates, covers=k["covers"], lamp=k["lamp"], mark=k["mark"], rows=wins, saloon=(a, b),
                logo=k.get("logo"), clover=k.get("clover"))


def skirt(S, a, b):
    """床下カバーの継ぎ目と吸気口。a〜b を、およそ 1.25 m の板に割り付ける [写真は E611-1 の左側だけ、ほかは推]"""
    n = max(1, round((b - a) / 1.25))
    seams = [a + (b - a) * i / n for i in range(1, n)]
    e = [a] + seams + [b]
    free = lambda x0, x1: all(abs(.5 * (x0 + x1) - c) > 2.0 for c in S.BOGIE_D)
    louvers = [(x0 + .10, x1 - .10) for i, (x0, x1) in enumerate(zip(e[:-1], e[1:])) if free(x0, x1) and i % 4 != 1]
    hatches = [(.5 * (x0 + x1) - .13, .5 * (x0 + x1) + .13) for i, (x0, x1) in enumerate(zip(e[:-1], e[1:])) if free(x0, x1) and i % 4 == 1]
    return seams, louvers, hatches


def use(S, no, variant=None):
    S.VARIANT = variant or S.VARIANT
    S.NO, S.CAR = no, S.CARS[S.VARIANT][no]
    S.KIND = S.CAR["kind"]
    k = S.LAYOUT[S.KIND]
    S.HEAD, S.FIRST = bool(k.get("head")), no == min(S.CARS[S.VARIANT])
    S.CLS = k.get("cls", "ord")
    S.GREEN = S.CLS != "ord"                              # 2 + 2 席・2 + 1 席の車両
    S.POWER = k["power"]
    S.LENGTH = S.HEAD_LEN if S.HEAD else S.CAR_LEN
    S.X_TIP = S.LENGTH / 2                                # 車の中心が x = 0
    S.D0, S.D_END = 0.0 if S.HEAD else S.END_GAP, S.LENGTH - S.END_GAP
    over = .5 * (S.CAR_LEN - S.BOGIE_CC)
    S.BOGIE_D = (S.LENGTH - over - S.BOGIE_CC, S.LENGTH - over)
    S.STYLE = style(S, k)
    S.SEAT_PITCH = {"ord": S.PITCH, "green": S.PITCH_GREEN, "gran": 1.300}[S.CLS]
    S.SEAT_ROWS = len(S.STYLE["rows"])
    S.WINDOWS = [rect(c, w, S.WIN_Z, S.WIN_R) for c, w in S.STYLE["windows"]] + [rect(c, w, S.WIN_Z, S.WIN_R) for c, w in S.STYLE["extra"]]
    a = S.GROOVE_D if S.HEAD else S.D0
    seams, louvers, hatches = skirt(S, a, S.D_END)
    if S.HEAD:                                            # 先頭の 2 枚の板には吸気口がない [写真 M1・K1・K5]
        louvers = [q for q in louvers if q[0] > a + 2.4]
    arches = []                                           # 台車は側面のカバーで隠れる。底だけを開ける
    for c in S.BOGIE_D:
        r = S.WHEELBASE / 2 + S.WHEEL_R + .16
        arches.append([(c - r, S.BOTTOM_Z), (c + r, S.BOTTOM_Z)])
    S.SIDES = {s: dict(louvers=louvers, seams=seams, hatches=hatches, arches=arches) for s in "LR"}
