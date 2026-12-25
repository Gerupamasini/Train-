"""葉のカードの絵を描く（RGBA）。乱数の種は固定。"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import spec as S


def _mix(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def _finish(im, path, size):
    """縮小してから、透明な部分の色を葉の平均色で埋める（遠くで縁が黒ずまないように）。"""
    a = np.asarray(im).astype(float)
    al = a[..., 3:] / 255
    pre = Image.fromarray((np.dstack([a[..., :3] * al, a[..., 3]])).astype(np.uint8), "RGBA").resize(size, Image.BOX if im.size[0] % size[0] == 0 else Image.BILINEAR)
    p = np.asarray(pre).astype(float)
    al = p[..., 3:] / 255
    rgb = np.where(al > .02, p[..., :3] / np.maximum(al, .02), 0)
    mean = (p[..., :3].sum((0, 1)) / np.maximum(al.sum(), 1))
    fill = np.asarray(Image.fromarray(np.dstack([p[..., :3], p[..., 3]]).astype(np.uint8), "RGBA").filter(ImageFilter.GaussianBlur(6))).astype(float)
    fa = fill[..., 3:] / 255
    near = np.where(fa > .03, fill[..., :3] / np.maximum(fa, .03), mean)
    near = np.minimum(near, mean * 1.2)                          # 端数の丸めで縁が明るくなるのを防ぐ
    out = np.where(al > .8, rgb, near)
    Image.fromarray(np.dstack([np.clip(out, 0, 255), p[..., 3]]).astype(np.uint8), "RGBA").save(path, optimize=True)


def sugi(path, px=512):
    """スギの枝: 垂れぎみの小枝に、短い針葉をびっしり付ける。左が付け根。"""
    rng = np.random.default_rng(S.SUGI["seed"])
    n = px * 2
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    bark = S.C["bark_sugi"]
    twigs = []
    for i in range(150):
        t = rng.uniform(.04, 1)
        side = -1 if i % 2 else 1
        ln = (.44 * (1 - .66 * t) + .06) * rng.uniform(.55, 1.1)
        twigs.append((t, side, ln, rng.uniform(.5, 1.25)))
    d.line([(0, n * .5), (n * .5, n * .49), (n * .97, n * .52)], fill=bark + (255,), width=9)
    for t, side, ln, ang in sorted(twigs, key=lambda q: rng.random()):
        x, y = t * n * .95, n * (.5 + .02 * t)
        k = 34
        px0, py0 = x, y
        for j in range(k):
            u = j / k
            a = side * (ang * (1 - .45 * u))
            px1, py1 = px0 + math.cos(a) * ln * n / k, py0 + math.sin(a) * ln * n / k
            for _ in range(5):
                b = a + rng.choice([-1, 1]) * rng.uniform(.25, .95)
                r = n * .022 * rng.uniform(.6, 1.2) * (1.1 - .5 * u)
                shade = rng.uniform(.62, 1.12)
                col = _mix(S.C["sugi"], S.C["sugi_tip"], np.clip(.75 * u + rng.normal(0, .18), 0, 1))
                d.line([(px0, py0), (px0 + math.cos(b) * r, py0 + math.sin(b) * r)], fill=tuple(int(min(255, c * shade)) for c in col) + (255,), width=5)
            px0, py0 = px1, py1
    _finish(im, path, (px, px))


def broad(path, px=512):
    """広葉樹の枝先: 小枝と、向きのそろわない葉。中心から外へ。"""
    rng = np.random.default_rng(S.BROAD["seed"])
    n = px * 2
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    bark = S.C["bark_broad"]
    for i in range(11):
        a = 2 * math.pi * i / 11 + rng.normal(0, .15)
        d.line([(n / 2, n / 2), (n / 2 + math.cos(a) * n * .40, n / 2 + math.sin(a) * n * .40)], fill=bark + (255,), width=6)
    leaves = []
    for _ in range(560):
        r = .47 * math.sqrt(rng.uniform(0, 1)) * (1 - .13 * math.cos(5 * rng.uniform(0, 6.28)))
        a = rng.uniform(0, 2 * math.pi)
        leaves.append((rng.random(), r, a))
    for z, r, a in sorted(leaves):
        cx, cy = n * (.5 + r * math.cos(a)), n * (.5 + r * math.sin(a))
        ln, wd = n * rng.uniform(.040, .062), n * rng.uniform(.013, .021)
        th = a + rng.normal(0, .8)
        shade = (.50 + .58 * z) * rng.uniform(.9, 1.1)
        col = _mix(S.C["broad"], S.C["broad_tip"], np.clip(z * .7 + rng.normal(0, .2), 0, 1))
        c, s = math.cos(th), math.sin(th)
        for half, k in ((1, 1.0), (-1, .84)):
            pts = [(u, half * wd * math.sin(math.pi * min(1, (u / ln + .02) ** .8))) for u in np.linspace(0, ln, 9)] + [(ln, 0), (0, 0)]
            d.polygon([(cx + u * c - v * s, cy + u * s + v * c) for u, v in pts], fill=tuple(int(min(255, q * shade * k)) for q in col) + (255,))
    _finish(im, path, (px, px))


def grass(path, px=512):
    """草むら: 根元から伸びる細い葉。下が地面。"""
    rng = np.random.default_rng(S.GRASS["seed"])
    n = px * 2
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i in range(230):
        x = n * rng.uniform(.06, .94)
        edge = 1 - .55 * abs(x / n - .5) * 2
        h, lean = n * rng.uniform(.35, .97) * edge, rng.normal(0, .22)
        w = n * rng.uniform(.004, .0085)
        t = rng.random()
        col = _mix(S.C["grass"], S.C["grass_dry"], t ** 2.2)
        shade = .55 + .5 * i / 230
        pl, pr = [], []
        for u in np.linspace(0, 1, 10):
            cx, cy = x + lean * h * u ** 1.9, n - h * u
            ww = w * (1 - u ** 2)
            pl.append((cx - ww, cy))
            pr.append((cx + ww, cy))
        d.polygon(pl + pr[::-1], fill=tuple(int(min(255, c * shade)) for c in col) + (255,))
    _finish(im, path, (px, px))


def make(out):
    os.makedirs(out, exist_ok=True)
    r = {}
    for k, f in (("sugi", sugi), ("broadleaf", broad), ("grass", grass)):
        r[k] = os.path.join(out, f"{k}_card.png")
        if not os.path.exists(r[k]):
            f(r[k])
    return r
