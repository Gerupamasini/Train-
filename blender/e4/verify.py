"""E4 系モデルの検証（numpy / scipy だけ。bpy は使わない）。

  python3 blender/e4/verify.py

1. 書き出した GLB: 数値の異常、法線の長さ、裏返った面の割合
2. 寸法: 目標値（公表値。台車中心間と軸距は標準値）との差
3. 外板: GLB の塗装面が、写真計測で決めた曲面 (hull.py) からどれだけ離れているか
4. 室内: 内装と座席が、外板の外や台車の空間へはみ出していないか
5. 写真: 曲面・カメラと、写真で読み取った点との差（photo.py）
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
        """(メッシュ名, 材質名, 頂点, 法線, 三角形)。座標は Blender と同じ向き (x 前, y 左, z 上) に戻す"""
        back = lambda p: np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1).astype(float)
        for m in self.j["meshes"]:
            for q in m["primitives"]:
                yield (m["name"], self.j["materials"][q["material"]]["name"], back(self.acc(q["attributes"]["POSITION"])),
                       back(self.acc(q["attributes"]["NORMAL"])), self.acc(q["indices"]).astype(int).reshape(-1, 3))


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


def check_size(g):
    P = {}
    for name, mat, p, _n, _i in g.prims():
        P.setdefault(name.split("_L1")[0], []).append((mat, p))
    body = np.concatenate([p for m, p in P["Body"] if m in ("E4_white", "E4_blue", "E4_band")])
    rows = [("先端から車体後端の妻面", S.D_END * 1000, 1000 * (body[:, 0].max() - body[:, 0].min()), 6),
            ("全幅", 3380, 2000 * body[:, 1].max(), 6), ("屋根の高さ", 4485, 1000 * body[:, 2].max(), 10),
            ("台車中心間", 17500, 1000 * (S.BOGIE_D[1] - S.BOGIE_D[0]), 25), ("軸距", 2500, 1000 * S.WHEELBASE, 1), ("軌間", 1435, 1000 * S.GAUGE, 1)]
    fail = False
    for n, a, b, tol in rows:
        fail |= abs(a - b) > tol
        print(f"  {n:14s} 目標 {a:7.0f}  モデル {b:8.1f}  差 {b - a:+6.1f} mm")
    return fail


def check_skin(g):
    """塗装面の三角形の重心と、hull.py の曲面との距離"""
    h, out = hull.load(), []
    for name, mat, P, _N, I in g.prims():
        if name.startswith("Body") and mat in ("E4_white", "E4_blue", "E4_band"):
            c = P[I].mean(1)
            a = np.linalg.norm(np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]), axis=1)
            d = S.X_TIP - c[:, 0]
            k = (d > .02) & (d < 11) & ((d < 7.7) | (d > 9.9))       # 扉のまわりを除く
            out.append(np.stack([h.inside(d[k], c[k, 1], c[k, 2]) * 1000, a[k]], 1))
    v, a = np.concatenate(out).T
    on = np.abs(v) < 6
    o = np.argsort(np.abs(v[on]))
    w = np.cumsum(a[on][o]) / a[on].sum()
    p99 = np.abs(v[on])[o][np.searchsorted(w, .99)]
    print(f"  先頭 11 m の塗装面（扉のまわりを除く）: 面積の {a[on].sum() / a.sum() * 100:.1f} % が外板の面、その 99 % が曲面から {p99:.2f} mm 以内、最も外へ出た点 {max(-v.min(), 0):.2f} mm")
    return p99 > 1.5


def check_interior(g):
    """内装と座席の三角形を細かく刻んだ点が、外板の内側で、台車の空間の外にあるか"""
    h, pts = hull.load(), []
    prims = {}
    for name, _mat, P, _N, I in g.prims():
        prims.setdefault(name, []).append((P, I))
    w = np.array([(i, j, 12 - i - j) for i in range(13) for j in range(13 - i)]) / 12
    for n in g.j["nodes"]:
        if "mesh" in n and n["name"].startswith(("Interior", "Seat")):
            assert not set(n) & {"rotation", "scale", "matrix"}, n["name"]
            t = n.get("translation", (0, 0, 0))
            for P, I in prims[g.j["meshes"][n["mesh"]]["name"]]:
                P = P + [t[0], -t[2], t[1]]
                size = np.ptp(P[I], axis=1).max(1)
                pts += [P, (w @ P[I[size > .15]]).reshape(-1, 3)]
    p = np.concatenate(pts)
    d = S.X_TIP - p[:, 0]
    out = -h.inside(d, p[:, 1], p[:, 2]).min() * 1000
    well = np.zeros(len(p), bool)
    for a in (S.ARCH_F, S.ARCH_R):
        well |= (d > a[0][0]) & (d < a[-1][0]) & (p[:, 2] < 1.14)
    print(f"  調べた点 {len(p)}  外板の外へ {max(out, 0):.1f} mm  台車の空間の中 {int(well.sum())} 点" + (f"（d {d[well].min():.2f}〜{d[well].max():.2f} m）" if well.any() else ""))
    return out > 0 or well.any()


if __name__ == "__main__":
    fail = 0
    print("GLB")
    for v in S.VARIANTS:
        for lod in ("", "_lod1"):
            G = Glb(os.path.join(ROOT, "models", "e4", "game", f"e4_{v}{lod}.glb"))
            fail += check_mesh(G)
            if v == "toki" and not lod:
                first = G
    print("寸法")
    fail += check_size(first)
    print("外板と計測した曲面")
    fail += check_skin(first)
    print("室内")
    fail += check_interior(first)
    print("計測した曲面と写真")
    photo.report(np.array(photo.PH["solution"]))
    print("問題なし" if not fail else f"問題 {fail} 件")
    sys.exit(1 if fail else 0)
