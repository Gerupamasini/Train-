"""E5 系・E6 系の小さな画像をコードで描く（numpy + Pillow）。

  mark        シンボルマーク、車号、号車札、禁煙、四つ葉、編成番号の透過画像
  led*        行先と座席種別の表示器（フルカラー LED のドット表示）
  seat_*      モケット。floor = 通路の床、carpet = グリーン車・グランクラスの床
  grime       塗装に掛ける汚れと影。縦に ROWS 段、車体の種類ごとに 1 段

はやぶさのシンボルマークは、写真から輪郭を読み取った点で、ベクトルとして描く。
"""
import os

import bpy
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.interpolate import CubicSpline

import spec as S
import surf

LATIN = "/usr/share/fonts/truetype/liberation/LiberationSans-%s.ttf"
KANJI = "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf"
ATLAS = (2640, 1400)
RECT = {   # 名前: (x, y, 幅, 高さ)
    "logo": (0, 0, 2044, 736), **{f"no{i}": (2056 + 116 * ((i - 1) % 5), 110 * ((i - 1) // 5), 110, 104) for i in range(1, 18)},
    "nosmoke": (0, 760, 150, 150), "unit_front": (170, 760, 420, 84), "unit": (170, 860, 200, 80), "clover": (610, 760, 260, 280), "gran": (890, 760, 480, 150),
    **{f"mark{i}": (2 + 320 * ((i - 1) % 6), 1060 + 62 * ((i - 1) // 6), 312, 46) for i in range(1, 18)},
}
MARK_W = .055                                               # 車号の 1 文字の幅 [m]
SS = 2                                                      # 縮小前の倍率
PAPER = S.PAINTS["white"]
JR_GREEN = (0, 128, 72)

# ---- はやぶさのシンボルマーク [写真 "Logo Hayabusa.jpg" から読んだ画素] --------------------------------
LOGO_BOX = (160, 208, 1852, 818)                            # x0, y0, x1, y1
LIGHT, MID, SHADE = (222, 226, 232), (176, 186, 202), (22, 72, 142)
RING = ([(183, 605), (173, 560), (180, 510), (205, 455), (255, 405), (330, 360), (420, 318), (560, 275), (700, 250), (850, 243), (1000, 245), (1082, 250)],
        [(1025, 257), (850, 255), (700, 263), (560, 289), (430, 333), (340, 376), (270, 423), (220, 473), (198, 530), (198, 582), (206, 592)])
RING2 = ([(1232, 282), (1258, 274), (1350, 296), (1450, 328), (1540, 370), (1600, 405), (1644, 440)], [(1596, 410), (1535, 377), (1445, 335), (1345, 303), (1262, 283)])
WING = [(385, 572), (455, 505), (530, 445), (615, 390), (750, 345), (900, 305), (1100, 262), (1352, 220), (1310, 240), (1150, 284), (950, 338), (740, 412), (700, 455), (660, 505), (625, 550), (590, 553), (470, 562)]
WING_SHADE = [(740, 412), (950, 338), (1150, 284), (1310, 240), (1230, 268), (1080, 312), (900, 372), (780, 428), (735, 480), (700, 528), (625, 550), (660, 505), (700, 455)]
HEAD_TOP = [(172, 622), (250, 588), (340, 552), (440, 522), (385, 572), (470, 562), (590, 553), (400, 568), (260, 600)]
BODY = [(172, 622), (260, 600), (400, 568), (590, 553), (640, 590), (780, 650), (880, 690), (930, 712), (700, 702), (520, 688), (350, 662), (230, 636)]
TAIL = [(590, 553), (625, 550), (690, 562), (735, 605), (790, 638), (930, 712), (880, 690), (760, 640), (640, 590)]
FEATHER = [
    ([(620, 550), (680, 530), (780, 526), (880, 535), (1000, 552), (1120, 557), (1250, 545), (1400, 512), (1550, 470), (1690, 432), (1757, 470)], [(1600, 505), (1400, 553), (1250, 574), (1120, 577), (1000, 570), (880, 555), (780, 547), (700, 548)]),
    ([(690, 565), (780, 565), (880, 575), (1000, 592), (1150, 602), (1300, 592), (1450, 565), (1600, 530), (1735, 503), (1802, 553)], [(1650, 575), (1450, 604), (1300, 618), (1150, 622), (1000, 612), (880, 597), (760, 585)]),
    ([(735, 605), (850, 612), (1000, 635), (1150, 646), (1300, 645), (1450, 630), (1600, 607), (1770, 583), (1842, 632)], [(1700, 645), (1500, 665), (1300, 674), (1150, 671), (1000, 657), (900, 645), (790, 636)]),
]
FIN, FIN_SHADE = [(455, 710), (700, 722), (930, 727), (880, 760), (780, 808), (812, 766), (650, 740)], [(455, 710), (650, 740), (812, 766), (780, 808), (790, 776), (640, 750)]


def smooth(p, n=60):
    p = np.asarray(p, float)
    t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1) ** .6)])
    return CubicSpline(t, p)(np.linspace(0, t[-1], n))


def hayabusa():
    """銀色の羽ばたくハヤブサ。面の下の縁に青い影が付く"""
    w, h = RECT["logo"][2:]
    im = Image.new("RGBA", (w * SS, h * SS), (*MID, 0))
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = LOGO_BOX
    k = np.array([w * SS / (x1 - x0), h * SS / (y1 - y0)])
    poly = lambda p, c, o=(0, 0): d.polygon([tuple(q) for q in (np.asarray(p, float) + o - [x0, y0]) * k], fill=(*c, 255))
    for a, b in (RING, RING2):
        q = np.vstack([smooth(a), smooth(b)])
        poly(q, SHADE, (3, 7))
        poly(q, LIGHT)
    for a, b in FEATHER:
        q = np.vstack([smooth(a[:-1]), [a[-1]], smooth(b)])
        poly(q, SHADE, (0, 8))
        poly(q, LIGHT)
        poly(np.vstack([[a[-2]], [a[-1]], smooth(b)[:14], [(a[-2][0] - 40, a[-2][1] + 34)]]), MID)
    poly(BODY, SHADE, (4, 10))
    poly(TAIL, LIGHT)
    poly(WING_SHADE, SHADE)
    poly(WING, LIGHT)
    poly(HEAD_TOP, LIGHT)
    poly([(385, 572), (440, 522), (432, 542), (398, 566)], SHADE)
    poly(BODY, MID)
    poly(FIN_SHADE, SHADE)
    poly(FIN, LIGHT)
    f = ImageFont.truetype(LATIN % "Bold", int(38 * k[1]))
    t = Image.new("RGBA", (int(2.2 * 52 * k[1]), int(44 * k[1])), (0, 0, 0, 0))
    jr(t, ImageDraw.Draw(t), LIGHT)
    t = t.crop(t.getbbox()).resize((int(58 * k[0]), int(31 * k[1])), Image.LANCZOS)
    im.paste(t, (int((948 - x0) * k[0]), int((685 - y0) * k[1])), t)
    s = "EAST JAPAN RAILWAY COMPANY"
    g = Image.new("L", (int(d.textlength(s, font=f)) + 20, int(60 * k[1])), 0)
    ImageDraw.Draw(g).text((0, 0), s, font=f, fill=255)
    g = g.crop(g.getbbox()).resize((int(676 * k[0]), int(30 * k[1])), Image.LANCZOS)
    im.paste(Image.new("RGBA", g.size, (*LIGHT, 255)), (int((1014 - x0) * k[0]), int((686 - y0) * k[1])), g)
    return im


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
    if S.ID == "e5":
        put("logo", hayabusa())
    plate, pale = (96, 104, 132), (74, 80, 88)
    for no, car in S.CARS[var].items():
        im, d, w, h = _small(f"no{no}", (*plate, 0))
        d.rectangle((2, 2, w - 3, h - 3), fill=(*plate, 255))
        _fit(d, (8, 4, w - 8, h + 4), str(no), LATIN % "Bold", (248, 250, 250, 255), .74)
        put(f"no{no}", im)
        # 車号: 枠いっぱいに伸ばして描く（板の大きさは文字数で決まる）
        name = ("JR " if S.LAYOUT[car["kind"]].get("head") else "") + car["form"]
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
    im, d, w, h = _small("gran", (214, 196, 150, 0))
    _fit(d, (4, 4, w - 4, h - 4), "GranClass", "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf", (222, 204, 160, 255), .9)
    put("gran", im)
    put("clover", clover())
    for n, col, k in (("unit", (150, 156, 160), .9), ("unit_front", (178, 226, 210), .85)):
        im, d, w, h = _small(n, (*col, 0))
        _fit(d, (0, 0, w, h), v["unit"], LATIN % "BoldItalic", (*col, 255), k)
        put(n, im)
    return A


def clover():
    """グリーン車の四つ葉: 緑の 4 枚の葉と、下の細い文字 """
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
    """フルカラー LED の表示器。1 ドットずつ描く"""
    kj = lambda n: ImageFont.truetype(KANJI, n)
    name, no, dest = S.VARIANTS[var]["train"]
    tile = (0, 150, 84) if S.ID == "e5" else (214, 30, 84)
    n = (128, 48) if kind == "led" else (56, 28)
    im = Image.new("RGB", n, (4, 4, 5))
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    if kind == "led":
        d.rectangle((0, 0, 57, 47), fill=tile)
        d.text((29, 14), name, font=kj(14), fill=(250, 250, 250), anchor="mm")
        d.text((29, 35), no, font=kj(17), fill=(250, 250, 250), anchor="mm")
        d.text((93, 24), dest, font=kj(21), fill=(250, 250, 246), anchor="mm")
    else:
        d.text((28, 14), "指定席", font=kj(17), fill=(110, 235, 70), anchor="mm")
    k = 8
    a = np.asarray(im, float).repeat(k, 0).repeat(k, 1)
    q = np.arange(k) - (k - 1) / 2
    a = a * np.tile(np.clip(1.3 - 0.085 * (q[:, None] ** 2 + q[None] ** 2), 0.10, 1.0), (n[1], n[0]))[..., None]
    out = Image.new("RGB", (int(n[0] * k * 1.02), int(n[1] * k * 1.05)), (5, 5, 6))
    out.paste(Image.fromarray(np.uint8(a)), ((out.width - n[0] * k) // 2, (out.height - n[1] * k) // 2))
    return out


def moquette(kind):
    """モケット・革: 地の色に、細かい織り目と、わずかな濃淡 [色は資料の説明から、柄は推]"""
    n = 384
    base, light, accent = (np.array(c, float) for c in S.SEAT_COLOURS[kind])
    rng = np.random.default_rng(sorted(S.SEAT_COLOURS).index(kind) + 2)

    def field(cx, cy):
        """継ぎ目なくつながる、横に長い雑音"""
        fx, fy = np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n
        w = np.exp(-(fx[None] / cx) ** 2 - (fy[:, None] / cy) ** 2)
        f = np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n))) * w).real
        return f / f.std()
    a = np.ones((n, n, 1)) * base
    a[field(60, 90) > .55] = light
    a[field(80, 50) > .95] = accent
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
    nose = np.clip((D - S.CAB["back"]) / 3.0, 0, 1) if S.HEAD else 1.0
    # 屋根（先頭車では前面窓の後ろから始まり、肩で消える）
    r = nose * np.clip((1.36 - y) / .34, 0, 1) * up
    roof = r * (.045 + .06 * n1 + .05 * st)
    # 床下カバーと裾
    low = np.clip((.80 - z) / .45, 0, 1) * (np.clip((D - 3.5) / 5, 0, 1) if S.HEAD else 1.0) * ~up
    dust = low * (.05 + .09 * n1 + .05 * n2)
    for c in S.BOGIE_D:
        dust += .15 * np.clip(1.15 - np.hypot((D - c) / 2.8, (z - .30) / .45), 0, 1) * (.4 + .8 * n2) * ~up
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
    make = {"mark": lambda: mark_atlas(var), "led": lambda: led("led", var), "led_small": lambda: led("led_small", var),
            "floor": lambda: speckle((104, 104, 104) if S.ID == "e5" else (150, 132, 104), 7), "carpet": lambda: speckle((92, 72, 60) if S.ID == "e5" else (40, 74, 122), 8, 2, .30),
            "grime": lambda: grime(shells), **{k: lambda k=k: moquette(k) for k in S.SEAT_COLOURS}}
    out = {}
    for k, f in make.items():
        path = os.path.join(outdir, f"{S.ID}_{k}.{'jpg' if k == 'grime' else 'png'}")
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
