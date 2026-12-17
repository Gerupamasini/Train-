"""Dimensions, outlines, positions and colours of the Mk 45 5-inch gun mount,
Mod 4 (JMSDF) and Mod 2 (USN Arleigh Burke Flight I/II).

Sources and how each number was read are in models/mk45/REFERENCES.md
(D1 = BAE/NavWeaps install drawing of the Mod 4, D2 = the Mod 0-2 drawing,
J*/USN photos).  Values in the tables are millimetres; mm() converts.

Frame (Blender, metres):
  origin = training axis on the stand mounting surface
  +X = forward (the barrel at train 0), +Y = port (left), +Z = up
"""

MM = 0.001


def mm(*v):
    return tuple(x * MM for x in v) if len(v) > 1 else v[0] * MM


# ---------------------------------------------------------------------------
# common (fact: D1/D2/D3)
# ---------------------------------------------------------------------------
ELEV_Z = 2159.0              # stand mounting surface -> elevating axis (85 in), both mods
BORE = 127.0                 # calibre
ELEV_RANGE = (-15.0, 65.0)   # degrees
TRAIN_RANGE = (-170.0, 170.0)

# ---------------------------------------------------------------------------
# Mod 4 gunhouse (D1 side/plan/front views, 13.9 mm/px; see REFERENCES.md 3.4)
# Named vertices of the faceted shield, port half (Y >= 0); mirrored to
# starboard.  'measured' = read from the drawing, 'derived' = put on a facet
# plane fixed by measured points.
# ---------------------------------------------------------------------------
M4 = {
    "height": 3225.8,            # fact (127.000 in)
    "width": 3124.2,             # fact (123.000 in)
    "rear": -2372.36,            # fact (93.400 in)
    "front": 1650.03,            # fact (64.962 in)
    "muzzle": 7645.40,           # fact (301.000 in), training axis -> muzzle
    "shield_bottom": 417.0,      # measured (side + front view)
}

M4_PTS = {
    # bottom edge, z = 417
    "b_front": (1650.0, 765.0, 417.0),      # front lower face / front chamfer (plan 744-758, front view 778)
    "b_fside": (848.0, 1562.1, 417.0),      # front chamfer / side (plan, width 3124.2)
    "b_rside": (-1715.0, 1562.1, 417.0),    # side / rear chamfer (plan -1724, side -1703)
    "b_rear": (-1952.0, 1375.0, 417.0),     # rear chamfer / rear lower face (side -1952; plan 1355-1369; plane 1394)
    # rear face kink, z = 2155 (side view); half width from R 2450.96 (fact)
    "k_rear": (-2372.36, 616.0, 2155.0),
    # roof
    "t_rear": (-2118.0, 500.0, 3225.8),     # roof / rear upper face corner (plan 495-524)
    "t_mid": (-480.0, 500.0, 3225.8),       # end of the flat roof (side view: roof slopes down from here)
    "t_slot": (-334.0, 368.0, 3225.8),      # rear corner of the gun-port slot in the roof (plan)
    "t_front": (650.0, 368.0, 3085.0),      # roof front at the slot (side view 662/3100)
    # side / roof-chamfer edge, horizontal at z = 3060 (side 3054, front 3058-3086)
    "s_rear": (-1515.0, 975.0, 3060.0),
    "s_front": (590.0, 975.0, 3060.0),
    # front: lower face (16.8 deg) meets the two upper faces and the chamfer
    "f_mid": (1404.0, 727.0, 1231.0),       # front view bend; on the lower-face plane
    "f_slot": (1320.0, 368.0, 1510.0),      # bottom front corner of the gun port (front view z 1482-1510)
}
M4_SLOT_HALF = 368.0        # gun port half width (front view 737 wide; plan 368)
M4_SLOT_FLOOR = 1510.0
M4_SLOT_BACK = -334.0       # back wall of the gun port (plan)

# doors and fittings (side view rectangle, photos J1/J3/J4, seaforces)
# door: x and top from D1; bottom from photos (J1 and seaforces -034 both show
# ~90-100 mm from the door to the shield bottom, the sketch D1 shows 188 mm)
M4_DOOR = {"x0": -589.0, "x1": 418.0, "z0": 515.0, "z1": 2029.0}   # on both side faces (USN); JMSDF starboard confirmed
# louver door: size from photos (J1 and DVIDS 1814239 give 874-955 mm wide
# against the front face; the sketch D1 draws 820 mm), 2 slots
M4_LOUVER = {"half": 442.0, "z0": 525.0, "z1": 1310.0}

