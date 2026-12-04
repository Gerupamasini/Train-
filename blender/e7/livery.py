"""E7 / W7 livery atlas and the other generated textures (PIL + numpy).

The body atlas is drawn in the skin's own (x, s) coordinates (see
body.uv_of): u along the car, v = signed arc length around the section
from the roof centre line.  Every paint line is defined relative to the
feature lines of the surface (geom.feature_s), so the bands follow the
shape exactly -- the copper roof band rides the shoulder and becomes the
diagonal band beside the blue beak, the waist band dips across the front
doors and runs along the nose flank, both converge at the coupler-cover
parting line.  Edges are anti-aliased by their true distance (the slope of
a line in (x, s) is taken into account).

Colours are sampled from sunlit photographs (E723-1 at Omiya, F12 at
Shin-Takaoka) and corrected for the clear coat sheen.
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from e7 import geom as G
from e7 import spec as S
from lib.textures import FONT_B, FONT_BI, FONT_JP, gauge_image, led_image, tileable

# atlas layout (must match body.uv_of / uv_end)
U_X0, U_LEN = S.X_END - 0.05, 30.0
S_MAX = 5.8
END_U0 = 26.2

IVORY = (236, 236, 229)          # アイボリーホワイト
BLUE = (14, 76, 182)             # 空色 (sky blue, deep and saturated)
COPPER = (164, 112, 78)          # 銅色
CANOPY = (14, 16, 20)            # black canopy paint around the windscreen
UNDER = (128, 130, 130)          # underside / underframe
SKIRT = (188, 190, 190)          # side skirts between the bogies (light grey, photo W1)
SEAM = (60, 60, 60)
X_PART = 13.02                   # coupler cover parting line (bands end here)
X_CONV = 11.40                   # waist band starts rising to meet the roof band

LIVERIES = {
    "e7": {"title": "E7系 (JR東日本)", "logo": "E7", "number": "E723-1", "owner": "JR EAST"},
    "w7": {"title": "W7系 (JR西日本)", "logo": "W7", "number": "W723-1", "owner": "JR WEST"},
}
LIVERY_ORDER = ["e7", "w7"]


# ---------------------------------------------------------------------------
# feature lines sampled along x
# ---------------------------------------------------------------------------

class Lines:
    """Feature arc lengths as functions of x (sampled every 5 mm)."""

    def __init__(self, dx=0.005):
        self.x = np.arange(S.X_END, S.X_TIP + 1e-9, dx)
        f = {k: [] for k in ("sh", "waist", "crease", "bottom")}
        can = []
        for x in self.x:
            for k in f:
                f[k].append(G.feature_s(x, k))
            can.append(G.canopy_s(x))
        self.f = {k: np.array(v) for k, v in f.items()}
        self.f["canopy"] = np.array(can)

    def at(self, name, xs):
        return np.interp(xs, self.x, self.f[name])

    def slope(self, name, xs):
        g = np.gradient(self.f[name], self.x)
        return np.interp(xs, self.x, g)


def _cov(d, px):
    """Coverage of a half-plane at signed distance d (metres, + inside)."""
    return np.clip(0.5 + d / px, 0.0, 1.0)


def _lerp(col, m, c):
    m = m[..., None]
    return col * (1.0 - m) + np.asarray(c, np.float32)[None, None, :] / 255.0 * m


# ---------------------------------------------------------------------------
# atlas
# ---------------------------------------------------------------------------

def _body_chunk(L, xs, ss, px):
    """Colour (H, W, 3) for columns xs (W,) and rows ss (H,) (signed arc)."""
    X = xs[None, :]
    A = np.abs(ss)[:, None]
    H, W = len(ss), len(xs)
    dx = max(float(xs[1] - xs[0]), 1e-6) if W > 1 else 1e-3

    def edge(f, sign):
        """Coverage of sign * (f(x) - |s|) > 0 for a line s = f(x), using its
        true distance (slope in (x, s))."""
        k = np.sqrt(1.0 + np.gradient(f, dx) ** 2)[None, :] if W > 2 else 1.0
        return _cov(sign * (f[None, :] - A) / k, px)

    sh, wa = L.at("sh", xs), L.at("waist", xs)
    hw = S.COPPER_W / 2
    rb0, rb1 = sh + S.ROOF_BAND[0], sh + S.ROOF_BAND[1]
    # the waist band rises over the last metre of the nose and meets the
    # roof band at the parting line (photo E723-1)
    gap = np.maximum(0.0, (wa - hw) - rb1)
    t = np.clip((xs - X_CONV) / (X_PART - 0.04 - X_CONV), 0.0, 1.0)
    wc = wa - gap * t * t * (3 - 2 * t)
    col = np.empty((H, W, 3), np.float32)
    col[:] = np.asarray(IVORY, np.float32) / 255.0
    tip = _cov(X - X_PART, px)                    # 1 ahead of the parting line
    body = 1.0 - tip
    col = _lerp(col, edge(rb0, 1) * body, BLUE)
    col = _lerp(col, edge(rb0, -1) * edge(rb1, 1) * body, COPPER)
    col = _lerp(col, edge(wc - hw, -1) * edge(wc + hw, 1) * body, COPPER)
    # blue line under the waist band, ending in a point behind the cab
    xe = S.BLUE_LINE_X1
    taper = np.clip((xe - xs) / 0.90, 0.0, 1.0)
    b0, b1 = S.BLUE_LINE
    line = edge(wa + b0, -1) * edge(wa + b0 + (b1 - b0) * taper, 1) * (X < xe)
    col = _lerp(col, line, BLUE)
    # nose tip ahead of the parting line: blue down to the band's lower edge
    col = _lerp(col, edge(wc + hw, 1) * tip, BLUE)
    # parting line (coupler cover) seam
    seam = np.clip(1.0 - np.abs(X - X_PART) / 0.003, 0, 1) * edge(L.at("crease", xs), 1)
    col = _lerp(col, seam, SEAM)
    # black canopy around the windscreen and cab side windows
    can = L.at("canopy", xs)
    col = _lerp(col, edge(can, 1) * (can > 0.01)[None, :], CANOPY)
    # underside below the crease / lip (the chin under the tip, where the
    # crease and bottom lines converge, stays body colour)
    t = np.clip((xs - 12.55) / 0.40, 0.0, 1.0)
    chin = (1.0 - t * t * (3 - 2 * t))[None, :]
    col = _lerp(col, edge(L.at("crease", xs) + 0.012, -1) * chin, UNDER)
    return col


def _end_chunk(us, vs):
    """Rear end wall (u > END_U0): bands continue horizontally."""
    z = (vs[:, None] - 0.5) * 2 * S_MAX + 2.30
    x = S.X_END + 0.2
    a, ss, idx = G._sec(x)
    zf = lambda s: float(np.interp(s, ss, a[:, 1]))  # noqa: E731
    sh = ss[idx["sh"]]
    z_roof = zf(sh + S.ROOF_BAND[0])
    z_rb = zf(sh + S.ROOF_BAND[1])
    col = np.broadcast_to(np.asarray(IVORY, np.float32) / 255.0, (len(vs), len(us), 3)).copy()
    px = 0.004
    col = _lerp(col, np.broadcast_to(_cov(z - z_rb, px), col.shape[:2]), COPPER)
    col = _lerp(col, np.broadcast_to(_cov(z - z_roof, px), col.shape[:2]), BLUE)
    wb = _cov(S.COPPER_W / 2 - np.abs(z - S.WAIST_Z), px)
    col = _lerp(col, np.broadcast_to(wb, col.shape[:2]), COPPER)
    col = _lerp(col, np.broadcast_to(_cov(S.CREASE_Z - z, px), col.shape[:2]), UNDER)
    return col


def _arr_to_img(col):
    return Image.fromarray((np.clip(col, 0, 1) * 255 + 0.5).astype(np.uint8))


# ---------------------------------------------------------------------------
# decals (logo, car number, labels), drawn upright then placed on the side
# ---------------------------------------------------------------------------

def _decal(w_m, h_m, ppm, draw):
    """RGBA image of a decal w_m x h_m metres at ppm pixels per metre."""
    W, H = max(4, int(round(w_m * ppm))), max(4, int(round(h_m * ppm)))
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw(ImageDraw.Draw(im), W, H)
    return im


def _logo(text):
    def draw(d, W, H):
        f = ImageFont.truetype(FONT_BI, int(H * 0.80))
        # letter 1 sky blue, numeral copper, with a copper swoosh below
        l0, l1 = text[0], text[1:]
        w0 = d.textlength(l0, font=f)
        w1 = d.textlength(l1, font=f)
        x0 = (W - w0 - w1) / 2
        d.text((x0, H * 0.46), l0, font=f, fill=(*BLUE, 255), anchor="lm")
        d.text((x0 + w0, H * 0.46), l1, font=f, fill=(*COPPER, 255), anchor="lm")
        for k in range(18):
            t = k / 17
            d.ellipse([W * (0.08 + 0.78 * t) - 3, H * (0.92 - 0.05 * math.sin(math.pi * t)) - 3,
                       W * (0.08 + 0.78 * t) + 3, H * (0.92 - 0.05 * math.sin(math.pi * t)) + 3],
                      fill=(*COPPER, 255))
    return draw


def _text(s, color, font=FONT_B, scale=0.82):
    def draw(d, W, H):
        f = ImageFont.truetype(font, int(H * scale))
        d.text((W / 2, H / 2), s, font=f, fill=(*color, 255), anchor="mm")
    return draw


def _cock_label(d, W, H):
    d.rectangle([0, 0, W - 1, H - 1], fill=(250, 250, 245, 255), outline=(200, 20, 20, 255), width=max(2, H // 14))
    f = ImageFont.truetype(FONT_JP, int(H * 0.36))
    d.text((W / 2, H * 0.34), "非常用", font=f, fill=(200, 20, 20, 255), anchor="mm")
    d.text((W / 2, H * 0.72), "ドアコック", font=f, fill=(30, 30, 30, 255), anchor="mm")


def _car_plate(d, W, H):
    d.rounded_rectangle([0, 0, W - 1, H - 1], radius=H // 8, fill=(250, 250, 248, 255), outline=(90, 90, 90, 255),
                        width=max(2, H // 40))
    f = ImageFont.truetype(FONT_B, int(H * 0.62))
    d.text((W / 2, H * 0.44), "1", font=f, fill=(*BLUE, 255), anchor="mm")
    f2 = ImageFont.truetype(FONT_JP, int(H * 0.16))
    d.text((W / 2, H * 0.86), "号車", font=f2, fill=(40, 40, 40, 255), anchor="mm")


def decals(lv):
    """(name, x0, x1, z0, z1, draw) on the car side (both sides)."""
    x0, x1, z0, z1 = S.LOGO
    return [
        ("logo", x0, x1, z0, z1, _logo(lv["logo"])),
        ("number", -11.55, -10.75, 1.34, 1.44, _text(lv["number"], (25, 25, 25))),
        ("owner", -11.55, -10.95, 1.46, 1.52, _text(lv["owner"], (25, 25, 25), scale=0.9)),
        ("plate_r", -9.20, -8.95, 2.80, 3.05, _car_plate),
        ("plate_f", 3.82, 4.07, 2.80, 3.05, _car_plate),
        ("cock_r", -9.30, -9.06, 1.40, 1.52, _cock_label),
        ("cock_f", 4.97, 5.21, 1.40, 1.52, _cock_label),
    ]


def _place(img, dec, x0, x1, z0, z1, side, N, Hpx):
    """Paste an upright decal (viewer's view of that side) onto the atlas."""
    u0, u1 = (x0 - U_X0) / U_LEN, (x1 - U_X0) / U_LEN
    xm = (x0 + x1) / 2
    s_top, s_bot = abs(G.s_of_z(xm, z1)), abs(G.s_of_z(xm, z0))
    if side > 0:          # +Y: s grows downwards, x grows to the viewer's left
        v_top, v_bot = 0.5 + s_top / (2 * S_MAX), 0.5 + s_bot / (2 * S_MAX)
        im = dec.rotate(180)
    else:
        v_top, v_bot = 0.5 - s_top / (2 * S_MAX), 0.5 - s_bot / (2 * S_MAX)
        im = dec
    c0, c1 = int(round(u0 * N)), int(round(u1 * N))
    rows = sorted((int(round((1 - v_top) * Hpx)), int(round((1 - v_bot) * Hpx))))
    im = im.resize((max(1, c1 - c0), max(1, rows[1] - rows[0])), Image.LANCZOS)
    img.alpha_composite(im, (c0, rows[0]))


def make_livery(path, N=16384, lv=None, chunk=1024):
    """Atlas N x N/4 for one livery."""
    Hpx = N // 4
    L = _LINES()
    px = max(U_LEN / N, 2 * S_MAX / Hpx) * 0.9
    vs = (np.arange(Hpx)[::-1] + 0.5) / Hpx             # image row 0 = v 1
    ss = (vs - 0.5) * 2 * S_MAX
    out = np.empty((Hpx, N, 3), np.uint8)
    for c0 in range(0, N, chunk):
        us = (np.arange(c0, min(N, c0 + chunk)) + 0.5) / N
        xs = U_X0 + us * U_LEN
        col = _body_chunk(L, np.clip(xs, S.X_END, S.X_TIP), ss, px)
        endm = us > (END_U0 - 0.2) / U_LEN
        if endm.any():
            ce = _end_chunk(us[endm], vs)
            col[:, endm] = ce
        out[:, c0:c0 + len(us)] = (np.clip(col, 0, 1) * 255 + 0.5).astype(np.uint8)
    img = Image.fromarray(out).convert("RGBA")
    del out
    ppm = N / U_LEN
    for name, x0, x1, z0, z1, draw in decals(lv):
        dec = _decal(x1 - x0, z1 - z0, ppm * 1.0, draw)
        for side in (1, -1):
            _place(img, dec, x0, x1, z0, z1, side, N, Hpx)
    img.convert("RGB").save(path, optimize=False, compress_level=6)
    return path


_L_CACHE = {}


def _LINES():
    if "L" not in _L_CACHE:
        _L_CACHE["L"] = Lines()
    return _L_CACHE["L"]


# ---------------------------------------------------------------------------
# other textures
# ---------------------------------------------------------------------------

def monitor_image(path, w=1024, h=640):
    """Driver's display (speed, ATC, brake notch) on a dark screen."""
    img = Image.new("RGB", (w, h), (8, 12, 20))
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONT_B, 120)
    f2 = ImageFont.truetype(FONT_JP, 34)
    d.rectangle([0, 0, w, 60], fill=(20, 60, 120))
    d.text((20, 10), "運転情報  かがやき 501", font=f2, fill=(255, 255, 255))
    cx, cy, r = 300, 360, 230
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(200, 200, 200), width=6)
    for k in range(27):
        a = math.radians(225 - k * 10)
        r0 = r - (30 if k % 3 == 0 else 16)
        d.line([(cx + r0 * math.cos(a), cy - r0 * math.sin(a)), (cx + r * math.cos(a), cy - r * math.sin(a))],
               fill=(230, 230, 230), width=4)
    a = math.radians(225 - 260 / 10 * 10 * 0.96)
    d.line([(cx, cy), (cx + (r - 40) * math.cos(a), cy - (r - 40) * math.sin(a))], fill=(255, 140, 20), width=10)
    d.text((cx, cy + 90), "260", font=f, fill=(120, 230, 120), anchor="mm")
    for i, lab in enumerate(["ATC 260", "B -", "P 4", "VCB 入"]):
        d.rectangle([620, 100 + i * 120, 980, 190 + i * 120], outline=(80, 160, 230), width=3)
        d.text((800, 145 + i * 120), lab, font=f2, fill=(255, 255, 255), anchor="mm")
    img.save(path)
    return path


