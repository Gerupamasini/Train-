"""Lun-class ekranoplan (Project 903, MD-160) – dimensions.

All tables are in the vehicle frame of geom.py:
  s = station from the tip of the nose cap (m, aft +), y = lateral (m, + port),
  z = height above the forebody keel (m).

Sources (see models/lun/REFERENCES.md):
  * spec values: length 73.80 m, span 44.00 m, height 19.20 m, wing area
    550 m², eight NK-87 turbofans, six 3M-80 Moskit containers in three
    pairs, two UKU-9K-502-II twin GSh-23 mounts (fore: in the stand of the
    forward launchers, aft: tail) (Wikipedia en/ru, airwar.ru)
  * outlines: the airwar.ru three-view drawing (side, top, front).  The top
    view is drawn at 45 deg; it was turned level and measured per station.
    Side view 15.01 px/m (nose cap -> tailplane tip = 73.80 m), top view
    15.11 px/m along and 14.75 px/m across (span over the end plates =
    44.00 m), front view 14.73 px/m (span).  The drawing is about 3 % taller
    than the specification: everything above z = 8 m on the fin is scaled
    down so that the top of the fin pod is at 19.20 m.
  * bow, cockpit, engine block, launchers, fin pods, windows: photographs of
    the vehicle at Kaspiysk (1990s-2020) and Derbent (2021-2026)
"""
import math

from geom import lin, table

LENGTH = 73.80
SPAN = 44.00
HEIGHT = 19.20
WING_AREA = 550.0

PX_SIDE = 15.01           # drawing scale of the side view (px / m)
X_NOSE = 52.0             # side view: tip of the nose cap (px)
Y_KEEL = 1767.0           # side view: forebody keel (px)


def side_px(x, y):
    """Side-view drawing pixel -> (s, z)."""
    return (x - X_NOSE) / PX_SIDE, (Y_KEEL - y) / PX_SIDE


# fin, rudder, pods and tailplane: the drawing is taller than the specified
# 19.20 m, so heights above FIN_Z0 are scaled by FIN_K (top pod 19.59 -> 19.20)
FIN_Z0 = 8.0
FIN_K = (HEIGHT - FIN_Z0) / (19.59 - FIN_Z0)


def fz(z):
    return FIN_Z0 + (z - FIN_Z0) * FIN_K if z > FIN_Z0 else z


# ---------------------------------------------------------------------------
# hull: long boat hull with a deep-vee bow under a broad rounded nose cap,
# two spray lips ("smiles") on the bow (separate parts, spray.py), a single
# main step, an up-swept afterbody ending in the tail gunner's position
# ---------------------------------------------------------------------------
S_STEP = 39.2            # main step (side view x 640)
S_HULL_END = 63.55       # end of the hull under the tail cabin (side view x 1006)

# keel (bottom centre line) of the forebody.  s < 2.9: underside of the nose
# cap; the stem then drops through the two lip knuckles (s 2.86 / 4.66) and
# reaches the planing bottom at s ~16 (side view, line pixels)
KEEL_FWD = table([
    (0.00, 4.95), (0.25, 4.82), (0.60, 4.70), (1.00, 4.60), (1.50, 4.46), (2.00, 4.24),
    (2.86, 3.80), (3.86, 3.13), (4.66, 2.46), (5.53, 1.82), (6.53, 1.28), (7.53, 0.88),
    (8.86, 0.58), (9.86, 0.41), (11.0, 0.26), (12.5, 0.13), (14.5, 0.04), (16.5, 0.0),
    (S_STEP, 0.0)])
# afterbody keel: 0.27 m step, then the long sweep up to the tail
KEEL_AFT = table([
    (S_STEP, 0.27), (42.0, 0.30), (44.0, 0.36), (46.2, 0.48), (49.0, 0.76), (52.5, 1.20),
    (56.5, 1.85), (59.8, 2.66), (61.5, 3.46), (62.8, 4.46), (S_HULL_END, 5.25)])
DEADRISE_AFT = 22.0      # deg

