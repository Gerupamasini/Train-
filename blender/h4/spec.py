"""Hughes H-4 Hercules (HK-1, NX37602, "Spruce Goose") – dimensions.

All tables are in the aircraft frame of geom.py:
  s = station from the bow (m, aft +), y = lateral (m, + port), z = height
  above the forebody keel at the main step (m).

Sources (see models/h4/REFERENCES.md):
  * spec values: span 97.51 m (319 ft 11 in), length 66.65 m (218 ft 8 in),
    height 24.18 m (79 ft 4 in), wing area 1,062 m² (11,430 ft²), hull height
    30 ft, tailplane span 113 ft 6 in, eight R-4360 with 17 ft 2 in four-blade
    Hamilton Standard propellers (Wikipedia, ASME landmark brochure 1987)
  * hull lines, wing and tail planforms, fin outline, engine and float
    positions: the three-view drawing (aviastar.org), 12.33 px/m, measured by
    extracting the line pixels per station (side, top and front views)
  * windows, doors, cab, portholes, nacelle details: photographs of the
    aircraft at the Evergreen Aviation & Space Museum (2004-2014) and in the
    Long Beach dome (1980s), with perspective fits on known stations
"""
from geom import table

SPAN = 97.51
LENGTH = 66.65
HEIGHT = 24.18
WING_AREA = 1062.0

# ---------------------------------------------------------------------------
# hull: single-step hull, blunt rounded bow, hard chine (spray knuckle),
# near-vertical sides, broad rounded deck; the afterbody sweeps up to a
# narrow tail under the rudder
# ---------------------------------------------------------------------------
S_NOSE = 0.0
S_STEP = 25.0            # main step
S_HULL_END = 66.30       # end of the hull under the rudder

# keel (bottom centre line) of the forebody: blunt spoon bow from the stem
# (z 4.65) down to the planing bottom (side view, line pixels -0.12 m)
KEEL_FWD = table([
    (0.00, 4.65), (0.05, 4.38), (0.15, 4.12), (0.30, 3.92), (0.50, 3.70), (1.00, 3.15),
    (1.50, 2.70), (2.00, 2.23), (3.00, 1.66), (4.00, 1.26), (5.00, 0.86), (6.00, 0.61),
    (7.00, 0.45), (8.00, 0.29), (9.00, 0.19), (10.0, 0.11), (12.0, 0.035), (14.0, 0.0),
    (25.0, 0.0)])
# afterbody keel: 0.55 m step, flat run, then the long up-sweep to the tail
KEEL_AFT = table([
    (25.0, 0.55), (26.0, 0.56), (28.0, 0.69), (30.0, 0.86), (32.0, 1.08), (34.0, 1.27),
    (36.0, 1.46), (38.0, 1.76), (40.0, 2.08), (42.0, 2.55), (44.0, 3.04), (46.0, 3.52),
    (48.0, 3.95), (50.0, 4.42), (52.0, 4.90), (54.0, 5.38), (56.0, 5.82), (58.0, 6.29),
    (60.0, 6.76), (62.0, 7.24), (64.0, 7.68), (65.0, 7.92), (66.3, 8.20)])

# chine (spray knuckle) height of the forebody
CHINE_FWD = table([
    (0.00, 4.65), (0.05, 4.62), (0.15, 4.55), (0.30, 4.44), (0.50, 4.26), (1.00, 3.88),
    (1.50, 3.54), (2.00, 3.16), (3.00, 2.60), (4.00, 2.18), (5.00, 1.78), (6.00, 1.58),
    (7.00, 1.38), (8.00, 1.22), (9.00, 1.12), (10.0, 1.04), (11.0, 0.96), (12.0, 0.90),
    (18.0, 0.87), (22.0, 0.81), (25.0, 0.76)])
DEADRISE_AFT = 19.0      # deg, afterbody (chine = keel + beam * tan)

# chine half-beam = maximum half-width (top view)
BEAM = table([
    (0.00, 0.02), (0.05, 0.16), (0.15, 0.30), (0.30, 0.50), (0.50, 0.69), (0.75, 0.93),
    (1.00, 1.10), (1.50, 1.36), (2.00, 1.62), (2.50, 1.81), (3.00, 2.02), (4.00, 2.36),
    (5.00, 2.64), (6.00, 2.89), (7.00, 3.12), (8.00, 3.30), (10.0, 3.57), (12.0, 3.74),
    (14.0, 3.82), (16.0, 3.86), (20.0, 3.87), (25.0, 3.80), (30.0, 3.64), (34.0, 3.49),
    (36.0, 3.33), (38.0, 3.20), (40.0, 3.04), (42.0, 2.92), (44.0, 2.72), (46.0, 2.60),
    (48.0, 2.39), (50.0, 2.23), (52.0, 2.03), (54.0, 1.83), (56.0, 1.62), (58.0, 1.40),
    (60.0, 1.18), (62.0, 0.96), (64.0, 0.72), (66.3, 0.40)])

