"""Tail of the Lun: a swept fin with a dorsal fillet and a two-piece rudder,
the T-tail (tailplane with five elevator sections a side), three radar
and antenna pods stacked on the fin leading edge and the bullet fairing at
the fin tip (side, top and front views; photographs at Derbent).

Parts: Fin, Dorsal, Rudder_Lower, Rudder_Upper, Tailplane_L/R,
Elevator_<k>_L/R (k = 1..5 from the root), Pod_Low, Pod_Main, Pod_Top,
FinTipFairing, Aerial_PodTop.
"""
import math

import bmesh
import numpy as np
from mathutils import Matrix, Vector

import spec as S
import hull as H
from geom import P, S0, symmetric_airfoil
import mk

F = S.FIN
R = S.RUDDER
T = S.TAILPLANE
Z_ROOT = F["z0"] - 0.6           # the fin loft starts inside the hull


def fin_le(z):
    t = (z - F["z0"]) / (F["z1"] - F["z0"])
    return F["s_le0"] + (F["s_le1"] - F["s_le0"]) * t


def fin_te(z):
    t = (z - F["z0"]) / (F["z1"] - F["z0"])
    return F["s_te0"] + (F["s_te1"] - F["s_te0"]) * t


def fin_tc(z):
    t = min(1.0, max(0.0, (z - F["z0"]) / (F["z1"] - F["z0"])))
    return F["tc0"] + (F["tc1"] - F["tc0"]) * t


def rudder_hinge(z):
    t = min(1.0, max(0.0, (z - R["z0"]) / (R["z1"] - R["z0"])))
    return fin_te(z) - (R["chord0"] + (R["chord1"] - R["chord0"]) * t)


def fin_section(z, n=44):
    le, te = fin_le(z), fin_te(z)
    c = te - le
    foil = symmetric_airfoil(n, t=fin_tc(z), te_thick=0.006)
    return [(le + x * c, y * c) for x, y in foil]       # (s, y)


def build_fin(coll, mat):
    zs = list(np.linspace(Z_ROOT, F["z1"] + 0.25, 30))
    rings = [[P(s, y, z) for s, y in fin_section(z)] for z in zs]
    return mk.solid_loft("Fin", coll, rings, mat, cap0="flat", cap1="flat", smooth=30.0,
                         vparam=(np.array(zs) - zs[0]) / (zs[-1] - zs[0]))


def build_dorsal(coll, mat):
    """Fillet from the hull top into the fin leading edge: a thin wedge,
    rounded on top, whose top line follows the DORSAL table."""
    s0 = float(S.DORSAL.x[0])
    s_end = float(S.DORSAL.x[-1])
    rings = []
    for s in np.linspace(s0, s_end + 1.6, 24):
        zt = float(S.DORSAL(min(s, s_end)))
        if s > s_end:
            zt = float(S.DORSAL(s_end)) + (s - s_end) * 0.5
        zb = float(S.TOP(s)) - 0.4
        t = min(1.0, (s - s0) / (s_end + 1.6 - s0))
        w = 0.10 + 0.55 * t
        ring = []
        for j in range(16):
            a = 2 * math.pi * j / 16
            ring.append(P(s, w * math.sin(a), zb + (zt - zb) * (0.5 + 0.5 * math.cos(a))))
        rings.append(ring)
    return mk.solid_loft("Dorsal", coll, rings, mat, cap0="fan", cap1="flat", smooth=40.0)


def plan_cut_rudder(name, coll, z0, z1, gap=0.0, n=10):
    """Prism covering the rudder aft of its hinge between z0..z1 (side
    view polygon, extruded across the fin)."""
    pts = []
    for i in range(n + 1):
        z = z0 + (z1 - z0) * i / n
        pts.append((rudder_hinge(z) + gap, z))
    for i in range(n, -1, -1):
        z = z0 + (z1 - z0) * i / n
        pts.append((fin_te(z) + 1.0, z))
    bm = bmesh.new()
    lo = [bm.verts.new(P(s, -1.5, z)) for s, z in pts]
    hi = [bm.verts.new(P(s, 1.5, z)) for s, z in pts]
    k = len(pts)
    for i in range(k):
        j = (i + 1) % k
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bm.faces.new(lo)
    bm.faces.new(list(reversed(hi)))
    return mk.to_object(name, bm, coll)


# ---------------------------------------------------------------------------
# tailplane
# ---------------------------------------------------------------------------

def tp_section(b, n=40):
    le, te = float(S.TP_LE(b)), float(S.TP_TE(b))
    c = te - le
    f = min(1.0, b / T["half_span"])
    th = T["t_root"] + (T["t_tip"] - T["t_root"]) * f
    foil = symmetric_airfoil(n, t=th / max(c, 0.3), te_thick=0.006)
    return [(le + x * c, T["z"] + z * c) for x, z in foil]


def tp_hinge(b):
    te = float(S.TP_TE(min(b, T["half_span"])))
    f = min(1.0, b / T["half_span"])
    ch = S.ELEVATOR_CHORD[0] + (S.ELEVATOR_CHORD[1] - S.ELEVATOR_CHORD[0]) * f
    return te - ch


def build_tp(coll, mat, sign):
    hs = T["half_span"]
    bs = list(np.linspace(0.0, 22.5, 40))
    bs += [22.5 + 0.5 * math.sin(0.5 * math.pi * i / 6) for i in range(1, 6)] + [hs - 0.01]
    for e in S.ELEVATOR_B:
        k = int(np.argmin([abs(x - e) for x in bs]))
        bs[k] = e
    bs = sorted(set(bs))
    rings = [[P(s, sign * b, z) for s, z in tp_section(b)] for b in bs]
    if sign < 0:
        rings = [list(reversed(r)) for r in rings]
    rect = (0.0, 0.0, 0.5, 1.0) if sign > 0 else (0.5, 0.0, 1.0, 1.0)
    tip = P(0.5 * (float(S.TP_LE(hs)) + float(S.TP_TE(hs))), sign * hs, T["z"])
    return mk.solid_loft(f"Tailplane_{'L' if sign > 0 else 'R'}", coll, rings, mat, cap0="flat", cap1="fan",
                         tip1=tip, uv_rect=rect, vparam=np.array(bs) / hs, smooth=30.0)