# chine (top of the vee bottom) of the forebody and its half-beam
CHINE_FWD = table([
    (0.00, 5.02), (0.40, 4.92), (1.00, 4.78), (2.00, 4.50), (2.86, 4.02), (3.86, 3.52),
    (4.66, 3.00), (6.00, 2.86), (8.00, 2.76), (10.0, 2.62), (13.0, 2.38), (16.5, 2.06),
    (20.0, 1.72), (25.0, 1.38), (30.0, 1.17), (S_STEP, 1.02)])
CHINE_B = table([
    (0.00, 0.01), (0.40, 0.42), (1.00, 0.70), (2.00, 0.86), (2.86, 0.52), (3.86, 0.62),
    (4.66, 0.80), (6.00, 1.08), (8.00, 1.44), (10.0, 1.72), (13.0, 1.96), (16.5, 2.10),
    (20.0, 2.18), (25.0, 2.22), (S_STEP, 2.24), (44.0, 2.22), (48.0, 2.14), (52.0, 1.98),
    (56.0, 1.76), (59.5, 1.48), (61.0, 1.30), (62.5, 1.00), (63.2, 0.62), (S_HULL_END, 0.22)])

# shoulder: maximum half-width of the upper hull (top view; the drawing's
# straight taper of the bow is replaced by the broad rounded head of the
# photographs: 3.9 m wide at s 3 on the 2026 front view)
BEAM = table([
    (0.00, 0.02), (0.15, 0.50), (0.40, 0.80), (0.80, 1.08), (1.50, 1.42), (2.00, 1.60),
    (2.86, 1.80), (4.00, 1.97), (5.00, 2.07), (6.50, 2.17), (8.50, 2.24), (11.0, 2.27),
    (44.0, 2.27), (48.0, 2.20), (52.0, 2.05), (56.0, 1.84), (59.5, 1.58), (61.0, 1.42),
    (62.5, 1.12), (63.2, 0.72), (S_HULL_END, 0.26)])
SHOULDER_Z = table([
    (0.00, 5.32), (0.40, 5.34), (1.50, 5.40), (2.86, 5.48), (4.00, 5.60), (5.00, 5.72),
    (6.50, 5.86), (8.50, 5.95), (11.0, 6.00), (50.0, 6.02), (56.0, 6.15), (59.5, 6.32),
    (61.0, 6.42), (62.5, 6.55), (S_HULL_END, 6.65)])
# top centre line (crown).  The cockpit windows sit in the raked "forehead"
# s 4.6-6.2; the crown then falls gently to the launcher deck
TOP = table([
    (0.00, 5.40), (0.15, 5.80), (0.40, 5.95), (0.80, 6.02), (1.50, 6.07), (2.86, 6.13),
    (4.00, 6.30), (4.66, 6.55), (5.50, 7.12), (6.20, 7.40), (7.00, 7.48), (10.0, 7.48),
    (14.0, 7.40), (18.0, 7.25), (22.0, 7.10), (26.0, 7.02), (50.0, 7.00), (54.0, 7.05),
    (58.0, 7.20), (60.5, 7.42), (62.5, 7.55), (63.2, 7.42), (S_HULL_END, 7.15)])
ROOF_N = table([(0.0, 2.0), (2.0, 2.1), (6.0, 2.4), (14.0, 2.5), (56.0, 2.5), (S_HULL_END, 2.1)])
# side flare from the chine up to the shoulder (q > 1: flares out quickly)
SIDE_Q = table([(0.0, 1.0), (2.86, 2.2), (4.66, 2.4), (8.0, 2.0), (16.0, 1.4), (25.0, 1.15),
                (S_STEP, 1.1), (S_HULL_END, 1.2)])
BOTTOM_P = table([(0.0, 1.8), (2.0, 1.6), (2.86, 1.0), (6.0, 1.05), (16.0, 1.10), (S_STEP, 1.12),
                  (S_HULL_END, 1.0)])

DECK_EDGE_Z = 6.02       # the raised crease along the side (side view y 1677)
FRAME_PITCH = 0.55

