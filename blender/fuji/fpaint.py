"""Texture atlases of the Fuji: UV packing, painting and PBR materials.

Painting is the position-map method of blender/h8k2/texture.py: every
textured object is rasterised into its atlas with the aircraft-frame
position of each texel, and paint, seams, rivets and markings are
functions of that position.

  hull_p, hull_s : the two hull skins (each its own mesh and atlas, painted
                   in hull-local coordinates; the hinomaru goes on the
                   outboard side only)
  cockpit        : the flight-deck house (one mesh for both hulls, painted
                   in hull-local coordinates; smart-projected UVs)
  wing           : outer wings (H8K2 halves), centre wing, ailerons, flaps
  tail           : fin + rudder (the starboard ones share the port mesh),
                   tailplane + elevator
  misc           : turboprop nacelles, fin-root fairing, tail turret,
                   dorsal turret ring, spray lips, cockpit loop aerial

The cover is a line drawing without colours: the scheme is the H8K2 one
(濃緑色 upper surfaces, 明灰白色 under surfaces, light grey hull bottoms,
yellow IFF strips), with the hinomaru where the drawing shows discs (near
both wing tips) and on the outboard hull sides as on the H8K2.
"""
import time

import bpy
import numpy as np

import fspec as F
import cockpit as CP
import spec as S
import texture as T
import finish as FN
from texture import GREEN, GREY_B, GREY_U, YELLOW, RED, WHITE, ALU, mix, disc, line_mask, line_at, dots

ATLASES = {
    "hull_p": (8192, 2048),
    "hull_s": (8192, 2048),
    "wing": (8192, 2048),
    "tail": (4096, 2048),
    "misc": (4096, 4096),
    "cockpit": (2048, 2048),
}
SKIN_MATS = ("H8K_Skin", "H8K_Wing", "H8K_Cowl", "H8K_Strut")
SOOT = np.array([0.04, 0.035, 0.03], np.float32)
ANTI_GLARE = np.array([0.013, 0.014, 0.013], np.float32)

# wing atlas: port outer wing | centre wing | starboard outer wing along u,
# widths in proportion to their span
_OUT = S.WING_TIP_B
_CEN = 2 * (F.HULL_Y + F.CENTRE_OVERLAP)
_TOT = 2 * _OUT + _CEN
U_L = (0.0, _OUT / _TOT)
U_C = (_OUT / _TOT, (_OUT + _CEN) / _TOT)
U_R = ((_OUT + _CEN) / _TOT, 1.0)


def _remap_u(ob, src, dst, pad=0.002):
    """Linear map of the U range src -> dst (with a gap), V kept."""
    uvl = ob.data.uv_layers.active
    a = np.empty(len(uvl.data) * 2)
    uvl.data.foreach_get("uv", a)
    a = a.reshape(-1, 2)
    zero = np.abs(a).sum(1) < 1e-7          # boolean faces: keep their zero UVs
    t = np.clip((a[:, 0] - src[0]) / (src[1] - src[0]), 0, 1)
    a[:, 0] = np.where(zero, 0.0, dst[0] + pad + (dst[1] - dst[0] - 2 * pad) * t)
    a[:, 1] = np.where(zero, 0.0, pad + (1 - 2 * pad) * np.clip(a[:, 1], 0, 1))
    uvl.data.foreach_set("uv", a.ravel())


def _pack(ob, rect):
    """finish.uv_pack, keeping the zero UVs of boolean faces at zero."""
    uvl = ob.data.uv_layers.active
    a = np.empty(len(uvl.data) * 2)
    uvl.data.foreach_get("uv", a)
    zero = (np.abs(a.reshape(-1, 2)).sum(1) < 1e-7)
    FN.uv_pack(ob, rect)
    a = np.empty(len(uvl.data) * 2)
    uvl.data.foreach_get("uv", a)
    a = a.reshape(-1, 2)
    a[zero] = 0.0
    uvl.data.foreach_set("uv", a.ravel())


MISC_PREFIX = ("Nacelle_", "TailFairing_P", "P_TailTurret", "P_DorsalTurret_Ring", "P_SprayLip", "P_CockpitLoop")


def smart_uv(ob, margin=0.004):
    """Fresh non-overlapping UVs (smart project) for a boolean-built part."""
    import math
    if bpy.context.object is not None and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(55), island_margin=margin, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    ob.select_set(False)


