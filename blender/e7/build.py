"""Build the E7 series leading car (E723) and save it as a .blend.

Run:  python3 blender/e7/build.py [--tex 16384] [--out models/e7]
(uses the `bpy` module; `pip install bpy`)
"""
import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import bpy  # noqa: E402

from lib import bl  # noqa: E402
from lib.car import Car  # noqa: E402
from e7 import body, interior, livery, materials, openings, underfloor, uvmap  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))
TRAIN = "E7"


def scene_controls(livery_index=0, weathering=1.0, lights=1):
    """Scene custom properties read by the shaders (Scene > Custom Properties)."""
    sc = bpy.context.scene
    sc["livery"] = int(livery_index)
    sc["weathering"] = float(weathering)
    sc["lights"] = int(lights)
    names = ", ".join(f"{i}: {livery.LIVERIES[k]['title']}" for i, k in enumerate(livery.LIVERY_ORDER))
    sc.id_properties_ui("livery").update(min=0, max=len(livery.LIVERY_ORDER) - 1, description="塗装 " + names)
    sc.id_properties_ui("weathering").update(min=0.0, max=1.5, soft_min=0.0, soft_max=1.0,
                                            description="汚れ量 (0 = 新製・工場出場, 1 = 営業運転中)")
    sc.id_properties_ui("lights").update(min=0, max=2, description="灯火 0: 消灯, 1: 前照灯, 2: 尾灯")


def set_livery(index):
    """Switch the paint scheme from a script (see kiha101.build.set_livery)."""
    sc = bpy.context.scene
    sc["livery"] = int(index)
    sc.update_tag()
    bpy.context.view_layer.update()


def build(out_dir, tex_res=16384, log=print, livery_index=0, tex_dir=None):
    """Build the car: every part is its own object (lib/car.py naming),
    grouped in collections E7_<Category> under E7 and parented to the 'E7'
    empty."""
    t0 = time.time()
    bl.reset_scene()
    tex_dir = tex_dir or os.path.join(out_dir, "textures")
    tex = livery.make_all(tex_dir, tex_res)
    log(f"textures {time.time() - t0:.1f}s")
    scene_controls(livery_index)
    M = materials.build(tex)
    car = Car(M, TRAIN, uv=uvmap.assign)
    shell, ref = body.build_shell(car.coll("body"), M["body"], M["inner"])
    body.set_skin(ref)
    bpy.data.objects.remove(ref)
    car.adopt(shell, "Body_Shell", "body", kind="E7_BodyShell", uv=False)
    log(f"shell {time.time() - t0:.1f}s")
    openings.build(car)
    log(f"glazing, doors, lights {time.time() - t0:.1f}s")
    underfloor.build(car)
    interior.build(car)
    log(f"parts {time.time() - t0:.1f}s")

    root = bpy.data.objects.new(TRAIN, None)
    root.empty_display_type = "ARROWS"
    root.empty_display_size = 2.0
    car.root_c.objects.link(root)
    for o in car.objs:
        if o.parent is None:
            bl.parent(o, root)
    meshes = [o for o in car.objs if o.type == "MESH"]
    n_tris = 0
    for me in {o.data for o in meshes}:
        me.calc_loop_triangles()
    for o in meshes:
        n_tris += len(o.data.loop_triangles)
    log(f"parts: {len(meshes)} objects, {len({o.data for o in meshes})} meshes, triangles: {n_tris}")
    log(f"build done {time.time() - t0:.1f}s")
    return {"root": root, "M": M, "tex": tex, "tris": n_tris, "car": car}


def save(out_dir, name="e7.blend"):
    os.makedirs(out_dir, exist_ok=True)
    p = os.path.join(out_dir, name)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=p, compress=True, relative_remap=True)
    return p


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tex", type=int, default=16384)
    ap.add_argument("--out", default=os.path.join(REPO, "models", "e7"))
    a = ap.parse_args()
    a.out = os.path.abspath(a.out)
    build(a.out, a.tex)
    print("saved", save(a.out))
