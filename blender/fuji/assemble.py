"""Assemble the Fuji (空中戦艦「富士」, novel-cover version).

variant 'game' : separate parts, glazing, cockpit interiors, control surfaces
variant 'print': watertight parts for the print unions, shallow window recesses

The hull group (hull, windows, turrets, spray strakes, masts) is the H8K2 of
blender/h8k2 with a Hughes H-4 Hercules forebody: the blunt bullet bow with
a ball gun in its front face (bow.py) and the flight-deck house standing on
the hull top as a separate part (cockpit.py).  It is built once at y = 0
and placed twice: port hull "P_*" at y = +HULL_Y and starboard hull "S_*"
at y = -HULL_Y (the starboard copies share their meshes with the port ones,
except the hull skin, which gets its own paint atlas).
"""
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = os.path.dirname(HERE)
H8K2 = os.path.join(BLENDER, "h8k2")
for p in (BLENDER, H8K2, HERE):
    if p in sys.path:
        sys.path.remove(p)
    sys.path.insert(0, p)
# order: fuji modules first, then the h8k2 part modules, then lib

from lib import bl          # noqa: E402
import spec as S            # noqa: E402
import hull as H            # noqa: E402
import wing as W            # noqa: E402
import airframe as A        # noqa: E402
import glazing as G         # noqa: E402
import materials as M       # noqa: E402
import strake as K          # noqa: E402
import mk                   # noqa: E402
import fspec as F           # noqa: E402
import turboprop as TP      # noqa: E402
import tailgroup as TG      # noqa: E402
import spraylip as SL       # noqa: E402
import cockpit as CP        # noqa: E402
import bow as BW_           # noqa: E402

ROOT_NAME = "Fuji"


def cut(target, cutters, op="DIFFERENCE"):
    return mk.boolean(target, cutters, op)


def hull_group(coll, mats, game):
    """One hull with everything that belongs to it, at y = 0 (bow and
    cockpit: bow.py, cockpit.py)."""
    parts = {}
    hull = H.build(coll, mats["skin"])
    hull.name = "Hull"
    mk.shade(hull, 32)
    parts["Hull"] = hull
    ck_objs, ck_cut = CP.build(coll, mats, hull, game)
    parts.update({o.name: o for o in ck_objs})
    for o in K.build(coll, mats["bottom"], game):
        parts[o.name] = o
    # hull windows: none in the H-4 bow (the H8K2 bow windows), none beside
    # the house (the H8K2 flight-deck windows)
    keep = S.WINDOWS
    S.WINDOWS = tuple(w for w in S.WINDOWS if not (w["s1"] < 2.0 or
                                                   w["kind"] == "window" and w["s0"] < 8.0 and w["z1"] > 3.8))
    try:
        win_cut, win_glass = G.side_openings(coll, mats, depth_win=0.05 if game else 0.025, game=game)
    finally:
        S.WINDOWS = keep
    tur_objs, tur_cut = [], []
    for f in (G.dorsal_turret, G.tail_turret, G.blisters):
        o, c = f(coll, mats)
        if f is G.tail_turret:
            # the tail gun and lights stand at fixed H8K2 heights (glazing.py):
            # down with the slimmer tail end
            for ob in o:
                for pre, z in (("TailTurret_Gun", 4.45), ("TailLight", 3.42)):
                    if ob.name.startswith(pre):
                        ob.location.z += aft_z(S.S_HULL_END, z) - z
        tur_objs += o
        tur_cut += c
    with CP.on_roof():
        tur_objs += G.astrodome(coll, mats)
    tur_objs.append(CP.dome_gun(coll, mats))
    tur_objs += BW_.nose_gun(coll, mats, game)
    for o in SL.build(coll, mats["skin"]):
        parts[o.name] = o
    for c in win_cut + tur_cut:
        if c.data.materials and c.data.materials[0] is None:
            c.data.materials[0] = mats["skin"]
    if ck_cut:
        cut(hull, ck_cut)
    cut(hull, win_cut + tur_cut)
    parts.update({o.name: o for o in win_glass + tur_objs})
    # radio masts (no forward mast: the bow is clean; the main mast on the
    # house roof); the aerial runs from the aft dorsal mast to the fin
    keep = S.AERIALS, S.MASTS
    S.AERIALS = (("Mast_Main", "Mast_DorsalFwd"),
                 ("Mast_DorsalAft", (F.fin_le(F.AERIAL_FIN_Z) + 0.06, 0.0, F.AERIAL_FIN_Z)))
    S.MASTS = tuple((m[0], m[1], F.MAST_MAIN_H) + m[3:] if m[0] == "Mast_Main" else m
                    for m in S.MASTS if m[0] != "Mast_Fwd")
    try:
        for o in A.masts(coll, mats["strut"], CP.top_at):
            parts[o.name] = o
    finally:
        S.AERIALS, S.MASTS = keep
    if game:
        for o in CP.interior(coll, mats):
            parts[o.name] = o
    return parts


