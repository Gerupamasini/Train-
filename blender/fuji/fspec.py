"""空中戦艦「富士」（『紺碧の艦隊』小説表紙のカットアウェイ図の版）– layout.

The Fuji of the novels is "two Type 2 flying boats joined together" (原作では
二式大艇 2 機を連結した形状).  This build follows the cutaway drawing on a
cover of the novels (white lines on black): two H8K2 hulls side by side,
joined by a deep centre wing; three turboprops on each outer wing (the cutaway leaves one of the
near-side nacelles off to show the wing tanks); a swept, square-tipped fin on
each hull with one tailplane bridging the two; a rounded nose with a small
gun position instead of the glazed bow cap; no wing-tip floats.

Everything else is the H8K2 of blender/h8k2 (hull lines, cockpit canopy,
windows, turrets, spray strakes, wing sections), imported unchanged.  All
tables are in the aircraft frame of h8k2/geom.py:
  s = station from the nose (m, aft +), y = lateral (m, + port), z = height
  above the forebody keel at the main step (m).
"""
import spec as S              # H8K2 dimensions (blender/h8k2/spec.py)

# ---------------------------------------------------------------------------
# general arrangement.  Two covers are used:
#  - the cutaway drawing (novel cover, white lines on black): a pinhole camera
#    fitted to the two noses, the fin tips and the tail cones (rms 4 px) puts
#    the hull centre lines ~7.9 m apart (its perspective is not consistent
#    across the wings);
#  - the CG painting on the cover of Tokuma Bunko vol. 3 (空中戦艦富士出撃・風雲
#    マダガスカル, three aircraft seen nearly head-on): in units of the hull
#    spacing the propeller hubs sit ~0.4 / 0.9 / 1.4 from the hull centre
#    line and the wing tip ~2.25 (the H8K2 wing half, 19.0 m, gives a spacing
#    of ~8.4 m).  A camera fitted to the near aircraft (nose turrets, fin
#    tips, windscreens, keels; within ~10 px) is the reference for the hull
#    sections below: the rendered outline lies on the painted one.
# ---------------------------------------------------------------------------
HULL_Y = 4.1                                  # hull centre lines at y = +-HULL_Y
HULLS = (("P", +1), ("S", -1))                # port hull (+y), starboard hull (-y)
SPAN = 2 * (HULL_Y + S.WING_TIP_B)            # 46.20 m

# ---------------------------------------------------------------------------
# fat hulls.  The H8K2 hull lines (blender/h8k2/spec.py) widened: the chine
# half-beam (BEAM_*) and the shoulder half-width (SHOULDER_B) are scaled
# (assemble.widen_hull), the keel, chine and top heights are kept.  Bunko
# vol. 3 cover, near aircraft head-on: the body is ~0.53 of the hull spacing
# wide (H8K2 3.05 m -> ~4.3 m) and about as tall as the H8K2.
# ---------------------------------------------------------------------------
HULL_WIDEN = dict(chine=1.40, shoulder=1.62,
                  # blunt bow (the cover's upper and lower aircraft: a broad,
                  # rounded front face almost as wide as the hull).  The chine
                  # factor grows to bow_chine at the bow ring; the shoulder
                  # half-width eases (zero slope at both ends) from ring_b at
                  # the bow ring to the midship value at bow_s, so the round
                  # nose cap meets the hull without a crease
                  bow_chine=2.0, ring_b=1.50, bow_s=4.0,
                  # aft of the rear step the hull tapers back towards H8K2
                  # proportions, to these factors at the tail turret (the
                  # cutaway cover: a slim tail cone under the fins)
                  tail_s0=17.0, tail_chine=1.15, tail_shoulder=1.20)
