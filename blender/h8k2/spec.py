"""Kawanishi H8K2 Type 2 Flying Boat Model 12 (二式飛行艇一二型) – dimensions.

All tables are in the aircraft frame of geom.py:
  s = station from the nose (m, aft +), y = lateral (m, + port), z = height
  above the forebody keel at the main step (m).

Sources (see models/h8k2/REFERENCES.md):
  * spec values: span 38.00 m, length 28.13 m, height 9.15 m, wing 160 m²
  * hull lines: Commons "Kawanishi H8K3.svg" side/plan/front views, scaled
    to 49.48 px/m (length) – the H8K3 shares the H8K2 hull; checked against
    the H8K2 Model 12 3-view with scale bar (the-blueprints.com) and photos
    of the surviving airframe No.426 (T-31) at JMSDF Kanoya.
"""
import math

from geom import table

SPAN = 38.00
LENGTH = 28.13
HEIGHT = 9.15
WING_AREA = 160.0

# ---------------------------------------------------------------------------
# hull
# ---------------------------------------------------------------------------
S_NOSE = 0.15            # front of the chin (under the bow glazing)
S_RING = 0.58            # bow bulkhead ring: the glazed bow cap sits in front of it
S_FOREFOOT = 0.76        # forefoot: the chin face ends, the V bottom begins
S_STEP1 = 11.26          # main step (forebody keel ends)
S_STEP2 = 17.02          # rear step
S_HULL_END = 27.63       # front frame of the tail turret
S_TAIL_TIP = 28.09       # rear of the tail turret glazing

# keel (bottom centre line)
# (Kanoya photos: the chin under the bow cap rakes aft at about 53 deg from
#  z 2.97 at s 0.15 down to the forefoot at s ~0.8)
KEEL_FWD = table([
    (0.15, 2.95), (0.25, 2.83), (0.35, 2.69), (0.45, 2.55), (0.58, 2.37), (0.75, 2.14),
    (0.95, 1.90), (1.35, 1.61),
    (1.76, 1.38), (2.16, 1.22), (2.57, 1.09), (2.97, 0.98), (3.38, 0.88), (4.18, 0.71),
    (4.99, 0.57), (5.80, 0.45), (6.61, 0.36), (7.42, 0.28), (8.23, 0.21), (9.03, 0.16),
    (9.84, 0.11), (10.65, 0.055), (11.26, 0.0)])
KEEL_AFT = table([(11.26, 0.13), (12.27, 0.25), (13.48, 0.35), (14.69, 0.42), (15.91, 0.46),
                  (16.71, 0.47), (17.02, 0.475)])
KEEL_TAIL = table([(17.02, 0.665), (19.54, 1.28), (23.59, 2.27), (27.22, 3.16), (27.63, 3.27)])

# chine (outer bottom edge) height.  Ahead of the forefoot (S_FOREFOOT) the
# "bottom" is the raked chin face under the bow cap and the chine is its edge,
# a little above the keel; the V bottom starts at the forefoot, where chine and
# keel meet (head-on and nose close-up photos triangulated: the forefoot
# corners at s 0.76, |y| 0.30, z 2.08)
CHINE_FWD = table([
    (0.15, 2.955), (0.25, 2.85), (0.35, 2.73), (0.45, 2.60), (0.58, 2.41), (0.70, 2.22),
    (0.76, 2.14), (0.85, 2.13), (0.95, 2.10), (1.05, 2.04), (1.25, 1.97), (1.50, 1.90),
    (1.76, 1.83), (2.16, 1.74),
    (2.57, 1.63), (2.97, 1.53), (3.38, 1.42), (4.18, 1.24), (4.99, 1.08), (5.80, 0.95),
    (6.61, 0.84), (7.42, 0.76), (8.23, 0.70), (9.03, 0.64), (9.84, 0.59), (10.65, 0.54),
    (11.26, 0.51)])
CHINE_AFT = table([(11.26, 0.64), (12.27, 0.74), (13.48, 0.84), (14.69, 0.91), (15.91, 0.95),
                   (16.71, 0.96), (17.02, 0.965)])
CHINE_TAIL = table([(17.02, 1.10), (19.54, 1.64), (21.56, 2.07), (23.59, 2.50), (25.61, 2.93),
                    (27.22, 3.27), (27.63, 3.33)])

