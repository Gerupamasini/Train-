"""Parts on the shell: the slot for the barrel (cutters, bolted frame,
fairing over it), the belt seam and the vertical seam, the doors, the
lifting eyes, the vent cap on the top and the two ladders on the front.
Every part is placed on the shell surface by ray casting (shell.hit)."""
import math

import bmesh
import numpy as np

import mk
import shell as SH
import spec as S
from frame import to_bl
from lib import bl
from lib import implicit as I

Z = np.array([0.0, 0.0, 1.0])
TRN = np.array([S.TRUNNION_F, 0.0, S.TRUNNION_Z])
DEP = math.radians(S.ELEV_MIN)                     # -15 deg
AX_DEP = np.array([math.cos(DEP), 0.0, math.sin(DEP)])
R_TOP_END = S.SLOT_HW                              # rounded rear end of the slot on the top
F_TOP_END_C = S.SLOT_F_TOP_END + R_TOP_END


# ---------------------------------------------------------------------------
# slot
# ---------------------------------------------------------------------------

def slot_cutters(coll, mat):
    """Solids removed from the shell: the vertical band |s| < SLOT_HW above
    the bore line at maximum depression, its rounded lower end (a cylinder
    round that line) and its rounded rear end on the top."""
    hw = S.SLOT_HW
    far = 6.5
    zf = S.TRUNNION_Z + (far - S.TRUNNION_F) * math.tan(DEP)
    poly = [(F_TOP_END_C, 5.2), (F_TOP_END_C, S.SLOT_FLOOR[0][1]), S.SLOT_FLOOR[1], (far, zf), (far, 5.2)]
    cut = []
    bm = mk.prism_local(poly, (0, 0, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0), -hw, hw)
    cut.append(mk.obj("_slot_band", bm, coll, mat, None))
    bm = mk.lathe([(0.0, hw), (far, hw)], TRN, AX_DEP, seg=48)
    cut.append(mk.obj("_slot_low", bm, coll, mat, None))
    bm = mk.lathe([(S.SLOT_FLOOR[0][1], hw), (5.2, hw)], (F_TOP_END_C, 0, 0), (0, 0, 1), seg=48)
    cut.append(mk.obj("_slot_top", bm, coll, mat, None))
    return cut


def slot_loop(offset, n=360):
    """Closed path on the shell at `offset` outside the slot edge: along both
    sides, round the lower end on the front face and the rear end on the top."""
    e = S.SLOT_HW + offset
    # side lines in the planes s = +-e (rays in the plane, top rear -> front)
    prof, _ = SH.plane_profile(e, -40, 175, n=900, origin_f=-0.4, origin_z=2.4)
    # lower end: where the bore line at max depression meets the front face
    H, nH = SH.hit(TRN, AX_DEP)
    u = np.array([0.0, 1.0, 0.0])
    v = np.cross(nH, u)
    v /= np.linalg.norm(v)
    if v[2] > 0:
        v = -v                                     # v points down the front face
    low = [H + e * (math.cos(t) * u + math.sin(t) * v) for t in np.linspace(0, math.pi, 40)]
    # rear end on the top
    T, nT = SH.top_point(F_TOP_END_C, 0.0)
    ut = np.cross(u, nT)                           # forward along the top
    ut /= np.linalg.norm(ut)
    if ut[0] < 0:
        ut = -ut
    rear = [T + e * (math.cos(t) * u - math.sin(t) * ut) for t in np.linspace(math.pi, 0, 40)]
    rear = rear[::-1]                              # from +s to -s round the back? (fixed below)
    # cut the side profile between the rear end and the lower end
    f_start = F_TOP_END_C
    i0 = int(np.argmin(np.abs(prof[:, 0] - f_start) + 10 * (prof[:, 2] < S.TRUNNION_Z)))
    d = np.linalg.norm(prof - low[0], axis=1)
    i1 = int(np.argmin(d))
    side = prof[i0:i1 + 1]
    right = side                                   # s = +e, from top rear to front low
    left = side[::-1].copy()
    left[:, 1] *= -1                               # s = -e, from front low to top rear
    # lower end goes from +e to -e (t = 0 -> pi passes below H)
    rear_pts = [T + e * (-math.sin(t) * ut + math.cos(t) * -u) for t in np.linspace(0, math.pi, 40)]
    # rear_pts: t=0 -> s = -e, t = pi/2 -> behind, t = pi -> s = +e
    loop = np.vstack([right, np.array(low), left, np.array(rear_pts)])
    loop = I.resample(loop, n, closed=True)
    # back onto the surface
    o = np.array([-0.6, 0.0, 2.3])
    P, N = I.project(SH.sdf, o, loop)
    return P, N


