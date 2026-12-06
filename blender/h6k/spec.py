"""Kawanishi H6K5 Type 97 Flying Boat Model 23 (九七式飛行艇二三型) – dimensions.

All tables are in the aircraft frame of geom.py:
  s = station from the bow (m, aft +), y = lateral (m, + port), z = height
  above the forebody keel at the main step (m).

Sources (see models/h6k/REFERENCES.md):
  * spec values: span 40.00 m, length 25.63 m, height 6.27 m (on the beaching
    gear), wing area 170 m²
  * hull lines, wing, tail, floats and struts: the three-view supplied with
    the request (side, top, bottom and front views, 13.45 px/m) – measured on
    a 13x pixel grid; checked against the Wikimedia Commons "Kawanishi H6K
    3-view line drawing" (31.6 px/m) and wartime photographs (in-flight
    starboard profile, port bow on the water, Surabaya hangar, overhead views)
"""
from geom import table

SPAN = 40.00
LENGTH = 25.63
HEIGHT = 6.27
WING_AREA = 170.0

# ---------------------------------------------------------------------------
# hull
# ---------------------------------------------------------------------------
S_NOSE = 0.0
S_STEP1 = 10.45          # main step (forebody keel ends)
S_STEP2 = 15.30          # rear step
S_HULL_END = 24.60       # front frame of the glazed tail turret
S_TAIL_TIP = 25.63

# keel (bottom centre line).  The blunt "spoon" bow: the stem curves from the
# bow tip (z 2.62) down to a fine entry, then the planing bottom is nearly flat
# for the last 4 m before the step.
KEEL_FWD = table([
    (0.00, 2.62), (0.04, 2.50), (0.10, 2.36), (0.20, 2.20), (0.33, 2.00), (0.48, 1.80),
    (0.66, 1.60), (1.00, 1.33), (1.38, 1.14), (2.12, 0.86), (2.86, 0.64), (3.61, 0.48),
    (4.35, 0.34), (5.09, 0.22), (5.84, 0.12), (6.58, 0.055), (7.50, 0.022), (9.00, 0.006),
    (10.45, 0.0)])
KEEL_AFT = table([(10.45, 0.13), (12.0, 0.16), (13.5, 0.20), (15.30, 0.25)])
KEEL_TAIL = table([(15.30, 0.45), (17.0, 0.62), (19.2, 0.88), (22.2, 1.31), (24.60, 1.78)])

# chine (outer bottom edge) height
CHINE_FWD = table([
    (0.00, 2.62), (0.04, 2.56), (0.10, 2.46), (0.20, 2.33), (0.33, 2.17), (0.48, 2.06),
    (0.66, 1.99), (1.00, 1.90), (1.38, 1.81), (2.12, 1.62), (2.86, 1.44), (3.61, 1.28),
    (4.35, 1.13), (5.09, 0.98), (5.84, 0.85), (6.58, 0.77), (8.07, 0.67), (10.45, 0.60)])
CHINE_AFT = table([(10.45, 0.62), (12.5, 0.63), (15.30, 0.66)])
CHINE_TAIL = table([(15.30, 0.70), (17.0, 0.86), (19.2, 1.10), (22.2, 1.48), (24.60, 1.90)])

# chine half-beam (plan view: bottom view of the three-view)
BEAM_FWD = table([
    (0.00, 0.02), (0.04, 0.15), (0.10, 0.23), (0.20, 0.32), (0.46, 0.50), (0.89, 0.70),
    (1.30, 0.86), (1.64, 0.98), (2.37, 1.17), (2.96, 1.30), (3.55, 1.41), (4.44, 1.50),
    (5.33, 1.55), (6.50, 1.575), (8.30, 1.565), (9.50, 1.53), (10.45, 1.46)])
BEAM_AFT = table([(10.45, 1.41), (10.95, 1.37), (11.55, 1.32), (12.43, 1.23), (13.32, 1.15),
                  (14.21, 1.07), (15.30, 0.99)])
BEAM_TAIL = table([(15.30, 0.96), (16.5, 0.87), (17.76, 0.79), (19.84, 0.68), (21.5, 0.60),
                   (22.2, 0.57), (23.7, 0.50), (24.60, 0.46)])

# top centre line (deck).  The cockpit canopy (canopy.py) is a separate part
# standing on the deck between s 3.27 and 6.28.
TOP = table([
    (0.00, 2.62), (0.04, 2.70), (0.10, 2.76), (0.25, 2.81), (0.60, 2.835), (2.0, 2.84),
    (3.3, 2.845), (4.5, 2.85), (6.3, 2.87), (8.0, 2.88), (10.0, 2.86), (11.5, 2.80),
    (12.5, 2.73), (13.5, 2.69), (15.5, 2.67), (17.0, 2.69), (18.5, 2.74), (19.8, 2.81),
    (21.0, 2.93), (22.2, 3.12), (23.4, 3.25), (24.60, 3.30)])

