"""Game-engine (.glb / .fbx, LOD1) and 3D-print (.stl) exports for KiHa 101.

Run:  python3 blender/kiha101/export.py [--out models/kiha101] [--tex 8192] [--bake 4096]
                                        [--skip-game] [--skip-print]

1. builds the model and saves the Cycles master  <out>/kiha101.blend
2. game: unique UV for the painted body, bakes the procedural weathering per
   paint scheme (base colour) plus roughness and ambient occlusion, converts
   every material to plain glTF-compatible PBR and writes
     game/kiha101_<livery>.glb      (LOD0, one file per paint scheme)
     game/kiha101_<livery>_lod1.glb (exterior only, decimated)
     game/kiha101.fbx               (default scheme, textures embedded)
3. print: solid/hollow printable parts at 1/80 and 1/150 in millimetres
     print/kiha101_1-80_body.stl, _underframe.stl, _bogie_DT59.stl, _bogie_TR243.stl
"""
import argparse
import math
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import bpy  # noqa: E402  (must come before bmesh/mathutils)
import bmesh  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix  # noqa: E402
from PIL import Image  # noqa: E402

from lib import bl  # noqa: E402
from kiha101 import body, livery as LV, spec as S  # noqa: E402
from kiha101 import build as B  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))
BODY = "KiHa101_Body"
GLASS = ("Glass_Side", "Glass_Front", "Headlight_Lens")


def log(*a):
    print("[export]", *a, flush=True)


# ---------------------------------------------------------------------------
# scene helpers
# ---------------------------------------------------------------------------

def coll_objs(name):
    c = bpy.data.collections.get(name)
    return list(c.all_objects) if c else []


def model_meshes(interior=True):
    obs = [o for o in coll_objs("KiHa101") if o.type == "MESH"]
    if not interior:
        inter = set(coll_objs("KiHa101_Interior"))
        obs = [o for o in obs if o not in inter]
    return obs


def for_livery(objs, key=None):
    """Drop parts that belong to other paint schemes (custom property
    'liveries', e.g. the KiHa 100-0 corner plates); key None drops every
    livery-specific part."""
    return [o for o in objs if not o.get("liveries") or (key is not None and key in o["liveries"].split(","))]


def release_livery_parts():
    """Livery-specific parts: drop their livery mask (exports pick the parts
    per paint scheme instead), so they are whole for baking and export."""
    out = [o for o in model_meshes() if o.get("liveries")]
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


def body_objects():
    """Objects carrying the painted body material, one per mesh: shared
    meshes (point-symmetric copies) get the same baked texels, which is
    right because the paint schemes are point-symmetric."""
    return unique_meshes([o for o in model_meshes() if any(m is not None and m.name == BODY for m in o.data.materials)])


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

