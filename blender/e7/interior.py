"""E723 interior: ordinary-class saloon (10 rows of 3+2 reclining seats at
1,040 mm pitch, one window per row), luggage racks, arched ceiling with
indirect light strips, partitions with automatic glass doors, front and
rear vestibules, toilet / washroom block at the gangway end, and the
driver's cab (raised floor, console with monitors, master controller,
driver's seat, crew passage door)."""
import math
import bpy
import numpy as np

from lib import bl, parts
from lib.parts import hsr_seat as SEAT
from e7 import body
from e7 import geom as G
from e7 import spec as S

INSET = 0.055                       # inner wall surface (shell wall + lining)
X_SALOON = (S.VEST_R[1], 3.95)      # saloon between the partitions
X_TOILET = -9.05                    # front wall of the toilet block
X_CAB = 5.30                        # cab bulkhead
Z_CAB = 1.57                        # cab floor (crew door sill)
CEIL_Z = 3.28


def inner_poly(x, inset=INSET, z_min=S.ZF):
    """Closed (y, z) polygon of the inner section at x, clipped at z_min."""
    a, _ = G.section(x)
    a = G.offset_section(a, inset)
    keep = [tuple(p) for p in a if p[1] >= z_min]
    # intersection with z = z_min
    for p, q in zip(a[:-1], a[1:]):
        if (p[1] - z_min) * (q[1] - z_min) < 0:
            t = (p[1] - z_min) / (p[1] - q[1])
            keep.append((p[0] + t * (q[0] - p[0]), z_min))
            break
    keep.append((0.0, z_min))
    half = keep
    full = half + [(-y, z) for y, z in half[::-1] if y > 1e-6]
    # drop duplicates
    out = []
    for p in full:
        if not out or abs(p[0] - out[-1][0]) + abs(p[1] - out[-1][1]) > 1e-5:
            out.append(p)
    return out


def half_width(x, z, inset=INSET):
    a, _ = G.section(x)
    a = G.offset_section(a, inset)
    ys = [p[0] for p in a if abs(p[1] - z) < 0.06]
    return max(ys) if ys else 1.5


def partition(C, M, x, door_w=0.80, door_h=1.95, z_min=S.ZF, t=0.05, mat="partition", name="partition",
              door_y=0.0):
    """Wall across the car at x (thickness t towards -X) with a door hole."""
    wall = bl.prism(name, C, inner_poly(x, INSET + 0.004, z_min), "YZ", x - t, x, M[mat], smooth=0)
    if door_w > 0:
        cut = bl.box("cut", C, (t + 0.2, door_w, door_h), (x - t / 2, door_y, z_min + door_h / 2), M[mat])
        bl.boolean(wall, [cut], "DIFFERENCE")
    return wall


def glass_door(C, M, x, w=0.80, h=1.95, z0=S.ZF, name="autodoor", y=0.0):
    """Automatic sliding door: stainless frame around a tall glass pane."""
    fr = bl.ring_prism(f"{name}_frame", C, bl.rrect(w - 0.01, h - 0.005, 0.01, 2, y, z0 + h / 2),
                       bl.rrect(w - 0.12, h - 0.20, 0.01, 2, y, z0 + h / 2 + 0.03), "YZ", x - 0.03, x - 0.01,
                       M["stainless"])
    gl = bl.box(f"{name}_glass", C, (0.008, w - 0.12, h - 0.20), (x - 0.02, y, z0 + h / 2 + 0.03), M["glass_door"])
    return [fr, gl]


# ---------------------------------------------------------------------------
# saloon
# ---------------------------------------------------------------------------

def floors(car):
    M, C = car.M, car.coll("interior")
    x0, x1 = X_SALOON
    hw = half_width(0.0, S.ZF + 0.03) + 0.01
    pcs = [bl.box("carpet", C, (x1 - x0, 2 * hw, 0.03), ((x0 + x1) / 2, 0.0, S.ZF - 0.015), M["floor"]),
           bl.box("vest_f", C, (X_CAB - x1, 2 * hw, 0.03), ((X_CAB + x1) / 2, 0.0, S.ZF - 0.015), M["floor_vest"]),
           bl.box("vest_r", C, (x0 - (S.X_END + 0.05), 2 * hw, 0.03), ((x0 + S.X_END + 0.05) / 2, 0.0, S.ZF - 0.015),
                  M["floor_vest"])]
    org = (0.0, 0.0, S.ZF)
    ml = parts.localize(pcs, org)
    car.part("Floor", pcs, "interior", ml, kind="E7_Floor")


