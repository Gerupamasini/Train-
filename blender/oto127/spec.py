"""OTO Melara 127/54 Compact, as mounted on JMSDF destroyers (Kongo and
Takanami classes) – dimensions, profiles, positions and colours.

Gun frame of every table (metres):
  f = forward along the line of fire with the gun trained ahead (muzzle +)
  s = lateral, + = left (port) side of the mount
  z = height above the deck
  origin = training axis on the deck
Blender frame: X = s, Y = -f, Z = z (frame.py); the muzzle points to
Blender -Y like the noses of the other models in this repository.

Sources and the way each number was read: models/oto127/REFERENCES.md.
  [spec]   OTO Melara data sheet (NavWeaps): over-deck height 4,195,
           turret swept radius 3,900, barrel swept radius 6,483, deck
           opening 3,900, barrel 54 cal (6,856), elevation -15/+83(85)
  [sketch] OTO Melara dimension sketch (NavWeaps): width 4,500, rear ->
           trunnion 3,300, trunnion -> muzzle 6,608, radius 6,108, trunnion
           -> top 1,955; side and plan outlines read at 44.6 mm/px
  [photo]  SeaForces photographs 002-027 (JMSDF official photos among them)
Values marked (est.) are estimates from photographs (see REFERENCES.md 5.2).
"""
import math

# ---------------------------------------------------------------------------
# overall
# ---------------------------------------------------------------------------
HEIGHT = 4.195            # [spec] max height over the deck
SWEEP_R = 3.900           # [spec] turret swept radius (rear corners)
WIDTH = 4.500             # [sketch]
BARREL_L = 6.856          # [spec] 54 calibres of 127 mm
TRUNNION_F = -0.50        # [sketch] trunnion 0.5 m behind the training axis
TRUNNION_Z = 2.30         # +-0.07: [spec+sketch] 4,195 - 1,955 = 2.24; photo 002 ratio 2.33;
                          # photo 003 2.2; photo 026 (verification round 2) ~2.45
MUZZLE_FROM_TRUNNION = 6.608   # [sketch]
ELEV_MIN, ELEV_MAX = -15.0, 83.0
ELEV_DISPLAY = 0.0        # elevation of the exported model (deg)

# ---------------------------------------------------------------------------
# gunhouse shell (GRP).  Solid = plan prism  ∩  top  ∩  rear chamfer  ∩  bottom
# with rounded edges (shell.py).  Plan at the lower level: a half circle of
# radius R_FRONT about the training axis, straight sides tangent to it that
# taper to the flat rear face (rear corners rounded)
# ---------------------------------------------------------------------------
R_FRONT = 2.25            # [sketch] half of the 4.5 m width; front reach 2.27
F_REAR = -3.80            # [sketch] rear face (3.30 behind the trunnion)
REAR_HW = 1.37            # [sketch] half-width at the rear face (to the corner)
RC_PLAN = 0.45            # rear vertical corner radius (est., photos 011/012)

Z_SEAM = 2.72             # belt seam; sides vertical below, tumble home above
                          # [photo 003: 2.66-2.7, 002: 2.81, 027: 2.9]
TUMBLE_DEG = 12.0         # inward lean of the sides above the seam (est.)
TUMBLE_KNEE = 0.06        # softness of the knee at the seam

# front: reach along the centre line a(z).  Side silhouettes of photos 003
# (side-on, eye level), 026 and 002: almost vertical up to ~1 m, ~75 deg to
# the barrel, steeper round into the top at f ~1.4.  (The maker's sketch
# draws a more receding front; the photographs were followed.)
FRONT_A = [(0.0, 2.25), (0.9, 2.22), (1.7, 2.07), (2.3, 1.91), (2.8, 1.71), (3.2, 1.42),
           (3.5, 1.02), (3.9, 0.40), (4.40, 0.00)]
# exponent of the front plan curve (2 = ellipse; >2 blunter towards the top)
FRONT_N = [(0.0, 2.0), (1.5, 2.0), (3.0, 2.25), (4.4, 2.5)]

# top: highest at the rear, falling forward at TOP_SLOPE_DEG from F_TOP_KNEE
# [photo 003: 13 deg, 002: 8-10 deg, 026: 5-8 deg, sketch: 13-17 deg]
Z_TOP = HEIGHT + 0.035        # the knee and the rear corner round the peak down to HEIGHT
F_TOP_KNEE = -2.45
TOP_SLOPE_DEG = 11.0
TOP_KNEE_W = 0.30

# rear-top corner between the vertical rear face and the top: a chamfer
# with rounded ends (superellipse quarter of exponent N; 2 = ellipse, 1 =
# straight).  Top of the vertical rear face: photo 002 (JMSDF) 3.15, 026
# 3.3, 003 2.85; horizontal extent 1.3-1.5 [verification rounds 2-3].
# (The maker's sketch draws a straight chamfer 1.08 x 1.40.)
REAR_CORNER_A = 1.30          # along f
REAR_CORNER_B = 1.08          # along z (rear face vertical up to ~3.15)
REAR_CORNER_N = 1.6

