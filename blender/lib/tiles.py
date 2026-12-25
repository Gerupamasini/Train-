"""並べて使える（継ぎ目のない）テクスチャ。

stones(): 砕石（道床バラスト）を、石を 1 個ずつ置いて作る。
concrete(): 気泡と雨だれのしみがあるコンクリート。

石は、向きがばらばらの平面で切り取った凸多面体。上から見た高さを画素ごとに計算して重ね、
いちばん高い石を残す。端は反対側へ回り込ませるので、継ぎ目なく並べられる。
出力: ベースカラー、法線（OpenGL 形式）、ORM（遮蔽・粗さ・金属）。乱数の種は固定。
"""
import os

import numpy as np
from PIL import Image


def _stone(rng, size, px):
    """凸多面体の上面の高さ (m)。範囲外は -inf。"""
    r = size / 2
    n = int(np.ceil(r * 1.25 / px))
    yy, xx = np.mgrid[-n:n + 1, -n:n + 1] * px
    top = np.full(xx.shape, np.inf)
    low = np.full(xx.shape, -np.inf)
    a, b = rng.uniform(0.72, 1.0), rng.uniform(0.72, 1.0)
    for _ in range(15):
        d = rng.normal(size=3)
        d /= np.linalg.norm(d)
        off = r * rng.uniform(0.62, 0.98) * (a if abs(d[0]) > abs(d[1]) else b)
        if abs(d[2]) < 1e-3:
            continue
        z = (off - d[0] * xx - d[1] * yy) / d[2]
        if d[2] > 0:
            top = np.minimum(top, z)
        else:
            low = np.maximum(low, z)
    h = np.where((top > low) & np.isfinite(top), top, -np.inf)
    h[(np.hypot(xx, yy) > r * 1.22) | (h > r * 1.3)] = -np.inf
    return h, n


def _blur(a, k):
    for ax in (0, 1):
        s = np.zeros_like(a)
        for i in range(-k, k + 1):
            s += np.roll(a, i, ax)
        a = s / (2 * k + 1)
    return a


def stones(out_dir, tile=1.2, px=1024, size=(0.020, 0.062), seed=1067):
    names = [os.path.join(out_dir, f"stones_{k}.png") for k in ("basecolor", "normal", "orm")]
    rng = np.random.default_rng(seed)
    N = px
    px = tile / N
    H = np.full((N, N), -0.08)
    col = np.zeros((N, N, 3)) + np.array([70, 64, 58.0])
    lo, hi = size
    layers = [(2600, -0.045), (2600, -0.022), (1700, 0.0)]
    for count, base in layers:
        for _ in range(count):
            d = lo + (hi - lo) * rng.beta(1.6, 1.8)
            h, n = _stone(rng, d, px)
            cx, cy = rng.integers(0, N, 2)
            z = base + rng.uniform(-0.008, 0.008) - d * 0.22
            iy = (cy + np.arange(-n, n + 1)) % N
            ix = (cx + np.arange(-n, n + 1)) % N
            g = np.ix_(iy, ix)
            hh = h + z
            m = hh > H[g]
            # 安山岩ふうの灰色に、茶色みと明るい石を少し混ぜる
            v = rng.normal(118, 20)
            t = rng.random()
            c = np.array([v * 1.02, v, v * 0.955])
            if t < 0.22:
                c = np.array([v * 1.08, v * 0.96, v * 0.82])
            elif t < 0.30:
                c = np.array([v * 1.25, v * 1.24, v * 1.2])
            H[g] = np.where(m, hh, H[g])
            sub = col[g]
            sub[m] = c
            col[g] = sub
    # 石の表面の細かいざらつき
    grain = rng.normal(size=(N, N))
    fine = 0.6 * grain + 1.2 * _blur(rng.normal(size=(N, N)), 2) * 3
    H2 = H + fine * 0.00022
    dzdx = (np.roll(H2, -1, 1) - np.roll(H2, 1, 1)) / (2 * px)
    dzdy = (np.roll(H2, -1, 0) - np.roll(H2, 1, 0)) / (2 * px)
    lim = 2.2
    dzdx, dzdy = np.clip(dzdx, -lim, lim), np.clip(dzdy, -lim, lim)
    nrm = np.dstack([-dzdx, dzdy, np.ones_like(dzdx)])      # 画像の行は下向きなので y を反転
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    # 遮蔽: まわりの平均より低いところを暗くする
    occ = np.ones((N, N))
    for k, w in ((4, 0.5), (11, 0.7), (24, 0.6)):
        occ *= np.clip(1 - w * np.clip((_blur(H, k) - H) / (k * px * 1.1), 0, 1), 0.12, 1)
    dust = _blur(rng.normal(size=(N, N)), 40)
    dust = (dust - dust.min()) / (np.ptp(dust) + 1e-9)
    base = col * (1 + 0.05 * fine[..., None].clip(-2, 2))
    base = base * (0.82 + 0.18 * nrm[..., 2:3]) * (0.45 + 0.55 * occ[..., None])
    base = base * (1 - 0.18 * dust[..., None]) + np.array([112, 88, 66.0]) * 0.18 * dust[..., None]
    rough = np.clip(0.86 + 0.05 * fine, 0.7, 1.0)
    orm = np.dstack([occ, rough, np.zeros_like(occ)])
    os.makedirs(out_dir, exist_ok=True)
    for path, a in zip(names, (np.clip(base, 0, 255), (nrm * 0.5 + 0.5) * 255, orm * 255)):
        Image.fromarray(a.astype(np.uint8)).save(path, optimize=True)
    return names


