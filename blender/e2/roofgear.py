"""屋根上の機器: 下枠交差形パンタグラフ PS205、連結面をまたぐカバー、碍子、車間のケーブル、J 編成の屋根の特高圧ケーブル。

カバーの前後と高さの寸法は、E225-9 の山側（写真 060）と J 編成の 3・4 号車（写真 100）から読み、上から見た形は模型の
製品写真で確かめた。パンタグラフの枠と集電舟は、2 枚の写真の三角測量。台枠、碍子、ケーブルの覆いの幅は推定。

車端に付く部品の座標は、原点 = 連結面の中心・レール上面、車両は +X 側（details.end_gear と同じ）。x がそのまま連結面からの距離になる。
"""
import numpy as np
from scipy.interpolate import PchipInterpolator

import spec as S
from lib.shapes import EYE, UP, box, disc, lathe, tube
from lib.soup import Soup, unit

Z_BASE = 3.735                                             # カバーの中の床
POST = .37                                                 # 車端の碍子の位置（連結面から）[図]
Z_POST = 4.64                                              # その頭の高さ [写真 100 の導体の高さ]
ELBOW = (.42, .44, 4.775)                                  # パンタグラフのひじ（中心からの x, y と、高さ）[写真]
APEX = (.10, 5.022)                                        # 上枠の頂点 (x, 高さ) [写真]
LEAN = 1.10                                                # 下枠の傾き [写真]


def roof(sh):
    """|y| → 客室部分の屋根の高さ"""
    i = min(int(np.searchsorted(sh.d, 20.0)), len(sh.d) - 1)
    k = int(np.argmax(sh.G[i, :, 1]))
    return lambda y: np.interp(np.abs(y), sh.G[i, :k, 1], sh.G[i, :k, 2])


