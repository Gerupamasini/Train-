"""E2 系の小さな画像をコードで描く（numpy + Pillow）。

  mark        エンブレム、車号、号車札、禁煙、四つ葉、編成番号の透過画像
  led*        行先と座席種別の表示器（3 色 LED のドット表示）
  seat_*      モケット（普通車の緑・紫・青と、グリーン車の灰色）
  floor       普通車の通路の床。carpet はグリーン車
  grime       塗装に掛ける汚れと影。縦に ROWS 段、車体の種類ごとに 1 段

2 種類のエンブレム（そよ風、りんご）は、写真を真横から見た形に直して輪郭を読み取った点で、ベクトルとして描く。
"""
import os

import bpy
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
from scipy.interpolate import CubicSpline

import spec as S
import surf

LATIN = "/usr/share/fonts/truetype/liberation/LiberationSans-%s.ttf"
KANJI = "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf"
ATLAS = (2640, 1400)
RECT = {   # 名前: (x, y, 幅, 高さ)
    "emblem": (0, 0, 2044, 1388), **{f"no{i + 1}": (2056 + 116 * (i % 5), 110 * (i // 5), 110, 104) for i in range(10)},
    "nosmoke": (2056, 226, 150, 150), "round": (2216, 226, 120, 120), "unit_front": (2346, 226, 290, 104), "unit": (2346, 340, 200, 92),
    "clover": (2056, 440, 260, 280), **{f"mark{i + 1}": (2056 + 292 * (i % 2), 740 + 62 * (i // 2), 284, 46) for i in range(10)},
}
MARK_W = .055                                               # 車号の 1 文字の幅 [m] [写真]
SS = 2                                                      # 縮小前の倍率
PAPER = S.WHITE
JR_GREEN = (0, 128, 72)

# ---- そよ風 [写真 147、7 号車の同じ図柄]。s = 図柄の右向き [m]、z = レール上面から [m]（位置と大きさは spec.EMBLEM で合わせる） ----
FEATHERS = [
    ((96, 92, 172), [(.088, 3.455), (-.015, 3.396), (-.17, 3.286), (-.282, 3.189), (-.555, 2.924), (-.739, 2.759)],
     [(-.739, 2.759), (-.583, 2.868), (-.37, 3.032), (-.247, 3.139), (-.081, 3.301), (.088, 3.455)]),
    ((88, 80, 176), [(.162, 3.249), (.088, 3.225), (-.066, 3.161), (-.192, 3.098), (-.359, 2.998), (-.487, 2.909), (-.75, 2.719), (-.919, 2.616)],
     [(-.919, 2.616), (-.715, 2.709), (-.456, 2.851), (-.194, 3.029), (.04, 3.177), (.162, 3.249)]),
    ((152, 78, 142), [(.13, 2.942), (-.022, 2.920), (-.171, 2.894), (-.303, 2.859), (-.442, 2.812), (-.61, 2.736), (-.807, 2.633), (-.953, 2.564), (-1.066, 2.513), (-1.171, 2.472)],
     [(-1.171, 2.472), (-1.039, 2.506), (-.874, 2.552), (-.709, 2.605), (-.564, 2.661), (-.398, 2.742), (-.235, 2.814), (-.101, 2.870), (.13, 2.942)]),
    ((200, 52, 90), [(-.04, 2.587), (-.162, 2.606), (-.339, 2.616), (-.476, 2.610), (-.619, 2.592), (-.803, 2.549), (-.989, 2.489), (-1.253, 2.402), (-1.402, 2.363), (-1.534, 2.337)],
     [(-1.534, 2.337), (-1.302, 2.344), (-1.028, 2.377), (-.836, 2.415), (-.562, 2.495), (-.377, 2.541), (-.226, 2.566), (-.04, 2.587)]),
    ((224, 106, 92), [(-.194, 2.236), (-.327, 2.289), (-.514, 2.334), (-.685, 2.358), (-.843, 2.365), (-1.025, 2.355), (-1.256, 2.323), (-1.507, 2.282), (-1.697, 2.259), (-1.977, 2.251)],
     [(-1.977, 2.251), (-1.779, 2.216), (-1.627, 2.203), (-1.403, 2.196), (-1.158, 2.206), (-.805, 2.250), (-.606, 2.263), (-.399, 2.260), (-.194, 2.236)]),
]
BREEZE_TEXT = (-1.43, -.17, 2.030, 2.115)
# ---- りんご [写真 195]。真横に直した画像の画素。s = x / 500 - 1.6、z = 3.6 - y / 500 --------------------------
APPLE_TOP = [212, 257, 301, 344, 385, 426, 465, 504, 542, 578]                              # 横縞の上端
APPLE_L = [(330, 307), (297, 285), (277, 271), (268, 266), (266, 267), (269, 274), (276, 285), (289, 298), (305, 322), (328, 348)]             # 左端の上・下の角
APPLE_1 = [790, 828, 855, 873, 885, 890, 893, 890, 883, 870]                                # 細くなるところ
APPLE_2 = [955, 990, 1018, 1035, 1043, 1050, 1050, 1045, 1035, 1022]
APPLE_R = [1110, 1150, 1175, 1192, 1202, 1207, 1207, 1202, 1192, 1178]
APPLE_RAMP = [(265, (200, 58, 128)), (380, (202, 40, 104)), (480, (178, 24, 58)), (560, (196, 48, 48)), (650, (222, 118, 48)), (820, (212, 196, 30)), (950, (164, 192, 36)), (1080, (110, 170, 60)), (1207, (52, 150, 84))]


class Canvas:
    """エンブレムの画像。座標は (s, z) [m]"""

    def __init__(self, var):
        self.w, self.h = RECT["emblem"][2:]
        e = S.EMBLEM[var]
        self.s0, self.z1 = e["box"][0], e["box"][3]
        self.k = np.array([self.w / (e["box"][1] - e["box"][0]), self.h / (e["box"][3] - e["box"][2])]) * SS
        self.im = Image.new("RGBA", (self.w * SS, self.h * SS), (*PAPER, 0))

    def px(self, p):
        p = np.asarray(p, float).reshape(-1, 2)
        return np.stack([p[:, 0] - self.s0, self.z1 - p[:, 1]], 1) * self.k

    def mask(self, *polys):
        m = Image.new("L", self.im.size, 0)
        d = ImageDraw.Draw(m)
        for p in polys:
            d.polygon([tuple(v) for v in self.px(p)], fill=255)
        return m

    def paint(self, mask, col):
        """col: 色、または (H, W, 3) の配列。透明なところは色を混ぜない（縁が濁らない）"""
        src = Image.new("RGB", self.im.size, col) if isinstance(col, tuple) else Image.fromarray(np.uint8(col), "RGB")
        rgb, al = self.im.convert("RGB"), self.im.getchannel("A")
        rgb = Image.composite(src, rgb, mask.point(lambda v: 255 if v else 0))
        self.im = Image.merge("RGBA", (*rgb.split(), ImageChops.lighter(al, mask)))

    def ramp(self, stops):
        """横方向のグラデーション。stops = [(s, 色)]"""
        v = np.arange(self.im.width) / self.k[0] + self.s0
        c = np.stack([np.interp(v, [a for a, _ in stops], [q[i] for _, q in stops]) for i in range(3)], -1)
        return np.broadcast_to(c[None], (self.im.height, self.im.width, 3))

    def text(self, box, s, font, col):
        """文字列を枠 (s0, s1, z0, z1) にぴったり合わせて描く"""
        f = ImageFont.truetype(font, 160)
        t = Image.new("L", (160 * max(2, len(s)), 300), 0)
        ImageDraw.Draw(t).text((40, 40), s, font=f, fill=255)
        self.stamp(box, t.crop(t.getbbox()), col)

    def stamp(self, box, t, col):
        (x0, y0), (x1, y1) = self.px([(box[0], box[3]), (box[1], box[2])])
        m = Image.new("L", self.im.size, 0)
        m.paste(t.resize((max(1, int(x1 - x0)), max(1, int(y1 - y0))), Image.LANCZOS), (int(x0), int(y0)))
        self.paint(m, col)

    def company(self, box, green, ink):
        """JR マークと社名"""
        s0, s1, z0, z1 = box
        t = Image.new("RGBA", (400, 200), (0, 0, 0, 0))
        jr(t, ImageDraw.Draw(t), green)
        t = t.getchannel("A")
        w = (s1 - s0) * .088
        self.stamp((s0, s0 + w, z0, z1), t.crop(t.getbbox()), green)
        self.text((s0 + w * 1.24, s1, z0 + .010, z1 - .010), "EAST JAPAN RAILWAY COMPANY", LATIN % "Bold", ink)

    def image(self):
        return self.im.resize((self.w, self.h), Image.BOX)


def smooth(p, n=60):
    p = np.asarray(p, float)
    t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1) ** .6)])
    return CubicSpline(t, p)(np.linspace(0, t[-1], n))


def breeze():
    c = Canvas("breeze")
    for col, up, low in FEATHERS:
        c.paint(c.mask(np.vstack([smooth(up), smooth(low)])), col)
    c.company(BREEZE_TEXT, JR_GREEN, (96, 92, 168))
    return c.image()


def apple():
    c = Canvas("apple")
    m = lambda p: np.stack([np.asarray(p, float)[:, 0] / 500 - 1.6, 3.6 - np.asarray(p, float)[:, 1] / 500], 1)

    def lobes(xs, y0, y1):
        """丸い山が並ぶ縁。谷 y0、山の頂 y1"""
        out = []
        for a, b in zip(xs[:-1], xs[1:]):
            t = np.linspace(0, np.pi, 24)
            out.append(np.stack([a + (b - a) * (1 - np.cos(t)) / 2, y0 + (y1 - y0) * np.sin(t)], 1))
        return np.vstack(out)
    shapes = []
    k = np.linspace(0, 1, 16)
    e0 = np.stack([350 + 50 * k, 193 - 25 * np.sin(k * np.pi / 2)], 1)                      # 帽子の左の肩
    e1 = np.stack([1000 + 75 * k, 168 + 27 * k ** 1.6], 1)
    shapes.append(np.vstack([e0, lobes([400, 525, 648, 772, 895, 1000], 168, 158), e1, [(350, 195)]]))
    ease = lambda x, y0, y1, w=34: np.stack([x + w * (k - .5), y0 + (y1 - y0) * (3 * k ** 2 - 2 * k ** 3)], 1)
    for y, (a, b), x1, x2, r in zip(APPLE_TOP, APPLE_L, APPLE_1, APPLE_2, APPLE_R):
        shapes.append(np.vstack([[(a, y), (r, y), (r + 5, y + 8)], ease(x2, y + 13, y + 8, 22)[::-1] * [1, 1], ease(x1, y + 27, y + 13)[::-1], [(b, y + 27)]]))
    shapes.append([(355, 614), (605, 614), (598, 619), (560, 635), (378, 635)])
    shapes.append([(392, 650), (535, 650), (530, 655), (498, 670), (420, 670)])
    h = np.stack([437 + 40 * k, 683 + 31 * np.sin(k * np.pi / 2)], 1)
    g = np.stack([1000 + 80 * k, 716 - 23 * k ** 1.4], 1)
    shapes.append(np.vstack([[(437, 683), (505, 690), (1080, 693)], g[::-1], lobes([477, 612, 718, 822, 925, 1000], 714, 721)[::-1], h[::-1]]))
    c.paint(c.mask(*[m(np.asarray(q, float) + [7, 9]) for q in shapes]), (150, 149, 146))
    c.paint(c.mask(*[m(q) for q in shapes]), c.ramp([(x / 500 - 1.6, q) for x, q in APPLE_RAMP]))
    c.company((556 / 500 - 1.6, 995 / 500 - 1.6, 3.6 - 768 / 500, 3.6 - 746 / 500), JR_GREEN, (128, 126, 122))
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
    put("emblem", breeze() if v["emblem"] == "breeze" else apple())
    plate, pale = (92, 116, 146), (196, 202, 212)
    for no, car in S.CARS[var].items():
        im, d, w, h = _small(f"no{no}", (*plate, 0))
        d.rectangle((2, 2, w - 3, h - 3), fill=(*plate, 255))
        _fit(d, (8, 4, w - 8, h + 4), str(no), LATIN % "Bold", (248, 250, 250, 255), .74)
        put(f"no{no}", im)
        # 車号: 枠いっぱいに伸ばして描く（板の大きさは文字数で決まる）
        name = ("JR " if car["kind"][:4] in ("e223", "e224") else "") + car["form"]
        im, d, w, h = _small(f"mark{no}", (*pale, 0))
        f = ImageFont.truetype(LATIN % "Bold", 160)
        t = Image.new("L", (160 * len(name), 300), 0)
        ImageDraw.Draw(t).text((40, 40), name, font=f, fill=255)
        t = t.crop(t.getbbox()).resize((w - 8, h - 8), Image.LANCZOS)
        im.paste(Image.new("RGBA", t.size, (*pale, 255)), (4, 4))
        a = Image.new("L", im.size, 0)
        a.paste(t, (4, 4))
        im.putalpha(a)
        put(f"mark{no}", im)
    red = (190, 62, 56, 255)
    im, d, w, h = _small("nosmoke", (*red[:3], 0))
    k = w / 440
    q = lambda *a: tuple(x * k for x in a)
    d.ellipse(q(6, 6, 434, 434), fill=red)
    d.ellipse(q(42, 42, 398, 398), fill=(236, 236, 232, 255))
    d.rectangle(q(96, 214, 268, 250), fill=(64, 60, 60, 255))
    d.rectangle(q(280, 214, 318, 250), fill=red)
    d.line([q(300, 196), q(300, 170), q(270, 160), q(270, 128)], fill=(64, 60, 60, 255), width=int(12 * k))
    d.line(q(92, 92, 348, 348), fill=red, width=int(34 * k))
    put("nosmoke", im)
    im, d, w, h = _small("round", (*pale, 0))
    d.ellipse((8, 8, w - 8, h - 8), outline=(*pale, 255), width=20)
    d.line((w / 2, 46, w / 2, h - 46), fill=(*pale, 255), width=17)
    put("round", im)
    put("clover", clover())
    for n, col, k in (("unit", (224, 232, 232), .9), ("unit_front", (178, 226, 210), .85)):
        im, d, w, h = _small(n, (*col, 0))
        _fit(d, (0, 0, w, h), v["unit"][0] + " " + v["unit"][1:], LATIN % "BoldItalic", (*col, 255), k)
        put(n, im)
    return A


def clover():
    """グリーン車の四つ葉: 緑の 4 枚の葉と、下の細い文字 [写真 057]"""
    col = (98, 204, 92)
    im, d, w, h = _small("clover", (*col, 0))
    c, r = w / 2, w / 2 - 6
    for sx in (-1, 1):                                          # 葉は斜めの白い線で分かれた、上下左右の 4 枚
        for ax in (0, 1):
            t = np.linspace(-np.pi / 4 + .015, np.pi / 4 - .015, 40)
            rad = r * (1.0 - .05 * np.exp(-(t / .14) ** 2)) / np.cos(np.clip(t, -.5, .5)) ** .8 * (1 - .17 * np.clip((np.abs(t) - .52) / .24, 0, 1) ** 2)
            p = np.stack([np.cos(t) * rad, np.sin(t) * rad], 1) * sx
            p = np.vstack([[(4 * sx, 0)], p])
            p = p if ax == 0 else p[:, ::-1]
            d.polygon([(c + x, c + y) for x, y in p], fill=(*col, 255))
    _fit(d, (6, w + 2, w - 6, h - 2), "GREEN CAR", LATIN % "Bold", (*col, 255), .9)
    return im


def led(kind, var):
    """3 色 LED の表示器。1 ドットずつ描く"""
    kj = lambda n: ImageFont.truetype(KANJI, n)
    name, no, dest = S.VARIANTS[var]["train"]
    amber, green = (255, 150, 30), (120, 230, 40)
    n = (128, 44) if kind == "led" else (56, 24)
    im = Image.new("RGB", n, (4, 4, 5))
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    if kind == "led":
        d.text((36, 13), name, font=kj(18), fill=green, anchor="mm")
        d.text((98, 13), no, font=kj(16), fill=amber, anchor="mm")
        d.text((64, 33), dest, font=kj(18), fill=amber, anchor="mm")
    else:
        d.text((28, 12), "指定席" if kind == "led_res" else "自由席", font=kj(17), fill=green if kind == "led_res" else amber, anchor="mm")
    k = 8
    a = np.asarray(im, float).repeat(k, 0).repeat(k, 1)
    q = np.arange(k) - (k - 1) / 2
    a = a * np.tile(np.clip(1.3 - 0.085 * (q[:, None] ** 2 + q[None] ** 2), 0.10, 1.0), (n[1], n[0]))[..., None]
    out = Image.new("RGB", (int(n[0] * k * 1.02), int(n[1] * k * 1.05)), (5, 5, 6))
    out.paste(Image.fromarray(np.uint8(a)), ((out.width - n[0] * k) // 2, (out.height - n[1] * k) // 2))
    return out


MOQUETTE = {   # 名前: (地の色, 明るい斑, 差し色)
    "seat_g": ((22, 62, 66), (34, 104, 104), (146, 66, 44)), "seat_p": ((50, 34, 66), (82, 52, 100), (142, 48, 76)), "seat_b": ((24, 38, 84), (40, 74, 132), (132, 62, 84)),
}


def moquette(kind):
    """普通車のモケット: 濃い地に、横に流れる雲形の斑と赤みの差し色 [写真 E226-301 の車内]"""
    n = 384
    base, light, accent = (np.array(c, float) for c in MOQUETTE[kind])
    rng = np.random.default_rng(sorted(MOQUETTE).index(kind) + 2)

    def field(cx, cy):
        """継ぎ目なくつながる、横に長い雑音"""
        fx, fy = np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n
        w = np.exp(-(fx[None] / cx) ** 2 - (fy[:, None] / cy) ** 2)
        f = np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n))) * w).real
        return f / f.std()
    a = np.ones((n, n, 1)) * base
    a[field(8, 26) > .35] = light
    a[field(9, 28) > 1.05] = base * .45
    a[field(9, 24) > 1.15] = accent
    return Image.fromarray(np.uint8(np.clip(a * (.86 + .28 * rng.random((n, n)))[..., None], 0, 255)))


