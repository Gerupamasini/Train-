"""1/87 印刷キットの検査。書き出した STL と kit.json だけを読む。

  python3 blender/e4/kit_verify.py                           5 つの検査を並べて走らせる（約 40 秒）
  python3 blender/e4/kit_verify.py mesh|thick|fit|move|fdm    1 つだけ

mesh   閉じた 1 つの立体か、印刷台に収まるか、組み立てた寸法が実車の 1/87 か
thick  肉厚（面の各点から内側へ、反対側の面までの距離）
fit    組み立てた位置で部品どうしがぶつからないか
move   実際に組み込めるか（窓・扉・継ぎ輪・床下を動かす）、台車がどこまで首を振れるか
fdm    FDM（0.4 mm ノズル）で、細くて消えるところと、サポートの要るところ
問題があれば終了コード 1 を返す。
"""
import json
import math
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
ROOT = os.path.dirname(os.path.dirname(HERE))
PRINT = os.path.join(ROOT, "models", "e4", "print")
BED = 180.0                                             # 小型の印刷機の台 [mm]
JOBS = ("mesh", "thick", "fit", "move", "fdm")

with open(os.path.join(PRINT, "kit.json")) as _f:
    KIT = json.load(_f)
PARTS = {r["name"]: r for r in KIT["parts"]}


def load(name):
    """(頂点, 三角形)。印刷の向きのまま"""
    with open(os.path.join(PRINT, PARTS[name]["file"]), "rb") as f:
        f.seek(80)
        n = int(np.frombuffer(f.read(4), "<u4")[0])
        r = np.frombuffer(f.read(), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")], count=n)
    P, i = np.unique(r["v"].reshape(-1, 3), axis=0, return_inverse=True)
    return P.astype(float), i.reshape(-1, 3)


def placed(name, k=0):
    """組み立てた位置の (頂点, 三角形)"""
    r = PARTS[name]
    P, T = load(name)
    P = (P - r["offset"]) @ np.array(r["rotation"])
    q = r["places"][k]
    return P @ np.array(q["rotation"]).T + q["position"], T


def instances():
    return [(n, k) for n, r in PARTS.items() if not r["test"] for k in range(r["qty"])]


# ---- mesh ----------------------------------------------------------------------
def check_mesh():
    fail = 0
    print("STL                      大きさ mm              体積 cm3  三角形   台に接する面 mm2")
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    for n, r in PARTS.items():
        P, T = load(n)
        e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
        d, c = np.unique(e, axis=0, return_counts=True)
        m = len(P)
        a, b = np.unique(d[:, 0] * m + d[:, 1]), np.unique(d[:, 1] * m + d[:, 0])
        closed = (c == 1).all() and np.array_equal(a, b)          # どの辺も、逆向きの相手がちょうど 1 つ
        k, _ = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (m, m)), False)
        v = P[T]
        vol = np.einsum("ij,ij->i", v[:, 0], np.cross(v[:, 1], v[:, 2])).sum() / 6000
        s = np.ptp(P, axis=0)
        flat = (v[..., 2] < .02).all(1)
        area = .5 * np.linalg.norm(np.cross(v[flat, 1] - v[flat, 0], v[flat, 2] - v[flat, 0]), axis=1).sum()
        bad = not closed or k != 1 or vol <= 0 or s.max() > BED or abs(P[:, 2].min()) > 1e-3
        fail += bad
        print(f"{n:20s} x{r['qty']}  {s[0]:6.1f} {s[1]:6.1f} {s[2]:6.1f}   {vol:7.2f} {len(T):8d}   {area:7.0f}" + (f"   閉じていない/分かれている ({closed}, {k})" if bad else ""))
    import spec as S
    K = 1000 / 87
    F, Rr = placed("body_front")[0], placed("body_rear")[0]
    x1 = placed("end_wall")[0][:, 0]
    rows = [("車体の長さ（妻板の外幌を除く）", S.D_END * K, F[:, 0].max() - Rr[:, 0].min(), .1),
            ("全長（連結面まで）", S.LENGTH * K, F[:, 0].max() - placed("coupler")[0][:, 0].min() - 1.1, .1),
            ("車体の幅", S.WIDTH * K, 2 * np.abs(Rr[Rr[:, 0] > Rr[:, 0].max() - .01, 1]).max(), .1),
            ("屋根の高さ", S.HEIGHT * K, F[:, 2].max(), .15),
            ("台車中心間", (S.BOGIE_D[1] - S.BOGIE_D[0]) * K, abs(PARTS["bogie_frame"]["places"][0]["position"][0] - PARTS["bogie_frame"]["places"][1]["position"][0]), .05)]
    w = [placed("wheel", k)[0] for k in range(4)]
    inner = min(p[:, 1].min() for p in w if p[:, 1].min() > 0) - max(p[:, 1].max() for p in w if p[:, 1].max() < 0)
    rows.append(("車輪の内側の間隔（軌間 16.5 mm 用）", 14.4, inner, .05))
    rows.append(("車輪の下端の高さ（レール上面 = 0、フランジ 0.8）", -.8, min(p[:, 2].min() for p in w), .05))
    print("寸法 [mm]")
    for n, a, b, tol in rows:
        fail += abs(a - b) > tol
        print(f"  {n:28s} 目標 {a:7.2f}  キット {b:7.2f}  差 {b - a:+.2f}" + ("  ← ずれ" if abs(a - b) > tol else ""))
    assert len(x1)
    return fail


