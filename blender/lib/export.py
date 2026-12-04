"""Export pipeline shared by the models: bake the procedural (Cycles) paint
and weathering into textures, glTF/FBX game exports (LOD0 per paint scheme,
LOD1), 3D-print helpers (STL) and the parts library.

Everything train-specific comes in a `Train` description:
    Train(root="KiHa101", prefix="kiha101", body=("KiHa101_Body",),
          liveries=["aterazawa", ...], glass=("Glass_Side", ...),
          on_livery=callback(key) for other per-scheme materials)
"""
import math
import os
import time

import bpy
import bmesh
import numpy as np
from mathutils import Matrix
from PIL import Image

from lib import bl


class Train:
    def __init__(self, root, prefix, body, liveries, glass=(), on_livery=None, tread_r=(0.405, 0.44),
                 body_ratio=0.5, other_ratio=0.3, lens=("Headlight_Lens",), unwrap=None):
        self.root = root                      # root empty + collection name
        self.prefix = prefix                  # file name prefix
        self.body = tuple(body)               # baked painted materials
        self.liveries = list(liveries)
        self.glass = tuple(glass)
        self.lens = tuple(lens)
        self.on_livery = on_livery
        self.tread_r = tread_r                # radius band of the wheel running surface
        self.body_ratio, self.other_ratio = body_ratio, other_ratio
        self.unwrap = unwrap                  # unwrap(objs, T): own bake UV ('UV_Bake'), default smart project


def log(*a):
    print("[export]", *a, flush=True)


# ---------------------------------------------------------------------------
# scene helpers
# ---------------------------------------------------------------------------

def coll_objs(name):
    c = bpy.data.collections.get(name)
    return list(c.all_objects) if c else []


def model_meshes(T, interior=True):
    obs = [o for o in coll_objs(T.root) if o.type == "MESH"]
    if not interior:
        inter = set(coll_objs(f"{T.root}_Interior"))
        obs = [o for o in obs if o not in inter]
    return obs


def for_livery(objs, key=None):
    """Drop parts that belong to other paint schemes (custom property
    'liveries'); key None drops every livery-specific part."""
    return [o for o in objs if not o.get("liveries") or (key is not None and key in o["liveries"].split(","))]


def release_livery_parts(T):
    """Livery-specific parts: drop their livery mask (exports pick the parts
    per paint scheme instead), so they are whole for baking and export."""
    out = [o for o in model_meshes(T) if o.get("liveries")]
    for o in out:
        o.driver_remove('modifiers["Livery"].invert_vertex_group')
        md = o.modifiers.get("Livery")
        if md is not None:
            o.modifiers.remove(md)
    return out


def select(objs, active=None):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or (objs[0] if objs else None)


def unique_meshes(objs):
    """One object per mesh (parts placed twice share their mesh)."""
    seen, out = set(), []
    for o in objs:
        if o.data not in seen:
            seen.add(o.data)
            out.append(o)
    return out


def body_objects(T):
    """Objects carrying a painted body material, one per mesh: shared
    meshes (symmetric copies) get the same baked texels, which is right
    when the paint schemes are symmetric in the same way."""
    return unique_meshes([o for o in model_meshes(T)
                          if any(m is not None and m.name in T.body for m in o.data.materials)])


def save_pixels(img, path, gray=False, quality=92):
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    a = (np.clip(px.reshape(h, w, 4)[::-1, :, :3], 0, 1) * 255 + 0.5).astype(np.uint8)
    if gray:
        Image.fromarray(a[..., 0], "L").save(path, optimize=True)
    else:
        Image.fromarray(a, "RGB").save(path, quality=quality, subsampling=0)
    return path


# ---------------------------------------------------------------------------
# bake
# ---------------------------------------------------------------------------