# ---- カバー -------------------------------------------------------------------------
def cover(sh, shift=0.0):
    """パンタグラフのカバー。上から見て「前の開いた箱」で、曲げた板の側壁に挟まれている。箱の奥で一段下がり、丸く反った坂になって
    屋根へ下りる。shift = 坂までの長さの違い"""
    s, rz = Soup(), roof(sh)
    F, c = S.PC_FLAT + shift, S.PC_CREASE + shift
    sl = np.array(S.PC_SLOPE) + [shift, 0]
    end, zc = sl[-1, 0], sl[0, 1]
    step = PchipInterpolator([S.PC_START - .1, F - .12, F, F + .10, c - .20, c], [S.PC_TOP, S.PC_TOP, S.PC_TOP - .010, S.PC_TOP - .050, zc + .165, zc])
    slope = PchipInterpolator(sl[:, 0], sl[:, 1])
    yo, re, t = S.PC_Y, S.PC_EDGE, S.PC_WALL
    ye = yo - re                                           # 上の平らな面の端
    a = np.linspace(0, np.pi / 2, 9)
    open_ = F - .16                                        # 箱の奥の縁（側壁の所）。中央はここより .10 前
    low = lambda y: float(rz(y)) - .02

    def shell(xs, f, off, mat, inner=False):
        """側壁（左）。裾から丸い肩まで。off = 外面からの厚み"""
        prof = [(yo - off, None, 0.0)] + [(ye + (re - off) * np.cos(q), (re - off) * np.sin(q) - re, q) for q in a]
        dz = f.derivative()(xs)
        P, N = np.empty((len(xs), len(prof), 3)), np.empty((len(xs), len(prof), 3))
        for j, (y, h, q) in enumerate(prof):
            z = np.full(len(xs), low(y)) if h is None else np.maximum(f(xs) + h, low(y))
            P[:, j] = np.stack([xs, xs * 0 + y, z], 1)
            N[:, j] = unit(np.stack([-dz * np.sin(q), np.full(len(xs), np.cos(q)), np.full(len(xs), np.sin(q))], 1))
        for g in (1, -1):
            patch(s, P * [1, g, 1], N * [1, g, 1] * (-1 if inner else 1), mat)
        return P
    x0 = S.PC_START
    A = shell(np.r_[x0 + .016, np.linspace(open_ - .3, c, 22)], step, 0.0, "cover_grey")
    shell(np.linspace(c, end, 26), slope, 0.0, "cover_grey")
    B = shell(np.r_[x0 + .016, np.linspace(open_ - .3, open_ + .02, 4)], step, t, "cover_in", True)
    lip = [A[0], A[0] - [.016, 0, 0] - np.c_[np.zeros(len(a) + 1), np.r_[1, np.cos(a)], np.r_[0, np.sin(a)]] * .016]
    lip += [B[0] - [.016, 0, 0] + np.c_[np.zeros(len(a) + 1), np.r_[1, np.cos(a)], np.r_[0, np.sin(a)]] * .016, B[0]]
    for g in (1, -1):                                      # 連結面側の小口: 角の丸い板の厚み
        for p, q, n in ((lip[0], lip[1], [-.7, g * .7, 0]), (lip[1], lip[2], [-1, 0, 0]), (lip[2], lip[3], [-.7, -g * .7, 0])):
            s.quads(p * [1, g, 1], q * [1, g, 1], n, None, "cover_grey")
        s.quads(np.stack([A[:, -1], A[:, -1]], 0)[0][:5] * [1, g, 1], B[:, -1][:5] * [1, g, 1], [0, -g, 0], None, "cover_grey")       # 肩の板の内側の縁
    # 上の面: 奥まった段と坂。上から見ると、段の縁は中央が連結面の側へ出た弧。坂に屋根の灰色の帯が続く
    edges = [0, S.WALK_Y[0], S.WALK_Y[1], ye]
    for g in (-1, 1):
        for y0, y1, mat in zip(edges[:-1], edges[1:], ("cover_slope", "cover_walk", "cover_slope")):
            y = g * np.linspace(y0, y1, 7)
            bow = .10 * (1 - (y / ye) ** 2)
            for x, f, m in ((np.linspace(open_, c, 14)[:, None], step, "cover_step"), (np.linspace(c, end, 28)[:, None], slope, mat)):
                k = np.clip((end - x) / (end - c), 0, 1)   # 弧は坂の裾へ向かって消える
                z = np.maximum(f(x), rz(y) - .02)
                patch(s, np.stack([x - bow * k, np.broadcast_to(y, z.shape), z], -1), unit(np.stack([np.broadcast_to(-f.derivative()(x), z.shape), z * 0, z * 0 + 1], -1)), m)
        y = g * np.linspace(0, ye, 13)                     # 縁から箱の中へ下りる面
        r = np.stack([open_ - .10 * (1 - (y / ye) ** 2), y, y * 0 + float(step(open_))], 1)
        s.quads(r * [1, 1, 0] + [0, 0, Z_BASE], r, [-1, 0, 0], None, "cover_in")
        q = [(g * (yo - t), Z_BASE), (0, Z_BASE)] + [(g * v, float(rz(v)) - .02) for v in (0, .5, .9, yo - t)]
        s.polygon(np.c_[np.full(6, x0 + .03), q], [-1, 0, 0], None, "cover_in")
    s.quads(np.array([(x0 + .03, t - yo, Z_BASE), (open_, t - yo, Z_BASE)]), np.array([(x0 + .03, yo - t, Z_BASE), (open_, yo - t, Z_BASE)]), UP, None, "cover_in")
    # 継ぎ目の線と、坂の裾のねじ [写真 060]
    line = lambda A_, B_, n, m="seam": s.quads(A_, B_, n, None, m)
    x = np.linspace(open_ + .02, c - .01, 8)
    p = np.c_[x - .10, x * 0, step(x) + .002]
    line(p - [0, .004, 0], p + [0, .004, 0], [.6, 0, .8])
    for y in (-1.0, 1.0):
        x = np.linspace(c + .03, end - .30, 16)
        p = np.c_[x, x * 0 + y, np.maximum(slope(x), rz(y) - .02) + .002]
        line(p - [0, .003, 0], p + [0, .003, 0], UP)
    toe = np.linspace(c, end, 200)
    for y in np.linspace(-1.02, 1.02, 13):
        q = toe[np.argmax(slope(toe) < rz(y) + .035)] - .02
        disc(s, (q, y, float(slope(q)) + .001), unit([.45, 0, .9]), .009, "bolt", 6, .004)
    if shift:                                              # 側壁の縦の継ぎ目
        for g in (1, -1):
            p = np.array([(3.40, y, z) for _, y, z in A[1]]) + np.c_[np.zeros(len(a) + 1), np.r_[1, np.cos(a)], np.r_[0, np.sin(a)]] * .002
            line((p - [.004, 0, 0]) * [1, g, 1], (p + [.004, 0, 0]) * [1, g, 1], np.c_[np.zeros(len(a) + 1), g * np.r_[1, np.cos(a)], np.r_[0, np.sin(a)]])
    # 裾の取り付け金具。暗い溝形の板にボルトが並ぶ [写真 100]
    zb, e = float(rz(yo)), S.PC_FLANGE + shift
    for g in (-1, 1):
        box(s, (.5 * (x0 + e), g * (yo + .010), zb + .026), EYE, (.5 * (e - x0), .012, .030), "cover_foot", .003)
        for x in np.arange(x0 + .09, e, .19):
            box(s, (x, g * (yo + .023), zb + .030), EYE, (.028, .004, .018), "cover_in", .002)
            disc(s, (x, g * (yo + .027), zb + .030), [0, g, 0], .011, "bolt", 6, .008)
    return s


