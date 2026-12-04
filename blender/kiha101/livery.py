"""Livery atlas + decal / LED / tileable texture generation (PIL + numpy).

The body atlas is a planar box projection:
  side +Y and side -Y share the same drawing (the car is point-symmetric),
  end B and end A share the same drawing, plus roof and underside regions.
UV mapping in uv_for() must match the drawing done here.
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from kiha101 import spec as S

SPAN = 16.6                     # metres per atlas unit
FONT_JP = "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf"
FONT_BI = "/usr/share/fonts/truetype/liberation/LiberationSans-BoldItalic.ttf"
FONT_B = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
FONT_I = "/usr/share/fonts/truetype/liberation/LiberationSans-Italic.ttf"

WHITE = (234, 236, 235)
ROOF = (206, 208, 207)
BLUE = (36, 140, 222)          # Mogami blue (sampled from photos, sunlit)
BLUE_EDGE = (128, 136, 146)    # thin grey outline around the blue panel
BLACK = (22, 24, 26)
UNDER = (52, 52, 50)
CAR_NO = "101-7"

# Paint schemes.  Only "aterazawa" was ever carried by a real KiHa 101; the
# two KiHa 100-series schemes are "what-if" variants applied to this body
# (colours sampled from photos of KiHa 100-46 / 100-35, see README).
LIVERIES = {
    "aterazawa": dict(
        kind="aterazawa", title="左沢線 FRUITS LINER（実車・現行）",
        body=WHITE, roof=ROOF, blue=BLUE, edge=BLUE_EDGE, gangdoor=BLUE, text=(40, 40, 40)),
    "kiha100": dict(
        kind="kiha100", title="キハ100系 標準色（if）",
        body=(231, 237, 224), roof=(200, 204, 198), accent=(122, 160, 46), gangdoor=(122, 160, 46),
        text=(30, 30, 30), black_face=False),
    "kiha100_black": dict(
        kind="kiha100", title="キハ100系 ブラック顔・登場時風（if）",
        body=(231, 237, 224), roof=(200, 204, 198), accent=(122, 160, 46), gangdoor=(122, 160, 46),
        text=(30, 30, 30), black_face=True),
}
LIVERY_ORDER = ["aterazawa", "kiha100", "kiha100_black"]

# region origins (u0, v0) and in-plane metric origin
REG = {
    "sideL": (0.0, 0.00),
    "sideR": (0.0, 0.18),
    "roof": (0.0, 0.36),
    "endB": (0.0, 0.55),
    "endA": (0.20, 0.55),
    "bottom": (0.0, 0.78),
}


def uv_for(region, x, y, z):
    """World position on the body -> atlas uv for the region."""
    u0, v0 = REG[region]
    if region == "sideL":       # +Y side, viewer's right is -X
        s, t = 8.30 - x, z - 0.90
    elif region == "sideR":     # -Y side, viewer's right is +X
        s, t = x + 8.30, z - 0.90
    elif region == "roof":
        s, t = x + 8.30, y + 1.50
    elif region == "endB":      # viewer at +X, right is +Y
        s, t = y + 1.55, z - 0.20
    elif region == "endA":      # viewer at -X, right is -Y
        s, t = 1.55 - y, z - 0.20
    else:
        s, t = x + 8.30, y + 1.50
    return u0 + s / SPAN, v0 + t / SPAN


def region_for(nx, ny, nz):
    ax, ay, az = abs(nx), abs(ny), abs(nz)
    if ay >= ax and ay >= az * 0.9:
        return "sideL" if ny > 0 else "sideR"
    if ax >= az:
        return "endB" if nx > 0 else "endA"
    return "roof" if nz > 0 else "bottom"


# ---------------------------------------------------------------------------
# drawing helpers in metric region coordinates
# ---------------------------------------------------------------------------

class Canvas:
    def __init__(self, img, N, region):
        self.img, self.N, self.region = img, N, region
        self.d = ImageDraw.Draw(img)
        self.u0, self.v0 = REG[region]
        self.ppm = N / SPAN

    def px(self, s, t):
        u = self.u0 + s / SPAN
        v = self.v0 + t / SPAN
        return u * self.N, (1.0 - v) * self.N

    def rect(self, s0, t0, s1, t1, fill, r=0.0):
        x0, y1 = self.px(s0, t0)
        x1, y0 = self.px(s1, t1)
        if r > 0:
            self.d.rounded_rectangle([x0, y0, x1, y1], radius=r * self.ppm, fill=fill)
        else:
            self.d.rectangle([x0, y0, x1, y1], fill=fill)

    def poly(self, pts, fill):
        self.d.polygon([self.px(s, t) for s, t in pts], fill=fill)

    def line(self, pts, fill, w):
        self.d.line([self.px(s, t) for s, t in pts], fill=fill, width=max(1, int(w * self.ppm)), joint="curve")

    def text(self, s, t, txt, h, fill, font=FONT_B, anchor="lm", skew=0.0):
        size = max(6, int(h * self.ppm))
        f = ImageFont.truetype(font, size)
        x, y = self.px(s, t)
        if skew == 0.0:
            self.d.text((x, y), txt, font=f, fill=fill, anchor=anchor)
        else:
            bbox = self.d.textbbox((0, 0), txt, font=f)
            w, hh = bbox[2] - bbox[0] + 40, bbox[3] - bbox[1] + 40
            tmp = Image.new("RGBA", (w, hh), (0, 0, 0, 0))
            ImageDraw.Draw(tmp).text((20 - bbox[0], 20 - bbox[1]), txt, font=f, fill=fill)
            tmp = tmp.transform(tmp.size, Image.AFFINE, (1, skew, -skew * hh / 2, 0, 1, 0), Image.BICUBIC)
            self.img.paste(tmp, (int(x - 20), int(y - hh / 2)), tmp)


def draw_emblem(c, s, t, w, h):
    """Simplified Aterazawa-line style mountain emblem (s,t = lower-left)."""
    base = t + h * 0.38
    top = t + h
    c.poly([(s, base), (s + w * 0.5, top), (s + w * 0.86, base)], (60, 160, 70))
    c.poly([(s + w * 0.52, top - 0.004), (s + w * 0.58, top - 0.004), (s + w * 0.92, base), (s + w * 0.86, base)],
           (210, 60, 150))
    c.poly([(s + w * 0.60, top - 0.01), (s + w * 0.66, top - 0.01), (s + w * 1.0, base), (s + w * 0.94, base)],
           (70, 80, 200))
    for k in range(4):
        tt = base - 0.012 - k * h * 0.075
        c.rect(s + w * 0.02, tt - h * 0.022, s + w * 0.98, tt, (60, 110, 200))
    c.text(s + w * 0.5, t + h * 0.03, "ATERAZAWA LINE", h * 0.06, (60, 110, 200), FONT_B, anchor="mm")


def draw_liner_logo(c, s, t, scale=1.0):
    """FRUITS LINER logo: s,t = left/bottom of 'LINER'."""
    h = 0.27 * scale
    # swoosh: tapered yellow band sweeping up to the right, behind the text
    pts_top, pts_bot = [], []
    n = 40
    for i in range(n + 1):
        a = i / n
        ss = s - 0.30 * scale + a * 1.95 * scale
        tt = t + h * (1.05 + 1.0 * a ** 1.7)
        wdt = (0.006 + 0.034 * math.sin(math.pi * min(1.0, a * 1.1))) * scale
        pts_top.append((ss, tt + wdt))
        pts_bot.append((ss, tt - wdt * 0.7))
    c.poly(pts_top + pts_bot[::-1], (250, 214, 40))
    c.line([(s + 0.25 * scale, t + h * 1.28), (s + 1.68 * scale, t + h * 2.12)], (255, 255, 255), 0.006 * scale)
    c.text(s + 0.10 * scale, t + h * 0.5, "LINER", h, (255, 255, 255), FONT_BI, anchor="lm", skew=-0.25)
    c.text(s + 0.06 * scale, t + h * 1.25, "FRUITS", h * 0.26, (255, 255, 255), FONT_BI, anchor="lm", skew=-0.25)


def _side_common_text(c, L):
    col = L["text"]
    # car number on the lower band
    c.text(8.30 + 4.25, 1.22 - 0.90, "キハ101-7", 0.075, col, FONT_JP, anchor="mm")
    # depot code / capacity plate texts near door_b
    xd = 8.30 - (S.SIDE_OPEN["door_b"][0] - 0.18)
    c.text(xd, 1.27 - 0.90, "仙ヤマ", 0.045, col, FONT_JP, anchor="mm")
    c.text(xd, 1.21 - 0.90, "定員 107", 0.035, col, FONT_JP, anchor="mm")
    c.text(xd, 1.16 - 0.90, "自重 32.5t", 0.035, col, FONT_JP, anchor="mm")
    # inspection record (検査表記) near A end bottom
    c.text(8.30 + 7.55, 1.10 - 0.90, "郡山総車セ 23-12", 0.03, col, FONT_JP, anchor="mm")


def _window_band(c):
    bs0, bs1 = 8.30 - (S.WIN_X1 + 0.04), 8.30 - (S.WIN_X0 - 0.04)
    c.rect(bs0, S.BLACK_Z0 - 0.90, bs1, S.BLACK_Z1 - 0.90, BLACK, r=0.05)


def _arc(cx, cz, rx, rz, a0, a1, n=10):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cz + rz * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def k100_panel():
    """Outline (x, z) of the white side panel of the KiHa 100 standard
    livery on the +Y side: up to the cant rounding, rounded corners, the sill
    band dipping to the sill round each passenger door with 45-degree steps
    (photo 100-46).  The -Y side is the point mirror (same atlas drawing)."""
    xe = S.XE - S.K100_END_W
    zt, zb = S.K100_PANEL_TOP, S.K100_BAND_TOP
    rt, rl = S.K100_PANEL_R_TOP, S.K100_PANEL_R_LOW
    h, lo = zb - S.ZB, S.ZB - 0.10
    si, so = S.K100_STEP_IN, S.K100_STEP_OUT
    notches = []
    for nm, end in (("door_a", -1), ("door_b", 1)):
        d0, d1 = S.SIDE_OPEN[nm][:2]
        if end > 0:     # car end towards +X
            notches += [(d0 - si - h, zb), (d0 - si + 0.10, lo), (d1 + so - 0.10, lo), (d1 + so + h, zb)]
        else:
            notches += [(d0 - so - h, zb), (d0 - so + 0.10, lo), (d1 + si - 0.10, lo), (d1 + si + h, zb)]
    notches.sort()
    pts = _arc(-xe + rl, zb + rl, rl, rl, 180, 270)            # bottom left corner
    pts += notches
    pts += _arc(xe - rl, zb + rl, rl, rl, 270, 360)            # bottom right
    pts += _arc(xe - rt, zt - rt, rt, rt, 0, 90)               # top right
    pts += _arc(-xe + rt, zt - rt, rt, rt, 90, 180)            # top left
    return pts


def hood_arc_z(ax):
    """Paint edge seen from the side at the top outer corners of the cab:
    height of the KiHa 100 hood arc at |x| = ax.  A quarter ellipse from
    the facet top ~0.3 m behind the end down to the end just under the
    cant (photo 100-46); level with the facet top further back."""
    rx, z0 = S.K100_HOOD_ARC
    ztop = S.ROOF_FZ - 0.005
    dx = ax - (S.XE - rx)
    if dx <= 0:
        return ztop
    return z0 + (ztop - z0) * math.sqrt(max(0.0, 1.0 - min(1.0, dx / rx) ** 2))


def corner_region(x, y, z, reg):
    """Atlas region of a painted face in a top outer corner of the cab
    (|x| > XE - hood arc width, z > 3.0, |y| > 1.0).  Over the rounding the
    face normals turn from side to roof to end, so a normal-based choice
    flips from face to face and the regions' paint does not meet along a
    clean line.  Here the region follows the position instead: the end face
    inside the corner strips and the hood above the arc keep their own
    regions (`reg`, the normal-based one: roof or end, painted alike there in
    the KiHa 100 schemes), everything else is projected from the side,
    where the hood arc is drawn."""
    ax, ay = abs(x), abs(y)
    if ax > S.XE - 0.03 and ay <= S.END_STRIP_Y and z < S.ZS - 0.02:
        return "endB" if x > 0 else "endA"
    if ay < S.ROOF_FY - 0.03 and z > hood_arc_z(ax):
        return reg if reg in ("roof", "endA", "endB") else "roof"
    return "sideL" if y > 0 else "sideR"


def k100_hood_arcs():
    """Regions (x, z) beyond the hood arc at both ends (see hood_arc_z)."""
    rx, z0 = S.K100_HOOD_ARC
    out = []
    for sgn in (1, -1):
        cx = S.XE - rx
        arc = [(cx + rx * math.sin(math.radians(a)), hood_arc_z(cx + rx * math.sin(math.radians(a))))
               for a in range(0, 91, 3)]
        pts = [(cx, 4.0)] + arc + [(S.XE + 0.2, z0), (S.XE + 0.2, 4.0)]
        out.append([(sgn * x, z) for x, z in pts])
    return out


def draw_side(c, L):
    c.rect(0, 0, SPAN, 2.9, L["body"])
    if L["kind"] == "aterazawa":
        s0 = 8.30 - (S.XE - S.BLUE_END)
        s1 = 8.30 + (S.XE - S.BLUE_END)
        t0, t1 = S.BLUE_Z0 - 0.90, S.BLUE_Z1 - 0.90
        c.rect(s0 - 0.03, t0 - 0.03, s1 + 0.03, t1 + 0.03, L["edge"], r=0.12)
        c.rect(s0, t0, s1, t1, L["blue"], r=0.10)
        _window_band(c)
        # FRUITS LINER logo below the A-end part of the window block
        draw_liner_logo(c, 8.30 + 3.4, 1.47 - 0.90, 1.0)
        # emblem between door_b and the window block, at window height
        draw_emblem(c, 8.30 - 4.62, 2.28 - 0.90, 0.26, 0.24)
    else:
        g = L["accent"]
        # lime green round a white side panel (photo 100-46): the green is
        # the roof shoulder facet, the vertical end strips and the sill band
        c.rect(0, 0, SPAN, 2.9, g)
        c.poly([(8.30 - x, z - 0.90) for x, z in k100_panel()], L["body"])
        # the hood rounding seen from the side: body colour beyond its arc
        for pts in k100_hood_arcs():
            c.poly([(8.30 - x, z - 0.90) for x, z in pts], L["body"])
        # passenger doors green above the waist (lower part body colour)
        for nm in ("door_a", "door_b"):
            x0, x1, z0, z1, _r = S.SIDE_OPEN[nm]
            c.rect(8.30 - x1 - 0.01, 1.40 - 0.90, 8.30 - x0 + 0.01, z1 + 0.01 - 0.90, g)
        _window_band(c)
    _side_common_text(c, L)


def draw_end(c, L):
    c.rect(0, 0, 3.1, 3.6, L["body"])
    num_col = (70, 72, 74)
    if L["kind"] == "aterazawa":
        # emblem on the viewer-left panel, centred under the window
        wc = (S.FRONT_WIN[0][0] + S.FRONT_WIN[0][1]) / 2
        draw_emblem(c, 1.55 + wc - 0.22, 1.35 - 0.20, 0.44, 0.34)
    else:
        g = L["accent"]
        # the side outline wraps round the front corners
        c.rect(0, 0, 1.55 - S.END_STRIP_Y, 3.6, g)
        c.rect(1.55 + S.END_STRIP_Y, 0, 3.1, 3.6, g)
        if not L.get("black_face"):
            # green reinforcing plates on the lower front corners (KiHa 100-0,
            # photo 100-46); painted underneath too, for the LOD without them
            yo, w, _z0, z1, _t = S.K100_PLATE
            c.rect(0, 0, 1.55 - (yo - w), z1 - 0.20, g)
            c.rect(1.55 + (yo - w), 0, 3.1, z1 - 0.20, g)
        if L.get("black_face"):
            # up to just under the hood rounding, so the edge stays on the
            # flat end face (on the hood the faces switch between the end
            # and roof regions)
            ys = [S.COLUMN_HW + (S.END_STRIP_Y - S.COLUMN_HW) * i / 24 for i in range(25)]
            top = [(y, min(3.42, S.end_face_top(y) - 0.012)) for y in ys]
            for sgn in (1, -1):
                pts = [(sgn * S.COLUMN_HW, S.ZB)] + [(sgn * y, z) for y, z in top] + [(sgn * S.END_STRIP_Y, S.ZB)]
                c.poly([(1.55 + y, z - 0.20) for y, z in pts], BLACK)
            num_col = (225, 228, 222)
    # car number above the viewer-left window
    wc = (S.FRONT_WIN[0][0] + S.FRONT_WIN[0][1]) / 2
    c.text(1.55 + wc, S.FRONT_WIN_Z[1] + 0.045 - 0.20, CAR_NO, 0.075, num_col, FONT_B, anchor="mm")


def make_livery(path, N=8192, L=None):
    L = L or LIVERIES["aterazawa"]
    img = Image.new("RGB", (N, N), UNDER)
    for reg in ("sideL", "sideR"):
        draw_side(Canvas(img, N, reg), L)
    for reg in ("endB", "endA"):
        draw_end(Canvas(img, N, reg), L)
    c = Canvas(img, N, "roof")
    c.rect(0, 0, SPAN, 3.0, L["roof"])
    if L["kind"] == "kiha100":
        # the front hood is painted like the front, the roof proper grey
        hx = S.XE - S.K100_HOOD_ARC[0]
        c.rect(0, 0, 8.30 - hx, 3.0, L["body"])
        c.rect(8.30 + hx, 0, SPAN, 3.0, L["body"])
    c = Canvas(img, N, "bottom")
    c.rect(0, 0, SPAN, 3.0, UNDER)
    img.save(path, optimize=False, compress_level=3)
    return path


# ---------------------------------------------------------------------------
# small textures
# ---------------------------------------------------------------------------

def led_image(path, text, w=1024, h=256, color=(255, 150, 30), sub=None):
    """Orange LED matrix style destination display."""
    big = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(big)
    f = ImageFont.truetype(FONT_JP, int(h * 0.62))
    d.text((w / 2, h / 2), text, font=f, fill=255, anchor="mm")
    # quantise into a dot matrix
    cols, rows = 96, 24
    small = big.resize((cols, rows), Image.BILINEAR)
    arr = (np.asarray(small) > 90).astype(np.float32)
    out = np.zeros((h, w, 3), np.float32)
    cw, ch = w / cols, h / rows
    yy, xx = np.mgrid[0:h, 0:w]
    ci = np.clip((xx / cw).astype(int), 0, cols - 1)
    ri = np.clip((yy / ch).astype(int), 0, rows - 1)
    fx = (xx / cw) % 1.0 - 0.5
    fy = (yy / ch) % 1.0 - 0.5
    dot = np.clip(1.0 - (fx * fx + fy * fy) / 0.16, 0, 1)
    on = arr[ri, ci] * dot
    off = 0.06 * dot
    for k in range(3):
        out[..., k] = on * color[k] / 255.0 + off * 0.3
    Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).save(path)
    return path


def screen_image(path, w=1024, h=512):
    img = Image.new("RGB", (w, h), (10, 20, 40))
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONT_JP, 46)
    f2 = ImageFont.truetype(FONT_JP, 30)
    d.rectangle([0, 0, w, 70], fill=(20, 90, 170))
    d.text((20, 12), "運賃表 / FARE", font=f, fill=(255, 255, 255))
    stations = ["北山形", "東金井", "羽前山辺", "羽前金沢", "羽前長崎", "南寒河江", "寒河江", "西寒河江", "羽前高松", "柴橋", "左沢"]
    for i, stn in enumerate(stations):
        x = 20 + (i % 4) * 250
        y = 90 + (i // 4) * 130
        d.rectangle([x, y, x + 230, y + 110], outline=(80, 140, 220), width=3)
        d.text((x + 10, y + 8), stn, font=f2, fill=(255, 255, 255))
        d.text((x + 10, y + 55), f"{150 + i * 40}", font=f, fill=(255, 220, 80))
    img.save(path)
    return path


def gauge_image(path, n=512):
    img = Image.new("RGB", (n, n), (15, 15, 15))
    d = ImageDraw.Draw(img)
    d.ellipse([20, 20, n - 20, n - 20], fill=(235, 235, 230))
    for k in range(13):
        a = math.radians(225 - k * 22.5)
        r0, r1 = n * 0.36, n * 0.44
        c = n / 2
        d.line([(c + r0 * math.cos(a), c - r0 * math.sin(a)), (c + r1 * math.cos(a), c - r1 * math.sin(a))],
               fill=(20, 20, 20), width=6)
    a = math.radians(140)
    d.line([(n / 2, n / 2), (n / 2 + n * 0.38 * math.cos(a), n / 2 - n * 0.38 * math.sin(a))], fill=(200, 30, 30), width=10)
    img.save(path)
    return path


def advert_image(path, seed, w=512, h=360):
    rng = np.random.default_rng(seed)
    base = tuple(int(x) for x in rng.integers(120, 250, 3))
    img = Image.new("RGB", (w, h), base)
    d = ImageDraw.Draw(img)
    for _ in range(6):
        x0, y0 = rng.integers(0, w), rng.integers(0, h)
        col = tuple(int(x) for x in rng.integers(20, 255, 3))
        d.rectangle([x0, y0, x0 + rng.integers(40, 200), y0 + rng.integers(20, 120)], fill=col)
    f = ImageFont.truetype(FONT_JP, 54)
    words = ["さくらんぼ狩り", "寒河江まつり", "山形の秋", "フルーツライン", "最上川舟下り", "芋煮会"]
    d.text((w / 2, h * 0.45), words[seed % len(words)], font=f, fill=(255, 255, 255), anchor="mm",
           stroke_width=3, stroke_fill=(30, 30, 30))
    img.save(path)
    return path


def _fbm(n, octaves=5, seed=0, scale=4):
    rng = np.random.default_rng(seed)
    out = np.zeros((n, n), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        s = scale * (2 ** o)
        g = rng.random((s, s)).astype(np.float32)
        # tileable upsample via wrap + bicubic
        gi = Image.fromarray((g * 255).astype(np.uint8))
        gi = gi.resize((n, n), Image.BICUBIC)
        out += amp * (np.asarray(gi, np.float32) / 255.0)
        tot += amp
        amp *= 0.5
    return out / tot


def tileable(path, base, var, seed, n=1024, rust=None, rust_amt=0.0, speck=0.0):
    """Tileable grimy colour texture (sRGB base +- variation, optional rust)."""
    f = _fbm(n, 6, seed, 4)
    g = _fbm(n, 4, seed + 7, 16)
    col = np.zeros((n, n, 3), np.float32)
    for k in range(3):
        col[..., k] = base[k] / 255.0 * (1.0 + var * (f - 0.5) * 2 + 0.25 * var * (g - 0.5))
    if rust is not None and rust_amt > 0:
        m = np.clip((f * 0.6 + g * 0.4 - (1.0 - rust_amt)) * 4.0, 0, 1)[..., None]
        col = col * (1 - m) + np.array(rust, np.float32)[None, None] / 255.0 * m
    if speck > 0:
        rng = np.random.default_rng(seed + 3)
        sp = (rng.random((n, n)) < speck).astype(np.float32)
        sp = np.asarray(Image.fromarray((sp * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7)),
                        np.float32) / 255.0
        col = col * (1 - 0.5 * sp[..., None])
    Image.fromarray((np.clip(col, 0, 1) * 255).astype(np.uint8)).save(path)
    return path


def make_all(tex_dir, N=8192):
    os.makedirs(tex_dir, exist_ok=True)
    out = {}
    out["liveries"] = {k: make_livery(os.path.join(tex_dir, f"livery_{k}.png"), N, LIVERIES[k])
                       for k in LIVERY_ORDER}
    out["livery"] = out["liveries"][LIVERY_ORDER[0]]
    out["led_front"] = led_image(os.path.join(tex_dir, "led_front.png"), "ワンマン 普通")
    out["led_side"] = led_image(os.path.join(tex_dir, "led_side.png"), "左沢")
    out["fare"] = screen_image(os.path.join(tex_dir, "fare_screen.png"))
    out["gauge"] = gauge_image(os.path.join(tex_dir, "gauge.png"))
    for k in range(6):
        out[f"advert{k}"] = advert_image(os.path.join(tex_dir, f"advert{k}.png"), k)
    out["t_underbody"] = tileable(os.path.join(tex_dir, "t_underbody.png"), (58, 56, 52), 0.35, 1,
                                  rust=(96, 70, 48), rust_amt=0.35, speck=0.01)
    out["t_bogie"] = tileable(os.path.join(tex_dir, "t_bogie.png"), (44, 42, 40), 0.35, 2,
                              rust=(110, 76, 50), rust_amt=0.45, speck=0.02)
    out["t_floor"] = tileable(os.path.join(tex_dir, "t_floor.png"), (118, 128, 150), 0.08, 3, speck=0.05)
    out["t_moquette"] = tileable(os.path.join(tex_dir, "t_moquette.png"), (48, 70, 150), 0.18, 4, speck=0.15)
    out["t_roofequip"] = tileable(os.path.join(tex_dir, "t_roofequip.png"), (176, 178, 176), 0.18, 5,
                                  rust=(120, 100, 80), rust_amt=0.15)
    out["t_engine"] = tileable(os.path.join(tex_dir, "t_engine.png"), (70, 72, 70), 0.3, 6,
                               rust=(90, 70, 50), rust_amt=0.3)
    return out
