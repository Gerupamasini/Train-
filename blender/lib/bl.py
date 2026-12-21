"""Small helper layer over bpy/bmesh used by the train build scripts.

Units are metres. Axis convention for rolling stock:
  +X = car length (towards the "B" end / front cab), +Y = left side when
  travelling towards +X, +Z = up, Z = 0 is the top of rail.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

# ---------------------------------------------------------------------------
# scene / collections
# ---------------------------------------------------------------------------


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    return sc


def collection(name, parent=None):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
    p = parent if parent is not None else bpy.context.scene.collection
    if c.name not in p.children:
        p.children.link(c)
    return c


def link(ob, coll):
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    coll.objects.link(ob)
    return ob


# ---------------------------------------------------------------------------
# mesh creation
# ---------------------------------------------------------------------------


def from_bm(name, bm, coll, mat=None, smooth=None):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if mat is not None:
        me.materials.append(mat)
    if smooth is not None:
        shade(ob, smooth)
    return ob


def shade(ob, angle_deg=35.0):
    """Smooth shading with sharp edges above angle (angle<=0 -> flat)."""
    me = ob.data
    if angle_deg <= 0:
        me.shade_flat()
        return
    me.shade_smooth()
    bm = bmesh.new()
    bm.from_mesh(me)
    lim = math.radians(angle_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            a = e.link_faces[0].normal.angle(e.link_faces[1].normal, 0.0)
            e.smooth = a < lim
        else:
            e.smooth = False
    bm.to_mesh(me)
    bm.free()


def bevel_bm(bm, width, segments=2, edges=None, angle_deg=30.0, profile=0.5):
    if width <= 0:
        return
    if edges is None:
        lim = math.radians(angle_deg)
        edges = [e for e in bm.edges if len(e.link_faces) == 2
                 and e.link_faces[0].normal.angle(e.link_faces[1].normal, 0.0) > lim]
    if not edges:
        return
    bmesh.ops.bevel(bm, geom=edges, offset=width, offset_type="OFFSET",
                    segments=segments, profile=profile, affect="EDGES",
                    clamp_overlap=True, harden_normals=False)


def box(name, coll, size, center, mat=None, bevel=0.0, seg=2, smooth=40.0,
        rot=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size
    for v in bm.verts:
        v.co = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
    bevel_bm(bm, min(bevel, 0.49 * min(size)), seg)
    if rot is not None:
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0),
                         matrix=Matrix.Rotation(rot[0], 3, "X") @ Matrix.Rotation(rot[1], 3, "Y")
                         @ Matrix.Rotation(rot[2], 3, "Z") if len(rot) == 3 else rot)
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    return from_bm(name, bm, coll, mat, smooth)


def box_minmax(name, coll, mn, mx, mat=None, bevel=0.0, seg=2, smooth=40.0):
    c = [(a + b) / 2 for a, b in zip(mn, mx)]
    s = [abs(b - a) for a, b in zip(mn, mx)]
    return box(name, coll, s, c, mat, bevel, seg, smooth)


def rect_loft(name, coll, sections, center=(0.0, 0.0), mat=None, smooth=0.0):
    """Closed solid lofted through horizontal rectangles [(z, sx, sy)]
    (bottom to top), all centred on center (x, y)."""
    bm = bmesh.new()
    cx, cy = center
    loops = [[bm.verts.new((cx + px * sx / 2, cy + py * sy / 2, z))
              for px, py in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z, sx, sy in sections]
    bm.faces.new(list(reversed(loops[0])))
    bm.faces.new(loops[-1])
    for b, t in zip(loops[:-1], loops[1:]):
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((b[i], b[j], t[j], t[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return from_bm(name, bm, coll, mat, smooth)


def _axis_matrix(axis):
    if axis == "X":
        return Matrix.Rotation(math.radians(90), 3, "Y")
    if axis == "Y":
        return Matrix.Rotation(math.radians(-90), 3, "X")
    return Matrix.Identity(3)


def cyl(name, coll, r, depth, center, axis="Z", seg=24, mat=None, bevel=0.0,
        r2=None, smooth=40.0, bevel_seg=2):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg,
                          radius1=r, radius2=r if r2 is None else r2, depth=depth)
    if bevel > 0:
        caps = [e for e in bm.edges if len(e.link_faces) == 2 and
                e.link_faces[0].normal.angle(e.link_faces[1].normal, 0) > math.radians(50)]
        bevel_bm(bm, bevel, bevel_seg, edges=caps)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=_axis_matrix(axis))
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    return from_bm(name, bm, coll, mat, smooth)


def rrect(w, h, r, seg=4, cx=0.0, cy=0.0):
    """Rounded rectangle polygon (counter-clockwise), list of (u, v)."""
    r = max(0.0, min(r, w / 2 - 1e-5, h / 2 - 1e-5))
    pts = []
    corners = [(w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90),
               (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)]
    for (ox, oy, a0) in corners:
        if r <= 1e-6:
            pts.append((cx + ox, cy + oy))
            continue
        for i in range(seg + 1):
            a = math.radians(a0 + 90.0 * i / seg)
            pts.append((cx + ox + r * math.cos(a), cy + oy + r * math.sin(a)))
    return pts


def prism(name, coll, pts, plane, d0, d1, mat=None, bevel=0.0, seg=2, smooth=40.0):
    """Extrude 2D polygon. plane 'XZ' -> extrude along Y from d0 to d1,
    'YZ' -> along X, 'XY' -> along Z. pts are (a, b) in plane axes order."""
    bm = bmesh.new()

    def P(a, b, d):
        if plane == "XZ":
            return Vector((a, d, b))
        if plane == "YZ":
            return Vector((d, a, b))
        return Vector((a, b, d))

    v0 = [bm.verts.new(P(a, b, d0)) for a, b in pts]
    v1 = [bm.verts.new(P(a, b, d1)) for a, b in pts]
    n = len(pts)
    bm.faces.new(v0[::-1])
    bm.faces.new(v1)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v0[i], v0[j], v1[j], v1[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bevel_bm(bm, bevel, seg)
    return from_bm(name, bm, coll, mat, smooth)


def ring_prism(name, coll, outer, inner, plane, d0, d1, mat=None, smooth=40.0):
    """Frame: outer and inner loops (same vertex count) extruded."""
    assert len(outer) == len(inner)
    bm = bmesh.new()

    def P(a, b, d):
        if plane == "XZ":
            return Vector((a, d, b))
        if plane == "YZ":
            return Vector((d, a, b))
        return Vector((a, b, d))

    n = len(outer)
    o0 = [bm.verts.new(P(*p, d0)) for p in outer]
    o1 = [bm.verts.new(P(*p, d1)) for p in outer]
    i0 = [bm.verts.new(P(*p, d0)) for p in inner]
    i1 = [bm.verts.new(P(*p, d1)) for p in inner]
    for k in range(n):
        m = (k + 1) % n
        bm.faces.new((o0[k], o0[m], o1[m], o1[k]))
        bm.faces.new((i0[m], i0[k], i1[k], i1[m]))
        bm.faces.new((o1[k], o1[m], i1[m], i1[k]))
        bm.faces.new((o0[m], o0[k], i0[k], i0[m]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return from_bm(name, bm, coll, mat, smooth)


def revolve(name, coll, prof, center, axis="Y", seg=48, mat=None, smooth=30.0):
    """Revolve a closed profile [(r, a)] around an axis through center."""
    bm = bmesh.new()
    verts = [bm.verts.new((r, 0.0, a)) for r, a in prof]  # around Z first
    edges = [bm.edges.new((verts[i], verts[(i + 1) % len(verts)])) for i in range(len(verts))]
    bmesh.ops.spin(bm, geom=verts + edges, cent=(0, 0, 0), axis=(0, 0, 1),
                   angle=math.radians(360), steps=seg, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if axis == "Y":
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(-90), 3, "X"))
    elif axis == "X":
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, "Y"))
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    return from_bm(name, bm, coll, mat, smooth)


def curve_mesh(name, coll, pts, radius, mat=None, res=6, bezier=False, closed=False,
               smooth=50.0, fill_caps=True, weld=False):
    """Tube along a polyline (or smooth bezier through points).
    weld=True merges the cap vertices into the tube ends (closed solid)."""
    cu = bpy.data.curves.new(name + "_cu", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = max(1, res // 4)
    cu.use_fill_caps = fill_caps
    cu.resolution_u = 8
    if bezier:
        sp = cu.splines.new("BEZIER")
        sp.bezier_points.add(len(pts) - 1)
        for bp, p in zip(sp.bezier_points, pts):
            bp.co = p
            bp.handle_left_type = bp.handle_right_type = "AUTO"
    else:
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for sp_p, p in zip(sp.points, pts):
            sp_p.co = (p[0], p[1], p[2], 1.0)
    sp.use_cyclic_u = closed
    tmp = bpy.data.objects.new(name + "_tmp", cu)
    coll.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    me.name = name
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    if weld:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if mat is not None:
        me.materials.clear()
        me.materials.append(mat)
    shade(ob, smooth)
    return ob


def helix_pts(center, r, h, turns, n_per_turn=24, axis="Z"):
    pts = []
    n = int(turns * n_per_turn)
    for i in range(n + 1):
        a = 2 * math.pi * i / n_per_turn
        z = h * i / n
        p = Vector((r * math.cos(a), r * math.sin(a), z - h / 2))
        if axis == "X":
            p = Vector((p.z, p.x, p.y))
        elif axis == "Y":
            p = Vector((p.x, p.z, p.y))
        pts.append(tuple(Vector(center) + p))
    return pts


def text_mesh(name, coll, body, size, center, font_path=None, extrude=0.0, mat=None,
              plane="XZ", flip=False, align="CENTER"):
    cu = bpy.data.curves.new(name + "_txt", "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = extrude
    cu.align_x = align
    cu.align_y = "CENTER"
    if font_path:
        cu.font = bpy.data.fonts.load(font_path, check_existing=True)
    tmp = bpy.data.objects.new(name + "_tmp", cu)
    coll.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    bm = bmesh.new()
    bm.from_mesh(me)
    if plane == "XZ":   # text readable from -Y looking +Y? we orient for +Y side viewer
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, "X"))
        if flip:
            bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(180), 3, "Z"))
    elif plane == "YZ":
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, "X"))
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90 if not flip else -90), 3, "Z"))
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    bpy.data.meshes.remove(me)
    return from_bm(name, bm, coll, mat, 0)


# ---------------------------------------------------------------------------
# modifiers / booleans
# ---------------------------------------------------------------------------


def apply_modifiers(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True,
                                         depsgraph=dg)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    me.name = old.name
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return ob


def boolean(target, cutters, op="DIFFERENCE", solver="MANIFOLD", keep=False):
    if not cutters:
        return target
    tmpc = bpy.data.collections.new("_bool_tmp")
    bpy.context.scene.collection.children.link(tmpc)
    for c in cutters:
        for uc in list(c.users_collection):
            uc.objects.unlink(c)
        tmpc.objects.link(c)
    m = target.modifiers.new("bool", "BOOLEAN")
    m.operation = op
    m.solver = solver
    m.operand_type = "COLLECTION"
    m.collection = tmpc
    if solver == "EXACT":
        m.use_self = True
        m.use_hole_tolerant = True
    apply_modifiers(target)
    if not keep:
        for c in list(tmpc.objects):
            me = c.data
            bpy.data.objects.remove(c)
            if me is not None and me.users == 0:
                bpy.data.meshes.remove(me)
    bpy.data.collections.remove(tmpc)
    return target


def add_mod(ob, kind, **kw):
    m = ob.modifiers.new(kind.lower(), kind)
    for k, v in kw.items():
        setattr(m, k, v)
    return m


def bevel_mod(ob, width, seg=2, angle=30.0, apply=True):
    m = add_mod(ob, "BEVEL", width=width, segments=seg, limit_method="ANGLE",
                angle_limit=math.radians(angle), harden_normals=False)
    m.use_clamp_overlap = True
    if apply:
        apply_modifiers(ob)
    return ob


def join(objs, name=None):
    objs = [o for o in objs if o is not None]
    if not objs:
        return None
    if len(objs) == 1:
        if name:
            objs[0].name = name
        return objs[0]
    main = objs[0]
    with bpy.context.temp_override(active_object=main, object=main,
                                   selected_objects=objs, selected_editable_objects=objs):
        bpy.ops.object.join()
    if name:
        main.name = name
        main.data.name = name
    return main


def duplicate(ob, name=None, coll=None, linked=False):
    nb = ob.copy()
    if not linked and ob.data is not None:
        nb.data = ob.data.copy()
    (coll or ob.users_collection[0]).objects.link(nb)
    if name:
        nb.name = name
    return nb


def transform_mesh(ob, matrix):
    ob.data.transform(matrix)
    ob.data.update()
    return ob


def point_symmetric(ob, name=None):
    """Copy rotated 180 deg about Z through origin (double-ended car symmetry)."""
    nb = duplicate(ob, name)
    transform_mesh(nb, Matrix.Rotation(math.pi, 4, "Z"))
    return nb


def mirror_y(ob, name=None):
    nb = duplicate(ob, name)
    transform_mesh(nb, Matrix.Scale(-1, 4, (0, 1, 0)))
    nb.data.flip_normals()
    return nb


def mirror_x(ob, name=None):
    nb = duplicate(ob, name)
    transform_mesh(nb, Matrix.Scale(-1, 4, (1, 0, 0)))
    nb.data.flip_normals()
    return nb


def translate(ob, v):
    return transform_mesh(ob, Matrix.Translation(Vector(v)))


def array_copies(ob, offsets, name=None, join_result=True):
    copies = [ob]
    for i, off in enumerate(offsets):
        c = duplicate(ob)
        translate(c, off)
        copies.append(c)
    if join_result:
        return join(copies, name or ob.name)
    return copies


# ---------------------------------------------------------------------------
# materials
# ---------------------------------------------------------------------------


def srgb_to_lin(c):
    def f(x):
        x = x / 255.0 if x > 1.0 else x
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return tuple(f(x) for x in c[:3])


def principled(name, color=(0.8, 0.8, 0.8), rough=0.5, metal=0.0, srgb=False,
               emission=None, emission_strength=0.0, transmission=0.0, ior=1.45,
               alpha=1.0, coat=0.0, spec=0.5):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    col = srgb_to_lin(color) if srgb else tuple(color[:3])
    b.inputs["Base Color"].default_value = (*col, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["IOR"].default_value = ior
    b.inputs["Specular IOR Level"].default_value = spec
    if transmission > 0:
        b.inputs["Transmission Weight"].default_value = transmission
    if coat > 0:
        b.inputs["Coat Weight"].default_value = coat
    if emission is not None:
        e = srgb_to_lin(emission) if srgb else emission
        b.inputs["Emission Color"].default_value = (*e[:3], 1.0)
        b.inputs["Emission Strength"].default_value = emission_strength
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
    m.diffuse_color = (*col, 1.0)
    return m


def set_material(ob, mat):
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    return ob


def bbox(ob):
    vs = [ob.matrix_world @ v.co for v in ob.data.vertices]
    mn = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    mx = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    return mn, mx


def set_origin(ob, point):
    """Move the object origin to world-space point without moving geometry."""
    p = Vector(point)
    cur = ob.matrix_world.translation.copy()
    ob.data.transform(Matrix.Translation(cur - p))
    ob.location = p
    bpy.context.view_layer.update()
    return ob


def parent(child, par):
    bpy.context.view_layer.update()
    mw = child.matrix_world.copy()
    child.parent = par
    child.matrix_parent_inverse = par.matrix_world.inverted()
    child.matrix_world = mw
    return child
