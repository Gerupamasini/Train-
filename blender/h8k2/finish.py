"""UV packing into atlases, texture painting and PBR materials."""
import math
import os
import time

import bpy
import numpy as np

import texture as T

ATLASES = {
    # name: (width, height)
    "hull": (8192, 2048),
    "wing": (8192, 2048),
    "tail": (4096, 2048),
    "misc": (4096, 4096),
}


def uv_pack(ob, rect):
    u0, v0, u1, v1 = rect
    uvl = ob.data.uv_layers.active
    n = len(uvl.data)
    a = np.empty(n * 2)
    uvl.data.foreach_get("uv", a)
    a = a.reshape(-1, 2)
    a[:, 0] = u0 + (u1 - u0) * np.clip(a[:, 0], 0, 1)
    a[:, 1] = v0 + (v1 - v0) * np.clip(a[:, 1], 0, 1)
    uvl.data.foreach_set("uv", a.ravel())


def ensure_uv(ob):
    if not ob.data.uv_layers:
        ob.data.uv_layers.new(name="UVMap")
        # simple box projection
        uvl = ob.data.uv_layers.active
        for p in ob.data.polygons:
            n = p.normal
            ax = max(range(3), key=lambda i: abs(n[i]))
            for li in p.loop_indices:
                co = ob.data.vertices[ob.data.loops[li].vertex_index].co
                c = [co[i] for i in range(3) if i != ax]
                uvl.data[li].uv = (c[0] * 0.2 % 1.0, c[1] * 0.2 % 1.0)


def grid_rects(n, pad=0.004):
    cols = int(math.ceil(math.sqrt(n)))
    rows = int(math.ceil(n / cols))
    out = []
    for i in range(n):
        c, r = i % cols, i // cols
        out.append((c / cols + pad, r / rows + pad, (c + 1) / cols - pad, (r + 1) / rows - pad))
    return out


def groups(parts):
    P = parts
    g = {"hull": [P["Hull"]],
         "wing": [o for k, o in P.items() if k.startswith(("Wing_", "Aileron_", "Flap_"))],
         "tail": [], "misc": []}
    pad = 0.003
    # tail atlas: fin + rudder share the fin UV; tailplanes + elevators share theirs
    for k in ("Fin", "Rudder"):
        uv_pack(P[k], (pad, pad, 0.5 - pad, 1 - pad))
        g["tail"].append(P[k])
    for k, r in (("L", (0.5 + pad, pad, 0.75 - pad, 1 - pad)), ("R", (0.75 + pad, pad, 1 - pad, 1 - pad))):
        for nm in (f"Tailplane_{k}", f"Elevator_{k}"):
            if nm in P:
                uv_pack(P[nm], r)
                g["tail"].append(P[nm])
    misc = [o for k, o in sorted(P.items()) if k.startswith(
        ("Nacelle_", "Cowl_", "CowlFlaps_", "Float_", "FloatStrut_", "CarbIntake_", "OilScoop_",
         "TailFairing", "TailTurret", "DorsalTurret_Ring")) and not k.endswith("_Glass")]
    for o, r in zip(misc, grid_rects(len(misc))):
        ensure_uv(o)
        uv_pack(o, r)
        g["misc"].append(o)
    return g


def pbr_material(name, texdir, atlas):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")

    def img(fn, noncolor):
        im = bpy.data.images.load(os.path.join(texdir, fn), check_existing=True)
        if noncolor:
            im.colorspace_settings.name = "Non-Color"
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = im
        return n
    b = img(f"{atlas}_basecolor.png", False)
    nt.links.new(b.outputs["Color"], bsdf.inputs["Base Color"])
    o = img(f"{atlas}_orm.png", True)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(o.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    nn = img(f"{atlas}_normal.png", True)
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(nn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def paint(parts, texdir, weather=0.6, only=None, log=print):
    g = groups(parts)
    for atlas, objs in g.items():
        if only and atlas not in only:
            continue
        W, H = ATLASES[atlas]
        t = time.time()
        pos, nrm, mask, oid = T.rasterize(objs, W, H)
        log(f"  {atlas}: rasterised {len(objs)} objects in {time.time() - t:.1f}s, coverage {mask.mean():.2f}")
        T.dilate([pos, nrm], mask, 6)
        p = T.Painter(pos, nrm, mask, seed=hash(atlas) % 1000, weather=weather)
        if atlas == "hull":
            T.paint_hull(p)
        elif atlas == "wing":
            T.paint_wing(p)
        elif atlas == "tail":
            T.paint_tail(p)
        else:
            T.paint_misc(p, oid, [o.name for o in objs])
        p.finish()
        normal = T.height_to_normal(p.h, pos, mask, 1.0)
        big = T.dilate([p.base, p.rough, p.metal, p.ao, normal], mask, 10)
        T.save_set(atlas, texdir, p.base, p.rough, p.metal, p.ao, normal)
        log(f"  {atlas}: painted in {time.time() - t:.1f}s")
        del pos, nrm, p
    return g


def apply_materials(parts, texdir, skin_names=("H8K_Skin", "H8K_Wing", "H8K_Float", "H8K_Cowl", "H8K_Strut")):
    g = groups_cached(parts)
    for atlas, objs in g.items():
        m = pbr_material(f"H8K_{atlas.capitalize()}_PBR", texdir, atlas)
        for o in objs:
            mats = o.data.materials
            if len(mats) == 0:
                mats.append(m)
            for i, mm in enumerate(mats):
                if mm is None or mm.name.split(".")[0] in skin_names:
                    mats[i] = m


_groups = {}


def groups_cached(parts):
    """Group membership without re-packing UVs (paint() already did it)."""
    out = {"hull": [], "wing": [], "tail": [], "misc": []}
    for k, o in parts.items():
        if k == "Hull":
            out["hull"].append(o)
        elif k.startswith(("Wing_", "Aileron_", "Flap_")):
            out["wing"].append(o)
        elif k in ("Fin", "Rudder") or k.startswith(("Tailplane_", "Elevator_")):
            out["tail"].append(o)
        elif k.startswith(("Nacelle_", "Cowl_", "CowlFlaps_", "Float_", "FloatStrut_", "CarbIntake_",
                           "OilScoop_", "TailFairing", "TailTurret", "DorsalTurret_Ring")) and not k.endswith("_Glass"):
            out["misc"].append(o)
    return out
