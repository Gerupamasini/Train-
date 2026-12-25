"""N700A の小さな画像をコードで描く（numpy + Pillow）。

  mark        ロゴ、車号、号車札、禁煙、JR マーク、編成番号の透過画像
  led*        行先と座席種別の表示器（実物と同じドット表示）
  seat, floor モケットと床の柄
  grime       塗装に掛ける汚れと影
  shade       外板どうしの遮り（AO）
  glow        灯室の壁に広がる前照灯の光

2 種類のロゴ（大きな A = 1000 番台、小さな A = 改造車）は、写真を真横から見た形に直して輪郭を
読み取った点で、ベクトルとして描く。
"""
import os

import bpy
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from scipy.interpolate import RegularGridInterpolator
from scipy.ndimage import distance_transform_edt, gaussian_filter

import spec as S
import surf

LATIN = "/usr/share/fonts/truetype/liberation/LiberationSans-%s.ttf"
KANJI = "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf"
ATLAS = (2640, 1200)
RECT = {   # 名前: (x, y, 幅, 高さ)
    "logo": (0, 0, 2044, 1190), "car_no": (2060, 0, 264, 270), "nosmoke": (2060, 290, 220, 220), "jr": (2300, 290, 300, 150),
    "number": (2060, 530, 560, 100), "unit": (2060, 650, 240, 110), "unit_small": (2320, 650, 240, 90), "unit_front": (2060, 780, 420, 150),
}
SS = 2                                                      # 縮小前の倍率
PAPER = S.WHITE
INK = (20, 22, 30)
JR_COL = (222, 74, 30)

# ---- 大きな A [写真]。単位は 0.1 画素（真横写真の 1 画素 = 1.67 cm）、原点は画素 (1580, 165) -----------
BIG_ORG, BIG_K = (100.0, 40.0), 1.4
BIG_A = [(706, 598), (1492, 75), (1132, 873), (943, 873), (985, 757), (1060, 603), (1172, 345), (1192, 300), (770, 598)]
BIG_LINES = [[(795, 600), (1180, 328), (1172, 345), (808, 600)], [(1522, 55), (1530, 55), (1160, 873), (1148, 873)], [(573, 773), (588, 773), (494, 853), (483, 853)]]
BIG_THIN = [(446, 814.7), (455.7, 814.7), (500, 773), (545, 773), (457, 855.8), (446, 855.8)]    # 細帯の終わりから斜めに折れ上がる端
BIG_N = [(263, 610), (345, 610), (367, 675), (403, 610), (487, 610), (403, 759), (320, 759), (297, 690), (262, 759), (178, 759)]
BIG_7 = [(507, 610), (700, 610), (680, 640), (600, 690), (560, 720), (525, 760), (441, 762), (470, 715), (520, 675), (580, 648), (488, 648)]
BIG_0A = [(760, 612), (850, 612), (885, 620), (900, 640), (885, 690), (855, 730), (820, 740), (660, 740), (630, 730), (625, 710), (645, 670), (680, 640), (700, 622), (730, 613)]
BIG_0A_IN = [(760, 630), (795, 630), (800, 645), (755, 722), (722, 722), (722, 705)]
BIG_0B = [(985, 612), (1085, 612), (1120, 622), (1130, 645), (1115, 690), (1080, 730), (1040, 740), (885, 740), (862, 732), (860, 710), (880, 670), (920, 635), (950, 618)]
BIG_0B_IN = [(990, 630), (1025, 630), (1028, 645), (980, 725), (945, 725), (948, 705)]
BIG_RAMP = [(75, (4, 62, 168)), (350, (0, 102, 182)), (500, (18, 146, 194)), (585, (120, 196, 212)), (628, (214, 230, 234)), (690, (120, 146, 190)), (745, (30, 62, 140)), (873, (24, 58, 134))]