# top centre line (deck).  The cab hump over the flight deck (cab.py) is a
# separate part standing on this line between s 4.85 and 12.
TOP = table([
    (0.00, 4.70), (0.05, 4.93), (0.15, 5.10), (0.30, 5.23), (0.50, 5.36), (1.00, 5.74),
    (1.50, 6.14), (2.00, 6.47), (3.00, 7.04), (4.00, 7.38), (5.00, 7.76), (6.00, 8.13),
    (7.00, 8.46), (8.00, 8.74), (9.00, 8.97), (10.0, 9.14), (11.0, 9.26), (12.0, 9.32),
    (14.0, 9.35), (50.0, 9.35), (52.0, 9.30), (56.0, 9.16), (60.0, 9.02), (63.0, 8.91),
    (66.3, 8.72)])

# side "shoulder": where the near-vertical side turns into the round deck,
# as a fraction of the height between the chine and the top (front view: the
# sides stand vertical to about z 6.3, the deck is a broad elliptic arc)
SHOULDER_F = table([(0.0, 0.50), (1.0, 0.55), (6.0, 0.60), (14.0, 0.64), (50.0, 0.64), (60.0, 0.58),
                    (66.3, 0.50)])
# half-width at the shoulder (slight tumblehome above the chine)
TUMBLE = table([(0.0, 0.88), (1.0, 0.90), (3.0, 0.93), (8.0, 0.955), (14.0, 0.965),
                (50.0, 0.965), (66.3, 0.93)])
ROOF_N = table([(0.0, 2.0), (1.0, 2.0), (6.0, 2.05), (14.0, 2.12), (50.0, 2.12), (66.3, 2.0)])
BOTTOM_P = table([(0.0, 1.0), (0.5, 1.25), (2.0, 1.35), (8.0, 1.20), (25.0, 1.10), (40.0, 1.05),
                  (66.3, 1.0)])
SIDE_Q = table([(0.0, 1.2), (1.0, 1.4), (4.0, 1.3), (14.0, 1.0), (66.3, 1.0)])

SIDE_SEAMS_Z = [2.05, 3.30, 4.55, 5.80, 7.05]   # longitudinal plank / panel seams
FRAME_PITCH = 0.61                               # frames (24 in)

# ---------------------------------------------------------------------------
# wing: straight-tapered, LE swept 5.5 deg aft and TE 5.5 deg forward
# (top view), thick (NACA 230-series type, 18 % at the root, 10 % at the
# tip), 2.7 deg chord-plane dihedral (front view)
# ---------------------------------------------------------------------------
WING_ROOT_B = 4.0         # hull side
WING_TIP_B = SPAN / 2
WING_TIP_ROUND = 0.90
WING_LE = table([(0.0, 16.73), (4.0, 17.11), (48.75, 21.40)])
WING_TE = table([(0.0, 32.43), (4.0, 32.05), (48.75, 27.76)])


def wing_chord_plane(b):
    """Height of the chord plane (front view): flat across the hull, 2.7 deg
    dihedral outboard."""
    b = abs(b)
    return 8.55 + 0.047 * max(0.0, b - WING_ROOT_B)


def wing_tc(b):
    b = min(abs(b), WING_TIP_B)
    f = max(0.0, b - WING_ROOT_B) / (WING_TIP_B - WING_ROOT_B)
    return 0.180 - 0.080 * f


# control surfaces (top view): fabric-covered ailerons and slotted flaps
AILERON = dict(b0=26.75, b1=48.20, chord0=2.35, chord1=1.54)
AILERON_TABS = [(27.0, 35.3), (35.5, 39.6)]
AILERON_TAB_CHORD = 0.72
FLAP = dict(b0=4.25, b1=26.55, chord0=1.95, chord1=1.62)
FLAP_HINGES_B = (6.0, 10.2, 14.6, 18.9, 23.2, 26.2)      # external hinge fairings under the wing

# ---------------------------------------------------------------------------
# engines – eight Pratt & Whitney R-4360 Wasp Major (28 cylinders in four
# rows of seven), long cowlings with a band of cowl flaps, pointed spinners,
# four-blade Hamilton Standard propellers (17 ft 2 in); a long keel-shaped
# fairing (oil cooler / intake) under each nacelle running back under the wing
# ---------------------------------------------------------------------------
ENGINES = [  # b: span station, z: thrust line (front view)
    dict(name="E1", b=6.85, z=8.10),
    dict(name="E2", b=13.40, z=8.40),
    dict(name="E3", b=19.90, z=8.70),
    dict(name="E4", b=26.35, z=9.00),
]
# stations ahead of the wing leading edge at the engine (top view)
D_SPINNER = 5.30
D_PROP = 4.62
D_LIP = 4.42
D_COWL_END = 2.80
D_FLAP_END = 2.38
COWL_D = 1.70
ENGINE_D = 1.397          # R-4360 overall diameter
PROP_D = 5.23
PROP_BLADES = 4
SPINNER_D = 0.92
# inboard four propellers reversible; rotation clockwise from behind
CHIN_LEN = 7.6            # length of the under-nacelle fairing behind its nose

