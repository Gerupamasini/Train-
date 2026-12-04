"""Reclining, rotating passenger seat blocks (Shinkansen / limited express
type) and luggage racks.

seat_block(): n seats side by side on one pedestal.  Local frame: origin
on the floor under the middle of the block, +X the direction the seats
face, +Y to the occupant's left.  All dimensions are keyword parameters
(defaults: E7/W7 ordinary class, seat pitch 1,040 mm), so the same builder
gives 2+2 green-class seats or 3+2 ordinary seats of other cars.
"""
import math

from lib import bl


def _back_profile(depth, h0, h1, recline_deg, t_bot, t_top, lumbar=0.025, n=10):
    """Side profile (x, z) of a backrest: front surface with a lumbar bulge
    and a forward-curved head part, reclined about its bottom edge."""
    a = math.radians(recline_deg)
    front, back = [], []
    for i in range(n + 1):
        t = i / n
        z = h0 + (h1 - h0) * t
        bulge = lumbar * math.sin(math.pi * min(1.0, t / 0.55)) if t < 0.55 else 0.0
        head = 0.030 * max(0.0, (t - 0.72) / 0.28) ** 2
        thick = t_bot + (t_top - t_bot) * t
        xf = bulge + head
        front.append((xf, z))
        back.append((xf - thick, z))
    pts = front + back[::-1]
    out = []
    for x, z in pts:
        dz = z - h0
        out.append((x * math.cos(a) - dz * math.sin(a) - depth / 2, h0 + x * math.sin(a) + dz * math.cos(a)))
    return out


