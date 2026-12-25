"""断面を x 方向に押し出した部品（レール・道床・高架橋の床版・ホームなど）。

シミュレーターはこれらを線形に沿って曲げるので、x = 0 から長さ L ちょうどの筒として作り、
端面にはふたをしない。UV は実寸（u = x / tile、v = 断面に沿った長さ / tile）。
"""
import bmesh
from mathutils import Vector

from lib import bl


def strip(name, coll, prof, length, mats, tile=1.0, nx=1, closed=False, smooth=35.0, seg_mats=None, x0=0.0, u_scale=1.0):
    """prof: [(y, z)...]。進む向き（+x）を見て、面の外側が左手に来る順に並べる。
    seg_mats: 断面の辺ごとの材質番号（省略時は全部 0）。"""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    n = len(prof)
    m = n if closed else n - 1
    dist = [0.0]
    for i in range(m):
        a, b = prof[i], prof[(i + 1) % n]
        dist.append(dist[-1] + ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5)
    rows = [[bm.verts.new((x0 + length * k / nx, y, z)) for y, z in prof] for k in range(nx + 1)]
    for k in range(nx):
        for i in range(m):
            j = (i + 1) % n
            f = bm.faces.new((rows[k][i], rows[k + 1][i], rows[k + 1][j], rows[k][j]))
            f.material_index = seg_mats[i] if seg_mats else 0
            us = (x0 + length * k / nx, x0 + length * (k + 1) / nx)
            for lp, (u, v) in zip(f.loops, ((us[0], dist[i]), (us[1], dist[i]), (us[1], dist[i + 1]), (us[0], dist[i + 1]))):
                lp[uv].uv = (u * u_scale / tile, v / tile)
    mats = mats if isinstance(mats, (list, tuple)) else [mats]
    ob = bl.from_bm(name, bm, coll)
    for mt in mats:
        ob.data.materials.append(mt)
    bl.shade(ob, smooth)
    return ob


def box_uv(ob, tile=1.0):
    """面の向きに合わせて、実寸の箱投影で UV を付ける。"""
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        a = max(range(3), key=lambda i: abs(n[i]))
        for lp in f.loops:
            c = lp.vert.co
            p = (c.y, c.z) if a == 0 else (c.x, c.z) if a == 1 else (c.x, c.y)
            lp[uv].uv = (p[0] / tile, p[1] / tile)
    bm.to_mesh(me)
    bm.free()
    return ob


def loft(name, coll, sections, mat, smooth=30.0, caps=True):
    """同じ点数の閉じた断面 [(x, y, z)...] を順につなぐ。"""
    bm = bmesh.new()
    rows = [[bm.verts.new(Vector(p)) for p in s] for s in sections]
    n = len(rows[0])
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if caps:
        bm.faces.new(rows[0][::-1])
        bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bl.from_bm(name, bm, coll, mat, smooth)
