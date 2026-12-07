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
    H._ring_w.clear()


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