# ---- bpy を使う検査 ----------------------------------------------------------------
def tree(P, T):
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    return BVHTree.FromPolygons([Vector(p) for p in P], T.tolist(), epsilon=0.0)


def moved(PT, R=None, t=(0, 0, 0), about=(0, 0, 0)):
    P, T = PT
    if R is not None:
        P = (P - about) @ np.asarray(R).T + about
    return tree(P + t, T)


# 板になっているところの肉厚の下限 [mm] と、下限より薄くてもよい面積の割合（盛り上げた細い線、通風口の段など）
LIMIT = {"body_front": (1.5, .015), "body_rear": (1.5, .01), "joiner": (1.7, .01), "chassis_front": (1.5, .01), "chassis_rear": (1.5, .01), "end_wall": (.8, .02), "bogie_frame": (1.35, .01),
         "bogie_side": (.8, .02), "gangway": (.7, .01), "coupler": (1.4, .03), "wiper": (.5, .02), "roof_ac": (.4, .01), "headlight_L": (.55, .01), "headlight_R": (.55, .01), "plow": (.75, .01)}


def check_thick():
    import bpy  # noqa: F401
    from mathutils import Vector
    fail = 0
    rng = np.random.default_rng(1)
    print("肉厚 [mm]             下限   1 % 点   5 % 点   中央    下限より薄い面積")
    for n, r in PARTS.items():
        if r["test"]:
            continue
        P, T = load(n)
        v = P[T]
        c = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
        a = np.linalg.norm(c, axis=1)
        big = a > 1e-6
        v, c, a = v[big], c[big], a[big]
        m = 12000 if n.startswith("body") else 5000
        i = rng.choice(len(a), m, p=a / a.sum())
        u = rng.random((m, 2))
        u = np.where(u.sum(1, keepdims=True) > 1, 1 - u, u)
        p = v[i, 0] + (v[i, 1] - v[i, 0]) * u[:, :1] + (v[i, 2] - v[i, 0]) * u[:, 1:]
        q = -c[i] / a[i, None]
        t = tree(P, T)
        d, par = [], []
        for s, e in zip(p + q * 1e-3, q):
            h = t.ray_cast(Vector(s), Vector(e))
            d.append(h[3] if h[0] is not None else np.nan)
            par.append(h[0] is not None and h[1].dot(Vector(e)) > .8)       # 向かい合う面がほぼ平行 = 板。くさびの縁は数えない
        d, par = np.array(d), np.array(par)
        ok = np.isfinite(d)
        d = np.where(par | ~ok, d, 99.0)
        lim, tol = LIMIT.get(n, (.7, .01))
        thin = (d[ok] < lim).mean()
        bad = thin > tol or ok.mean() < .995
        fail += bad
        print(f"{n:20s} {lim:5.2f}  {np.percentile(d[ok], 1):6.2f}  {np.percentile(d[ok], 5):6.2f}  {np.median(d[ok]):6.2f}   {thin * 100:5.2f} %" + ("  ← 薄い" if bad else ""))
        if bad:
            w = (p[ok][d[ok] < lim] - r["offset"]) @ np.array(r["rotation"])
            print("      場所の例 (組み立て位置):", np.round(w[:6], 1).tolist())
    return fail


def bbox_hit(A, B, m=0.0):
    return (A[0].min(0) - m < B[0].max(0)).all() and (B[0].min(0) - m < A[0].max(0)).all()


def check_fit():
    import bpy  # noqa: F401
    import kit_geom as G
    from lib import bl
    bl.reset_scene()
    inst = instances()
    M = {i: placed(*i) for i in inst}
    Tr = {i: tree(*M[i]) for i in inst}
    fail = n = 0
    for x, a in enumerate(inst):
        for b in inst[x + 1:]:
            if not bbox_hit(M[a], M[b]):
                continue
            n += 1
            if not Tr[a].overlap(Tr[b]):
                continue
            o = G.common(G.mesh(*M[a]), G.mesh(*M[b]))
            vol = abs(G.stats(o)[0]) * 1000
            if vol > .01:
                fail += 1
                P = G.tri_arrays(o)[0]
                print(f"  ぶつかり {a[0]} #{a[1]} と {b[0]} #{b[1]}: {vol:.2f} mm3  範囲 {np.round(P.min(0), 1)} 〜 {np.round(P.max(0), 1)}")
    print(f"組み立てた位置で近い {n} 組を調べ、ぶつかるのは {fail} 組")
    return fail