# chine half-beam (plan view outline).  The bow is a ship's prow, not a box:
# the chin face (bomb-aimer's window) is narrower than the bow cap and
# narrows further to the forefoot, where the bottom starts only ~0.6 m wide;
# the chines then spread aft (draft-mark ends triangulated from the head-on
# and nose close-up photos: |y| 0.30 / 0.67 / 0.88 at s 0.76 / 1.25 / 1.78,
# ~1.05 at s 2.3).  Up to s ~2.1 the hull side flares out above the chine.
BEAM_FWD = table([
    (0.15, 0.40), (0.25, 0.45), (0.45, 0.47), (0.58, 0.47), (0.64, 0.45), (0.70, 0.40),
    (0.76, 0.31), (0.85, 0.38), (0.95, 0.46), (1.05, 0.54), (1.25, 0.675), (1.50, 0.79),
    (1.77, 0.885), (2.00, 0.96), (2.30, 1.06), (2.60, 1.14), (2.77, 1.175), (3.07, 1.22), (3.38, 1.275),
    (3.68, 1.315), (3.98, 1.345), (4.28, 1.38), (4.59, 1.405), (4.89, 1.44), (5.19, 1.465),
    (5.50, 1.485), (6.10, 1.505), (6.71, 1.525), (8.8, 1.525), (10.5, 1.52), (11.26, 1.515)])
BEAM_AFT = table([(11.26, 1.47), (12.3, 1.42), (13.5, 1.34), (14.5, 1.25), (15.5, 1.16),
                  (16.4, 1.125), (17.02, 1.115)])
BEAM_TAIL = table([(17.02, 1.10), (18.33, 1.04), (19.54, 0.965), (20.76, 0.90), (21.97, 0.84),
                   (23.18, 0.795), (24.39, 0.74), (25.2, 0.685), (26.01, 0.61), (26.82, 0.55),
                   (27.63, 0.53)])

# top centre line: nose deck, then the canopy roof and the fuselage behind it
# (the canopy roof follows it from s ~4.4 aft; ahead of that the raked, rounded
#  windscreen of canopy.py meets the deck at s ~4.25).  The deck dips towards
#  the bow ring (3.88 m at s = 0.58): Kanoya01 side view, the nose close-up and
#  the high Kanoya Air Base 01 view all put the cap top ~0.15 m below a level deck.
TOP = table([
    (0.58, 3.88), (0.95, 3.97), (1.35, 4.05), (1.76, 4.11), (2.16, 4.16), (2.57, 4.21),
    (2.97, 4.26), (3.38, 4.31), (3.78, 4.36), (3.97, 4.40),
    (4.40, 4.79), (4.89, 4.85), (5.6, 4.95), (6.47, 5.05), (7.4, 5.09), (9.0, 5.10),
    (12.0, 5.06), (15.5, 4.97), (17.5, 4.89), (19.54, 4.84), (21.56, 4.77), (23.18, 4.72),
    (25.0, 4.69), (26.6, 4.69), (27.63, 4.72)])
# flight deck under the canopy: the nose deck carries on aft at about the
# same height; the canopy stands on it (its side walls meet the deck at the
# sill, z ~4.0) and the fuselage behind the canopy rises to the roof again
DECK_TOP = table([(3.38, 4.31), (3.78, 4.36), (3.97, 4.40), (4.6, 4.42), (5.6, 4.44), (6.7, 4.46),
                  (8.5, 4.48)])

# side "shoulder": height where the near-vertical side turns into the roof
SHOULDER_Z = table([
    (0.58, 3.30), (1.0, 3.36), (2.0, 3.47), (3.0, 3.58), (3.9, 3.72),
    (4.6, 3.75), (5.6, 3.77), (6.7, 3.79), (7.6, 3.87), (8.5, 3.95), (11.0, 3.90),
    (15.5, 3.85), (19.5, 3.80), (23.0, 3.85), (26.0, 3.95), (27.63, 4.05)])
# side half-width at the shoulder
# (fuller upper hull: the sides stay nearly vertical up to a large-radius
#  shoulder, Kanoya nose and front-quarter photos)
SHOULDER_B = table([
    (0.58, 0.595), (0.80, 0.68), (1.0, 0.75), (1.5, 0.88), (2.2, 1.01),
    (3.0, 1.13), (3.9, 1.21), (4.4, 1.235), (5.5, 1.26), (6.7, 1.285), (8.0, 1.31),
    (11.0, 1.33), (12.3, 1.31), (13.5, 1.26), (14.5, 1.19), (15.5, 1.12), (17.02, 1.07),
    (19.54, 0.94), (21.97, 0.82), (24.39, 0.72), (26.01, 0.60), (27.63, 0.52)])
