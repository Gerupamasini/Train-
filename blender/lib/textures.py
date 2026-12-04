"""Procedural textures shared by the models (PIL + numpy): tileable grimy
colour maps, LED matrix destination displays and gauge faces."""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_JP = "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf"
FONT_B = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
FONT_BI = "/usr/share/fonts/truetype/liberation/LiberationSans-BoldItalic.ttf"

def led_image(path, text, w=1024, h=256, color=(255, 150, 30), sub=None, font=FONT_JP, cols=96, rows=24):
    """Orange LED matrix style destination display."""
    big = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(big)
    f = ImageFont.truetype(font, int(h * 0.62))
    d.text((w / 2, h / 2), text, font=f, fill=255, anchor="mm")
    # quantise into a dot matrix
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
