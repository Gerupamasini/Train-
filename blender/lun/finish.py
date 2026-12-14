"""UV packing into atlases, texture painting and PBR materials (Lun).

Atlases:
  hull  8192 x 4096   the hull loft (u along the hull, v round the section);
                      the cockpit part was cut out of it and keeps its UVs
  wing  8192 x 4096   both wing halves; the flap segments were split off the
                      wing loft and keep its UVs
  tail  4096 x 4096   top half: the two faces of the fin and the dorsal fillet
                      (side projection; the rudders share the fin mapping);
                      bottom half: tailplanes and elevators
  misc  8192 x 4096   engine pylons and nacelles, launch containers and their
                      cradles, gun stands and cabins, end-plate floats, spray
                      lips, radar pods and fairings, shelf-packed at one
                      texel density
Two finishes (texture.SCHEMES): derbent (default) and kaspiysk.
"""
import math
import os
import time

import bpy
import numpy as np

import texture as T
from geom import S0

ATLASES = {
    "hull": (8192, 4096),
    "wing": (8192, 4096),
    "tail": (4096, 4096),
    "misc": (8192, 4096),
}
PAD = 0.003
# side projection window of the fin (vehicle s and z)
FIN_S = (48.50, 71.00)
FIN_Z = (5.80, 18.30)
FIN_RECTS = ((0.0, 0.5, 0.5, 1.0), (0.5, 0.5, 1.0, 1.0))      # port face, starboard face
TP_RECTS = {  # (rect the loft wrote, rect in the tail atlas)
    "L": ((0.0, 0.0, 0.5, 1.0), (0.0, 0.0, 0.5, 0.5)),
    "R": ((0.5, 0.0, 1.0, 1.0), (0.5, 0.0, 1.0, 0.5)),
}
MISC_PREFIXES = ("EnginePylon_", "Nacelle_", "Launcher_", "LauncherCradle_", "GunStand_", "GunnerCabin_",
                 "TailCabin", "TailBlister_", "Endplate_", "SprayLip_", "RoofHatch", "Pod_", "FinTipFairing",
                 "Hydroski", "FlapBracket_")
SKIN_NAMES = ("Lun_Skin", "Lun_Wing", "Lun_Tail", "Lun_Float", "Lun_Nacelle", "Lun_Launcher", "Lun_Pod")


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


def uv_remap(ob, src, dst, rotate=False):
    """Map the UVs lying in rect src linearly onto rect dst (optionally
    turned by 90 degrees; the paint is a function of position, so the
    orientation of an island does not matter)."""
    uvl, a = _uv_array(ob)
    su0, sv0, su1, sv1 = src
    du0, dv0, du1, dv1 = dst
    fu = np.clip((a[:, 0] - su0) / (su1 - su0), 0, 1)
    fv = np.clip((a[:, 1] - sv0) / (sv1 - sv0), 0, 1)
    if rotate:
        fu, fv = fv, fu
    a[:, 0] = du0 + (du1 - du0) * fu
    a[:, 1] = dv0 + (dv1 - dv0) * fv
    uvl.data.foreach_set("uv", a.ravel())


def proj_uv(ob, rect_port, rect_stbd, s_rng, z_rng):
    """Side projection (s, z); faces looking to port and to starboard go to
    their own rects, so the two faces of the fin never share texels."""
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


def uv_extent(ob):
    """Size in metres that the unit UV square of a loft covers: (along u,
    along v), from the 3-D length of the edges that run along u or v."""
    me = ob.data
    uvl, a = _uv_array(ob)
    co = np.array([ob.matrix_world @ v.co for v in me.vertices])
    lu, lv = [], []
    for p in me.polygons:
        li = list(p.loop_indices)
        for i in range(len(li)):
            l0, l1 = li[i], li[(i + 1) % len(li)]
            du, dv = abs(a[l1, 0] - a[l0, 0]), abs(a[l1, 1] - a[l0, 1])
            L = np.linalg.norm(co[me.loops[l1].vertex_index] - co[me.loops[l0].vertex_index])
            if du > 1e-6 and du > 4 * dv:
                lu.append(L / du)
            elif dv > 1e-6 and dv > 4 * du:
                lv.append(L / dv)
    eu = float(np.percentile(lu, 80)) if lu else 1.0
    ev = float(np.percentile(lv, 80)) if lv else 1.0
    return eu, ev


def shelf_pack(sizes, W, H, gap_px=10):
    """Pack rects of the given (w, h) metres into a W x H atlas at the
    largest common texel density.  Returns (rects in UV, rotated flags,
    px per metre)."""
    rot = [h > w for w, h in sizes]
    dims = [(h, w) if r else (w, h) for (w, h), r in zip(sizes, rot)]
    order = sorted(range(len(dims)), key=lambda i: -dims[i][1])

    def place(k):
        x = y = shelf_h = 0.0
        pos = {}
        for i in order:
            w, h = dims[i][0] * k + gap_px, dims[i][1] * k + gap_px
            if w > W:
                return None
            if x + w > W:
                x, y, shelf_h = 0.0, y + shelf_h, 0.0
            if y + h > H:
                return None
            pos[i] = (x, y, w, h)
            x += w
            shelf_h = max(shelf_h, h)
        return pos
    lo, hi = 1.0, 4000.0
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if place(mid):
            lo = mid
        else:
            hi = mid
    pos = place(lo)
    rects = [None] * len(dims)
    for i, (x, y, w, h) in pos.items():
        g = gap_px / 2
        rects[i] = ((x + g) / W, (y + g) / H, (x + w - g) / W, (y + h - g) / H)
    return rects, rot, lo