# ---------------------------------------------------------------------------
# spray lips (spray.py): centre line (s, z) on the hull side, overhang (m)
# side view: upper lip from the knuckle at s 2.86, lower lip from s 4.66
# ---------------------------------------------------------------------------
LIP_UPPER = dict(pts=[(2.86, 3.78), (4.0, 4.30), (5.5, 4.72), (7.5, 4.95), (9.9, 5.02), (11.9, 4.86),
                      (13.6, 4.58), (14.8, 4.30)],
                 out=[0.36, 0.42, 0.44, 0.42, 0.36, 0.26, 0.14, 0.02], t=0.16)
LIP_LOWER = dict(pts=[(4.66, 2.44), (6.5, 2.92), (9.9, 3.50), (13.0, 3.78), (15.5, 3.80), (17.8, 3.48),
                      (19.4, 3.00), (20.4, 2.62)],
                 out=[0.40, 0.48, 0.50, 0.48, 0.42, 0.30, 0.16, 0.02], t=0.18)

# ---------------------------------------------------------------------------
# cockpit (cockpit.py): a separate part cut out of the hull top round the
# windscreen; flight-deck floor and cavity
# ---------------------------------------------------------------------------
COCKPIT = dict(s0=4.15, s1=8.60, z_cut=6.05)
WINDSCREEN = dict(s_foot=4.72, z_foot=6.60, s_top=6.05, z_top=7.34)
# windscreen panes on the forehead, in (s, |y|) of their outline on the skin
# (2026 front photograph: two centre panes, two corner panes; top view: an
# arc of six panes)
WS_PANES = [  # (y0, y1, z0, z1) of the panes on the forehead (front view)
    (-0.27, 0.27, 6.92, 7.28), (0.33, 0.84, 6.92, 7.26), (-0.84, -0.33, 6.92, 7.26),
    (0.89, 1.12, 6.88, 7.18), (-1.12, -0.89, 6.88, 7.18),
]
COCKPIT_SIDE_WINDOWS = [  # (s0, s1, z0, z1) on both flanks of the head: a large window
    # beside each pilot (airwar.ru cockpit photograph), two small ones behind
    (5.98, 6.78, 6.52, 7.12), (6.98, 7.38, 6.78, 7.12), (7.52, 7.88, 6.80, 7.12),
]
FLIGHT_DECK = dict(s0=4.85, s1=10.6, z_floor=5.85, half=2.4)
ROOF_HATCH = dict(s0=7.9, s1=12.5, half=0.42, h=0.52)

# ---------------------------------------------------------------------------
# main wing: unswept leading edge, trailing edge swept forward, flat-bottomed
# section about 10 % thick, 2.5 deg anhedral, end-plate floats at the tips;
# six slotted flap segments per side (top and front views)
# ---------------------------------------------------------------------------
WING_ROOT_B = 2.27
WING_TIP_B = 21.00        # inner face of the end plate
WING_LE_S = 28.00
WING_TE = lin([(0.0, 43.0), (WING_ROOT_B, 43.0), (WING_TIP_B, 37.9)])
WING_Z_ROOT = 3.70        # chord plane at the hull side (front view)
WING_ANHEDRAL = 3.0
WING_TC = 0.10
WING_INCIDENCE = 2.0


def wing_chord_plane(b):
    b = abs(b)
    return WING_Z_ROOT - math.tan(math.radians(WING_ANHEDRAL)) * max(0.0, b - WING_ROOT_B)


FLAP_HINGE = lin([(WING_ROOT_B, 40.45), (2.70, 40.40), (20.60, 35.80), (WING_TIP_B, 35.70)])
FLAP_B = [2.70, 5.40, 8.10, 11.20, 14.20, 17.30, 20.60]   # segment ends
FLAP_DEFLECT = 25.0       # deg, as on display (the flaps hang down)
SLOT_LINE = lin([(WING_ROOT_B, 37.65), (WING_TIP_B, 33.10)])   # fixed vane / spar line (painted)

