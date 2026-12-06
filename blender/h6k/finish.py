"""UV packing into atlases, texture painting and PBR materials (H6K).

Atlases (texel density about 200-450 px/m):
  hull  8192 x 2048   the hull loft (u along the hull, v round the section)
  wing  8192 x 2048   both wing halves with ailerons and flaps
  tail  4096 x 4096   top half: the four fin faces (side projection; the rudders and
                      their tabs share the fin mapping); bottom half: tailplanes and elevators
  misc  4096 x 4096   nacelles, cowlings, intakes, floats and the tail-turret fairing
"""
import math
import os
import time

import bpy
import numpy as np

import texture as T
from geom import S0

ATLASES = {
    "hull": (8192, 2048),
    "wing": (8192, 2048),
    "tail": (4096, 4096),
    "misc": (4096, 4096),
}
PAD = 0.003
# side projection window of the fins (aircraft s and z)
FIN_S = (22.05, 25.20)
FIN_Z = (3.00, 5.75)
FIN_RECTS = {  # fin: (port face rect, starboard face rect)
    "L": ((0.0, 0.75, 0.5, 1.0), (0.5, 0.75, 1.0, 1.0)),
    "R": ((0.0, 0.50, 0.5, 0.75), (0.5, 0.50, 1.0, 0.75)),
}
TP_RECTS = {  # (rect the loft wrote, rect in the tail atlas)
    "L": ((0.5, 0.0, 0.75, 1.0), (0.0, 0.0, 0.5, 0.5)),
    "R": ((0.75, 0.0, 1.0, 1.0), (0.5, 0.0, 1.0, 0.5)),
}
MISC_PREFIXES = ("Nacelle_", "Cowl_", "CarbIntake_", "OilScoop_", "Float_")
SKIN_NAMES = ("H6K_Skin", "H6K_Wing", "H6K_Float", "H6K_Cowl")


def _inset(r, pad=PAD):
    u0, v0, u1, v1 = r
    return (u0 + pad, v0 + pad, u1 - pad, v1 - pad)


def _uv_array(ob):
    uvl = ob.data.uv_layers.active
    a = np.empty(len(uvl.data) * 2)
    uvl.data.foreach_get("uv", a)
    return uvl, a.reshape(-1, 2)


def zero_polys(ob):
    """Polygons without a real UV (faces made by boolean cutters)."""
    if not ob.data.uv_layers:
        return np.zeros(len(ob.data.polygons), bool)
    _, a = _uv_array(ob)
    z = np.abs(a).sum(1) < 1e-7
    out = np.zeros(len(ob.data.polygons), bool)
    for p in ob.data.polygons:
        out[p.index] = z[p.loop_start:p.loop_start + p.loop_total].all()
    return out


def uv_remap(ob, src, dst):
    """Map the UVs lying in rect src linearly onto rect dst."""
    uvl, a = _uv_array(ob)
    su0, sv0, su1, sv1 = src
    du0, dv0, du1, dv1 = dst
    fu = np.clip((a[:, 0] - su0) / (su1 - su0), 0, 1)
    fv = np.clip((a[:, 1] - sv0) / (sv1 - sv0), 0, 1)
    a[:, 0] = du0 + (du1 - du0) * fu
    a[:, 1] = dv0 + (dv1 - dv0) * fv
    uvl.data.foreach_set("uv", a.ravel())


def uv_pack(ob, rect):
    uv_remap(ob, (0, 0, 1, 1), rect)


def proj_uv(ob, rect_port, rect_stbd, s_rng, z_rng):
    """Side projection (s, z); faces looking to port and to starboard go to
    their own rects, so the two faces of a fin never share texels."""
    me = ob.data
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uvl = me.uv_layers.active
    M = ob.matrix_world
    R = M.to_3x3()
    a = np.empty((len(me.loops), 2))
    for p in me.polygons:
        port = (R @ p.normal).x >= 0.0          # Blender X = aircraft y (port +)
        u0, v0, u1, v1 = _inset(rect_port if port else rect_stbd)
        for li in p.loop_indices:
            co = M @ me.vertices[me.loops[li].vertex_index].co
            s, z = co.y + S0, co.z
            fu = (s - s_rng[0]) / (s_rng[1] - s_rng[0])
            fv = (z - z_rng[0]) / (z_rng[1] - z_rng[0])
            a[li] = (u0 + (u1 - u0) * fu, v0 + (v1 - v0) * fv)
    uvl.data.foreach_set("uv", a.ravel())


