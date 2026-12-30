"""E5 系・E6 系モデルの検証（numpy / scipy だけ。bpy は使わない）。

  python3 blender/e5/verify.py      （E6 系は blender/e6/verify.py）

1. 書き出した GLB: 数値の異常、法線の長さ、裏返った面の割合
2. 編成: 両数・全長・車両の並びと間隔・席数。各車両の幅・高さ・台車の位置と車輪径を、公表値と比べる
3. 外板: 塗装面が、写真計測で決めた曲面 (hull.py) からどれだけ離れているか（先頭車は全体、中間車は断面）
4. 塗り分け: 境目の線が、計測した高さから動いていないか（軽量版も）
5. 屋根上の機器: パンタグラフの号車と、すり板・防音板の高さ
6. 室内: 内装と座席が、外板の外や台車の空間へはみ出していないか（全車両）
7. 写真: 曲面・カメラと、写真で読み取った点との差（photo.py）
問題があれば終了コード 1 を返す。
"""
import json
import os
import struct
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
PAINT = tuple(S.NAME + "_" + k for k in S.PAINTS)


class Glb:
    def __init__(self, path):
        b = open(path, "rb").read()
        n = struct.unpack("<I", b[12:16])[0]
        self.j, self.data, self.path, self.size = json.loads(b[20:20 + n]), b[28 + n:], path, len(b)

    def acc(self, i):
        a = self.j["accessors"][i]
        v = self.j["bufferViews"][a["bufferView"]]
        k = DIM[a["type"]]
        r = np.frombuffer(self.data, DT[a["componentType"]], a["count"] * k, v.get("byteOffset", 0) + a.get("byteOffset", 0))
        return r.reshape(-1, k) if k > 1 else r

    def prims(self):
        """(メッシュ番号, メッシュ名, 材質名, 頂点, 法線, 三角形)。座標は Blender と同じ向き (x 前, y 左, z 上) に戻す"""
        back = lambda p: np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1).astype(float)
        for i, m in enumerate(self.j["meshes"]):
            for q in m["primitives"]:
                yield (i, m["name"], self.j["materials"][q["material"]]["name"], back(self.acc(q["attributes"]["POSITION"])),
                       back(self.acc(q["attributes"]["NORMAL"])), self.acc(q["indices"]).astype(int).reshape(-1, 3))


def check_mesh(g):
    bad, tris, flipped, total = [], 0, 0, 0
    for _, name, _mat, P, N, I in g.prims():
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
    print(f"  {os.path.basename(g.path):22s} {g.size / 1e6:5.2f} MB  {tris:7d} 三角形  {len(g.j['materials'])} 材質  {len(g.j.get('images', []))} 画像  裏返り {share * 100:.2f} %", *bad)
    return bool(bad) or share > .01


TO_BL = np.array([[1.0, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]])             # glTF の軸 → Blender の軸