def unwrap_body(objs, margin=0.003):
    """Non-overlapping UV ('UV_Bake') for every face painted with the body
    material, packed together across all objects (shell, doors, lips...)."""
    for o in objs:
        uv = o.data.uv_layers.get("UV_Bake") or o.data.uv_layers.new(name="UV_Bake")
        o.data.uv_layers.active = uv
    select(objs)
    bpy.ops.object.mode_set(mode="EDIT")
    for o in objs:
        bm = bmesh.from_edit_mesh(o.data)
        idx = {i for i, m in enumerate(o.data.materials) if m is not None and m.name == BODY}
        for f in bm.faces:
            f.select = False
        for f in bm.faces:
            if f.material_index in idx:
                f.select = True
        bmesh.update_edit_mesh(o.data)
    bpy.ops.uv.smart_project(angle_limit=math.radians(55), island_margin=margin, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def bake(objs, kind, img, samples, pass_filter=None, clear=True, margin=16):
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
        nd.image = img if m.name == BODY else dummy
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


def bake_all(objs, tex_dir, res, samples=16):
    os.makedirs(tex_dir, exist_ok=True)
    out = {"color": {}}
    sc = bpy.context.scene
    for i, key in enumerate(LV.LIVERY_ORDER):
        sc["livery"] = i
        img = bpy.data.images.new(f"bake_col_{key}", res, res, alpha=False)
        t = time.time()
        bake(objs, "DIFFUSE", img, samples, {"COLOR"})
        out["color"][key] = save_pixels(img, os.path.join(tex_dir, f"kiha101_body_{key}_basecolor.jpg"))
        bpy.data.images.remove(img)
        log(f"baked base colour {key} {time.time() - t:.0f}s")
    sc["livery"] = 0
    img = bpy.data.images.new("bake_rough", res, res, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    bake(objs, "ROUGHNESS", img, 4)
    out["rough"] = save_pixels(img, os.path.join(tex_dir, "kiha101_body_roughness.png"), gray=True)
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
    bake([o for o in objs if o not in extra], "AO", img, 32)
    for o in extra:
        o.hide_render = False
    if extra:
        bake(extra, "AO", img, 32, clear=False, margin=3)
    out["ao"] = save_pixels(img, os.path.join(tex_dir, "kiha101_body_ao.png"), gray=True)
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


def _reset(m):
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(b.outputs[0], o.inputs[0])
    return nt, b


def _image(nt, path, cs="sRGB", uv="UVMap"):
    u = nt.nodes.new("ShaderNodeUVMap")
    u.uv_map = uv
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(path, check_existing=True)
    t.image.colorspace_settings.name = cs
    nt.links.new(u.outputs[0], t.inputs[0])
    return t


def set_body_textures(m, col, rough, ao):
    nt, b = _reset(m)
    nt.links.new(_image(nt, col).outputs[0], b.inputs["Base Color"])
    nt.links.new(_image(nt, rough, "Non-Color").outputs[0], b.inputs["Roughness"])
    b.inputs["Metallic"].default_value = 0.0
    b.inputs["Coat Weight"].default_value = 0.12
    b.inputs["Coat Roughness"].default_value = 0.2
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(_image(nt, ao, "Non-Color").outputs[0], sep.inputs[0])
    g = nt.nodes.new("ShaderNodeGroup")
    g.node_tree = _gltf_output_group()
    nt.links.new(sep.outputs[0], g.inputs["Occlusion"])


def _tinted(src, tint, dst_dir):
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


def split_wheel_treads():
    """Polished running surface as its own material (the Cycles shader does
    this procedurally by radius)."""
    tread = bl.principled("Wheel_Tread", (0.62, 0.60, 0.58), 0.22, 1.0)
    for o in unique_meshes(model_meshes()):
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
            if r > 1e-6 and 0.405 < r < 0.44 and (n.x * c.x + n.z * c.z) / r > 0.6:
                p.material_index = it


def gameify_materials(tex_dir):
    for m in list(bpy.data.materials):
        if not m.use_nodes or m.name == BODY:
            continue
        if "exp_tex" in m:
            path = _tinted(m["exp_tex"], list(m["exp_tint"]), tex_dir)
            rough, metal = float(m["exp_rough"]), float(m["exp_metal"])
            nt, b = _reset(m)
            nt.links.new(_image(nt, path).outputs[0], b.inputs["Base Color"])
            b.inputs["Roughness"].default_value = rough
            b.inputs["Metallic"].default_value = metal
        elif m.get("exp_wheel"):
            nt, b = _reset(m)
            b.inputs["Base Color"].default_value = (0.20, 0.14, 0.10, 1)
            b.inputs["Roughness"].default_value = 0.6
            b.inputs["Metallic"].default_value = 0.5
        elif m.name in GLASS:
            b = m.node_tree.nodes.get("Principled BSDF")
            b.inputs["Transmission Weight"].default_value = 0.0
            b.inputs["Alpha"].default_value = 0.28 if m.name != "Headlight_Lens" else 0.15
            b.inputs["Roughness"].default_value = 0.05
            m.surface_render_method = "BLENDED"


def set_gangdoor(key):
    m = bpy.data.materials["GangwayDoor_Paint"]
    nt, b = _reset(m)
    b.inputs["Base Color"].default_value = (*bl.srgb_to_lin(LV.LIVERIES[key]["gangdoor"]), 1.0)
    b.inputs["Roughness"].default_value = 0.38
    b.inputs["Coat Weight"].default_value = 0.1


# ---------------------------------------------------------------------------
# exports
# ---------------------------------------------------------------------------

def export_glb(path, objs):
    select(objs + [bpy.data.objects["KiHa101"]])
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True,
                              export_texcoords=True, export_normals=True, export_materials="EXPORT",
                              export_image_format="AUTO", export_cameras=False, export_lights=False,
                              export_yup=True, export_extras=False, export_animations=False,
                              export_attributes=False)
    log("wrote", path, f"{os.path.getsize(path) / 1e6:.1f} MB")


def export_fbx(path, objs):
    select(objs + [bpy.data.objects["KiHa101"]])
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"EMPTY", "MESH"},
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", use_mesh_modifiers=True,
                             mesh_smooth_type="FACE", add_leaf_bones=False, bake_anim=False, path_mode="COPY",
                             embed_textures=True, axis_forward="-Z", axis_up="Y")
    log("wrote", path, f"{os.path.getsize(path) / 1e6:.1f} MB")


