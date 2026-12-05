"""E7 series Shinkansen, leading car E723 (car 1, Tokyo end) dimensions.

Sources: published spec (ja.wikipedia 新幹線E7系・W7系電車: 全長 26,000 mm
(先頭車), 全幅 3,380 mm, 屋根高さ 3,650 mm, 床面高さ 1,300 mm, nose 9.1 m,
TR7010 / DT211 bolsterless bogies with yaw dampers, gauge 1,435 mm, seat
pitch 1,040 mm) and positions measured on reference photographs (photo
of W7 W1 at Kanazawa port 2014-04-13: pinhole camera fitted to the ten
side windows, rms 0.07 px, features back-projected onto the side plane;
front and three-quarter views of E723 for the plan shape).  Values that
are estimated from photos are marked (est).

Axes: +X towards the nose (front), +Y left side when running towards +X,
Z = 0 at top of rail.  X = 0 midway between the bogie centres.
"""

GAUGE = 1.435

# --- overall --------------------------------------------------------------
X_TIP = 13.50              # nose tip (coupler cover front)
X_END = -12.25             # rear body end (gangway end wall)
X_COUPLER_R = -12.50       # rear coupler face (26.0 m over couplers)
NOSE_LEN = 9.10            # X_TIP - start of the nose (roof begins to drop)
X_NOSE0 = X_TIP - NOSE_LEN  # 4.40
W2 = 3.380 / 2             # half width (1.69)
ZR = 3.650                 # roof top
ZF = 1.300                 # floor
Z_TIP = 0.90               # height of the most forward point (photos W1, F19: 0.85 - 0.95)

# --- body cross-section feature lines (constant part) ---------------------
# section = 4 Hermite segments through: top centre, roof shoulder, waist
# (widest, vertical tangent), lower crease (side bottom edge), bottom centre
SH_Y, SH_Z = 1.40, 3.47    # roof shoulder (est, front photo: shoulder r ~0.4 m)
WAIST_Z = 2.16             # centre of the copper band (photo)
CREASE_Y, CREASE_Z = 1.625, 1.10   # side bottom edge (photo: 1.10)
ZB_BODY = 1.00             # underside of the body (underframe)
TUCK = 0.04                # side wall tumble-under from waist to crease

# --- nose feature lines (x, value) tables, interpolated with monotone cubic
# top centre line (side silhouette, photo, roof scaled to 3.65)
TOP = [(X_NOSE0 - 0.6, ZR), (X_NOSE0, ZR), (5.30, 3.635), (5.87, 3.61), (6.44, 3.57), (7.02, 3.54), (7.59, 3.52),
       (8.16, 3.44), (8.72, 3.30), (9.28, 3.06), (9.84, 2.81), (10.40, 2.53), (10.79, 2.37), (11.07, 2.27),
       (11.35, 2.185), (11.63, 2.085), (11.90, 1.965), (12.18, 1.84), (12.46, 1.71), (12.74, 1.57),
       (13.01, 1.42), (13.20, 1.30), (13.35, 1.18), (13.44, 1.07), (13.48, 0.99), (X_TIP, Z_TIP)]
# roof shoulder / beak edge: copper diagonal band centre (side photo) and
# beak half width (front photo: +-1.25 m at the canopy, +-0.65 m at the tip)
SH = [(X_NOSE0 - 0.6, SH_Y, SH_Z), (X_NOSE0, SH_Y, SH_Z), (5.0, 1.39, 3.455), (6.0, 1.35, 3.39), (7.0, 1.28, 3.27),
      (8.0, 1.20, 3.07), (9.0, 1.11, 2.83), (10.1, 1.01, 2.53), (11.2, 0.90, 2.14), (12.3, 0.76, 1.70),
      (12.9, 0.67, 1.43), (13.25, 0.55, 1.20), (13.42, 0.34, 1.05), (X_TIP, 0.0, Z_TIP)]
# waist (widest line): copper band centre; dips across the front doors to
# the nose waist (photo); plan width tapers from x=7.6 to the blunt tip
WAIST = [(X_NOSE0 - 1.4, W2, WAIST_Z), (3.0, W2, WAIST_Z), (3.6, W2, 2.14), (4.5, W2, 1.96), (5.5, W2, 1.68),
         (6.5, W2, 1.52), (7.6, W2, 1.43), (8.6, 1.675, 1.40), (9.6, 1.635, 1.37), (10.6, 1.565, 1.345),
         (11.6, 1.42, 1.32), (12.4, 1.22, 1.26), (12.9, 1.01, 1.17), (13.2, 0.80, 1.06), (13.38, 0.58, 0.97),
         (13.47, 0.33, 0.93), (X_TIP, 0.0, Z_TIP)]
# lower crease: side bottom edge, becomes the lip of the nose fairing ahead
# of the front bogie (photo E723-1: lip ~0.45 m above rail)
X_FAIR = 10.45             # rear end of the nose fairing (front wheel at 10.43)
CREASE = [(X_FAIR - 0.20, CREASE_Y, CREASE_Z), (X_FAIR - 0.05, CREASE_Y, 1.06), (X_FAIR + 0.08, 1.58, 0.70),
          (X_FAIR + 0.25, 1.535, 0.50), (11.2, 1.45, 0.465), (12.0, 1.27, 0.45), (12.6, 1.07, 0.45),
          (13.0, 0.88, 0.46), (13.25, 0.68, 0.49), (13.40, 0.47, 0.53), (13.47, 0.28, 0.60), (X_TIP, 0.0, Z_TIP)]