# ---------------------------------------------------------------------------
# tail: single fin and rudder, tailplane mounted on the fin 2.3 m above the
# deck (side, top and front views)
# ---------------------------------------------------------------------------
# planform measured on the top view (tip at b 17.45 m), scaled spanwise to
# the documented tailplane span of 113 ft 6 in (34.59 m)
_TPK = 17.295 / 17.45


def _tpb(pts):
    return table([(b * _TPK, v) for b, v in pts])


TAILPLANE = dict(z=11.60, half_span=17.295, t_root=0.12, t_tip=0.09, dihedral=0.0)
TP_LE = _tpb([(0.0, 54.30), (5.8, 54.85), (10.7, 55.55), (14.8, 56.20), (16.1, 56.75),
              (16.9, 57.40), (17.45, 58.70)])
TP_TE = _tpb([(0.0, 63.55), (5.8, 63.55), (10.7, 62.70), (12.3, 62.48), (14.8, 61.90),
              (16.1, 61.10), (16.9, 60.40), (17.45, 58.75)])
TP_HINGE = _tpb([(0.0, 59.45), (15.0, 59.20), (17.45, 59.15)])
ELEVATOR = dict(b0=1.05, b1=16.85 * _TPK)
ELEVATOR_TABS = [(2.6 * _TPK, 8.5 * _TPK), (8.7 * _TPK, 12.9 * _TPK)]
ELEVATOR_TAB_CHORD = 1.15

# fin outline (s, z) of the side view, fin top scaled to the 24.18 m height
_K = (24.18 - 9.30) / (24.62 - 9.30)


def _fz(z):
    return 9.30 + (z - 9.30) * _K


FIN_LE = [(50.05, _fz(8.40)), (50.45, _fz(9.30)), (51.26, _fz(11.19)), (52.39, _fz(13.14)),
          (53.53, _fz(15.09)), (54.58, _fz(17.03)), (55.72, _fz(18.98)), (56.77, _fz(20.92)),
          (57.83, _fz(22.87)), (58.50, _fz(23.65)), (58.96, _fz(24.17)), (59.45, _fz(24.47)),
          (59.85, _fz(24.62))]
FIN_TE = [(66.60, _fz(8.40)), (66.50, _fz(9.25)), (66.18, _fz(10.54)), (65.86, _fz(12.49)),
          (65.53, _fz(14.44)), (65.21, _fz(16.38)), (64.96, _fz(17.68)), (64.72, _fz(18.98)),
          (64.48, _fz(20.28)), (64.07, _fz(21.57)), (63.42, _fz(22.87)), (62.70, _fz(23.65)),
          (62.12, _fz(24.17)), (61.00, _fz(24.52)), (59.85, _fz(24.62))]
FIN = dict(tc_root=0.125, tc_top=0.10, z_root=8.40, z_top=_fz(24.62))
RUDDER = dict(hinge0=(60.83, 9.30), hinge1=(61.62, _fz(24.30)), z_bottom=9.32)
RUDDER_TABS = [(_fz(9.90), _fz(16.20)), (_fz(16.40), _fz(20.20))]
RUDDER_TAB_CHORD = 0.75

# ---------------------------------------------------------------------------
# wing-tip floats on single streamlined pylons
# ---------------------------------------------------------------------------
FLOAT = dict(b=33.50, s_nose=18.60, length=11.00, beam=3.00, depth=2.20, z_bottom=2.90,
             step_frac=0.56)
FLOAT_PYLON = dict(s0_float=21.40, s1_float=25.80, s0_wing=21.20, s1_wing=27.10, t=0.62)