def place_hulls(base, cols):
    """Two hulls from the one built at y = 0."""
    out = {}
    dup = {k: (bl.duplicate(o, f"S_{k}", cols["S"], linked=(k != "Hull"))) for k, o in base.items()}
    for k, o in base.items():
        bl.link(o, cols["P"])
        o.name = f"P_{k}"
    for tag, sign in F.HULLS:
        for k, o0 in base.items():
            o = o0 if tag == "P" else dup[k]
            o.location.x += sign * F.HULL_Y
            out[f"{tag}_{k}"] = o
    return out


_ORIG = {}


def widen_hull():
    """Fat hulls: scale the H8K2 chine half-beam and shoulder half-width
    tables (fspec.HULL_WIDEN: more towards the blunt bow, less towards the
    tail), lower the shoulder and round the roof (fspec.HULL_ROUND).  Every
    part that follows the hull surface (windows, bow, strakes, turrets,
    cockpit house, spray lips) is built from these tables."""
    W = F.HULL_WIDEN

    def ease(a, b, s):
        t = min(1.0, max(0.0, (s - a) / (b - a)))
        return t * t * (3.0 - 2.0 * t)

    def aft(k, k_tail):
        return lambda s: k + (k_tail - k) * ease(W["tail_s0"], S.S_HULL_END, s)

    def factor(k, k_bow, k_tail):
        return lambda s: aft(k, k_tail)(s) + (k_bow - k) * (1.0 - ease(S.S_RING, W["bow_s"], s))

    for name, k in (("BEAM_FWD", factor(W["chine"], W["bow_chine"], W["tail_chine"])),
                    ("BEAM_AFT", aft(W["chine"], W["tail_chine"])),
                    ("BEAM_TAIL", aft(W["chine"], W["tail_chine"]))):
        f = _ORIG.setdefault(name, getattr(S, name))
        setattr(S, name, (lambda f, k: (lambda s: k(s) * f(s)))(f, k))
    fs = _ORIG.setdefault("SHOULDER_B", S.SHOULDER_B)
    s0, s1, b0 = S.S_RING, W["bow_s"], W["ring_b"]
    b1 = W["shoulder"] * fs(s1)

    k_sh = aft(W["shoulder"], W["tail_shoulder"])

    def shoulder_raw(s):
        if s >= s1:
            return k_sh(s) * fs(s)
        t = max(0.0, (s - s0) / (s1 - s0))
        return b0 + (b1 - b0) * t * t * (3.0 - 2.0 * t)

    def beam(s):
        return S.BEAM_FWD(s) if s <= S.S_STEP1 else (S.BEAM_AFT(s) if s <= S.S_STEP2 else S.BEAM_TAIL(s))

    def shoulder_b(s):
        # behind the bow flare the hull caps the shoulder at the chine beam;
        # a smooth minimum on the forebody, or the side below the cockpit
        # shows a crease where they cross
        b = shoulder_raw(s)
        if s < H.S_FLARE or s > S.S_STEP1:
            return b
        c, k = beam(s) - 0.006, 0.03
        h = min(1.0, max(0.0, 0.5 + 0.5 * (c - b) / k))
        return c + (b - c) * h - k * h * (1.0 - h)
    S.SHOULDER_B = shoulder_b
    R = F.HULL_ROUND
    f = _ORIG.setdefault("SHOULDER_Z", S.SHOULDER_Z)
    S.SHOULDER_Z = lambda s: f(s) - R["shoulder_drop"]
    g = _ORIG.setdefault("ROOF_N", S.ROOF_N)
    S.ROOF_N = lambda s: min(g(s), R["roof_n"])
    slim_afterbody()
    H._ring_w.clear()


