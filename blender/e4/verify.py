"""E4 系 8 両編成と 16 両編成の検証（numpy / scipy だけ。bpy は使わない）。

  python3 blender/e4/verify.py            全部（組ごとに同時に実行する）
  python3 blender/e4/verify.py glb | size | side | marks | skin | inside | couple | lights | photo      1 組だけ

glb     書き出した GLB: 数値の異常、法線の長さ、裏返った面の割合
size    寸法: 目標値（公表値。台車中心間と軸距は標準値）との差、車両どうしの重なり、座席の数と定員
side    側ごとの部品: 窓・表示器・大扉・平屋の窓が、決めた側の決めた位置にあるか
marks   標記: ロゴやマークの色の付いた所が、窓・表示器・通風口に重なっていないか
skin    外板: GLB の塗装面が、写真計測で決めた曲面 (hull.py) からどれだけ離れているか
inside  室内: 内装と座席が、外板の外や台車の空間へはみ出していないか
couple  連結: 16 両編成の寸法・座席・号車、カバーと連結器の動きの途中で部品がぶつからないか、連結面が合うか
lights  灯: 点け方の切り替えごとに、どの端が前照灯・尾灯・消灯になるか。灯が外板の内側に収まり、目印が灯の中心にあるか
photo   写真: 曲面・カメラと、写真で読み取った点との差（photo.py）
問題があれば終了コード 1 を返す。
"""
import json
import os
import re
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


    def cars(self, pose=None):
        """{号車: [(部品名, 4x4 行列, メッシュの番号)]}。行列は車両自身の座標（Blender と同じ向き）へのもの。
        pose = (アニメーションの名前, 時刻) なら、その時の姿。self.at に、編成の座標での車両の置き方が入る"""
        J = [dict(n) for n in self.j["nodes"]]
        C = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])       # glTF → Blender
        if pose:
            a = next(a for a in self.j["animations"] if a["name"] == pose[0])
            for c in a["channels"]:
                q = a["samplers"][c["sampler"]]
                t, v = self.acc(q["input"]), self.acc(q["output"])
                x = np.array([np.interp(pose[1], t, v[:, i]) for i in range(v.shape[1])])
                J[c["target"]["node"]][c["target"]["path"]] = x / np.linalg.norm(x) if c["target"]["path"] == "rotation" else x

        def local(n):
            m = np.eye(4)
            x, y, z, w = n.get("rotation", (0, 0, 0, 1))
            m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * np.array(n.get("scale", (1, 1, 1)))
            m[:3, 3] = n.get("translation", (0, 0, 0))
            return m
        self.at, cars = {}, {}

        def walk(i, world, m, out):
            """world = 編成の座標への行列。車両の中では、m = 車両の座標への行列"""
            n = J[i]
            car = re.fullmatch(r"Car(\d+)_E4.*", n["name"]) if "mesh" not in n else None
            world = world @ local(n)
            if car:
                self.at[int(car[1])], m = C @ world @ C.T, np.eye(4)
                out = cars[int(car[1])] = []
            elif m is not None:
                m = m @ local(n)
                if "mesh" in n:
                    out.append((n["name"], C @ m @ C.T, n["mesh"]))
            for c in n.get("children", ()):
                walk(c, world, m, out)
        for i in self.j["scenes"][self.j.get("scene", 0)]["nodes"]:
            walk(i, np.eye(4), None, None)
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


def seat_count(g, cars, show):
    """(座席の合計, 定員と違う車両の数)。座席のメッシュの名前 Seats_<種類>_<左右の人数>_<高さ> から数える"""
    total, wrong = 0, 0
    for no in sorted(cars):
        n, c = {}, S.CARS[(no - 1) % 8 + 1]
        for name, _m, k in cars[no]:
            q = g.j["meshes"][k]["name"].split("_")
            if q[0] == "Seats":
                fl = name.split("Seats")[1].split("_")[0]
                n[fl] = n.get(fl, 0) + sum(map(int, q[2]))
        t = sum(n.values())
        total, wrong = total + t, wrong + (t != c["seats"])
        if show or t != c["seats"]:
            print(f"  {no} 号車 {c['form']:9s} 座席 {t:3d}（2 階 {n.get('Up', 0)}、1 階 {n.get('Low', 0)}、平屋 {n.get('Flat', 0)}）" + ("" if t == c["seats"] else f"  定員 {c['seats']} と違う"))
    return total, wrong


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
    total, wrong = seat_count(g, cars, True)
    return fail + wrong + row("編成の座席の数", 817, total, 0, "席")