# training base under the shield (D1 side + front view, photos)
M4_BASE = {
    "ring_r": 1258.0, "ring_z": (0.0, 140.0),          # fixed stand ring (roller path)
    "skirt_r": (1265.0, 1440.0), "skirt_z": (140.0, 417.0),   # rotating carriage skirt, cone
    "ribs": 16,
}

# barrel Mk 36 5"/62 (D1 side view and fact)
M4_GUN = {
    "length": 7874.0,              # fact (310 in)
    "breech_x": -228.6,            # muzzle 7645.4 - 7874
    # gun-port shield (drum about the trunnion axis), J1 with the fitted
    # camera: the bolted arcs either side fit R 950 (top of arc v 125 px,
    # R 950 -> 122, R 850 -> 135); the darker middle between them tops out
    # at v 130-134 (R 860-880) and the fan fitting on the cradle (centre
    # v 207, top v 185, centred in the front view, asahi) must sit behind
    # x 650-750, so the middle is recessed: R 850 between bands of R 950.
    # A dark circular opening round the cradle: lower edge at v 315 ->
    # r 450 about the bore axis.  (Photo estimates, +-75 mm.)
    "port_shield": {"R": 950.0, "Rc": 850.0, "band": 60.0, "r_open": 450.0, "x_back": 560.0,
                    "flange_r": 290.0},
    # fan-shaped fitting on top of the cradle (J1/J4/asahi): housing with a
    # rounded top and five ribs on its front face, a lug on top
    "fitting": {"x0": 620.0, "x1": 760.0, "z": 2500.0, "w": 300.0, "h": 320.0},
    "cradle": {"r": 174.0, "x0": 250.0, "x1": 1704.0},
    "sleeve": {"r": 144.0, "x0": 1704.0, "x1": 2399.0, "collar_r": 158.0, "collar_w": 60.0},
    # outer radius along X (taper), measured +-7 mm
    "tube": [(2399.0, 123.0), (3200.0, 116.0), (5000.0, 101.0), (7580.0, 88.0)],
    "muzzle": {"x0": 7580.0, "r": 92.0},
    # fabric boot: ends read from J1 with the fitted camera (rings projected
    # every 250 mm: starts 1,350-1,500, ends 2,330-2,450); crumpled, not
    # pleated (J1/J4), so "crumple" is the amplitude of irregular folds (mm)
    "boot": {"x0": 1400.0, "x1": 2400.0, "r0": 200.0, "r1": 152.0, "crumple": 14.0},
    # square end plates either side of the cradle front, 4 bolts and a round
    # boss (J1/J4 starboard, asahi port side).  Position from J1 with the
    # fitted camera (plate seen at u 391-420, v 246-279 px; the model plate
    # projects to 392-418, 246.6-277.7); depth along the line of sight is
    # set by J4, where the plate sits where the boot starts.
    "end_plate": {"x": 1260.0, "y": 290.0, "w": 220.0, "h": 240.0, "t": 30.0, "boss_r": 50.0},
}

# ---------------------------------------------------------------------------
# Mod 2 gunhouse (D2, 18.17 mm/px; REFERENCES.md 3.5).  Rounded "helmet": lofted
# from horizontal sections fitted to the side, front and plan views.
# ---------------------------------------------------------------------------
M2 = {
    "height": 3161.44,           # fact (124.466 in)
    "rear_r": 2383.46,           # fact, swept radius of the rear corners
    "muzzle": 6629.4,            # fact (261 in)
    "shield_bottom": 411.0,      # measured
    "roof_x": (-2028.0, 182.0),  # flat roof, measured
}
# side view outline (X, Z): rear edge bottom -> top, front edge bottom -> top
M2_REAR = [(-1499.0, 411.0), (-1613.0, 501.0), (-1817.0, 729.0), (-2044.0, 1047.0), (-2226.0, 1455.0),
           (-2294.0, 1864.0), (-2317.0, 2273.0), (-2294.0, 2546.0), (-2226.0, 2910.0), (-2140.0, 3080.0),
           (-2028.0, 3161.44)]
M2_FRONT = [(1567.0, 411.0), (1567.0, 765.0), (1544.0, 910.0), (1408.0, 1183.0), (1272.0, 1455.0),
            (1181.0, 1683.0), (1090.0, 2001.0), (1022.0, 2410.0), (909.0, 2683.0), (727.0, 2910.0),
            (460.0, 3080.0), (182.0, 3161.44)]
# front view: half width at height (max over X), z in mm
M2_HALF = [(411.0, 1525.0), (482.0, 1523.0), (900.0, 1446.0), (1495.0, 1354.0), (2089.0, 1220.0),
           (2686.0, 1042.0), (2982.0, 834.0), (3102.0, 656.0), (3161.44, 520.0)]