def matrix(n):
    if "matrix" in n:
        return np.array(n["matrix"], float).reshape(4, 4).T
    x, y, z, w = n.get("rotation", (0, 0, 0, 1))
    M = np.eye(4)
    M[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                          [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * np.array(n.get("scale", (1, 1, 1)))
    M[:3, 3] = n.get("translation", (0, 0, 0))
    return M


class Train:
    """GLB の中の車両: cars[号車] = (置き方, [(部品名, メッシュ番号, 車両の座標への行列)])。座標は Blender の向き"""

    def __init__(self, g):
        self.g, self.prims, self.cars = g, {}, {}
        for i, _n, mat, P, _N, I in g.prims():
            self.prims.setdefault(i, []).append((mat, P, I))
        nodes = g.j["nodes"]
        conv = lambda n: TO_BL @ matrix(n) @ TO_BL.T
        root = next(n for n in nodes if n["name"].startswith(S.NAME + "_"))
        for c in root["children"]:
            parts = []

            def walk(i, M):
                n = nodes[i]
                M = M @ conv(n)
                if "mesh" in n:
                    parts.append((n["name"], n["mesh"], M))
                for k in n.get("children", []):
                    walk(k, M)
            for k in nodes[c].get("children", []):
                walk(k, np.eye(4))
            self.cars[int(nodes[c]["name"][3:].split("_")[0])] = (conv(nodes[c]), parts, nodes[c]["name"])

    def mesh_name(self, i):
        return self.g.j["meshes"][i]["name"]

    def points(self, i, M):
        return [(mat, P @ M[:3, :3].T + M[:3, 3], I) for mat, P, I in self.prims[i]]


def tread(prims):
    """車輪径 [mm]。踏面と、測る基準の円（中心から 750 mm。踏面は外へ向かって細くなる）の交わりから求める"""
    r = 0.0
    for _m, P, I in prims:
        for a, b in ((0, 1), (1, 2), (2, 0)):
            p, q = P[I[:, a]], P[I[:, b]]
            for y in (-.75, .75):
                k = (p[:, 1] - y) * (q[:, 1] - y) < 0
                f = ((y - p[k, 1]) / (q[k, 1] - p[k, 1]))[:, None]
                x = p[k] + (q[k] - p[k]) * f
                r = max(r, np.hypot(x[:, 0], x[:, 2]).max(initial=0))
    return 2000 * r


def seat_count(name):
    """座席のメッシュの名前 (interior.seat_rows) から、1 列の席数"""
    base, _, cut = name.partition("_")
    k = {"Seats": "ord", "Green": "green", "Gran": "gran"}.get(base)
    return sum(S.SEATS[k]) - int(cut or 0) if k else 0


def check_train(t, v):
    """編成の両数、並び、全長、席数、各車両の寸法"""
    fail, cars, edge = len(t.cars) != len(S.CARS[v]), S.CARS[v], []
    print(f"  {len(t.cars)} 両: " + " ".join(t.cars[n][2].split("_", 1)[1].replace("_", "-") for n in sorted(t.cars)))
    worst = {}
    for no in sorted(t.cars):
        S.use(no, v)
        A, parts, name = t.cars[no]
        fail |= name != f"Car{no}_{S.CAR['form'].replace('-', '_')}"
        seats = sum(seat_count(t.mesh_name(i)) for _n, i, _M in parts)
        if any(n.startswith(f"Car{no}_Interior") for n, _i, _M in parts) and seats != S.CAR["seats"]:
            fail = True
            print(f"  {no} 号車: 席数 {seats}（公表 {S.CAR['seats']}）")
        P = np.concatenate([p for n, i, M in parts if n == f"Car{no}_Body" for mat, p, _I in t.points(i, M) if mat in PAINT])
        ax = np.sort([S.X_TIP - M[0, 3] for n, _i, M in parts if "Wheelset" in n])
        d = S.X_TIP - P[:, 0]
        front = 0.0 if S.HEAD else S.END_GAP                                        # 車体の端。連結面はその .25 m 先
        rows = [("車体の長さ", 1000 * (S.LENGTH - S.END_GAP - front), 1000 * (d.max() - d.min()), 6), ("全幅", 1000 * S.WIDTH, 2000 * P[:, 1].max(), 8), ("全幅（右）", 1000 * S.WIDTH, -2000 * P[:, 1].min(), 8),
                ("全高", 1000 * S.HEIGHT, 1000 * P[(d > 5), 2].max(), 8)]
        if len(ax):
            rows += [("台車中心間", 1000 * S.BOGIE_CC, 500 * (ax[2] + ax[3] - ax[0] - ax[1]), 55), ("固定軸距", 2500, 1000 * (ax[1] - ax[0]), 2), ("固定軸距（後）", 2500, 1000 * (ax[3] - ax[2]), 2),
                     ("車輪径", 860, tread([q for i in {i for n, i, _M in parts if "Wheelset" in n} for q in t.prims[i]]), 3)]
        for n, a, b, tol in rows:
            if abs(b - a) > tol:
                fail = True
                print(f"  {no} 号車 {n}: 基準 {a:.0f}  モデル {b:.1f}")
            if abs(b - a) >= abs(worst.get(n, (0, 0))[0]):
                worst[n] = (b - a, no)
        edge.append((A[0, 3] + S.LENGTH / 2, A[0, 3] - S.LENGTH / 2))
        fail |= bool((A[0, 0] < 0) != (S.HEAD and not S.FIRST))
    joint = max(abs(a[1] - b[0]) for a, b in zip(edge[:-1], edge[1:])) * 1000
    want = 2 * S.HEAD_LEN + (len(cars) - 2) * S.CAR_LEN
    pts = np.concatenate([p @ t.cars[no][0][:3, :3].T + t.cars[no][0][:3, 3] for no in (min(cars), max(cars)) for n, i, M in t.cars[no][1] if n.endswith("_Body") for _m, p, _I in t.points(i, M)])
    total = np.ptp(pts[:, 0])
    print(f"  全長 {total:.3f} m（公表 {want:.1f} m）  車両の間のすき間・重なり {joint:.1f} mm  席数 {sum(c['seats'] for c in cars.values())}")
    print("  公表値との差が最も大きい車両: " + "、".join(f"{n} {a:+.1f} mm（{no} 号車）" for n, (a, no) in worst.items()))
    return fail or joint > 1 or abs(total - want) > .01


def check_skin(t, v):
    """塗装面の三角形の重心と、hull.py の曲面との距離。同じ形の車体は 1 度だけ調べる"""
    h, fail, seen = hull.load(), False, set()
    for no in sorted(t.cars):
        S.use(no, v)
        for name, i, M in t.cars[no][1]:
            if name != f"Car{no}_Body" or i in seen:
                continue
            seen.add(i)
            out = []
            for mat, P, I in t.points(i, M):
                if mat not in PAINT:
                    continue
                c = P[I].mean(1)
                a = np.linalg.norm(np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]), axis=1)
                d = S.X_TIP - c[:, 0]
                lou = np.any([(d > a - .01) & (d < b + .01) for a, b in S.SIDES["L"]["louvers"]], axis=0) & (c[:, 2] > S.LOUVER_Z[0] - .01) & (c[:, 2] < S.LOUVER_Z[1] + .01)
                k = (d > .02) & ~lou                                                # 吸気口の羽根を除く
                e = 1e-3
                X = np.stack([d[k] if S.HEAD else d[k] * 0 + h.end, abs(c[k, 1]), c[k, 2]], 1)
                G = np.linalg.norm(np.stack([h.inside(*(X + w * e).T) - h.inside(*(X - w * e).T) for w in np.eye(3)], 1) / (2 * e), axis=1)
                out.append(np.stack([h.inside(*X.T) / np.clip(G, .3, 5) * 1000, a[k]], 1))
            q, a = np.concatenate(out).T
            on = np.abs(q) < 8                                                      # 奥まった扉の板を除く
            o = np.argsort(np.abs(q[on]))
            p99 = np.abs(q[on])[o][np.searchsorted(np.cumsum(a[on][o]) / a[on].sum(), .99)]
            print(f"  {t.mesh_name(i):14s} 面積の {a[on].sum() / a.sum() * 100:.1f} % が外板の面、その 99 % が曲面から {p99:.2f} mm 以内、最も外へ出た点 {max(-q.min(), 0):.2f} mm")
            fail |= p99 > 2
    return fail