def prepare(parts):
    """Group the textured objects per atlas and pack their UVs (once)."""
    P = parts
    g = {"hull_p": [P["P_Hull"]], "hull_s": [P["S_Hull"]], "wing": [], "tail": [], "misc": [],
         "cockpit": [P["P_Cockpit"]]}
    smart_uv(P["P_Cockpit"])          # the starboard house shares the mesh
    for k in ("Wing_L", "Aileron_L", "Flap_L"):
        if k in P:
            _remap_u(P[k], (0.0, 0.5), U_L)
            g["wing"].append(P[k])
    _remap_u(P["Wing_Centre"], (0.0, 1.0), U_C)
    g["wing"].append(P["Wing_Centre"])
    for k in ("Wing_R", "Aileron_R", "Flap_R"):
        if k in P:
            _remap_u(P[k], (0.5, 1.0), U_R)
            g["wing"].append(P[k])
    pad = 0.003
    for k in ("Fin_P", "Rudder_P"):
        if k in P:
            _pack(P[k], (pad, pad, 0.5 - pad, 1 - pad))
            g["tail"].append(P[k])
    for k in ("Tailplane", "Elevator"):
        if k in P:
            _pack(P[k], (0.5 + pad, pad, 1 - pad, 1 - pad))
            g["tail"].append(P[k])
    misc = [o for k, o in sorted(P.items()) if k.startswith(MISC_PREFIX) and not k.endswith("_Glass")]
    for o, r in zip(misc, FN.grid_rects(len(misc))):
        FN.ensure_uv(o)
        _pack(o, r)
        g["misc"].append(o)
    return g


# ---------------------------------------------------------------------------
# hulls
# ---------------------------------------------------------------------------

def chine_z(s):
    zc = np.where(s <= S.S_STEP1, S.CHINE_FWD(np.clip(s, 0.12, S.S_STEP1)),
                  np.where(s <= S.S_STEP2, S.CHINE_AFT(np.clip(s, S.S_STEP1, S.S_STEP2)),
                           S.CHINE_TAIL(np.clip(s, S.S_STEP2, S.S_HULL_END))))
    return zc


def paint_hull(p, sign):
    """The H8K2 hull scheme in hull-local coordinates (p.y = y - sign*HULL_Y).
    sign: +1 port hull, -1 starboard hull; the outboard side is y*sign > 0."""
    s, y, z, n = p.s, p.y, p.z, p.nrm
    zc = chine_z(s)
    bottom = (z < zc + 0.03).astype(np.float32)
    p.fill(GREY_B, bottom)
    p.rough = np.where(bottom > 0.5, 0.62, p.rough)
    # anti-glare panel ahead of the windscreen (cover: dark, narrowing forward)
    glare = CP.glare_mask(s, y, z) & (n[..., 2] > 0.2)
    p.fill(ANTI_GLARE, glare)
    p.rough = np.where(glare, 0.60, p.rough)
    p.glare = glare               # darkened again after the sun fade (paint())
    side = np.abs(n[..., 1]) > 0.55
    trans = line_mask(s, S.FRAME_PITCH, 0.004, offset=0.33)
    trans_minor = line_mask(s, S.FRAME_PITCH, 0.003, offset=0.33 + S.FRAME_PITCH / 2) * 0.6
    longi_side = line_at(z, S.SIDE_SEAMS_Z, 0.004) * side
    longi_roof = line_at(np.abs(y), [0.32, 0.78], 0.004) * (~side) * (z > 3.0)
    longi_bot = line_at(np.abs(y), [0.40, 0.95], 0.004) * (~side) * (z < 3.0)
    p.seam(np.maximum.reduce([trans, trans_minor, longi_side, longi_roof, longi_bot]))
    rv = T.dots(s, z, S.FRAME_PITCH, 0.045, 0.0035, off_a=0.33 + 0.018) * side
    rv = np.maximum(rv, dots(s, z, S.FRAME_PITCH / 2, 0.045, 0.0028, off_a=0.33 - 0.018) * side)
    for zz in S.SIDE_SEAMS_Z:
        rv = np.maximum(rv, dots(s, z, 0.045, 10.0, 0.0030, off_b=zz + 0.016) * side)
    p.rivets(rv)
    p.seam(line_at(np.abs(y), [0.06], 0.006) * (z < 2.0), 0.0012, 0.2)
    # hinomaru (white border) on the outboard side of the aft hull
    Hm = F.HINOMARU_HULL
    outb = side & (y * sign > 0)
    p.fill(WHITE, disc((s, z), (Hm["s"], Hm["z"]), Hm["r_white"]) * outb)
    p.fill(RED, disc((s, z), (Hm["s"], Hm["z"]), Hm["r_red"]) * outb)
    # draught marks: white ticks with frame numbers just above the chine
    D = S.DRAFT_MARKS
    marks = np.zeros_like(s)
    for k in range(1, D["n"] + 1):
        sk = D["first"] + D["pitch"] * (k - 1)
        sel = side & (np.abs(s - sk) < 0.30)
        if not sel.any():
            continue
        zz = float(chine_z(np.array(sk))) + 0.06
        tick = sel & (np.abs(s - sk) < 0.012) & (z > zz) & (z < zz + 0.17)
        marks = np.maximum(marks, tick.astype(np.float32))
        lab = D.get("labels", ())
        txt = T.text_stamp(lab[k - 1] if k <= len(lab) else str(k - len(lab)), 120)
        hh = 0.09
        ww = hh * txt.shape[1] / txt.shape[0]
        a_ = np.where(y > 0, s, 2 * sk - s)
        marks = np.maximum(marks, T.stamp(txt, a_, z, sk - ww / 2, sk + ww / 2, zz + 0.20, zz + 0.20 + hh) * sel)
    p.fill(WHITE, marks)
    # spray and water-line staining on the bottom
    wl = np.exp(-((z - (zc + 0.03)) / 0.06) ** 2) * (s > 2.0) * (s < 21.0)
    p.base = mix(p.base, np.array([0.12, 0.13, 0.10], np.float32), 0.22 * p.weather * wl * p.n1)
    # turbine soot carried back along the inboard top of the hull from the
    # centre-wing trailing edge (both hulls sit between engine wakes)
    stain = np.clip(1 - np.abs(y * sign + 0.7) / 0.6, 0, 1) * np.clip((s - 14.5) / 1.5, 0, 1) * \
        np.clip((19.0 - s) / 3.0, 0, 1) * (z > 4.3) * p.n2
    p.base *= (1 - 0.18 * p.weather * stain)[..., None]


