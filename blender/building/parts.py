"""部品の形。x: 長さ（−0.5〜0.5）、y: 幅（−0.5〜0.5）、z: 高さ（0〜1）。棟は x 方向。UV は面ごとに 0〜1。"""
import bpy
import numpy as np

import spec as S

UV = [(0, 0), (1, 0), (1, 1), (0, 1)]


def mesh(name, col, mat, faces, uvs):
    """faces: 頂点の座標の列の並び（3 角か 4 角、外から見て反時計回り）"""
    me = bpy.data.meshes.new(name)
    v = [p for f in faces for p in f]
    i, idx = 0, []
    for f in faces:
        idx.append(tuple(range(i, i + len(f))))
        i += len(f)
    me.from_pydata(v, [], idx)
    lay = me.uv_layers.new(name="UVMap")
    for p, uv in zip(me.polygons, uvs):
        for l, q in zip(p.loop_indices, uv):
            lay.data[l].uv = q
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob


def ring(h0=0.0, h1=1.0, r=.5):
    """四方の壁"""
    c = [(-r, -r), (r, -r), (r, r), (-r, r)]
    return [[(*c[i], h0), (*c[(i + 1) % 4], h0), (*c[(i + 1) % 4], h1), (*c[i], h1)] for i in range(4)]


def walls(name, col, mat):
    return mesh(name, col, mat, ring(), [UV] * 4)


def box(name, col, mat):
    return mesh(name, col, mat, ring() + [[(-.5, -.5, 1), (.5, -.5, 1), (.5, .5, 1), (-.5, .5, 1)]], [UV] * 5)


def gable(name, col, mat):
    """妻の三角の壁"""
    f = [[(.5, -.5, 0), (.5, .5, 0), (.5, 0, 1)], [(-.5, .5, 0), (-.5, -.5, 0), (-.5, 0, 1)]]
    return mesh(name, col, mat, f, [[(0, 0), (1, 0), (.5, 1)]] * 2)


def _edge(a, b, d=.07):
    """屋根の縁の厚み。a → b は外から見て左から右"""
    return [(a[0], a[1], a[2] - d), (b[0], b[1], b[2] - d), b, a]


def roof_gable(name, col, mat):
    a, b, c, d, r, s = (-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0), (.5, 0, 1), (-.5, 0, 1)
    f = [[a, b, r, s], [c, d, s, r], _edge(a, b), _edge(c, d), _edge(b, r), _edge(r, c), _edge(d, s), _edge(s, a)]
    e = [(0, 0), (1, 0), (1, .02), (0, .02)]
    return mesh(name, col, mat, f, [UV, UV] + [e] * 6)


def roof_hip(name, col, mat):
    k = .5 - S.HIP
    a, b, c, d, r, s = (-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0), (k, 0, 1), (-k, 0, 1)
    f = [[a, b, r, s], [c, d, s, r], [b, c, r], [d, a, s], _edge(a, b), _edge(b, c), _edge(c, d), _edge(d, a)]
    e = [(0, 0), (1, 0), (1, .02), (0, .02)]
    t = [(0, 0), (1, 0), (1 - S.HIP, 1), (S.HIP, 1)]
    return mesh(name, col, mat, f, [t, t, [(0, 0), (1, 0), (.5, 1)], [(0, 0), (1, 0), (.5, 1)]] + [e] * 4)


def roof_flat(name, col, mat, lod=0):
    """陸屋根: 立ち上がりと、その内側の床"""
    if lod:
        return box(name, col, mat)
    t = .5 - .022
    c = lambda r, z: [(-r, -r, z), (r, -r, z), (r, r, z), (-r, r, z)]
    o, i, b = c(.5, 1), c(t, 1), c(t, .2)
    f = ring()
    for k in range(4):
        n = (k + 1) % 4
        f += [[o[k], o[n], i[n], i[k]], [b[n], b[k], i[k], i[n]]]
    f.append(b)
    return mesh(name, col, mat, f, [UV] * len(f))