def _is_tail(k):
    return k.startswith(("Fin", "Dorsal", "Rudder_", "Tailplane_", "Elevator_")) and k != "FinTipFairing"


def _is_misc(k):
    return k.startswith(MISC_PREFIXES) and not k.endswith("_Glass")


def membership(parts):
    out = {"hull": [], "wing": [], "tail": [], "misc": []}
    for k, o in sorted(parts.items()):
        if o.type != "MESH" or not o.data.uv_layers:
            continue
        if k in ("Hull", "Cockpit"):
            out["hull"].append(o)
        elif k.startswith(("Wing_", "Flap_")):
            out["wing"].append(o)
        elif _is_tail(k):
            out["tail"].append(o)
        elif _is_misc(k):
            out["misc"].append(o)
    return out


def groups(parts, log=print):
    """Lay out the UVs of every textured part in its atlas.
    Returns (groups, zero-UV polygon masks)."""
    g = membership(parts)
    zero = {o.name: zero_polys(o) for objs in g.values() for o in objs}
    for o in g["tail"]:
        k = o.name
        if k.startswith(("Fin", "Dorsal", "Rudder_")):
            proj_uv(o, *FIN_RECTS, FIN_S, FIN_Z)
            zero[k][:] = False
        else:
            src, dst = TP_RECTS[k[-1]]
            uv_remap(o, src, _inset(dst))
    sizes = [uv_extent(o) for o in g["misc"]]
    W, H = ATLASES["misc"]
    rects, rot, ppm = shelf_pack(sizes, W, H)
    log(f"  misc: {len(sizes)} islands at {ppm:.0f} px/m")
    for o, r, rr in zip(g["misc"], rects, rot):
        uv_remap(o, (0, 0, 1, 1), r, rotate=rr)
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


def set_poly_uv(ob, polys, uv, scale=1e-4):
    """Give the polygons flagged in `polys` a tiny planar projection round
    the texel `uv` (1 m -> about one texel): they sample the plain paint
    there, and their tangents stay defined for the normal map."""
    if not polys.any():
        return
    uvl, a = _uv_array(ob)
    me = ob.data
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    for p in me.polygons:
        if not polys[p.index]:
            continue
        ax = int(np.argmax(np.abs(p.normal)))
        i, j = [k for k in range(3) if k != ax]
        li = list(p.loop_indices)
        pts = co[[me.loops[x].vertex_index for x in li]]
        c = pts.mean(0)
        a[li, 0] = uv[0] + (pts[:, i] - c[i]) * scale
        a[li, 1] = uv[1] + (pts[:, j] - c[j]) * scale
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
    o = img(f"{atlas}_orm.jpg", True)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(o.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    nn = img(f"{atlas}_normal.png", True)
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(nn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def paint(parts, texdir, scheme="derbent", only=None, log=print):
    g, zero = groups(parts, log)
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
        p = T.Painter(pos, nrm, mask, seed=sum(map(ord, atlas)), scheme=scheme)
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
        del pos, nrm, p, normal
    return g


def repaint(parts, texdir, scheme, log=print):
    """Paint a second finish on parts whose UVs are already laid out (the
    rasterisation is repeated; the UV layout is not touched)."""
    g = membership(parts)
    for atlas, objs in g.items():
        W, H = ATLASES[atlas]
        t = time.time()
        pos, nrm, mask, oid = T.rasterize(objs, W, H)
        T.dilate([pos, nrm], mask, 6)
        p = T.Painter(pos, nrm, mask, seed=sum(map(ord, atlas)), scheme=scheme)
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
        log(f"  {atlas} ({scheme}): painted in {time.time() - t:.1f}s")
        del pos, nrm, p, normal


def tint_plain(scheme="derbent"):
    """Small painted parts without an atlas (window frames, porthole rims,
    launcher bands, the tail shelf, spinners) take the finish's base colour."""
    base = T.SCHEMES[scheme]["base"]
    col = T.lin_c(base)
    for name in SKIN_NAMES + ("Lun_Spinner",):
        m = bpy.data.materials.get(name)
        if m is None or not m.use_nodes:
            continue
        b = m.node_tree.nodes.get("Principled BSDF")
        if b is not None:
            b.inputs["Base Color"].default_value = (*(float(v) for v in col[:3]), 1.0)


def apply_materials(parts, texdir, scheme="derbent"):
    for atlas, objs in membership(parts).items():
        m = pbr_material(f"Lun_{atlas.capitalize()}_PBR_{scheme}", texdir, atlas)
        for o in objs:
            mats = o.data.materials
            if len(mats) == 0:
                mats.append(m)
            for i, mm in enumerate(mats):
                if mm is None or mm.name.split(".")[0] in SKIN_NAMES or mm.name.startswith("Lun_") and "_PBR_" in mm.name:
                    mats[i] = m
    tint_plain(scheme)