# roundness of the roof (superellipse exponent: 2 = ellipse, larger = boxier)
ROOF_N = table([(0.58, 2.15), (2.0, 2.3), (3.9, 2.5), (6.7, 2.5), (8.5, 2.4),
                (12.0, 2.3), (20.0, 2.2), (27.63, 2.1)])
# bottom section exponent: z = zk + (zc - zk) (y/bc)^p.  1 = straight V,
# < 1 = hollow V (sharp keel ridge, the bottom flattening out towards a
# down-turned chine), > 1 = rounded.  The forebody is a hollow V that eases
# to a straight V at the steps (Kanoya bow photos: crisp keel ridge from the
# forefoot back; H8K front views)
BOTTOM_P = table([(0.15, 1.0), (0.58, 0.95), (1.0, 0.82), (3.0, 0.80), (7.0, 0.85), (11.26, 0.92),
                  (17.02, 1.0), (27.63, 1.0)])
# (side exponent q: at the forefoot the flared side rounds out quickly above
#  the narrow chine, so the bow side does not pinch in where the chin face
#  narrows to the forefoot)
SIDE_Q = table([(0.15, 1.2), (0.58, 2.0), (0.68, 3.4), (0.80, 3.4), (1.0, 2.3), (1.3, 1.9), (2.5, 1.9),
                (5.0, 1.7), (8.0, 1.45), (11.26, 1.35),
                (17.02, 1.2), (27.63, 1.1)])

# spray-suppression strakes (かつおぶし, separate parts, strake.py): spindle
# ridges on the forebody bottom from just behind the forefoot (s0) aft
# (crest at t0..t1 of the chine half-beam); fattest at fat_at of the length
# (Kanoya head-on photo, crest traced onto the bottom: s 1.2 / 2.1 / 3.4 /
# 5.5 at |y| 0.46 / 0.65 / 0.79 / 0.88, nearly parallel to the keel while
# the chines spread)
STRAKE = dict(s0=1.20, s1=7.45, t0=0.70, t1=0.60, width=0.24, height=0.10, fat_at=0.40)

# skeg / heel behind the rear step
SKEG = dict(s0=17.02, s1=18.85, z_bottom=0.54, half_width=0.10)

# horizontal panel laps on the hull side (heights, m) and frame stations
SIDE_SEAMS_Z = [1.55, 2.15, 2.75, 3.32, 3.92]
FRAME_PITCH = 0.98      # skin joints / frames visible as vertical seams

# ---------------------------------------------------------------------------
# wing (straight taper, rounded tips)
# ---------------------------------------------------------------------------
WING_LE = lambda b: 9.054 + 0.0613 * b          # leading edge station at span b
WING_TE = lambda b: 15.43 - 0.1583 * b          # trailing edge station
WING_TIP_B = 19.0
WING_TIP_ROUND = 1.55   # span over which the tip is rounded


def wing_lower(b):
    """z of the lower surface along the 'max thickness' line (front view)."""
    return 4.49 + 0.105 * (b - 5.73)


def wing_upper(b):
    return 5.46 + 0.044 * (b - 5.73)


def wing_chord_plane(b):
    return 0.5 * (wing_lower(b) + wing_upper(b))


def wing_tc(b):
    c = WING_TE(b) - WING_LE(b)
    return (wing_upper(b) - wing_lower(b)) / c


AILERON = dict(b0=10.6, b1=18.0, chord=0.22)
# external aileron hinge brackets (span stations, Kanoya photo)
AILERON_BRACKETS_B = (11.2, 12.0, 13.3, 14.1, 15.6, 16.6, 17.5)
FLAP = dict(b0=1.75, b1=10.45, chord=0.24)

