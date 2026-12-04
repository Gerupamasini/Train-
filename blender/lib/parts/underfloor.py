"""Underfloor equipment.

Local frame: origin at the hanging point, top centre of the part on the
underside of the body (z = 0 is the underframe bottom), +X along the car,
+Z up.  Side-facing parts (equipment box lids, radiator grilles, fuel
fillers) face +Y; turn them 180 deg about Z for the -Y side."""
from lib import bl
from lib.parts import localize

ZU = 0.95   # design height used while transcribing; every builder ends at z=0


def equip_box(coll, M, length, depth, drop, gap=0.06, role="underbody", lid=True, handles=2, hangers=True,
              bevel=0.025, name="EquipBox"):
    """Hung equipment box: body `drop` deep below the underframe (top `gap`
    below it, on hanger brackets), service lid on the +Y face with handles,
    latches and a bottom hinge."""
    L2, D2 = length / 2, depth / 2
    z0, zt = -drop, -gap
    p = [bl.box_minmax(name, coll, (-L2, -D2, z0), (L2, D2, zt), M[role], bevel=bevel)]
    if lid:
        m = 0.05
        p.append(bl.box_minmax(name + "_lid", coll, (-L2 + m, D2 - 0.004, z0 + m), (L2 - m, D2 + 0.012, zt - m), M[role],
                               bevel=0.01))
        for k in range(handles):
            hx = -L2 + length * (k + 1) / (handles + 1)
            p.append(bl.box(name + "_handle", coll, (0.10, 0.025, 0.025), (hx, D2 + 0.03, (z0 + zt) / 2), M["steel_dark"],
                            bevel=0.006))
            p.append(bl.box(name + "_latch", coll, (0.04, 0.02, 0.05), (hx, D2 + 0.02, zt - m - 0.03), M["steel_dark"],
                            bevel=0.004))
        p.append(bl.cyl(name + "_hinge", coll, 0.012, length - 0.16, (0, D2 + 0.014, z0 + m + 0.01), "X", 10,
                        M["steel_dark"]))
    if hangers:
        for hx in (-L2 + 0.08, L2 - 0.08):
            for hy in (-D2 + 0.05, D2 - 0.05):
                p.append(bl.box(name + "_hanger", coll, (0.08, 0.012, gap + 0.02), (hx, hy, -gap / 2), M["steel_dark"]))
    return p


def plain_box(coll, M, length, depth, height, gap=0.02, role="underbody", bevel=0.02, name="Box"):
    """Simple closed box `height` tall hanging `gap` below the underframe."""
    return [bl.box(name, coll, (length, depth, height), (0, 0, -gap - height / 2), M[role], bevel=bevel)]


def diesel_engine(coll, M, length=1.5, n_cyl=6):
    """Horizontal in-line diesel engine (DMF11HZ-like) with turbocharger,
    exhaust manifold and mounts.  Origin: top centre of the block mounts."""
    ex0, ex1 = -length / 2, length / 2
    E, X = M["engine"], M["exhaust"]
    p = [bl.box_minmax("engine_block", coll, (ex0, -0.42, 0.42), (ex1, 0.30, 0.86), E, bevel=0.04),
         bl.box_minmax("engine_oilpan", coll, (ex0 + 0.12, -0.34, 0.30), (ex1 - 0.1, 0.20, 0.44), E, bevel=0.03)]
    pitch = (length - 0.43) / max(1, n_cyl - 1)
    for k in range(n_cyl):
        p.append(bl.box("head_cover", coll, (0.19, 0.46, 0.06), (ex0 + 0.16 + k * pitch, -0.08, 0.88), E, bevel=0.015))
    for k in range(int((length - 0.16) / 0.12) + 1):
        p.append(bl.box("block_rib", coll, (0.02, 0.012, 0.30), (ex0 + 0.08 + k * 0.12, 0.305, 0.62), E))
    p += [bl.cyl("turbo", coll, 0.13, 0.18, (ex1 + 0.10, -0.30, 0.74), "Y", 24, E),
          bl.cyl("turbo_housing", coll, 0.10, 0.22, (ex1 + 0.12, -0.10, 0.74), "X", 24, X),
          bl.curve_mesh("exhaust_manifold", coll, [(ex0 + 0.1, -0.45, 0.75), (ex1 - 0.1, -0.45, 0.75),
                                                   (ex1 + 0.05, -0.38, 0.74)], 0.05, X, bezier=True),
          bl.box_minmax("engine_mount_f", coll, (ex1 - 0.05, -0.55, 0.62), (ex1 + 0.05, 0.42, ZU), M["steel_dark"]),
          bl.box_minmax("engine_mount_r", coll, (ex0 - 0.05, -0.55, 0.62), (ex0 + 0.05, 0.42, ZU), M["steel_dark"])]
    localize(p, (0, 0, ZU))
    return p


