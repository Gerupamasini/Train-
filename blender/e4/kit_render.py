"""印刷キットのレンダー（Cycles）。書き出した GLB と STL を読み込んで撮る。

  python3 blender/e4/kit_render.py [視点 ...] [--draft]

視点: assembled 組み立てた姿 / nose 先頭部 / below 床下から / exploded 分解図 / inside 車体の内側 / plate 印刷台に置く向き
出力先は models/e4/renders/e4_kit_<視点>.png（環境変数 E4_RENDER_OUT で変えられる）。先に kit_export.py を動かしておく。
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
KIT = os.path.join(ROOT, "models", "e4")

# 目の向き、注視点 [mm]、横幅 [mm]、画素
VIEWS = {"assembled": ((.62, .74, .26), (-143, 0, 24), 276, (1600, 700)),
         "nose": ((.74, .62, .16), (-34, 0, 17), 92, (1600, 1000)),
         "below": ((.52, .60, -.62), (-146, 0, 22), 276, (1600, 800)),
         "exploded": ((.48, .80, .36), (-136, 0, 28), 388, (1600, 1100)),
         "inside": ((-.30, .46, .84), (-160, 0, 30), 400, (1600, 1000)),
         "plate": ((.08, -.80, .60), (146, 150, 74), 392, (1600, 1150))}
ONLY = {"inside": ("body_", "chassis_", "joiner")}
COLOR = {"body": (.80, .81, .80), "frame": (.16, .18, .21), "clear": (.36, .55, .62), "black": (.05, .05, .055), "blue": (.02, .05, .30), "metal": (.38, .39, .41)}


def read_stl(path):
    import numpy as np
    r = np.fromfile(path, dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")], offset=84)
    P, i = np.unique(r["v"].reshape(-1, 3), axis=0, return_inverse=True)
    return P, i.reshape(-1, 3)


def plate():
    """STL を印刷の向きのまま、大きいものから棚づめに並べる（1 種類 1 個）"""
    import bpy
    import numpy as np
    from lib import bl
    parts = json.load(open(os.path.join(KIT, "print", "kit.json")))["parts"]
    mats = {k: bl.principled("P_" + k, c, .5, 0) for k, c in COLOR.items()}
    x = y = row = 0.0
    for r in sorted(parts, key=lambda r: (-r["size"][1] if r["size"][2] < 100 else -99, -r["size"][0])):
        w, h = r["size"][:2]
        if x + w > 292:
            x, y, row = 0.0, y + row + 7, 0.0
        P, T = read_stl(os.path.join(KIT, "print", r["file"]))
        me = bpy.data.meshes.new(r["name"])
        me.from_pydata((P + np.array([x + w / 2, 243 - y - h / 2, 0])).tolist(), [], T.tolist())
        me.materials.append(mats[r["material"]])
        o = bpy.data.objects.new(r["name"], me)
        bpy.context.scene.collection.objects.link(o)
        bl.shade(o, 28)
        x, row = x + w + 7, max(row, h)


def glb(name, only=None):
    import bpy
    from mathutils import Matrix
    bpy.ops.import_scene.gltf(filepath=os.path.join(KIT, "game", f"e4_{name}.glb"))
    root = next(o for o in bpy.data.objects if o.name.startswith("E4_"))
    root.matrix_world = Matrix()                             # 実車の大きさから 1/87 の mm へ戻す
    for o in list(bpy.data.objects):
        if only and o.type == "MESH" and not o.name.startswith(only):
            bpy.data.objects.remove(o)


def shot(view, draft):
    for p in (HERE, os.path.dirname(HERE)):
        sys.path.insert(0, p)
    import bpy
    from mathutils import Vector
    from lib import bl
    bl.reset_scene()
    s = bpy.context.scene
    if view == "plate":
        plate()
    elif view == "inside":                                   # 車体を裏返し、床下は横に並べる
        from mathutils import Matrix
        glb("kit", ONLY[view])
        for o in bpy.data.objects:
            if o.name.startswith(("body_", "joiner")):
                x = {"body_front": 14, "body_rear": -14}.get(o.name, 0)
                o.matrix_local = Matrix.Translation((x, 34, 52)) @ Matrix.Rotation(3.14159265, 4, "X")
            elif o.type == "MESH":
                o.matrix_local = Matrix.Translation((14 if "front" in o.name else -14, -30, 0))
    else:
        glb("kit_exploded" if view == "exploded" else "kit")
    s.render.engine = "CYCLES"
    s.cycles.samples, s.cycles.use_denoising, s.cycles.max_bounces = (10 if draft else 24), True, 6
    s.render.threads_mode, s.render.threads = "FIXED", max(1, (os.cpu_count() or 4) // 2)
    s.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w")
    s.world = w
    if not w.node_tree:
        w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value, bg.inputs[1].default_value = (.80, .84, .88, 1), .62
    eye, at, span, size = VIEWS[view]
    e = Vector(eye).normalized()
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.data.angle = 2.6, .12
    q = e + (Vector((.35, .25, .8)) if e.z > 0 else Vector((.3, .2, -.1)))
    sun.rotation_euler = q.to_track_quat("Z", "Y").to_euler()
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens, cam.data.clip_end, cam.data.clip_start = 85, 9000, 1
    cam.location = Vector(at) + e * span * cam.data.lens / cam.data.sensor_width
    cam.rotation_euler = e.to_track_quat("Z", "Y").to_euler()
    for o in (sun, cam):
        s.collection.objects.link(o)
    s.camera = cam
    k = .5 if draft else 1.0
    s.render.resolution_x, s.render.resolution_y = int(size[0] * k), int(size[1] * k)
    out = os.environ.get("E4_RENDER_OUT", os.path.join(KIT, "renders"))
    os.makedirs(out, exist_ok=True)
    s.render.filepath = os.path.join(out, f"e4_kit_{view}.png")
    bpy.ops.render.render(write_still=True)
    print("[e4 kit] rendered", s.render.filepath, flush=True)


def main(argv):
    draft = "--draft" in argv
    if "--one" in argv:
        return shot(argv[argv.index("--one") + 1], draft)
    todo = [a for a in argv if a in VIEWS] or list(VIEWS)
    bad = 0
    while todo:                                              # 2 枚ずつ並べて撮る
        run = [subprocess.Popen([sys.executable, os.path.abspath(__file__), "--one", v] + ["--draft"] * draft, stdout=subprocess.DEVNULL) for v in todo[:2]]
        bad += sum(p.wait() != 0 for p in run)
        todo = todo[2:]
    return bad


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