def unwrap_body(objs, T, margin=0.003, angle=55.0):
    """Non-overlapping UV ('UV_Bake') for every face painted with a body
    material, packed together across all objects (shell, doors, lips...)."""
    for o in objs:
        uv = o.data.uv_layers.get("UV_Bake") or o.data.uv_layers.new(name="UV_Bake")
        o.data.uv_layers.active = uv
    select(objs)
    bpy.ops.object.mode_set(mode="EDIT")
    for o in objs:
        bm = bmesh.from_edit_mesh(o.data)
        idx = {i for i, m in enumerate(o.data.materials) if m is not None and m.name in T.body}
        for f in bm.faces:
            f.select = f.material_index in idx
        bmesh.update_edit_mesh(o.data)
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def bake(objs, kind, img, samples, T, pass_filter=None, clear=True, margin=16):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.render.bake.margin = margin
    mats = {m for o in objs for m in o.data.materials if m is not None}
    dummy = bpy.data.images.get("_bake_dummy") or bpy.data.images.new("_bake_dummy", 16, 16)
    added = []
    for m in mats:
        nt = m.node_tree
        nd = nt.nodes.new("ShaderNodeTexImage")
        nd.image = img if m.name in T.body else dummy
        for n in nt.nodes:
            n.select = False
        nd.select = True
        nt.nodes.active = nd
        added.append((nt, nd))
    select(objs)
    kw = dict(type=kind, uv_layer="UV_Bake", margin=margin, use_clear=clear, target="IMAGE_TEXTURES")
    if pass_filter:
        kw["pass_filter"] = pass_filter
    bpy.ops.object.bake(**kw)
    for nt, nd in added:
        nt.nodes.remove(nd)


def bake_all(objs, tex_dir, res, T, samples=16):
    os.makedirs(tex_dir, exist_ok=True)
    out = {"color": {}}
    sc = bpy.context.scene
    for i, key in enumerate(T.liveries):
        sc["livery"] = i
        img = bpy.data.images.new(f"bake_col_{key}", res, res, alpha=False)
        t = time.time()
        bake(objs, "DIFFUSE", img, samples, T, {"COLOR"})
        out["color"][key] = save_pixels(img, os.path.join(tex_dir, f"{T.prefix}_body_{key}_basecolor.jpg"))
        bpy.data.images.remove(img)
        log(f"baked base colour {key} {time.time() - t:.0f}s")
    sc["livery"] = 0
    img = bpy.data.images.new("bake_rough", res, res, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    bake(objs, "ROUGHNESS", img, 4, T)
    out["rough"] = save_pixels(img, os.path.join(tex_dir, f"{T.prefix}_body_roughness.png"), gray=True)
    bpy.data.images.remove(img)
    r2 = max(1024, res // 2)
    img = bpy.data.images.new("bake_ao", r2, r2, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    t = time.time()
    # AO is shared by every paint scheme: bake it without the livery-only
    # parts (no phantom contact shadow where they are absent), then bake
    # those parts on their own into their (separate) islands
    extra = [o for o in objs if o.get("liveries")]
    for o in extra:
        o.hide_render = True
    bake([o for o in objs if o not in extra], "AO", img, 32, T)
    for o in extra:
        o.hide_render = False
    if extra:
        bake(extra, "AO", img, 32, T, clear=False, margin=3)
    out["ao"] = save_pixels(img, os.path.join(tex_dir, f"{T.prefix}_body_ao.png"), gray=True)
    bpy.data.images.remove(img)
    log(f"baked roughness + AO {time.time() - t:.0f}s")
    return out


# ---------------------------------------------------------------------------
# glTF-friendly materials
# ---------------------------------------------------------------------------

def _gltf_output_group():
    g = bpy.data.node_groups.get("glTF Material Output")
    if g is None:
        g = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        g.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    return g


def reset_material(m):
    """Clear a material to a bare Principled BSDF; returns (node tree, bsdf)."""
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(b.outputs[0], o.inputs[0])
    return nt, b


def image_node(nt, path, cs="sRGB", uv="UVMap"):
    u = nt.nodes.new("ShaderNodeUVMap")
    u.uv_map = uv
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(path, check_existing=True)
    t.image.colorspace_settings.name = cs
    nt.links.new(u.outputs[0], t.inputs[0])
    return t


def set_body_textures(m, col, rough, ao, coat=0.12):
    nt, b = reset_material(m)
    nt.links.new(image_node(nt, col).outputs[0], b.inputs["Base Color"])
    nt.links.new(image_node(nt, rough, "Non-Color").outputs[0], b.inputs["Roughness"])
    b.inputs["Metallic"].default_value = 0.0
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.2
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(image_node(nt, ao, "Non-Color").outputs[0], sep.inputs[0])
    g = nt.nodes.new("ShaderNodeGroup")
    g.node_tree = _gltf_output_group()
    nt.links.new(sep.outputs[0], g.inputs["Occlusion"])


def tinted(src, tint, dst_dir):
    os.makedirs(dst_dir, exist_ok=True)
    name = os.path.splitext(os.path.basename(src))[0]
    tag = "" if tuple(tint) == (1, 1, 1) else "_t" + "_".join(f"{t:.2f}" for t in tint)
    dst = os.path.join(dst_dir, f"{name}{tag}.jpg")
    if not os.path.exists(dst):
        a = np.asarray(Image.open(src).convert("RGB")).astype(np.float32) / 255.0
        lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4) * np.asarray(tint, np.float32)
        lin = np.clip(lin, 0, 1)
        s = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)
        Image.fromarray((s * 255 + 0.5).astype(np.uint8)).save(dst, quality=90)
    return dst


def split_wheel_treads(T):
    """Polished running surface as its own material (the Cycles shader does
    this procedurally by radius)."""
    tread = bl.principled("Wheel_Tread", (0.62, 0.60, 0.58), 0.22, 1.0)
    r0, r1 = T.tread_r
    for o in unique_meshes(model_meshes(T)):
        names = [m.name if m else "" for m in o.data.materials]
        if "Wheel_Steel" not in names:
            continue
        iw = names.index("Wheel_Steel")
        o.data.materials.append(tread)
        it = len(o.data.materials) - 1
        for p in o.data.polygons:
            if p.material_index != iw:
                continue
            c, n = p.center, p.normal
            r = math.hypot(c.x, c.z)
            if r > 1e-6 and r0 < r < r1 and (n.x * c.x + n.z * c.z) / r > 0.6:
                p.material_index = it


def gameify_materials(tex_dir, T):
    for m in list(bpy.data.materials):
        if not m.use_nodes or m.name in T.body:
            continue
        if "exp_tex" in m:
            path = tinted(m["exp_tex"], list(m["exp_tint"]), tex_dir)
            rough, metal = float(m["exp_rough"]), float(m["exp_metal"])
            nt, b = reset_material(m)
            nt.links.new(image_node(nt, path).outputs[0], b.inputs["Base Color"])
            b.inputs["Roughness"].default_value = rough
            b.inputs["Metallic"].default_value = metal
        elif m.get("exp_wheel"):
            nt, b = reset_material(m)
            b.inputs["Base Color"].default_value = (0.20, 0.14, 0.10, 1)
            b.inputs["Roughness"].default_value = 0.6
            b.inputs["Metallic"].default_value = 0.5
        elif m.name in T.glass:
            b = m.node_tree.nodes.get("Principled BSDF")
            b.inputs["Transmission Weight"].default_value = 0.0
            b.inputs["Alpha"].default_value = 0.15 if m.name in T.lens else 0.28
            b.inputs["Roughness"].default_value = 0.05
            m.surface_render_method = "BLENDED"


# ---------------------------------------------------------------------------
# exports
# ---------------------------------------------------------------------------

def export_glb(path, objs, T):
    select(objs + [bpy.data.objects[T.root]])
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True,
                              export_texcoords=True, export_normals=True, export_materials="EXPORT",
                              export_image_format="AUTO", export_cameras=False, export_lights=False,
                              export_yup=True, export_extras=False, export_animations=False,
                              export_attributes=False)
    log("wrote", path, f"{os.path.getsize(path) / 1e6:.1f} MB")