def hydraulic_transmission(coll, M):
    """Hydraulic transmission (DW14-like): torque-converter housing, gearbox,
    output flange towards -X.  Origin: gearbox front top centre line."""
    E = M["engine"]
    p = [bl.cyl("converter_housing", coll, 0.32, 0.45, (0.3, -0.06, 0.64), "X", 36, E, bevel=0.03),
         bl.box_minmax("gearbox", coll, (-0.55, -0.32, 0.40), (0.05, 0.22, 0.86), E, bevel=0.04),
         bl.cyl("output_flange", coll, 0.09, 0.08, (-0.6, -0.06, 0.52), "X", 20, M["steel_dark"])]
    localize(p, (0, 0, ZU))
    return p


def propeller_shaft(coll, M, length, r=0.05, joint_r=0.085):
    """Cardan shaft with universal joints, centre bearing and guard.
    Origin: shaft axis, mid length."""
    S = M["steel_dark"]
    return [bl.cyl("propeller_shaft", coll, r, length, (0, 0, 0), "X", 18, S),
            bl.cyl("prop_ujoint", coll, joint_r, 0.09, (-length / 2 + 0.02, 0, 0), "X", 18, S),
            bl.cyl("prop_ujoint", coll, joint_r, 0.09, (length / 2 - 0.02, 0, 0), "X", 18, S),
            bl.box("prop_bearing", coll, (0.12, 0.22, 0.18), (0, 0, 0.08), S, bevel=0.02),
            bl.box("prop_guard", coll, (length - 0.3, 0.30, 0.02), (0, 0, -0.10), S)]


def silencer(coll, M, length=1.05, r=0.21):
    """Exhaust silencer drum.  Origin: drum axis, mid length."""
    return [bl.cyl("silencer", coll, r, length, (0, 0, 0), "X", 32, M["exhaust"], bevel=0.04)]


def tube_run(coll, M, pts, r, role, name="Pipe", bezier=True):
    """Pipe / hose along points given relative to the origin."""
    return [bl.curve_mesh(name, coll, pts, r, M[role], bezier=bezier)]


def fuel_tank(coll, M, length=1.6, depth=1.08, drop=0.53, gap=0.07):
    """Rounded fuel tank on straps, filler with cap and gauge on +Y."""
    L2, D2 = length / 2, depth / 2
    s = length / 1.6
    p = [bl.box_minmax("fuel_tank", coll, (-L2, -D2, -drop), (L2, D2, -gap), M["underbody"], bevel=0.08, seg=4)]
    for fx in (-0.5 * s, 0.5 * s):
        p.append(bl.box("fuel_strap", coll, (0.06, depth + 0.04, 0.01), (fx, 0, -drop - 0.005), M["steel_dark"]))
        p.append(bl.box("fuel_strap_v", coll, (0.06, 0.012, drop - 0.05), (fx, D2 + 0.01, -(drop + 0.05) / 2),
                        M["steel_dark"]))
    p += [bl.cyl("fuel_filler", coll, 0.06, 0.10, (0, D2 + 0.04, -0.17), "Y", 20, M["steel_dark"], bevel=0.01),
          bl.cyl("fuel_cap", coll, 0.07, 0.03, (0, D2 + 0.105, -0.17), "Y", 20, M["yellow"], bevel=0.008),
          bl.box("fuel_gauge", coll, (0.14, 0.03, 0.10), (0.35 * s, D2 + 0.02, -0.33), M["black_plastic"], bevel=0.01)]
    return p


def air_tank(coll, M, length=1.25, r=0.17, hang=0.25, band_x=0.5):
    """Air reservoir on two bands; the axis is `hang` below the underframe."""
    za = -hang
    p = [bl.cyl("air_tank", coll, r, length, (0, 0, za), "X", 32, M["underbody"], bevel=0.06, bevel_seg=4)]
    for bx in (-band_x, band_x):
        p.append(bl.box("tank_band", coll, (0.05, 2 * r + 0.04, 2 * r + 0.04), (bx, 0, za), M["steel_dark"]))
        p.append(bl.box("tank_hanger", coll, (0.05, 0.03, hang - r), (bx, 0, -(hang - r) / 2), M["steel_dark"]))
    p.append(bl.cyl("drain_cock", coll, 0.02, 0.06, (0, 0, za - r - 0.02), "Z", 10, M["steel_dark"]))
    return p


