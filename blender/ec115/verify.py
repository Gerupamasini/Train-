"""115 系の検証（numpy だけ。bpy は使わない）。

  python3 blender/ec115/verify.py            書き出した GLB をすべて調べる

glb     数値の異常、法線の長さ、裏返った面の割合、画像の抜け
size    諸元との差（編成の長さ、車体の幅と高さ、軌間、台車中心間、軸距、車輪径）と座席の数
side    扉・窓・行先表示が、決めた側の決めた位置にあるか
inside  客室と座席が、外板の外へはみ出していないか
問題があれば終了コード 1 を返す。
"""
import json
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
ROOT = os.path.dirname(os.path.dirname(HERE))

import shell as H       # noqa: E402
import spec as S        # noqa: E402

DT = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}
DIM = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
C = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])       # glTF → Blender の向き
SH = H.Shell(True)
PAINT = set().union(*(c for c in S.COLORS.values()))


class Glb:
    def __init__(self, path):
        b = open(path, "rb").read()
        n = struct.unpack("<I", b[12:16])[0]
        self.j, self.data, self.path, self.size = json.loads(b[20:20 + n]), b[28 + n:], path, len(b)
        self.cache = {}

    def acc(self, i):
        a = self.j["accessors"][i]
        v = self.j["bufferViews"][a["bufferView"]]
        k = DIM[a["type"]]
        r = np.frombuffer(self.data, DT[a["componentType"]], a["count"] * k, v.get("byteOffset", 0) + a.get("byteOffset", 0))
        return r.reshape(-1, k) if k > 1 else r

    def mesh(self, k):
        """[(材質の役割, 頂点, 法線, 三角形)]。座標は Blender と同じ向き"""
        if k not in self.cache:
            back = lambda p: np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1).astype(float)
            self.cache[k] = [(self.j["materials"][q["material"]]["name"].replace("EC115_", ""), back(self.acc(q["attributes"]["POSITION"])), back(self.acc(q["attributes"]["NORMAL"])),
                              self.acc(q["indices"]).astype(int).reshape(-1, 3)) for q in self.j["meshes"][k]["primitives"]]
        return self.cache[k]

    def cars(self):
        """[(車両の行列, {部品名: (車両の座標への行列, メッシュの番号)})]。クモハ・モハ・クハの順"""
        J = self.j["nodes"]

        def local(n):
            m = np.eye(4)
            x, y, z, w = n.get("rotation", (0, 0, 0, 1))
            m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * np.array(n.get("scale", (1, 1, 1)))
            m[:3, 3] = n.get("translation", (0, 0, 0))
            return C @ m @ C.T
        out = []
        for i in (1, 2, 3):
            n = next(q for q in J if q["name"].startswith(f"Car{i}_"))
            out.append((local(n), {J[c]["name"].split("_", 1)[1]: (local(J[c]), J[c]["mesh"]) for c in n["children"]}))
        return out


move = lambda m, P: P @ m[:3, :3].T + m[:3, 3]


def check_mesh(g):
    bad, tris, flipped, total = [], 0, 0, 0
    for k, m in enumerate(g.j["meshes"]):
        for _mat, P, N, I in g.mesh(k):
            if not (np.isfinite(P).all() and np.isfinite(N).all()):
                bad.append(m["name"] + ": 有限でない値")
            if np.abs(np.linalg.norm(N, axis=1) - 1).max() > .02:
                bad.append(m["name"] + ": 法線の長さ")
            e = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]])
            a = np.linalg.norm(e, axis=1)
            ok = a > 1e-7
            flipped += int((np.einsum("ij,ij->i", e[ok] / a[ok, None], N[I[ok]].mean(1)) < -.2).sum())
            total += int(ok.sum())
            tris += len(I)
    share = flipped / total
    want = 4 if "_lod1" in g.path else 7                     # 軽量版は、車内のモケット・計器・広告の画像を持たない
    n = len(g.j.get("images", []))
    if n != want:
        bad.append(f"画像が {n} 枚（{want} 枚のはず）")
    print(f"  {os.path.basename(g.path):30s} {g.size / 1e6:5.2f} MB  {tris:7d} 三角形  {len(g.j['materials'])} 材質  {n} 画像  裏返り {share * 100:.2f} %", *bad)
    return bool(bad) or share > .01


