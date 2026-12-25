"""Small textures of the E7 / W7, drawn in code (numpy + Pillow).

  mark        decal atlas with alpha: emblem, car number, signs, labels
  led         destination display (real dot raster), led_small seat display
  seat_red    moquette of the upper seat back
  grime       grayscale multiplier of the body paint (dust, contact shadow)

The emblem was traced on a photograph (coordinates in its pixels, see EMB_*)
and is drawn as vector shapes.
"""
import os

import bpy
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import spec as S

LATIN = "/usr/share/fonts/truetype/liberation/LiberationSans-%s.ttf"
KANJI = "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf"

ATLAS = (2048, 1536)
# decals in the atlas: name -> (x, y, w, h) in pixels from the top left
RECT = {
    "emblem": (0, 0, 1540, 1080),
    "number": (0, 1100, 900, 130),
    "car1": (920, 1100, 300, 130),
    "crew": (1240, 1100, 90, 130),
    "plate_a": (1560, 0, 220, 260),
    "plate_b": (1560, 280, 220, 260),
    "roof1": (1560, 560, 460, 460),
    "brake": (0, 1250, 420, 70),
    "jack": (460, 1250, 120, 110),
}
SCALE = 5                                                  # atlas px per photo px
EMB_ORG = (66.0, 24.0)                                     # photo px of the emblem's atlas origin
EMB_M = 0.0047                                             # metres per photo px


def _lerp(stops, u):
    """Colour gradient: stops [(u, (r, g, b, a))]."""
    us = [s[0] for s in stops]
    c = np.array([s[1] if len(s[1]) == 4 else (*s[1], 255) for s in stops], float)
    return np.stack([np.interp(u, us, c[:, i]) for i in range(4)], -1)


