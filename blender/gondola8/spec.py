"""Dimensions, outlines, positions and colours of a generic 8-seat gondola
cabin for a monocable detachable gondola lift (simple, solid model).

Not a copy of one maker's product: the sizes are the usual ones of an
8-seat cabin (two benches of four facing each other, a double sliding door
on one side, a C-shaped hanger and a detachable grip).  See
models/gondola8/REFERENCES.md.

The model is solid ("中実"): every part is a closed mesh and the cabin has
no interior; the windows are opaque tinted glass on the body.

Frame (Blender, metres):
  origin = haul rope axis at the centre of the grip (the hanging point)
  +X = direction of travel, +Y = left, +Z = up
  The cabin floor (bottom of the body) is at Z = -ROPE_Z.

The tables below are written in the cabin frame (Z = 0 at the bottom of
the body); build.py moves everything down by ROPE_Z at the end.
"""

# rope axis above the bottom of the cabin
ROPE_Z = 4.15

# ---------------------------------------------------------------------------
# cabin body: horizontal sections, rounded rectangles
#   (z, A = half length along X, B = half width along Y, R = corner radius)
# Outside: 2.05 m long, 1.95 m wide, 2.25 m high.
# ---------------------------------------------------------------------------
BODY = [
    (0.000, 0.800, 0.750, 0.22),     # bottom (flat skid plate)
    (0.015, 0.880, 0.830, 0.26),
    (0.040, 0.940, 0.890, 0.28),
    (0.080, 0.975, 0.925, 0.29),
    (0.150, 0.995, 0.945, 0.30),
    (0.300, 1.010, 0.960, 0.30),
    (0.600, 1.020, 0.970, 0.30),
    (0.880, 1.025, 0.975, 0.30),     # belt line, widest
    (0.930, 1.024, 0.974, 0.30),
    (1.300, 1.005, 0.955, 0.30),
    (1.700, 0.975, 0.925, 0.30),
    (1.890, 0.958, 0.908, 0.30),     # top of the glass (glass leans in)
    (1.940, 0.952, 0.902, 0.30),
    (2.000, 0.935, 0.885, 0.31),     # roof
    (2.060, 0.905, 0.855, 0.32),
    (2.120, 0.850, 0.800, 0.33),
    (2.170, 0.770, 0.720, 0.33),
    (2.210, 0.670, 0.620, 0.32),
    (2.235, 0.550, 0.500, 0.30),
    (2.250, 0.420, 0.370, 0.26),     # flat roof top
]
HEIGHT = BODY[-1][0]

# horizontal bands of the body (z, metres)
Z = {
    "bumper": 0.090,       # dark rubber bumper below this
    "door0": 0.105,        # door bottom (seam 0.090-0.105)
    "belt": 0.880,         # black frame from here ...
    "glass0": 0.930,       # ... glass from here
    "glass1": 1.890,       # glass top, black frame above ...
    "roof": 1.940,         # ... roof from here
    "door1": 1.955,        # door top seam 1.940-1.955
}

# the double sliding door is on the right side (-Y), centred on X = 0
DOOR = {
    "half": 0.550,         # half width of the door opening (2 leaves)
    "seam": 0.012,         # width of the seams round the leaves
    "frame": 0.035,        # black frame strip round the leaf glass
    "post": 0.080,         # door post (black) beside the door in the glass band
}

# corner pillars: in the middle of each rounded corner, angle span (deg)
PILLAR_DEG = 12.0

# window recess (LOD0 only)
GLASS_INSET = {"thickness": 0.006, "depth": -0.012}
SEAM_DEPTH = -0.008

# perimeter stations (see cabin.py): straight sides as fractions u of the
# half straight length, corners as angles 0-90 from the start of the corner
CORNER_DEG = {
    "lod0": (0.0, 11.0, 22.0, 33.0, 39.0, 51.0, 57.0, 68.0, 79.0),
    "lod1": (0.0, 22.0, 39.0, 51.0, 68.0),
}
SIDE_U = {
    "lod0": (-1.0, -0.75, -0.5, -0.25, 0.0, 0.25, 0.5, 0.75),
    "lod1": (-1.0, -0.5, 0.0, 0.5),
}

