"""E4 系 8 両編成の検証（numpy / scipy だけ。bpy は使わない）。

  python3 blender/e4/verify.py            全部（組ごとに同時に実行する）
  python3 blender/e4/verify.py glb | size | side | skin | inside | photo      1 組だけ

glb     書き出した GLB: 数値の異常、法線の長さ、裏返った面の割合
size    寸法: 目標値（公表値。台車中心間と軸距は標準値）との差、車両どうしの重なり、座席の数と定員
side    側ごとの部品: 窓・表示器・大扉・平屋の窓が、決めた側の決めた位置にあるか
skin    外板: GLB の塗装面が、写真計測で決めた曲面 (hull.py) からどれだけ離れているか
inside  室内: 内装と座席が、外板の外や台車の空間へはみ出していないか
photo   写真: 曲面・カメラと、写真で読み取った点との差（photo.py）
問題があれば終了コード 1 を返す。
"""
import json
import os
import struct
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
ROOT = os.path.dirname(os.path.dirname(HERE))

import hull         # noqa: E402
import photo        # noqa: E402
import spec as S    # noqa: E402

DT = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}
DIM = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


class Glb:
    def __init__(self, path):
        b = open(path, "rb").read()
        n = struct.unpack("<I", b[12:16])[0]
        self.cache = {}
        self.j, self.data, self.path, self.size = json.loads(b[20:20 + n]), b[28 + n:], path, len(b)

    def acc(self, i):
        a = self.j["accessors"][i]
        v = self.j["bufferViews"][a["bufferView"]]
        k = DIM[a["type"]]
        r = np.frombuffer(self.data, DT[a["componentType"]], a["count"] * k, v.get("byteOffset", 0) + a.get("byteOffset", 0))
        return r.reshape(-1, k) if k > 1 else r

    def prims(self):
        """(メッシュ名, 材質名, 頂点, 法線, 三角形)。座標は Blender と同じ向き (x 前, y 左, z 上) に戻す"""
        back = lambda p: np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1).astype(float)
        for m in self.j["meshes"]:
            for q in m["primitives"]:
                yield (m["name"], self.j["materials"][q["material"]]["name"], back(self.acc(q["attributes"]["POSITION"])),
                       back(self.acc(q["attributes"]["NORMAL"])), self.acc(q["indices"]).astype(int).reshape(-1, 3))


    def cars(self):
        """{号車: [(部品名, 4x4 行列, メッシュの番号)]}。行列は車両自身の座標（Blender と同じ向き）へのもの"""
        J = self.j["nodes"]
        C = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])       # glTF → Blender

        def local(n):
            m = np.eye(4)
            x, y, z, w = n.get("rotation", (0, 0, 0, 1))
            m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * np.array(n.get("scale", (1, 1, 1)))
            m[:3, 3] = n.get("translation", (0, 0, 0))
            return m

        def walk(i, m, out):
            n = J[i]
            if "mesh" in n:
                out.append((n["name"], C @ m @ C.T, n["mesh"]))
            for c in n.get("children", ()):
                walk(c, m @ local(J[c]), out)
            return out
        self.at, cars = {}, {}
        for i, n in enumerate(J):
            if n["name"].startswith("Car") and "mesh" not in n and "children" in n and n["name"][3].isdigit() and n["name"][4:].startswith("_E4"):
                no = int(n["name"][3])
                self.at[no] = C @ local(n) @ C.T
                cars[no] = walk(i, np.eye(4), [])
        return cars

    def mesh(self, k):
        """[(材質名, 頂点, 三角形)]"""
        if k not in self.cache:
            self.cache[k] = [(self.j["materials"][q["material"]]["name"][3:], (lambda p: np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1).astype(float))(self.acc(q["attributes"]["POSITION"])),
                              self.acc(q["indices"]).astype(int).reshape(-1, 3)) for q in self.j["meshes"][k]["primitives"]]
        return self.cache[k]


move = lambda m, P: P @ m[:3, :3].T + m[:3, 3]