def row(n, a, b, tol, unit="mm"):
    ok = abs(a - b) <= tol
    print(f"  {n:24s} 目標 {a:8.0f}  モデル {b:9.1f}  差 {b - a:+6.1f} {unit}{'' if ok else '  ← 許容差の外'}")
    return not ok


def check_size(g):
    cars, fail = g.cars(), 0
    x = [m[0, 3] for m, _p in cars]
    fail += row("編成の長さ（連結面間）", 60000, 1000 * (x[0] - x[2] + S.LENGTH), 1)
    fail += row("車両の間隔", 20000, 1000 * (x[0] - x[1]), 1)
    wide, top, seats = 0, 0, 0
    for (_m, parts), car in zip(cars, S.CARS):
        for name, (m, k) in parts.items():
            for mat, P, _n, _i in g.mesh(k):
                Q = move(m, P)
                if name == "Body" and mat in PAINT and car == "M":        # 出っ張ったルーバーのない車両で測る
                    near = np.abs(Q[:, 0]) < 9
                    wide = max(wide, np.ptp(Q[near][:, 1]) if near.any() else 0)
                if name == "Body" and mat == "roof":
                    top = max(top, Q[:, 2].max())
            if name.startswith("Seat"):
                kind = g.j["meshes"][k]["name"]
                seats += {"Seat_double": 4, "Seat_single": 2, "Seat_single_mirror": 2}.get(kind, 2 if "2" in kind else 3 if "3" in kind else 5)
    fail += row("車体の幅", 2900, 1000 * wide, 12)
    fail += row("車体の高さ（屋根）", 3654, 1000 * top, 3)
    for i, (label, r) in enumerate((("電動車", .910), ("電動車", .910), ("制御車", .860))):
        p = cars[i][1]
        w = {n: v for n, v in p.items() if n.startswith("Wheelset")}
        cx = sorted(v[0][0, 3] for v in w.values())
        P = np.vstack([q[1] for q in g.mesh(next(iter(w.values()))[1]) if q[0] == "wheel"])
        tread = 2 * (next(iter(w.values()))[0][2, 3])
        back = 2 * np.abs(P[np.hypot(P[:, 0], P[:, 2]) > .8 * r / 2][:, 1]).min()      # 車輪のボスを除く
        if i in (0, 2):
            fail += row(f"車輪径（{label}）", 1000 * r, 1000 * tread, 1)
            fail += row("車輪の内面の間隔", 990, 1000 * back, 6)
            fail += row("軸距", 2100, 1000 * (cx[1] - cx[0]), 1)
            fail += row("台車中心間", 14000, 1000 * (cx[2] + cx[3] - cx[0] - cx[1]) / 2, 1)
        fail += 0 if abs(P[:, 2].min() + tread / 2) < .04 else row("フランジの下端", 0, 1000 * (P[:, 2].min() + tread / 2), 40)
    fail += row("座席の数（3 両）", 62 + 68 + 62, seats, 14, "席")
    return fail