def check_interior(t, v):
    """内装と座席の三角形を細かく刻んだ点が、外板の内側で、台車の空間の外にあるか"""
    h, bad, total = hull.load(), False, 0
    w = np.array([(i, j, 12 - i - j) for i in range(13) for j in range(13 - i)]) / 12
    cache, worst = {}, -1e9
    for no in sorted(t.cars):
        S.use(no, v)
        pts = []
        for name, i, M in t.cars[no][1]:
            if "_Interior" in name or "_Seats" in name:
                if i not in cache:
                    q = []
                    for _m, P, I in t.prims[i]:
                        size = np.ptp(P[I], axis=1).max(1)
                        q += [P, (w @ P[I[size > .15]]).reshape(-1, 3)]
                    cache[i] = np.unique(np.round(np.concatenate(q), 3), axis=0)
                pts.append(cache[i] @ M[:3, :3].T + M[:3, 3])
        p = np.concatenate(pts)
        d = S.X_TIP - p[:, 0]
        out = -h.inside(d if S.HEAD else d * 0 + h.end, p[:, 1], p[:, 2]).min() * 1000
        over = max(S.D0 - d.min(), d.max() - S.D_END) * 1000
        well = np.zeros(len(p), bool)
        for c in S.BOGIE_D:                                                         # 車輪と台車枠が入る箱（軸距 + 車輪径、レールから 0.95 m）
            well |= (abs(d - c) < S.WHEELBASE / 2 + S.WHEEL_R) & (p[:, 2] < .95)
        total += len(p)
        worst = max(worst, out)
        if out > 0 or over > 0 or well.any():
            bad = True
            print(f"  {no} 号車: 外板の外へ {out:.1f} mm、車端の外へ {over:.1f} mm、台車の空間の中 {int(well.sum())} 点")
    print(f"  調べた点 {total}  外板からの余裕の最小 {-worst:.1f} mm")
    return bad