ENDPLATE = dict(b_in=WING_TIP_B, b_out=22.00, s0=24.30, s1=39.60, z_top=3.95,
                keel=table([(24.3, 2.70), (24.6, 1.70), (25.3, 1.00), (26.5, 0.55), (28.0, 0.38),
                            (33.0, 0.40), (36.0, 0.75), (38.5, 1.55), (39.6, 2.30)]),
                top=table([(24.3, 2.70), (24.6, 3.30), (25.3, 3.68), (26.5, 3.88), (28.0, 3.95),
                           (34.0, 3.92), (39.6, 3.70)]))

# ---------------------------------------------------------------------------
# engine block (engine.py): eight NK-87 turbofans in a horizontal pylon on the
# bow, four a side, inlets at s 8.6, nozzles at s 15.9
# ---------------------------------------------------------------------------
ENG_AXIS_Z = 6.30
ENG_B = [3.25, 5.40, 7.55, 9.70]       # nacelle axes, inboard -> outboard
ENG_S_LIP = 8.60
ENG_S_FAN = 9.55
ENG_S_NOZ = 16.95
NAC_R = 1.00                            # outer radius of the inlet ring
INLET_R = 0.77
FAN_R = 0.74
SPINNER_R = 0.27
NOZ_R = 0.62
FAN_BLADES = 33
IGV_STRUTS = 5
FOD_GUARD = ("L", 2)                   # wire-mesh guard over the 2nd port inlet
# the horizontal pylon joining the nacelles (front view: a rounded slab
# 2.5 m deep round the inlets, 21.6 m across; side view: its lower aft
# fairing sweeps up to the blunt rear face at s 17.05, where the eight
# nozzles end - photograph of the engine block from behind, 2024)
PYLON = dict(s0=9.70, s1=17.05, half_span=10.85,
             upper=lin([(9.70, 6.05), (9.85, 6.50), (10.3, 6.82), (11.2, 6.95), (15.5, 6.92), (17.05, 6.72)]),
             lower=lin([(9.70, 6.05), (9.85, 5.60), (10.3, 5.28), (11.5, 5.08), (13.5, 5.10), (15.2, 5.35),
                        (16.4, 5.75), (17.05, 6.05)]))

# ---------------------------------------------------------------------------
# missile launchers (launcher.py): three pairs of 3M-80 Moskit containers,
# raised for launch as on display; pivot at the rear
# ---------------------------------------------------------------------------
LAUNCHER = dict(length=10.20, d=1.55, b=0.98, angle=14.5, z_pivot=7.85)
LAUNCHER_FRONT_S = [15.55, 27.10, 38.60]
LAUNCHER_BANDS = (0.12, 0.38, 0.64, 0.90)   # clamp bands (fraction of length)

# ---------------------------------------------------------------------------
# gun positions (turret.py): UKU-9K-502-II twin GSh-23 mounts
# fore: in the stand of the forward launcher pair, gunner's cabin above it
# aft:  under the tail cabin at the end of the hull
# ---------------------------------------------------------------------------
# side view (measured on a 7x enlargement): the forward stand rises from the
# deck under the front of the first launcher pair; its rounded head is the
# gunner's cabin with two side windows, the ball mount with the twin guns is
# at its front lower corner, barrels reaching forward to s 13.6
FWD_STAND = dict(s0=14.85, s1=19.6, half=0.74, z_head=9.72, s_head=15.85,
                 top=table([(14.85, 8.10), (15.05, 8.95), (15.35, 9.45), (15.85, 9.72), (16.6, 9.70),
                            (17.3, 9.40), (18.2, 8.70), (19.0, 8.05), (19.6, 7.60)]))
FWD_CABIN_WINDOWS = [(15.45, 15.90, 8.95, 9.40), (16.08, 16.45, 8.95, 9.35)]   # (s0, s1, z0, z1)
FWD_CABIN_FRONT = dict(s=15.20, y=0.40, z0=8.95, z1=9.45)                    # front window
FWD_TURRET = dict(s=15.05, z=8.50, r=0.30)
# tail: the hull top rises into the gunner's cabin (s 59.6-63.75, top 8.1),
# two windows a side; the ball mount below it at the very end of the hull,
# a small shelf (step) under the mount
TAIL_CABIN = dict(s0=59.4, s1=63.75, half=0.95, z_top=8.10,
                  top=table([(59.4, 7.30), (60.2, 7.62), (61.2, 7.95), (61.8, 8.08), (63.2, 8.10), (63.55, 8.02),
                             (63.75, 7.75)]))