def game_exports(out_dir, bake_res):
    gdir = os.path.join(out_dir, "game")
    tdir = os.path.join(gdir, "textures")
    os.makedirs(tdir, exist_ok=True)
    release_livery_parts()
    bobjs = body_objects()
    log("body objects:", [o.name for o in bobjs])
    unwrap_body(bobjs)
    baked = bake_all(bobjs, tdir, bake_res)
    # body: baked UV becomes the only UV set
    for o in bobjs:
        uvl = o.data.uv_layers
        uvl.remove(uvl["UVMap"])
        uvl["UV_Bake"].name = "UVMap"
    split_wheel_treads()
    gameify_materials(tdir)
    body_m = bpy.data.materials[BODY]
    allm = model_meshes()
    ext = model_meshes(interior=False)
    for i, key in enumerate(LV.LIVERY_ORDER):
        set_body_textures(body_m, baked["color"][key], baked["rough"], baked["ao"])
        set_gangdoor(key)
        export_glb(os.path.join(gdir, f"kiha101_{key}.glb"), for_livery(allm, key))
        if i == 0:
            export_fbx(os.path.join(gdir, "kiha101.fbx"), for_livery(allm, key))
    # LOD1: exterior only, merged per category (bogies: frame with its parts,
    # wheelsets kept separate so they can still spin), decimated
    lod = lod1_objects(ext)
    for key in LV.LIVERY_ORDER:
        set_body_textures(body_m, baked["color"][key], baked["rough"], baked["ao"])
        set_gangdoor(key)
        export_glb(os.path.join(gdir, f"kiha101_{key}_lod1.glb"), for_livery(lod, key))
    for o in lod:
        me = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(me)
    bpy.data.collections.remove(bpy.data.collections["KiHa101_LOD1"])


def _bogie_of(o):
    while o is not None and o.get("part") != "BogieFrame":
        o = o.parent
    return o


def lod1_objects(ext):
    """Merged, decimated copies of the exterior parts for the light LOD."""
    coll = bl.collection("KiHa101_LOD1")
    root = bpy.data.objects["KiHa101"]
    groups = {}
    for o in ext:
        if o.get("liveries"):
            key = "KiHa101_Livery_" + o["liveries"].replace(",", "_")
        elif o.get("part") == "Wheelset":
            key = o.name
        elif o.get("category") == "bogies":
            key = _bogie_of(o).name
        else:
            key = "KiHa101_" + o.get("category", "misc").title()
        groups.setdefault(key, []).append(o)
    out, frames = [], {}
    for key, objs in groups.items():
        objs.sort(key=lambda o: o.get("part") != "BogieFrame")     # the frame keeps its pivot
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
            md.ratio = 0.5 if key == "KiHa101_Body" else 0.3
            md.use_collapse_triangulate = True
            bl.apply_modifiers(j)
        out.append(j)
        if objs[0].get("part") == "BogieFrame":
            frames[objs[0].name] = j
    for j in out:
        src = bpy.data.objects.get(j.name[:-5])
        bog = _bogie_of(src.parent) if src is not None and src.get("part") == "Wheelset" else None
        bl.parent(j, frames[bog.name] if bog is not None else root)
    log("LOD1 objects:", len(out), "triangles:",
        sum(len(o.data.polygons) for o in out))
    return out


# ---------------------------------------------------------------------------
# 3D print
# ---------------------------------------------------------------------------

SKIP_PRINT_MATS = ("Glass", "LED", "Headlight_Lens", "Headlight_On", "Headlight_Off", "TailLight", "Rubber",
                   "Lamp_Reflector", "Label", "Fare", "Gauge", "Advert", "Black_Plastic", "Antenna")


def _components_filtered(ob, minf, name, coll, relief=None, skip=SKIP_PRINT_MATS):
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


def _printable(objs, minf, coll, skip=SKIP_PRINT_MATS):
    out = []
    for o in objs:
        if o.type != "MESH" or not o.data.materials:
            continue
        c = _components_filtered(o, minf, o.name + "_print", coll, skip=skip)
        if c is not None:
            out.append(c)
    return out