# ---------------------------------------------------------------------------
# engines – Mitsubishi MK4Q Kasei 22, 14-cyl two-row radial
# ---------------------------------------------------------------------------
ENGINES = [  # (b, spinner tip station, thrust-line z)
    dict(name="Inner", b=3.22, s_tip=6.92, z=4.93),
    dict(name="Outer", b=7.27, s_tip=7.11, z=5.24),
]
COWL_D = 1.50            # cowling outer diameter (H8K3 front view 1.49 m)
COWL_LEN = 1.20          # cowling: front lip to the cowl flaps
COWL_FLAP_LEN = 0.25     # closed cowl flaps (flush on the Kanoya airframe)
COWL_OPEN_D = 1.16       # inside of the lip (photos 1.1-1.15 m, drawing 1.14 m engine face)
PROP_D = 3.40            # four-blade constant-speed propeller
SPINNER_DOME = 0.36      # red dome (Kanoya: blunt, ~0.54 m diameter)
SPINNER_LEN = 0.62       # dome + brown propeller hub behind it
SPINNER_D = 0.54
# nacelle afterbody: full diameter back to the wing leading edge, upper part
# faired into the wing top within ~1.5 m, the lower part a shallow tub under
# the wing ending this far behind the leading edge (H8K2 plan view)
NACELLE_TAIL = {"Inner": 2.79, "Outer": 2.22}

# ---------------------------------------------------------------------------
# tail
# ---------------------------------------------------------------------------
# fin outline (s, z) measured on the H8K3 side view: straight leading edge,
# round top, straight trailing edge; rudder hinge vertical at s=26.37 with a
# horn balance at the top.
FIN_OUTLINE = [(23.18, 4.60), (24.76, 8.10), (24.98, 8.52), (25.40, 8.85),
               (25.87, 8.92), (26.30, 8.86), (26.68, 8.71), (26.96, 8.31),
               (27.02, 8.10), (27.57, 4.60)]
FIN = dict(s_hinge=26.37, horn_z0=7.97, horn_s=26.11, horn_z1=8.45, horn_top=(26.46, 8.75),
           tc_root=0.105, tc_top=0.085, tab=(26.92, 27.36, 5.30, 6.40))
TAILPLANE = dict(z=4.84, s_le_root=24.55, s_te_root=27.55, half_span=4.89,
                 s_le_tip=25.30, s_te_tip=26.95, hinge_root=26.25, hinge_tip=26.30, t=0.10)

# ---------------------------------------------------------------------------
# wing-tip floats (fixed)
# ---------------------------------------------------------------------------
FLOAT = dict(b=12.45, s_nose=8.55, length=4.70, beam=0.95, depth=0.86, z_bottom=1.25,
             step_frac=0.56)

# ---------------------------------------------------------------------------
# turrets and glazing
# ---------------------------------------------------------------------------
# glazed bow cap (Kanoya No.426): sits on the bulkhead ring at S_RING and on a
# flat shelf (top of the chin) at z_bottom; front-most at z_front, s_front.
# Side profile: a quarter superellipse above z_front (prof_n < 2: the top
# falls away faster than an ellipse, as on the Kanoya01 side view), a rounded
# corner below (prof_n_low; depth_bottom = length of the flat bottom).  Plan
# sections are superellipses through the ring (plan_n = 3: fuller corners than
# an ellipse, as on the 45-degree nose close-up).
BOW_TURRET = dict(s_front=-0.04, z_bottom=2.86, z_front=3.22, depth_bottom=0.43,
                  gun_z=3.18, plan_n=3.0, prof_n=1.6)
DORSAL_TURRET = dict(s=17.66, r=0.62, ring_h=0.10)
TAIL_TURRET = dict(s0=27.63, s1=28.09, z0=3.33, z1=4.95, half=0.55,
                   glass_z0=3.80, glass_zm=4.15, corner_y=0.26)
BLISTER = dict(s0=15.25, s1=16.70, z0=3.55, z1=4.42)
ASTRODOME = dict(s=6.16, r=0.33)