# ---- 小さな A [写真]。単位は 1/11 画素、原点は画素 (1595, 168) --------------------------------------
SM_ORG, SM_K = (55.0, 55.0), 1.47
SM_N = [(92, 372), (155, 243), (325, 188), (352, 268), (412, 160), (508, 150), (418, 372), (282, 372), (247, 285), (206, 372)]
SM_ARC = [(470, 152), (600, 118), (720, 98), (860, 91), (980, 95), (1098, 111), (980, 104), (860, 104), (720, 114), (600, 138), (506, 162)]
SM_7 = [(505, 165), (770, 165), (760, 200), (690, 232), (640, 262), (600, 310), (553, 372), (432, 372), (500, 290), (560, 245), (600, 212), (500, 212)]
SM_0A = [(790, 165), (940, 165), (985, 172), (1002, 195), (985, 240), (940, 300), (905, 325), (860, 332), (720, 332), (680, 325), (663, 300), (690, 250), (730, 215), (760, 190)]
SM_0A_IN = [(848, 188), (890, 188), (830, 312), (785, 312)]
SM_0B = [(1050, 165), (1215, 165), (1262, 175), (1275, 198), (1255, 250), (1215, 300), (1175, 325), (1120, 332), (985, 332), (945, 325), (935, 310), (960, 260), (1000, 200), (1020, 178)]
SM_0B_IN = [(1115, 188), (1160, 188), (1095, 312), (1048, 312)]
SM_A = [(1200, 392), (1300, 275), (1326, 275), (1318, 392), (1262, 392), (1283, 316), (1224, 392)]
SM_BAR = [(1244, 349), (1398, 358), (1398, 363), (1244, 365)]
SM_RAMP = [(150, (8, 86, 178)), (230, (0, 122, 192)), (268, (20, 168, 206)), (283, (120, 208, 212)), (297, (232, 240, 240)), (318, (214, 226, 230)), (326, (20, 116, 140)), (372, (0, 122, 178)), (395, (8, 80, 150))]


class Canvas:
    def __init__(self, name, org, k):
        self.w, self.h = RECT[name][2:]
        self.org, self.k = org, k
        self.im = Image.new("RGBA", (self.w * SS, self.h * SS), (*PAPER, 0))

    def px(self, p):
        return (np.asarray(p, float) - self.org) * self.k * SS

    def mask(self, *polys, holes=()):
        m = Image.new("L", self.im.size, 0)
        d = ImageDraw.Draw(m)
        for q, f in [(p, 255) for p in polys] + [(p, 0) for p in holes]:
            d.polygon([tuple(v) for v in self.px(q)], fill=f)
        return m

    def paint(self, mask, col):
        """col: 色、または (H, W, 3) の配列"""
        src = Image.new("RGB", self.im.size, col) if isinstance(col, tuple) else Image.fromarray(np.uint8(col), "RGB")
        rgb, al = self.im.convert("RGB"), self.im.getchannel("A")
        # 透明なところは色を混ぜない（縁が濁らない）
        rgb = Image.composite(src, rgb, ImageChops.lighter(mask, ImageChops.multiply(mask.point(lambda v: 255 if v else 0), al.point(lambda v: 0 if v else 255))))
        self.im = Image.merge("RGBA", (*rgb.split(), ImageChops.lighter(al, mask)))

    def ramp(self, stops):
        """縦方向のグラデーション"""
        v = np.arange(self.im.height) / (self.k * SS) + self.org[1]
        s = [a for a, _ in stops]
        c = np.stack([np.interp(v, s, [q[i] for _, q in stops]) for i in range(3)], -1)
        return np.broadcast_to(c[:, None], (self.im.height, self.im.width, 3))

    def shade(self, mask, dx, dy, blur):
        """左上の縁に付く暗い影（マスクから、ずらしてぼかしたマスクを引く）"""
        k = self.k * SS
        o = ImageChops.offset(mask, int(dx * k), int(dy * k)).filter(ImageFilter.GaussianBlur(blur * k))
        return ImageChops.multiply(mask, ImageChops.invert(o))

    def text(self, box, s, font, col):
        """文字列を枠 (x0, y0, x1, y1) にぴったり合わせて描く"""
        f = ImageFont.truetype(font, 160)
        t = Image.new("L", (160 * max(2, len(s)), 300), 0)
        ImageDraw.Draw(t).text((40, 40), s, font=f, fill=255)
        t = t.crop(t.getbbox())
        (x0, y0), (x1, y1) = self.px(box[:2]), self.px(box[2:])
        m = Image.new("L", self.im.size, 0)
        m.paste(t.resize((max(1, int(x1 - x0)), max(1, int(y1 - y0))), Image.LANCZOS), (int(x0), int(y0)))
        self.paint(m, col)

    def image(self):
        return self.im.resize((self.w, self.h), Image.BOX)