def _split_through(ob, xs=(), ys=(), zs=()):
    """Bisect the mesh along the door outlines before engraving them.  A groove
    that crosses an original face completely splits it into separate pieces,
    and Blender then rebuilds those as one self-touching polygon (a dark
    sliver at the corner); with face edges on the groove centre lines every
    piece stays in one part."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for x in xs:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-6, plane_co=(x, 0, 0),
                               plane_no=(1, 0, 0))
    for y in ys:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-6, plane_co=(0, y, 0),
                               plane_no=(0, 1, 0))
    for z in zs:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-6, plane_co=(0, 0, z),
                               plane_no=(0, 0, 1))
    bm.to_mesh(ob.data)
    bm.free()


def _write_stl(objs, path, scale):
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


def print_parts(out_dir, scale, wall_mm=1.0, min_mm=0.4, clearance_mm=0.15, plate_mm=1.6):
    pdir = os.path.join(out_dir, "print")
    os.makedirs(pdir, exist_ok=True)
    k = 1000.0 / scale            # mm per real metre at this scale
    t, minf, clr, pt = wall_mm / k, min_mm / k, clearance_mm / k, plate_mm / k
    coll = bl.collection(f"Print_1_{scale}")
    tag = f"kiha101_1-{scale}"

    # --- body shell: printable wall thickness, open bottom, window apertures
    # (for clear glazing), engraved door outlines
    xs = sorted(set(round(i * 0.75 - 7.5, 3) for i in range(21)))
    shell = body.outer_solid(coll, extra_x=xs)
    ca, cb = body.column_block(coll, "pcolA"), body.column_block(coll, "pcolB")
    bl.transform_mesh(ca, body._rotz180())
    bl.boolean(shell, [ca, cb], "UNION")
    ew = max(t, S.END_WALL)
    cav = body.inner_solid(coll, wall=t, end_wall=ew, open_bottom=S.ZB - 0.3, name="pcav")
    bl.boolean(shell, [cav], "DIFFERENCE")
    doors = [o for o in body.side_openings() if o[0].startswith("door") or o[0] == "crew_door"]
    _split_through(shell, xs=sorted({x for o in doors for x in (o[2], o[3])}),
                   zs=sorted({z for o in doors for z in (o[4], o[5])}))
    cut = []
    for (nm, side, x0, x1, z0, z1, r) in body.side_openings():
        cx = (x0 + x1) / 2
        if nm.startswith("door") or nm == "crew_door":
            ww, wz = (0.29, (1.96, 2.89, 0.06)) if nm.startswith("door") else (0.15, (2.07, 2.86, 0.05))
            cut.append(body._cutter_side(coll, cx - ww, cx + ww, wz[0], wz[1], wz[2], side))
            # door outline groove (0.3 mm wide/deep at scale)
            g = max(0.3 / k, 0.012)
            ring = bl.ring_prism("groove", coll, bl.rrect(x1 - x0 + g, z1 - z0 + g, r + g / 2, 4, cx, (z0 + z1) / 2),
                                 bl.rrect(x1 - x0 - g, z1 - z0 - g, max(0.004, r - g / 2), 4, cx, (z0 + z1) / 2),
                                 "XZ", -g, 0.2)
            body._conform_side(ring, side, 0.0)
            cut.append(ring)
        else:
            cut.append(body._cutter_side(coll, x0, x1, z0, z1, r, side))
    for (nm, e, y0, y1, z0, z1, r) in body.end_openings():
        if nm.startswith("front_window"):
            cut.append(body._cutter_end(coll, y0, y1, z0, z1, r, e))
    ww, wz0, wz1 = S.GANG_WIN
    for e in (1, -1):
        cut.append(body._cutter_end(coll, -ww, ww, wz0, wz1, 0.07, e))
    bl.boolean(shell, cut, "DIFFERENCE")
    # (livery-only parts such as the KiHa 100-0 corner plates are left out)
    parts = [shell] + _printable(for_livery(coll_objs("KiHa101_Front") + coll_objs("KiHa101_Side") +
                                            coll_objs("KiHa101_Roof")), minf, coll)
    _write_stl(parts, os.path.join(pdir, f"{tag}_body.stl"), scale)

    # --- underframe: floor plate fitting the open bottom + underfloor gear +
    # bogie pivot bosses (hole for an M2 / 1.6 mm self-tapping screw)
    plate_cav = body.inner_solid(coll, wall=t + clr, end_wall=ew + clr, open_bottom=S.ZB - 0.3, name="pplate")
    slab = bl.box_minmax("slab", coll, (-S.XE - 1, -3, S.ZB), (S.XE + 1, 3, S.ZB + pt))
    bl.boolean(plate_cav, [slab], "INTERSECT")
    bosses = []
    for xb in (-S.BOGIE_X, S.BOGIE_X):
        boss = bl.cyl("boss", coll, 3.0 / k, S.ZB + pt / 2 - 0.80, (xb, 0, (S.ZB + pt / 2 + 0.80) / 2), "Z", 32)
        hole = bl.cyl("hole", coll, 0.8 / k, 1.0, (xb, 0, S.ZB), "Z", 24)
        bl.boolean(boss, [hole], "DIFFERENCE")
        bosses.append(boss)
    uf = _printable(coll_objs("KiHa101_Underfloor"), minf, coll)
    _write_stl([plate_cav] + bosses + uf, os.path.join(pdir, f"{tag}_underframe.stl"), scale)

    # --- bogie frames (wheelsets: use commercial ones of matching diameter)
    for nm, short in (("Bogie_A_DT59", "DT59"), ("Bogie_B_TR243", "TR243")):
        fr = bpy.data.objects.get(nm)
        if fr is None:
            continue
        objs = [fr] + [c for c in fr.children_recursive if c.get("part") != "Wheelset"]
        ps = _printable(objs, minf, coll, skip=tuple(k for k in SKIP_PRINT_MATS if k not in ("Rubber", "Black_Plastic")))
        if ps:
            _write_stl(ps, os.path.join(pdir, f"{tag}_bogie_{short}.stl"), scale)


# ---------------------------------------------------------------------------
# parts library
# ---------------------------------------------------------------------------

def write_parts_library(car, lib_dir, name="kiha101_parts.blend"):
    """Every part type once, at its own origin, as an asset of the
    Blender Asset Browser, plus a list of the parts (parts.md)."""
    from lib import parts
    from kiha101.car import CATALOGS, CATEGORIES
    objs = [o for o in car.objs if o.type == "MESH"]
    path, n = parts.write_library(objs, os.path.join(lib_dir, name), CATALOGS, train=car.train)
    rows = {}
    for o in objs:
        r = rows.setdefault(o.get("part", o.data.name), {"cat": o.get("category", ""), "n": 0, "names": []})
        r["n"] += 1
        r["names"].append(o.name)
        if "dims" not in r:
            vs = [v.co for v in o.data.vertices]
            r["dims"] = [max(v[i] for v in vs) - min(v[i] for v in vs) for i in range(3)]
    order = [k for k, _ in CATEGORIES]
    lines = [f"# {car.train} parts ({name})", "",
             "Each part type once, origin at its mounting point (see blender/lib/parts/__init__.py).",
             "", "| asset | category | size x×y×z (m) | used | objects in kiha101.blend |", "| --- | --- | --- | --- | --- |"]
    for k, r in sorted(rows.items(), key=lambda kv: (order.index(kv[1]["cat"]) if kv[1]["cat"] in order else 99, kv[0])):
        d = "×".join(f"{x:.2f}" for x in r["dims"])
        names = ", ".join(r["names"][:4]) + (" …" if len(r["names"]) > 4 else "")
        lines.append(f"| {k} | {r['cat']} | {d} | {r['n']} | {names} |")
    with open(os.path.join(lib_dir, "parts.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    return path, n


# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(REPO, "models", "kiha101"))
    ap.add_argument("--tex", type=int, default=8192)
    ap.add_argument("--bake", type=int, default=4096)
    ap.add_argument("--skip-game", action="store_true")
    ap.add_argument("--skip-print", action="store_true")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    a.out = os.path.abspath(a.out)      # texture paths must be absolute to be stored relative to the .blend
    t0 = time.time()
    res = B.build(a.out, a.tex, log)
    master = B.save(a.out)
    log("saved", master, f"{time.time() - t0:.0f}s")
    lib, n = write_parts_library(res["car"], os.path.join(os.path.dirname(a.out), "library"))
    log("parts library", lib, n, "assets")
    if not a.skip_game:
        game_exports(a.out, a.bake)
        log(f"game exports done {time.time() - t0:.0f}s")
    if not a.skip_print:
        bpy.ops.wm.open_mainfile(filepath=master)
        for sc in (80, 150):
            print_parts(a.out, sc)
        log(f"print exports done {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