# head-on the cover hull is egg-shaped: widest low down, just above the spray
# lips, then rounding in all the way to the canopy.  The H8K2 sides stay
# vertical up to a high shoulder under a flat roof; here the shoulder comes
# down by shoulder_drop and the roof is near-elliptic (superellipse roof_n)
HULL_ROUND = dict(shoulder_drop=0.85, roof_n=2.05)
# slim tail boom (assemble.slim_afterbody).  The novel-cover cutaway (camera
# fitted on the noses and fin tips) and the vol. 5 cover painting: a deep
# head, then behind the wing a slim boom ~0.6 of the H8K2 afterbody's depth,
# its top line falling towards the fins (fin root ~0.5 m lower) and its
# bottom sweeping up steeply just behind the rear step.  Offsets on the
# fattened H8K2 lines, (s, value) tables: top and keel/chine heights (m),
# chine and shoulder half-widths (factor); roof_k: aft of the wing the
# shoulder rises to at least top - roof_k * half-width (a round boom, not a
# tall egg).  Windows, hatches, the blister, the hinomaru and the tail turret
# keep their places between keel and top (aft_z).
HULL_AFT = dict(top=((14.5, 0.0), (16.0, -0.10), (18.0, -0.34), (20.5, -0.46), (23.5, -0.48),
                     (25.5, -0.43), (27.63, -0.34), (28.2, -0.34)),
                keel=((11.26, 0.0), (12.3, 0.05), (13.5, 0.17), (14.7, 0.36), (15.9, 0.58),
                      (17.02, 0.72), (18.3, 0.85), (19.6, 0.76), (21.6, 0.55), (23.6, 0.36),
                      (25.6, 0.17), (27.2, 0.03), (27.63, 0.0), (28.2, 0.0)),
                beam=((11.26, 1.031), (12.0, 1.025), (13.0, 0.965), (14.0, 0.875), (15.0, 0.80), (16.0, 0.75), (18.5, 0.76),
                      (21.0, 0.80), (24.0, 0.86), (26.0, 0.92), (27.63, 1.0), (28.2, 1.0)),
                roof_k=1.15, roof_s=(15.5, 19.0))

# spray lip (bunko cover: a down-turned ledge standing out of each side of
# the forebody, like the spray suppressors of a modern flying boat; head-on
# it reaches ~1.23x the body half-width).  Along the side from just behind the forefoot
# to the main step, z = chine + z_off; w = how far it stands out from the
# side (full between s_full), t = thickness at the root, droop = tip below
# the root
SPRAY_LIP = dict(s0=0.95, s_full=(2.6, 6.5), s1=11.0, z_off=0.75, w=0.52, t=0.16, droop=0.25)

# centre wing: the H8K2 root section (b = 0, 21 % thick) carried straight
# across between the hull centre lines; the outer wings are the H8K2 wing
# halves from each hull's centre line out (b = 0 .. 19 m)
CENTRE_STATIONS = 25
CENTRE_OVERLAP = 0.30        # centre wing runs this far past each hull centre line (inside the hull)

# ---------------------------------------------------------------------------
# turboprops (一石発動機, "turboprop Walter engines" of the novel), three per
# outer wing; b = span station from the hull centre line, outboard
# ---------------------------------------------------------------------------
# Tokuma Bunko vol. 3 cover, head-on (camera fitted to the near aircraft):
# the inner spinner stands ~3.5 m out from the hull centre line, just clear
# of the fat, round-shouldered hull (0.3 m prop tip clearance); the other two
# follow at ~4 m spacing
ENGINE_B = (("Inner", 3.55), ("Middle", 7.65), ("Outer", 11.60))
NACELLE_R = 0.60            # nacelle radius
LIP_R = 0.50                # outer radius at the intake lip
INTAKE_R = 0.44             # annular intake round the spinner
SPINNER_L = 1.00            # pointed spinner, tip to base
SPINNER_R = 0.40
PROP_D = 3.60               # four-blade propeller
PROP_X = 0.68               # blade axis behind the spinner tip
NOSE_AHEAD = 3.10           # spinner tip this far ahead of the wing leading edge
COWL_LEN = 1.80             # lip to the first panel joint (intake cowl)
TUB_END = 0.70              # lower nacelle ends at this chord fraction (ahead of the flaps)
TOP_FAIR = 3.00             # upper nacelle fairs into the wing top over this length
NOZZLE_R = 0.21             # jet pipe at the rear of the nacelle


def engines():
    out = []
    for name, b in ENGINE_B:
        z = S.wing_chord_plane(b) + 0.10
        le = S.WING_LE(b)
        out.append(dict(name=name, b=b, z=z, le=le, te=S.WING_TE(b),
                        s_tip=le - NOSE_AHEAD))
    return out