def check_side(g):
    """窓・表示器: 決めた側に、決めた四角いっぱいのガラスがあり、反対側だけの物は反対側にないこと。大扉: 縁の黒い線"""
    cars, bad, n = g.cars(), [], 0
    for no in sorted(cars):
        S.use(no)
        glass, line = [], []
        for name, m, k in cars[no]:
            for mat, P, I in g.mesh(k) if name.endswith(("Glass", "Body", "Led")) else ():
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


def check_marks(g, variant):
    """標記の色の付いた点（画像の不透明な所）と、窓・表示器・通風口の四角"""
    from PIL import Image
    A = np.asarray(Image.open(os.path.join(ROOT, "models", "e4", "textures", f"e4_{variant}_mark.png")).getchannel("A"))
    w = np.array([(i, j, 24 - i - j) for i in range(25) for j in range(25 - i)]) / 24
    bad, n = [], 0
    for no, parts in sorted(g.cars().items()):
        S.use((no - 1) % 8 + 1)
        for name, m, k in parts:
            if not name.endswith("_Decals"):
                continue
            q = g.j["meshes"][k]["primitives"][0]
            I = g.acc(q["indices"]).astype(int).reshape(-1, 3)
            P = (w @ move(m, g.mesh(k)[0][1])[I]).reshape(-1, 3)
            uv = (w @ g.acc(q["attributes"]["TEXCOORD_0"]).astype(float)[I]).reshape(-1, 2)            # glTF の v は下向き
            on = A[np.clip((uv[:, 1] * A.shape[0]).astype(int), 0, A.shape[0] - 1), np.clip((uv[:, 0] * A.shape[1]).astype(int), 0, A.shape[1] - 1)] > 100
            n += int(on.sum())
            d, y, z = S.X_TIP - P[on, 0], P[on, 1], P[on, 2]
            for sg, side in ((1, S.LEFT), (-1, "ab".replace(S.LEFT, ""))):
                box = [(*b[:4], "窓") for b in S.WINDOWS if b[6] in ("*", side, "L" if sg > 0 else "R")] + [(*b[:4], "表示器") for b in S.LEDS] + [(*b[:4], "通風口") for b, *_ in S.VENTS]
                for x0, x1, z0, z1, what in box:
                    c = (y * sg > .5) & (d > x0) & (d < x1) & (z > z0) & (z < z1)
                    if c.any():
                        bad.append(f"{no} 号車 {side} 側 {what} {x0:.2f}〜{x1:.2f} に標記が {int(c.sum())} 点重なる")
    print(f"  {variant}: 標記の点 {n} を調べた。重なり {len(bad)} 件", *bad, sep="\n    " if bad else "  ")
    return bool(bad)


def points(g, k, h, skip=()):
    """メッシュ k の表面の点（間隔はおよそ h）"""
    out, rng = [], np.random.default_rng(1)
    for mat, P, I in g.mesh(k):
        if mat in skip:
            continue
        T = P[I]
        a = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2
        i = np.repeat(np.arange(len(T)), np.maximum(1, np.ceil(2 * a / h ** 2)).astype(int))
        u = rng.random((len(i), 2))
        u[u.sum(1) > 1] = 1 - u[u.sum(1) > 1]
        out += [P, T[i, 0] + (T[i, 1] - T[i, 0]) * u[:, :1] + (T[i, 2] - T[i, 0]) * u[:, 1:]]
    return np.concatenate(out)