def concrete(out_dir, name="concrete", px=1024, seed=7, tone=(160, 157, 150)):
    """型枠の跡・気泡・雨だれのしみがあるコンクリート（1 辺 2 m、継ぎ目なし）。"""
    rng = np.random.default_rng(seed)
    n = np.zeros((px, px))
    for k, w in ((2, 0.5), (6, 0.8), (18, 1.0), (50, 1.4), (110, 1.6)):
        b = _blur(rng.normal(size=(px, px)), k)
        n += w * b / (b.std() + 1e-9)
    n /= n.std()
    streak = rng.normal(size=(1, px)).repeat(px, 0)
    s = np.zeros_like(streak)
    for i in range(-4, 5):
        s += np.roll(streak, i, 1)
    s = s / s.std() * (0.5 + 0.5 * _blur(rng.normal(size=(px, px)), 60) * 60)
    H = 0.0004 * n + 0.0002 * rng.normal(size=(px, px))
    yy, xx = np.mgrid[0:px, 0:px]
    pores = np.zeros((px, px))
    for _ in range(900):
        cx, cy, r = rng.integers(0, px), rng.integers(0, px), rng.uniform(0.6, 2.2)
        k = int(r + 2)
        iy, ix = (cy + np.arange(-k, k + 1)) % px, (cx + np.arange(-k, k + 1)) % px
        d = np.hypot(*np.meshgrid(np.arange(-k, k + 1), np.arange(-k, k + 1)))
        g = np.ix_(iy, ix)
        pores[g] = np.maximum(pores[g], np.clip(r - d + 0.5, 0, 1))
    H -= pores * 0.0016
    m = 2.0 / px
    dx, dy = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) / (2 * m), (np.roll(H, -1, 0) - np.roll(H, 1, 0)) / (2 * m)
    nrm = np.dstack([-dx, dy, np.ones_like(dx)])
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    base = np.array(tone, float) * (1 + 0.05 * n[..., None] + 0.018 * s[..., None]) * (1 - 0.35 * pores[..., None])
    rough = np.clip(0.82 + 0.04 * n, 0.6, 1)
    orm = np.dstack([1 - 0.5 * pores, rough, np.zeros_like(rough)])
    names = [os.path.join(out_dir, f"{name}_{k}.png") for k in ("basecolor", "normal", "orm")]
    os.makedirs(out_dir, exist_ok=True)
    for path, a in zip(names, (np.clip(base, 0, 255), (nrm * 0.5 + 0.5) * 255, orm * 255)):
        Image.fromarray(a.astype(np.uint8)).save(path, optimize=True)
    return names


if __name__ == "__main__":
    import sys
    stones(sys.argv[1])
    concrete(sys.argv[1])