def seats(car):
    M, C = car.M, car.coll("interior")
    hw = half_width(0.0, S.ZF + 0.6)
    srcs = {}
    for i, xw in enumerate(S.window_xs()):
        xc = xw - 0.06
        for n, side, sd in ((2, 1, "L"), (3, -1, "R")):
            w = n * 0.44 + (n + 1) * 0.05
            yc = side * (hw - 0.03 - w / 2)
            ml = parts.at((xc, yc, S.ZF))
            key = f"SeatBlock{n}"
            name = f"Seat_Row{i + 1:02d}{'DE' if n == 2 else 'ABC'}"
            if key not in srcs:
                pcs = SEAT.seat_block(C, M, n=n, wall_side=side)
                srcs[key] = car.part(name, pcs, "interior", ml, kind=f"E7_{key}", row=i + 1)
            else:
                car.copy(srcs[key], name, ml, row=i + 1)


def racks_and_ceiling(car):
    M, C = car.M, car.coll("interior")
    x0, x1 = X_SALOON
    L = x1 - x0 - 0.10
    zr = 2.97
    yw = half_width(0.0, zr)
    src = None
    for side, sd in ((1, "L"), (-1, "R")):
        if src is None:
            pcs = SEAT.luggage_rack(C, M, L, 0.36)
            src = car.part(f"LuggageRack_{sd}", pcs, "interior", parts.at(((x0 + x1) / 2, yw, zr)),
                           kind="E7_LuggageRack")
        else:
            car.copy(src, f"LuggageRack_{sd}", parts.at(((x0 + x1) / 2, -yw, zr), 180))
    # arched ceiling panel between the racks, light strips along its edges
    ys = np.linspace(-1.18, 1.18, 25)
    top = [(y, CEIL_Z + 0.16 * (1 - (y / 1.18) ** 2)) for y in ys]
    prof = top + [(y, z - 0.02) for y, z in top[::-1]]
    ceil = bl.prism("ceiling", C, prof, "YZ", x0 + 0.02, x1 - 0.02, M["ceiling"], smooth=30)
    pcs = [ceil]
    for s in (1, -1):
        pcs.append(bl.box("lightstrip", C, (x1 - x0 - 0.1, 0.06, 0.012), ((x0 + x1) / 2, s * 1.21, CEIL_Z - 0.03),
                          M["light_cover"]))
        # wall panel between rack and ceiling (indirect light cove)
        pcs.append(bl.box("cove", C, (x1 - x0 - 0.04, 0.02, 0.22), ((x0 + x1) / 2, s * 1.26, CEIL_Z + 0.04),
                          M["ceiling"]))
    # air outlets / speakers along the centre
    for k in range(10):
        xv = S.window_xs()[k] + 0.52
        pcs.append(bl.box(f"vent{k}", C, (0.30, 0.10, 0.01), (xv, 0.0, CEIL_Z + 0.155), M["black_plastic"],
                          bevel=0.003))
    org = ((x0 + x1) / 2, 0.0, CEIL_Z)
    ml = parts.localize(pcs, org)
    car.part("Ceiling", pcs, "interior", ml, kind="E7_Ceiling")


