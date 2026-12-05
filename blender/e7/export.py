"""Game-engine (.glb / .fbx, LOD1), 3D-print (.stl) and parts-library
exports for the E7 / W7 leading car.

Run:  python3 blender/e7/export.py [--out models/e7] [--tex 16384] [--bake 4096]
                                   [--skip-game] [--skip-print]

1. builds the model and saves the Cycles master  <out>/e7.blend
2. parts library models/library/e7_parts.blend (+ e7_parts.md); the DT211
   motor bogie of the intermediate cars is added to the library as well
3. game: unique UV for the painted parts, bakes the procedural weathering per
   paint scheme (base colour) plus roughness and ambient occlusion, plain
   glTF PBR materials (lamps lit), writes
     game/e7_<livery>.glb, game/e7_<livery>_lod1.glb, game/e7.fbx
4. print: 1/80 (HO, 16.5 mm gauge) and 1/160 (N, Shinkansen scale)
     print/e7_1-<scale>_body.stl       shell, open bottom, window apertures,
                                       engraved door outlines
     print/e7_1-<scale>_underframe.stl skirts + floor plate + bogie bosses
     print/e7_1-<scale>_bogie_TR7010.stl
"""
import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import bpy  # noqa: E402  (must come before bmesh/mathutils)

from lib import bl, parts  # noqa: E402
from lib import export as X  # noqa: E402
from lib.export import coll_objs, log  # noqa: E402
from lib.parts import hsr_bogie as HB  # noqa: E402
from e7 import body, livery as LV, openings as OP, spec as S  # noqa: E402
from e7 import build as B  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))
LAMPS = ("Headlight_LED", "TailLight_LED")


def game_lamps(key=None):
    """Lamp materials driven by scene["lights"] become plain emissive PBR
    (head lights on, tail lights off) for the game engines."""
    for nm in LAMPS:
        m = bpy.data.materials.get(nm)
        if m is None or "exp_emit" not in m:
            continue
        col = list(m["exp_emit"])
        on = nm == "Headlight_LED"
        nt, b = X.reset_material(m)
        b.inputs["Base Color"].default_value = (*(col if on else list(m.get("exp_base", col))), 1.0)
        b.inputs["Emission Color"].default_value = (*col, 1.0)
        b.inputs["Emission Strength"].default_value = 8.0 if on else 0.0
        b.inputs["Roughness"].default_value = 0.25


# bake UV from the livery atlas: the (x, s) atlas is split at a loft ring
# between two windows (x = -0.35 m) and the two strips are stacked, so the
# square bake texture is used evenly (about 4.4 x 5.7 mm per texel at 4k)
X_SPLIT = -0.35
U_SPLIT = (X_SPLIT - LV.U_X0) / LV.U_LEN
STRIP = 1.0 - U_SPLIT


def unwrap_atlas(objs, T):
    import bmesh
    for o in objs:
        me = o.data
        bm = bmesh.new()
        bm.from_mesh(me)
        src = bm.loops.layers.uv["UVMap"]
        dst = bm.loops.layers.uv.get("UV_Bake") or bm.loops.layers.uv.new("UV_Bake")
        for f in bm.faces:
            uc = sum(lp[src].uv.x for lp in f.loops) / len(f.loops)
            for lp in f.loops:
                u, v = lp[src].uv
                if uc < U_SPLIT:
                    lp[dst].uv = (u / STRIP, 0.5 + 0.5 * v)
                else:
                    lp[dst].uv = ((u - U_SPLIT) / STRIP, 0.5 * v)
        bm.to_mesh(me)
        bm.free()
        me.uv_layers.active = me.uv_layers["UV_Bake"]


def game_prep():
    """Plain PBR hints for the flat painted parts (tinted tileable grey)."""
    for nm, tint, rough in (("E7_Skirt", 1.25, 0.30), ("E7_Underside", 0.85, 0.50)):
        m = bpy.data.materials.get(nm)
        if m is not None:
            m["exp_tex"] = bpy.path.abspath(bpy.data.images["t_grey.png"].filepath)
            m["exp_tint"], m["exp_rough"], m["exp_metal"] = [tint] * 3, rough, 0.0


