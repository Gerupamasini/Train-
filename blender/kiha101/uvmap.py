"""UV generation: livery atlas projection, box projection and 'fit' mapping."""
import bmesh

from kiha101 import livery as LV
from kiha101 import spec as S

ATLAS_MATS = {"KiHa101_Body"}
FIT_MATS = {"LED_Front", "LED_Side", "Fare_Screen", "Gauge", "Advert"}


def _viewer_uv(axis, sign, co):
    """Planar coords (u right, v up) as seen by a viewer looking at the face."""
    x, y, z = co
    if axis == 0:
        return (y if sign > 0 else -y), z
    if axis == 1:
        return (-x if sign > 0 else x), z
    return x, (y if sign > 0 else -y)


def assign(ob, box_scale=0.5):
    me = ob.data
    for layer in list(me.uv_layers):
        if layer.name != "UVMap":
            me.uv_layers.remove(layer)
    mats = [m.name if m else "" for m in me.materials]
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    mw = ob.matrix_world
    # bounding boxes per (material, axis, sign) for fit mapping
    fit_bb = {}
    for f in bm.faces:
        mn = mats[f.material_index] if f.material_index < len(mats) else ""
        if mn.split(".")[0] in FIT_MATS:
            n = mw.to_3x3() @ f.normal
            ax = max(range(3), key=lambda i: abs(n[i]))
            sg = 1 if n[ax] > 0 else -1
            key = (mn, ax, sg)
            for l in f.loops:
                u, v = _viewer_uv(ax, sg, mw @ l.vert.co)
                b = fit_bb.setdefault(key, [u, v, u, v])
                b[0], b[1] = min(b[0], u), min(b[1], v)
                b[2], b[3] = max(b[2], u), max(b[3], v)
    for f in bm.faces:
        mn = mats[f.material_index] if f.material_index < len(mats) else ""
        base = mn.split(".")[0]
        nw = (mw.to_3x3() @ f.normal).normalized()
        if base in ATLAS_MATS:
            reg = LV.region_for(*nw)
            c = mw @ f.calc_center_median()
            if (reg.startswith("side") and abs(c.x) > S.XE - 0.45 and abs(c.y) < S.COLUMN_HW + 0.03
                    and c.z > S.BAND_Z0 - 0.01):
                # side walls of the raised centre band: paint them like the
                # band face (end region), unfolded inwards from its edge
                reg = "endB" if c.x > 0 else "endA"
                xb = S.XE + S.BAND_D
                sy = 1.0 if c.y > 0 else -1.0
                for l in f.loops:
                    p = mw @ l.vert.co
                    l[uvl].uv = LV.uv_for(reg, p.x, sy * (S.COLUMN_HW - (xb - abs(p.x))), p.z)
                continue
            for l in f.loops:
                p = mw @ l.vert.co
                l[uvl].uv = LV.uv_for(reg, p.x, p.y, p.z)
        elif base in FIT_MATS:
            ax = max(range(3), key=lambda i: abs(nw[i]))
            sg = 1 if nw[ax] > 0 else -1
            b = fit_bb[(mn, ax, sg)]
            for l in f.loops:
                u, v = _viewer_uv(ax, sg, mw @ l.vert.co)
                l[uvl].uv = ((u - b[0]) / max(1e-6, b[2] - b[0]), (v - b[1]) / max(1e-6, b[3] - b[1]))
        else:
            ax = max(range(3), key=lambda i: abs(nw[i]))
            sg = 1 if nw[ax] > 0 else -1
            for l in f.loops:
                u, v = _viewer_uv(ax, sg, mw @ l.vert.co)
                l[uvl].uv = (u * box_scale, v * box_scale)
    bm.to_mesh(me)
    bm.free()
    return ob