def check_roof(t, v):
    """屋根上の機器: 号車、すり板の高さ、防音板の高さ"""
    P = {}
    for no, (A, parts, _n) in t.cars.items():
        for name, i, M in parts:
            k = name.split("_", 1)[1]
            if k in ("Pantograph", "NoisePanels"):
                P.setdefault(k, {})[no] = np.concatenate([p for _m, p, _I in t.points(i, A @ M)])
    top = lambda k: {n: float(p[:, 2].max()) for n, p in P.get(k, {}).items()}
    pan, wall, want = top("Pantograph"), top("NoisePanels"), sorted(n for n, c in S.CARS[v].items() if c.get("panta"))
    print("  すり板の上面 " + "、".join(f"{n} 号車 {z:.3f} m" for n, z in pan.items()) + "  防音板の上端 " + "、".join(f"{n} 号車 {z:.3f} m" for n, z in wall.items()))
    ok = sorted(pan) == sorted(wall) == want and all(abs(z - S.PANEL["z"]) < .01 for z in wall.values()) and all((abs(z - S.Z_BOW) < .02) if n in S.RAISED else z < S.PANEL["z"] for n, z in pan.items())
    return not ok


def check_paint(t, v):
    """塗り分けの境目: 違う色の塗装が接する頂点が、決めた線 (spec.borders) の上にあるか。先頭部は高さか角度で比べる"""
    worst, n, hidden, h = (0.0, ""), 0, 0, hull.load()
    for no, (_A, parts, _n) in t.cars.items():
        S.use(no, v)
        lines = [np.array([(p[0], np.nan if p[1] is None else p[1], p[2]) for p in q]) for q in S.borders().values()]
        for name, i, M in parts:
            if not name.endswith("_Body"):
                continue
            seen = {}
            for m, P, I in t.points(i, M):
                if m in PAINT:
                    for q in np.unique(np.round(P[np.unique(I)], 4), axis=0):
                        seen.setdefault(tuple(q), set()).add(m)
            p = np.array([q for q, m in seen.items() if len(m) > 1])
            if not len(p):
                continue
            d = S.X_TIP - p[:, 0]
            cz = h.centre(np.clip(d, 0, h.end))
            r = np.hypot(p[:, 1], p[:, 2] - cz)

            def off(q):
                z = np.interp(d, q[:, 0], q[:, 2])
                if np.isnan(q[0, 1]):
                    return abs(p[:, 2] - z)
                return r * abs(np.arctan2(abs(p[:, 1]), p[:, 2] - cz) - np.arctan2(np.interp(d, q[:, 0], q[:, 1]), z - cz))       # |y| も決めた線は、断面の中心から見た角度で比べる
            e = np.min([np.where((d >= q[0, 0] - 1e-3) & (d <= q[-1, 0] + 1e-3), off(q), 9.0) for q in lines], axis=0)
            on = (e < .04) & (d > .3) & ((abs(d - S.BAND_D) > .06) | (not S.HEAD))       # 帯の始まりの縦の線を除く
            n, hidden = n + int(on.sum()), hidden + int((~on).sum())
            if on.any() and e[on].max() * 1000 > worst[0]:
                worst = (float(e[on].max()) * 1000, name)
    print(f"  色の境目の点 {n} 個、決めた高さとの差の最大 {worst[0]:.1f} mm（{worst[1]}）。帯の始まりなどの点 {hidden} 個は対象外")
    return n == 0 or worst[0] > 8


def main(argv=()):
    fail, G = 0, {}
    out = os.environ.get("E5_OUT", os.path.join(ROOT, "models", S.ID))
    print("GLB")
    for v in S.VARIANTS:
        for lod in ("", "_lod1"):
            G[v + lod] = Glb(os.path.join(out, "game", f"{S.ID}_{v}{lod}.glb"))
            fail += check_mesh(G[v + lod])
    for v in S.VARIANTS:
        t = Train(G[v])
        for title, f in (("編成", check_train), ("外板と計測した曲面", check_skin), ("塗り分け", check_paint), ("屋根上の機器", check_roof), ("室内", check_interior)):
            print(title, v)
            fail += bool(f(t, v))
        print("軽量版の編成", v)
        light = Train(G[v + "_lod1"])
        fail += bool(check_train(light, v)) + bool(check_paint(light, v))
    print("計測した曲面と写真")
    rows = photo.main([], os.path.dirname(os.path.abspath(S.__file__)))
    fail += any(r["S"] / m > .06 for r, m in rows.values())                     # 輪郭の差の二乗平均が 6 cm 以内
    print("問題なし" if not fail else f"問題 {fail} 件")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