def partitions(car):
    M, C = car.M, car.coll("interior")
    specs = [("Partition_SaloonFront", X_SALOON[1] + 0.05, 0.80, "wood"),
             ("Partition_SaloonRear", X_SALOON[0], 0.80, "wood"),
             ("Partition_Toilet", X_TOILET, 0.90, "partition")]
    for nm, x, dw, mat in specs:
        w = partition(C, M, x, dw, 1.95, mat=mat)
        pcs = [w]
        if nm.startswith("Partition_Saloon"):
            pcs += glass_door(C, M, x - 0.005, 0.80)
            # LED information display over the door, on the saloon side
            xl = x - 0.06 if "Front" in nm else x + 0.01
            pcs.append(bl.box("info_led", C, (0.02, 0.70, 0.12), (xl, 0.0, S.ZF + 2.04), M["black_plastic"],
                              bevel=0.004))
        org = (x, 0.0, S.ZF)
        ml = parts.localize(pcs, org)
        car.part(nm, pcs, "interior", ml, kind=f"E7_{nm}")
    # toilet / washroom block: two closed rooms either side of the corridor
    x0, x1 = S.X_END + 0.07, X_TOILET - 0.05
    hw = half_width(-10.0, S.ZF + 1.0)
    pcs = []
    for s in (1, -1):
        ya, yb = 0.48, hw - 0.02
        pcs.append(bl.box(f"room_wall{s}", C, (x1 - x0, 0.04, 2.05), ((x0 + x1) / 2, s * ya, S.ZF + 1.025),
                          M["partition"], bevel=0.004))
        pcs.append(bl.box(f"room_door{s}", C, (0.70, 0.012, 1.90), ((x0 + x1) / 2 + 0.3, s * (ya + 0.026),
                                                                  S.ZF + 0.97), M["cab_panel"], bevel=0.004))
        pcs.append(bl.box(f"room_roof{s}", C, (x1 - x0, yb - ya, 0.03), ((x0 + x1) / 2, s * (ya + yb) / 2,
                                                                       S.ZF + 2.05), M["partition"]))
    org = ((x0 + x1) / 2, 0.0, S.ZF)
    ml = parts.localize(pcs, org)
    car.part("ToiletBlock", pcs, "interior", ml, kind="E7_ToiletBlock")


# ---------------------------------------------------------------------------
# driver's cab
# ---------------------------------------------------------------------------