def check_side(g):
    """外板の材質ごとの三角形の中心から、窓・扉の位置を調べ直す"""
    fail = 0
    for (_m, parts), car in zip(g.cars(), S.CARS):
        m, k = parts["Glass" if "Glass" in parts else "Body"]
        gl = [(mat, move(m, P)[I].mean(1)) for mat, P, _n, I in g.mesh(k)]
        dm, dk = parts["Body"]
        de = [move(dm, P) for mat, P, _n, I in g.mesh(dk) if mat == "dest_side"]
        for s, sg in (("L", 1), ("R", -1)):
            w = S.side(car, s)
            pts = np.vstack([c for mat, c in gl if mat in ("glass_side", "glass_dark")])
            pts = pts[(pts[:, 1] * sg > 1.3) & (pts[:, 2] > 2.0) & (pts[:, 2] < 3.2)]
            d = 10 - pts[:, 0]
            want = [(q, b / 2) for q, b in w["unit"] + w["pocket"]] + [(c + e * .325, .20) for c in S.DOORS for e in (-1, 1)]
            if w["crew"]:
                want.append((sum(w["crew"]) / 2, .17))
            if w["cabwin"]:
                want.append((sum(w["cabwin"]) / 2, .16))
            miss = [round(q, 2) for q, h in want if not (np.abs(d - q) < h).any()]
            side = d > (1.0 if car != "M" else 0)
            stray = d[side][~np.any([np.abs(d[side] - q) < h + .02 for q, h in want], 0)]
            dd = np.vstack(de)
            dd = 10 - dd[dd[:, 1] * sg > 0][:, 0]
            dd = (dd.min() + dd.max()) / 2
            if miss or len(stray) or abs(dd - w["dest"]) > .02:
                fail += 1
                print(f"  {S.FORM[car]} {s}: 窓がない位置 {miss}、余分な窓 {np.unique(stray.round(1))[:6]}、行先表示 {dd:.2f}")
    print("  窓・扉・行先表示の位置:", "問題なし" if not fail else f"{fail} か所")
    return fail


def check_inside(g):
    """内装の頂点が、外板の断面から 2 cm 以上内側にあるか"""
    fail = 0
    for (_m, parts), car in zip(g.cars(), S.CARS):
        for name, (m, k) in parts.items():
            if not name.startswith(("Interior", "Seat", "Straps", "Cab")):
                continue
            P = np.vstack([move(m, q[1]) for q in g.mesh(k)])
            z = np.clip(P[:, 2], S.Z_BOT, S.Z_TOP)
            over = np.abs(P[:, 1]) - np.array(H.half(z)) + .02
            if name.startswith("Cab"):                       # 前面の丸みの内側にあるか（高さ 1 cm ごとの平面形と比べる）
                for h in np.unique(np.round(P[P[:, 0] > 9.0][:, 2], 2)):
                    k = (np.round(P[:, 2], 2) == h) & (P[:, 0] > 9.0)
                    q = SH.base(np.linspace(0, S.U2 + .8, 300), H.v_of(min(h, S.Z_TOP - .01)))
                    over[k] = np.maximum(over[k], np.abs(P[k, 1]) - np.interp(-P[k, 0], -q[:, 0], q[:, 1], left=0) + .02)
            if over.max() > 0 or P[:, 2].max() > S.Z_TOP - .02 or np.abs(P[:, 0]).max() > 9.74 or P[:, 2].min() < S.Z_FLOOR - .02:
                fail += 1
                i = over.argmax()
                print(f"  {S.FORM[car]} {name}: はみ出し {1000 * over.max():.0f} mm (d {10 - P[i, 0]:.2f}, z {P[i, 2]:.2f})、x {P[:, 0].min():.2f}〜{P[:, 0].max():.2f}、z {P[:, 2].min():.2f}〜{P[:, 2].max():.2f}")
    print("  内装のはみ出し:", "なし" if not fail else f"{fail} 個")
    return fail


if __name__ == "__main__":
    bad = 0
    for v in S.VARIANTS:
        for lod in ("", "_lod1"):
            gl_ = Glb(os.path.join(ROOT, "models", "ec115", "game", f"ec115_{v}{lod}.glb"))
            bad += check_mesh(gl_)
            bad += check_side(gl_)
            if not lod:
                bad += check_inside(gl_)
            if v == "niigata2" and not lod:
                bad += check_size(gl_)
    print("問題なし" if not bad else f"問題 {bad} 件")
    sys.exit(1 if bad else 0)