# side "shoulder": height and half-width where the side turns into the deck
SHOULDER_Z = table([
    (0.00, 2.60), (0.10, 2.52), (0.30, 2.47), (1.0, 2.46), (3.2, 2.50), (4.0, 2.55), (6.2, 2.55),
    (8.0, 2.52), (10.0, 2.46), (13.0, 2.32), (15.5, 2.27), (18.5, 2.32), (21.0, 2.48), (22.2, 2.63),
    (24.60, 2.82)])
# shoulder half-width: the front view shows the sides converging from the
# chine to ~1.1 m at the shoulder (tumblehome)
SHOULDER_B = table([
    (0.00, 0.02), (0.04, 0.13), (0.10, 0.21), (0.20, 0.29), (0.46, 0.45), (0.89, 0.62),
    (1.64, 0.84), (2.37, 0.97), (3.20, 1.06), (3.60, 1.09), (4.0, 1.10), (6.2, 1.11),
    (7.2, 1.15), (8.0, 1.17), (9.5, 1.17), (10.45, 1.14), (12.43, 1.03), (14.21, 0.94),
    (15.30, 0.90), (17.76, 0.76), (19.84, 0.65), (22.2, 0.55), (24.60, 0.45)])
# roundness of the deck (superellipse exponent), hollow of the bottom (1 =
# straight V), concave flare of the side above the chine
ROOF_N = table([(0.0, 2.0), (1.0, 2.3), (4.0, 2.5), (12.0, 2.4), (24.6, 2.2)])
BOTTOM_P = table([(0.0, 1.0), (0.5, 1.3), (2.0, 1.45), (7.0, 1.30), (10.45, 1.22),
                  (15.3, 1.15), (24.6, 1.05)])
SIDE_Q = table([(0.0, 1.1), (0.5, 1.3), (2.0, 1.4), (6.0, 1.3), (10.45, 1.2),
                (15.3, 1.1), (24.6, 1.0)])

# the knuckle of the chine flare (spray strip) on the forebody side, drawn as
# a horizontal line in the side view; used for the paint demarcation
KNUCKLE_Z = 1.14
SIDE_SEAMS_Z = [1.14, 1.62, 2.10]
FRAME_PITCH = 0.62

# ---------------------------------------------------------------------------
# wing: parasol on a cabane and two pairs of struts a side.
# Constant-chord centre section (|b| <= 10.0) carrying the four engines,
# tapered outer panels with rounded tips (three-view top view).
# ---------------------------------------------------------------------------
WING_CS_B = 10.0          # centre section / outer panel joint
WING_LE_C = 7.70          # centre-section leading edge
WING_TE_C = 12.46         # centre-section trailing edge (flap trailing edge)
WING_TIP_B = 20.0
WING_TIP_ROUND = 1.60


def WING_LE(b):
    b = abs(b)
    return WING_LE_C if b <= WING_CS_B else WING_LE_C + 0.081 * (b - WING_CS_B)


def WING_TE(b):
    b = abs(b)
    return WING_TE_C if b <= WING_CS_B else WING_TE_C - 0.123 * (b - WING_CS_B)


def wing_chord_plane(b):
    """Height of the mid-thickness line in the front view (continuous dihedral,
    a little more on the outer panels)."""
    b = abs(b)
    if b <= WING_CS_B:
        return 4.43 + 0.042 * b
    return 4.85 + 0.058 * (b - WING_CS_B)


def wing_thickness(b):
    b = abs(b)
    if b <= WING_CS_B:
        return 0.98 - 0.023 * b
    return 0.75 - 0.046 * (min(b, 18.4) - WING_CS_B)


def wing_tc(b):
    return wing_thickness(b) / (WING_TE(b) - WING_LE(b))


AILERON = dict(b0=10.35, b1=18.30, chord=0.21)
FLAP = dict(b0=1.55, b1=9.85, chord=0.225)
FLAP_BRACKETS_B = (2.6, 4.25, 5.6, 7.0, 8.6)
AILERON_BRACKETS_B = (11.0, 12.6, 14.3, 15.9, 17.4)

# ---------------------------------------------------------------------------
# engines – Mitsubishi Kinsei 51/53, 14-cylinder two-row radials in NACA
# cowlings at the leading edge; the nacelles sit high and run back over the
# wing upper surface (in-flight profile photos, three-view top view).
# ---------------------------------------------------------------------------
ENGINES = [  # b: span station, z: thrust line
    dict(name="Inner", b=2.25, z=4.68),
    dict(name="Outer", b=6.30, z=4.86),
]
S_SPINNER = 5.86         # tip of the propeller hub cap
S_PROP = 6.14            # propeller plane
S_LIP = 6.40             # front of the cowling
COWL_D = 1.40
COWL_LEN = 0.98
COWL_FLAP_LEN = 0.24
COWL_OPEN_D = 1.08
ENGINE_D = 1.218         # Kinsei overall diameter
PROP_D = 3.40            # three-blade constant-speed propeller
PROP_BLADES = 3
SPINNER_D = 0.50
NACELLE_END = 9.80       # rounded end of the nacelle fairing on the upper wing