def check_couple(path):
    """連結の装置と 16 両編成"""
    from scipy.spatial import cKDTree
    fail, G = 0, {(n, x): Glb(path("toki", ("_16" if n == 16 else "") + x)) for n in (8, 16) for x in ("", "_lod1")}
    for (n, x), g in G.items():
        names = [a["name"] for a in g.j.get("animations", [])]
        ok = sorted(names) == (["Couplers"] if n == 8 else ["Couple", "Couplers"])
        fail += not ok
        print(f"  {n} 両{'（軽量版）' if x else '（詳細版）'} 動き {', '.join(names) or 'なし'}" + ("" if ok else "  ← 違う"))
    g = G[16, ""]
    cars = g.cars()
    x, half = {no: g.at[no][0, 3] for no in cars}, lambda no: (25.70 if no % 8 in (0, 1) else 25.00) / 2
    total, wrong = seat_count(g, cars, False)
    fail += row("車両の数", 16, len(cars), 0, "両") + row("編成の長さ", 402100, 1000 * (x[16] + half(16) - x[1] + half(1)), 2) + wrong + row("座席の数", 1634, total, 0, "席")
    leds = {no: {g.j["meshes"][k]["name"] for name, _m, k in cars[no] if name.endswith("_Led")} for no in cars}
    bad = [no for no in cars if leds[no] != {f"Led_{no}"}]
    fail += bool(bad)
    print("  号車の表示: 1〜16 号車が別々" if not bad else f"  号車の表示が違う: {bad}")
    # カバーと連結器の動き。先頭車の座標で、外板（曲面）・反対側のカバー・連結器との余裕を測る
    S.use(8)
    h, d, T = hull.load(), {}, 4.4
    at = lambda q, no: {name.split("_")[-1]: (m, k) for name, m, k in q[no]}
    part = at(cars, 8)
    L, R_, K = (points(g, part[n][1], .015) for n in ("CoverL", "CoverR", "Coupler"))
    paint = np.concatenate([P for mat, P, _i in g.mesh(part["CoverL"][1]) if mat in ("white", "blue", "band")])
    # 開口の前は空いているので、車体の外板がある所（開口の縁より後ろ）だけを見る
    ang = lambda p: np.degrees(np.arctan2(p[:, 2] - 1.04, np.abs(p[:, 1])))
    nose = np.concatenate([P for mat, P, _i in g.mesh(part["NoseBody"][1]) if mat in ("white", "blue", "band")])
    nose, bins = nose[S.X_TIP - nose[:, 0] < 1.5], np.arange(-90, 91, 3.0)
    edge = np.array([(S.X_TIP - nose[np.abs(ang(nose) - c) < 3, 0]).min() for c in bins])
    for t in np.linspace(0, T, 45):
        q = at(G[8, ""].cars(("Couplers", t)), 8)
        a, b, c = move(q["CoverL"][0], L), move(q["CoverR"][0], R_), move(q["Coupler"][0], K)
        p = move(q["CoverL"][0], paint)
        k = S.X_TIP - p[:, 0] > np.interp(ang(p), bins, edge) + .006          # 6 mm = 縁の位置を角度ごとに読む誤差
        d.setdefault("外板の外へ出る量（最大）", []).append(-h.inside(S.X_TIP - p[k, 0], p[k, 1], p[k, 2]).min() if k.any() else -1)
        d.setdefault("中央の面を越える量（最大）", []).append(max(-a[:, 1].min(), b[:, 1].max()))
        d.setdefault("カバーと連結器の間（最小）", []).append(-min(cKDTree(c).query(e)[0].min() for e in (a, b)))
    for name, lim in (("外板の外へ出る量（最大）", 1.0), ("中央の面を越える量（最大）", 1.0), ("カバーと連結器の間（最小）", -30.0)):
        v = 1000 * max(d[name])
        fail += v > lim
        print(f"  {name:16s} {abs(v) if lim < 0 else max(v, 0):6.1f} mm" + ("  ← 大きい" if v > lim else ""))
    # 連結した姿: 8 号車と 9 号車
    skip = lambda no: [move(g.at[no] @ m, points(g, k, .02)) for name, m, k in cars[no] if name.split("_")[-1] in ("NoseBody", "CoverL", "CoverR")]
    face = [move(g.at[no] @ at(cars, no)["Coupler"][0], np.zeros((1, 3)))[0, 0] for no in (8, 9)]
    a, b = (np.concatenate([p[np.abs(p[:, 0]) < 1.2] for p in skip(no)]) for no in (8, 9))
    fail += row("連結面のずれ", 0, 1000 * abs(face[0] - face[1]), .5)
    gap = 1000 * cKDTree(a).query(b)[0].min()
    fail += gap < 40
    print(f"  8・9 号車の車体の間（最小） {gap:.0f} mm" + ("  ← 近い" if gap < 40 else ""))
    # 近づく動きは、連結の前に部品どうしが重ならない
    end = g.cars(("Couple", 10.0)) and g.at[9][0, 3]
    g.cars(("Couple", 0.0))
    return fail + row("連結の動きの始まりの間隔", 12000, 1000 * (g.at[9][0, 3] - x[9]), 1) + row("連結の動きの終わりのずれ", 0, 1000 * (end - x[9]), .5)


