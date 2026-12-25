"""N700A モデルの検証（numpy / scipy だけ。bpy は使わない）。

  python3 blender/n700a/verify.py

1. 書き出した GLB: 数値の異常、法線の長さ、裏返った面の割合
2. 寸法: 公表値との差
3. 外板: GLB の塗装面が、写真計測で決めた曲面 (hull.py) からどれだけ離れているか
4. 面の質: 先頭部の法線と、隣り合う三角形の折れ角
5. 室内: 内装と座席が、外板の外や台車の空間へはみ出していないか
6. 写真: 曲面・カメラと、写真で読み取った点との差（photo.py）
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
PAINT = ("N700A_white", "N700A_blue", "N700A_grey")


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


def painted(g):
    """外板の塗装面: [(頂点, 三角形)]"""
    return [(P, I) for _, name, mat, P, _N, I in g.prims() if name.startswith("Body") and mat in PAINT]


def axles(g):
    """輪軸の d（前から順）と、踏面の直径 [mm]。GLB の輪軸のメッシュから測る"""
    P = np.concatenate([p for _, name, _m, p, _n, _i in g.prims() if name.startswith("Wheelset")])
    tread = P[abs(abs(P[:, 1]) - .75) < .005]                                   # 車輪径を測る基準の円（中心から 750 mm。踏面は外へ向かって細くなる）
    pos = []

    def walk(i, off):
        n = g.j["nodes"][i]
        t = off + np.array(n.get("translation", (0, 0, 0)))
        if "mesh" in n and g.j["meshes"][n["mesh"]]["name"].startswith("Wheelset"):
            pos.append(S.X_TIP - t[0])
        for c in n.get("children", []):
            walk(c, t)
    for i in g.j["scenes"][0]["nodes"]:
        walk(i, np.zeros(3))
    return np.sort(pos), 2000 * np.hypot(tread[:, 0], tread[:, 2]).max()


def check_size(g):
    body = np.concatenate([P for P, _ in painted(g)])
    d = S.X_TIP - body[:, 0]
    ax, rim = axles(g)
    rows = [("全長（先端〜連結面）", 27350, 1000 * (S.LENGTH - S.X_TIP + body[:, 0].max()), 6), ("全幅（車体）", 3360, 2000 * body[:, 1].max(), 6),
            ("車体高（先頭側、屋根の中心）", 3500, 1000 * body[(d > 11) & (d < 21), 2].max(), 8), ("車体高（連結面側）", 3600, 1000 * body[d > 24, 2].max(), 8),
            ("台車中心間", 17500, 500 * (ax[2] + ax[3] - ax[0] - ax[1]), 25), ("固定軸距（前）", 2500, 1000 * (ax[1] - ax[0]), 2), ("固定軸距（後）", 2500, 1000 * (ax[3] - ax[2]), 2), ("車輪径", 860, rim, 1)]
    fail = False
    for n, a, b, tol in rows:
        fail |= abs(a - b) > tol
        print(f"  {n:16s} 公表 {a:6.0f}  モデル {b:8.1f}  差 {b - a:+6.1f} mm")
    return fail


def check_skin(g):
    """塗装面の三角形の重心と、hull.py の曲面との距離"""
    h, out = hull.load(), []
    for P, I in painted(g):
        c = P[I].mean(1)
        a = np.linalg.norm(np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]), axis=1)
        d = S.X_TIP - c[:, 0]
        k = d > .02
        e = 1e-3
        X = np.stack([d[k], abs(c[k, 1]), c[k, 2]], 1)
        G = np.linalg.norm(np.stack([h.inside(*(X + v * e).T) - h.inside(*(X - v * e).T) for v in np.eye(3)], 1) / (2 * e), axis=1)
        out.append(np.stack([h.inside(*X.T) / np.clip(G, .3, 5) * 1000, a[k]], 1))
    v, a = np.concatenate(out).T
    on = np.abs(v) < 8                                                         # 奥まった扉の板を除く
    o = np.argsort(np.abs(v[on]))
    w = np.cumsum(a[on][o]) / a[on].sum()
    p99 = np.abs(v[on])[o][np.searchsorted(w, .99)]
    print(f"  塗装面: 面積の {a[on].sum() / a.sum() * 100:.1f} % が外板の面、その 99 % が曲面から {p99:.2f} mm 以内、最も外へ出た点 {max(-v.min(), 0):.2f} mm")
    return p99 > 2


def check_smooth(g):
    """先頭部の面の質。塗装面の頂点の法線を曲面の式の法線と比べ、隣り合う三角形の折れ角が、曲面の曲がり方から外れていないかを見る"""
    h, ang, fold = hull.load(), [], []
    for _, name, mat, P, N, I in g.prims():
        if not name.startswith("Body") or mat not in PAINT:
            continue
        d = S.X_TIP - P[:, 0]
        X = np.stack([d, abs(P[:, 1]), P[:, 2]], 1)
        k = (d > .05) & (d < 9.0) & (X[:, 1] > .06)
        k[k] = abs(h.inside(*X[k].T)) < .003
        e = 5e-4
        G = np.stack([h.inside(*(X[k] + v * e).T) - h.inside(*(X[k] - v * e).T) for v in np.eye(3)], 1)
        n = np.stack([G[:, 0], -G[:, 1] * np.sign(P[k, 1]), -G[:, 2]], 1)
        n /= np.linalg.norm(n, axis=1)[:, None]
        ang.append(np.degrees(np.arccos(np.clip((n * N[k]).sum(1), -1, 1))))
        # 辺をはさむ 2 つの三角形の折れ角
        Q = np.unique(np.round(P, 5), axis=0, return_inverse=True)[1].ravel()[I]
        c = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]])
        a = np.linalg.norm(c, axis=1)
        ok = (a > 2e-5) & k[I].all(1)
        c, Q = c[ok] / a[ok, None], Q[ok]
        E = np.sort(np.concatenate([Q[:, [0, 1]], Q[:, [1, 2]], Q[:, [2, 0]]]), axis=1)
        t = np.tile(np.arange(len(Q)), 3)
        o = np.lexsort((E[:, 1], E[:, 0]))
        E, t = E[o], t[o]
        s = (E[1:] == E[:-1]).all(1)
        fold.append(np.degrees(np.arccos(np.clip((c[t[1:][s]] * c[t[:-1][s]]).sum(1), -1, 1))))
    a, f = np.concatenate(ang), np.concatenate(fold)
    print(f"  先頭部: 法線と曲面の式の差 99 % が {np.percentile(a, 99):.2f}° 以内（{len(a)} 点）、隣の三角形との折れ角 中央値 {np.median(f):.2f}°、99 % が {np.percentile(f, 99):.2f}° 以内")
    return np.percentile(a, 99) > .5 or np.percentile(f, 99) > 9                # 9° = 半径 10 cm の谷で、面と曲面の差が 0.3 mm になる角度


def check_interior(g):
    """内装と座席の三角形を細かく刻んだ点が、外板の内側で、台車の空間の外にあるか"""
    h, pts, prims = hull.load(skirt=False), [], {}
    for i, _name, _mat, P, _N, I in g.prims():
        prims.setdefault(i, []).append((P, I))
    w = np.array([(i, j, 12 - i - j) for i in range(13) for j in range(13 - i)]) / 12
    for n in g.j["nodes"]:
        if "mesh" in n and n["name"].startswith(("Interior", "Seat")):
            assert not set(n) & {"rotation", "scale", "matrix"}, n["name"]
            t = n.get("translation", (0, 0, 0))
            for P, I in prims[n["mesh"]]:
                P = P + [t[0], -t[2], t[1]]
                size = np.ptp(P[I], axis=1).max(1)
                pts += [P, (w @ P[I[size > .15]]).reshape(-1, 3)]
    p = np.concatenate(pts)
    d = S.X_TIP - p[:, 0]
    out = -h.inside(d, p[:, 1], p[:, 2]).min() * 1000
    well = np.zeros(len(p), bool)
    for c in S.BOGIE_D:                                                         # 車輪と台車枠が入る箱（軸距 + 車輪径、レールから 0.95 m）
        well |= (abs(d - c) < S.WHEELBASE / 2 + S.WHEEL_R) & (p[:, 2] < .95)
    print(f"  調べた点 {len(p)}  外板の外へ {max(out, 0):.1f} mm  台車の空間の中 {int(well.sum())} 点" + (f"（d {d[well].min():.2f}〜{d[well].max():.2f} m、z {p[well, 2].min():.2f}〜 m）" if well.any() else ""))
    return out > 0 or well.any()


if __name__ == "__main__":
    fail, G = 0, {}
    print("GLB")
    for v in S.VARIANTS:
        for lod in ("", "_lod1"):
            G[v + lod] = Glb(os.path.join(ROOT, "models", "n700a", "game", f"n700a_{v}{lod}.glb"))
            fail += check_mesh(G[v + lod])
    for v in S.VARIANTS:
        print("寸法", v)
        fail += check_size(G[v])
        print("外板と計測した曲面", v)
        fail += check_skin(G[v])
        print("面の質", v)
        fail += check_smooth(G[v])
        print("室内", v)
        fail += check_interior(G[v])
    print("計測した曲面と写真")
    photo.report(np.array(photo.PH["solution"]))
    print("問題なし" if not fail else f"問題 {fail} 件")
    sys.exit(1 if fail else 0)