def grow(m, r):
    """r 画素だけ太らせる（角は丸くなる）"""
    a = distance_transform_edt(np.asarray(m) < 128)
    return Image.fromarray(np.uint8(np.clip(r + .5 - a, 0, 1) * 255))


def soft(pts, closed=True, n=6):
    """折れ線の角を少しだけ丸める（Chaikin）"""
    p = np.array(pts, float)
    for _ in range(2):
        q = np.roll(p, -1, 0)
        p = np.stack([p * .75 + q * .25, p * .25 + q * .75], 1).reshape(-1, 2)
    return p


def logo_big():
    c = Canvas("logo", BIG_ORG, BIG_K)
    a = c.mask(BIG_A)
    c.paint(grow(a, 9 * BIG_K * SS), PAPER)
    for ln in BIG_LINES:
        c.paint(c.mask(ln), INK)
    c.paint(c.mask(BIG_THIN), S.BLUE)
    c.paint(a, c.ramp(BIG_RAMP))
    c.paint(c.shade(a, 9, 9, 3.5), INK)
    letters = [(BIG_N, None), (BIG_7, None), (soft(BIG_0B), BIG_0B_IN), (soft(BIG_0A), BIG_0A_IN)]
    c.paint(grow(c.mask(*[q for q, _ in letters]), 11 * BIG_K * SS), PAPER)
    for q, hole in letters:                                 # 左の字ほど上に重なり、字の間に白い縁が残る
        m = c.mask(q, holes=() if hole is None else (soft(hole),))
        c.paint(grow(c.mask(q), 7 * BIG_K * SS), PAPER)
        c.paint(ImageChops.offset(m, int(-6 * BIG_K * SS), int(4 * BIG_K * SS)), INK)
        c.paint(m, S.BLUE)
    c.text((548, 750, 966, 767), "SHINKANSEN series N700 Advanced", LATIN % "BoldItalic", (26, 40, 92))
    return c.image()


def logo_small():
    c = Canvas("logo", SM_ORG, SM_K)
    letters = [(SM_N, None), (SM_7, None), (soft(SM_0B), SM_0B_IN), (soft(SM_0A), SM_0A_IN)]
    c.paint(grow(c.mask(*[q for q, _ in letters], SM_A, SM_ARC), 9 * SM_K * SS), PAPER)
    c.paint(c.mask([(560, 356), (1215, 356), (1215, 363), (560, 363)]), (168, 172, 180))
    c.paint(c.mask(soft(SM_ARC)), (52, 66, 110))
    for q, hole in letters:
        m = c.mask(q, holes=() if hole is None else (soft(hole),))
        c.paint(grow(c.mask(q), 7 * SM_K * SS), PAPER)
        c.paint(m, c.ramp(SM_RAMP))
        c.paint(c.shade(m, 7, 6, 3), (18, 40, 92))
    a = c.mask(SM_A, SM_BAR)
    c.paint(a, c.ramp([(275, (10, 92, 170)), (392, (8, 74, 140))]))
    c.paint(c.shade(a, 5, 5, 2), (18, 40, 92))
    return c.image()