T = X.Train(root=B.TRAIN, prefix="e7", body=("E7_Body",), liveries=LV.LIVERY_ORDER,
            glass=("Glass_Side", "Glass_Front", "Glass_Door", "Headlight_Lens"), on_livery=game_lamps,
            tread_r=(0.415, 0.432), body_ratio=0.35, other_ratio=0.3, unwrap=unwrap_atlas)


# ---------------------------------------------------------------------------
# parts library
# ---------------------------------------------------------------------------

def write_parts_library(car, lib_dir, name="e7_parts.blend"):
    """Every part once, at its own origin, as an asset (Asset Browser), plus
    the parts list e7_parts.md.  The DT211 motor bogie (intermediate cars)
    is built for the library only."""
    src = {}
    n0 = len(car.objs)
    HB.build(car, "Bogie_DT211", parts.at((0.0, 0.0, -10.0)), HB.params(), src, powered=True, kind="DT211",
             body_z=S.ZB_BODY)
    tmp = car.objs[n0:]
    try:
        return X.write_parts_library(car, lib_dir, name, "e7_parts.md", "e7.blend")
    finally:
        for o in tmp:
            car.objs.remove(o)
            bpy.data.objects.remove(o)


# ---------------------------------------------------------------------------
# 3D print
# ---------------------------------------------------------------------------

def print_shell(coll, t, g, minf):
    """Shell with printable wall t: open bottom (the underframe fits in),
    through apertures for every window (clear glazing from inside) and the
    head light lenses, door outlines engraved g wide / deep."""
    outer = body.outer_solid(coll, None, "pshell")
    cav = body.inner_solid(coll, None, "pcav", wall=t, x1=12.55, zf=-1.0)
    bl.boolean(outer, [cav], "DIFFERENCE")
    hw = 1.60 - t
    box = bl.box_minmax("pbottom", coll, (S.X_END + t, -hw, -1.0), (10.10, hw, S.ZF - 0.05))
    cut = [box]
    for side in (1, -1):
        for (nm, x0, x1, z0, z1, r) in body.side_windows():
            cut.append(body.side_cutter(coll, x0, x1, z0, z1, r, side, None))
        for key, (x0, x1, z0, z1, r) in S.SIDE_OPEN.items():
            wx0, wx1, wz0, wz1, wr = S.DOOR_WIN[key]
            cut.append(body.side_cutter(coll, wx0, wx1, wz0, wz1, wr, side, None))
            ring = OP.frame_ring("groove", coll, OP.outline(x0, x1, z0, z1, r, 6, -g / 2),
                                 OP.outline(x0, x1, z0, z1, r, 6, g / 2), side, 0.05, -g, None)
            cut.append(ring)
        cut.append(body.skin_solid("pcab", coll, S.CAB_SIDE_WIN_X[0], S.CAB_SIDE_WIN_X[1], body.cab_side_limits(side),
                                   24, 8, 0.15, -0.30, None, 0))
        cut.append(body.skin_solid("phl", coll, S.HEADLIGHT[1][0], S.HEADLIGHT[0][0], body.headlight_limits(side),
                                   40, 8, 0.15, -0.30, None, 0))
    cut.append(body.skin_solid("pws", coll, S.WINDSCREEN_X[0], S.WINDSCREEN_X[1], body.windscreen_limits(), 36, 24,
                               0.15, -0.35, None, 0))
    bl.boolean(outer, cut, "DIFFERENCE")
    return outer