def check_mesh(g):
    bad, tris, flipped, total = [], 0, 0, 0
    for name, _mat, P, N, I in g.prims():
        if not (np.isfinite(P).all() and np.isfinite(N).all()):
            bad.append(name + ": 有限でない値")
        if np.abs(np.linalg.norm(N, axis=1) - 1).max() > .02:
            bad.append(name + ": 法線の長さ")
        e = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]])
        a = np.linalg.norm(e, axis=1)
        ok = a > 1e-7
        flipped += int((np.einsum("ij,ij->i", e[ok] / a[ok, None], N[I[ok]].mean(1)) < -.2).sum())
        total += int(ok.sum())
        tris += len(I)
    share = flipped / total
    print(f"  {os.path.basename(g.path):24s} {g.size / 1e6:5.2f} MB  {tris:7d} 三角形  {len(g.j['materials'])} 材質  {len(g.j.get('images', []))} 画像  裏返り {share * 100:.2f} %", *bad)
    return bool(bad) or share > .01


def row(n, a, b, tol, unit="mm"):
    print(f"  {n:22s} 目標 {a:8.0f}  モデル {b:9.1f}  差 {b - a:+6.1f} {unit}")
    return abs(a - b) > tol


def check_size(g):
    cars, fail = g.cars(), 0
    x = {no: g.at[no][0, 3] for no in cars}
    half = {no: (25.70 if no in (1, 8) else 25.00) / 2 for no in cars}
    fail += row("車両の数", 8, len(cars), 0, "両")
    fail += row("編成の長さ（連結面間）", 201400, 1000 * (x[8] + half[8] - x[1] + half[1]), 2)
    gap = max(abs((x[n + 1] - half[n + 1]) - (x[n] + half[n])) for n in range(1, 8))
    fail += row("車両の間のすき間", 0, 1000 * gap, 1)
    top, wide, over, bogie, axle, rail = {}, {}, 0, [], [], 9
    for no, parts in cars.items():
        for name, m, k in parts:
            P = np.concatenate([move(m, p) for _a, p, _i in g.mesh(k)])
            kind = name.split("_")[-1]
            if kind in ("Body", "NoseBody"):
                Q = np.concatenate([move(m, p) for a, p, _i in g.mesh(k) if a in ("white", "blue", "band")])
                top[kind], wide[kind] = max(top.get(kind, 0), Q[:, 2].max()), max(wide.get(kind, 0), 2 * np.abs(Q[:, 1]).max())
            if "Jumper" not in name and "EndGear" not in name:
                over = max(over, np.abs(P[:, 0]).max() - half[no])
            if "_Wheelset" in name:
                axle.append((g.at[no] @ m)[0, 3])
                rail = min(rail, P[:, 2].min())
            if "_Bogie" in name:
                bogie.append(m[0, 3])
    fail += row("全幅", 3380, 1000 * wide["Body"], 6) + row("全幅（床下の羽根も）", 3380, 1000 * wide["NoseBody"], 12)
    fail += row("屋根の高さ", 4485, 1000 * top["NoseBody"], 6) + row("屋根の高さ（ふたも）", 4485, 1000 * top["Body"], 18)
    fail += row("車輪の下端（つばの先）", -30, 1000 * rail, 3)
    fail += row("連結面から出る部品", 0, 1000 * max(over, 0), .1)
    b = np.array(bogie).reshape(8, 2)
    fail += row("台車中心間", 17500, 1000 * np.abs(b[:, 0] - b[:, 1]).max(), 1)
    a = np.sort(axle)
    fail += row("車軸の数", 32, len(a), 0, "本") + row("軸距", 2500, 1000 * (a[1::2] - a[::2]).max(), 1)
    total = 0
    for no in sorted(cars):
        n = {}
        for name, _m, k in cars[no]:
            q = g.j["meshes"][k]["name"].split("_")
            if q[0] == "Seats":
                fl = name.split("Seats")[1].split("_")[0]
                n[fl] = n.get(fl, 0) + sum(map(int, q[2]))
        t = sum(n.values())
        total += t
        fail += t != S.CARS[no]["seats"]
        print(f"  {no} 号車 {S.CARS[no]['form']:9s} 座席 {t:3d}（2 階 {n.get('Up', 0)}、1 階 {n.get('Low', 0)}、平屋 {n.get('Flat', 0)}）" + ("" if t == S.CARS[no]["seats"] else f"  定員 {S.CARS[no]['seats']} と違う"))
    return fail + row("編成の座席の数", 817, total, 0, "席")