def tp_cutter(name, coll, sign, b0, b1, gap=0.0, n=8):
    pts = []
    for i in range(n + 1):
        b = b0 + (b1 - b0) * i / n
        pts.append((tp_hinge(b) + gap, b))
    for i in range(n, -1, -1):
        b = b0 + (b1 - b0) * i / n
        pts.append((float(S.TP_TE(min(b, T["half_span"]))) + 1.0, b))
    bm = bmesh.new()
    lo = [bm.verts.new(P(s, sign * b, T["z"] - 1.5)) for s, b in pts]
    hi = [bm.verts.new(P(s, sign * b, T["z"] + 1.5)) for s, b in pts]
    k = len(pts)
    for i in range(k):
        j = (i + 1) % k
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bm.faces.new(lo)
    bm.faces.new(list(reversed(hi)))
    return mk.to_object(name, bm, coll)


# ---------------------------------------------------------------------------
# pods
# ---------------------------------------------------------------------------

def pod(name, coll, mat, d, tail=1.0):
    """Ellipsoidal pod (semi-axes a = (along s, lateral, vertical)) with a
    tapering tail of `tail` x the length, blended into the fin."""
    a_s, a_y, a_z = d["a"]
    a_z *= S.FIN_K
    c = P(d["s"], 0.0, d["z"])
    prof = []
    for t in np.linspace(math.pi, 0.5 * math.pi, 14):
        prof.append((a_s * math.cos(t), math.sin(t)))
    for t in np.linspace(0.0, 1.0, 10)[1:]:
        prof.append((a_s * tail * t, math.cos(0.5 * math.pi * t) ** 1.3 * (1 - 0.70 * t)))
    prof[0] = (-a_s, 0.0)
    prof[-1] = (a_s * tail, 0.0)
    # radius 1 profile scaled by the lateral / vertical semi-axes
    return mk.revolve_profile(name, coll, prof, c, Vector((0, 1, 0)), mat, seg=40, smooth=50.0,
                              sx=a_y, sy=a_z)


def tip_fairing(name, coll, mat):
    z = T["z"]
    prof = [(0.0, 0.0), (0.4, 0.22), (1.2, 0.40), (2.5, 0.48), (5.0, 0.46), (7.2, 0.30), (8.6, 0.10), (9.0, 0.0)]
    return mk.revolve_profile(name, coll, prof, P(62.2, 0.0, z), Vector((0, 1, 0)), mat, seg=28, smooth=50.0)


def build(coll, mats, separate_surfaces=True):
    from lib import bl
    import bpy
    out = {}
    tmp = bl.collection("_tmp_tail")
    fin = build_fin(coll, mats["tail"])
    out["Fin"] = fin
    out["Dorsal"] = build_dorsal(coll, mats["tail"])
    gap = 0.03
    if separate_surfaces:
        cuts = []
        for nm, z0, z1 in (("Rudder_Lower", R["z0"], R["z_split"] - gap), ("Rudder_Upper", R["z_split"] + gap,
                                                                          R["z1"])):
            piece = bl.duplicate(fin, nm)
            c = plan_cut_rudder("c_" + nm, tmp, z0, z1, gap)
            bl.boolean(piece, [c], "INTERSECT")
            out[nm] = piece
        cuts.append(plan_cut_rudder("c_r_out", tmp, R["z0"] - gap, R["z1"] + gap, 0.0))
        bl.boolean(fin, cuts, "DIFFERENCE")
    for sign, sx in ((1, "L"), (-1, "R")):
        tp = build_tp(coll, mats["tail"], sign)
        out[tp.name] = tp
        if separate_surfaces:
            cuts = []
            for k in range(len(S.ELEVATOR_B) - 1):
                b0, b1 = S.ELEVATOR_B[k] + gap, S.ELEVATOR_B[k + 1] - gap
                piece = bl.duplicate(tp, f"Elevator_{k + 1}_{sx}")
                bl.boolean(piece, [tp_cutter(f"c_e{k}{sx}", tmp, sign, b0, b1, gap)], "INTERSECT")
                out[piece.name] = piece
            cuts.append(tp_cutter(f"c_eo{sx}", tmp, sign, S.ELEVATOR_B[0], S.ELEVATOR_B[-1], 0.0))
            bl.boolean(tp, cuts, "DIFFERENCE")
    out["Pod_Low"] = pod("Pod_Low", coll, mats["pod"], S.POD_LOW, tail=1.6)
    out["Pod_Main"] = pod("Pod_Main", coll, mats["pod"], S.POD_MAIN, tail=1.25)
    out["Pod_Top"] = pod("Pod_Top", coll, mats["pod"], S.POD_TOP, tail=1.1)
    out["FinTipFairing"] = tip_fairing("FinTipFairing", coll, mats["tail"])
    # small blade aerial on top of the top pod
    D = S.POD_TOP
    ztop = D["z"] + D["a"][2] * S.FIN_K
    out["Aerial_PodTop"] = bl.box("Aerial_PodTop", coll, (0.05, 0.45, 0.42), P(D["s"] + 0.3, 0.0, ztop + 0.16),
                                  mats["metal"], bevel=0.02)
    for o in list(tmp.objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(tmp)
    return out