class Canvas:
    """RGBA canvas in photo pixels, supersampled 2x."""

    def __init__(self, w, h, scale, org):
        self.k, self.o = scale * 2, org
        self.a = np.zeros((h * 2, w * 2, 4), float)

    def fill(self, poly, stops, axis=(1, 0)):
        """Polygon with a linear gradient along the photo axis direction."""
        q = (np.asarray(poly, float) - self.o) * self.k
        x0, y0 = np.maximum(np.floor(q.min(0)).astype(int) - 1, 0)
        x1, y1 = np.minimum(np.ceil(q.max(0)).astype(int) + 2, [self.a.shape[1], self.a.shape[0]])
        im = Image.new("L", (int(x1 - x0), int(y1 - y0)), 0)
        ImageDraw.Draw(im).polygon([(x - x0, y - y0) for x, y in q], fill=255)
        m = np.asarray(im, float) / 255
        xs, ys = np.arange(x0, x1) / self.k + self.o[0], np.arange(y0, y1) / self.k + self.o[1]
        c = _lerp(stops, xs[None] * axis[0] + ys[:, None] * axis[1])
        al = (m * c[..., 3] / 255)[..., None]
        old = self.a[y0:y1, x0:x1]
        A = old[..., 3:4]
        out = al + A * (1 - al)
        rgb = np.where(out > 1e-6, (c[..., :3] * al + old[..., :3] * A * (1 - al)) / np.maximum(out, 1e-6), c[..., :3])
        self.a[y0:y1, x0:x1] = np.concatenate([rgb, out], 2)

    def image(self):
        """Colour is spread under the transparent parts (no dark fringes)."""
        rgb, al = self.a[..., :3], self.a[..., 3]
        im = Image.fromarray(np.uint8(np.clip(np.dstack([rgb, al * 255]), 0, 255)), "RGBA")
        return im.resize((im.width // 2, im.height // 2), Image.BOX)


def _arc(cx, cy, rx, ry, a0, a1, w0, w1, n=140, wf=None):
    """Crescent stroke along an ellipse, width from w0 to w1 (degrees,
    measured clockwise from 3 o'clock in image axes)."""
    a = np.radians(np.linspace(a0, a1, n))
    w = np.linspace(w0, w1, n) if wf is None else wf(np.linspace(0, 1, n))
    o = np.stack([cx + (rx + w / 2) * np.cos(a), cy + (ry + w / 2) * np.sin(a)], 1)
    i = np.stack([cx + (rx - w / 2) * np.cos(a), cy + (ry - w / 2) * np.sin(a)], 1)
    return np.vstack([o, i[::-1]])


def _spline(pts, n=24):
    """Smooth curve through points (Catmull-Rom)."""
    p = np.array(pts, float)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        t = np.linspace(0, 1, n, endpoint=i == len(q) - 3)[:, None]
        a, b, c, d = q[i - 1:i + 3]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.vstack(out)


def emblem(owner):
    cv = Canvas(1540, 1080, SCALE, EMB_ORG)
    K, BR, GO = (22, 19, 20), (126, 92, 58), (182, 156, 118)
    clear = lambda c: (*c, 0)
    # ring: bronze outside, black inside; faded at the upper left and right
    cx, cy, r = 196.5, 126.0, 92.8
    ring = [(100, BR), (112, BR), (118, GO), (127, clear(GO)), (133, clear(GO)), (142, GO), (170, (150, 112, 72)), (205, BR), (260, (92, 64, 42)),
            (281, (92, 64, 42)), (292, (120, 100, 76, 120))]
    kr = [(100, K), (112, K), (120, (90, 90, 90)), (127, clear((160, 160, 160))), (133, clear((160, 160, 160))), (142, (70, 70, 72)), (150, K), (300, K)]
    cv.fill(_arc(cx, cy, r, r + 1.2, 134, 181, 2.6, 3.0), [(100, BR), (130, (118, 84, 52))])
    cv.fill(_arc(cx, cy, r - 2.7, r - 1.4, 136, 181, 2.0, 2.8), [(100, K), (130, K)])
    cv.fill(_arc(cx, cy, r, r + 1.2, 180.5, 305, 0, 0, wf=lambda u: 3.0 - 1.2 * u), ring)
    cv.fill(_arc(cx, cy, r, r + 1.2, 300, 328, 0, 0, wf=lambda u: 1.7 - 0.9 * u), ring)
    cv.fill(_arc(cx, cy, r - 2.7, r - 0.6, 180.5, 332, 0, 0, wf=lambda u: 2.8 - 1.7 * u), kr)
    cv.fill(_arc(cx, cy, r - 0.2, r + 1.0, 339, 357, 0, 0, wf=lambda u: 0.7 - 0.5 * u), [(280, (110, 96, 80)), (292, (150, 140, 128))])
    cv.fill(_arc(cx, cy, r + 0.3, r + 1.2, 87, 133, 0, 0, wf=lambda u: 0.25 + 1.6 * u), [(130, BR), (180, (150, 122, 90)), (202, (196, 178, 150, 60))])
    # blue wing, black shadow under it
    cv.fill([(180, 102.6), (297, 80.8), (283, 96.5), (225, 130), (340, 65.6), (281, 78.6)], [(180, clear(K)), (205, K), (300, K)])
    cv.fill([(222, 131.5), (283, 96.3), (339.5, 65.0), (300, 88.8), (220, 134.6)], [(215, clear(K)), (232, K)])
    cv.fill([(185, 99.2), (281, 77.0), (339, 63.2), (300, 86.4), (223, 130.6), (297, 80.6), (204, 98.0)],
            [(185, (30, 150, 214)), (212, (0, 92, 176)), (290, (0, 104, 186)), (339, (0, 140, 206))])
    # silver wing with bronze pin line and black lower edge
    cv.fill([(204, 97.8), (290, 82.6), (278, 91.5), (262, 101.5), (222, 129.8), (180, 157.5), (156, 169.2), (172, 157), (226, 113), (242, 99.2), (242, 98)],
            [(150, (206, 210, 212, 0)), (166, (186, 192, 196)), (205, (188, 194, 200)), (226, (168, 174, 180)), (246, (96, 104, 114)),
             (262, (92, 100, 110)), (290, (206, 210, 212))])
    cv.fill([(69, 129.2), (100, 116.2), (150, 105.8), (205, 98.2), (244, 97.4), (240, 104.6), (150, 118.5), (134, 124.2), (178, 130.2)],
            [(69, (52, 60, 68)), (84, (104, 112, 118)), (104, (170, 176, 180)), (140, (196, 201, 203)), (178, (206, 210, 211))])
    cv.fill([(70, 131.2), (178, 129.4), (180, 131.2), (150, 131.6)], [(70, K), (165, K), (180, clear(K))])
    cv.fill(np.vstack([_spline([(131.5, 124.4), (140, 118.6), (152, 115.4), (180, 110.2), (238, 98.2)]), [(243.4, 98.0), (243.2, 100.4)],
                       _spline([(239, 104.8), (180, 114.4), (152, 118.9), (143, 121.2), (134, 126.0)])]),
            [(130, K), (170, K), (205, (44, 48, 56)), (244, (40, 42, 50))])
    for a, b, w, st in (((87, 126.6), (100, 120.0), 0.6, 1), ((100, 120.0), (160, 110.8), 0.5, 1), ((160, 110.8), (274, 89.6), 0.45, 1),
                        ((275, 88.6), (258, 102.0), 0.6, 1), ((258, 102.0), (205, 135.5), 0.5, 1), ((205, 135.5), (165, 160.0), 0.4, 0),
                        ((87, 126.6), (130, 126.8), 0.5, 0)):
        a, b = np.array(a), np.array(b)
        n = np.array([-(b - a)[1], (b - a)[0]]) / np.linalg.norm(b - a) * w
        c = (150, 116, 80)
        cv.fill([a + n, b + n, b - n, a - n], [(min(a[0], b[0]), (*c, 255 if st else 40)), (max(a[0], b[0]), (*c, 255))])
    # black edge below the silver wing and the tail
    cv.fill([(290, 84.4), (272, 97.6), (240, 117.6), (222, 131.0), (157, 170.4), (157.6, 168.2), (221, 129.0), (239, 115.6), (270, 95.2), (286, 84.6)], [(157, K), (290, K)])
    cv.fill([(127, 186.6), (157, 168.0), (150, 174.6), (131, 185.6)], [(126, (150, 152, 154)), (140, K), (152, clear(K))])
    cv.fill(np.vstack([[(212, 138.4)], _spline([(190, 153.0), (165, 168.0), (150, 178.6), (133.6, 199.0)]),
                       _spline([(131, 201.4), (110, 211), (95, 219.4), (74.5, 236.6)]), _spline([(73.4, 238), (96, 221.6), (112, 213), (134, 203.4)]),
                       _spline([(136, 201), (152, 182.2), (168, 169.8), (192, 154.4), (212, 139.6)])]), [(73, K), (200, K), (212, (22, 19, 20, 90))])
    cv.fill(np.vstack([_spline([(72.4, 235.4), (88, 220.4), (104, 204.8), (120, 193.6), (134, 186.6), (156, 171.8), (182, 157.0)]),
                       _spline([(166, 167.0), (150, 178.0), (132.4, 199.6)]), _spline([(130, 200.4), (110, 209.6), (94, 218.2), (73.0, 236.4)])]),
            [(73, (122, 86, 48)), (92, (160, 122, 78)), (112, (190, 166, 134)), (134, (206, 194, 172)), (165, (196, 184, 160)), (182, (150, 128, 100))])
    im = cv.image()
    # company name
    d = ImageDraw.Draw(im)
    px = lambda x, y: ((x - EMB_ORG[0]) * SCALE, (y - EMB_ORG[1]) * SCALE)
    x0, yb = px(185, 200.6)
    h = 7.2 * SCALE
    _jr(d, x0, yb, h, (38, 38, 40, 255))
    f = ImageFont.truetype(LATIN % "Bold", int(h * 1.38))
    tx = Image.new("L", (1400, 90), 0)
    ImageDraw.Draw(tx).text((4, 70), owner, font=f, fill=255, anchor="ls")
    b = tx.getbbox()
    tx = tx.crop((b[0], b[1], b[2], 70))
    w = int((370 - 205.8) * SCALE)
    tx = tx.resize((w, int(h)), Image.LANCZOS)
    im.paste((38, 38, 40, 255), (int(px(205.8, 0)[0]), int(yb - h)), tx)
    return im


def _jr(d, x, yb, h, col):
    """JR mark: angular J and R of one stroke width, sharing the slope."""
    s = h * 0.26
    w = h * 1.78
    j = [(x, yb), (x, yb - s), (x + 0.26 * w, yb - s), (x + 0.32 * w, yb - s * 1.35), (x + 0.32 * w, yb - h), (x + 0.32 * w + s, yb - h),
         (x + 0.32 * w + s, yb - s * 0.9), (x + 0.32 * w + s * 0.2, yb)]
    a = x + 0.60 * w
    r = [(a, yb), (a, yb - h), (x + 0.92 * w, yb - h), (x + w, yb - 0.86 * h), (x + w, yb - 0.50 * h), (x + 0.93 * w, yb - 0.36 * h),
         (x + 0.86 * w, yb - 0.36 * h), (x + w, yb), (x + w - s * 1.25, yb), (x + 0.73 * w, yb - 0.36 * h - s * 0.2), (x + 0.73 * w, yb - 0.36 * h - s * 0.7),
         (x + w - s * 1.05, yb - 0.60 * h), (x + w - s * 1.05, yb - 0.74 * h), (a + s, yb - 0.74 * h), (a + s, yb)]
    d.polygon(j, fill=col)
    d.polygon(r, fill=col)


def mark_atlas(var):
    v = S.VARIANTS[var]
    A = Image.new("RGBA", ATLAS, (128, 128, 128, 0))

    def put(name, im):
        x, y, w, h = RECT[name]
        assert im.size == (w, h), (name, im.size)
        A.paste(im, (x, y))

    def blank(name, col=(128, 128, 128, 0)):
        im = Image.new("RGBA", RECT[name][2:], col)
        return im, ImageDraw.Draw(im)
    put("emblem", emblem(v["owner"]))
    # car number
    g = (106, 104, 102)
    im, d = blank("number", (*g, 0))
    _jr(d, 10, 112, 92, (*g, 255))
    d.text((222, 112), v["number"], font=ImageFont.truetype(LATIN % "Bold", 128), fill=(*g, 255), anchor="ls")
    put("number", im)
    # no smoking + car number sign
    im, d = blank("car1", (255, 255, 255, 0))
    red = (206, 74, 74, 255)
    d.ellipse((6, 11, 114, 119), fill=red)
    d.ellipse((17, 22, 103, 108), fill=(248, 247, 242, 255))
    d.rectangle((28, 60, 78, 72), fill=(70, 70, 72, 255))
    d.rectangle((82, 60, 92, 72), fill=red)
    d.line((28, 33, 92, 97), fill=red, width=11)
    d.rectangle((160, 5, 280, 125), fill=(104, 134, 164, 255))
    d.text((220, 65), "1", font=ImageFont.truetype(LATIN % "Bold", 118), fill=(250, 250, 248, 255), anchor="mm")
    put("car1", im)
    im, d = blank("crew", (104, 134, 164, 255))
    d.ellipse((34, 14, 56, 36), fill=(245, 245, 243, 255))
    d.polygon([(26, 42), (64, 42), (64, 84), (56, 84), (56, 118), (34, 118), (34, 84), (26, 84)], fill=(245, 245, 243, 255))
    put("crew", im)
    for n in ("plate_a", "plate_b"):
        im, d = blank(n, (214, 214, 210, 255))
        d.rectangle((4, 4, 215, 255), outline=(120, 122, 124, 255), width=5)
        if n == "plate_a":
            d.rectangle((24, 30, 196, 230), fill=(120, 122, 126, 255))
            for i in range(9):
                d.rectangle((34, 46 + i * 20, 186 - (i % 3) * 24, 54 + i * 20), fill=(226, 226, 222, 255))
        else:
            d.rectangle((40, 96, 180, 164), fill=(150, 152, 154, 255))
            d.rectangle((40, 96, 180, 164), outline=(90, 92, 94, 255), width=5)
        put(n, im)
    # car number on the roof
    im, d = blank("roof1", (244, 244, 240, 0))
    d.text((230, 230), "1", font=ImageFont.truetype(LATIN % "Bold", 520), fill=(244, 244, 240, 255), anchor="mm")
    put("roof1", im)
    im, d = blank("brake", (120, 120, 116, 0))
    d.text((210, 35), "ブレーキ制御", font=ImageFont.truetype(KANJI, 60), fill=(120, 120, 116, 255), anchor="mm")
    put("brake", im)
    im, d = blank("jack", (120, 120, 116, 0))
    d.polygon([(60, 8), (112, 100), (8, 100)], outline=(120, 120, 116, 255), width=9)
    put("jack", im)
    return A


def led(kind, var):
    """Dot raster display drawn at its real resolution."""
    if kind == "led":
        n = (192, 58)
        im = Image.new("RGB", n, (4, 4, 5))
        d = ImageDraw.Draw(im)
        d.fontmode = "1"
        a, b, dest, line = ("かがやき", "531", ("金", "沢"), "次は 長野") if var == "e7" else ("つるぎ", "715", ("金", "沢"), "停車駅：新高岡")
        d.rounded_rectangle((3, 3, 75, 54), 5, fill=(78, 92, 214) if var == "e7" else (70, 78, 196))
        fs = 17 if len(a) == 4 else 22
        d.text((39, 18), a, font=ImageFont.truetype(KANJI, fs), fill=(255, 255, 255), anchor="mm")
        d.text((39, 41), b, font=ImageFont.truetype(LATIN % "Bold", 22), fill=(255, 255, 255), anchor="mm")
        for x, c in zip((106, 160), dest):
            d.text((x, 19), c, font=ImageFont.truetype(KANJI, 30), fill=(255, 255, 255), anchor="mm")
        d.text((82, 45), line, font=ImageFont.truetype(KANJI, 16), fill=(120, 255, 120) if var == "e7" else (255, 255, 255), anchor="lm")
    else:
        n = (72, 30)
        im = Image.new("RGB", n, (4, 4, 5))
        d = ImageDraw.Draw(im)
        d.fontmode = "1"
        t, c = ("指定席", (90, 255, 110)) if var == "e7" else ("自由席", (255, 214, 60))
        d.text((36, 15), t, font=ImageFont.truetype(KANJI, 21), fill=c, anchor="mm")
    k = 6
    a = np.asarray(im, float).repeat(k, 0).repeat(k, 1)
    q = np.arange(k) - (k - 1) / 2
    dot = np.clip(1.25 - 0.13 * (q[:, None] ** 2 + q[None] ** 2), 0.12, 1.0)
    a = a * np.tile(dot, (n[1], n[0]))[..., None]
    # black glass margin
    m = 1.04
    out = Image.new("RGB", (int(n[0] * k * m), int(n[1] * k * 1.10)), (5, 5, 6))
    out.paste(Image.fromarray(np.uint8(a)), ((out.width - n[0] * k) // 2, (out.height - n[1] * k) // 2))
    return out


def seat_red():
    """Red moquette with diagonal lattice and dark lozenges (tile)."""
    n = 256
    y, x = np.mgrid[0:n, 0:n] / n
    base = np.array([150, 34, 26.0]) * np.ones((n, n, 1))
    u, v = (x + y) % 1, (x - y) % 1
    los = ((u > 0.36) & (u < 0.70) & (v > 0.36) & (v < 0.70))
    base = np.where(los[..., None], np.array([64, 60, 62.0]), base)
    for c in (0.08, 0.28, 0.78, 0.98):
        for q in (u, v):
            ln = np.abs(q - c) < 0.012
            base = np.where(ln[..., None], np.array([86, 26, 24.0]), base)
    w = 0.94 + 0.06 * np.sign(np.sin(2 * np.pi * x * 32) * np.sin(2 * np.pi * y * 32))
    return Image.fromarray(np.uint8(np.clip(base * w[..., None], 0, 255)))


def _noise(h, w, cells, rng):
    """Smooth value noise, tileable in neither direction."""
    g = rng.random((cells[0] + 2, cells[1] + 2))
    im = Image.fromarray(np.uint8(g * 255)).resize((w, h), Image.BICUBIC)
    return np.asarray(im, float) / 255


def grime(sk, polys=None):
    """Grayscale multiplier of the paint: mostly clean, dust low on the
    skirt and behind the bogies, faint streaks, contact shadow at the door
    frames and under the gutters.  Axes: x along the car, arc length down."""
    from body import TEX_LEN, TEX_S, TEX_X0
    W, H = 4096, 1024
    rng = np.random.default_rng(723)
    x = TEX_X0 + (np.arange(W) + 0.5) / W * TEX_LEN
    s = (np.arange(H) + 0.5) / H * TEX_S
    # height of the skin at (x, s)
    from surf import p_of_x
    p = np.clip(p_of_x(np.minimum(x, S.X_TIP - 1e-4)) / (sk.p[1] - sk.p[0]), 0, len(sk.p) - 1).astype(int)
    z = np.empty((H, W))
    for i, k in enumerate(p):
        z[:, i] = np.interp(s, sk.s[k], sk.G[k, :, 2])
    X = np.broadcast_to(x, (H, W))
    n1 = _noise(H, W, (10, 60), rng)
    n2 = _noise(H, W, (16, 110), rng)
    st = _noise(H, W, (3, 900), rng)                        # vertical streaks
    d = np.zeros((H, W))
    d += 0.16 * np.clip((0.78 - z) / 0.6, 0, 1) * (0.55 + 0.6 * n1)          # skirt dust
    for c in (S.BOGIE_X, -S.BOGIE_X):                       # brake dust around the bogies
        r = np.hypot((X - c) / 2.3, (z - 0.25) / 0.62)
        d += 0.20 * np.clip(1.15 - r, 0, 1) * (0.5 + 0.7 * n2)
    d += 0.05 * np.clip((1.3 - z) / 1.0, 0, 1) * (0.4 + st)
    d += 0.045 * np.clip(st - 0.55, 0, 1) * np.clip((3.3 - z) / 1.6, 0, 1)
    d += 0.09 * np.clip((z - 3.42) / 0.2, 0, 1) * (0.35 + 0.9 * n1) * np.clip((6.0 - X) / 2.0, 0, 1)  # roof soot
    d += 0.16 * np.clip((-11.9 - X) / 0.5, 0, 1) * (0.5 + 0.7 * n2)           # car end
    d *= 1 - 0.65 * np.clip((X - 10.2) / 1.0, 0, 1)             # the nose is washed
    d *= 0.75
    # contact shadows: door frames, windows
    def box(x0, x1, z0, z1, w, a):
        ax = np.maximum(x0 - X, X - x1)
        az = np.maximum(z0 - z, z - z1)
        out = np.hypot(np.maximum(ax, 0), np.maximum(az, 0)) + np.minimum(np.maximum(ax, az), 0)
        return a * np.exp(-(out / w) ** 2) * (z > 1.0) * (z < 3.35)
    for q in (S.DOOR_F, S.DOOR_R, S.CREW_DOOR):
        d = np.maximum(d, box(q[0] - 0.05, q[1] + 0.05, q[2] - 0.02, q[3] + 0.05, 0.035, 0.13))
    for c in S.windows():
        d = np.maximum(d, box(c - S.WIN[0] / 2, c + S.WIN[0] / 2, S.WIN_ZC - S.WIN[1] / 2, S.WIN_ZC + S.WIN[1] / 2, 0.022, 0.10))
    g = np.clip(1 - d, 0.55, 1.0)
    tint = np.stack([g ** 0.92, g ** 1.0, g ** 1.12], -1)    # brownish dust
    return Image.fromarray(np.uint8(tint * 255))


def build(var, sk, outdir):
    """Write the images to outdir, return {name: bpy image}."""
    os.makedirs(outdir, exist_ok=True)
    ims = {"mark": mark_atlas(var), "led": led("led", var), "led_small": led("led_small", var), "seat_red": seat_red(), "grime": grime(sk)}
    out = {}
    for k, im in ims.items():
        ext = "png" if k != "grime" else "jpg"
        path = os.path.join(outdir, f"e7_{var}_{k}.{ext}" if k in ("mark", "led", "led_small") else f"e7_{k}.{ext}")
        im.save(path, quality=90)
        b = bpy.data.images.load(path, check_existing=True)
        b.name = os.path.basename(path)
        out[k] = b
    return out


def rect_uv(name):
    """(u0, v0, u1, v1) of a decal in the atlas (v up)."""
    x, y, w, h = RECT[name]
    return x / ATLAS[0], 1 - (y + h) / ATLAS[1], (x + w) / ATLAS[0], 1 - y / ATLAS[1]

