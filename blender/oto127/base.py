"""Training base: the fixed ring on the deck with its radial gussets, and the
rotating drum under the shell (seen below the shell's lower edge and under
the bustle), with the small step ladders below the doors."""
import math

import bmesh
import numpy as np

import mk
import shell as SH
import spec as S
from frame import to_bl
from lib import bl


def ring_fixed(coll, mats):
    b = S.BASE
    out = {}
    bm = mk.lathe([(0.0, 0.0), (0.0, b["r"]), (b["z1"], b["r"]), (b["z1"], 0.0)],
                  (0, 0, 0), (0, 0, 1), seg=96)
    out["BaseRing"] = mk.obj("BaseRing", bm, coll, mats["steel"], 30)
    z0, z1 = b["flange_z"]
    bm = mk.lathe([(z0, 0.0), (z0, b["flange_r"]), (z1, b["flange_r"]), (z1, 0.0)],
                  (0, 0, 0), (0, 0, 1), seg=96)
    out["BaseFlange"] = mk.obj("BaseFlange", bm, coll, mats["steel"], 30)
    # gussets: trapezoid plates in radial planes, inner edge full height
    bm = bmesh.new()
    t = b["gusset_t"]
    prof = [(b["r"] - 0.02, 0.0), (b["gusset_r1"], 0.0), (b["gusset_r1"], b["gusset_tip"]),
            (b["r"] - 0.02, b["z1"])]
    for k in range(b["n_gusset"]):
        a = 2 * math.pi * (k + 0.5) / b["n_gusset"]
        u = np.array([math.cos(a), math.sin(a), 0.0])     # radial (f, s)
        w = np.array([-math.sin(a), math.cos(a), 0.0])
        mk.prism_local(prof, (0, 0, 0), u, (0, 0, 1), w, -t / 2, t / 2, bm)
    out["Gussets"] = mk.obj("Gussets", bm, coll, mats["steel"], 30)
    return out


def drum(coll, mats):
    d = S.DRUM
    out = {}
    bm = mk.lathe([(d["z0"], 0.0), (d["z0"], d["r"]), (d["z1"], d["r"]), (d["z1"], 0.0)],
                  (0, 0, 0), (0, 0, 1), seg=128)
    out["Drum"] = mk.obj("Drum", bm, coll, mats["paint"], 30)
    h = d["rib_h"]
    r1 = d["r"] + d["rib_out"]
    bm = mk.lathe([(d["rib_z"] - h / 2, d["r"] - 0.01), (d["rib_z"] - h / 2, r1),
                   (d["rib_z"] + h / 2, r1), (d["rib_z"] + h / 2, d["r"] - 0.01)],
                  (0, 0, 0), (0, 0, 1), seg=128)
    out["DrumRib"] = mk.obj("DrumRib", bm, coll, mats["paint"], 30)
    return out


def step_ladder(coll, mats, side):
    """Three-rung ladder below the door, from the drum up onto the shell."""
    st = S.STEP
    p, n = SH.side_point(st["f"], st["z1"] - 0.05, side)
    u, v, w = mk.frame_from_normal(n)
    base = p + w * 0.10
    bm = bmesh.new()
    rail_w, rail_t = 0.05, 0.014
    for x in (-st["w"] / 2, st["w"] / 2):
        c = base + u * x + np.array([0, 0, 1.0]) * (0.5 * (st["z0"] + st["z1"]) - base[2])
        mk.box_local(c, u, (0, 0, 1), w, rail_t, st["z1"] - st["z0"], rail_w, bm)
        # brackets: top into the shell, bottom onto the drum
        for zb in (st["z1"] - 0.06, st["z0"] + 0.05):
            q = c.copy()
            q[2] = zb
            mk.box_local(q - w * 0.08, u, (0, 0, 1), w, rail_t, 0.04, 0.18, bm)
    for zr in st["rungs"]:
        q = base.copy()
        q[2] = zr
        mk.lathe([(-st["w"] / 2, 0.015), (st["w"] / 2, 0.015)], q, u, seg=10, bm=bm)
    nm = "StepLadder_" + ("L" if side > 0 else "R")
    return {nm: mk.obj(nm, bm, coll, mats["paint"], 30)}


def build_fixed(coll, mats):
    return ring_fixed(coll, mats)


def build_turret(coll, mats):
    out = drum(coll, mats)
    for side in (1, -1):
        out.update(step_ladder(coll, mats, side))
    return out