def patch(s, P, N, mat):
    """格子点の面。法線は点ごと"""
    i, j = [q.ravel() for q in np.mgrid[0:P.shape[0] - 1, 0:P.shape[1] - 1]]
    for t in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
        s.add(np.stack([P[i + u, j + v] for u, v in t], 1), np.stack([N[i + u, j + v] for u, v in t], 1), None, mat)


# ---- 碍子とパンタグラフ -------------------------------------------------------------
def insulator(s, p, h, r=.085, n=5):
    """ひだのある白い碍子（縦置き）"""
    prof = [(r * .55, 0.0)]
    for i in range(n):
        z = h * (i + .5) / n
        prof += [(r * .55, z - h * .30 / n), (r, z - h * .10 / n), (r, z + h * .06 / n), (r * .55, z + h * .30 / n)]
    prof += [(r * .55, h), (0, h)]
    lathe(s, p, UP, prof, "insulator", 14)


def pantograph():
    """下枠交差形。原点 = パンタグラフの中心・レール上面（上げた状態）。
    ひじ・上枠・斜めの棒・集電舟・ホーンの位置は、正面に近い写真 060 と斜めの写真 100 の三角測量。台枠は推定"""
    s, Z = Soup(), S.Z_BOW
    zb = Z_BASE + .20                                      # 台枠の高さ
    (ex, ey, ez), (tx, tz) = ELBOW, APEX
    px = ex - (ez - zb - .05) / LEAN                       # 下枠の軸の位置（ひじの反対側）
    for x in (-.55, .55):
        for y in (-.60, .60):
            insulator(s, (x, y, Z_BASE), .18)
        box(s, (x, 0, zb), EYE, (.030, .72, .028), "panta", .008)
    for y in (-.60, .60):
        box(s, (0, y, zb), EYE, (.62, .030, .026), "panta", .008)
    for g in (-1, 1):
        x0 = g * px
        tube(s, [(x0, -.60, zb + .05), (x0, .60, zb + .05)], .034, "panta_dark", 12)              # 主軸
        for y in (-.60, .60):
            box(s, (x0, y, zb + .045), EYE, (.050, .035, .045), "panta_dark", .008)
        e = {}
        for h in (-1, 1):
            k, a = np.array([g * ex, h * ey, ez]), np.array([g * tx, h * ey, tz])
            tube(s, [(x0, h * (ey + .05 * g), zb + .05), k + [0, h * .025 * g, 0]], .021, "panta", 10)      # 下枠。左右の組が交差する
            tube(s, [k - [0, .045, 0], k + [0, .045, 0]], .024, "panta_dark", 10)
            tube(s, [k, a], .016, "panta", 8)                                                    # 上枠
            box(s, a, EYE, (.030, .034, .026), "panta_dark", .006)
            e[h] = (k, a)
        tube(s, [e[-g][0], e[g][1] + [0, 0, -.02]], .014, "panta", 8)                             # 反対側の頂点へ渡る斜めの棒
        tube(s, [(x0 * .9, .10 * g, zb + .03), (g * -.02, .10 * g, zb + .03)], .032, "panta_dark", 12)       # ばね
    # 集電舟: 2 本のすり板。長いホーンは、それぞれ片方の端にだけある
    for g in (-1, 1):
        x = .13 * g
        for y in np.arange(-6, 6) * .092 + .046:
            box(s, (x, y, Z - .012), EYE, (.020, .044, .012), "panta_dark", .003)
        box(s, (x, 0, Z - .034), EYE, (.022, .57, .011), "panta", .004)
        for h, pts in ((g, [(.55, -.022), (.64, -.014), (.70, -.020), (.76, -.050), (.81, -.092), (.94, -.245)]), (-g, [(.55, -.022), (.60, -.018), (.66, -.050), (.70, -.090)])):
            tube(s, [(x, h * y, Z + z) for y, z in pts], .0145, "panta", 8)
        for h in (-1, 1):
            tube(s, [(x, h * ey, Z - .04), (x, h * ey, Z - .10)], .020, "panta_dark", 8)
    for h in (-1, 1):
        box(s, (0, h * ey, tz + .004), EYE, (.150, .016, .014), "panta", .003)
    tube(s, [(0, -ey, tz - .004), (0, ey, tz - .004)], .013, "panta_dark", 8)
    # 避雷器と、台枠から車端の碍子への導線
    insulator(s, (.95, -.55, Z_BASE), .34, .075, 6)
    box(s, (.95, -.55, Z_BASE + .37), EYE, (.05, .05, .03), "panta", .008)
    tube(s, [(.95, -.55, Z_BASE + .39), (.80, -.58, Z_BASE + .34), (.55, -.60, zb + .02)], .012, "cable", 6)
    d = S.PANTA - POST
    tube(s, [(-.55, .30, zb + .02), (-.70, .26, zb + .15), (-d + .12, .06, Z_POST - .16), (-d, 0, Z_POST - .06)], .018, "panta", 8)
    return s