# ---------------------------------------------------------------------------
# roof fittings (cabin frame)
# ---------------------------------------------------------------------------
ROOF_MOUNT = {"size": (0.46, 0.30, 0.07), "boss_r": 0.075, "boss_h": 0.09}
DOOR_DRIVE = {                       # door drive housing on the roof edge, door side
    "size": (1.10, 0.12, 0.075), "y": -0.785, "z": 2.085,
    "lever_x": 0.50, "roller_r": 0.040, "roller_w": 0.035,
}
DRIP_RAIL = {"length": 1.24, "z": 1.975, "size": (0.03, 0.018)}

# ---------------------------------------------------------------------------
# hanger: tube in the YZ plane, from the grip carriage out to the door side
# (-Y), down, and back under the rope to the roof centre (cabin frame)
# ---------------------------------------------------------------------------
HANGER = {
    "r": 0.055,
    "arm_z": ROPE_Z - 0.20,     # horizontal arm off the carriage
    "y0": -0.10,                # start inside the carriage
    "y_out": -0.60,             # vertical leg
    "r_top": 0.24,              # bend radius at the top
    "r_low": 0.30,              # the two bends above the roof
    "z_end": 2.28,              # ends inside the roof mount boss
    "z_low": 2.40,              # where the tube turns down to the roof
}

# ---------------------------------------------------------------------------
# grip and carriage (rope frame: rope axis at Y = 0, Z = 0; converted in grip.py)
# ---------------------------------------------------------------------------
ROPE = {"r": 0.026, "length": 2.40}          # 52 mm haul rope (display piece)
GRIP = {
    "jaw": {"size": (0.34, 0.09, 0.10), "c": (0.0, -0.010, -0.020)},
    "body": {"size": (0.46, 0.11, 0.13), "c": (0.0, -0.100, -0.105)},
    "carriage": {"size": (0.82, 0.08, 0.07), "c": (0.0, -0.160, -0.200)},
    "plate": {"size": (0.92, 0.15, 0.012), "c": (0.0, -0.175, -0.242)},   # friction plate
    "wheels": {"x": (-0.31, 0.31), "y": -0.235, "z": -0.135, "r": 0.075, "w": 0.050},
    "pin": {"c": (0.0, -0.160, -0.200), "r": 0.030, "len": 0.17},        # swing pivot
    "lever": {"x": 0.17, "roller_r": 0.035, "roller_w": 0.030},
}
SWING_PIVOT = GRIP["pin"]["c"]               # hanger pivot, rope frame

# ---------------------------------------------------------------------------
# colours (sRGB 0-255) and roughness
# ---------------------------------------------------------------------------
PAINT = {
    "red": (190, 28, 36),
    "blue": (22, 74, 152),
    "silver": (178, 182, 186),
    "roof": (236, 236, 232),
    "frame": (24, 25, 27),
    "glass": (20, 28, 36),
    "bumper": (40, 41, 43),
    "gap": (12, 12, 13),
    "steel": (160, 164, 167),
    "rope": (92, 92, 88),
    "rubber": (28, 28, 28),
}
ROUGH = {"paint": 0.32, "roof": 0.40, "frame": 0.50, "glass": 0.04, "bumper": 0.80,
         "gap": 0.80, "steel": 0.35, "rope": 0.55, "rubber": 0.85}

# variant -> body paint (metallic for silver)
VARIANTS = {
    "red": {"paint": "red", "metal": 0.0},
    "blue": {"paint": "blue", "metal": 0.0},
    "silver": {"paint": "silver", "metal": 0.6},
}