# ---------------------------------------------------------------------------
# windows / hatches on the hull sides.
#   side: 'P' port (+y), 'S' starboard (-y), 'B' both
#   s0..s1, z0..z1 outline box; shape: rect / rrect / oval / trap(z0b,z1b)
#   kind: window (glass), slot (vent recess), door (outline + porthole)
# Port side from the H8K3/H8K2 drawings (port views) and photos
# (Commons: side gunner detail, ball detail; 2000 Museum of Maritime Science);
# starboard side from the Kanoya photos (nose detail, Kanoya01 side view).
# ---------------------------------------------------------------------------
WINDOWS = [
    # nose – one small window each side just behind the bow cap ring, under the
    # deck edge (nose close-up: only one, close behind the ring)
    dict(side="B", s0=0.62, s1=0.78, z0=3.56, z1=3.70, shape="rrect", r=0.03, kind="window"),
    # bombardier / navigator windows: two stacked in a framed panel, one lower
    # and further aft (heights measured against the deck and the chine on the
    # Kanoya01 side view and the nose close-up)
    dict(side="B", s0=0.84, s1=1.14, z0=2.98, z1=3.25, shape="rrect", r=0.035, kind="window"),
    dict(side="B", s0=0.86, s1=1.14, z0=2.60, z1=2.80, shape="rrect", r=0.03, kind="window"),
    dict(side="B", s0=1.35, s1=1.71, z0=2.28, z1=2.50, shape="rrect", r=0.035, kind="window"),
    # radio operator's windows, starboard pair (Kanoya01 side view: sills ~8 cm
    # higher than first drawn)
    dict(side="S", s0=2.36, s1=2.83, z0=2.58, z1=2.80, shape="rrect", r=0.04, kind="window"),
    dict(side="S", s0=2.94, s1=3.30, z0=2.58, z1=2.80, shape="rrect", r=0.04, kind="window"),
    # forward entry door with porthole (port)
    dict(side="P", s0=3.44, s1=3.98, z0=2.24, z1=3.40, shape="oval", kind="door",
         port=dict(s=3.73, z=3.19, r=0.13)),
    # flight-deck windows behind the canopy (Kanoya01: sill lower than the canopy's)
    dict(side="B", s0=6.70, s1=6.87, z0=3.97, z1=4.47, shape="rrect", r=0.025, kind="window"),
    dict(side="B", s0=6.91, s1=7.17, z0=3.86, z1=4.45, shape="rrect", r=0.025, kind="window"),
    dict(side="P", s0=9.47, s1=9.86, z0=2.30, z1=2.38, shape="rect", kind="slot"),
    dict(side="S", s0=5.09, s1=5.46, z0=2.21, z1=2.33, shape="rrect", r=0.05, kind="slot"),
    dict(side="B", s0=14.83, s1=15.22, z0=2.22, z1=2.30, shape="rect", kind="slot"),
    # rear compartment window (port) and aft door
    dict(side="P", s0=18.58, s1=19.04, z0=3.53, z1=3.80, shape="rrect", r=0.03, kind="window"),
    dict(side="S", s0=18.83, s1=19.19, z0=3.37, z1=3.61, shape="rrect", r=0.03, kind="window"),
    dict(side="P", s0=20.52, s1=21.10, z0=2.05, z1=3.36, shape="oval", kind="door",
         port=dict(s=20.81, z=3.13, r=0.12)),
    dict(side="B", s0=21.66, s1=22.05, z0=3.95, z1=4.04, shape="rect", kind="slot"),
    # tail gunner's side windows (two stacked)
    dict(side="B", s0=27.20, s1=27.50, z0=4.18, z1=4.50, shape="rrect", r=0.04, kind="window"),
    dict(side="B", s0=27.20, s1=27.50, z0=3.82, z1=4.12, shape="rrect", r=0.04, kind="window"),
]

