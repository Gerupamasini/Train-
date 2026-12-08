"""Main wing of the Lun: unswept leading edge (s 28.0), trailing edge swept
forward (s 43.0 at the hull, 37.9 at the tip), a thick cambered section with
a nearly flat bottom (about 10 %), 3 deg anhedral, end-plate floats at the
tips; six slotted flap segments a side hang down as on display (top and
front views of the three-view drawing, photographs at Derbent).

Span coordinate b (m from the centre line, + = port).  Each half is one loft
from the centre line (buried in the hull) into the end plate.
"""
import math

import bmesh
import numpy as np

import spec as S
from geom import P, airfoil
import mk

NF = 88
CAMBER = 0.035
CAM_POS = 0.30
B_END = S.WING_TIP_B + 0.45          # the loft runs into the end plate


def le(b):
    return S.WING_LE_S


def te(b):
    return float(S.WING_TE(min(abs(b), S.WING_TIP_B)))


def chord(b):
    return te(b) - le(b)


def section(b):
    """(s, z) round the section: TE upper -> LE -> TE lower."""
    b = abs(b)
    c = chord(b)
    l0 = le(b)
    zc = S.wing_chord_plane(b)
    ti = math.tan(math.radians(S.WING_INCIDENCE))
    foil = airfoil(NF // 2 + 1, t=S.WING_TC, camber=CAMBER, cam_pos=CAM_POS, te_thick=0.004)
    out = []
    for x, z in foil:
        # flatten the lower surface (the Lun's wing bottom is nearly flat)
        if z < 0:
            z *= 0.55
        s = l0 + x * c
        out.append((s, zc + z * c + (l0 + 0.35 * c - s) * ti))
    return out


def surface_z(s, b, which="upper"):
    sec = section(b)
    half = len(sec) // 2
    pts = sec[:half + 1][::-1] if which == "upper" else sec[half:]
    xs = [p[0] for p in pts]
    if s < min(xs) or s > max(xs):
        return None
    return float(np.interp(s, xs, [p[1] for p in pts]))


def span_stations():
    keys = list(np.linspace(0.0, S.WING_ROOT_B, 4)) + list(np.linspace(S.WING_ROOT_B, S.WING_TIP_B, 44)[1:])
    for e in S.FLAP_B:
        k = int(np.argmin([abs(x - e) for x in keys]))
        keys[k] = e
    keys = sorted(set(round(k, 5) for k in keys))
    return keys + [B_END]


def build_half(coll, mat, sign=+1, name="Wing_L"):
    bs = span_stations()
    rings = [[P(s, sign * b, z) for s, z in section(b)] for b in bs]
    if sign < 0:
        rings = [list(reversed(r)) for r in rings]
    vp = np.array(bs) / B_END
    rect = (0.0, 0.0, 0.5, 1.0) if sign > 0 else (0.5, 0.0, 1.0, 1.0)
    return mk.solid_loft(name, coll, rings, mat, cap0="flat", cap1="flat", uv_rect=rect, vparam=vp, smooth=30.0)


# ---------------------------------------------------------------------------
# flaps: six segments a side between FLAP_B, hinge on FLAP_HINGE
# ---------------------------------------------------------------------------

def hinge_s(b):
    return float(S.FLAP_HINGE(abs(b)))


def plan_prism(name, coll, pts_sb, sign, z0=-2.0, z1=9.0):
    bm = bmesh.new()
    lo = [bm.verts.new(P(s, sign * b, z0)) for s, b in pts_sb]
    hi = [bm.verts.new(P(s, sign * b, z1)) for s, b in pts_sb]
    k = len(pts_sb)
    for i in range(k):
        j = (i + 1) % k
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bm.faces.new(lo)
    bm.faces.new(list(reversed(hi)))
    return mk.to_object(name, bm, coll)


def flap_cutter(name, coll, sign, b0, b1, grow=0.0, n=8):
    pts = []
    for i in range(n + 1):
        b = b0 - grow + (b1 - b0 + 2 * grow) * i / n
        pts.append((hinge_s(b) - grow, b))
    for i in range(n, -1, -1):
        b = b0 - grow + (b1 - b0 + 2 * grow) * i / n
        pts.append((te(b) + 0.6, b))
    return plan_prism(name, coll, pts, sign)


def hinge_axis(sign, b0, b1):
    """Hinge line of a flap segment (two points, Blender frame) through the
    lower part of the section (the flaps hinge below the wing)."""
    pts = []
    for b in (b0, b1):
        s = hinge_s(b)
        zl = surface_z(s, b, "lower")
        zu = surface_z(s, b, "upper")
        pts.append(P(s, sign * b, zl + 0.30 * (zu - zl)))
    return pts


def endplate_section(s):
    """Cross-section of the end-plate float at station s, port side: list of
    (b, z) round the section (outboard face is flat, inboard face meets the
    wing; vee bottom)."""
    E = S.ENDPLATE
    zk = float(E["keel"](s))
    zt = float(E["top"](s))
    b0, b1 = E["b_in"], E["b_out"]
    w = b1 - b0
    bc = b0 + 0.5 * w
    h = max(zt - zk, 0.05)
    n = 10
    zch = zk + min(0.28, 0.4 * h)          # chine of the vee bottom
    # rounded top from the outboard face over to the inboard face
    pts = [(bc + 0.5 * w * math.cos(math.pi * i / (n - 1)),
            zt - min(0.30, 0.4 * h) * (1 - math.sin(math.pi * i / (n - 1))) ** 1.5) for i in range(n)]
    # down the inboard wall, round the vee bottom, up the outboard wall
    pts.append((b0, zch))
    pts.append((bc, zk))
    pts.append((b1, zch))
    return pts


def build_endplate(coll, mat, sign, name):
    E = S.ENDPLATE
    ss = list(E["s0"] + (E["s1"] - E["s0"]) * (0.5 - 0.5 * np.cos(np.linspace(0.02, math.pi - 0.02, 46))))
    rings = []
    for s in ss:
        rings.append([P(s, sign * b, z) for b, z in endplate_section(s)])
    if sign < 0:
        rings = [list(reversed(r)) for r in rings]
    t0 = P(E["s0"], sign * 0.5 * (E["b_in"] + E["b_out"]), float(E["keel"](E["s0"])))
    t1 = P(E["s1"], sign * 0.5 * (E["b_in"] + E["b_out"]), 0.5 * (float(E["keel"](E["s1"])) + float(E["top"](E["s1"]))))
    return mk.solid_loft(name, coll, rings, mat, cap0="fan", cap1="fan", tip0=t0, tip1=t1, smooth=40.0)


def build(coll, mats, separate_surfaces=True):
    """Returns dict of objects: Wing_L/R, Flap_<k>_L/R (k = 1..6 from the
    root), Endplate_L/R."""
    from lib import bl
    import bpy
    from mathutils import Matrix
    out = {}
    tmp = bl.collection("_tmp_wing")
    gap = 0.04
    for sign, sx in ((+1, "L"), (-1, "R")):
        w = build_half(coll, mats["wing"], sign, f"Wing_{sx}")
        if separate_surfaces:
            outer_cuts = []
            for k in range(len(S.FLAP_B) - 1):
                b0, b1 = S.FLAP_B[k] + gap, S.FLAP_B[k + 1] - gap
                piece = bl.duplicate(w, f"Flap_{k + 1}_{sx}")
                c_in = flap_cutter(f"c_in{k}{sx}", tmp, sign, b0, b1, grow=0.0)
                # shift the inner cutter aft of the hinge by the gap
                for v in c_in.data.vertices:
                    v.co.y += gap
                bl.boolean(piece, [c_in], "INTERSECT")
                outer_cuts.append(flap_cutter(f"c_out{k}{sx}", tmp, sign, S.FLAP_B[k], S.FLAP_B[k + 1], grow=0.0))
                # hang the flap down about its hinge line
                a, bpt = hinge_axis(sign, b0, b1)
                ax = (bpt - a).normalized()
                ang = math.radians(S.FLAP_DEFLECT) * (1 if sign > 0 else -1)
                R = Matrix.Translation(a) @ Matrix.Rotation(-ang, 4, ax) @ Matrix.Translation(-a)
                piece.data.transform(R)
                out[piece.name] = piece
            bl.boolean(w, outer_cuts, "DIFFERENCE")
            # hinge brackets under the wing at the segment ends
            for k, b in enumerate(S.FLAP_B[:-1] + [S.FLAP_B[-1] - 0.25]):
                nm = f"FlapBracket_{k}_{sx}"
                out[nm] = flap_bracket(nm, coll, mats["wing"], b + (0.15 if k == 0 else 0.0), sign)
        out[f"Wing_{sx}"] = w
        out[f"Endplate_{sx}"] = build_endplate(coll, mats["float"], sign, f"Endplate_{sx}")
    for o in list(tmp.objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(tmp)
    return out


def flap_bracket(name, coll, mat, b, sign):
    """Hinge bracket under the wing: a thin keel from in front of the hinge to
    the hinge point, the flap hangs from it."""
    h = hinge_s(b)
    s0, s1 = h - 1.6, h + 0.25
    rings = []
    for s in np.linspace(s0, s1, 10):
        t = (s - s0) / (s1 - s0)
        zl = surface_z(min(s, te(b) - 0.05), b, "lower")
        depth = 0.10 + 0.32 * math.sin(0.5 * math.pi * min(1.0, t / 0.85))
        w = 0.05
        top = zl + 0.10
        bot = zl - depth
        ring = []
        for k in range(10):
            a = 2 * math.pi * k / 10
            c, sn = math.cos(a), math.sin(a)
            zz = top if sn > 0 else bot
            ring.append(P(s, sign * (b + w * c), 0.5 * (top + bot) + (zz - 0.5 * (top + bot)) * abs(sn)))
        rings.append(ring)
    return mk.solid_loft(name, coll, rings, mat, cap0="fan", cap1="fan", smooth=40.0)