def export_fbx(path, objs, T):
    select(objs + [bpy.data.objects[T.root]])
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"EMPTY", "MESH"},
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", use_mesh_modifiers=True,
                             mesh_smooth_type="FACE", add_leaf_bones=False, bake_anim=False, path_mode="COPY",
                             embed_textures=True, axis_forward="-Z", axis_up="Y")
    log("wrote", path, f"{os.path.getsize(path) / 1e6:.1f} MB")


def game_exports(out_dir, bake_res, T):
    """Bake the body, then write game/<prefix>_<livery>.glb (+ _lod1.glb)
    for every paint scheme and game/<prefix>.fbx for the first one."""
    gdir = os.path.join(out_dir, "game")
    tdir = os.path.join(gdir, "textures")
    os.makedirs(tdir, exist_ok=True)
    release_livery_parts(T)
    bobjs = body_objects(T)
    log("body objects:", [o.name for o in bobjs])
    (T.unwrap or unwrap_body)(bobjs, T)
    baked = bake_all(bobjs, tdir, bake_res, T)
    # body: baked UV becomes the only UV set
    for o in bobjs:
        uvl = o.data.uv_layers
        uvl.remove(uvl["UVMap"])
        uvl["UV_Bake"].name = "UVMap"
    split_wheel_treads(T)
    gameify_materials(tdir, T)
    body_ms = [bpy.data.materials[n] for n in T.body]
    allm = model_meshes(T)
    ext = model_meshes(T, interior=False)

    def scheme(key):
        for m in body_ms:
            set_body_textures(m, baked["color"][key], baked["rough"], baked["ao"])
        if T.on_livery is not None:
            T.on_livery(key)

    for i, key in enumerate(T.liveries):
        scheme(key)
        export_glb(os.path.join(gdir, f"{T.prefix}_{key}.glb"), for_livery(allm, key), T)
        if i == 0:
            export_fbx(os.path.join(gdir, f"{T.prefix}.fbx"), for_livery(allm, key), T)
    # LOD1: exterior only, merged per category (bogies: frame with its parts,
    # wheelsets kept separate so they can still spin), decimated
    lod = lod1_objects(ext, T)
    for key in T.liveries:
        scheme(key)
        export_glb(os.path.join(gdir, f"{T.prefix}_{key}_lod1.glb"), for_livery(lod, key), T)
    for o in lod:
        me = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(me)
    bpy.data.collections.remove(bpy.data.collections[f"{T.root}_LOD1"])