def cab(car):
    M, C = car.M, car.coll("interior")
    pcs = []
    # bulkhead with the crew passage door (to the front vestibule)
    pcs.append(partition(C, M, X_CAB, 0.62, 1.90, mat="cab_panel", name="cab_wall", door_y=-0.8))
    pcs.append(bl.box("cab_door", C, (0.03, 0.60, 1.88), (X_CAB - 0.04, -0.8, S.ZF + 0.94), M["cab_panel"],
                      bevel=0.005))
    # raised floor
    xf0, xf1 = X_CAB, 10.35
    hw = half_width(7.5, Z_CAB + 0.05) - 0.01
    pcs.append(bl.box("cab_floor", C, (xf1 - xf0, 2 * hw, Z_CAB - S.ZF), ((xf0 + xf1) / 2, 0.0, (Z_CAB + S.ZF) / 2),
                      M["floor_vest"]))
    # console: flat desk top with the handles, an instrument panel rising
    # at 55 deg towards the driver (top kept under the sight line to the
    # lowest point of the windscreen), knee recess with a footrest
    xd0, xd1 = 9.00, 10.25
    pb, pt = (9.48, Z_CAB + 0.79), (9.64, Z_CAB + 1.02)       # panel face, bottom and top edge
    dprof = [(xd0, Z_CAB), (xd1, Z_CAB), (xd1, Z_CAB + 0.55), (pt[0] + 0.08, pt[1]), pt, pb,
             (xd0, Z_CAB + 0.78)]
    desk = bl.prism("desk", C, dprof, "XZ", -0.95, 0.95, M["cab_desk"], bevel=0.01, smooth=0)
    knee = bl.box_minmax("knee", C, (xd0 - 0.1, -0.42, Z_CAB - 0.1), (xd0 + 0.34, 0.42, Z_CAB + 0.62))
    bl.boolean(desk, [knee], "DIFFERENCE")
    pcs.append(desk)
    foot = bl.box("footrest", C, (0.16, 0.80, 0.02), (xd0 + 0.24, 0.0, Z_CAB + 0.12), M["floor_vest"], bevel=0.004)
    foot.data.transform(_rot_y_about(math.radians(-30.0), (xd0 + 0.24, 0.0, Z_CAB + 0.12)))
    pcs.append(foot)
    ang = math.atan2(pt[1] - pb[1], pt[0] - pb[0])
    du = ((pt[0] - pb[0]) / math.hypot(pt[0] - pb[0], pt[1] - pb[1]),
          (pt[1] - pb[1]) / math.hypot(pt[0] - pb[0], pt[1] - pb[1]))
    nrm = (-du[1], du[0])                                     # panel normal, towards the driver
    mx, mz = (pb[0] + pt[0]) / 2, (pb[1] + pt[1]) / 2

    def on_panel(o, y, off, along=0.0):
        c = (mx + du[0] * along + nrm[0] * off, y, mz + du[1] * along + nrm[1] * off)
        o.data.transform(parts.at(c))
        o.data.transform(_rot_y_about(-ang, c))
        pcs.append(o)

    # three monitors (left: train information, centre: speed / ATC, right: diagnostics)
    for k, y in enumerate((-0.40, 0.0, 0.40)):
        on_panel(bl.box(f"bezel{k}", C, (0.23, 0.36, 0.03), (0, 0, 0), M["instrument"], bevel=0.005), y, 0.0)
        on_panel(bl.box(f"monitor{k}", C, (0.19, 0.31, 0.004), (0, 0, 0), M["monitor"]), y, 0.0155)
    # brake cylinder / air pressure gauges on the panel flanks
    for k, y in enumerate((-0.72, 0.72)):
        on_panel(bl.cyl(f"gaugeRing{k}", C, 0.068, 0.03, (0, 0, 0), "Z", 32, M["instrument"]), y, 0.0)
        on_panel(bl.cyl(f"gauge{k}", C, 0.058, 0.004, (0, 0, 0), "Z", 32, M["gauge"]), y, 0.0155)
    # master controller (left hand) and brake handle (right hand) on the desk top
    zt = Z_CAB + 0.78
    for nm, y in (("power", -0.30), ("brake", 0.30)):
        pcs.append(bl.box(f"{nm}_base", C, (0.22, 0.13, 0.05), (xd0 + 0.14, y, zt + 0.025), M["instrument"],
                          bevel=0.008))
        pcs.append(bl.box(f"{nm}_slot", C, (0.16, 0.02, 0.004), (xd0 + 0.14, y, zt + 0.051), M["black_plastic"]))
        pcs.append(bl.cyl(f"{nm}_lever", C, 0.012, 0.14, (xd0 + 0.12, y, zt + 0.12), "Z", 12, M["chrome"]))
        pcs.append(bl.box(f"{nm}_grip", C, (0.035, 0.13, 0.035), (xd0 + 0.12, y, zt + 0.20), M["black_plastic"],
                          bevel=0.012))
    for k in range(8):
        pcs.append(bl.cyl(f"btn{k}", C, 0.012, 0.012, (pb[0] - 0.07, -0.86 + 0.05 * k, zt + 0.006), "Z", 12,
                          M["button_green"] if k % 3 else M["button_red"]))
        pcs.append(bl.cyl(f"btnR{k}", C, 0.012, 0.012, (pb[0] - 0.07, 0.51 + 0.05 * k, zt + 0.006), "Z", 12,
                          M["button_green"] if k % 4 else M["button_red"]))
    # driver's seat
    seat = SEAT.seat_block(C, M, n=1, seat_w=0.50, arm_w=0.06, depth=0.50, cushion_z=0.50, back_top=1.25,
                           recline_deg=8.0, tray=False, name="cabseat")
    for o in seat:
        if o.data.materials and o.data.materials[0] == M["moquette"]:
            bl.set_material(o, M["cab_seat"])
        o.data.transform(parts.at((8.45, 0.0, Z_CAB)))
        pcs.append(o)
    # side consoles and the dark ceiling liner
    for s in (1, -1):
        pcs.append(bl.box(f"sidecon{s}", C, (1.6, 0.30, 0.70), (8.6, s * (hw - 0.17), Z_CAB + 0.35), M["cab_panel"],
                          bevel=0.01))
    # keep the cab furniture inside the narrowing nose
    cav = body.inner_solid(C, None, "cab_clip", wall=INSET + 0.005)
    for o in pcs:
        if o.name.startswith(("cab_floor", "desk", "sidecon")):
            bl.boolean(o, [cav], "INTERSECT", keep=True)
    bpy.data.objects.remove(cav)
    org = (X_CAB, 0.0, Z_CAB)
    ml = parts.localize(pcs, org)
    car.part("Cab", pcs, "interior", ml, kind="E7_Cab")


def _rot_y_about(a, c):
    from mathutils import Matrix, Vector
    return Matrix.Translation(Vector(c)) @ Matrix.Rotation(a, 4, "Y") @ Matrix.Translation(-Vector(c))


def build(car):
    floors(car)
    seats(car)
    racks_and_ceiling(car)
    partitions(car)
    cab(car)