def jr(im, d, col):
    """JR マーク"""
    k = im.height / 100.0
    q = lambda pts: [(x * k, y * k) for x, y in pts]
    J = [(66, 6), (84, 6), (84, 62), (80, 80), (68, 92), (50, 96), (10, 96), (10, 80), (46, 80), (60, 76), (66, 64)]
    R = [(92, 96), (92, 6), (160, 6), (178, 12), (186, 26), (186, 38), (178, 52), (162, 58), (190, 96), (168, 96), (138, 56), (138, 44), (156, 42), (166, 34), (166, 28), (158, 22), (110, 22), (110, 96)]
    d.polygon(q(J), fill=(*col, 255))
    d.polygon(q(R), fill=(*col, 255))


def _small(name, bg=(255, 255, 255, 0)):
    w, h = RECT[name][2:]
    im = Image.new("RGBA", (w * SS, h * SS), bg)
    return im, ImageDraw.Draw(im), w * SS, h * SS


def _fit(d, box, s, font, col, k=1.0):
    x0, y0, x1, y1 = box
    sz = int((y1 - y0) * 1.3 * k)
    f = ImageFont.truetype(font, sz)
    while d.textlength(s, font=f) > (x1 - x0) and sz > 6:
        sz -= 2
        f = ImageFont.truetype(font, sz)
    d.text(((x0 + x1) / 2, (y0 + y1) / 2), s, font=f, fill=col, anchor="mm")


def mark_atlas(var):
    v = S.VARIANTS[var]
    A = Image.new("RGBA", ATLAS, (*PAPER, 0))

    def put(name, im):
        x, y, w, h = RECT[name]
        A.paste(im if im.size == (w, h) else im.resize((w, h), Image.BOX), (x, y))
    put("logo", logo_big() if v["logo"] == "big" else logo_small())
    plate = (44, 88, 148)
    im, d, w, h = _small("car_no", (*plate, 0))
    d.rounded_rectangle((3, 3, w - 3, h - 3), 34, fill=(*plate, 255))
    _fit(d, (0, 6, w, h + 6), "1", LATIN % "Bold", (250, 251, 251, 255), .72)
    put("car_no", im)
    red = (190, 62, 56, 255)
    im, d, w, h = _small("nosmoke", (*red[:3], 0))
    d.ellipse((6, 6, w - 6, h - 6), fill=red)
    d.ellipse((38, 38, w - 38, h - 38), fill=(246, 246, 244, 255))
    d.rectangle((96, 214, 268, 250), fill=(64, 60, 60, 255))
    d.rectangle((280, 214, 318, 250), fill=red)
    d.line([(300, 196), (300, 170), (270, 160), (270, 128)], fill=(64, 60, 60, 255), width=12)
    d.line((92, 92, w - 92, h - 92), fill=red, width=32)
    put("nosmoke", im)
    im, d, w, h = _small("jr", (*JR_COL, 0))
    jr(im, d, JR_COL)
    put("jr", im)
    ink = (74, 80, 88)
    im, d, w, h = _small("number", (*ink, 0))
    _fit(d, (0, 0, w, h), v["number"], LATIN % "Bold", (*ink, 255), .95)
    put("number", im)
    for n, col, k in (("unit", (244, 246, 246), .9), ("unit_small", ink, .8), ("unit_front", (176, 224, 206), .85)):
        im, d, w, h = _small(n, (*col, 0))
        _fit(d, (0, 0, w, h), v["unit"] if n != "unit_small" else v["unit"][0] + " " + v["unit"][1:], LATIN % "Bold", (*col, 255), k)
        put(n, im)
    return A


