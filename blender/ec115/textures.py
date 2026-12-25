"""115 系の小さな画像をコードで描く（numpy + Pillow）。

  mark         車番、所属、注意札、JR マーク、編成番号などの透過画像（塗装ごと）
  dest         前面の種別表示と側面の行先表示（塗装ごと）
  grime        塗装と屋根に掛ける汚れ（3 両分）
  dust         床下・台車の鉄粉とほこり（くり返し）
  seat         モケット（くり返し）
  gauges       運転台の計器とスイッチ
  poster       車内の広告（架空のもの）
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import shell as H
import spec as S

LATIN = "/usr/share/fonts/truetype/liberation/LiberationSans-%s.ttf"
KANJI = "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf"
ATLAS = (2048, 1024)
RECT = {   # 名前: (x, y, 幅, 高さ)
    "number_Mc": (0, 0, 1000, 150), "number_M": (0, 160, 1000, 150), "number_T": (0, 320, 1000, 150),
    "depot_Mc": (1020, 0, 330, 260), "depot_M": (1020, 270, 330, 260), "depot_T": (1020, 540, 330, 260),
    "jr": (1370, 0, 640, 720), "unit": (0, 480, 420, 150), "ps": (440, 480, 180, 150), "one": (640, 480, 150, 150), "two": (800, 480, 150, 150),
    "caution": (0, 650, 700, 120), "jack": (720, 650, 90, 300), "priority": (830, 650, 180, 260),
}
CAPACITY = {"Mc": "118", "M": "132", "T": "112"}


def rect_uv(name):
    """画像の中の (u0, v0, u1, v1, 横/縦)（v は上向き）"""
    x, y, w, h = RECT[name]
    return x / ATLAS[0], 1 - (y + h) / ATLAS[1], (x + w) / ATLAS[0], 1 - y / ATLAS[1], w / h


def word(s, font, size, bold=0, sx=1.0, slant=0.0):
    """文字列の形（白い部分が文字）。sx = 横の縮み、slant = 斜体の傾き"""
    f = ImageFont.truetype(font, size)
    im = Image.new("L", (int(size * (len(s) + 1) * 1.1), int(size * 1.6)), 0)
    ImageDraw.Draw(im).text((size // 2, size // 5), s, font=f, fill=255, stroke_width=bold)
    if slant:
        im = im.transform(im.size, Image.AFFINE, (1, slant, -slant * size, 0, 1, 0), Image.BICUBIC)
    im = im.crop(im.getbbox())
    return im.resize((max(1, int(im.width * sx)), im.height), Image.LANCZOS)


def put(im, mask, x, y, col, h=None):
    """mask を (x, y) に。h = 高さを合わせる。右端の x を返す"""
    if h:
        mask = mask.resize((max(1, round(mask.width * h / mask.height)), int(h)), Image.LANCZOS)
    im.paste(Image.new("RGBA", mask.size, (*col, 255)), (int(x), int(y)), mask)
    return x + mask.width


def mark_atlas(var):
    V = S.VARIANTS[var]
    ink = {"niigata1": (62, 66, 72), "niigata2": (58, 66, 70), "niigata3": (236, 240, 242), "natsukashi": (236, 232, 222)}[var]
    im = Image.new("RGBA", ATLAS, (*ink, 0))
    d = ImageDraw.Draw(im)
    R = lambda n: RECT[n]
    for car, no in zip(S.CARS, V["cars"]):
        x, y, w, h = R("number_" + car)                      # 「クモハ115-1068」: かなは小さく、数字は細長い太字
        kana, num = word(S.FORM[car], KANJI, 200, 7), word(no, LATIN % "Bold", 220, 0, .74)
        tw = kana.width * 92 / kana.height + 14 + num.width * 128 / num.height
        a = put(im, kana, x + (w - tw) / 2, y + 46, ink, 92)
        put(im, num, a + 14, y + 10, ink, 128)
        x, y, w, h = R("depot_" + car)                       # 「新ニイ / 定員 132」
        a = put(im, word("新", KANJI, 200, 5), x + 40, y + 10, ink, 120)
        put(im, word("ニイ", KANJI, 200, 5), a + 14, y + 62, ink, 60)
        a = put(im, word("定員", KANJI, 200, 5), x + 34, y + 172, ink, 62)
        put(im, word(CAPACITY[car], LATIN % "Bold", 200, 0, .85), a + 18, y + 174, ink, 58)
    # JR マーク（J と R の角ばった形）
    x, y, w, h = R("jr")
    jr = Image.new("L", (w * 2, h * 2), 0)
    q = ImageDraw.Draw(jr)
    k = 2 * h / 100
    P = lambda *a: [(20 + p * k, r * k) for p, r in a]
    J = P((31, 6), (45, 6), (45, 74), (43, 84), (36, 92), (26, 95), (2, 95), (2, 81), (23, 81), (29, 78), (31, 72))
    Rr = P((51, 6), (74, 6), (83, 9), (88, 17), (88, 38), (84, 47), (76, 52), (88, 95), (73, 95), (63, 54), (63, 41), (70, 41), (74, 37), (74, 24), (70, 20), (65, 20), (65, 95), (51, 95))
    q.polygon(J, fill=255)
    q.polygon(Rr, fill=255)
    jr = jr.resize((w, h), Image.LANCZOS)
    im.paste(Image.new("RGBA", (w, h), (22, 118, 70, 255)), (x, y), jr)
    x, y, w, h = R("unit")
    unit = V["unit"] if var != "natsukashi" else "N-40"
    m = word(unit, LATIN % "BoldItalic", 220)
    put(im, m, x + (w - m.width * 120 / m.height) / 2, y + 14, (240, 242, 240), 120)
    x, y, w, h = R("ps")
    put(im, word("Ps", LATIN % "Bold", 200, 0, .9), x + 14, y + 16, ink, 116)
    for n, s in (("one", "1"), ("two", "1")):
        x, y, w, h = R(n)
        d.ellipse((x + 10, y + 10, x + w - 10, y + h - 10), outline=(*ink, 255), width=9)
        m = word(s, LATIN % "Bold", 200)
        put(im, m, x + (w - m.width * 80 / m.height) / 2, y + 35, ink, 80)
    x, y, w, h = R("caution")
    d.rounded_rectangle((x, y, x + w - 1, y + h - 1), 10, fill=(238, 236, 230, 255))
    d.rectangle((x + 12, y + 14, x + 250, y + h - 15), fill=(186, 38, 40, 255))
    m = word("ドア注意", KANJI, 160, 5)
    put(im, m, x + 26, y + 34, (240, 238, 232), 50)
    put(im, word("手や荷物をはさまれないよう", KANJI, 120, 2, .8), x + 268, y + 20, (52, 52, 56), 34)
    put(im, word("ご注意ください", KANJI, 120, 2, .9), x + 268, y + 66, (52, 52, 56), 34)
    x, y, w, h = R("jack")
    d.rounded_rectangle((x + 8, y + 8, x + w - 8, y + h - 8), 16, outline=(*ink, 120), width=3)
    d.polygon([(x + 24, y + 150), (x + 66, y + 150), (x + 45, y + 205)], fill=(*ink, 255))
    d.rectangle((x + 40, y + 95, x + 50, y + 150), fill=(*ink, 255))
    x, y, w, h = R("priority")                               # 優先席の案内
    d.rounded_rectangle((x, y, x + w - 1, y + h - 1), 14, fill=(44, 92, 170, 255))
    d.rounded_rectangle((x + 12, y + 12, x + w - 13, y + 176), 8, fill=(238, 240, 242, 255))
    d.ellipse((x + 76, y + 26, x + 104, y + 54), fill=(44, 92, 170, 255))
    d.line([(x + 88, y + 60), (x + 92, y + 112), (x + 126, y + 114), (x + 134, y + 160)], fill=(44, 92, 170, 255), width=20, joint="curve")
    m = word("優先席", KANJI, 160, 5)
    put(im, m, x + (w - m.width * 46 / m.height) / 2, y + 194, (240, 242, 244), 46)
    return im


def dest(var):
    """上半分: 前面の「普通」、下半分: 側面の行先"""
    white = var == "niigata3"
    bg, fg = ((222, 222, 208), (72, 88, 118)) if white else ((24, 40, 78), (236, 238, 232))
    im = Image.new("RGB", (1024, 768), bg)
    d = ImageDraw.Draw(im)
    for i, c in enumerate("普通"):
        m = word(c, KANJI, 300, 9)
        m = m.resize((250, 226), Image.LANCZOS)
        im.paste(Image.new("RGB", m.size, fg), (150 + 470 * i, 79), m)
    d.rectangle((0, 384, 1024, 768), fill=(226, 226, 214))
    fg = (32, 42, 76)
    a = word("普 通", KANJI, 200, 6)
    a = a.resize((210, 96), Image.LANCZOS)
    d.rectangle((44, 500, 292, 652), fill=fg)
    im.paste(Image.new("RGB", a.size, (236, 236, 226)), (63, 528), a)
    for i, c in enumerate("新潟"):
        m = word(c, KANJI, 300, 9).resize((230, 236), Image.LANCZOS)
        im.paste(Image.new("RGB", m.size, fg), (390 + 330 * i, 458), m)
    return im


DEST_UV = {"dest_front": (0, .5, 1, 1), "dest_side": (0, 0, 1, .5)}


def _noise(h, w, cells, rng, wrap=False):
    g = rng.random((cells[0] + (0 if wrap else 2), cells[1] + (0 if wrap else 2)))
    if wrap:
        g = np.pad(g, 3, "wrap")
        k = np.asarray(Image.fromarray(np.uint8(g * 255)).resize((round(w * g.shape[1] / cells[1]), round(h * g.shape[0] / cells[0])), Image.BICUBIC), float) / 255
        y, x = round(3 * h / cells[0]), round(3 * w / cells[1])
        return k[y:y + h, x:x + w]
    return np.asarray(Image.fromarray(np.uint8(g * 255)).resize((w, h), Image.BICUBIC), float) / 255


def grime(car, W=4096, Hh=768):
    """1 両分の汚れ。横 = (p + .1) / 21.2、縦 = 断面に沿った長さ (shell.tex)。

    塗装: 裾と台車まわりの鉄粉、窓・扉・ねじから流れたあと、開口の縁の影。屋根: すすと補修のむら"""
    rng = np.random.default_rng(1150 + S.CARS.index(car))
    p = (np.arange(W) + .5) / W * 21.2 - .1
    v = np.clip(((np.arange(Hh) + .5) / Hh - .01) / .98, 0, 1) * H.VMAX
    z = H.z_of(v)
    roof = np.clip((v - H.v_of(3.345)) / .05, 0, 1)[:, None]
    d = p - S.P0
    D, Z = np.meshgrid(d, z)
    n1, n2 = _noise(Hh, W, (8, 70), rng), _noise(Hh, W, (14, 150), rng)
    st, st2 = _noise(Hh, W, (2, 760), rng), _noise(Hh, W, (3, 1700), rng)
    head = car != "M"
    dark, rust = np.zeros((Hh, W)), np.zeros((Hh, W))
    # 裾、台車の上、車端
    dark += .16 * np.clip((1.55 - Z) / .55, 0, 1) ** 1.6 * (.45 + .8 * n1)
    for c in S.BOGIES:
        dark += .12 * np.clip(1.1 - np.hypot((D - c) / 2.0, (Z - .95) / .75), 0, 1) * (.4 + .9 * n2)
    for e, sg in ((19.35, 1),) + (() if head else ((.65, -1),)):
        dark += .13 * np.clip((D - e) * sg / .45, 0, 1) * (.4 + .9 * n2)
    # 雨だれ: 雨どいの下から細いすじ
    dark += .075 * np.clip(st - .56, 0, 1) * 2.2 * np.clip((Z - 1.5) / 1.6, .15, 1) * (Z < 3.32)
    dark += .05 * np.clip(st2 - .62, 0, 1) * 2.4 * np.clip((3.3 - Z) / 1.4, 0, 1)
    dark += .035 * n1 * (Z < 3.32) + .03 * n1 * n2 * (Z >= 3.32)
    w = S.side(car, "L")
    drips = [(q - b / 2 - .03, S.Z_WIN[0] - .05, 1.0) for q, b in w["unit"]] + [(q + b / 2 + .03, S.Z_WIN[0] - .05, 1.0) for q, b in w["unit"]]
    drips += [(q + s * b * .42, S.Z_POCKET[0], .7) for q, b in w["pocket"] for s in (-1, 1)]
    drips += [(c + s * .67, 2.6, 1.3) for c in S.DOORS for s in (-1, 1)] + [(c + s * k, 1.235, 1.5) for c in S.DOORS for s in (-1, 1) for k in (.2, .45, .62)]
    drips += [(c + s * x, 1.16, 1.0) for c in S.DOORS for s in (-1, 1) for x in (.90, 1.42)] + [(19.72, 2.6, 1.6), (19.72, 1.7, 1.6)]
    for x, z0, k in drips:                                    # 角から流れたさびと汚れ
        x = x + rng.normal(0, .02)
        if not 0 < x < 20:
            continue
        c = slice(*np.searchsorted(d, (x - .12, x + .12)))
        ln = rng.uniform(.25, .75)
        g = np.exp(-((D[:, c] - x) / rng.uniform(.008, .020)) ** 2) * np.clip(1 - (z0 - Z[:, c]) / ln, 0, 1) * (Z[:, c] < z0)
        rust[:, c] = np.maximum(rust[:, c], .30 * k * g * rng.uniform(.4, 1.0))

    def edge(x0, x1, z0, z1, r, wd, k):
        """角の丸い四角の縁につく影"""
        c = slice(*np.searchsorted(d, (x0 - 4 * wd, x1 + 4 * wd)))
        ax, az = np.maximum(x0 + r - D[:, c], D[:, c] - x1 + r), np.maximum(z0 + r - Z[:, c], Z[:, c] - z1 + r)
        o = np.hypot(np.maximum(ax, 0), np.maximum(az, 0)) + np.minimum(np.maximum(ax, az), 0) - r
        dark[:, c] = np.maximum(dark[:, c], k * np.exp(-(o / wd) ** 2))
    for c in S.DOORS:
        edge(c - .65, c + .65, 1.235, 3.10, .06, .030, .26)
        edge(c - .012, c + .012, 1.235, 3.10, .01, .012, .20)
    for q, b in w["pocket"]:
        edge(q - b / 2, q + b / 2, *S.Z_POCKET, .085, .018, .16)
    for q, b in w["unit"]:
        edge(q - b / 2 - .042, q + b / 2 + .042, S.Z_WIN[0] - .05, S.Z_WIN[1] + .05, .01, .014, .16)
    if head:                                                 # 前面: 灯の下と裾のすじ
        for y, zz in (S.HEADLIGHT, S.TAILLIGHT, S.HORN):
            c = slice(*np.searchsorted(p, (y - .2, y + .2)))
            g = np.exp(-((p[c][None] - y) / .07) ** 2) * np.clip(1 - (zz - .08 - Z[:, c]) / .5, 0, 1) * (Z[:, c] < zz - .08)
            dark[:, c] += .10 * g * (.4 + st[:, c])
    # 屋根: すす、足跡のような濃淡、パンタグラフのまわりのすり粉
    soot = .10 + .26 * n1 * _noise(Hh, W, (5, 22), rng) + .14 * np.clip(_noise(Hh, W, (30, 260), rng) - .5, 0, 1) + .10 * st2
    if car == "Mc":
        soot += .22 * np.clip(1.2 - np.abs(D - 16.9) / 2.2, 0, 1) * (.5 + .7 * n2)
    soot += .10 * np.clip(1.2 - np.abs(D - 10) / 2.3, 0, 1) * n2
    g = np.clip(1 - dark, .45, 1)
    paint = np.stack([g ** .85, g, g ** 1.18], -1) * (1 - rust[..., None] * np.array([.55, 1.0, 1.45]))
    rf = np.clip(1 - soot, .3, 1)
    rf = np.stack([rf ** .97, rf, rf ** 1.05], -1)
    out = paint * (1 - roof[..., None]) + rf * roof[..., None]
    return Image.fromarray(np.uint8(np.clip(out, 0, 1) * 255)[::-1])


def grime_atlas():
    """3 両分を縦に並べる（上からクモハ・モハ・クハ）"""
    im = Image.new("RGB", (4096, 2304))
    for i, car in enumerate(S.CARS):
        im.paste(grime(car), (0, 768 * i))
    return im


def dust(n=1024):
    """床下の鉄粉・泥はね・さび。1 m 四方のくり返し"""
    rng = np.random.default_rng(1967)
    N = lambda c, w=None: _noise(n, n, (c, w or c), rng, True)
    a = .5 * N(4) + .3 * N(11) + .2 * N(37)
    b = np.clip((N(9) * .6 + N(48) * .4 - .52) * 4, 0, 1)
    s = N(3, 64)
    fine = rng.normal(0, .035, (n, n))
    base = np.array([126, 119, 111.0])
    c = base[None, None] * (.30 + 1.05 * a + .14 * s + fine)[..., None]
    c = c * (1 - .28 * b[..., None]) + np.array([116, 94, 76.0]) * .28 * b[..., None]
    spots = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(spots)
    for _ in range(420):                                     # 泥はねの白い点
        x, y, r = *rng.uniform(6, n - 6, 2), rng.exponential(1.3) + .6
        d.ellipse((x - r, y - r, x + r, y + r), fill=int(rng.uniform(50, 150)))
    k = np.asarray(spots.filter(ImageFilter.GaussianBlur(.6)), float)[..., None] / 255
    return Image.fromarray(np.uint8(np.clip(c * (1 - k) + np.array([176, 166, 152.0]) * k, 0, 255)))


def moquette(n=512):
    """灰色と紺の細かい格子のモケット（更新車の座席）"""
    rng = np.random.default_rng(3)
    im = Image.new("RGB", (n, n), (120, 126, 138))
    d = ImageDraw.Draw(im)
    s = n // 32
    for i in range(32):
        for j in range(32):
            c = (38, 44, 66) if (i + j) % 2 else ((198, 200, 200) if i % 2 else (140, 146, 158))
            d.rectangle((i * s + 1, j * s + 1, i * s + s - 2, j * s + s - 2), fill=c)
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(1.0)), float)
    return Image.fromarray(np.uint8(np.clip(a * (1 + rng.normal(0, .07, (n, n, 1))), 0, 255)))


def gauges():
    """上半分: 丸い計器 6 個と表示灯、下半分: スイッチと札"""
    im = Image.new("RGB", (2048, 1024), (30, 70, 60))
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(LATIN % "Regular", 30)
    for i in range(6):
        x, y, r = 190 + 300 * i + (170 if i > 2 else 0), 235, 122
        d.rounded_rectangle((x - r - 16, y - r - 16, x + r + 16, y + r + 16), 26, fill=(22, 26, 26))
        d.ellipse((x - r, y - r, x + r, y + r), fill=(236, 214, 140) if i not in (0, 3) else (236, 232, 218), outline=(150, 150, 146), width=7)
        for k in range(0, 41):
            a = math.radians(135 + 270 * k / 40)
            q = .80 if k % 5 else .70
            d.line([(x + r * .90 * math.cos(a), y + r * .90 * math.sin(a)), (x + r * q * math.cos(a), y + r * q * math.sin(a))], fill=(24, 24, 24), width=5 if k % 5 == 0 else 2)
            if k % 10 == 0:
                d.text((x + r * .50 * math.cos(a), y + r * .50 * math.sin(a)), str(k * (3 if i == 2 else 1)), font=f, fill=(24, 24, 24), anchor="mm")
        a = math.radians(135 + (8, 60, 0, 135, 150, 140)[i])
        d.line([(x - 18 * math.cos(a), y - 18 * math.sin(a)), (x + r * .78 * math.cos(a), y + r * .78 * math.sin(a))], fill=(200, 24, 24) if i in (0, 3) else (18, 18, 18), width=7)
        d.ellipse((x - 13, y - 13, x + 13, y + 13), fill=(120, 120, 116))
    d.ellipse((985, 120, 1063, 198), fill=(16, 18, 18), outline=(150, 150, 146), width=5)
    d.ellipse((985, 250, 1063, 328), fill=(236, 206, 120), outline=(150, 150, 146), width=5)
    for i in range(9):
        d.rectangle((250 + 190 * i, 424, 330 + 190 * i, 470), fill=((214, 196, 150), (196, 60, 40), (240, 196, 90), (120, 122, 116))[i % 4], outline=(16, 18, 18), width=5)
    d.rectangle((0, 512, 2048, 1024), fill=(27, 62, 54))
    for i in range(14):                                      # スイッチとボタン
        x = 130 + 138 * i
        if i % 3 == 0:
            d.ellipse((x - 34, 640, x + 34, 708), fill=((170, 40, 36), (214, 210, 200), (40, 130, 70))[i // 3 % 3], outline=(14, 16, 16), width=6)
        else:
            d.rounded_rectangle((x - 24, 620, x + 24, 724), 8, fill=(18, 20, 20))
            d.rectangle((x - 9, 636, x + 9, 676), fill=(200, 200, 194))
        d.rectangle((x - 46, 752, x + 46, 780), fill=(214, 212, 200))
        d.line([(x - 34, 766), (x + 34, 766)], fill=(60, 60, 60), width=5)
    d.rectangle((760, 850, 1290, 960), fill=(20, 22, 22), outline=(120, 124, 120), width=5)
    return im


def poster():
    """架空の広告。上段: 中づり 4 種、下段: 荷棚の上の広告 4 種。それぞれ実物の縦横比で描いてから 512 角に縮める"""
    im = Image.new("RGB", (2048, 1024), (236, 234, 226))
    rng = np.random.default_rng(8)

    def hills(d, box, sky, cols, snow=False):
        x0, y0, x1, y1 = box
        for y in range(y0, y1):
            k = (y - y0) / (y1 - y0)
            d.line([(x0, y), (x1 - 1, y)], fill=tuple(int(a + (b - a) * k) for a, b in zip(sky[0], sky[1])))
        for i, c in enumerate(cols):
            base = y0 + (y1 - y0) * (.45 + .17 * i)
            xs = np.linspace(x0, x1 - 1, 24)
            ys = base - (y1 - y0) * (.18 - .03 * i) * np.convolve(rng.random(28), np.ones(5) / 5, "valid") * 1.6
            d.polygon([(x0, y1)] + list(zip(xs, ys)) + [(x1 - 1, y1)], fill=c)
            if snow and i == 0:
                d.line(list(zip(xs, ys)), fill=(250, 250, 252), width=12)

    def text(d, s, xy, size, col, bold=2):
        d.text(xy, s, font=ImageFont.truetype(KANJI, size), fill=col, stroke_width=bold, stroke_fill=col)
    A = [("冬の越後路", "雪見列車の旅", ((90, 140, 196), (226, 234, 240)), [(186, 204, 220), (120, 150, 176), (236, 240, 244)], True),
         ("棚田の実り", "新米まつり", ((130, 184, 214), (246, 236, 200)), [(126, 158, 120), (150, 176, 84), (222, 186, 74)], False),
         ("日本海の夕日", "海辺の駅めぐり", ((236, 150, 90), (250, 214, 150)), [(150, 96, 96), (92, 80, 110), (52, 62, 96)], False),
         ("春の花めぐり", "川べりの桜並木", ((170, 206, 232), (250, 236, 240)), [(232, 178, 196), (214, 150, 172), (120, 160, 96)], False)]
    for i, (a, b, sky, cols, snow) in enumerate(A):
        p = Image.new("RGB", (1020, 720), (246, 244, 236))
        d = ImageDraw.Draw(p)
        hills(d, (20, 20, 1000, 540), sky, cols, snow)
        text(d, a, (56, 56), 128, (250, 250, 250), 5)
        text(d, b, (56, 570), 92, (60, 60, 70), 3)
        d.rectangle((760, 590, 980, 680), fill=cols[1])
        im.paste(p.resize((512, 512), Image.LANCZOS), (512 * i, 0))
    B = [("車内ではお静かに", (38, 96, 160)), ("きっぷは駅で", (30, 122, 82)), ("忘れ物にご注意", (186, 72, 40)), ("沿線イベント", (96, 64, 130))]
    for i, (a, c) in enumerate(B):
        p = Image.new("RGB", (1200, 420), (250, 249, 244))
        d = ImageDraw.Draw(p)
        d.rectangle((16, 16, 1184, 160), fill=c)
        text(d, a, (44, 42), 92, (250, 250, 250), 3)
        for k in range(4):
            d.rectangle((48, 196 + 50 * k, 480 + int(rng.integers(0, 260)), 214 + 50 * k), fill=(150, 150, 152))
        hills(d, (800, 190, 1170, 396), ((200, 220, 236), (240, 240, 240)), [c])
        im.paste(p.resize((512, 512), Image.LANCZOS), (512 * i, 512))
    return im


def build(var, outdir, reuse=False):
    """画像を outdir に書き、{名前: bpy の画像} を返す。mark と dest のほかは塗装によらず同じ。
    reuse=True なら、書いてある画像をそのまま使う（export.py が並行に組み立てるとき）"""
    import bpy
    out = {}
    for k, path in write(var, outdir, reuse).items():
        b = bpy.data.images.load(path, check_existing=True)
        b.name = os.path.basename(path)
        out[k] = b
    return out


def write(var, outdir, reuse=False):
    os.makedirs(outdir, exist_ok=True)
    out = {}
    for k, name, f in (("mark", f"ec115_{var}_mark.png", lambda: mark_atlas(var)), ("dest", f"ec115_{var}_dest.png", lambda: dest(var)),
                       ("grime", "ec115_grime.jpg", grime_atlas), ("dust", "ec115_dust.jpg", dust), ("seat", "ec115_seat.jpg", moquette),
                       ("gauges", "ec115_gauges.jpg", gauges), ("poster", "ec115_poster.jpg", poster)):
        path = os.path.join(outdir, name)
        if not (reuse and os.path.exists(path)):
            f().save(path, quality=88)
        out[k] = path
    return out