# the lip stays low and wide to the front: a blunt rounded chin under the
# tip (front photo F12: flat bottom edge across ~2.4 m)
BOTTOM = [(X_FAIR - 0.20, ZB_BODY), (X_FAIR - 0.05, 0.96), (X_FAIR + 0.08, 0.62), (X_FAIR + 0.25, 0.43),
          (12.8, 0.42), (13.2, 0.44), (13.38, 0.48), (13.47, 0.55), (X_TIP, Z_TIP)]

# --- rear end ---------------------------------------------------------------
END_R = 0.10               # rounding of the end wall edges

# --- bogies ---------------------------------------------------------------
BOGIE_X = 8.75             # 17.5 m between bogie centres
WHEELBASE = 2.50
WHEEL_R = 0.43             # 860 mm new
JOURNAL_Y = 1.00           # axle box centres 2,000 mm apart
AIRSPRING_Y = 1.23         # air springs 2,460 mm apart (est)

# --- side openings (+Y side; the -Y side is the mirror image) ------------
# windows: one per seat row (10 rows, 1,040 mm pitch), photo
WIN_X0 = 2.356             # centre of the frontmost window
WIN_PITCH = 1.040
WIN_N = 10
WIN_W, WIN_H = 0.60, 0.49
WIN_ZC = 2.55
WIN_R = 0.10
SIDE_OPEN = {
    # name: (x0, x1, z0, z1, corner_r)
    "crew_door": (5.63, 6.27, 1.57, 3.28, 0.06),
    "door_f": (4.09, 4.91, 1.32, 3.36, 0.07),      # passenger door behind the cab
    "door_r": (-8.81, -7.97, 1.32, 3.39, 0.07),    # passenger door at the gangway end
}
DOOR_WIN = {"crew_door": (5.85, 6.13, 2.58, 3.10, 0.06), "door_f": (4.32, 4.70, 2.59, 3.16, 0.07),
            "door_r": (-8.58, -8.20, 2.56, 3.19, 0.07)}
SIDE_LED = (-7.32, -6.60, 3.15, 3.34)           # destination LED (photo)
LOGO = (-11.00, -9.69, 2.34, 3.30)               # E7 logo (photo)
LOUVRE = (3.90, 4.97, 0.66, 0.91)                # intake louvre on the skirt (photo)

# --- livery (arc length offsets along the section, metres) -------------------
COPPER_W = 0.168           # waist band (photo 2.078 - 2.246)
BLUE_LINE = (0.112, 0.208)  # blue line below the copper band (offsets from the band centre)
BLUE_LINE_X1 = 3.55        # blue line ends (pointed) here (photo)
ROOF_BAND = (-0.17, 0.18)  # copper band around the roof shoulder (front photo ~0.33 m)
# waist band edges (arc offsets from the waist line): COPPER_W centred on the
# constant body, a little lower and wider along the nose flank (photos F19,
# W1: 1.38 / 1.22 m at x = 10, 1.27 / 1.00 m at x = 13)
WAIST_BAND = [(3.6, -0.084, 0.084), (5.6, -0.02, 0.18), (X_TIP, -0.02, 0.18)]
# Ahead of X_NOSE_FV the hood is painted in the front view (y, z): the roof
# band runs down both sides of the blue hood to the bottom of the nose and
# turns into the waist band there; the hood ends in a blue cap whose lower
# edge is nearly level (photos F2 Omiya, F19, F12; colour transitions
# back-projected onto the skin).  Rows: z, |y| of the band's inner (blue)
# edge, |y| of its outer edge.
X_NOSE_FV = 11.30
NOSE_BAND = [(0.80, 0.700, 0.900), (1.30, 0.700, 0.900), (1.50, 0.720, 0.910), (1.70, 0.750, 0.940),
             (1.90, 0.780, 0.975), (2.10, 0.810, 1.015), (2.40, 0.860, 1.075)]
ROOF_BAND_X0 = 8.0         # the roof band leaves ROOF_BAND here to meet NOSE_BAND
CAP_Z = (0.86, 0.96)       # lower edge of the blue cap: z on the centre line, at |y| = 0.9
COUPLER_SEAM = (0.72, 0.95, 1.45)  # parting line of the coupler cover: half width, z at the ends, top
# dark canopy (side projection of its lower edge, photo, Y ~ 0.95)
CANOPY = [(6.10, 3.57), (6.60, 3.545), (7.15, 3.50), (7.72, 3.39), (8.28, 3.26), (8.84, 3.06), (9.40, 2.87),
          (9.95, 2.64), (10.30, 2.52), (10.52, 2.47)]
WINDSCREEN_X = (8.95, 10.42)
CAB_SIDE_WIN_X = (7.45, 8.85)
# headlight: lens-shaped recess on the flank just below the copper diagonal
# band (photos): x range (front tip, rear tip), centre line as arc length
# below the shoulder line at both ends, height (arc length)
HEADLIGHT = [(12.43, 0.29), (10.79, 0.31)]
HEADLIGHT_H = 0.17

# --- interior ---------------------------------------------------------------
SEAT_PITCH = 1.040
SEAT_ROWS = 10
CAB_WALL_X = 6.55          # bulkhead between the cab and the front vestibule (est)
VEST_F = (4.0, 5.05)       # front vestibule (door_f)
VEST_R = (-9.0, -7.75)     # rear vestibule (door_r)
CEIL_Z = ZF + 2.15


def smoothstep(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def window_xs():
    return [WIN_X0 - i * WIN_PITCH for i in range(WIN_N)]