# cockpit canopy: a separate part (canopy.py) standing on the flight deck,
# built as smooth surfaces (no flat panels):
#  * cabin section (hull.cabin_arch): superellipse arch from the wall base on
#    the deck (half-width w_base) to the roof centre (TOP):
#      (y/w_base)^p + ((z - z_base)/(TOP - z_base))^q = 1
#    -> near-upright side wall (1.20 m at the deck, ~1.16 m at z 4.58) that
#    rounds into a flat roof.  The fuselage behind the canopy keeps this
#    section and blends into the normal hull section by s_blend.
#  * windscreen prow: s >= F(y, z) = s_c(z) + (s_w(z) - s_c(z)) (|y|/w_base)^plan_m
#    with the centre line s_c raked from the foot `tip` (ds/dz = rake) and
#    the corner line s_w from `corner` (station at the deck at y = w_base,
#    ds/dz): a rounded, raked prow.  Prow and cabin are joined by a smooth
#    maximum (fillet radius ~ fillet), so the windscreen flows into the roof
#    and the side walls without creases.
#  * glazing bars follow curves on that surface: foot, wall top (z_wall, all
#    round the front), the windscreen top edge (where prow and roof meet),
#    the A-pillar (the lower windscreen edge, carried on over the shoulder to
#    the roof edge at a_top), the roof edge / roof row / roof band lines
#    (y_roof, roof_rows, y_band) that continue down the windscreen to the foot
#    at ws_foot, the centre post, and the pane divisions of the side rows.
# Placement from the Kanoya No.426 side photo (camera fitted locally on the
# flight-deck, radio-room windows and masts): windscreen centre line meets
# the deck at s ~4.25 and rounds into the roof at s ~4.55, z ~4.77; the
# A-pillar leans forward from the roof edge (s 5.22) through the wall top
# (s 5.07) to the sill (s 4.69); side posts at 5.15/5.49/5.83/6.12/6.40.
# (H8K3 side/plan views, Hasegawa 1/72 kit photos and a CAD render for the
#  rounded shape and the pane layout)
CANOPY = dict(
    s_rear=6.675,
    s_blend=(6.95, 8.40),
    w_base=1.20, p=2.6, q=5.0,
    tip=(4.25, 4.40), rake=0.80,
    corner=(4.56, 0.85), plan_m=1.6, fillet=0.12,
    z_wall=4.58, y_roof=0.80, y_band=0.42, roof_rows=(0.61,),
    ws_foot=(0.42, 0.85), a_top=5.22,
    # side panes (s0, s1): wall (lower) row, shoulder (upper) row, roof row;
    # the rows start at the A-pillar
    lower=[(4.66, 5.12), (5.16, 5.45), (5.49, 5.78), (5.83, 6.09), (6.13, 6.37), (6.41, 6.65)],
    upper=[(5.24, 5.75), (5.87, 6.21), (6.30, 6.62)],
    roof=[(4.80, 5.20), (5.24, 5.44), (5.47, 5.79), (5.83, 6.24), (6.27, 6.62)],
    bar=0.045, bar_out=0.014, bar_in=0.010,
)

PAINT = dict(
    green=(0x2b, 0x3a, 0x30),       # 濃緑色 (D1), slightly faded on the survivor
    grey_bottom=(0xb4, 0xb1, 0xa4),  # hull bottom / spray area
    grey_under=(0xb9, 0xb8, 0xa9),   # 明灰白色 wing under surfaces
    yellow=(0xe8, 0xa6, 0x1e),       # IFF leading-edge stripe
    red=(0xc4, 0x1e, 0x24),          # hinomaru
    white=(0xec, 0xea, 0xe2),
    prop=(0x6a, 0x3c, 0x2c),
    spinner=(0xc8, 0x22, 0x26),
    metal=(0x9a, 0x9b, 0x98),
    black=(0x1b, 0x1c, 0x1c),
)

# national markings (Kanoya T-31, measured on the photographs with a fitted camera)
HINOMARU_HULL = dict(s=17.70, z=2.90, r_red=1.10, r_white=1.21)
HINOMARU_WING = dict(b=15.4, chord_frac=0.45, r=0.90)
IFF_SPAN = (1.45, 8.6)
FIN_CODE = dict(text="T-31", s=25.05, z=7.10, height=0.85)
FIN_BANDS_Z = (6.31, 7.90)
RED_DOT_STBD = dict(s=8.00, z=3.20, r=0.06)
# frame-station ticks along the chine; the first ones read 0, ½, 1, 2, ...
# (nose close-up), the first tick at the forefoot (triangulated from the
# head-on and nose close-up photos: ticks at s 0.76, 1.25, 1.78)
DRAFT_MARKS = dict(first=0.75, pitch=0.535, n=51, labels=("0", "½"))


# radio masts (name, s, height, aft lean, hook: >0 forward hook, <0 aft arm) and
# aerial wires between mast heads / fixed points (s, y, z).  The two short
# masts either side of the dorsal turret were measured on the Kanoya photos
# (aft mast base s = 19.29 m, top z = 5.63 m, arm 0.4 m aft).
MASTS = (("Mast_Fwd", 2.45, 0.95, 0.08, 0.30), ("Mast_Main", 7.05, 1.28, 0.05, 0.0),
         ("Mast_DorsalFwd", 16.40, 0.78, 0.0, 0.0), ("Mast_DorsalAft", 19.29, 0.80, -0.03, -0.38))
AERIALS = (("Mast_Main", "Mast_DorsalFwd"), ("Mast_DorsalAft", (24.80, 0.0, 8.25)))