def grid_rects(n, pad=0.004):
    cols = int(math.ceil(math.sqrt(n)))
    rows = int(math.ceil(n / cols))
    out = []
    for i in range(n):
        c, r = i % cols, i // cols
        out.append((c / cols + pad, r / rows + pad, (c + 1) / cols - pad, (r + 1) / rows - pad))
    return out


def _is_tail(k):
    return k.startswith(("Fin_", "Rudder_", "RudderTab", "Tailplane_", "Elevator_"))


def _is_misc(k):
    return (k.startswith(MISC_PREFIXES) or k == "TailTurret") and not k.endswith("_Glass")


def membership(parts):
    out = {"hull": [], "wing": [], "tail": [], "misc": []}
    for k, o in sorted(parts.items()):
        if o.type != "MESH":
            continue
        if k == "Hull":
            out["hull"].append(o)
        elif k.startswith(("Wing_", "Aileron_", "Flap_")):
            out["wing"].append(o)
        elif _is_tail(k):
            out["tail"].append(o)
        elif _is_misc(k):
            out["misc"].append(o)
    return out


def groups(parts):
    """Lay out the UVs of every textured part in its atlas.
    Returns (groups, zero-UV polygon masks)."""
    g = membership(parts)
    zero = {o.name: zero_polys(o) for objs in g.values() for o in objs}
    for o in g["tail"]:
        k = o.name
        sx = k[-1]
        if k.startswith(("Fin_", "Rudder")):
            proj_uv(o, *FIN_RECTS[sx], FIN_S, FIN_Z)
            zero[k][:] = False
        else:
            src, dst = TP_RECTS[sx]
            uv_remap(o, src, _inset(dst))
    for o, r in zip(g["misc"], grid_rects(len(g["misc"]))):
        uv_pack(o, r)
    return g, zero


def plain_uv(pos, nrm, mask, W, H, up_min=0.85):
    """UV of a texel on an upward-facing, plain painted surface (for faces
    that carry no UVs of their own, such as the walls of window openings)."""
    ok = mask & (nrm[..., 2] > up_min)
    if not ok.any():
        ok = mask
    idx = np.argwhere(ok)
    r, c = idx[len(idx) // 3]
    return ((c + 0.5) / W, 1.0 - (r + 0.5) / H)


def set_poly_uv(ob, polys, uv):
    if not polys.any():
        return
    uvl, a = _uv_array(ob)
    for p in ob.data.polygons:
        if polys[p.index]:
            a[p.loop_start:p.loop_start + p.loop_total] = uv
    uvl.data.foreach_set("uv", a.ravel())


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
    g, zero = groups(parts)
    for atlas, objs in g.items():
        W, H = ATLASES[atlas]
        t = time.time()
        pos, nrm, mask, oid = T.rasterize(objs, W, H)
        log(f"  {atlas}: rasterised {len(objs)} objects in {time.time() - t:.1f}s, coverage {mask.mean():.2f}")
        uv = plain_uv(pos, nrm, mask, W, H)
        for o in objs:
            set_poly_uv(o, zero[o.name], uv)
        if only and atlas not in only:
            continue
        T.dilate([pos, nrm], mask, 6)
        p = T.Painter(pos, nrm, mask, seed=sum(map(ord, atlas)), weather=weather)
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
        T.dilate([p.base, p.rough, p.metal, p.ao, normal], mask, 10)
        T.save_set(atlas, texdir, p.base, p.rough, p.metal, p.ao, normal)
        log(f"  {atlas}: painted in {time.time() - t:.1f}s")
        del pos, nrm, p
    return g


def apply_materials(parts, texdir):
    for atlas, objs in membership(parts).items():
        m = pbr_material(f"H6K_{atlas.capitalize()}_PBR", texdir, atlas)
        for o in objs:
            mats = o.data.materials
            if len(mats) == 0:
                mats.append(m)
            for i, mm in enumerate(mats):
                if mm is None or mm.name.split(".")[0] in SKIN_NAMES:
                    mats[i] = m