def print_parts(out_dir, scale, wall_mm=1.0, min_mm=0.4, clearance_mm=0.15, plate_mm=1.6):
    pdir = os.path.join(out_dir, "print")
    os.makedirs(pdir, exist_ok=True)
    k = 1000.0 / scale            # mm per real metre at this scale
    t, minf, clr, pt = wall_mm / k, min_mm / k, clearance_mm / k, plate_mm / k
    g = max(0.3 / k, 0.012)
    coll = bl.collection(f"Print_1_{scale}")
    tag = f"e7_1-{scale}"
    shell = print_shell(coll, t, g, minf)
    X.write_stl([shell] + X.printable(coll_objs(f"{B.TRAIN}_Side"), minf, coll),
                os.path.join(pdir, f"{tag}_body.stl"), scale)

    # underframe: skirts trimmed below the shell, a plate that fits the open
    # bottom, bosses for the bogie pivot screws (M2 / 1.6 mm self-tapping)
    hw = 1.60 - t - clr
    sk = X.printable(coll_objs(f"{B.TRAIN}_Underfloor"), minf, coll)
    trim = bl.box_minmax("trim", coll, (-20, -3, -1), (20, 3, S.CREASE_Z - 0.012))
    keep = []
    for o in sk:
        if o.name.startswith("Coupler"):
            keep.append(o)
            continue
        bl.boolean(o, [bl.duplicate(trim, "trimc")], "INTERSECT")
        keep.append(o)
    plate = bl.box_minmax("plate", coll, (S.X_END + t + clr, -hw, S.CREASE_Z - 0.012),
                          (10.10 - clr, hw, S.CREASE_Z - 0.012 + pt))
    bosses = []
    for xb in (-S.BOGIE_X, S.BOGIE_X):
        boss = bl.cyl("boss", coll, 3.0 / k, S.CREASE_Z - 0.012 - 0.93, (xb, 0, (S.CREASE_Z - 0.012 + 0.93) / 2), "Z", 32)
        hole = bl.cyl("hole", coll, 0.8 / k, 1.0, (xb, 0, S.CREASE_Z), "Z", 24)
        bl.boolean(boss, [hole], "DIFFERENCE")
        bosses.append(boss)
    bpy.data.objects.remove(trim)
    X.write_stl(keep + [plate] + bosses, os.path.join(pdir, f"{tag}_underframe.stl"), scale)

    # bogie frame with its fittings (wheelsets: commercial ones of 860 mm)
    fr = bpy.data.objects.get("Bogie_F")
    if fr is not None:
        objs = [fr] + [c for c in fr.children_recursive if not c.get("wheelset")]
        skip = tuple(s for s in X.SKIP_PRINT_MATS if s not in ("Rubber", "Black_Plastic"))
        ps = X.printable(objs, minf, coll, skip=skip)
        if ps:
            X.write_stl(ps, os.path.join(pdir, f"{tag}_bogie_TR7010.stl"), scale)


# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(REPO, "models", "e7"))
    ap.add_argument("--tex", type=int, default=16384)
    ap.add_argument("--bake", type=int, default=4096)
    ap.add_argument("--skip-game", action="store_true")
    ap.add_argument("--skip-print", action="store_true")
    ap.add_argument("--game-only", action="store_true", help="game exports from the saved master e7.blend")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    a.out = os.path.abspath(a.out)      # texture paths must be absolute to be stored relative to the .blend
    t0 = time.time()
    if a.game_only:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(a.out, "e7.blend"))
        game_exports_(a.out, a.bake)
        log(f"game exports done {time.time() - t0:.0f}s")
        return
    res = B.build(a.out, a.tex, log)
    lib, n = write_parts_library(res["car"], os.path.join(os.path.dirname(a.out), "library"))
    log("parts library", lib, n, "assets")
    master = B.save(a.out)
    log("saved", master, f"{time.time() - t0:.0f}s")
    if not a.skip_game:
        game_exports_(a.out, a.bake)
        log(f"game exports done {time.time() - t0:.0f}s")
    if not a.skip_print:
        bpy.ops.wm.open_mainfile(filepath=master)
        for sc in (80, 160):
            print_parts(a.out, sc)
        log(f"print exports done {time.time() - t0:.0f}s")


def game_exports_(out_dir, bake_res):
    game_prep()
    X.game_exports(out_dir, bake_res, T)



if __name__ == "__main__":
    main()