def _np_ease(a, b, s):
    t = np.clip((np.asarray(s, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _scalar(v):
    return float(v) if np.ndim(v) == 0 else v


_AFT = {}


def aft_z(s, z):
    """Height z on the side of the H8K2 afterbody at station s, moved onto the
    slim boom: the same fraction of the way from the chine up to the top."""
    if s <= S.S_STEP1:
        return z
    O = _ORIG
    chine = O["CHINE_AFT"] if s <= S.S_STEP2 else O["CHINE_TAIL"]
    co, to = float(chine(s)), float(O["TOP"](s))
    cn, tn = co + float(_AFT["keel"](s)), to + float(_AFT["top"](s))
    return cn + (z - co) * (tn - cn) / (to - co)


def aft_scale(s):
    """Depth of the slim boom over that of the H8K2 afterbody at s."""
    if s <= S.S_STEP1:
        return 1.0
    keel = _ORIG["KEEL_AFT"] if s <= S.S_STEP2 else _ORIG["KEEL_TAIL"]
    ko, to = float(keel(s)), float(_ORIG["TOP"](s))
    return (to + float(_AFT["top"](s)) - ko - float(_AFT["keel"](s))) / (to - ko)


def slim_afterbody():
    """Slim tail boom behind the wing (fspec.HULL_AFT, on the lines of
    widen_hull): top line lowered towards the fins, keel and chines swept up
    behind the rear step, chine and shoulder half-widths narrowed, shoulder
    raised for a round boom.  The windows, hatches, blister, hinomaru and
    tail-turret heights on the afterbody move with it (aft_z)."""
    import copy
    A_ = F.HULL_AFT
    def clamped(pts):              # geom tables extrapolate linearly: hold the end values
        f, lo, hi = S.table(pts), pts[0][0], pts[-1][0]
        return lambda s: f(np.clip(s, lo, hi))
    dt, dk, kb = (clamped(A_[k]) for k in ("top", "keel", "beam"))
    _AFT.update(top=dt, keel=dk, beam=kb)
    for k in ("TOP", "KEEL_FWD", "KEEL_AFT", "KEEL_TAIL", "CHINE_AFT", "CHINE_TAIL"):
        _ORIG.setdefault(k, getattr(S, k))
    S.TOP = (lambda f: lambda s: _scalar(f(s) + dt(s)))(_ORIG["TOP"])
    for k in ("KEEL_AFT", "KEEL_TAIL", "CHINE_AFT", "CHINE_TAIL"):
        setattr(S, k, (lambda f: lambda s: _scalar(f(s) + dk(s)))(_ORIG[k]))
    # half-widths: the widened lines of widen_hull (set afresh on every call)
    for k in ("BEAM_AFT", "BEAM_TAIL", "SHOULDER_B"):
        setattr(S, k, (lambda f: lambda s: _scalar(f(s) * kb(s)))(getattr(S, k)))
    zs0 = S.SHOULDER_Z
    r0, r1 = A_["roof_s"]

    def shoulder_z(s):
        z = zs0(s)
        zr = S.TOP(s) - A_["roof_k"] * S.SHOULDER_B(s)
        return _scalar(z + _np_ease(r0, r1, s) * np.maximum(0.0, zr - z))
    S.SHOULDER_Z = shoulder_z

    # features on the afterbody keep their place between keel and top
    for k in ("WINDOWS", "BLISTER", "TAIL_TURRET", "HINOMARU_HULL"):
        _ORIG.setdefault(k, copy.deepcopy(getattr(S, k)))
    wins = []
    for w in _ORIG["WINDOWS"]:
        w = dict(w)
        sm = 0.5 * (w["s0"] + w["s1"])
        for k in ("z0", "z1"):
            w[k] = aft_z(sm, w[k])
        wins.append(w)
    S.WINDOWS = type(_ORIG["WINDOWS"])(wins)
    B = dict(_ORIG["BLISTER"])
    sm = 0.5 * (B["s0"] + B["s1"])
    B["z0"], B["z1"] = aft_z(sm, B["z0"]), aft_z(sm, B["z1"])
    S.BLISTER = B
    T = dict(_ORIG["TAIL_TURRET"])
    for k in ("z0", "z1", "glass_z0", "glass_zm"):
        T[k] = aft_z(S.S_HULL_END, T[k])
    S.TAIL_TURRET = T
    Hm = dict(_ORIG["HINOMARU_HULL"])
    Hm["z"] = aft_z(Hm["s"], Hm["z"])
    k = aft_scale(Hm["s"])                     # the disc as big for the boom as on the H8K2
    Hm["r_red"], Hm["r_white"] = k * Hm["r_red"], k * Hm["r_white"]
    S.HINOMARU_HULL = F.HINOMARU_HULL = Hm


def build(variant="game"):
    game = variant == "game"
    widen_hull()
    BW_.install()
    bl.reset_scene()
    mats = M.build()
    root = bl.collection(ROOT_NAME)
    cols = {k: bl.collection(f"Fuji_{k}", root) for k in
            ("PortHull", "StbdHull", "Wing", "Engines", "Tail", "_Build")}
    parts = {}

    # --- the two hulls ----------------------------------------------------------
    base = hull_group(cols["_Build"], mats, game)
    parts.update(place_hulls(base, {"P": cols["PortHull"], "S": cols["StbdHull"]}))

    # --- wings: H8K2 halves outboard of each hull, centre wing between -----------
    wings = W.build(cols["Wing"], mats, separate_surfaces=game)
    for k, o in wings.items():
        o.location.x += (1 if k.endswith("_L") else -1) * F.HULL_Y
    parts.update(wings)
    if game:
        for o in A.hinge_brackets(cols["Wing"], mats["metal"]):
            o.location.x += (1 if "_L_" in o.name else -1) * F.HULL_Y
            parts[o.name] = o

    # --- centre wing, tail ---------------------------------------------------------
    parts.update(TG.build(cols["Tail"], mats, game))
    cw = parts["Wing_Centre"]
    bl.link(cw, cols["Wing"])

    # --- turboprops ----------------------------------------------------------------
    for o in TP.build(cols["Engines"], mats):
        parts[o.name] = o

    bpy.data.collections.remove(cols["_Build"])
    return parts, cols, mats


def rename_materials(mats):
    for m in bpy.data.materials:
        if m.name.startswith("H8K_"):
            m.name = "Fuji_" + m.name[4:]


if __name__ == "__main__":
    build("game")