def post():
    """車端の碍子。向かい合う車両のものと、車間の導体でつながる。導体の高さは写真 100、ほかは推定"""
    s = Soup()
    box(s, (POST + .10, 0, Z_BASE + .16), EYE, (.20, .34, .16), "cover_in", .02)
    insulator(s, (POST, 0, Z_BASE + .32), Z_POST - Z_BASE - .37, .115, 7)
    lathe(s, (POST, 0, Z_POST - .05), UP, [(0, 0), (.055, 0), (.055, .030), (.030, .050), (.030, .070), (0, .070)], "panta_dark", 12)
    box(s, (POST + .02, -.52, Z_BASE + .06), EYE, (.06, .09, .06), "panta_dark", .012)
    return s


def jumper():
    """カバーの中で、2 両の碍子の頭をつなぐ導体。原点 = 連結面"""
    s = Soup()
    u = np.linspace(-1, 1, 13)
    for y in (-.022, .022):
        tube(s, np.c_[POST * u, u * 0 + y, Z_POST - .004 - .02 * np.cos(u * np.pi / 2) ** 2], .015, "panta", 8)
    return s


# ---- J 編成の屋根のケーブル [図] -----------------------------------------------------------
FAIR = (.90, 2.60, .180, .26)                              # 覆いの始まりと終わり（連結面から）、高さ、半幅 [推]


def fairing(sh):
    """ケーブルが屋根から車間へ出る所の、低い灰色の覆い。車間側から黒いケーブルが出る"""
    s, rz = Soup(), roof(sh)
    a, b, h, w = FAIR
    xs = np.r_[a, np.linspace(a + .04, a + .30, 5), np.linspace(a + .5, b, 9)]
    hs = h * PchipInterpolator([a, a + .30, a + .85, b], [.62, 1.0, .94, .20])(xs)
    v = np.linspace(-1, 1, 17)
    P = np.stack([np.stack([v * 0 + x, w * v, rz(w * v) - .004 + q * (1 - np.abs(v) ** 3.2)], 1) for x, q in zip(xs, hs)])
    N = unit(np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1)))
    N *= np.sign(N[..., 2:])
    patch(s, P, N, "cover_grey")
    for i, sg in ((0, -1), (-1, 1)):
        s.polygon(np.vstack([P[i], [(xs[i], w, float(rz(w)) - .01), (xs[i], -w, float(rz(w)) - .01)]]), [sg, 0, 0], None, "cover_grey")
    k = np.linspace(0, 1, 12)
    for y in (-.09, .09):
        z = float(rz(0)) + .075 - .055 * k ** 2 + .02 * np.sin(k * np.pi)
        tube(s, np.c_[a + .05 - (a + .05) * k, k * 0 + y, z], .036, "cable", 10)
        lathe(s, (a, y, float(rz(0)) + .075), [-1, 0, 0], [(.058, -.02), (.058, .05), (.046, .07), (.038, .10)], "cover_foot", 12)
    return s


def roof_cable(sh, d0, d1):
    """屋根の中央を通るケーブル。d0〜d1 は選ばれている車両の座標"""
    s, z = Soup(), float(roof(sh)(0)) + .040
    x = np.linspace(S.X_TIP - d0, S.X_TIP - d1, 14)
    tube(s, np.c_[x, x * 0, x * 0 + z], .030, "cable", 8)
    for q in np.arange(min(x) + .5, max(x) - .2, 1.0):
        box(s, (q, 0, z - .012), EYE, (.030, .085, .030), "alu", .006)
    return s
