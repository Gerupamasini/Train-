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
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import bpy  # noqa: E402  (must come before bmesh/mathutils)

from lib import bl  # noqa: E402
from lib import export as X  # noqa: E402
from lib.export import coll_objs, for_livery, log  # noqa: E402,F401
from kiha101 import body, livery as LV, spec as S  # noqa: E402
from kiha101 import build as B  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))


def set_gangdoor(key):
    m = bpy.data.materials["GangwayDoor_Paint"]
    nt, b = X.reset_material(m)
    b.inputs["Base Color"].default_value = (*bl.srgb_to_lin(LV.LIVERIES[key]["gangdoor"]), 1.0)
    b.inputs["Roughness"].default_value = 0.38
    b.inputs["Coat Weight"].default_value = 0.1


T = X.Train(root="KiHa101", prefix="kiha101", body=("KiHa101_Body",), liveries=LV.LIVERY_ORDER,
            glass=("Glass_Side", "Glass_Front", "Headlight_Lens"), on_livery=set_gangdoor, tread_r=(0.405, 0.44))


def game_exports(out_dir, bake_res):
    X.game_exports(out_dir, bake_res, T)


# ---------------------------------------------------------------------------
# 3D print
# ---------------------------------------------------------------------------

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
    X.split_through(shell, xs=sorted({x for o in doors for x in (o[2], o[3])}),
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
    parts = [shell] + X.printable(for_livery(coll_objs("KiHa101_Front") + coll_objs("KiHa101_Side") +
                                            coll_objs("KiHa101_Roof")), minf, coll)
    X.write_stl(parts, os.path.join(pdir, f"{tag}_body.stl"), scale)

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
    uf = X.printable(coll_objs("KiHa101_Underfloor"), minf, coll)
    X.write_stl([plate_cav] + bosses + uf, os.path.join(pdir, f"{tag}_underframe.stl"), scale)

    # --- bogie frames (wheelsets: use commercial ones of matching diameter)
    for nm, short in (("Bogie_A_DT59", "DT59"), ("Bogie_B_TR243", "TR243")):
        fr = bpy.data.objects.get(nm)
        if fr is None:
            continue
        objs = [fr] + [c for c in fr.children_recursive if c.get("part") != "Wheelset"]
        ps = X.printable(objs, minf, coll, skip=tuple(k for k in X.SKIP_PRINT_MATS if k not in ("Rubber", "Black_Plastic")))
        if ps:
            X.write_stl(ps, os.path.join(pdir, f"{tag}_bogie_{short}.stl"), scale)


def write_parts_library(car, lib_dir, name="kiha101_parts.blend"):
    """Every part once, at its own origin, as an asset (Asset Browser), plus
    the parts list kiha101_parts.md."""
    return X.write_parts_library(car, lib_dir, name, "kiha101_parts.md", "kiha101.blend")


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