def make_all(tex_dir, N=16384):
    os.makedirs(tex_dir, exist_ok=True)
    out = {"liveries": {}}
    for k in LIVERY_ORDER:
        out["liveries"][k] = make_livery(os.path.join(tex_dir, f"livery_{k}.png"), N, LIVERIES[k])
    out["livery"] = out["liveries"][LIVERY_ORDER[0]]
    out["led_side"] = led_image(os.path.join(tex_dir, "led_side.png"), "かがやき 金沢", w=1024, h=256,
                                color=(255, 150, 40), cols=96, rows=24)
    out["led_side_en"] = led_image(os.path.join(tex_dir, "led_side_en.png"), "1 指定席", w=1024, h=256,
                                   color=(80, 200, 255), cols=96, rows=24)
    out["gauge"] = gauge_image(os.path.join(tex_dir, "gauge.png"))
    out["monitor"] = monitor_image(os.path.join(tex_dir, "monitor.png"))
    out["t_underbody"] = tileable(os.path.join(tex_dir, "t_underbody.png"), (70, 70, 68), 0.30, 11,
                                  rust=(96, 76, 56), rust_amt=0.25, speck=0.01)
    out["t_bogie"] = tileable(os.path.join(tex_dir, "t_bogie.png"), (92, 56, 42), 0.30, 12,
                              rust=(110, 76, 50), rust_amt=0.35, speck=0.02)
    out["t_grey"] = tileable(os.path.join(tex_dir, "t_grey.png"), (150, 152, 152), 0.16, 13,
                             rust=(110, 96, 80), rust_amt=0.12)
    out["t_carpet"] = tileable(os.path.join(tex_dir, "t_carpet.png"), (96, 92, 88), 0.12, 14, speck=0.10)
    out["t_moquette"] = tileable(os.path.join(tex_dir, "t_moquette.png"), (52, 96, 160), 0.16, 15, speck=0.15)
    out["t_wood"] = tileable(os.path.join(tex_dir, "t_wood.png"), (182, 150, 112), 0.10, 16)
    return out