def check_lights(path):
    """灯の切り替え（KHR_materials_variants）と、灯の位置"""
    two = {"Forward": {16: "head", 1: "tail"}, "Reverse": {16: "tail", 1: "head"}, "Off": {}, "Join": {16: "tail", 9: "head", 8: "tail", 1: "head"}, "Split": {16: "head", 9: "tail", 8: "tail", 1: "tail"}}
    one = {n: {8 if c == 16 else c: v for c, v in two[n].items()} for n in ("Forward", "Reverse", "Off")}
    fail, h, inner = 0, hull.load(), []
    S.use(8)
    catalog = next(m for m in json.load(open(os.path.join(ROOT, "site", "catalog.json"), encoding="utf-8"))["models"] if m["id"] == "e4")
    for v in S.VARIANTS:
        for sets, want, conf in ((1, one, catalog), (2, two, catalog["layouts"]["16"])):
            for x in ("", "_lod1"):
                g, bad = Glb(path(v, "_16" * (sets - 1) + x)), []
                names = [q["name"] for q in g.j["extensions"]["KHR_materials_variants"]["variants"]]
                if sorted(names) != sorted(want):
                    bad.append(f"切り替えの名前が違う: {names}")
                used = {q["variant"] for q in catalog["lights"]} | {n for a in conf["actions"] for n in a.get("lights", {}).values()}
                bad += [f"カタログの {n} が GLB にない" for n in sorted(used - set(names))]
                for no in (1, 8) if sets == 1 else (1, 8, 9, 16):
                    k = next(k for name, _m, k in g.cars()[no] if name.endswith("_Lights"))
                    now = {None: set(), **{n: set() for n in names}}         # 切り替えごとの材質。None = 切り替えないとき
                    for p in g.j["meshes"][k]["primitives"]:
                        mat = lambda i: g.j["materials"][i]["name"][3:]
                        maps = p.get("extensions", {}).get("KHR_materials_variants", {}).get("mappings", [])
                        for i, n in [(None, None), *enumerate(names)]:
                            now[n].add(mat(next((q["material"] for q in maps if i in q["variants"]), p["material"])))
                    for n, m in now.items():
                        head, tail = {"hid_on", "beam_core_on", "beam_bowl_on", "lamp_house_head"}, {"led_red_on", "lamp_house_tail"}
                        lit = "head" if head <= m and not tail & m else "tail" if tail <= m and not head & m else "off" if not (head | tail) & m else "混ざっている"
                        if lit != want[n or "Forward"].get(no, "off"):
                            bad.append(f"{no} 号車 {n}: {lit}")
                    # 灯の形は外板の内側に。目印は、その灯の形の中心に
                    for a, P, _i in g.mesh(k):
                        if a not in ("lamp_house", "lamp_house_head", "lamp_house_tail", "glass_lamp", "glass_lamp_on"):
                            inner.append(h.inside(S.X_TIP - P[:, 0], P[:, 1], P[:, 2]).min() * 1000)
                    for q in [q for q in g.j["nodes"] if q["name"].startswith(f"Car{no}_Lamp_")]:
                        role, side = re.fullmatch(r"Car\d+_Lamp_(\w+)_([LR])", q["name"]).groups()
                        shape = "beam_bowl" if role == "beam_core" else role       # シールドビームの大きさは反射鏡で見る
                        P = np.concatenate([P for a, P, _i in g.mesh(k) if a in (shape, shape + "_on")])
                        P = P[P[:, 1] * (1 if side == "L" else -1) > 0]
                        t = q["translation"]
                        c, w = (P.min(0) + P.max(0)) / 2, np.ptp(P, 0) / 2
                        off, size = np.abs(c - [t[0], -t[2], t[1]]).max(), q["scale"][0] / w[1]
                        if off > .025 or not .8 < size < 1.5:
                            bad.append(f"目印 {q['name']} が灯の中心から {off * 1000:.0f} mm、大きさが灯の {size:.2f} 倍")
                fail += bool(bad)
                print(f"  {v} {8 * sets} 両{'（軽量版）' if x else '（詳細版）'} {'・'.join(want)}: " + ("どの端の点き方も合っている" if not bad else "違いあり"), *bad, sep="\n    " if bad else "")
    print(f"  灯の部品と外板の面の間（最小） {min(inner):.1f} mm" + ("  ← 外へ出ている" if min(inner) < 0 else ""))
    return fail + (min(inner) < 0)


