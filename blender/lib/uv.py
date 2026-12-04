"""Generic UV mapping for parts: box projection (tileable materials, 1 UV
unit = 1/box_scale metres, in car space so neighbouring parts line up) and
'fit' mapping (an image material stretched over each planar face group,
as seen by a viewer looking at it)."""
import bmesh


def viewer_uv(axis, sign, co):
    """Planar coords (u right, v up) as seen by a viewer looking at the face."""
    x, y, z = co
    if axis == 0:
        return (y if sign > 0 else -y), z
    if axis == 1:
        return (-x if sign > 0 else x), z
    return x, (y if sign > 0 else -y)


def _axis(nw):
    ax = max(range(3), key=lambda i: abs(nw[i]))
    return ax, (1 if nw[ax] > 0 else -1)


def assign(ob, box_scale=0.5, fit=(), keep=()):
    """Box / fit UVs for the faces of `ob`; faces whose material (base name)
    is in `keep` keep the UVs they have."""
    me = ob.data
    for layer in list(me.uv_layers):
        if layer.name != "UVMap":
            me.uv_layers.remove(layer)
    mats = [m.name.split(".")[0] if m else "" for m in me.materials]
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    mw = ob.matrix_world
    m3 = mw.to_3x3()
    fit_bb = {}
    for f in bm.faces:
        mn = mats[f.material_index] if f.material_index < len(mats) else ""
        if mn in fit:
            ax, sg = _axis((m3 @ f.normal).normalized())
            for l in f.loops:
                u, v = viewer_uv(ax, sg, mw @ l.vert.co)
                b = fit_bb.setdefault((mn, ax, sg), [u, v, u, v])
                b[0], b[1], b[2], b[3] = min(b[0], u), min(b[1], v), max(b[2], u), max(b[3], v)
    for f in bm.faces:
        mn = mats[f.material_index] if f.material_index < len(mats) else ""
        if mn in keep:
            continue
        ax, sg = _axis((m3 @ f.normal).normalized())
        if mn in fit:
            b = fit_bb[(mn, ax, sg)]
            for l in f.loops:
                u, v = viewer_uv(ax, sg, mw @ l.vert.co)
                l[uvl].uv = ((u - b[0]) / max(1e-6, b[2] - b[0]), (v - b[1]) / max(1e-6, b[3] - b[1]))
        else:
            for l in f.loops:
                u, v = viewer_uv(ax, sg, mw @ l.vert.co)
                l[uvl].uv = (u * box_scale, v * box_scale)
    bm.to_mesh(me)
    bm.free()
    return ob