def compressor(coll, M):
    """Engine-driven air-conditioning compressor with belt guard."""
    p = [bl.box_minmax("ac_compressor", coll, (0.95, 0.38, 0.50), (1.35, 0.85, 0.82), M["engine"], bevel=0.03),
         bl.curve_mesh("ac_belt_guard", coll, [(0.95, 0.42, 0.66), (0.9, 0.35, 0.70)], 0.05, M["steel_dark"])]
    localize(p, (1.15, 0.615, ZU))
    return p


def radiator(coll, M, length=1.4, depth=0.8, n_fins=24):
    """Engine radiator: case, fin grille and core on the +Y face, cooling
    fan on the inner (-Y) face."""
    rx0, rx1 = -length / 2, length / 2
    y0, y1 = -depth / 2, depth / 2
    p = [bl.box_minmax("radiator_case", coll, (rx0, y0, 0.38), (rx1, y1, ZU - 0.05), M["underbody"], bevel=0.03)]
    for k in range(n_fins):
        x = rx0 + 0.07 + k * ((length - 0.14) / max(1, n_fins - 1))
        p.append(bl.box("radiator_fin", coll, (0.012, 0.05, 0.42), (x, y1 + 0.015, 0.65), M["steel_dark"]))
    p += [bl.box_minmax("radiator_core", coll, (rx0 + 0.06, y1 - 0.01, 0.43), (rx1 - 0.06, y1 + 0.004, ZU - 0.1),
                        M["black_plastic"]),
          bl.cyl("radiator_fan", coll, 0.30, 0.10, (0, y0 - 0.05, 0.66), "Y", 36, M["steel_dark"])]
    localize(p, (0, 0, ZU))
    return p


def horn(coll, M):
    """Air horn in a small box; the bell points +X."""
    return [bl.box("horn_box", coll, (0.35, 0.30, 0.22), (0, 0, -0.15), M["underbody"], bevel=0.02),
            bl.cyl("horn", coll, 0.06, 0.30, (0.15, 0, -0.23), "X", 18, M["steel_dark"], r2=0.09)]


def underframe(coll, M, sill_len=16.0, centre_len=15.6, cross_span=7.2, cross_pitch=0.9, cross_w=2.55,
               sill_y=1.36, centre_y=0.42, bogie_x=(-5.75, 5.75), bolster_w=2.6, spring_y=0.80, spring_top=-0.02):
    """Underframe: side sills, centre sills, cross members (skipped over the
    bogies), body bolsters and air-spring upper plates.  Origin: car centre on
    the underframe bottom."""
    U = M["underbody"]
    p = []
    n = int(round(2 * cross_span / cross_pitch)) + 1
    for i in range(n):
        x = -cross_span + i * cross_pitch
        if any(abs(x - bx) < 1.6 for bx in bogie_x):
            continue
        p.append(bl.box("cross_member", coll, (0.08, cross_w, 0.13), (x, 0, -0.065), U))
    for y in (-centre_y, centre_y):
        p.append(bl.box("centre_sill", coll, (centre_len, 0.10, 0.16), (0, y, -0.08), U))
    for y in (-sill_y, sill_y):
        p.append(bl.box("side_sill", coll, (sill_len, 0.08, 0.09), (0, y, -0.045), U))
    for bx in bogie_x:
        p.append(bl.box("body_bolster", coll, (0.55, bolster_w, 0.10), (bx, 0, -0.05), U, bevel=0.01))
        for y in (-spring_y, spring_y):
            p.append(bl.cyl("airspring_upper", coll, 0.31, 0.02, (bx, y, spring_top), "Z", 32, U))
    return p


def pipe_bundle(coll, M, length, runs, clamp_xs, clamp_w=1.4, drop=0.05):
    """Pipes and conduits along the car with cross clamps.  runs:
    [(y, radius, role)]."""
    p = [bl.cyl("pipe", coll, r, length, (0, y, -drop - r), "X", 12, M[role]) for y, r, role in runs]
    p += [bl.box("pipe_clamp", coll, (0.03, clamp_w, 0.03), (x, 0.0, -0.11), M["steel_dark"]) for x in clamp_xs]
    return p
