"""Printability check of the 1/200 STL (FDM, 0.4 mm nozzle).

  python3 blender/gondola8/verify.py [path.stl]

Reads the STL back (millimetres, cabin bottom on Z = 0) and reports:
  - size, volume, closed solid (non-manifold edges = 0)
  - overhangs: faces facing down more steeply than spec.PRINT overhang_deg
    (+3 deg for the faceting) that are not on the bed, grouped into islands
  - thin spots: wall thickness measured by a ray from each face straight
    into the solid; faces thinner than two nozzle widths (0.8 mm)
The report is written next to the STL as print_check.json.
"""
import json
import math
import os
import sys

import bpy  # noqa: F401  (first: makes bmesh and mathutils importable)
import bmesh
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import spec as S  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
TOL_DEG = 3.0


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.stl_import(filepath=path)
    ob = bpy.context.selected_objects[0]
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.normal_update()
    return bm


def islands(faces):
    """Connected groups (sharing an edge) of the given faces."""
    left = set(faces)
    out = []
    while left:
        f0 = left.pop()
        grp, stack = [f0], [f0]
        while stack:
            f = stack.pop()
            for e in f.edges:
                for g in e.link_faces:
                    if g in left:
                        left.remove(g)
                        grp.append(g)
                        stack.append(g)
        out.append(grp)
    return out


def bbox(verts):
    xs, ys, zs = zip(*[tuple(v.co) for v in verts])
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def check(path):
    P = S.PRINT
    bm = load(path)
    mn, mx = bbox(bm.verts)
    rep = {"file": os.path.relpath(path, ROOT), "scale": f"1/{P['scale']}", "nozzle_mm": P["nozzle"],
           "size_mm": [round(mx[i] - mn[i], 2) for i in range(3)],
           "min_z_mm": round(mn[2], 4),
           "volume_mm3": round(bm.calc_volume(signed=False), 1),
           "triangles": sum(len(f.verts) - 2 for f in bm.faces),
           "non_manifold_edges": sum(1 for e in bm.edges if not e.is_manifold)}

    # overhangs (angle from vertical: wall 0, ceiling 90)
    lim = math.sin(math.radians(P["overhang_deg"] + TOL_DEG))
    bed = mn[2] + 1e-3
    over = [f for f in bm.faces if f.normal.z < -lim and max(v.co.z for v in f.verts) > bed]
    isl = []
    for g in islands(over):
        vs = {v for f in g for v in f.verts}
        a, b = bbox(vs)
        isl.append({"area_mm2": round(sum(f.calc_area() for f in g), 3),
                    "z_mm": [round(a[2], 2), round(b[2], 2)],
                    "span_mm": round(max(b[0] - a[0], b[1] - a[1]), 2),
                    "steepest_deg": round(max(math.degrees(math.asin(min(1.0, -f.normal.z))) for f in g), 1)})
    isl.sort(key=lambda d: -d["area_mm2"])
    rep["overhang_limit_deg"] = P["overhang_deg"]
    rep["overhang_area_mm2"] = round(sum(d["area_mm2"] for d in isl), 3)
    rep["overhang_islands"] = isl[:12]

    # thickness by ray casting into the solid
    tree = BVHTree.FromBMesh(bm)
    thin_lim = 2 * P["nozzle"]
    thin, tmin = [], 1e9
    for f in bm.faces:
        n = f.normal
        o = f.calc_center_median() - n * 1e-4
        hit = tree.ray_cast(o, -n, 50.0)
        if hit[0] is None:
            continue
        d = hit[3]
        tmin = min(tmin, d)
        if d < thin_lim:
            thin.append((f, d))
    rep["thin_limit_mm"] = thin_lim
    rep["min_thickness_mm"] = round(tmin, 3)
    tisl = []
    lookup = dict(thin)
    for g in islands([f for f, _ in thin]):
        vs = {v for f in g for v in f.verts}
        a, b = bbox(vs)
        tisl.append({"area_mm2": round(sum(f.calc_area() for f in g), 3),
                     "z_mm": [round(a[2], 2), round(b[2], 2)],
                     "min_mm": round(min(lookup[f] for f in g), 3)})
    tisl.sort(key=lambda d: -d["area_mm2"])
    rep["thin_area_mm2"] = round(sum(d["area_mm2"] for d in tisl), 3)
    rep["thin_islands"] = tisl[:12]
    bm.free()
    out = os.path.join(os.path.dirname(path), "print_check.json")
    with open(out, "w") as fp:
        json.dump(rep, fp, indent=2, ensure_ascii=False)
        fp.write("\n")
    return rep


if __name__ == "__main__":
    from export import PRINT_STL
    path = sys.argv[-1] if sys.argv[-1].endswith(".stl") else PRINT_STL
    print(json.dumps(check(path), indent=2, ensure_ascii=False))
