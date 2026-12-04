"""Car assembly helper shared by every model: every part is its own named
object, placed with a transform, tagged (custom properties 'part',
'category', 'train', 'end'), UV-mapped and given the car-space position
attribute used by the weathering shaders.  Copies at the other car end /
side share the mesh.

Naming: <Part>[_<detail>][_L|_R][_B|_A]
  _L / _R  car side +Y / -Y
  _B / _A  car end +X / -X (B: the leading end in the default scene)"""
import bpy

from lib import bl, parts

CATEGORIES = (("body", "Body"), ("windows", "Windows"), ("doors", "Doors"), ("front", "Front"), ("side", "Side"),
              ("roof", "Roof"), ("underfloor", "Underfloor"), ("bogies", "Bogies"), ("interior", "Interior"))
CATALOGS = {k: f"Train/{v}" for k, v in CATEGORIES}


def set_wpos(ob):
    """Car-space vertex positions (stable when a part is moved/animated)."""
    me = ob.data
    a = me.attributes.get("wpos") or me.attributes.new("wpos", "FLOAT_VECTOR", "POINT")
    mw = ob.matrix_world
    a.data.foreach_set("vector", [c for v in me.vertices for c in (mw @ v.co)])


def other_side(name):
    """Names carry the car side: _L = +Y, _R = -Y.  The point-symmetric copy
    of a part is on the other side."""
    if name.endswith("_L"):
        return name[:-2] + "_R"
    if name.endswith("_R"):
        return name[:-2] + "_L"
    return name


def livery_only(ob, keys, order):
    """Show `ob` only with the paint schemes `keys` (of `order`, the scene
    livery index list): custom property 'liveries' plus a Mask modifier
    ('Livery', over the vertex group 'livery' that holds every vertex)
    whose inversion -- nothing left -- is driven by scene["livery"].
    (A driver on hide_viewport cannot do this: a hidden object leaves the
    depsgraph and its driver is never evaluated again.)"""
    ob["liveries"] = ",".join(keys)
    me = ob.data
    vg = ob.vertex_groups.get("livery")
    if vg is None:
        vg = ob.vertex_groups.new(name="livery")
        vg.add(range(len(me.vertices)), 1.0, "REPLACE")
    md = ob.modifiers.get("Livery") or ob.modifiers.new("Livery", "MASK")
    md.mode = "VERTEX_GROUP"
    md.vertex_group = "livery"
    path = 'modifiers["Livery"].invert_vertex_group'
    ob.driver_remove(path)
    drv = ob.driver_add(path).driver
    drv.type = "SCRIPTED"
    var = drv.variables.new()
    var.name = "liv"
    var.type = "SINGLE_PROP"
    var.targets[0].id_type = "SCENE"
    var.targets[0].id = bpy.context.scene
    var.targets[0].data_path = '["livery"]'
    drv.expression = " and ".join(f"liv != {order.index(k)}" for k in keys)
    return ob


def swap_material(ob, old, new):
    for i, m in enumerate(ob.data.materials):
        if m == old:
            ob.data.materials[i] = new


class Car:
    """Builds one car: `M` material roles (see parts.Mats), `train` the root
    collection / name prefix, `uv` a function(ob) that assigns the UVs of a
    new part (None: keep the UVs it has), `categories` (key, Title) pairs:
    one collection <train>_<Title> each."""

    def __init__(self, M, train, uv=None, categories=CATEGORIES):
        self.M = parts.Mats(M)
        self.train = train
        self.uv = uv
        self.categories = categories
        self.root_c = bl.collection(train)
        self.C = {k: bl.collection(f"{train}_{v}", self.root_c) for k, v in categories}
        self.objs = []

    def coll(self, cat):
        return self.C[cat]

    def part(self, name, pieces, cat, matrix=None, kind=None, uv=True, parent=None, **meta):
        """Join `pieces` (local coordinates) into the part object `name`."""
        ob = parts.make(name, pieces, self.C[cat], matrix, kind=kind or name, category=cat, train=self.train, **meta)
        return self._finish(ob, uv, parent)

    def adopt(self, ob, name, cat, kind=None, uv=True, **meta):
        """Register an object built directly in car coordinates."""
        bl.link(ob, self.C[cat])
        ob.name = name
        ob.data.name = kind or name
        parts.tag(ob, kind or name, category=cat, train=self.train, **meta)
        return self._finish(ob, uv, None)

    def _finish(self, ob, uv, parent):
        bpy.context.view_layer.update()
        if uv and self.uv is not None:
            self.uv(ob)
        set_wpos(ob)
        if parent is not None:
            bl.parent(ob, parent)
        self.objs.append(ob)
        return ob

    def copy(self, src, name, matrix, linked=True, parent=None, **meta):
        """Another placement of a part: shares the mesh (linked) or owns a
        copy of it (for a different material, e.g. lamps lit at one end)."""
        if linked:
            ob = parts.instance(src, name, matrix, **meta)
        else:
            ob = bl.duplicate(src, name)
            ob.data.name = src.data.name
            ob.matrix_world = matrix
            for k, v in meta.items():
                ob[k] = v
            bpy.context.view_layer.update()
            set_wpos(ob)
        if parent is not None:
            bl.parent(ob, parent)
        self.objs.append(ob)
        return ob

    def ends(self, name, pieces, cat, matrix, kind=None, linked=True, **meta):
        """Part at end B (`matrix`) and its point-symmetric copy at end A."""
        b = self.part(f"{name}_B", pieces, cat, matrix, kind=kind or name, end="B", **meta)
        a = self.copy(b, f"{other_side(name)}_A", parts.point_sym(matrix), linked, end="A")
        return b, a

    def sides(self, name, pieces, cat, matrix, kind=None, linked=True, **meta):
        """Part on the +Y side (`matrix`, suffix _L) and its point-symmetric
        copy on the -Y side (suffix _R)."""
        l_ = self.part(f"{name}_L", pieces, cat, matrix, kind=kind or name, **meta)
        r_ = self.copy(l_, f"{name}_R", parts.point_sym(matrix), linked)
        return l_, r_