ENGINES = engines()

# ---------------------------------------------------------------------------
# tail: a fin on each hull (straight swept leading edge, near-vertical
# trailing edge, square tip with rounded corners), one tailplane between them
# ---------------------------------------------------------------------------
# (root at z0 inside the lowered boom top, HULL_AFT; the fin above it as
#  fitted on the cutaway: le 22.55 / te 27.55 at z 4.55)
FIN = dict(z0=4.10, z_top=8.95,
           le_root=22.235, le_sweep=0.70,     # ds/dz of the leading edge
           te_root=27.568, te_sweep=-0.04,
           corner=0.30,                       # radius of the rounded tip corners
           tc_root=0.11, tc_top=0.085,
           hinge=26.32, rudder_z0=5.30)       # vertical rudder hinge


def fin_le(z):
    return FIN["le_root"] + FIN["le_sweep"] * (z - FIN["z0"])


def fin_te(z):
    return FIN["te_root"] + FIN["te_sweep"] * (z - FIN["z0"])


TAILPLANE = dict(z=4.45, s_le=24.45, s_te=27.35, hinge=26.38, tc=0.10,
                 elev_y=HULL_Y - 0.62)        # elevator between the fin-root fairings

# aerial from the aft dorsal mast to the fin leading edge (see airframe.masts);
# the main mast stands on the cockpit house roof (shorter than the H8K2's)
MAST_MAIN_H = 0.90
AERIAL_FIN_Z = 8.20

# ---------------------------------------------------------------------------
# bow (bow.py): Hughes H-4 Hercules motif instead of the H8K2's chin and
# glazed bow cap.  The H-4 (Evergreen museum photos, 1947 photos on the
# water): a blunt, round bullet nose with its tip about half way up the hull;
# a long dome over the top, a little fuller than an ellipse towards the tip
# (side view: 41 / 63 / 77 % of the rise at 20 / 37 / 53 % of its length),
# reaching the deck height ~1.7 times its rise behind the tip; a round spoon
# underneath, the planing bottom sweeping up to the tip; the chine (a crisp
# knuckle on the H-4) rising from the step all the way to the tip; round in
# plan, the full beam ~1.4 beams behind the tip.
# The lines run from a small front face at the tip (tip: s, z; the face is
# the size of the gun ball set into it, so each line starts at the tip
# height / zero width plus its own 'at_tip' offset) as sheared superellipse
# quadrants of exponent m (2 = ellipse; vertical tangent at the face) and
# join at s1: the widened H8K2 line, with its value and slope, or the design
# value / slope (x1, d1) and from there a Hermite on to the H8K2 line at s2.
# The bow bottom is a convex spoon V (bottom exponent p_tip at the face,
# easing into the H8K2 hollow V by p_s1).
# ---------------------------------------------------------------------------
BOW = dict(
    tip=(0.0, 2.78),
    top=dict(at_tip=0.40, s1=4.2, x1=4.88, d1=0.05, s2=7.4, m=2.0),
    keel_fwd=dict(at_tip=-0.40, s1=2.6, m=2.0),
    chine_fwd=dict(at_tip=-0.10, s1=3.4, m=2.0),
    shoulder_z=dict(at_tip=0.05, s1=3.0, m=2.0),
    beam_fwd=dict(at_tip=0.40, s1=2.8, x1=1.78, d1=0.03, s2=3.6, m=2.0),     # chine half-beam
    shoulder_b=dict(at_tip=0.42, s1=2.4, x1=1.82, d1=0.04, s2=4.0, m=2.0),   # widest (plan outline)
    p_tip=1.5, p_s1=3.0,
    # topsides flaring over the chine ahead of flare[0], capped smoothly at
    # the chine beam behind flare[1]; bow sections up to s_end
    flare=(1.8, 2.6), s_end=4.2,
    n_tip=26, dense_to=1.4,                 # loft stations clustered at the tip
)
# framed glazed ball (bunko cover: ~1.1 m across with its rim) set into the
# face at the nose tip, its centre ds behind the face; frames: upright great
# circles at +-meridians deg either side of the barrel and a ring at lat deg
# (below the centre)
NOSE_GUN = dict(r=0.48, ds=0.10, meridians=(-24.0, 24.0), lat=-38.0)

