#!/usr/bin/env python3
"""路線データ（線形・縦断・配線・構造物・駅・信号）を作り、site/sim/routes/joetsu/route.json に書く。

  python3 tools/joetsu/route.py

平面: 上越新幹線の下り線は、OpenStreetMap の線路中心に直線・緩和曲線・円曲線の並びを合わせたもの（alignment.json。fit.py が作る）。
      上り線は、大宮の北で東北新幹線と分かれたあとは、その 4.3 m 右。駅の副本線・支線・上越線は、OpenStreetMap の線路中心に曲率の折れ線を合わせる。
縦断: 工事誌の縦断面図（塩沢トンネル）と、標高データに写った坑口・掘割・交差する線路の高さから決めた折れ線（PVI。全線は profile.py が作る）。
      根拠は models/joetsu/REFERENCES.md。
駅の配線は layout.py、線を作る道具は builder.py。
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo                                              # noqa: E402
import layout                                           # noqa: E402
import ops                                              # noqa: E402
from builder import CENTER, JOIN, PLATFORM, S0, S1, ZONE, Build, beams, widths, wires   # noqa: E402
from line import DATA, OUT, SPACING, Net, lay, profile_xy   # noqa: E402

# 越後湯沢〜浦佐の構造物。高架橋（deck）は専用モデル。ほかの区間は alignment.json の runs（profile.py が OSM と標高から作る）
MID = [(-900, -455, "tunnel"), (-455, 1446, "deck"), (1446, 1576, "tunnel"), (1576, 1700, "deck"), (1700, 6172, "tunnel"), (6172, 6332, "deck"), (6332, 10442, "tunnel"), (10442, 10564, "deck"),
       (10564, 11200, "tunnel"), (11200, 11272, "deck"), (11272, 11415, "tunnel"), (11415, 11462, "deck"), (11462, 13942, "tunnel"), (13942, 14010, "earth"), (14010, 25216, "tunnel"), (25216, 30724, "deck"),
       (30724, 30800, "tunnel")]
# 架線柱を専用モデル（門形・上屋・シェルター）が持つ区間。blender/joetsu/spec.py の GANTRY に合わせる
BARE = [(-455, 520), (1576, 1700), (6172, 6332), (10442, 10564), (11200, 11272), (11415, 11462), (13942, 14010), (29215, 30200)] + ZONE
# 盛土・地平の駅（runs より優先）


def structure(B):
    """本線の構造物 [(始め, 終わり, 種類, 架線柱なし)]（下り線の距離）。"""
    kind = dict(T="tunnel", B="viaduct", E="earth")
    runs = [(a, b, kind[k]) for a, b, k, _ in B.runs if b <= -900 or a < -900] + MID + [(a, b, kind[k]) for a, b, k, _ in B.runs if b > 30800]
    out = []
    for a, b, k in runs:
        a, b = (a, min(b, -900)) if a < -900 else (max(a, 30800), b) if b > 30800 else (a, b)
        if out and out[-1][2] == k and abs(out[-1][1] - a) < 1:
            out[-1] = (out[-1][0], b, k)
        elif b - a > .5:
            out.append((a, b, k))
    cut = sorted({p for q in BARE for p in q})
    res = []
    for a, b, k in out:
        ps = [a] + [p for p in cut if a + .5 < p < b - .5] + [b]
        for u, v in zip(ps[:-1], ps[1:]):
            bare = any(p <= (u + v) / 2 <= q for p, q in BARE)
            res.append((u, v, k, 1) if bare else (u, v, k))
    res[0], res[-1] = (S0, *res[0][1:]), (res[-1][0], S1, *res[-1][2:])
    return res


def spans(B, st):
    """川と深い谷を渡る、径間の長い桁の区間 [(始め, 終わり, [橋脚の位置])]（下り線の距離）。橋脚の間隔は約 40 m（推定）。"""
    out = []
    for a, b, k, *_ in st:
        if k != "viaduct" or b - a < 60:
            continue
        s = np.arange(a + 5, b - 4, 10.0)
        q = [B.D.at(v - S0) for v in s]
        x, z, y, th = (np.array([p[c] for p in q]) for c in ("x", "z", "y", "th"))
        h = np.concatenate([geo.elevation(x[i:i + 300], z[i:i + 300], 1) for i in range(0, len(s), 300)])
        water = np.any([geo.worldcover(x + np.cos(th) * u - np.sin(th) * v, z + np.sin(th) * u + np.cos(th) * v) == 80 for u in (-5, 0, 5) for v in (-8, 0, 8)], axis=0)
        big = np.convolve(water, np.ones(5), "same") >= 2                     # 水路や池の端を外す
        hit = big | (np.convolve(y - h > 17, np.ones(5), "same") >= 4)
        i = np.where(hit)[0]
        if not len(i):
            continue
        for g in np.split(i, np.where(np.diff(i) > 14)[0] + 1):               # 140 m より近いものは、ひと続きの橋
            u, v = max(a, s[g[0]] - 28), min(b, s[g[-1]] + 28)
            if v - u < 50:
                continue
            n = max(1, round((v - u) / 40))
            out.append((u, v, [u + (v - u) * i / n for i in range(n + 1) if a + 8 < u + (v - u) * i / n < b - 8]))
    print("長い径間の橋", len(out), "か所", round(sum(v - u for u, v, _ in out)), "m")
    return out


def main():
    B = Build()
    for f in (layout.yuzawa, layout.urasa, layout.omiya, layout.plain, layout.takasaki, layout.niigata, layout.joetsu):
        f(B)
    D, U, Us = B.D, B.U, B.lines["Us"]
    st = structure(B)
    D.opt["structure"] = [(a - S0, b - S0, *k) for a, b, *k in st]
    conv = lambda s: 0.0 if s == JOIN else U.L if s == S1 else B.us(s)      # 上り線の境目は、下り線の真横の位置
    U.opt["structure"] = [(conv(max(a, JOIN)), conv(b), *k) for a, b, *k in st if b > JOIN + 1]
    sp = spans(B, st)
    D.opt["spans"] = [(a - S0, b - S0, [v - S0 for v in l]) for a, b, l in sp]
    U.opt["spans"] = [(conv(max(a, JOIN)), conv(b), [conv(v) for v in l if v > JOIN]) for a, b, l in sp if b > JOIN + 1]
    for k in ("Us", "KD", "KU", "B1", "HD", "Dy", "Uy"):
        l = B.lines[k]
        l.opt["structure"] = [(0, l.L, "viaduct", 1)]
    widths(B)
    gantry = wires(B)

    # ---- 線路網に入れる ----
    net = Net()
    left = dict(B.lines)
    while left:
        for k, l in list(left.items()):
            e = B.ends[k]
            if all(hasattr(q[0], "ids") for q in e.values()):
                lay(net, l, {s: (q[0].ids[q[1]], q[2]) for s, q in e.items()})
                del left[k]
    trains = ops.operate(B, net)

    data = dict(v=1, id="joetsu", name="上越新幹線 大宮〜新潟・ガーラ湯沢", origin=dict(lat=geo.ORIGIN[0], lon=geo.ORIGIN[1], crs="EPSG:6676"), net=net.json(), gantries=gantry, trains=trains)
    os.makedirs(OUT, exist_ok=True), os.makedirs(DATA, exist_ok=True)
    path = os.path.join(OUT, "route.json")
    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(path, f"{os.path.getsize(path) / 1e3:.0f} kB  節点 {len(net.nodes)} 線路 {len(net.edges)} 駅 {len(net.stations)} 信号 {len(net.signals)} 門形 {len(gantry)}")

    # Blender のスクリプト用に、線路の中心の点列（駅のまわりは 5〜10 m おき、ほかは 100 m おき）を書いておく
    tr, base = {}, dict(D=S0, U=-1500.0 - B.us(-1500.0))
    keep = [(c - 1900, c + 1900) for c in CENTER.values()] + [(-1500, 31700)]
    for k, l in B.lines.items():
        s = np.unique(np.r_[np.arange(0, l.L, 5 if l.L < 4000 else 10), l.L])
        if k in base:
            q = s + base[k]
            s = s[np.any([(q > a) & (q < b) for a, b in keep], axis=0) | (np.arange(len(s)) % 10 == 0) | (np.arange(len(s)) == len(s) - 1)]
        x, z, th = (np.interp(s, l.S, v) for v in (l.X, l.Z, l.T))
        ys = np.interp(s, *profile_xy(l.gr, l.y0))
        tr[k] = [[round(float(v), 3) for v in q] for q in zip(s, x, z, ys, th)]
    path = os.path.join(DATA, "tracks.json")
    json.dump(dict(base=base, spacing=SPACING, center=CENTER, platform=PLATFORM, beams=beams(), lines=tr, structure={k: l.opt.get("structure") for k, l in B.lines.items()}), open(path, "w"), separators=(",", ":"), ensure_ascii=False)
    print(path, f"{os.path.getsize(path) / 1e3:.0f} kB")


if __name__ == "__main__":
    main()
