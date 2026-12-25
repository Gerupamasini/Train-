"""点字ブロック（1 枚 30 cm、点 5 × 5）のテクスチャ。"""
import os

import numpy as np
from PIL import Image


def make(out_dir, px=256):
    names = [os.path.join(out_dir, f"tactile_{k}.png") for k in ("basecolor", "normal", "orm")]
    if all(os.path.exists(n) for n in names):
        return names
    rng = np.random.default_rng(3)
    m = 0.30 / px
    y, x = (np.mgrid[0:px, 0:px] + .5) * m
    H = np.zeros((px, px))
    for i in range(5):
        for j in range(5):
            d = np.hypot(x - .03 - .06 * i, y - .03 - .06 * j)
            H = np.maximum(H, np.clip((.0115 - d) / .0035, 0, 1) * .005)
    joint = np.minimum.reduce([x, y, .30 - x, .30 - y]) < .0022
    H[joint] = -.002
    dx, dy = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) / (2 * m), (np.roll(H, -1, 0) - np.roll(H, 1, 0)) / (2 * m)
    n = np.dstack([-dx, dy, np.ones_like(dx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    v = 1 + .05 * rng.normal(size=(px, px, 1))
    c = np.array([214, 168, 38.]) * v
    c[H > .004] *= 1.06
    c[joint] = (96, 88, 70)
    orm = np.dstack([np.where(joint, .5, 1), np.full((px, px), .72), np.zeros((px, px))])
    os.makedirs(out_dir, exist_ok=True)
    for p, a in zip(names, (np.clip(c, 0, 255), (n * .5 + .5) * 255, orm * 255)):
        Image.fromarray(a.astype(np.uint8)).save(p, optimize=True)
    return names