# ---------------------------------------------------------------------------
# cockpit (cockpit.py): the flight-deck house of the H-4 as a separate part on
# the hull top.  H-4 (Evergreen museum photos): a long, low house, its flat
# sides set in from the hull sides (about 0.4 of the hull beam), the roof
# flat across and rounded at the edges, parallel to the hull top line and
# about an eighth of the hull depth above it, running back to the wing; at
# its front a cab with a raked windscreen, V-shaped in plan (centre post, a
# front and a corner pane each side, the corner panes swept back to the
# walls), a short cowl below sloping down into the bow dome, a side pane on
# each wall behind; groups of windows along the house sides wrapping over
# the roof edge; a loop-aerial plate on the cab roof.
#   w, y1        half-width of the house, of the front panes (corner panes
#                from y1 to w)
#   sweep        aft offset of the cab front per unit half-width, front /
#                corner panes (V plan)
#   knuckle      (s, z) of the windscreen base on the centre line; cowl and
#                windscreen angles (deg from horizontal)
#   roof         roof height above the hull top line; edge: height of the
#                rounded roof edge; pq: superellipse exponents of the roof
#                section (flat across, rounding into the wall)
#   rear         rear fairing (s0, s1): the roof sinks to `sink` below the
#                hull top line and the house narrows by rear_w before the
#                wing leading edge
#   depth        house box bottom below the hull top line (inside the hull)
# ---------------------------------------------------------------------------
COCKPIT = dict(
    w=0.92, y1=0.42, sweep=(0.34, 1.25),
    knuckle=(3.02, 4.84), cowl_angle=32.0, ws_angle=40.0,
    roof=0.50, edge=0.20, pq=(4.0, 2.0),
    rear=(7.95, 9.00), sink=0.12, rear_w=0.30, depth=0.70,
    # windscreen frames: posts (centre, corner, wall end), sill, head; the
    # corner panes split by a post in the middle
    ws_frames=((0.06, 0.04, 0.05), 0.04, 0.04), corner_split=True, corner_r=0.035,
    # cab side panes on the walls (two, behind the corner panes)
    side_pane=dict(below_edge=0.015, frame=0.06, length=0.62, gap=0.07, length2=0.40),
    # house windows in (s, t): t relative to the top of the wall (- over the
    # roof edge, + down the wall); groups (s0, s1, panes); eyebrow windows on
    # the roof edge over the cab side panes
    windows=dict(t=(-0.13, 0.19), r=0.035, frame=0.065,
                 groups=((5.22, 5.80, 2), (6.05, 7.00, 3), (7.22, 7.78, 2)),
                 eyebrow=((4.36, 4.62), (4.70, 4.98)), eyebrow_t=(-0.31, -0.21)),
    loop=dict(behind=0.40, length=0.45, height=0.16, lean=12.0),
    # anti-glare panel (paint): over the bow dome from s0 and the cowl up to
    # the windscreen, half-width w0 at s0, w1 at the knuckle
    glare=dict(s0=1.15, w0=0.26, w1=0.80),
    # flight deck (game): cavity from s0 to s1 above the floor, skin thickness
    cavity=(2.80, 7.80), floor=3.90, skin=0.035,
    # crew stations (s): pilots' seats, instrument panel (its centre panel_z
    # above the floor), engineer / navigator, radio
    seat=4.30, panel=3.70, panel_z=0.88, engineer=5.55, radio=6.75,
    # astrodome gun (cover: a barrel standing straight up out of the dome)
    dome_gun=dict(length=0.78, base=-0.06),
)

# ---------------------------------------------------------------------------
# markings: same colours as the H8K2 (濃緑色 / 明灰白色).  Hinomaru on the
# outboard side of each hull and near the wing tips (cover: discs near both
# tips); yellow IFF strip on the inner leading edge of the outer wings.
# ---------------------------------------------------------------------------
HINOMARU_HULL = S.HINOMARU_HULL
HINOMARU_WING = dict(b=15.4, chord_frac=0.45, r=1.0)
IFF_SPAN = (1.45, 9.4)