# ===========================================================================
# print version: 1/200, FDM with a 0.4 mm nozzle, printed upright in one
# piece (cabin bottom on the bed), no supports.
#
# At 1/200 the display model is too fine for a 0.4 mm nozzle (hanger 0.55 mm,
# rope 0.26 mm, door seams 0.06 mm, window recess 0.06 mm), so the print
# version changes these (sizes in mm on the print; pm() gives metres on the
# model):
#   - hanger tube 1.2 mm thick (3 lines), drawn with 45 deg slopes instead of
#     the horizontal runs, so nothing overhangs more than 45 deg
#   - grip and carriage as one block on a 45 deg wedge, rope as a 1.0 mm stub
#     as long as the grip (no cantilever); no wheels, levers or rollers
#   - windows recessed 0.3 mm with 45 deg walls, all round (no corner pillars)
#   - door outline as V grooves 0.5 mm wide below the windows and 0.5 mm ribs
#     between the door glass and the side glass
#   - a 0.3 mm 45 deg chamfer round the bottom (bed side, against the
#     elephant's foot) instead of the rounded bumper
# ===========================================================================
PRINT = {
    "scale": 200,
    "nozzle": 0.4,
    "rod": 1.2,              # hanger tube diameter
    "recess": 0.3,           # window recess depth (45 deg walls)
    "groove_w": 0.5,         # door groove width at the surface
    "groove_d": 0.2,         # door groove depth (45 deg walls)
    "chamfer": 0.3,          # bottom chamfer
    "rope": 1.0,             # rope stub diameter
    "overhang_deg": 45.0,    # steepest overhang allowed (from vertical)
}


def pm(mm):
    """Millimetres on the print -> metres on the model."""
    return mm * PRINT["scale"] / 1000.0


def _print_body():
    c = pm(PRINT["chamfer"])
    z1, a1, b1, r1 = next(r for r in BODY if r[0] >= 0.15)
    return [(0.0, a1 - c, b1 - c, r1 - c), (c, a1, b1, r1)] + [r for r in BODY if r[0] >= z1]


BODY_PRINT = _print_body()
Z_PRINT = {"bumper": 0.0, "groove0": pm(PRINT["chamfer"] + 0.7), "belt": Z["belt"], "glass0": Z["glass0"],
           "glass1": Z["glass1"], "roof": Z["roof"]}
DOOR_PRINT = {"half": DOOR["half"], "seam": pm(PRINT["groove_w"]), "frame": 0.0, "post": 0.0}
# corner steps wider than the window recess (no slivers where it is inset)
CORNER_DEG["print"] = (0.0, 22.5, 45.0, 67.5)
GLASS_INSET_PRINT = {"thickness": pm(PRINT["recess"]), "depth": -pm(PRINT["recess"])}
GROOVE_INSET_PRINT = {"thickness": pm(PRINT["groove_d"]), "depth": -pm(PRINT["groove_d"])}

ROOF_PRINT = {
    "mount": (0.46, 0.30, 0.10),
    "boss_r": 0.14, "boss_h": 0.10,
    "drive": (1.10, 0.20, 0.12), "drive_y": -0.74, "drive_z": 2.085,
}

# hanger: corner points (Y, Z, cabin frame) joined by fillets; every
# straight run is vertical or at 45 deg
HANGER_PRINT = {
    "r": pm(PRINT["rod"]) / 2,
    "fillet": 0.15,
    "corners": [(0.0, 2.28), (0.0, 2.50), (-0.45, 2.95), (-0.45, 3.14), (-0.07, 3.52),
                (-0.07, ROPE_Z - 0.38)],
}

# grip (rope frame): rope stub on a grip head block that narrows down to
# the hanger in a wedge (sides 40 deg from vertical); the bottom of the
# wedge is smaller than the hanger tube, so it has no face looking down
GRIP_PRINT = {
    "rope_r": pm(PRINT["rope"]) / 2, "length": 0.60,
    "y": (-0.24, 0.10),
    "sections": [(-0.55, 0.16, 0.16), (-0.30, None, None), (0.0, None, None)],   # None = full size
}