def paint_cockpit(p):
    """The flight-deck house in hull-local coordinates: the upper-surface
    green, the anti-glare cowl, frame joints across the roof and walls, a
    joint along the top of the wall and roof stringers, rivets on the frames."""
    s, y, z, n = p.s, p.y, p.z, p.nrm
    CK = F.COCKPIT
    glare = CP.glare_mask(s, y, z) & (n[..., 2] > 0.2)
    p.fill(ANTI_GLARE, glare)
    p.rough = np.where(glare, 0.60, p.rough)
    p.glare = glare
    ss = np.linspace(0.0, CK["rear"][1] + 0.5, 1201)
    zw = np.interp(s, ss, [CP.roof_z(float(x)) - CK["edge"] for x in ss])
    wall = np.abs(n[..., 1]) > 0.7
    roof = n[..., 2] > 0.7
    trans = line_mask(s, S.FRAME_PITCH, 0.004, offset=0.33) * (s > CK["knuckle"][0] + 0.9)
    longi = np.maximum(line_at(z - zw, [0.012], 0.004) * wall, line_at(np.abs(y), [0.42], 0.004) * roof)
    p.seam(np.maximum(trans, longi) * (~glare))
    rv = dots(s, z, S.FRAME_PITCH, 0.045, 0.0035, off_a=0.33 + 0.018) * wall * (s > CK["knuckle"][0] + 0.9)
    p.rivets(rv)


# ---------------------------------------------------------------------------
# wings
# ---------------------------------------------------------------------------