def check_side(g):
    """窓・表示器: 決めた側に、決めた四角いっぱいのガラスがあり、反対側だけの物は反対側にないこと。大扉: 縁の黒い線"""
    cars, bad, n = g.cars(), [], 0
    for no in sorted(cars):
        S.use(no)
        glass, line = [], []
        for name, m, k in cars[no]:
            for mat, P, I in g.mesh(k) if name.endswith(("Glass", "Body")) else ():
                c = move(m, P)[I].mean(1)
                (glass if mat in ("glass_side", "led") else line if mat in ("gap", "gasket") else []).append(c)
        glass, line = np.concatenate(glass), np.concatenate(line)
        for sg, side in ((1, S.LEFT), (-1, "ab".replace(S.LEFT, ""))):
            G, D = ((q[q[:, 1] * sg > .5] * [-1, 1, 1] + [S.X_TIP, 0, 0]) for q in (glass, line))
            own = lambda s: s in ("*", side, "L" if sg > 0 else "R")
            want = [(w[:4], own(w[6]), "窓") for w in S.WINDOWS] + [(q[:4], True, "表示器") for q in S.LEDS]
            for (x0, x1, z0, z1), there, what in want:
                k = (G[:, 0] > x0 - .02) & (G[:, 0] < x1 + .02) & (G[:, 2] > z0 - .02) & (G[:, 2] < z1 + .02)
                n += 1
                full = k.any() and G[k, 0].min() < x0 + .35 and G[k, 0].max() > x1 - .35
                if there != bool(full) and not (not there and k.sum() < 2):
                    bad.append(f"{no} 号車 {side} 側 {what} {x0:.2f}〜{x1:.2f} が" + ("ない" if there else "余分にある"))
            for (x0, x1, z0, z1, *_), _posts, s in S.BIG:
                k = (np.abs(D[:, 0] - x0) < .03) & (D[:, 2] > z0 + .3) & (D[:, 2] < z1 - .3)
                n += 1
                if own(s) != bool(k.any()):
                    bad.append(f"{no} 号車 {side} 側 大扉 {x0:.2f} が" + ("ない" if own(s) else "余分にある"))
    print(f"  {n} か所を調べた。違い {len(bad)} 件", *bad, sep="\n    " if bad else "  ")
    return bool(bad)


def section_d(d):
    """hull の断面を引く位置。中間車は、先頭車の断面が一定になった所を使う"""
    return d if S.HEAD else np.full(np.shape(d), hull.END + 1.0)


def fitted():
    """外板に部品が重なっている所 [(d0, d1, z0, z1)]: 扉、大扉、通風口、床下の羽根、屋根のふた・冷房・溝・ケーブルカバー"""
    r = [(b[0] - .12, b[1] + .12, b[2] - .12, b[3] + .12) for b, _w in S.DOORS]
    r += [(b[0] - .05, b[1] + .05, b[2] - .05, b[3] + .05) for b, *_x in S.VENTS + S.SKIRT] + [(q[0] - .05, q[1] + .05, q[2] - .05, q[3] + .05) for q in S.GRILLES]
    if S.HEAD:
        r += [(min(p[0] for p in q) - .05, max(p[0] for p in q) + .05, min(p[1] for p in q) - .05, max(p[1] for p in q) + .05) for q in S.LOUVERS]
    r += [(min(a) - .05, max(a) + .05, 4.2, 5) for a in S.ACS] + [(a - .05, b + .05, 4.2, 5) for a, b in S.GRIDS] + [(S.ROOF_GROOVE[0], S.ROOF_GROOVE[1], 4.44, 5)]
    r += [(min(f(1.40), f(2.85)), max(f(1.40), f(2.85)), 4.2, 5) for f, _e, _s in S.ENDS] + [(min(a, b) - .05, max(a, b) + .05, 3.9, 5) for a, b, _s in S.PITS]
    return r + ([(S.COVER[0] - .8, S.COVER[1] + .8, 4.1, 5)] if S.COVER else [])