# ---------------------------------------------------------------------------
# flight-deck cab (cab.py): a narrow hump on the bow deck with a vee
# windscreen of raked flat panes; its roof runs aft into the deck by s 12
# (side view top line, photographs)
# ---------------------------------------------------------------------------
CAB = dict(
    s_front=4.82, z_front=7.80,          # windscreen foot on the centre line
    s_post_top=5.45, z_post_top=8.72,    # top of the centre post
    half=1.52,                            # side wall half-width
    corner_y=1.02,                        # front / corner pane joint
    corner_ds=0.38,                       # sweep of the front panes to the corner post
    side_ds=0.42,                         # sweep of the corner panes to the side wall
    roof=table([(5.30, 8.72), (5.60, 8.80), (6.00, 8.88), (6.50, 8.98), (7.00, 9.06), (8.00, 9.17),
                (9.00, 9.26), (10.0, 9.33), (11.0, 9.37), (12.0, 9.38), (12.6, 9.37)]),
    s_end=12.6,
    roof_r=0.34,
)
CAB_SIDE_WINDOWS = [  # on the side walls, both sides (s0, s1, z0, z1)
    (5.98, 6.46, 8.16, 8.66), (6.52, 6.84, 8.20, 8.66),
]
CAB_AFT_WINDOWS = [(7.26, 7.62, 8.62, 8.84), (7.72, 8.08, 8.68, 8.90)]   # small, near the roof
OBS_HATCH = dict(s0=7.05, s1=7.95, half=0.48, h=0.58)                     # top hatch with observation window

# flight-deck windows in the port window band, as photographed at Evergreen
# (the arrangement in the 1947 photographs looks different, see
# REFERENCES.md).  Perspective fit of the port bow photograph on the
# windscreen foot, the bow and the wing-root leading edge.
BAND = dict(s0=5.50, s1=17.20, z0=6.70, z1=8.98)
BAND_WINDOWS = [
    # (s0, s1, z0, z1, rows, corner radius)
    (7.12, 7.62, 7.45, 8.45, 2, 0.03), (7.68, 8.15, 7.45, 8.45, 2, 0.03),
    (8.55, 8.90, 7.45, 8.55, 3, 0.02), (8.94, 9.33, 7.45, 8.55, 3, 0.02),
    (9.37, 9.77, 7.45, 8.55, 3, 0.02), (9.81, 10.19, 7.45, 8.55, 3, 0.02),
    (10.63, 11.50, 7.50, 8.45, 1, 0.16),
    (11.57, 11.99, 7.45, 8.60, 2, 0.02), (12.03, 12.55, 7.45, 8.60, 2, 0.02),
    (12.59, 13.16, 7.45, 8.60, 2, 0.02), (13.20, 13.84, 7.45, 8.60, 2, 0.02),
    (14.09, 15.20, 7.50, 8.50, 1, 0.16),
    (15.27, 15.85, 7.45, 8.65, 2, 0.02), (15.89, 16.50, 7.45, 8.65, 2, 0.02),
]
STBD_SLOT = [(12.00, 7.40), (13.20, 7.40), (13.62, 8.08), (12.42, 8.08)]   # slanted slot window (s, z)

# bow doors (both sides): closed leaf forward with a porthole, open doorway aft
DOOR_LEAF = dict(s0=4.05, s1=4.80, z0=3.25, z1=4.85, r=0.16)
DOORWAY = dict(s0=4.90, s1=5.62, z0=3.25, z1=4.85, r=0.16)
HAWSE = dict(s=4.50, z=2.62, r=0.13)
# cargo-deck portholes (starboard photograph) and the two round openings
# under the wing-root leading edge
PORTHOLES = [12.10 + 1.63 * k for k in range(7)]
PORTHOLE_Z = 4.85
PORTHOLE_R = 0.085
ROUND_VENTS = [(15.72, 7.30), (16.32, 7.30)]
ROUND_VENT_R = 0.20

# ---------------------------------------------------------------------------
# paint: single light grey overall as photographed at the Evergreen museum
# (colours read from the photographs), NX37602 in black on both sides of the fin
# ---------------------------------------------------------------------------
PAINT = dict(
    grey=(0xa9, 0xad, 0xae),         # overall light grey
    grey_top=(0x9c, 0xa0, 0xa1),     # upper surfaces, a little darker (weathering under the roof lights)
    grey_bottom=(0xa2, 0xa5, 0xa3),
    black=(0x1c, 0x1d, 0x1e),
    prop=(0x26, 0x27, 0x28),
    yellow=(0xe8, 0xb5, 0x1a),
    metal=(0xa8, 0xaa, 0xab),
    interior=(0x6f, 0x6c, 0x5c),     # zinc-chromate / wood-tone flight deck
    wood=(0xb8, 0x8f, 0x5a),
    plywood=(0xc2, 0xa2, 0x72),      # bare birch inner skin of the flight deck         # birch (Duramold) structure inside
)
FIN_CODE = dict(text="NX37602", s=59.0, z=16.8, height=0.75)   # small, ahead of the rudder hinge (port rear photograph)
EXPERIMENTAL = dict(text="EXPERIMENTAL", s=4.83, z=5.18, height=0.11)

# radio masts and the whip on the deck
MASTS = [dict(s=10.6, h=1.05), dict(s=34.5, h=0.9)]
