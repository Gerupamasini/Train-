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
LENGTH = S.TAIL_TURRET["s1"] - S.BOW_TURRET["s_front"]   # 28.13 m (H8K2 hull)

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
FIN = dict(z0=4.55, z_top=8.95,
           le_root=22.55, le_sweep=0.70,      # ds/dz of the leading edge
           te_root=27.55, te_sweep=-0.04,
           corner=0.30,                       # radius of the rounded tip corners
           tc_root=0.11, tc_top=0.085,
           hinge=26.32, rudder_z0=5.30)       # vertical rudder hinge


def fin_le(z):
    return FIN["le_root"] + FIN["le_sweep"] * (z - FIN["z0"])


def fin_te(z):
    return FIN["te_root"] + FIN["te_sweep"] * (z - FIN["z0"])


TAILPLANE = dict(z=4.84, s_le=24.45, s_te=27.35, hinge=26.38, tc=0.10,
                 elev_y=HULL_Y - 0.62)        # elevator between the fin-root fairings

# aerial from the aft dorsal mast to the fin leading edge (see airframe.masts)
AERIAL_FIN_Z = 8.20

# ---------------------------------------------------------------------------
# nose: the H8K2 bow cap skinned over (opaque), with a small glazed gun
# position at the front (cover: a ring with a barrel at the tip of each nose)
# ---------------------------------------------------------------------------
# framed glazed ball (bunko cover: ~1.1 m across with its rim), set back from
# the cap front; frames: upright great circles at +-meridians deg either side
# of the barrel and a ring at lat deg (below the centre)
NOSE_GUN = dict(r=0.48, ds=0.16, meridians=(-24.0, 24.0), lat=-38.0)
# rounder than the H8K2 glazed cap (plan_n 3.0, prof_n 1.6): elliptic plan
# sections and a fuller side profile, for the cap and the chin shelf under it
NOSE_CAP = dict(plan_n=2.0, prof_n=2.4)

# ---------------------------------------------------------------------------
# cockpit (cockpit.py): no H8K2 canopy on a flight deck; the nose top runs in
# one smooth line from the bow cap to the cabin roof and the windscreen is a
# band of flush panes wrapped round it (bunko vol. 3 cover: six panes, centre
# post, angled outer panes, thin roof band above, dark anti-glare panel
# narrowing forward below, astrodome with an upward gun behind).
# ---------------------------------------------------------------------------
COCKPIT = dict(
    # nose top line: (s, z, dz/ds) knots of a cubic Hermite: level off the
    # bow cap ring (the cap's top ends level there: no crease round it), a
    # low anti-glare deck, a concave turn into the straight windscreen
    # (~27 deg, 1 m long), a rounded brow into the roof; it joins the H8K2
    # top line at the last knot
    top=((0.58, 3.88, 0.0), (2.60, 4.122, 0.18), (3.30, 4.332, 0.50), (4.15, 4.757, 0.50),
         (4.90, 4.977, 0.12), (7.40, None, None)),
    # windscreen band on the roof, in (s, t): t = arc length over the roof from
    # the top centre line.  sill / head on the centre line, swept back at the
    # sides by sweep * t^2
    sill=(3.34, 0.45), head=(4.22, 0.50),
    # pane divisions (t of the frame centre lines, port half; mirrored), the
    # last one is the end of the band; frame widths; pillar lean (dt/ds)
    posts=(0.0, 0.62, 1.12, 1.56), post_w=(0.075, 0.06, 0.06, 0.0), lean=(0.0, -0.16, -0.24, -0.28),
    corner_r=0.035,
    # anti-glare panel (paint): from s0 to the sill, half-width (t) at s0 and
    # at the sill
    glare=dict(s0=0.95, w0=0.52, w1=1.16),
    # flight deck (game): cavity from s0 to s1 above the floor, skin thickness
    cavity=(2.95, 7.30), floor=3.30, skin=0.035,
    # crew stations (s): pilots' seats, instrument panel, engineer / navigator
    seat=4.78, panel=4.06, engineer=5.95,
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