# lower edge of the shell; the bustle underside rises behind the drum
Z_SHELL = 0.68                # [photo 003: 0.62-0.7, 026: ~0.75, 002: ~0.4] drum shows below it
# bustle underside rising to the rear face: the near lower edge of the side
# [photo 003 seen from below: 1.48 at the rear, 1.13 at f -1.9, 0.79 at -1.1;
# photo 002 (JMSDF): 1.6-1.7 at the rear, ~0.9 at -1.4; photo 026: 1.6 at
# the rear].  (Round 1 had taken the far edge seen from below: 1.1-1.3.)
BUSTLE_BOT = [(2.60, Z_SHELL), (-0.45, Z_SHELL), (-0.75, Z_SHELL + 0.01), (-1.10, 0.76), (-1.50, 0.93), (-1.90, 1.13), (-2.30, 1.29),
              (-2.70, 1.41), (-3.20, 1.51), (-3.80, 1.56)]

# fillet radii
R_TOP_SIDE = 0.62             # top <-> sides (front view: radius ~0.7)
R_TOP_FRONT = 0.42            # top <-> front face
R_BOTTOM = 0.04               # lower edges
R_BUSTLE = 0.10               # rear face <-> bustle underside

# centre for the ray grid of the shell (inside, sees the whole surface)
SHELL_CENTRE = (-0.70, 0.0, 2.45)

# ---------------------------------------------------------------------------
# slot for the barrel (front face and top, along the centre line)
# ---------------------------------------------------------------------------
SLOT_HW = 0.36                # [photo 018, sketch plan] opening 0.72
SLOT_F_TOP_END = -0.80        # [sketch plan] rear end of the slot on the top
SLOT_FLOOR = [(-0.80, 3.55), (TRUNNION_F, TRUNNION_Z)]   # depth of the cut
FRAME_W = 0.14                # bolted frame round the slot (outer width 1.0)
FRAME_T = 0.03
# wedge fairing over the slot on the top, round the trunnion [photo 026:
# f -0.26 .. +0.35, peak ~0.25 at f ~-0.05, steep rear face]; taken as
# part of the elevating mass (it covers the top of the slot) (est.)
HOOD = dict(f0=-0.26, f_peak=-0.06, f1=0.36, w=0.80, h=0.25)

# ---------------------------------------------------------------------------
# details on the shell
# ---------------------------------------------------------------------------
BAND = dict(z=Z_SEAM, h=0.05, out=0.016)   # seam band, round the front up to the slot
                                           # frame [photo 003 / 026]
VSEAM_F = 0.20                # vertical seam over the sides and the top (photo 023)
# door centre: photo 003 (Italian) 1.88, photo 002 (JMSDF) 2.02 -> weighted
# to the JMSDF photograph (verification round 2)
DOOR = dict(f=-0.32, z=1.95, w=0.92, h=1.02, t=0.035)      # both sides [photo 003/026/002]
DOOR_VENT_R = 0.17
EYES_F = (-0.32, -1.08)       # lifting eyes above the seam, both sides [photo 003/026/002]
EYES_DZ = 0.12
FRONT_EYES = dict(s=1.30, z=3.25)                            # (est., photo 018)
VENT = dict(f=-1.20, s=0.70, r=0.22, h=0.17)   # top vent cap [sketch plan -1.06, photo 026 -1.33;
                                               # the sketch side view's small box is this cap]
LADDER = dict(s=0.82, w=0.36, standoff=0.10, pitch=0.30, z0=0.88, f_top=0.90)   # [sketch, photo 018]
STEP = dict(f=-0.32, w=0.36, z0=0.30, z1=1.18, rungs=(0.52, 0.76, 1.00))      # [photo 003/027]

# ---------------------------------------------------------------------------
# training base: fixed ring with gussets, rotating drum
# ---------------------------------------------------------------------------
BASE = dict(r=2.02, z1=0.28, flange_r=2.20, flange_z=(0.28, 0.32), n_gusset=32,
            gusset_r1=2.44, gusset_t=0.03, gusset_tip=0.07)  # [photo 023/012]
DRUM = dict(r=2.18, z0=0.32, z1=1.25, rib_z=0.47, rib_h=0.05, rib_out=0.025)

# ---------------------------------------------------------------------------
# gun: barrel, collar, muzzle brake, cradle
# ---------------------------------------------------------------------------
BARREL_R_ROOT = 0.122         # [photo 024] OD 0.24 at the shield
BARREL_R_MUZZLE = 0.108       # OD ~0.215 behind the collar
COLLAR = dict(l=0.18, r=0.140)
BRAKE = dict(l=0.60, r=0.142, rows=4, ports=7, port_w=0.07, port_h=0.018, rim=0.012)
SLEEVE = dict(f0=0.9, f1=2.35, r=0.150)      # thicker root part at the shield (est.)
CRADLE = dict(f0=-0.60, f1=1.70, w=0.62, h=0.60, dz=-0.04)

# ---------------------------------------------------------------------------
# colours (sRGB 0-255) and finish
# ---------------------------------------------------------------------------
PAINT = {
    "gray": (0x84, 0x85, 0x84),      # JMSDF ship grey, overcast light [photo 027/024/023]
    "brake": (0x1F, 0x25, 0x2D),     # muzzle brake [photo 024/002/011]
    "dark": (0x2A, 0x2D, 0x30),      # slot interior, cradle [photo 018/015]
    "base_dark": (0x3A, 0x3C, 0x3E), # shadowed ring inside the gussets
}
ROUGH_GRP = 0.35
ROUGH_STEEL = 0.45


def rad(d):
    return math.radians(d)
