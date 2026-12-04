"""Build the KiHa 101 model and save it as a .blend.

Run:  python3 blender/kiha101/build.py [--tex 8192] [--out models/kiha101]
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
from kiha101 import body, bogie, details, interior, livery, materials, underfloor, uvmap  # noqa: E402
from kiha101.car import Car  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))


def scene_controls(livery_index=0, weathering=1.0):
    """Scene custom properties read by the shaders (Scene > Custom Properties)."""
    sc = bpy.context.scene
    sc["livery"] = int(livery_index)
    sc["weathering"] = float(weathering)
    names = ", ".join(f"{i}: {livery.LIVERIES[k]['title']}" for i, k in enumerate(livery.LIVERY_ORDER))
    sc.id_properties_ui("livery").update(min=0, max=len(livery.LIVERY_ORDER) - 1, description="塗装 " + names)
    sc.id_properties_ui("weathering").update(min=0.0, max=1.5, soft_min=0.0, soft_max=1.0,
                                            description="汚れ量 (0 = 新製・工場出場, 1 = 標準)")


def set_livery(index):
    """Switch the paint scheme from a script.  Setting scene["livery"] from
    Python does not tag the scene, so the drivers that show livery-only parts
    (see car.livery_only) are refreshed here; the UI field does this itself."""
    sc = bpy.context.scene
    sc["livery"] = int(index)
    sc.update_tag()
    bpy.context.view_layer.update()


def build(out_dir, tex_res=8192, log=print, livery_index=0):
    """Build the car: every part is its own object (see kiha101/car.py for
    naming), grouped in collections KiHa101_<Category> under KiHa101 and
    parented to the 'KiHa101' empty."""
    t0 = time.time()
    bl.reset_scene()
    tex_dir = os.path.join(out_dir, "textures")
    tex = livery.make_all(tex_dir, tex_res)
    log(f"textures {time.time() - t0:.1f}s")
    scene_controls(livery_index)
    M = materials.build(tex)
    adverts = [materials.emission_image(f"Advert_{i}", tex[f"advert{i % 6}"], 0.0) for i in range(6)]
    uvmap.FIT_MATS.update(m.name for m in adverts)

    car = Car(M)
    shell = body.build_shell(car.coll("body"), M["body"], M["inner"])
    car.adopt(shell, "Body_Shell", "body", kind="KiHa101_BodyShell")
    body.glazing(car)
    body.doors(car)
    log(f"shell+glazing+doors {time.time() - t0:.1f}s")
    details.front_end(car)
    details.side_details(car)
    details.roof(car)
    underfloor.build(car)
    interior.build(car, adverts)
    bogie.build(car)
    log(f"parts {time.time() - t0:.1f}s")

    root = bpy.data.objects.new("KiHa101", None)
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


def save(out_dir, name="kiha101.blend"):
    os.makedirs(out_dir, exist_ok=True)
    p = os.path.join(out_dir, name)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=p, compress=True, relative_remap=True)
    return p


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tex", type=int, default=8192)
    ap.add_argument("--out", default=os.path.join(REPO, "models", "kiha101"))
    a = ap.parse_args()
    a.out = os.path.abspath(a.out)
    build(a.out, a.tex)
    print("saved", save(a.out))