def check_move():
    import bpy  # noqa: F401
    body_ = {n: placed(n) for n in ("body_front", "body_rear")}
    T = {n: tree(*m) for n, m in body_.items()}
    fail = 0

    def slide(what, part, direction, steps, *against, label=""):
        nonlocal fail
        m = placed(part)
        d = np.asarray(direction, float) / np.linalg.norm(direction)
        hit = [s for s in steps if any(moved(m, t=d * s).overlap(a) for a in against)]
        fail += bool(hit)
        print(f"  {what:34s}" + ("通る" if not hit else f"ぶつかる（{hit} mm 動かしたところ）"))
    st = (.05, .3, .6, 1, 1.5, 2, 2.5, 3, 4, 5)             # 0 は fit で調べる（のりしろの面どうしは接している）
    print("組み込み（組み立てた位置から、入れるときと逆に動かす）")
    for s, y in (("L", -1), ("R", 1)):
        for n, b in (("windows_upper", "body_rear"), ("windows_lower", "body_rear"), ("door_crew", "body_front"), ("door_front", "body_front"), ("door_rear", "body_rear")):
            slide(f"{PARTS[n + '_' + s]['label']} を内側へ", f"{n}_{s}", (0, y, 0), st, T[b])
        for n in ("crew", "front", "rear"):
            slide(f"{PARTS[f'glass_door_{n}_{s}']['label']} を内側へ", f"glass_door_{n}_{s}", (0, y, 0), st, tree(*placed(f"door_{n}_{s}")))
        slide(f"{PARTS['headlight_' + s]['label']} を外へ", "headlight_" + s, np.array(PARTS["headlight_" + s]["rotation"])[2], st, T["body_front"])
    slide("後ろの小窓（右） を内側へ", "window_rear", (0, 1, 0), st, T["body_rear"])
    slide("前面窓 を内側へ", "windscreen", -np.array(PARTS["windscreen"]["rotation"])[2], st, T["body_front"])
    slide("冷房の格子 を上へ", "roof_ac", (0, 0, 1), st, T["body_rear"])
    slide("妻板 を後ろへ", "end_wall", (-1, 0, 0), st, T["body_rear"])
    slide("幌 を後ろへ", "gangway", (-1, 0, 0), st, tree(*placed("end_wall")))
    slide("排障器 を下へ", "plow", (0, 0, -1), st, T["body_front"])
    glued = [tree(*placed(f"windows_{a}_{b}")) for a in ("upper", "lower") for b in "LR"] + [tree(*placed("window_rear"))]
    slide("継ぎ輪 を前の車体から抜く", "joiner", (-1, 0, 0), (.05, 1, 3, 6, 9, 12, 15), T["body_front"], *[tree(*placed(f"door_front_{b}")) for b in "LR"])
    slide("継ぎ輪 を後ろの車体から抜く", "joiner", (1, 0, 0), (.05, 1, 3, 6, 9, 12), T["body_rear"], *glued)
    slide("連結器 を後ろへ", "coupler", (-1, 0, 0), st + (8, 12), tree(*placed("chassis_rear")), tree(*placed("end_wall")))

    # 床下: 先頭の差し込みを支点に、後ろを下げながら前へ抜く。ねじで 1 本につないだ状態
    fixed = list(T.values()) + glued + [tree(*placed(n)) for n in ("end_wall", "joiner", "windscreen")] + [tree(*placed(f"{g}door_{a}_{b}")) for g in ("", "glass_") for a in ("crew", "front", "rear") for b in "LR"]
    ch = [placed("chassis_front"), placed("chassis_rear")]
    piv = np.array([-16.0, 0, 14.0])
    dx = 0.0
    path = []
    for deg in (0, .15, .3, .5, .75, 1, 1.5, 2, 2.5, 3, 3.5, 4, 5, 6):
        a = math.radians(deg)
        R = np.array([[math.cos(a), 0, -math.sin(a)], [0, 1, 0], [math.sin(a), 0, math.cos(a)]])      # 後ろ (-x) が下がる
        found = None
        for x in np.arange(dx, dx - 1.6, -.2):
            for z in (0, -.1, -.2, -.35, -.5, -.8, -1.2):
                if not any(moved(m, R, (x, 0, z), piv).overlap(f) for m in ch for f in fixed):
                    found = (deg, round(float(x), 1), z)
                    break
            if found:
                break
        if not found:
            break
        dx = found[1]
        path.append(found)
    drop = math.sin(math.radians(path[-1][0])) * 270 if path else 0
    ok = bool(path) and path[-1][0] >= 4
    fail += not ok
    print(f"  床下を傾けて抜く                    " + (f"通る（{path[-1][0]} 度まで傾けて後端が {drop:.0f} mm 下がる。途中の前後のずれは最大 {-dx:.1f} mm）" if ok else f"ぶつかる（{path[-1] if path else '最初から'} の次）"))

    print("台車の首振り")
    base = {0: [T["body_front"], tree(*ch[0]), tree(*placed("plow"))], 1: [T["body_rear"], tree(*ch[1])]}
    half = .5 * abs(PARTS["bogie_frame"]["places"][0]["position"][0] - PARTS["bogie_frame"]["places"][1]["position"][0])
    for b, lb in ((0, "前"), (1, "後")):
        c = np.array([PARTS["bogie_frame"]["places"][b]["position"][0], 0, 0])
        ms = [placed("bogie_frame", b)] + [placed("bogie_side", 2 * b + k) for k in range(2)] + [placed("wheel", 4 * b + k) for k in range(4)]
        best = 0
        for deg in np.arange(0, 15.1, .5):
            hit = False
            for s in (-1, 1):
                a = math.radians(deg * s)
                R = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
                hit |= any(moved(m, R, about=c).overlap(f) for m in ms for f in base[b])
            if hit:
                break
            best = deg
        fail += best < 2
        print(f"  {lb}の台車: ±{best:.1f} 度まで" + (f"（半径 {half / math.sin(math.radians(best)):.0f} mm の曲線に当たる）" if best else "振れない"))
    return fail