def led(kind):
    """フルカラー LED の表示器。1 ドットずつ描く"""
    kj = lambda n: ImageFont.truetype(KANJI, n)
    la = lambda n: ImageFont.truetype(LATIN % "Bold", n)
    if kind == "led":
        n = (160, 46)
        im = Image.new("RGB", n, (4, 4, 5))
        d = ImageDraw.Draw(im)
        d.fontmode = "1"
        d.rectangle((3, 3, 61, 24), fill=(255, 200, 24))
        d.text((32, 14), "のぞみ", font=kj(18), fill=(8, 8, 8), anchor="mm")
        d.text((32, 35), "1 号", font=kj(17), fill=(255, 200, 24), anchor="mm")
        d.text((112, 14), "博  多", font=kj(21), fill=(250, 250, 250), anchor="mm")
        d.text((112, 35), "自由席", font=kj(17), fill=(255, 150, 40), anchor="mm")
    else:
        n = (66, 26)
        im = Image.new("RGB", n, (4, 4, 5))
        d = ImageDraw.Draw(im)
        d.fontmode = "1"
        d.text((33, 13), "自由席", font=kj(20), fill=(255, 150, 40), anchor="mm")
    k = 8
    a = np.asarray(im, float).repeat(k, 0).repeat(k, 1)
    q = np.arange(k) - (k - 1) / 2
    a = a * np.tile(np.clip(1.3 - 0.085 * (q[:, None] ** 2 + q[None] ** 2), 0.10, 1.0), (n[1], n[0]))[..., None]
    out = Image.new("RGB", (int(n[0] * k * 1.02), int(n[1] * k * 1.05)), (5, 5, 6))
    out.paste(Image.fromarray(np.uint8(a)), ((out.width - n[0] * k) // 2, (out.height - n[1] * k) // 2))
    return out


def moquette():
    """普通車のモケット: 青緑の地に、短い水色の横線（継ぎ目なく並ぶ）[写真]"""
    n = 512
    rng = np.random.default_rng(700)
    yy, xx = np.mgrid[0:n, 0:n]
    w = .93 + .07 * np.sign(np.sin(np.pi * xx / 2 + .4) * np.sin(np.pi * yy / 2 + .4)) + .05 * (rng.random((n, n)) - .5)
    a = np.array([10, 92, 150.0]) * np.ones((n, n, 1))
    for _ in range(520):
        x, y, L = rng.integers(n), rng.integers(n // 8) * 8, rng.integers(14, 46)
        c = [(86, 186, 202), (40, 140, 186), (6, 66, 122), (6, 66, 122), (30, 124, 176)][rng.integers(5)]
        a[np.ix_((y + np.arange(3)) % n, (x + np.arange(L)) % n)] = c
    return Image.fromarray(np.uint8(np.clip(a * w[..., None], 0, 255)))


def floor_tile():
    """通路の床: 茶色の地に、黄土色の四角が並ぶ [写真]"""
    n, m = 512, 6
    rng = np.random.default_rng(7)
    s = n / m
    yy, xx = np.mgrid[0:n, 0:n]
    a = np.array([104, 84, 52.0]) * np.ones((n, n, 1))
    i, j = (xx // s).astype(int), (yy // s).astype(int)
    fx, fy = xx % s / s, yy % s / s
    sq = (fx > .20) & (fx < .80) & (fy > .20) & (fy < .80)
    a[sq & ((i + j) % 2 == 0)] = (176, 146, 94)
    a[sq & ((i + j) % 2 == 1)] = (146, 118, 74)
    g = np.asarray(Image.fromarray(np.uint8(rng.random((n // 2, n // 2)) * 255)).resize((n, n), Image.BICUBIC), float) / 255
    return Image.fromarray(np.uint8(np.clip(a * (.88 + .24 * g)[..., None], 0, 255)))


def _noise(h, w, cells, rng):
    g = rng.random((cells[0] + 2, cells[1] + 2))
    return np.asarray(Image.fromarray(np.uint8(g * 255)).resize((w, h), Image.BICUBIC), float) / 255


def grime(sh):
    """塗装に掛ける画像。屋根の茶色い汚れ（パンタグラフと架線の摩耗粉）、床下カバーの砂ぼこり、縁の影。
    鼻先は d の方向に模様が伸びてしまうので汚さない。
    横 = d / TEX_D、縦 = 屋根の中心からの弧長 / TEX_S (surf.Shell.tex と同じ)"""
    W, H = 4096, 1024
    rng = np.random.default_rng(700)
    d = (np.arange(W) + .5) / W * surf.TEX_D
    s = (np.arange(H) + .5) / H * surf.TEX_S
    i = np.clip(np.searchsorted(sh.d, d), 0, len(sh.d) - 1)
    z = np.stack([np.interp(s, sh.s[k], sh.G[k, :, 2]) for k in i], 1)
    y = np.stack([np.interp(s, sh.s[k], sh.G[k, :, 1]) for k in i], 1)
    D = np.broadcast_to(d, (H, W))
    up = np.broadcast_to(s[:, None], (H, W)) < 2.6
    n1, n2, st = _noise(H, W, (10, 60), rng), _noise(H, W, (16, 110), rng), _noise(H, W, (260, 24), rng)
    # 屋根（前面窓の後ろから始まり、肩で消える）
    r = np.clip((D - 5.6) / 2.6, 0, 1) * np.clip((1.36 - y) / .34, 0, 1) * up
    roof = r * (.065 + .07 * n1 + .05 * st)
    # 床下カバーと裾
    low = np.clip((.80 - z) / .45, 0, 1) * np.clip((D - 1.2) / 5, 0, 1) * ~up
    dust = low * (.10 + .14 * n1 + .07 * n2)
    for c in S.BOGIE_D:
        dust += .15 * np.clip(1.15 - np.hypot((D - c) / 2.4, (z - .30) / .45), 0, 1) * (.4 + .8 * n2) * ~up
    dust += .035 * np.clip((1.5 - z) / .6, 0, 1) * np.clip(D - 1, 0, 1) * n1 * ~up
    a = np.zeros((H, W))

    def edge(x0, x1, z0, z1, w, k, r=.07):
        ax, az = np.maximum(x0 - D, D - x1) + r, np.maximum(z0 - z, z - z1) + r                 # 角の丸い四角までの距離
        o = np.hypot(np.maximum(ax, 0), np.maximum(az, 0)) + np.minimum(np.maximum(ax, az), 0) - r
        return k * np.exp(-(o / w) ** 2) * (y > 1.0)
    for q in (S.CREW_DOOR, S.DOOR_F, S.DOOR_R):
        a = np.maximum(a, edge(*q[:4], .022, .10))
    for c in S.WINDOWS:
        a = np.maximum(a, edge(c - S.WIN_W / 2, c + S.WIN_W / 2, *S.WIN_Z, .020, .08, S.WIN_R))
    tone = np.array([[.62, 1.0, 1.38], [.70, 1.0, 1.30]])               # 屋根の薄いベージュ [写真 783-4004]、砂ぼこり（赤は残り、青が減る）
    g = 1 - roof[..., None] * tone[0] - dust[..., None] * tone[1] - a[..., None]
    return Image.fromarray(np.uint8(np.clip(g, .30, 1.0) * 255))


def glow():
    """灯室の壁に広がる前照灯の光。灯のまわりほど明るく、下の壁の中ほどに照り返しがある [写真 P02・P06・P09]"""
    x0, x1, z0, z1 = S.GLOW
    d, z = np.meshgrid(x0 + (np.arange(384) + .5) / 384 * (x1 - x0), z1 - (np.arange(96) + .5) / 96 * (z1 - z0))
    g = .012 + .035 * np.exp(-((1.70 - d) / .55) ** 2)
    for ld, _, lz, r in S.LAMPS:
        o = np.maximum(np.hypot((d - ld) * .55, z - lz) - r * .8, 0)
        g += .40 * np.exp(-o / .012) + .07 * np.exp(-o / .045)
    g += .60 * np.exp(-((d - 1.10) / .055) ** 2 - ((z - 1.292) / .016) ** 2) + .08 * np.exp(-((d - 1.12) / .13) ** 2 - ((z - 1.292) / .035) ** 2)
    g = np.clip(g, 0, 1)[..., None] * np.array([1.0, .97, .84])
    return Image.fromarray(np.uint8(np.clip(g, 0, 1) ** (1 / 2.2) * 255))


def shade(sh):
    """外板どうしの遮り（アンビエントオクルージョン）。翼と運転台のあいだの谷や、裾の内側に入る影。
    外板の表から、余弦で重みを付けた 96 本の線を飛ばして、外板に当たらない割合を求める。画像の軸は grime と同じ"""
    W, H = 2048, 512
    y, x = sh.G[..., 1], sh.G[..., 0]
    i = np.unique(np.r_[np.searchsorted(sh.d, np.r_[0:.6:.06, .6:11:.08, 11:27.3:.5]), len(sh.d) - 1])
    j = np.unique(np.linspace(0, len(sh.q) - 1, 121).astype(int))
    V = sh.G[np.ix_(i, j)]
    a, b = len(i), len(j)
    V = np.concatenate([V.reshape(-1, 3), V.reshape(-1, 3) * [1, -1, 1]])
    k = (np.arange(a - 1)[:, None] * b + np.arange(b - 1)).ravel()
    F = np.stack([k, k + 1, k + b + 1, k + b], 1)
    tree = BVHTree.FromPolygons(V.tolist(), np.vstack([F, F + a * b]).tolist())
    m = 96
    u, ph = (np.arange(m) + .5) / m, np.arange(m) * np.pi * (3 - 5 ** .5)                # 黄金角のらせん
    ray = np.stack([np.sqrt(u) * np.cos(ph), np.sqrt(u) * np.sin(ph), np.sqrt(1 - u)], 1)
    dd = np.r_[.02, .15:1:.12, 1:11:.10, 11:27.4:.6]
    ss = np.linspace(.01, 1, 72)
    T = np.empty((len(ss), len(dd)))
    for c, d in enumerate(dd):
        r = min(np.searchsorted(sh.d, d), len(sh.d) - 1)
        pt = np.stack([np.full(len(ss), d), np.interp(ss * sh.s[r, -1], sh.s[r], sh.q)], 1)
        P, N = sh.pos(pt), sh.nor(pt)
        t = np.cross(N, [1.0, 0, 0]) + 1e-9
        t /= np.linalg.norm(t, axis=1)[:, None]
        e = np.cross(N, t)
        D = t[:, None] * ray[None, :, :1] + e[:, None] * ray[None, :, 1:2] + N[:, None] * ray[None, :, 2:]
        for g in range(len(ss)):
            o = Vector(P[g] + N[g] * .012)
            T[g, c] = sum(tree.ray_cast(o, Vector(q), 8.0)[0] is None for q in D[g].tolist()) / m
    T = gaussian_filter(T, (1.0, .8), mode="nearest")
    d, s = (np.arange(W) + .5) / W * surf.TEX_D, (np.arange(H) + .5) / H * surf.TEX_S
    L = np.interp(d, sh.d, sh.s[:, -1])
    f = RegularGridInterpolator((ss, dd), T, bounds_error=False, fill_value=None)
    A = f(np.stack([np.clip(s[:, None] / L, ss[0], 1), np.broadcast_to(np.clip(d, dd[0], dd[-1]), (H, W))], -1))
    return Image.fromarray(np.uint8(np.clip(A, .2, 1.0) * 255))


def build(var, sh, outdir):
    """画像を outdir に書き、{名前: bpy の画像} を返す"""
    os.makedirs(outdir, exist_ok=True)
    ims = {"mark": mark_atlas(var), "led": led("led"), "led_small": led("led_small"), "seat": moquette(), "floor": floor_tile(), "grime": grime(sh), "shade": shade(sh), "glow": glow()}
    out = {}
    for k, im in ims.items():
        path = os.path.join(outdir, f"n700a_{var}_{k}.png" if k == "mark" else f"n700a_{k}.{'jpg' if k in ('grime', 'shade') else 'png'}")
        im.save(path, quality=90)
        b = bpy.data.images.load(path, check_existing=True)
        b.name = os.path.basename(path)
        out[k] = b
    return out


def rect_uv(name):
    """画像の中の (u0, v0, u1, v1)（v は上向き）"""
    x, y, w, h = RECT[name]
    return x / ATLAS[0], 1 - (y + h) / ATLAS[1], (x + w) / ATLAS[0], 1 - y / ATLAS[1]