# ---------------------------------------------------------------------------
# tail: tailplane on top of the rear hull, twin fins inset at |b| = 2.70
# ---------------------------------------------------------------------------
TAILPLANE = dict(z=3.20, s_le_root=22.25, s_te_root=24.75, half_span=4.48,
                 s_le_tip=22.40, s_te_tip=24.62, tip_round=0.62, hinge=23.86, t=0.11)
FIN_B = 2.70
# fin outline (s, z) on the side view: straight raked leading edge, flat top,
# rounded rear corner, near-vertical trailing edge; rudder hinge at s 23.68
FIN_OUTLINE = [(22.23, 3.22), (23.20, 5.24), (23.40, 5.50), (23.62, 5.61), (24.40, 5.61),
               (24.72, 5.52), (24.96, 5.32), (25.06, 5.05), (25.06, 3.80), (24.98, 3.52),
               (24.75, 3.30)]
FIN = dict(s_hinge=23.72, tc_root=0.12, tc_top=0.09, z_root=3.22,
           tabs=[(4.38, 4.98), (3.70, 4.28)], tab_s=24.72)

# ---------------------------------------------------------------------------
# wing-tip floats on N struts (two upright struts with inboard and outboard
# diagonals) under the centre-section / outer-panel joint
# ---------------------------------------------------------------------------
FLOAT = dict(b=10.50, s_nose=7.55, length=4.40, beam=1.30, depth=0.91, z_bottom=1.40,
             step_frac=0.62)
FLOAT_STRUT_S = (8.40, 10.20)
FLOAT_DIAG_B = (8.30, 13.10)       # wing ends of the inboard / outboard diagonals

# ---------------------------------------------------------------------------
# wing bracing: main struts from the hull side (at the knuckle) to the wing,
# jury struts, and the central cabane (front and rear inverted V)
# ---------------------------------------------------------------------------
MAIN_STRUTS = [  # (hull station, wing station), front and rear spar
    (8.20, 8.50), (9.90, 10.54)]
MAIN_STRUT_FOOT_Z = 1.05
MAIN_STRUT_TOP_B = 8.30
JURY = dict(b_strut=4.84, b_wing=4.16)
CABANE = dict(s=(8.40, 10.30), foot_b=1.05, top_b=0.16)

# ---------------------------------------------------------------------------
# gun positions of the H6K5 (Model 23): the bow gun of the H6K4 moved to a
# small enclosed turret just behind the flight deck; open dorsal position
# aft; staggered teardrop beam blisters; 20 mm Type 99 cannon in the tail
# ---------------------------------------------------------------------------
BOW_HATCH = dict(s0=1.50, s1=2.20, half=0.38)          # mooring / former gun hatch on the bow deck
BOW_LIGHT = dict(s=0.05, z=2.62, r=0.07)               # small lens at the stem
FWD_TURRET = dict(s=7.30, r=0.42, h=0.40)              # top view: semicircle s 7.0-7.7 ahead of the wing
DORSAL = dict(s=15.90, r=0.43)                         # open dorsal position: round hatch (top view)
BLISTERS = [  # beam blisters: port in the side view, starboard staggered forward (top view)
    dict(side=+1, s0=13.68, s1=15.39, z0=1.83, z1=2.56),
    dict(side=-1, s0=12.95, s1=14.66, z0=1.83, z1=2.56),
]
TAIL_TURRET = dict(s0=24.60, s1=25.63, glass_s0=24.98, z_top=3.16, z_bottom=1.95)

# cockpit canopy (separate part, canopy.py): a flat-paned greenhouse whose
# side walls rise from the hull shoulder.  Side view: windscreen foot on the
# deck centre line at s 3.27, roof front 3.60, flat roof (z 3.05) to 5.65,
# sloping rear fairing down to the deck at 6.10; side panes z 2.60-2.90:
# quarter light on the swept windscreen facet, a long pane (pilots), two
# smaller panes.  Top view: windscreen V, corner posts at s 3.94, |y| 1.0.
CANOPY = dict(
    s_foot=3.27, z_foot=2.845,
    s_roof=3.60, z_roof=3.05,
    s_roof_end=5.65, s_rear=6.10, z_rear=2.86,
    # section (port half): bottom (inside the hull), sill band flush with the
    # hull side at the shoulder, leaning upper wall with the panes, chamfer, roof
    section=[(1.095, 2.25), (1.112, 2.58), (1.035, 2.95), (0.860, 3.04), (0.0, 3.05)],
    mid=(3.82, 0.50),               # windscreen mid post at the roof (s, |y|)
    corner=(4.08,),                 # corner post at the wall top (raked like the others)
    panes=[(4.06, 4.76), (4.84, 5.26), (5.32, 5.72)],
    pane_z=(2.62, 2.90),
    roof_glass=(3.78, 4.74),        # glazed front part of the roof
    hatches=[(4.86, 5.52, 0.18, 0.72)],   # roof escape hatches (s0, s1, y0, y1)
    bar=0.04,
)