def slot_frame(coll, mats):
    P, N = slot_loop(S.FRAME_W / 2)
    bm = I.strip(P, N, S.FRAME_W, S.FRAME_T, 0.02, True, to_bl)
    ob = mk.obj("SlotFrame", bm, coll, mats["paint"], 35)
    # bolt heads on the frame centre line
    L = I.arclength(np.vstack([P, P[:1]]))
    nb = int(L[-1] / 0.22)
    bm = bmesh.new()
    Q = I.resample(P, nb, closed=True)
    Qp, Qn = I.project(SH.sdf, np.array([-0.6, 0.0, 2.3]), Q)
    for p, n in zip(Qp, Qn):
        mk.lathe([(0.0, 0.0), (0.0, 0.018), (0.012, 0.018), (0.016, 0.0)], p + n * (S.FRAME_T - 0.004), n, seg=8, bm=bm)
    return {"SlotFrame": ob, "SlotBolts": mk.obj("SlotBolts", bm, coll, mats["paint"], 35)}


def fairing(coll, mats):
    """Wedge-shaped fairing on top of the slot round the trunnion (photo 026:
    steep rear face, long slope down to the front).  It covers the top of the
    slot, so it is built with the elevating mass (est.)."""
    h = S.HOOD
    fs = np.concatenate([np.linspace(h["f0"], h["f_peak"], 6), np.linspace(h["f_peak"], h["f1"], 16)[1:]])
    hw = h["w"] / 2
    bm = bmesh.new()
    rings = []
    for f in fs:
        if f <= h["f_peak"]:
            t = (f - h["f0"]) / (h["f_peak"] - h["f0"])
            hh = 0.03 + (h["h"] - 0.03) * math.sin(t * math.pi / 2) ** 0.5
        else:
            t = (f - h["f_peak"]) / (h["f1"] - h["f_peak"])
            hh = 0.02 + (h["h"] - 0.02) * (1.0 - t)
        P, _ = SH.top_point(f, 0.0)
        base = P[2] - 0.10                       # sunk into the slot
        H = hh + 0.10
        sec = bl.rrect(2 * hw, H, min(0.06, H / 2 - 1e-3), 3)
        rings.append([bm.verts.new(to_bl((f, x, base + y + H / 2))) for x, y in sec])
    n = len(rings[0])
    for a, b in zip(rings[:-1], rings[1:]):
        for j in range(n):
            k = (j + 1) % n
            bm.faces.new((a[j], a[k], b[k], b[j]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    return {"SlotFairing": mk.obj("SlotFairing", bm, coll, mats["paint"], 35)}


# ---------------------------------------------------------------------------
# seams
# ---------------------------------------------------------------------------

def seam_band(coll, mats):
    b = S.BAND
    P, N = SH.level_loop(b["z"] - b["h"] / 2, n=900)
    # all round, up to the slot frame on the front
    keep = ~((P[:, 0] > 0) & (np.abs(P[:, 1]) < S.SLOT_HW + S.FRAME_W + 0.01))
    # loop starts at the rear (angle pi), so the kept run is contiguous
    idx = np.nonzero(keep)[0]
    P, N = P[idx], N[idx]
    # order: rear -> port side -> front?  level_loop runs rear, starboard,
    # front, port; rotate so the run starts at the front end of one side
    gaps = np.nonzero(np.diff(idx) > 1)[0]
    if len(gaps):
        g = gaps[0] + 1
        P = np.vstack([P[g:], P[:g]])
        N = np.vstack([N[g:], N[:g]])
    Nh = N.copy()
    Nh[:, 2] = 0
    Nh /= np.linalg.norm(Nh, axis=1, keepdims=True)
    bm = I.strip(P, Nh, b["h"], b["out"], 0.03, False, to_bl)
    # strip width is along B (in the surface) -> vertical here
    return {"SeamBand": mk.obj("SeamBand", bm, coll, mats["paint"], 35)}


def vertical_seam(coll, mats):
    """Thin cover strip over the sides and the top at f = VSEAM_F."""
    f = S.VSEAM_F
    o = np.array([f, 0.0, 2.0])
    ps = np.linspace(-math.pi / 2, math.pi / 2, 400)
    D = np.stack([np.zeros_like(ps), np.sin(ps), np.cos(ps)], axis=1)
    t = I.raycast(SH.sdf, o, D)
    P = o + D * t[:, None]
    N = I.normals(SH.sdf, P)
    out = {}
    lim = S.SLOT_HW + S.FRAME_W
    for side, nm in ((1, "L"), (-1, "R")):
        m = (P[:, 2] > S.Z_SEAM) & (side * P[:, 1] > lim)
        if m.sum() < 3:
            continue
        bm = I.strip(P[m], N[m], 0.035, 0.006, 0.01, False, to_bl)
        out["VSeam_" + nm] = mk.obj("VSeam_" + nm, bm, coll, mats["paint"], 35)
    return out


# ---------------------------------------------------------------------------
# doors
# ---------------------------------------------------------------------------

def door(coll, mats, side):
    d = S.DOOR
    p, n = SH.side_point(d["f"], d["z"], side)
    u, v, w = mk.frame_from_normal(n)
    if side < 0:
        u = -u                                      # u forward on both sides
    sfx = "L" if side > 0 else "R"
    out = {}
    outline = mk.stadium(d["w"], d["h"], 20)
    bm = mk.prism_local(outline, p, u, v, w, -0.02, d["t"])
    out["Door_" + sfx] = mk.obj("Door_" + sfx, bm, coll, mats["paint"], 35)
    # vent wheel in the middle: rim, hub, five spokes
    c = p + w * d["t"]
    bm = mk.ring_local(c + w * 0.02, w, S.DOOR_VENT_R, 0.016, seg=32, seg_r=8)
    mk.lathe([(0.0, 0.0), (0.0, 0.05), (0.04, 0.05), (0.045, 0.0)], c, w, seg=16, bm=bm)
    for k in range(5):
        a = 2 * math.pi * k / 5 + math.pi / 2
        dirn = math.cos(a) * u + math.sin(a) * v
        mid = c + w * 0.02 + dirn * S.DOOR_VENT_R / 2
        mk.box_local(mid, dirn, np.cross(w, dirn), w, S.DOOR_VENT_R, 0.03, 0.02, bm)
    out["DoorVent_" + sfx] = mk.obj("DoorVent_" + sfx, bm, coll, mats["paint"], 35)
    # hinges on the rear edge, latch handle at the front edge
    bm = bmesh.new()
    for y in (0.30, -0.30):
        q = p - u * (d["w"] / 2 - 0.01) + v * y + w * 0.02
        mk.lathe([(-0.07, 0.0), (-0.07, 0.03), (0.07, 0.03), (0.07, 0.0)], q, v, seg=10, bm=bm)
        mk.box_local(q + u * 0.08 + w * 0.005, u, v, w, 0.16, 0.10, 0.02, bm)
    q = p + u * (d["w"] / 2 - 0.08) + w * (d["t"] + 0.03)
    mk.lathe([(-0.12, 0.0), (-0.12, 0.014), (0.12, 0.014), (0.12, 0.0)], q, v, seg=8, bm=bm)
    for y in (0.12, -0.12):
        mk.box_local(q + v * y - w * 0.02, u, v, w, 0.025, 0.025, 0.05, bm)
    out["DoorHinges_" + sfx] = mk.obj("DoorHinges_" + sfx, bm, coll, mats["paint"], 35)
    # grab rail round the rear edge of the door, from above it to below it
    pts = []
    R = 0.5 * d["w"] + 0.13
    cz = 0.5 * d["h"] - 0.5 * d["w"]
    for t in np.linspace(math.radians(80), math.radians(180), 14):
        pts.append(p + u * (R * math.cos(t)) + v * (cz + R * math.sin(t)))
    for y in np.linspace(cz, -cz - 0.35, 10)[1:]:
        pts.append(p - u * R + v * y)
    pts = np.array(pts)
    P2, N2 = I.project(SH.sdf, np.array([d["f"], 0.0, d["z"]]), pts)
    rail = P2 + N2 * 0.07
    bm = I.tube(rail, 0.016, False, to_bl, seg=8)
    for k in (0, len(rail) // 2, len(rail) - 1):
        I_tube = I.tube(np.array([P2[k] - N2[k] * 0.02, rail[k]]), 0.012, False, to_bl, seg=6)
        _merge(bm, I_tube)
    out["DoorRail_" + sfx] = mk.obj("DoorRail_" + sfx, bm, coll, mats["paint"], 35)
    return out


def _merge(bm, other):
    me = __import__("bpy").data.meshes.new("_tmp")
    other.to_mesh(me)
    other.free()
    bm.from_mesh(me)
    __import__("bpy").data.meshes.remove(me)


# ---------------------------------------------------------------------------
# small fittings
# ---------------------------------------------------------------------------

def eye(bm, p, n, up=Z):
    """Lifting eye: base pad and a ring standing out of the surface."""
    u, v, w = mk.frame_from_normal(n, up)
    mk.box_local(p + w * 0.005, u, v, w, 0.10, 0.07, 0.03, bm)
    mk.ring_local(p + w * 0.065, u, 0.040, 0.011, seg=20, seg_r=6, bm=bm)


def eyes(coll, mats):
    bm = bmesh.new()
    for side in (1, -1):
        for f in S.EYES_F:
            p, n = SH.side_point(f, S.Z_SEAM + S.EYES_DZ, side)
            eye(bm, p, n)
        fe = S.FRONT_EYES
        p, n = SH.hit((0.0, side * fe["s"], fe["z"]), (1.0, 0.0, 0.0))
        eye(bm, p, n)
    return {"LiftingEyes": mk.obj("LiftingEyes", bm, coll, mats["paint"], 35)}


def vent_cap(coll, mats):
    vc = S.VENT
    p, n = SH.top_point(vc["f"], vc["s"])
    bm = mk.lathe([(-0.06, 0.0), (-0.06, vc["r"] - 0.02), (0.07, vc["r"] - 0.02), (0.09, vc["r"] - 0.045),
                   (0.09, 0.0)], p, n, seg=32)
    out = {"VentBase": mk.obj("VentBase", bm, coll, mats["paint"], 35)}
    bm = mk.lathe([(0.08, 0.0), (0.08, vc["r"] - 0.05), (vc["h"] - 0.035, vc["r"] - 0.05), (vc["h"] - 0.035, 0.0)],
                  p, n, seg=24)
    out["VentGap"] = mk.obj("VentGap", bm, coll, mats["dark"], 35)
    bm = mk.lathe([(vc["h"] - 0.05, 0.0), (vc["h"] - 0.05, vc["r"]), (vc["h"] - 0.02, vc["r"] + 0.005),
                   (vc["h"], vc["r"] - 0.03), (vc["h"] + 0.012, 0.0)], p, n, seg=32)
    out["VentCap"] = mk.obj("VentCap", bm, coll, mats["paint"], 35)
    return out


def ladders(coll, mats):
    """Two ladders on the front face beside the slot, from low on the front
    over the top edge (sketch plan: top ends at f ~ +0.9)."""
    lg = S.LADDER
    out = {}
    for side in (1, -1):
        sfx = "L" if side > 0 else "R"
        bm = bmesh.new()
        rails = []
        for x in (-lg["w"] / 2, lg["w"] / 2):
            s0 = side * (lg["s"] + x)
            P, N = SH.plane_profile(s0, 0, 170, n=700, origin_f=-0.3, origin_z=2.2)
            m = (P[:, 0] >= -0.1) & (P[:, 2] >= lg["z0"])
            # keep the run from the top end (f <= f_top) down the front
            m &= ~((P[:, 0] < lg["f_top"]) & (P[:, 2] > 3.0))
            P, N = P[m], N[m]
            R = P + N * lg["standoff"]
            R = I.resample(R, 120)
            rails.append((P, N, R))
            _merge(bm, I.tube(R, 0.022, False, to_bl, seg=8))
            # stand-offs
            for k in np.linspace(0, len(P) - 1, 5).astype(int)[[0, 2, 4]]:
                _merge(bm, I.tube(np.array([P[k] - N[k] * 0.02, P[k] + N[k] * lg["standoff"]]), 0.016, False, to_bl, 6))
        # rungs every `pitch` along the rail
        (_, _, Ra), (_, _, Rb) = rails
        La = I.arclength(Ra)
        for d in np.arange(0.15, La[-1] - 0.05, lg["pitch"]):
            pa = np.array([np.interp(d, La, Ra[:, k]) for k in range(3)])
            Lb = I.arclength(Rb)
            pb = np.array([np.interp(d * Lb[-1] / La[-1], Lb, Rb[:, k]) for k in range(3)])
            _merge(bm, I.tube(np.array([pa, pb]), 0.016, False, to_bl, seg=8))
        out["Ladder_" + sfx] = mk.obj("Ladder_" + sfx, bm, coll, mats["paint"], 35)
    return out


def build(coll, mats):
    out = {}
    out.update(slot_frame(coll, mats))
    out.update(seam_band(coll, mats))
    out.update(vertical_seam(coll, mats))
    for side in (1, -1):
        out.update(door(coll, mats, side))
    out.update(eyes(coll, mats))
    out.update(vent_cap(coll, mats))
    out.update(ladders(coll, mats))
    return out
