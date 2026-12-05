"""E7 / W7 livery atlas and the other generated textures (PIL + numpy).

The body atlas is drawn in the skin's own (x, s) coordinates (see
body.uv_of): u along the car (geom.xi, stretched over the last metre of
the nose), v = signed arc length around the section from the roof centre
line.  Behind the hood every paint line is defined relative to the
feature lines of the surface (geom.feature_s), so the bands follow the
shape exactly -- the copper roof band rides the shoulder and becomes the
diagonal band beside the blue beak, the waist band dips across the front
doors and runs straight along the nose flank.  The feature lines all meet
at the tip, so ahead of spec.X_NOSE_FV the hood is drawn in the front view
(y, z) instead: the roof band runs down both sides of the blue hood to the
bottom of the nose and turns into the waist band, and the blue cap ends in
a level lower edge (photos, see spec.NOSE_BAND / CAP_Z).  Edges are
anti-aliased by their distance in texels.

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
END_U0 = 26.5

IVORY = (236, 236, 229)          # アイボリーホワイト
BLUE = (14, 76, 182)             # 空色 (sky blue, deep and saturated)
COPPER = (164, 112, 78)          # 銅色
CANOPY = (14, 16, 20)            # black canopy paint around the windscreen
UNDER = (128, 130, 130)          # underside / underframe
SKIRT = (188, 190, 190)          # side skirts between the bogies (light grey, photo W1)
SEAM = (40, 48, 70)              # panel gaps on the blue cap (shadowed blue)

LIVERIES = {
    "e7": {"title": "E7系 (JR東日本)", "logo": "E7", "number": "E723-1", "owner": "JR EAST"},
    "w7": {"title": "W7系 (JR西日本)", "logo": "W7", "number": "W723-1", "owner": "JR WEST"},
}
LIVERY_ORDER = ["e7", "w7"]


# ---------------------------------------------------------------------------
# feature lines sampled along x
# ---------------------------------------------------------------------------

def _dense(tab, i, lo, hi, n=2048):
    """Monotone cubic through column i of tab (rows (z, ...)) on a dense
    grid, for vectorised lookups with np.interp."""
    zs = np.linspace(lo, hi, n)
    f = G.Pchip([r[0] for r in tab], [r[i] for r in tab])
    return zs, np.array([f(z) for z in zs])


class Lines:
    """Feature arc lengths as functions of x (sampled every 5 mm), the skin
    sections of the nose (for the front-view paint) and the band edges."""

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
        # nose sections (s, y, z) ahead of the front-view limit, 0.5 mm apart
        # over the last 0.3 m where the skin turns to face forward
        self.nx = np.concatenate([np.arange(S.X_NOSE_FV - 2 * dx, S.X_TIP - 0.3, dx),
                                  np.arange(S.X_TIP - 0.3, S.X_TIP, 0.0005), [S.X_TIP]])
        sec = [G._sec(x) for x in self.nx]
        self.sec_s = np.array([s for _, s, _ in sec])
        self.sec_y = np.array([a[:, 0] for a, _, _ in sec])
        self.sec_z = np.array([a[:, 1] for a, _, _ in sec])
        # front-view band edges |y|(z)
        self.fz, self.f_in = _dense(S.NOSE_BAND, 1, 0.0, 3.0)
        _, self.f_out = _dense(S.NOSE_BAND, 2, 0.0, 3.0)
        # roof band: ROOF_BAND offsets from the shoulder line up to
        # ROOF_BAND_X0, then a cubic run to the front-view edges at X_NOSE_FV
        # (value and slope), so the band edge has no kink where the rules meet
        sh = self.f["sh"]
        for k, (off, tab) in enumerate(((S.ROOF_BAND[0], self.f_in), (S.ROOF_BAND[1], self.f_out))):
            xa, h = S.X_NOSE_FV, 0.10
            sa = [self._s_fv(xa + d, tab) - G.feature_s(xa + d, "sh") for d in (0.0, h)]
            m1 = (sa[1] - sa[0]) / h
            x0 = S.ROOF_BAND_X0
            t = np.clip((self.x - x0) / (xa - x0), 0.0, 1.0)
            L = xa - x0
            o = (2 * t ** 3 - 3 * t ** 2 + 1) * off + (-2 * t ** 3 + 3 * t ** 2) * sa[0] + (t ** 3 - t ** 2) * L * m1
            self.f["rb%d" % k] = sh + o
        # waist band edges
        wa = self.f["waist"]
        for k in (1, 2):
            self.f["wb%d" % k] = wa + np.interp(self.x, [r[0] for r in S.WAIST_BAND], [r[k] for r in S.WAIST_BAND])

    def _s_fv(self, x, tab):
        """Arc length where the section at x crosses the front-view edge
        |y| = tab(z), first crossing from the roof centre line."""
        a, ss, _ = G._sec(x)
        g = np.interp(a[:, 1], self.fz, tab) - a[:, 0]
        i = int(np.argmax(g < 0))
        t = g[i - 1] / (g[i - 1] - g[i])
        return float(ss[i - 1] + t * (ss[i] - ss[i - 1]))

    def at(self, name, xs):
        return np.interp(xs, self.x, self.f[name])

    def yz(self, xs, A):
        """Skin (y, z) at columns xs (all >= X_NOSE_FV) and rows |s| = A:
        two (len(A), len(xs)) arrays (linear between the 5 mm sections)."""
        Y = np.empty((len(A), len(xs)))
        Z = np.empty_like(Y)
        n = len(self.nx)
        for j, x in enumerate(xs):
            i = int(min(max(np.searchsorted(self.nx, x) - 1, 0), n - 2))
            t = min(max((x - self.nx[i]) / (self.nx[i + 1] - self.nx[i]), 0.0), 1.0)
            y0 = np.interp(A, self.sec_s[i], self.sec_y[i])
            y1 = np.interp(A, self.sec_s[i + 1], self.sec_y[i + 1])
            z0 = np.interp(A, self.sec_s[i], self.sec_z[i])
            z1 = np.interp(A, self.sec_s[i + 1], self.sec_z[i + 1])
            Y[:, j] = y0 + (y1 - y0) * t
            Z[:, j] = z0 + (z1 - z0) * t
        return Y, Z


def _cov(d, px):
    """Coverage of a half-plane at signed distance d (metres, + inside)."""
    return np.clip(0.5 + d / px, 0.0, 1.0)


def _dist(f):
    """Signed distance in texels to the edge f = 0 of an implicit function
    sampled on the texel grid (f over its gradient)."""
    gy, gx = np.gradient(f)
    return f / np.maximum(np.hypot(gx, gy), 1e-12)


def _aa(f):
    """Coverage of f > 0 on a texel grid (works for any implicit edge)."""
    return np.clip(0.5 + _dist(f), 0.0, 1.0)


def _smin(a, b, k):
    """Smooth minimum of two signed distances (rounds the corner where two
    edges meet over about k)."""
    h = np.clip(k - np.abs(a - b), 0.0, None) / k
    return np.minimum(a, b) - h * h * k * 0.25


def _line(f, half):
    """Coverage of a line f = 0 of half width `half` texels."""
    gy, gx = np.gradient(f)
    g = np.maximum(np.hypot(gx, gy), 1e-12)
    return np.clip(half + 0.5 - np.abs(f) / g, 0.0, 1.0)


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
    ds = abs(float(ss[1] - ss[0])) if H > 1 else 1e-3      # s per texel row

    def dist(f, sign):
        """Signed distance in texels to a line s = f(x), positive where
        sign * (f(x) - |s|) > 0 (the columns need not be evenly spaced in x)."""
        g = np.gradient(f) if W > 2 else np.zeros_like(f)
        return sign * (f[None, :] - A) / np.sqrt(g ** 2 + ds ** 2)[None, :]

    def edge(f, sign):
        return np.clip(0.5 + dist(f, sign), 0.0, 1.0)

    wa = L.at("waist", xs)
    rb0, rb1 = L.at("rb0", xs), L.at("rb1", xs)
    wb1, wb2 = L.at("wb1", xs), L.at("wb2", xs)
    col = np.empty((H, W, 3), np.float32)
    col[:] = np.asarray(IVORY, np.float32) / 255.0
    fv = xs >= S.X_NOSE_FV                         # front-view columns
    side = ~fv[None, :]
    # roof, upper body and the bands, drawn along the skin (x, s)
    col = _lerp(col, edge(rb0, 1) * side, BLUE)
    col = _lerp(col, edge(rb0, -1) * edge(rb1, 1) * side, COPPER)
    waist = edge(wb1, -1) * edge(wb2, 1)
    col = _lerp(col, waist * side, COPPER)
    # blue line under the waist band, ending in a point behind the cab
    xe = S.BLUE_LINE_X1
    taper = np.clip((xe - xs) / 0.90, 0.0, 1.0)
    b0, b1 = S.BLUE_LINE
    line = edge(wa + b0, -1) * edge(wa + b0 + (b1 - b0) * taper, 1) * (X < xe)
    col = _lerp(col, line, BLUE)
    # the hood ahead of X_NOSE_FV, drawn in the front view (y, z)
    if fv.any():
        j = np.nonzero(fv)[0]
        Y, Z = L.yz(xs[j], np.abs(ss))
        ay = np.abs(Y)
        f_in = np.interp(Z, L.fz, L.f_in) - ay           # > 0 inside the band (hood)
        f_out = np.interp(Z, L.fz, L.f_out) - ay         # > 0 inside the band's outer edge
        z0, z1 = S.CAP_Z
        f_bot = Z - (z0 + (z1 - z0) * np.clip(ay / 0.9, 0.0, 1.5) ** 2)   # > 0 above the cap edge
        a_in, a_out = _aa(f_in), _aa(f_out)
        # one lower edge for the cap, the hood band and the waist band: the
        # waist band's lower edge runs into the cap edge (they meet at a
        # shallow angle near |y| = 1), so the bands join without a step
        sub = (slice(None), j)
        low = np.clip(0.5 + _smin(dist(wb2, 1)[sub], _dist(f_bot), 0.03 / px), 0.0, 1.0)
        w_b = a_in * low
        w_c = ((1.0 - a_in) * a_out + edge(wb1, -1)[sub] * (1.0 - a_out)) * low
        w = np.clip(w_b + w_c, 1e-6, 1.0)
        k = np.minimum(1.0, w_b + w_c) / w
        w_b, w_c = (w_b * k)[..., None], (w_c * k)[..., None]
        c = (col[:, j] * (1.0 - w_b - w_c) + w_b * np.asarray(BLUE, np.float32) / 255.0
             + w_c * np.asarray(COPPER, np.float32) / 255.0)
        # coupler cover parting line (half ellipse) and the cap's lower edge
        yc, zc, zt = S.COUPLER_SEAM
        g = np.sqrt((Y / yc) ** 2 + ((Z - zc) / (zt - zc)) ** 2) - 1.0
        hw = 0.0025 / px
        seam = _line(g, hw) * (Z > zc) * a_in
        fade = np.clip((1.0 - ay) / 0.15, 0.0, 1.0)      # fades out where the bands join
        seam = np.maximum(seam, _line(f_bot, hw) * fade * fade * (3 - 2 * fade) * (Z > z0 - 0.1))
        col[:, j] = _lerp(c, seam * 0.8, SEAM)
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
    u0, u1 = (G.xi(x0) - U_X0) / U_LEN, (G.xi(x1) - U_X0) / U_LEN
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
        xs = G.x_of_xi(U_X0 + us * U_LEN)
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