# ---- fdm -----------------------------------------------------------------------
SUPPORT = {"body_front": 5, "body_rear": 2, "chassis_front": 1, "chassis_rear": 2}       # サポートを使う部品と、その場所の数の上限
REACH = 3.6                                              # 支えなしで渡せる張り出し [mm]（橋なら 7.2 mm）
SLOPE_OK = {"plow"}                                      # 寝た斜面（1 層で 0.5 mm 以上出る層が続く）があり、サポートを使う部品


def _slice(n):
    import kit_slice
    return n, kit_slice.analyse(os.path.join(PRINT, PARTS[n]["file"]), 4 if n.startswith("body") else 1)


def check_fdm():
    from multiprocessing import Pool
    fail = 0
    todo = sorted((n for n in PARTS if not n.endswith("_R")), key=lambda n: -PARTS[n]["size"][2] * PARTS[n]["size"][0])
    with Pool(min(4, os.cpu_count() or 1)) as p:
        res = dict(p.imap_unordered(_slice, todo, chunksize=1))
    print("左右対称の部品は左だけ。張り出し = 下の層に支えられていないところの長さ（両端が支えられた橋では長さの半分）、99 は宙に浮いた島")
    print("STL                 細くて消える面積   支えなしの張り出し（続く層）   サポートの要るところ")
    for n in PARTS:
        if n not in res:
            continue
        thin, where, fl = res[n]
        need = [q for q in fl if q[0] > REACH]
        rest = max([q[0] for q in fl if q[0] <= REACH], default=0)
        zs = np.array(sorted({q[2][2] for q in fl if q[0] <= REACH and q[1] > 3}) or [-9.0])
        slope = max(int(((zs >= z) & (zs < z + 2.0)).sum()) for z in zs) if zs[0] >= 0 else 0       # 高さ 2 mm（10 層）の中で、張り出す層の数
        bad = thin > .003 or len(need) > SUPPORT.get(n, 0) or (slope > 5 and n not in SLOPE_OK)
        fail += bad
        print(f"{n:20s} {thin * 100:6.2f} %          {rest:4.1f} mm {slope:3d} 層         " + (f"{len(need)} か所 " + " ".join(f"{r:g} mm/{a:g} mm2 @{at}" for r, a, at in need) if need else "斜面の下" if slope > 5 else "なし") + ("  ← 問題" if bad else ""))
        if thin > .003:
            print("      消えるところの例 (印刷の向き):", where[:4])
    return fail


if __name__ == "__main__":
    want = [a for a in sys.argv[1:] if a in JOBS]
    if want:
        sys.exit(1 if sum({"mesh": check_mesh, "thick": check_thick, "fit": check_fit, "move": check_move, "fdm": check_fdm}[w]() for w in want) else 0)
    ps = [(j, subprocess.Popen([sys.executable, os.path.abspath(__file__), j], stdout=subprocess.PIPE, text=True)) for j in JOBS]
    bad = []
    for j, p in ps:
        out = p.communicate()[0]
        print(f"==== {j}\n{out}")
        if p.returncode:
            bad.append(j)
    print("問題なし" if not bad else "問題あり: " + "、".join(bad))
    sys.exit(1 if bad else 0)
