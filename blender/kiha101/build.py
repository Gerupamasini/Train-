"""Build the KiHa 101 model and save it as a .blend.

Run:  python3 blender/kiha101/build.py [--tex 8192] [--out models/kiha101]
(uses the `bpy` module; `pip install bpy`)
"""
import argparse
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from lib import bl  # noqa: E402
from kiha101 import body, bogie, details, interior, livery, materials, underfloor, uvmap  # noqa: E402
from kiha101 import spec as S  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))


def _center_x(ob):
    vs = ob.data.vertices
    if not vs:
        return 0.0
    return sum((ob.matrix_world @ v.co).x for v in vs) / len(vs)


def _first_mat(ob):
    return ob.data.materials[0].name if ob.data.materials else ""


def join_by_material(objs, prefix, coll):
    groups = {}
    for o in objs:
        groups.setdefault(_first_mat(o), []).append(o)
    out = []
    for mname, os_ in sorted(groups.items()):
        j = bl.join(os_, f"{prefix}_{mname}")
        bl.link(j, coll)
        out.append(j)
    return out


def scene_controls(livery_index=0, weathering=1.0):
    """Scene custom properties read by the shaders (Scene > Custom Properties)."""
    sc = bpy.context.scene
    sc["livery"] = int(livery_index)
    sc["weathering"] = float(weathering)
    names = ", ".join(f"{i}: {livery.LIVERIES[k]['title']}" for i, k in enumerate(livery.LIVERY_ORDER))
    sc.id_properties_ui("livery").update(min=0, max=len(livery.LIVERY_ORDER) - 1, description="塗装 " + names)
    sc.id_properties_ui("weathering").update(min=0.0, max=1.5, soft_min=0.0, soft_max=1.0,
                                            description="汚れ量 (0 = 新製・工場出場, 1 = 標準)")


def build(out_dir, tex_res=8192, log=print, livery_index=0):
    t0 = time.time()
    bl.reset_scene()
    tex_dir = os.path.join(out_dir, "textures")
    tex = livery.make_all(tex_dir, tex_res)
    log(f"textures {time.time() - t0:.1f}s")
    scene_controls(livery_index)
    M = materials.build(tex)

    root_c = bl.collection("KiHa101")
    C = {k: bl.collection(f"KiHa101_{k}", root_c) for k in
         ("Body", "Doors", "Details", "Roof", "Underfloor", "Bogies", "Interior")}

    # ---- body
    shell = body.build_shell(C["Body"], M["body"], M["inner"])
    dg = body.build_doors_and_glass(C["Body"], M)
    log(f"shell+doors {time.time() - t0:.1f}s")
    # ---- details
    front = details.front_end(C["Details"], M)
    side = details.side_details(C["Details"], M)
    roof = details.roof(C["Roof"], M)
    uf = underfloor.build(C["Underfloor"], M)
    intr = interior.build(C["Interior"], M)
    log(f"details {time.time() - t0:.1f}s")

    # ---- lamps: end B is the leading end (headlights on), end A trailing (tail lights on)
    for o in front:
        mn = _first_mat(o)
        if _center_x(o) < 0:
            if mn == "Headlight_On":
                bl.set_material(o, M["headlight_off"])
            elif mn == "TailLight_Off":
                bl.set_material(o, M["taillight_on"])
    # advert variety
    adverts = [o for o in intr if _first_mat(o) == "Advert"]
    for i, o in enumerate(adverts):
        m = materials.emission_image(f"Advert_{i}", tex[f"advert{i % 6}"], 0.0)
        bl.set_material(o, m)
    uvmap.FIT_MATS.update({f"Advert_{i}" for i in range(len(adverts))})

    # ---- UVs (per part, before joining)
    for o in [shell] + dg["doors"] + dg["glass"] + dg["gasket"] + dg["frames"] + front + side + roof + uf + intr:
        uvmap.assign(o)

    # ---- join by material per category (keeps draw calls low for game use)
    glazing = join_by_material(dg["glass"] + dg["gasket"] + dg["frames"], "Glazing", C["Body"])
    det = join_by_material(front + side, "Details", C["Details"])
    rf = join_by_material(roof, "Roof", C["Roof"])
    ufj = join_by_material(uf, "Underfloor", C["Underfloor"])
    inj = join_by_material(intr, "Interior", C["Interior"])
    for d in dg["doors"]:
        bl.link(d, C["Doors"])
    log(f"joined {time.time() - t0:.1f}s")

    # ---- bogies (separate objects for animation: frame yaw, wheelset spin)
    fa, wa = bogie.bogie(C["Bogies"], M, -S.BOGIE_X, True, -1, "Bogie_A_DT59")
    fb, wb = bogie.bogie(C["Bogies"], M, S.BOGIE_X, False, 1, "Bogie_B_TR243")
    for o in [fa, fb] + wa + wb:
        uvmap.assign(o)

    # ---- car-space position attribute (used by the weathering shader)
    for o in bpy.data.objects:
        if o.type == "MESH":
            a = o.data.attributes.get("wpos") or o.data.attributes.new("wpos", "FLOAT_VECTOR", "POINT")
            mw = o.matrix_world
            a.data.foreach_set("vector", [c for v in o.data.vertices for c in (mw @ v.co)])

    # ---- origins / hierarchy
    root = bpy.data.objects.new("KiHa101", None)
    root.empty_display_type = "ARROWS"
    root.empty_display_size = 2.0
    root_c.objects.link(root)
    for f, xc in ((fa, -S.BOGIE_X), (fb, S.BOGIE_X)):
        bl.set_origin(f, (xc, 0, S.WHEEL_R))
    for ws in wa + wb:
        xs = [(ws.matrix_world @ v.co).x for v in ws.data.vertices]
        bl.set_origin(ws, ((min(xs) + max(xs)) / 2, 0, S.WHEEL_R))
    for d in dg["doors"]:
        mn, mx = bl.bbox(d)
        bl.set_origin(d, ((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, (mn.z + mx.z) / 2))
    allobjs = [shell] + glazing + det + rf + ufj + inj + dg["doors"] + [fa, fb]
    for o in allobjs:
        bl.parent(o, root)
    for ws in wa:
        bl.parent(ws, fa)
    for ws in wb:
        bl.parent(ws, fb)
    n_tris = 0
    dgp = bpy.context.evaluated_depsgraph_get()
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.data.calc_loop_triangles()
            n_tris += len(o.data.loop_triangles)
    log(f"objects: {len([o for o in bpy.data.objects if o.type == 'MESH'])}, triangles: {n_tris}")
    log(f"build done {time.time() - t0:.1f}s")
    return {"root": root, "M": M, "tex": tex, "tris": n_tris}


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