# ---------------------------------------------------------------------------
# windows on the hull sides
#   side: 'P' port, 'S' starboard, 'B' both; shape rect / rrect / circle / oval
#   kind: window (glass), slot (vent recess), door (outline + window)
# ---------------------------------------------------------------------------
WINDOWS = [
    # bow compartment: two windows high on each side behind the stem
    dict(side="B", s0=0.55, s1=0.88, z0=2.54, z1=2.74, shape="rrect", r=0.04, kind="window"),
    dict(side="B", s0=1.14, s1=1.48, z0=2.52, z1=2.75, shape="rrect", r=0.04, kind="window"),
    # small window ahead of the cockpit (navigator / bomb aimer)
    dict(side="B", s0=2.83, s1=3.12, z0=2.33, z1=2.48, shape="rrect", r=0.03, kind="window"),
    # porthole under the wing leading edge, behind the flight deck
    dict(side="B", s=7.00, z=2.40, r=0.10, shape="circle", kind="window"),
    # small porthole behind the blister
    dict(side="B", s=15.70, z=2.06, r=0.085, shape="circle", kind="window"),
    # rear entry door (port) with its small window, matching window starboard
    dict(side="P", s0=18.50, s1=19.30, z0=1.25, z1=2.66, shape="oval", kind="door",
         port=dict(s0=18.96, s1=19.18, z0=2.40, z1=2.55)),
    dict(side="S", s0=18.96, s1=19.18, z0=2.40, z1=2.55, shape="rrect", r=0.025, kind="window"),
    # tail gunner's side window
    dict(side="B", s0=23.05, s1=23.57, z0=2.38, z1=2.56, shape="rrect", r=0.03, kind="window"),
    # vents
    dict(side="B", s0=11.10, s1=11.45, z0=2.05, z1=2.12, shape="rect", kind="slot"),
    dict(side="B", s0=20.6, s1=20.95, z0=2.30, z1=2.36, shape="rect", kind="slot"),
]

# ---------------------------------------------------------------------------
# paint (late-war scheme of the H6K5)
# ---------------------------------------------------------------------------
PAINT = dict(
    green=(0x2a, 0x37, 0x2c),        # 濃緑色 (D1)
    grey_under=(0xb8, 0xb6, 0xa6),   # 明灰白色 (J3) under surfaces
    grey_bottom=(0xa9, 0xa8, 0x9a),  # hull bottom, a little dirtier
    yellow=(0xe4, 0xa0, 0x22),       # IFF leading-edge stripe
    red=(0xc0, 0x1d, 0x22),          # hinomaru
    white=(0xec, 0xea, 0xe2),
    prop=(0x5e, 0x3b, 0x2a),
    metal=(0x9a, 0x9b, 0x98),
    black=(0x1b, 0x1c, 0x1c),
    interior=(0x5c, 0x63, 0x44),     # 青竹色 / 機内色 (green-grey)
)

HINOMARU_HULL = dict(s=16.55, z=1.58, r_red=0.60, r_white=0.66)   # fits between chine and shoulder
HINOMARU_WING = dict(b=17.4, chord_frac=0.45, r=1.25, r_white=1.33)  # ~2.7 m incl. thin white ring, ~2 m in from the tip
IFF_SPAN = (1.10, 10.2)          # yellow-orange leading edges, hull to about the float position
TAIL_CODE = dict(text="Y-41", s=24.02, z=4.72, height=0.60)   # Yokohama Ku, Solomons 1942 photo (last digit unsure)
ANTIGLARE = dict(s0=2.30, s1=3.32)  # black anti-glare panel on the deck ahead of the windscreen
WALKWAY = dict(b0=0.9, b1=7.2, x=(0.20, 0.52), w=0.03)  # yellow walkway lines, upper centre section

# radio: aerial mast on the wing centre, wires to both fin tops; direction
# finder loop on the canopy roof; mast on the bow deck (H6K5 photos)
AERIAL_MAST = dict(s=8.40, h=0.42)
DF_LOOP = dict(s=5.43, r=0.22, h=0.19)
BOW_MAST = dict(s=2.95, h=1.05, arm=0.32)