def bogie_of(o):
    while o is not None and o.get("part") not in ("BogieFrame",) and not o.get("bogie_frame"):
        o = o.parent
    return o


def lod1_objects(ext, T):
    """Merged, decimated copies of the exterior parts for the light LOD."""
    coll = bl.collection(f"{T.root}_LOD1")
    root = bpy.data.objects[T.root]
    groups = {}
    for o in ext:
        if o.get("liveries"):
            key = f"{T.root}_Livery_" + o["liveries"].replace(",", "_")
        elif o.get("part") == "Wheelset" or o.get("wheelset"):
            key = o.name
        elif o.get("category") == "bogies":
            key = bogie_of(o).name
        else:
            key = f"{T.root}_" + o.get("category", "misc").title()
        groups.setdefault(key, []).append(o)
    out, frames = [], {}
    for key, objs in groups.items():
        objs.sort(key=lambda o: bogie_of(o) is not o)     # the frame keeps its pivot
        copies = []
        for o in objs:
            c = o.copy()
            c.data = o.data.copy()
            coll.objects.link(c)
            c.parent = None
            c.matrix_world = o.matrix_world.copy()
            copies.append(c)
        bpy.context.view_layer.update()
        j = bl.join(copies, key + "_LOD1")
        if objs[0].get("liveries"):
            j["liveries"] = objs[0]["liveries"]
        n = len(j.data.polygons)
        if n >= 300:
            md = j.modifiers.new("LOD1", "DECIMATE")
            md.ratio = T.body_ratio if key == f"{T.root}_Body" else T.other_ratio
            md.use_collapse_triangulate = True
            bl.apply_modifiers(j)
        out.append(j)
        if bogie_of(objs[0]) is objs[0]:
            frames[objs[0].name] = j
    for j in out:
        src = bpy.data.objects.get(j.name[:-5])
        ws = src is not None and (src.get("part") == "Wheelset" or src.get("wheelset"))
        bog = bogie_of(src.parent) if ws else None
        bl.parent(j, frames[bog.name] if bog is not None else root)
    log("LOD1 objects:", len(out), "triangles:",
        sum(len(o.data.polygons) for o in out))
    return out


# ---------------------------------------------------------------------------
# 3D print
# ---------------------------------------------------------------------------

SKIP_PRINT_MATS = ("Glass", "LED", "Headlight_Lens", "Headlight_On", "Headlight_Off", "TailLight", "Rubber",
                   "Lamp_Reflector", "Label", "Fare", "Gauge", "Advert", "Black_Plastic", "Antenna")


