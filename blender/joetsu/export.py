"""書き出し。

  python3 blender/joetsu/export.py               全部（4 つ並べて処理する）
  python3 blender/joetsu/export.py yuzawa yz00   指定した種類だけ

出力: models/joetsu/game/joetsu_<種類>.glb と _lod1.glb、置く位置は site/sim/routes/joetsu/scenery.json
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "models", "joetsu", "game")
SCENERY = os.path.join(ROOT, "site", "sim", "routes", "joetsu", "scenery.json")
from stations_spec import STATIONS      # noqa: E402

PX = {0: 512, 1: 128}                                      # 画像の大きさの上限


def one(key):
    import bpy                                             # noqa: F401
    import numpy as np
    import build as B
    from lib import pbr
    size, r = [], 0
    for lod in (0, 1):
        root, item, model = B.build(key, lod)
        for im in bpy.data.images:                         # 看板の文字は大きいまま
            px = (2048 if lod == 0 else 512) if "signs" in im.name else 256 if key.startswith("town") else PX[lod]
            if im.source == "FILE" and im.size[0] > px:
                im.scale(px, px)
        path = os.path.join(OUT, f"joetsu_{key}{'_lod1' if lod else ''}.glb")
        size.append(f"{pbr.export_glb(path, [root, *root.children], jpeg=82) / 1e6:.2f} MB {model.count()}")
        if lod == 0:
            P = np.concatenate([p.reshape(-1, 3) for l in model.tri.values() for p, _, _ in l])
            r = round(float(np.linalg.norm(P[:, :2], axis=1).max()), 1)
    print("[joetsu]", key, *size, flush=True)
    return dict(model="joetsu", key=key, **item, r=r)


def far(key):
    """詳細版にする距離と、見せる距離 (m)。"""
    if key.startswith("town"):
        return dict(near=250, far=7000)
    return dict(near=350, far=9000) if key in ("yuzawa", "yuzawa_east", "gala", "urasa", *STATIONS) else dict(near=300, far=6000)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--part":
        print("ITEMS " + json.dumps([one(k) for k in a[1:]]))
        sys.exit()
    import bpy                                             # noqa: F401
    import build as B
    todo = a or B.keys()
    # 重いものから順に、4 つのプロセスに分ける
    n = min(4, len(todo))
    jobs = [subprocess.Popen([sys.executable, __file__, "--part", *todo[i::n]], stdout=subprocess.PIPE, text=True) for i in range(n)]
    items = {}
    for j in jobs:
        for line in j.stdout:
            if line.startswith("ITEMS "):
                items |= {q["key"]: q for q in json.loads(line[6:])}
            elif line.startswith(("[joetsu]", "Traceback")):
                print(line, end="", flush=True)
        if j.wait():
            sys.exit("書き出しに失敗しました")
    old = json.load(open(SCENERY)) if a and os.path.exists(SCENERY) else []
    got = {q["key"]: q for q in old} | {k: {**q, **far(k)} for k, q in items.items()}
    keep = B.keys()
    if not a:                                              # 区切り方を変えたときに残る、前の書き出しを消す
        want = {f"joetsu_{k}{s}.glb" for k in keep for s in ("", "_lod1")}
        for f in os.listdir(OUT):
            if f.startswith("joetsu_") and f not in want:
                os.remove(os.path.join(OUT, f))
    json.dump([got[k] for k in keep if k in got], open(SCENERY, "w"), separators=(",", ":"), ensure_ascii=False)