# plan view envelope (X, half width) of the sides, rear corner -> widest
# point; forward of the widest point the nose is a superellipse that closes
# at the front edge of the side view (M2_NOSE).  Rear corners rounded by a
# quarter ellipse (M2_REAR_CORNER: along X, along Y).
M2_PLAN_SIDE = [(-2241.0, 1014.0), (-1514.0, 1317.0), (-909.0, 1437.0), (-303.0, 1528.0), (303.0, 1546.0)]
M2_NOSE = {"length": 1264.0, "n": 2.2}       # plan nose: widest point (X 303) -> nose (X 1567)
M2_REAR_CORNER = (110.0, 200.0)
M2_SLOT_HALF = 315.0          # gun slot (front view 625-630 wide)
M2_SLOT_Z0 = 1673.0           # slot bottom on the front (front view)
M2_SLOT_BACK = -270.0         # slot end on the roof (plan)
M2_DOOR = {"x0": -363.0, "x1": 909.0, "z0": 570.0, "z1": 1910.0, "r": 110.0}
M2_FRONT_DOOR = {"half": 506.0, "z0": 423.0, "z1": 1405.0}

M2_BASE = {
    "ring_r": 1230.0, "ring_z": (0.0, 140.0),
    "skirt_r": (1235.0, 1390.0), "skirt_z": (140.0, 411.0),
    "ribs": 16,
}

# barrel Mk 19 5"/54 (fact: 270 in; diameters from photos/drawing, +-10 mm)
M2_GUN = {
    "length": 6858.0,
    "breech_x": -228.6,
    "port_shield": {"x": 280.0, "r_out": 420.0, "r_in": 150.0, "t": 90.0},
    "cradle": {"r": 172.0, "x0": 250.0, "x1": 1300.0},
    "sleeve": {"r": 150.0, "x0": 1300.0, "x1": 1750.0, "collar_r": 160.0, "collar_w": 50.0},
    "tube": [(1750.0, 135.0), (2600.0, 126.0), (4500.0, 110.0), (6570.0, 97.0)],
    "muzzle": {"x0": 6570.0, "r": 100.0},
    "boot": {"x0": 1000.0, "x1": 1690.0, "r0": 205.0, "r1": 168.0, "crumple": 0.0},  # rubber, smooth
}

# ---------------------------------------------------------------------------
# colours (sRGB 0-255) and roughness (REFERENCES.md 4)
# ---------------------------------------------------------------------------
PAINT = {
    "jmsdf_n5": (121, 121, 121),        # Munsell N5 semi-gloss (MSDF spec)
    "haze_gray": (132, 138, 140),       # FS 26270 haze gray
    # barrel (JMSDF): J1 under overcast, barrel / side face against the same
    # ratio in a render from the fitted camera: x1.21 (R, G) in linear light
    # -> a lighter gray than N5 (photo estimate, +-10 %)
    "barrel_jmsdf": (132, 132, 132),
    "slot_dark": (60, 63, 67),          # gun port floor and back (#3C3F43)
    # fabric boot: J1, same comparison: x1.41 of the first estimate
    # (104, 101, 96), the hue from boot / barrel ratios R 0.69 G 0.65 B 0.61
    # -> light warm gray canvas.  (#515254 read before was a fold shadow.)
    "boot_jmsdf": (123, 119, 113),
    "boot_usn": (24, 24, 26),           # black rubber boot
    "gap": (20, 21, 23),                # door seams, louver slots
    "tampion_face": (22, 34, 70),       # JMSDF tampion: navy face
    "tampion_gold": (196, 160, 70),     # gold emblem / rim
    "bore": (12, 12, 12),
}
# The carriage and stand under the gunhouse are painted like the shield: in
# J1 (overcast) the shadowed skirt is 0.16-0.22 of the side face in linear
# light; a render with the shield paint gives 0.18-0.20, with near-black
# 0.03-0.04.  USN -034 (low sun) also shows a gray stand.  (Asahi and J3/J4
# look darker there; shadow under the overhang, or ships differ.)
ROUGH = {"paint": 0.45, "base": 0.55, "boot_fabric": 0.9, "boot_rubber": 0.7}

VARIANTS = {
    "mod4": {"mod": "mod4", "paint": "jmsdf_n5", "barrel": "barrel_jmsdf", "base": "jmsdf_n5",
             "boot": "boot_jmsdf", "tampion": True},
    "mod2": {"mod": "mod2", "paint": "haze_gray", "barrel": "haze_gray", "base": "haze_gray",
             "boot": "boot_usn", "tampion": False},
}