def seat_block(coll, M, n=3, seat_w=0.44, arm_w=0.05, depth=0.48, cushion_z=0.43, back_top=1.14,
               recline_deg=11.0, wall_side=0, tray=True, name="seat"):
    """Pieces of one seat block (see module docstring).  wall_side: +1 / -1
    puts the window-side armrest support on +Y / -Y (0: symmetric)."""
    pieces = []
    width = n * seat_w + (n + 1) * arm_w
    y0 = -width / 2
    centres = [y0 + arm_w + seat_w * (i + 0.5) + arm_w * i for i in range(n)]
    for i, yc in enumerate(centres):
        ya, yb = yc - seat_w / 2 + 0.004, yc + seat_w / 2 - 0.004
        # cushion: rounded side profile extruded across the seat
        cush = [(-depth / 2, cushion_z - 0.10), (depth / 2 - 0.02, cushion_z - 0.10), (depth / 2, cushion_z - 0.04),
                (depth / 2 - 0.03, cushion_z + 0.005), (-depth / 2 + 0.05, cushion_z - 0.01),
                (-depth / 2, cushion_z - 0.02)]
        pieces.append(bl.prism(f"{name}_cushion{i}", coll, cush, "XZ", ya, yb, M["moquette"], bevel=0.018, seg=3,
                               smooth=60))
        # backrest (moquette) and its plastic shell
        bp = _back_profile(depth, cushion_z - 0.02, back_top, recline_deg, 0.11, 0.08)
        pieces.append(bl.prism(f"{name}_back{i}", coll, bp, "XZ", ya, yb, M["moquette"], bevel=0.02, seg=3, smooth=60))
        sp = _back_profile(depth, cushion_z - 0.06, back_top + 0.015, recline_deg, 0.13, 0.10, lumbar=0.0)
        shell = [(x - 0.022, z) for x, z in sp[len(sp) // 2:]] + [(x - 0.004, z) for x, z in sp[len(sp) // 2:][::-1]]
        pieces.append(bl.prism(f"{name}_shell{i}", coll, shell, "XZ", ya - 0.002, yb + 0.002, M["seat_shell"],
                               bevel=0.006, smooth=50))
        # white headrest cover over the top of the back
        a = math.radians(recline_deg)
        hz = back_top - 0.15
        hx = -depth / 2 - (hz - cushion_z) * math.tan(a) + 0.012
        cov = bl.box(f"{name}_cover{i}", coll, (0.012, seat_w - 0.07, 0.26), (hx, yc, hz), M["seat_cover"], bevel=0.004)
        cov.rotation_euler = (0.0, -a, 0.0)
        bl.apply_modifiers(cov)
        cov.data.transform(cov.matrix_basis)
        cov.matrix_basis.identity()
        pieces.append(cov)
        if tray:
            # folding table on the back of the seat, latch and seat pocket
            tz = cushion_z + 0.36
            tx = -depth / 2 - (tz - cushion_z) * math.tan(a) - 0.12
            t = bl.box(f"{name}_tray{i}", coll, (0.016, seat_w - 0.10, 0.30), (tx - 0.008, yc, tz), M["seat_shell"],
                       bevel=0.004)
            t.data.transform(_rot_y_about(-a, (tx, yc, tz)))
            pieces.append(t)
            lt = bl.box(f"{name}_latch{i}", coll, (0.012, 0.05, 0.02), (tx - 0.02, yc, tz + 0.16), M["armrest"])
            lt.data.transform(_rot_y_about(-a, (tx, yc, tz)))
            pieces.append(lt)
            pz = cushion_z + 0.02
            px = -depth / 2 - (pz - cushion_z) * math.tan(a) - 0.14
            pk = bl.box(f"{name}_pocket{i}", coll, (0.02, seat_w - 0.12, 0.16), (px, yc, pz + 0.08), M["seat_shell"],
                        bevel=0.004)
            pieces.append(pk)
    # armrests (n + 1), the outer ones on solid side panels
    for k in range(n + 1):
        ya = y0 + k * (seat_w + arm_w)
        yc = ya + arm_w / 2
        top = bl.box(f"{name}_arm{k}", coll, (depth * 0.82, arm_w, 0.035), (0.0, yc, cushion_z + 0.22),
                     M["armrest"], bevel=0.012, seg=3)
        pieces.append(top)
        if k in (0, n):
            side = [(-depth / 2 + 0.02, cushion_z - 0.12), (depth / 2 - 0.06, cushion_z - 0.12),
                    (depth / 2 - 0.09, cushion_z + 0.20), (-depth / 2 + 0.06, cushion_z + 0.20)]
            pieces.append(bl.prism(f"{name}_side{k}", coll, side, "XZ", ya + 0.008, ya + arm_w - 0.008,
                                   M["seat_shell"], bevel=0.006, smooth=50))
        else:
            pieces.append(bl.box(f"{name}_armpost{k}", coll, (0.05, 0.03, 0.22), (-depth / 2 + 0.07, yc, cushion_z + 0.10),
                                 M["armrest"], bevel=0.008))
    # frame under the cushions, rotating pedestal, feet
    pieces.append(bl.box(f"{name}_frame", coll, (depth - 0.10, width - 0.02, 0.06), (0.0, 0.0, cushion_z - 0.13),
                         M["seat_base"], bevel=0.008))
    pieces.append(bl.cyl(f"{name}_pedestal", coll, 0.13, cushion_z - 0.16, (0.0, 0.0, (cushion_z - 0.16) / 2), "Z", 32,
                         M["seat_base"], bevel=0.01))
    pieces.append(bl.box(f"{name}_foot", coll, (0.44, min(width - 0.10, 0.90), 0.025), (0.0, 0.0, 0.0125),
                         M["seat_base"], bevel=0.006))
    if wall_side:
        yw = wall_side * (width / 2 - 0.06)
        pieces.append(bl.box(f"{name}_wallleg", coll, (0.06, 0.06, cushion_z - 0.16), (0.0, yw, (cushion_z - 0.16) / 2),
                             M["seat_base"], bevel=0.006))
    return pieces


def _rot_y_about(ang, c):
    from mathutils import Matrix, Vector
    return Matrix.Translation(Vector(c)) @ Matrix.Rotation(ang, 4, "Y") @ Matrix.Translation(-Vector(c))


def luggage_rack(coll, M, length, depth=0.36, name="rack"):
    """Shelf along the car side: brackets every ~1 m, a stainless front
    rail and a ribbed (slatted) shelf.  Origin at the wall end of the shelf
    centre, +X along the car, shelf towards +Y... reaching inboard (-Y)."""
    pieces = []
    nb = max(2, int(round(length / 1.04)) + 1)
    for i in range(nb):
        x = -length / 2 + length * i / (nb - 1)
        prof = [(0.0, 0.0), (0.0, 0.10), (-depth, 0.015), (-depth, 0.0)]
        pieces.append(bl.prism(f"{name}_bracket{i}", coll, [(y, z) for y, z in prof], "YZ", x - 0.008, x + 0.008,
                               M["rack"], smooth=0))
    nsl = 7
    for k in range(nsl):
        y = -0.03 - (depth - 0.06) * k / (nsl - 1)
        pieces.append(bl.box(f"{name}_slat{k}", coll, (length, 0.024, 0.012), (0.0, y, 0.022), M["rack"], bevel=0.003))
    pieces.append(bl.cyl(f"{name}_rail", coll, 0.012, length, (0.0, -depth, 0.03), "X", 16, M["rack"]))
    return pieces