def section_d(d):
    """hull の断面を引く位置。中間車は、先頭車の断面が一定になった所を使う"""
    return d if S.HEAD else np.full(np.shape(d), hull.END + 1.0)


def fitted():
    """外板に部品が重なっている所 [(d0, d1, z0, z1)]: 扉、大扉、通風口、床下の羽根、冷房・パンタグラフとケーブルの頭のくぼみ・ケーブルカバー"""
    r = [(b[0] - .12, b[1] + .12, b[2] - .12, b[3] + .12) for b, _w in S.DOORS]
    r += [(b[0] - .05, b[1] + .05, b[2] - .05, b[3] + .05) for b, *_x in S.VENTS + S.SKIRT] + [(q[0] - .05, q[1] + .05, q[2] - .05, q[3] + .05) for q in S.GRILLES]
    if S.HEAD:
        r += [(min(p[0] for p in q) - .05, max(p[0] for p in q) + .05, min(p[1] for p in q) - .05, max(p[1] for p in q) + .05) for q in S.LOUVERS]
    r += [(min(a) - .05, max(a) + .05, 4.2, 5) for a in S.ACS] + [(min(a, b) - .05, max(a, b) + .05, 3.9, 5) for a, b, _s in S.PITS]
    r += [(*sorted((f(S.E_WELL[0] - S.E_WELL[1] - .02), f(S.B_END))), 3.9, 5) for f, _s in S.WELLS]
    return r + ([(S.COVER[0] - .8, S.COVER[1] + .8, 4.1, 5)] if S.COVER else [])


def check_skin(g):
    """塗装面の三角形の重心と、hull.py の曲面との距離（部品が重なっている所を除く）"""
    h, cars, fail = hull.load(), g.cars(), 0
    for no in sorted(cars):
        S.use(no)
        out = []
        for name, m, k in cars[no]:
            for mat, P, I in g.mesh(k) if name.endswith(("_Body", "_NoseBody", "_CoverL", "_CoverR")) else ():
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


GROUPS = ("glb", "size", "side", "marks", "skin", "inside", "couple", "lights", "photo")


def run(what):
    path = lambda v, lod="": os.path.join(ROOT, "models", "e4", "game", f"e4_{v}{lod}.glb")
    if what == "glb":
        print("GLB")
        return sum([check_mesh(Glb(path(v, lod))) for v in S.VARIANTS for lod in ("", "_lod1", "_16", "_16_lod1")])
    if what == "photo":
        print("計測した曲面と写真")
        photo.report(np.array(photo.PH["solution"]))
        return 0
    if what == "marks":
        print("標記と窓")
        return sum([check_marks(Glb(path(v, lod)), v) for v in S.VARIANTS for lod in ("", "_16")])
    if what == "couple":
        print("連結と動き")
        return check_couple(path)
    if what == "lights":
        print("灯")
        return check_lights(path)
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