def paint_wing(p):
    s, y, z, n = p.s, p.y, p.z, p.nrm
    ay = np.abs(y)
    b = np.maximum(ay - F.HULL_Y, 0.0)            # outer-wing span station (0 on the centre wing)
    lower = n[..., 2] < -0.05
    p.fill(GREY_U, lower.astype(np.float32))
    le, te = S.WING_LE(b), S.WING_TE(b)
    x = (s - le) / np.maximum(te - le, 1e-3)
    # yellow IFF leading edge on the inner part of each outer wing
    yel = (x < np.where(lower, 0.07, 0.10)) & (b > F.IFF_SPAN[0]) & (b < F.IFF_SPAN[1])
    p.fill(YELLOW, yel.astype(np.float32))
    # hinomaru upper and lower near the tips (no border)
    Hw = F.HINOMARU_WING
    sc = S.WING_LE(Hw["b"]) + Hw["chord_frac"] * (S.WING_TE(Hw["b"]) - S.WING_LE(Hw["b"]))
    p.fill(RED, disc((s, b), (sc, Hw["b"]), Hw["r"]) * (ay > F.HULL_Y))
    # ribs (chordwise, continued across the centre wing) and spar lines
    ribs = line_mask(ay - F.HULL_Y, 0.58, 0.004, offset=0.2)
    spars = line_at(x, [0.12, 0.30, 0.58, 0.74], 0.0012)
    p.seam(np.maximum(ribs * (x < 0.74), spars))
    p.rivets(dots(ay - F.HULL_Y, x, 0.58, 0.012, 0.0032, off_a=0.2 + 0.016) * (x < 0.74))
    # fabric control surfaces of the outer wings: raised rib tapes
    aft = (x > 0.76) & (b > S.FLAP["b0"] - 0.05)
    p.rivets(line_mask(b, 0.22, 0.010) * aft, 0.0010)
    p.rough = np.where(aft, p.rough + 0.08, p.rough)
    # walkways on the centre wing beside each hull
    walk = (ay < F.HULL_Y - 1.10) & (ay > F.HULL_Y - 2.40) & (x > 0.20) & (x < 0.70) & ~lower
    inner = (ay < F.HULL_Y - 1.13) & (ay > F.HULL_Y - 2.37) & (x > 0.205) & (x < 0.695)
    p.fill(np.array([0.05, 0.05, 0.05], np.float32), (walk & ~inner).astype(np.float32) * 0.6)
    # jet-pipe soot on the under surface behind each nacelle tub, and a
    # lighter wake over the top behind the nacelle fairings
    for e in F.ENGINES:
        st_end = e["le"] + F.TUB_END * (e["te"] - e["le"])
        wake = np.exp(-((b - e["b"]) / 0.40) ** 2) * np.clip((s - st_end + 0.3) / 0.4, 0, 1) * \
            np.clip((e["te"] + 0.3 - s) / 0.8, 0, 1)
        p.base = mix(p.base, SOOT, 0.55 * p.weather * wake * lower * (0.5 + 0.5 * p.n2))
        top = np.exp(-((b - e["b"]) / 0.55) ** 2) * np.clip((s - e["le"] - F.TOP_FAIR) / 1.0, 0, 1) * \
            np.clip((e["te"] + 0.3 - s) / 2.5, 0, 1)
        p.base = mix(p.base, SOOT, 0.25 * p.weather * top * (~lower) * (0.5 + 0.5 * p.n2))
    # leading-edge paint wear
    wear = np.clip((p.n2 - 0.70) / 0.05, 0, 1) * (x < 0.010) * p.weather
    p.base = mix(p.base, ALU, wear * 0.55)
    p.metal = np.maximum(p.metal, wear * 0.7)


# ---------------------------------------------------------------------------
# tail
# ---------------------------------------------------------------------------

def paint_tail(p, oid, names):
    s, y, z, n = p.s, p.y, p.z, p.nrm
    fin = np.isin(oid, [i for i, nm in enumerate(names) if nm.startswith(("Fin_", "Rudder_"))])
    tp = ~fin
    lower = n[..., 2] < -0.3
    p.fill(GREY_U, (lower & tp).astype(np.float32))
    fin_side = fin & (np.abs(n[..., 1]) > 0.6)
    p.seam(line_mask(z, 0.45, 0.004) * fin_side * (z > F.FIN["z0"] + 0.3))
    p.seam(line_mask(y, 0.45, 0.004) * tp)
    p.seam(line_at((s - F.fin_le(z)) / np.maximum(F.fin_te(z) - F.fin_le(z), 0.1), [0.25, 0.55], 0.0015) * fin_side)
    p.rivets(line_mask(z, 0.18, 0.010) * fin_side * (s > F.FIN["hinge"] + 0.02) * (z > F.FIN["rudder_z0"]), 0.0010)
    p.rivets(line_mask(y, 0.18, 0.010) * tp * (s > F.TAILPLANE["hinge"] + 0.02) *
             (np.abs(y) < F.TAILPLANE["elev_y"]), 0.0010)
    wear = np.clip((p.n2 - 0.72) / 0.05, 0, 1) * p.weather * (
        (fin & (s < F.fin_le(z) + 0.02)) | (tp & (s < F.TAILPLANE["s_le"] + 0.02)))
    p.base = mix(p.base, ALU, wear * 0.5)