TAIL_WINDOWS = [(62.30, 62.62, 6.85, 7.40), (62.98, 63.38, 6.85, 7.40)]
TAIL_TURRET = dict(s=63.80, z=6.15, r=0.30)
TAIL_SHELF = dict(s0=61.6, s1=64.30, z=4.95, half=0.70)
TAIL_BLISTER = dict(s0=57.0, s1=62.3, z0=6.05, z1=7.45, bulge=0.30)   # side fairing at the fin root
GUN_LEN = 1.50

# ---------------------------------------------------------------------------
# tail (tail.py): swept fin with a two-piece rudder, T-tail with four elevator
# sections a side, three radar pods stacked on the fin leading edge
# ---------------------------------------------------------------------------
FIN = dict(s_le0=51.0, z0=7.10, s_te0=63.55, s_le1=60.6, s_te1=69.85, z1=fz(16.90),
           tc0=0.12, tc1=0.10)
DORSAL = table([(49.6, 7.0), (50.6, 7.25), (52.5, 8.25), (54.5, 9.55), (56.8, fz(11.20))])
RUDDER = dict(chord0=1.90, chord1=1.75, z0=7.95, z1=fz(16.55), z_split=fz(12.10))
TAILPLANE = dict(z=fz(16.90), half_span=23.0, t_root=0.95, t_tip=0.34)
TP_LE = lin([(0.0, 59.6), (1.66, 59.6), (22.5, 69.2), (23.0, 70.6)])
TP_TE = lin([(0.0, 67.6), (1.66, 67.6), (22.5, 73.3), (23.0, 73.8)])
ELEVATOR_B = [2.0, 6.1, 10.5, 15.2, 19.3, 22.4]   # section ends (top view cross bars)
ELEVATOR_CHORD = (1.85, 1.10)                   # root, tip
POD_TOP = dict(s=61.0, z=fz(18.65), a=(2.80, 1.20, 0.95))
POD_MAIN = dict(s=57.6, z=fz(15.95), a=(3.40, 1.95, 1.70))
POD_LOW = dict(s=55.3, z=fz(13.45), a=(1.75, 1.00, 0.95))

# ---------------------------------------------------------------------------
# windows and doors in the hull (glazing.py)
# ---------------------------------------------------------------------------
PORTHOLES = [(17.2, 4.46), (20.0, 4.46), (21.5, 4.46), (25.6, 4.46), (27.5, 4.46), (40.5, 3.85),
             (43.3, 4.30), (45.8, 4.30)]
PORTHOLE_R = 0.17
DOOR_L = dict(s0=33.15, s1=34.20, z0=4.30, z1=5.95, r=0.22)          # port side entry door
HATCH_L = dict(s0=14.30, s1=15.30, z0=3.90, z1=4.90, r=0.10)         # below the engine block
HYDROSKI = dict(s0=26.8, s1=31.6, half=0.80)
HAWSE = dict(s=3.10, z=4.62, r=0.10)                                  # the two holes in the nose cap

# ---------------------------------------------------------------------------
# paint (texture.py)
# ---------------------------------------------------------------------------
PAINT = {
    # Patriot park, Derbent, 2026: blue-grey repaint overall
    "derbent": (138, 148, 168),
    "derbent_dark": (98, 106, 122),
    # Kaspiysk / Derbent beach 2010-2024: faded light grey, rust and peeling
    "faded": (196, 196, 186),
    "faded_dark": (150, 152, 146),
    "primer": (128, 138, 118),
    "rust": (122, 68, 38),
    "inlet_cover": (178, 92, 48),
    "black": (20, 20, 20),
    "interior_teal": (40, 140, 140),
    "quilt_green": (60, 120, 62),
    "seat_brown": (110, 60, 40),
    "waterline": (40, 70, 150),
}