def components_filtered(ob, minf, name, coll, relief=None, skip=SKIP_PRINT_MATS):
    """World-space copy of ob without faces in non-printable materials
    (glass, lamps, rubber...) and without loose parts that cannot be printed:
    wire-like parts (2nd-smallest extent < minf: handrails, wiper arms) and
    paper-thin plates (smallest extent < relief)."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    names = [m.name if m else "" for m in ob.data.materials]
    bad = {i for i, n in enumerate(names) if any(k in n for k in skip)}
    if bad:
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in bad], context="FACES")
    bm.verts.ensure_lookup_table()
    seen = set()
    drop = []
    for v in bm.verts:
        if v.index in seen:
            continue
        comp, stack = [], [v]
        seen.add(v.index)
        while stack:
            a = stack.pop()
            comp.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b.index not in seen:
                    seen.add(b.index)
                    stack.append(b)
        lo = [min(p.co[i] for p in comp) for i in range(3)]
        hi = [max(p.co[i] for p in comp) for i in range(3)]
        d = sorted(h - l for h, l in zip(hi, lo))
        if d[1] < minf or d[0] < (relief if relief is not None else minf / 3):
            drop += comp
    if drop:
        bmesh.ops.delete(bm, geom=drop, context="VERTS")
    if not bm.verts:
        bm.free()
        return None
    return bl.from_bm(name, bm, coll)


def printable(objs, minf, coll, skip=SKIP_PRINT_MATS):
    out = []
    for o in objs:
        if o.type != "MESH" or not o.data.materials:
            continue
        c = components_filtered(o, minf, o.name + "_print", coll, skip=skip)
        if c is not None:
            out.append(c)
    return out


def split_through(ob, xs=(), ys=(), zs=()):
    """Bisect the mesh along outlines before engraving them.  A groove that
    crosses an original face completely splits it into separate pieces, and
    Blender then rebuilds those as one self-touching polygon (a dark sliver
    at the corner); with face edges on the groove centre lines every piece
    stays in one part."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for vals, no in ((xs, (1, 0, 0)), (ys, (0, 1, 0)), (zs, (0, 0, 1))):
        for v in vals:
            co = [0.0, 0.0, 0.0]
            co[no.index(1)] = v
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-6, plane_co=co,
                                   plane_no=no)
    bm.to_mesh(ob.data)
    bm.free()


def write_stl(objs, path, scale):
    ob = bl.join(objs, os.path.basename(path))
    f = 1000.0 / scale
    ob.data.transform(Matrix.Scale(f, 4))
    vs = [v.co for v in ob.data.vertices]
    cx = (min(v.x for v in vs) + max(v.x for v in vs)) / 2
    cy = (min(v.y for v in vs) + max(v.y for v in vs)) / 2
    z0 = min(v.z for v in vs)
    ob.data.transform(Matrix.Translation((-cx, -cy, -z0)))
    ob.matrix_world = Matrix.Identity(4)
    # boolean results contain keyhole n-gons (a face around a hole); triangulate
    # them here with ear clipping, the exporter's own fill can fold them
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method="BEAUTY",
                          ngon_method="EAR_CLIP")
    bm.to_mesh(ob.data)
    bm.free()
    select([ob])
    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True, global_scale=1.0, apply_modifiers=True,
                          ascii_format=False)
    dims = [max(v.co[i] for v in ob.data.vertices) for i in range(3)]
    log("wrote", os.path.basename(path), "size mm", [round(d * (2 if i < 2 else 1), 1) for i, d in enumerate(dims)],
        f"{len(ob.data.polygons)} faces")
    return ob


# ---------------------------------------------------------------------------
# parts library
# ---------------------------------------------------------------------------

def write_parts_library(car, lib_dir, name, md_name, blend_name):
    """Every part type of `car` once, at its own origin, as an asset of the
    Blender Asset Browser (<lib_dir>/<name>), plus a list of the parts
    (<lib_dir>/<md_name>)."""
    from lib import parts
    from lib.car import CATALOGS
    objs = [o for o in car.objs if o.type == "MESH"]
    cats = {k: CATALOGS.get(k, f"Train/{v}") for k, v in car.categories}
    path, n = parts.write_library(objs, os.path.join(lib_dir, name), cats, train=car.train)
    rows = {}
    for o in objs:
        r = rows.setdefault(o.get("part", o.data.name), {"cat": o.get("category", ""), "n": 0, "names": []})
        r["n"] += 1
        r["names"].append(o.name)
        if "dims" not in r:
            vs = [v.co for v in o.data.vertices]
            r["dims"] = [max(v[i] for v in vs) - min(v[i] for v in vs) for i in range(3)]
    order = [k for k, _ in car.categories]
    lines = [f"# {car.train} parts ({name})", "",
             "Each part type once, origin at its mounting point (see blender/lib/parts/__init__.py).",
             "", f"| asset | category | size x×y×z (m) | used | objects in {blend_name} |",
             "| --- | --- | --- | --- | --- |"]
    for k, r in sorted(rows.items(), key=lambda kv: (order.index(kv[1]["cat"]) if kv[1]["cat"] in order else 99, kv[0])):
        d = "×".join(f"{x:.2f}" for x in r["dims"])
        names = ", ".join(r["names"][:4]) + (" …" if len(r["names"]) > 4 else "")
        lines.append(f"| {k} | {r['cat']} | {d} | {r['n']} | {names} |")
    with open(os.path.join(lib_dir, md_name), "w") as f:
        f.write("\n".join(lines) + "\n")
    return path, n