def check_skin(g):
    """塗装面の三角形の重心と、hull.py の曲面との距離（部品が重なっている所を除く）"""
    h, cars, fail = hull.load(), g.cars(), 0
    for no in sorted(cars):
        S.use(no)
        out = []
        for name, m, k in cars[no]:
            for mat, P, I in g.mesh(k) if name.endswith(("_Body", "_NoseBody")) else ():
                if mat not in ("white", "blue", "band"):
                    continue
                T = move(m, P)[I]
                c, a = T.mean(1), np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)
                d = S.X_TIP - c[:, 0]
                k_ = (d > .02) & (d < S.D_END - .02) & (c[:, 2] > .32)
                for d0, d1, z0, z1 in fitted():
                    k_ &= ~((d > d0) & (d < d1) & (c[:, 2] > z0) & (c[:, 2] < z1))
                out.append(np.stack([h.inside(section_d(d[k_]), c[k_, 1], c[k_, 2]) * 1000, a[k_], d[k_]], 1))
        v, a, d = np.concatenate(out).T
        for what, k_ in (("先頭 11 m", d < 11), ("11 m より後ろ", d >= 11)) if S.HEAD else (("全長", d > 0),):
            q, b = np.abs(v[k_]), a[k_]
            on = q < 6
            o = np.argsort(q[on])
            p99 = q[on][o][np.searchsorted(np.cumsum(b[on][o]) / b[on].sum(), .99)]
            bad = p99 > (1.5 if what == "先頭 11 m" else 2.0) or b[on].sum() / b.sum() < .95
            fail += bad
            print(f"  {no} 号車 {what}: 塗装面の {b[on].sum() / b.sum() * 100:5.1f} % が外板の面、その 99 % が曲面から {p99:.2f} mm 以内" + ("  ← 大きい" if bad else ""))
    return fail


def check_interior(g):
    """内装と座席の三角形を細かく刻んだ点が、外板の内側で、台車の空間の外にあるか"""
    h, cars, fail = hull.load(), g.cars(), 0
    w = np.array([(i, j, 12 - i - j) for i in range(13) for j in range(13 - i)]) / 12
    fine = {}
    for no in sorted(cars):
        S.use(no)
        pts, names = [], []
        for name, m, k in cars[no]:
            if "Interior" in name or "Seats" in name or "EndRoom" in name:
                if k not in fine:
                    q = []
                    for _mat, P, I in g.mesh(k):
                        size = np.ptp(P[I], axis=1).max(1)
                        q += [P, (w @ P[I[size > .15]]).reshape(-1, 3)]
                    fine[k] = np.unique(np.round(np.concatenate(q), 3), axis=0)
                pts.append(move(m, fine[k]))
                names += [name] * len(fine[k])
        p, names = np.concatenate(pts), np.array(names)
        d = S.X_TIP - p[:, 0]
        v = h.inside(section_d(d), p[:, 1], p[:, 2])
        well = np.zeros(len(p), bool)
        for a in S.ARCHES:
            well |= (d > a[0][0]) & (d < a[-1][0]) & (p[:, 2] < 1.14)
        for d0, d1, _s in S.PITS:                               # パンタグラフの落とし込みの底より上に出ない
            v = np.where((d > min(d0, d1)) & (np.abs(p[:, 1]) < S.E_PIT[1]) & (p[:, 2] > S.E_PIT[2] - .02), -1.0, v)
        bad = (v < 0) | well
        fail += bool(bad.any())
        print(f"  {no} 号車: 調べた点 {len(p):7d}  外板の外へ {max(-v.min() * 1000, 0):.1f} mm  台車の空間の中 {int(well.sum())} 点", *sorted(set(names[bad]))[:6])
    return fail


GROUPS = ("glb", "size", "side", "skin", "inside", "photo")


def run(what):
    path = lambda v, lod="": os.path.join(ROOT, "models", "e4", "game", f"e4_{v}{lod}.glb")
    if what == "glb":
        print("GLB")
        return sum([check_mesh(Glb(path(v, lod))) for v in S.VARIANTS for lod in ("", "_lod1")])
    if what == "photo":
        print("計測した曲面と写真")
        photo.report(np.array(photo.PH["solution"]))
        return 0
    title, f = {"size": ("寸法と定員", check_size), "side": ("側ごとの部品", check_side), "skin": ("外板と計測した曲面", check_skin), "inside": ("室内", check_interior)}[what]
    print(title)
    return f(Glb(path("toki")))


if __name__ == "__main__":
    todo = [a for a in sys.argv[1:] if a in GROUPS]
    if len(todo) == 1:
        sys.exit(1 if run(todo[0]) else 0)
    jobs = [subprocess.Popen([sys.executable, __file__, w], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for w in todo or GROUPS]
    bad = 0
    for j in jobs:
        print(j.communicate()[0], end="")
        bad += j.returncode != 0
    print("問題なし" if not bad else f"問題のある組 {bad}")
    sys.exit(1 if bad else 0)