def speckle(col, seed, cell=3, k=.40):
    """細かい斑。普通車の床は緑がかった灰色 [写真]、グリーン車の床は灰色のじゅうたん、座席は明るい灰色の織物 [推]"""
    n = 384
    rng = np.random.default_rng(seed)
    g = np.asarray(Image.fromarray(np.uint8(rng.random((n // cell, n // cell)) * 255)).resize((n, n), Image.BICUBIC), float) / 255
    return Image.fromarray(np.uint8(np.clip(np.array(col, float) * (1 - k / 2 + k * g)[..., None], 0, 255)))


def _noise(h, w, cells, rng):
    g = rng.random((cells[0] + 2, cells[1] + 2))
    return np.asarray(Image.fromarray(np.uint8(g * 255)).resize((w, h), Image.BICUBIC), float) / 255


def grime(shells):
    """塗装に掛ける画像。屋根の茶色い汚れ（パンタグラフと架線の摩耗粉）、床下カバーの砂ぼこり、縁の影。
    鼻先は d の方向に模様が伸びてしまうので汚さない。shells = {号車: Shell}。車体の種類ごとに 1 段。
    横 = d / TEX_D、縦 = (段 + (屋根の中心からの弧長 + TEX_PAD) / TEX_S) / ROWS (surf.Shell.tex と同じ)"""
    W, H = 2048, 448
    out = np.full((H * surf.ROWS, W, 3), 255, np.uint8)
    done = set()
    for no, sh in shells.items():
        if sh.row in done:
            continue
        done.add(sh.row)
        S.use(no)
        out[H * sh.row:H * (sh.row + 1)] = _grime_row(sh, W, H, np.random.default_rng(700 + sh.row))
    return Image.fromarray(out)


def _grime_row(sh, W, H, rng):
    d = (np.arange(W) + .5) / W * surf.TEX_D
    s = (np.arange(H) + .5) / H * surf.TEX_S - surf.TEX_PAD
    i = np.clip(np.searchsorted(sh.d, d), 0, len(sh.d) - 1)
    z = np.stack([np.interp(s, sh.s[k], sh.G[k, :, 2]) for k in i], 1)
    y = np.stack([np.interp(s, sh.s[k], sh.G[k, :, 1]) for k in i], 1)
    D = np.broadcast_to(d, (H, W))
    up = np.broadcast_to(s[:, None], (H, W)) < 2.6
    n1, n2, st = _noise(H, W, (10, 60), rng), _noise(H, W, (16, 110), rng), _noise(H, W, (150, 24), rng)
    nose = np.clip((D - 4.6) / 2.6, 0, 1) if S.HEAD else 1.0
    # 屋根（先頭車では前面窓の後ろから始まり、肩で消える）
    r = nose * np.clip((1.36 - y) / .34, 0, 1) * up
    roof = r * (.075 + .08 * n1 + .06 * st)
    # 床下カバーと裾
    low = np.clip((.80 - z) / .45, 0, 1) * (np.clip((D - 1.2) / 5, 0, 1) if S.HEAD else 1.0) * ~up
    dust = low * (.10 + .14 * n1 + .07 * n2)
    for c in S.BOGIE_D:
        dust += .15 * np.clip(1.15 - np.hypot((D - c) / 2.4, (z - .30) / .45), 0, 1) * (.4 + .8 * n2) * ~up
    dust += .035 * np.clip((1.5 - z) / .6, 0, 1) * (np.clip(D - 1, 0, 1) if S.HEAD else 1.0) * n1 * ~up
    a = np.zeros((H, W))

    def edge(x0, x1, z0, z1, w, k):
        ax, az = np.maximum(x0 - D, D - x1), np.maximum(z0 - z, z - z1)
        o = np.hypot(np.maximum(ax, 0), np.maximum(az, 0)) + np.minimum(np.maximum(ax, az), 0)
        return k * np.exp(-(o / w) ** 2) * (y > 1.0)
    for q in ([S.CREW_DOOR] if S.HEAD else []) + [q["box"] for q in S.STYLE["doors"]]:
        a = np.maximum(a, edge(*q[:4], .022, .10))
    for q in S.WINDOWS:
        a = np.maximum(a, edge(*q[:4], .020, .08))
    tone = np.array([[.62, 1.0, 1.38], [.70, 1.0, 1.30]])               # 屋根の薄いベージュ [写真]、砂ぼこり（赤は残り、青が減る）
    g = 1 - roof[..., None] * tone[0] - dust[..., None] * tone[1] - a[..., None]
    return np.uint8(np.clip(g, .30, 1.0) * 255)


def build(var, shells, outdir, reuse=False):
    """画像を outdir に書き、{名前: bpy の画像} を返す。reuse なら、すでにあるファイルを描き直さない"""
    os.makedirs(outdir, exist_ok=True)
    make = {"mark": lambda: mark_atlas(var), "led": lambda: led("led", var), "led_small": lambda: led("led_small", var), "led_res": lambda: led("led_res", var),
            "floor": lambda: speckle((112, 112, 92), 7), "carpet": lambda: speckle((98, 96, 96), 8, 2, .30), "seat_gc": lambda: speckle((150, 146, 142), 9, 2, .34),
            "grime": lambda: grime(shells), **{k: lambda k=k: moquette(k) for k in MOQUETTE}}
    out = {}
    for k, f in make.items():
        path = os.path.join(outdir, f"e2_{var}_{k}.{'jpg' if k == 'grime' else 'png'}" if k in ("mark", "led", "grime") else f"e2_{k}.png")
        if not (reuse and os.path.exists(path)):
            f().save(path, quality=88)
        b = bpy.data.images.load(path, check_existing=True)
        b.name = os.path.basename(path)
        out[k] = b
    return out


def rect_uv(name):
    """画像の中の (u0, v0, u1, v1)（v は上向き）"""
    x, y, w, h = RECT[name]
    return x / ATLAS[0], 1 - (y + h) / ATLAS[1], (x + w) / ATLAS[0], 1 - y / ATLAS[1]