# ---------------------------------------------------------------------------
# nacelles and the rest
# ---------------------------------------------------------------------------

def paint_misc(p, oid, names):
    import turboprop as TP
    s, y, z, n = p.s, p.y, p.z, p.nrm

    def sel(*prefixes):
        return np.isin(oid, [i for i, nm in enumerate(names) if nm.startswith(prefixes)])
    # spray lips: upper surface in the side colour, the underside (wetted,
    # like the hull bottom) light grey
    lip = sel("P_SprayLip")
    p.fill(GREY_B, lip & (n[..., 2] < -0.25))
    nac = sel("Nacelle_")
    for e in F.ENGINES:
        st = TP.stations(e)
        for sign in (+1, -1):
            near = nac & (np.abs(y - TP.ypos(e, sign)) < 1.0)
            if not near.any():
                continue
            lip = st["lip"]
            # intake lip ring, cowl joint, panel rings along the barrel and tub
            for x in (0.06, F.COWL_LEN, F.COWL_LEN + 0.9):
                p.seam(np.exp(-((s - lip - x) / 0.004) ** 2) * near)
            p.seam(line_mask(s - lip, 0.50, 0.003) * near * (s > lip + F.COWL_LEN + 1.2))
            # longitudinal joint on each side at the thrust line
            p.seam(np.exp(-((z - e["z"]) / 0.004) ** 2) * near * (s > lip + 0.06) * (s < st["le"]))
            p.rivets(dots(s - lip, z, 0.25, 0.06, 0.004, off_a=0.02) * near * (s > lip + F.COWL_LEN))
            # polished intake lip
            lipm = near * (s < lip + 0.05)
            p.base = mix(p.base, ALU, 0.65 * lipm)
            p.metal = np.where(lipm, 0.8, p.metal)
            p.rough = np.where(lipm, 0.32, p.rough)
            # soot round the jet pipe and along the tub bottom
            soot = near * np.clip((s - (st["end"] - 1.6)) / 1.4, 0, 1) * np.clip(-n[..., 2] + 0.2, 0, 1)
            p.base = mix(p.base, SOOT, 0.6 * p.weather * soot * (0.5 + 0.5 * p.n2))


# ---------------------------------------------------------------------------

def paint(groups, texdir, weather=0.6, only=None, log=print):
    for atlas, objs in groups.items():
        if only and atlas not in only:
            continue
        W, H = ATLASES[atlas]
        t = time.time()
        pos, nrm, mask, oid = T.rasterize(objs, W, H)
        log(f"  {atlas}: rasterised {len(objs)} objects in {time.time() - t:.1f}s, coverage {mask.mean():.2f}")
        T.dilate([pos, nrm], mask, 6)
        if atlas.startswith("hull_") or atlas == "cockpit":
            sign = -1 if atlas == "hull_s" else 1
            pos[..., 1] -= sign * F.HULL_Y        # hull-local coordinates
        p = T.Painter(pos, nrm, mask, seed=sum(map(ord, atlas)) % 1000, weather=weather)
        names = [o.name for o in objs]
        if atlas.startswith("hull_"):
            paint_hull(p, sign)
        elif atlas == "wing":
            paint_wing(p)
        elif atlas == "tail":
            paint_tail(p, oid, names)
        elif atlas == "cockpit":
            paint_cockpit(p)
        else:
            paint_misc(p, oid, names)
        p.finish()
        if getattr(p, "glare", None) is not None:
            # the chalky sun fade of finish() would turn the black panel grey
            p.base[p.glare] *= 0.4
        normal = T.height_to_normal(p.h, pos, mask, 1.0)
        T.dilate([p.base, p.rough, p.metal, p.ao, normal], mask, 10)
        T.save_set(atlas, texdir, p.base, p.rough, p.metal, p.ao, normal)
        log(f"  {atlas}: painted in {time.time() - t:.1f}s")
        del pos, nrm, p


def apply_materials(groups, texdir):
    for atlas, objs in groups.items():
        m = FN.pbr_material("Fuji_" + "".join(w.capitalize() for w in atlas.split("_")) + "_PBR", texdir, atlas)
        for o in objs:
            mats = o.data.materials
            if len(mats) == 0:
                mats.append(m)
            for i, mm in enumerate(mats):
                if mm is None or mm.name.split(".")[0] in SKIN_MATS:
                    mats[i] = m


def rename_materials():
    for m in bpy.data.materials:
        if m.name.startswith("H8K_"):
            m.name = "Fuji_" + m.name[4:]
