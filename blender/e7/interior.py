"""Interior: saloon with 3+2 seating (10 rows), vestibules, driver's cab.

The layout follows photographs of the ordinary class saloon; partitions and
the cab are simplified (not measured, see REFERENCES.md)."""
import math

import numpy as np

import spec as S
from body import screen_loop
from details import box, tube
from lib import bl, parts
from mesh import Patch, Soup, inside, offset_loop, round_corners, rrect, unit
from surf import p_of_x, x_of_p

WALL = 0.100                                    # shell to inner lining
X_CAB = 7.10                                    # rear wall of the cab
X_CREW = 5.02                                   # wall between vestibule and crew room
X_SAL = (-7.93, 2.92)                           # saloon end walls
X_REAR = -9.25                                  # wall behind the rear vestibule
Z_CAB = 1.68                                    # cab floor
YW = S.W2 - WALL


def liner(sh, soup):
    """Inner lining with the window openings; normals point inwards."""
    x1 = 10.85
    ps = np.concatenate([p_of_x(np.arange(x1, 5.0, -0.12)), p_of_x(np.arange(4.9, S.X_END, -0.8)), [p_of_x(S.X_END + 0.02)]])
    ts = np.concatenate([np.linspace(0, 0.5, 14), np.linspace(0.55, 0.98, 9), np.linspace(1.02, 1.62, 6)])
    us, vs = np.interp(ps, sh.sk.p, sh._U), np.interp(ts, sh.sk.t, sh._V)
    patch = Patch(us, vs, 0.02)
    holes = []

    def cut(pt, closed=True):
        uv = sh.uv(pt)
        patch.line(uv, closed)
        holes.append(uv)
    w, h, r = S.WIN
    for x in S.windows():
        cut(sh.side(offset_loop(rrect(x - w / 2, x + w / 2, S.WIN_ZC - h / 2, S.WIN_ZC + h / 2, r, 8), 0.020)))
    w, h, r, zc = S.DOOR_WIN
    for d in (S.DOOR_F, S.DOOR_R):
        xc = 0.5 * (d[0] + d[1])
        cut(sh.side(offset_loop(rrect(xc - w / 2, xc + w / 2, zc - h / 2, zc + h / 2, r, 8), 0.016)))
    q = S.CREW_WIN
    cut(sh.side(offset_loop(rrect(*q[:4], q[4], 5), 0.016)))
    a = sh.top(screen_loop(sh))
    a[0, 1] = a[-1, 1] = 0.0
    cut(a, False)
    cut(sh.top(round_corners(np.array(S.SIDE_PANE), 0.12, 5)))
    # changes of the lining along the car and the brown skirting of the saloon
    ub = float(sh.uv(np.array([[p_of_x(6.4), 0.5]]))[0, 0])
    patch.line(np.array([(ub, vs[0]), (ub, vs[-1])]))
    zd = np.stack([p_of_x(np.arange(5.0, S.X_END, -0.8)), np.zeros(22)], 1)
    zd[:, 1] = sh.sk.t_of_z(x_of_p(zd[:, 0]), 1.475)
    patch.line(sh.uv(zd))
    vd = float(np.median(sh.uv(zd)[:, 1]))
    uv, tri = patch.triangulate()
    c = uv[tri].mean(1)
    keep = np.ones(len(c), bool)
    for p in holes:
        keep &= ~inside(p, c)
    tri, c = tri[keep], c[keep]
    pt = sh.pt(uv)
    x = x_of_p(pt[:, 0])
    off = np.where(x > 6.4, 0.050, WALL)
    P = sh.pos(pt) - sh.nor(pt) * off[:, None]
    N = -sh.nor(pt)
    m = np.where(c[:, 0] < ub, "liner_cab", np.where(c[:, 1] > vd, "floor_aisle", "liner"))
    soup.add(P[tri], N[tri], None, m)


def _inner_half(sk, x, off):
    """Half outline (y, z) of the lining at x, from the roof down."""
    j = np.arange(0, len(sk.t), 8)
    p = float(p_of_x(x))
    q = sk.pos(np.full(len(j), p), sk.t[j]) - sk.nor(np.full(len(j), p), sk.t[j]) * off
    return q[:, 1:]


def partition(sk, soup, x, z0, door=None, mat="partition", off=WALL, t=0.05, face=(1, -1)):
    """Cross wall at x with an optional door opening (half width, top)."""
    o = _inner_half(sk, x, off + 0.002)
    o = o[o[:, 1] > z0]
    o = np.vstack([o, [(np.interp(z0, _inner_half(sk, x, off)[::-1, 1], _inner_half(sk, x, off)[::-1, 0]), z0)]])
    if door:
        w, top = door
        path = np.vstack([o, [(w, z0), (w, top), (0.0, top)]])
    else:
        path = np.vstack([o, [(0.0, z0)]])
    for s in face:
        P = np.c_[np.full(len(path), x + s * t / 2), path]
        soup.polygon(P, [s, 0, 0], None, mat)
    if door:
        a = np.array([(x - t / 2, w, z0), (x - t / 2, w, top), (x - t / 2, 0.0, top)])
        soup.quads(a[:2], a[:2] + [t, 0, 0], [0, -1, 0], None, "bronze")
        soup.quads(a[1:], a[1:] + [t, 0, 0], [0, 0, -1], None, "bronze")


def rooms(sh, soup, full):
    sk = sh.sk
    # floors
    for x0, x1, z, m in ((S.X_END, X_SAL[0], S.ZF, "floor_deck"), (X_SAL[0], X_SAL[1], S.ZF, "floor_aisle"), (X_SAL[1], X_CAB, S.ZF, "floor_deck")):
        q = np.array([(x0, 0, z), (x1, 0, z), (x1, YW + 0.02, z), (x0, YW + 0.02, z)])
        soup.polygon(q, [0, 0, 1], None, m)
    ends = _inner_half(sk, 10.2, 0.05)
    yf = float(np.interp(-Z_CAB, -ends[:, 1], ends[:, 0]))
    ends7 = _inner_half(sk, X_CAB, 0.05)
    y7 = float(np.interp(-Z_CAB, -ends7[:, 1], ends7[:, 0]))
    soup.polygon(np.array([(X_CAB, 0, Z_CAB), (10.2, 0, Z_CAB), (10.2, yf, Z_CAB), (X_CAB, y7, Z_CAB)]), [0, 0, 1], None, "desk_dark")
    # walls
    partition(sk, soup, X_SAL[0], S.ZF, (0.40, 3.22))
    partition(sk, soup, X_SAL[1], S.ZF, (0.40, 3.22))
    partition(sk, soup, X_REAR, S.ZF, (0.42, 3.22))
    partition(sk, soup, X_CREW, S.ZF, None)
    partition(sk, soup, X_CAB, S.ZF, None, "liner_cab", 0.05)
    partition(sk, soup, S.X_END + 0.36, S.ZF, (0.44, 3.22))
    # corridor beside the wash rooms at the rear
    for s in (1.0,):
        q = np.array([(X_REAR, 0.42, S.ZF), (S.X_END + 0.36, 0.42, S.ZF), (S.X_END + 0.36, 0.42, 3.40), (X_REAR, 0.42, 3.40)])
        soup.polygon(q, [0, -s, 0], None, "bronze")
    # ceilings
    for x0, x1 in ((S.X_END + 0.05, X_SAL[0]), (X_SAL[1], X_CREW)):
        q = np.array([(x0, 0, 3.36), (x1, 0, 3.36), (x1, 1.38, 3.36), (x0, 1.38, 3.36)])
        soup.polygon(q, [0, 0, -1], None, "ceiling")
        n = max(1, int((x1 - x0) / 1.4))
        for i in range(n):
            xc = x0 + (x1 - x0) * (i + 0.5) / n
            box(soup, (xc, 0.0, 3.355), np.eye(3), (0.30, 0.06, 0.006), "light")
    saloon(soup)
    # sliding doors at both ends of the saloon, crew room door
    for x in X_SAL:
        for y in (-0.345, 0.345):
            box(full, (x, y, 0.5 * (S.ZF + 3.22)), np.eye(3), (0.014, 0.055, 0.5 * (3.22 - S.ZF)), "partition")
        for z0, z1 in ((S.ZF, S.ZF + 0.30), (3.10, 3.22)):
            box(full, (x, 0.0, 0.5 * (z0 + z1)), np.eye(3), (0.014, 0.29, 0.5 * (z1 - z0)), "partition")
        box(full, (x, 0.0, 0.5 * (S.ZF + 0.30 + 3.10)), np.eye(3), (0.004, 0.29, 0.5 * (3.10 - S.ZF - 0.30)), "door_glass")
        for s in (-1, 1):
            tube(full, [(x + s * 0.035, 0.335, 1.95), (x + s * 0.035, 0.335, 2.45)], 0.009, "handrail", 8)
    box(full, (X_CREW - 0.030, 0.0, 0.5 * (S.ZF + 3.15)), np.eye(3), (0.008, 0.33, 0.5 * (3.15 - S.ZF)), "bronze", 0.003)
    # end wall displays of the saloon
    for x, s in ((X_SAL[0] + 0.03, 1), (X_SAL[1] - 0.03, -1)):
        box(full, (x + s * 0.012, 0.0, 3.300), np.eye(3), (0.014, 0.42, 0.060), "desk_dark", 0.004)
        q = np.array([(x + s * 0.027, -0.38, 3.265), (x + s * 0.027, 0.38, 3.265), (x + s * 0.027, 0.38, 3.335), (x + s * 0.027, -0.38, 3.335)])
        full.polygon(q, [s, 0, 0], None, "screen")


def saloon(soup):
    """Ceiling with two light lines, coved panels and luggage racks."""
    x0, x1 = X_SAL[0] + 0.025, X_SAL[1] - 0.025
    k = np.linspace(0, 1, 9)
    cove = np.array([(0.70 + 0.56 * q, 3.425 - 0.05 * q - 0.24 * q ** 2.6) for q in k])
    prof = [("ceiling", [(0.0, 3.430), (0.30, 3.428), (0.555, 3.415)]),
            ("gap", [(0.555, 3.415), (0.560, 3.432), (0.575, 3.432)]),
            ("light", [(0.575, 3.426), (0.625, 3.422)]),
            ("trim", [(0.625, 3.416), (0.640, 3.414)]),
            ("light", [(0.640, 3.422), (0.690, 3.418)]),
            ("ceiling", list(cove)),
            ("liner", [(1.26, 3.135), (1.40, 3.02), (YW, 2.965)]),
            ("bronze", [(1.135, 2.975), (1.128, 2.955), (1.128, 2.880), (1.145, 2.862)]),
            ("rack_glass", [(1.145, 2.975), (1.40, 2.985)]),
            ("liner", [(1.145, 2.862), (1.30, 2.840), (1.46, 2.800), (YW - 0.005, 2.735)])]
    for m, pr in prof:
        a = np.array([(x0, y, z) for y, z in pr])
        c = np.array([0, 0.4 if m != "bronze" else 0.0, 2.2])
        t = np.gradient(a, axis=0)
        n = unit(np.cross(t, [1.0, 0, 0]))
        n *= np.sign(np.einsum("ij,ij->i", n, c - a))[:, None]
        soup.quads(a, a + [x1 - x0, 0, 0], n, None, m)
    # ribs on the underside of the rack
    for y in np.linspace(1.18, 1.44, 7):
        z = np.interp(y, [1.145, 1.30, 1.46], [2.862, 2.840, 2.800])
        box(soup, (0.5 * (x0 + x1), y, z - 0.002), np.eye(3), (0.5 * (x1 - x0), 0.004, 0.003), "reveal")
    # window surrounds, sill, row plates, coat hooks, heater cover
    for x in S.windows():
        w, h, r = S.WIN
        a = rrect(x - w / 2 - 0.02, x + w / 2 + 0.02, S.WIN_ZC - h / 2 - 0.02, S.WIN_ZC + h / 2 + 0.02, r + 0.03, 6)
        b = offset_loop(a, 0.042)
        y = YW - 0.006
        A = np.c_[a[:, 0], np.full(len(a), y), a[:, 1]]
        B = np.c_[b[:, 0], np.full(len(b), y + 0.012), b[:, 1]]
        soup.quads(A, B, [0, -1, 0], None, "partition", True)
        soup.quads(A, A + [0, 0.02, 0], unit(A - A.mean(0)), None, "partition", True)
        box(soup, (x, y - 0.014, S.WIN_ZC - h / 2 - 0.045), np.eye(3), (0.30, 0.022, 0.010), "partition", 0.005)
        box(soup, (x, YW - 0.012, 2.668), np.eye(3), (0.23, 0.004, 0.020), "sign_blue", 0.001)
        xj = x + S.WIN_PITCH / 2
        box(soup, (xj, YW - 0.004, 2.10), np.eye(3), (0.0025, 0.002, 0.62), "gap")
    box(soup, (0.5 * (x0 + x1), YW - 0.030, 1.400), np.eye(3), (0.5 * (x1 - x0), 0.030, 0.085), "floor_aisle", 0.012)


# ---------------------------------------------------------------------------
# seats
# ---------------------------------------------------------------------------

def _uv(ob, scale=0.30):
    """UVs by box projection onto y/z (moquette)."""
    me = ob.data
    lay = me.uv_layers.new(name="UVMap")
    for lp in me.loops:
        v = me.vertices[lp.vertex_index].co
        lay.data[lp.index].uv = ((v.y + 0.4 * v.x) / scale, (v.z + 0.4 * v.x) / scale)
    return ob


def seat_block(coll, M, n):
    """n seats side by side facing +X; origin on the floor, y = 0 at the
    wall side end, seats towards -y."""
    W, ARM = 0.455, 0.040
    p = []
    lean = math.radians(-14)
    piv = np.array([-0.16, 0.0, 0.40])

    def tilt(ob):
        from mathutils import Matrix, Vector
        m = Matrix.Translation(Vector(piv)) @ Matrix.Rotation(lean, 4, "Y") @ Matrix.Translation(-Vector(piv))
        ob.data.transform(m)
        return ob
    for i in range(n):
        yc = -(ARM + W / 2 + i * (W + ARM))
        p.append(bl.box("cushion", coll, (0.50, W - 0.006, 0.13), (0.075, yc, 0.375), M["seat_grey"], 0.045, 3, 60))
        p.append(tilt(bl.box("back_low", coll, (0.115, W - 0.006, 0.34), (-0.20, yc, 0.565), M["seat_grey"], 0.035, 3, 60)))
        top = tilt(bl.box("back_top", coll, (0.120, W - 0.004, 0.47), (-0.20, yc, 0.945), M["seat_red"], 0.045, 3, 60))
        p.append(_uv(top))
        p.append(_uv(tilt(bl.box("head", coll, (0.055, W - 0.11, 0.24), (-0.128, yc, 1.015), M["seat_red"], 0.025, 3, 60))))
        p.append(tilt(bl.box("antimacassar", coll, (0.012, 0.300, 0.265), (-0.099, yc, 1.030), M["antimacassar"], 0.005, 2, 60)))
        # back shell with the folding table and the net pocket
        p.append(tilt(bl.box("shell", coll, (0.022, W - 0.03, 0.42), (-0.268, yc, 0.61), M["seat_shell"], 0.010, 2, 50)))
        p.append(tilt(bl.box("table", coll, (0.016, 0.385, 0.235), (-0.287, yc, 0.690), M["seat_shell"], 0.007, 2, 50)))
        p.append(tilt(bl.box("pocket", coll, (0.020, 0.30, 0.13), (-0.286, yc, 0.475), M["seat_arm"], 0.008, 2, 50)))
    for i in range(n + 1):
        ya = -(ARM / 2 + i * (W + ARM))
        end = i in (0, n)
        p.append(bl.box("arm", coll, (0.42, 0.046 if end else 0.038, 0.034), (0.045, ya, 0.615), M["seat_arm"], 0.013, 3, 60))
        p.append(bl.box("armpost", coll, (0.090, 0.028, 0.24), (-0.10, ya, 0.49), M["seat_shell"], 0.010, 2, 50))
        if end:
            p.append(bl.box("side", coll, (0.34, 0.026, 0.20), (0.0, ya, 0.40), M["seat_shell"], 0.012, 2, 50))
    L = ARM + n * (W + ARM)
    ygrip = -(L - ARM - 0.075)
    p.append(tilt(bl.box("grip", coll, (0.055, 0.13, 0.045), (-0.215, ygrip, 1.195), M["seat_arm"], 0.02, 3, 60)))
    p.append(bl.box("beam", coll, (0.30, L - 0.10, 0.05), (0.03, -L / 2, 0.285), M["seat_arm"], 0.012, 2, 50))
    p.append(bl.box("leg", coll, (0.20, 0.16 if n == 2 else 0.22, 0.26), (0.03, -L / 2, 0.13), M["seat_arm"], 0.015, 2, 50))
    p.append(bl.box("foot", coll, (0.50, 0.26 if n == 2 else 0.36, 0.030), (0.03, -L / 2, 0.015), M["seat_arm"], 0.010, 2, 50))
    ob = bl.join(p, f"Seat{n}")
    ob.data.name = f"Seat{n}"
    uv = ob.data.uv_layers["UVMap"]                      # joining leaves no layer marked for rendering
    ob.data.uv_layers.active = uv
    uv.active_render = True
    return ob


def seats(coll, M):
    from mathutils import Matrix
    y0 = YW - 0.035
    out = []
    for n, side in ((3, 1), (2, -1)):
        src = seat_block(coll, M, n)
        if side < 0:                                     # 2-seat block on the right: mirror it once
            src.data.transform(Matrix.Scale(-1, 4, (0, 1, 0)))
            src.data.flip_normals()
        for i, x in enumerate(S.windows()):
            m = parts.at((x - 0.12, side * y0, S.ZF))
            if i == 0:
                src.matrix_world = m
                src.name = f"Seat{n}_{i + 1}"
                out.append(src)
            else:
                out.append(parts.instance(src, f"Seat{n}_{i + 1}", m, coll))
    return out


# ---------------------------------------------------------------------------
# cab
# ---------------------------------------------------------------------------

def cab(coll, M):
    """Driver's desk with speed display in front of the driver and two
    screens to the right, controllers, seat, rear lockers."""
    yd = 0.22                                            # driver's place, left of the centre
    B = lambda n, s, c, m, b=0.01, rot=None: bl.box(n, coll, s, c, M[m], b, 3, 50, rot)
    p = []
    z = 2.20
    p.append(bl.prism("desk", coll, [(9.42, 1.68), (9.42, 2.14), (9.36, 2.17), (9.36, 2.21), (9.62, 2.235), (9.80, 2.36), (10.30, 2.38), (10.30, 1.68)],
                      "XZ", -0.72, 0.80, M["desk"], 0.012, 2))
    p.append(bl.prism("cowl", coll, [(9.78, 2.33), (9.84, 2.455), (9.92, 2.475), (10.16, 2.415), (10.16, 2.33)], "XZ", -0.62, 0.66, M["desk_dark"], 0.012, 2))
    rot = (0.0, math.radians(38), 0.0)
    for y, w in ((yd, 0.30), (yd - 0.34, 0.30), (yd - 0.67, 0.28)):
        p.append(B("bezel", (0.022, w, 0.215), (9.745, y, 2.345), "desk_dark", 0.006, rot))
        p.append(B("screen", (0.004, w - 0.04, 0.170), (9.7355, y, 2.3525), "screen", 0.001, rot))
    # master controller (left) and brake (right), clock recess, buttons
    p.append(bl.cyl("brake_post", coll, 0.024, 0.10, (9.50, yd - 0.30, z + 0.055), "Z", 16, M["lever"]))
    p.append(B("brake_grip", (0.035, 0.15, 0.030), (9.49, yd - 0.30, z + 0.11), "seat_arm", 0.012))
    p.append(bl.cyl("master_post", coll, 0.024, 0.10, (9.50, yd + 0.30, z + 0.055), "Z", 16, M["lever"]))
    p.append(B("master_grip", (0.035, 0.12, 0.030), (9.49, yd + 0.30, z + 0.11), "seat_arm", 0.012))
    p.append(bl.cyl("watch", coll, 0.030, 0.006, (9.55, yd + 0.05, z + 0.032), "Z", 24, M["lever"]))
    for i in range(7):
        p.append(bl.cyl("button", coll, 0.009, 0.014, (9.56, yd - 0.44 - 0.035 * i, z + 0.034), "Z", 10,
                        M[("tail", "lens", "seat_arm")[i % 3]]))
    p.append(B("phone", (0.19, 0.055, 0.045), (9.56, 0.70, z + 0.055), "seat_arm", 0.012))
    # seat
    xs = 8.98
    p.append(B("seat", (0.46, 0.48, 0.11), (xs, yd, 2.115), "cab_seat", 0.04))
    p.append(B("back", (0.11, 0.46, 0.62), (xs - 0.265, yd, 2.46), "cab_seat", 0.045, (0, math.radians(-10), 0)))
    p.append(B("headrest", (0.09, 0.27, 0.17), (xs - 0.335, yd, 2.85), "cab_seat", 0.04, (0, math.radians(-10), 0)))
    p.append(bl.cyl("column", coll, 0.055, 0.38, (xs, yd, 1.87), "Z", 20, M["desk_dark"]))
    p.append(bl.cyl("foot", coll, 0.20, 0.03, (xs, yd, 1.695), "Z", 28, M["desk_dark"], bevel=0.008))
    for s in (-1, 1):
        p.append(B("arm", (0.30, 0.045, 0.035), (xs - 0.02, yd + s * 0.275, 2.33), "seat_arm", 0.012))
    # second seat and equipment lockers on the rear wall
    p.append(B("jump_seat", (0.34, 0.40, 0.08), (8.62, -0.62, 2.09), "cab_seat", 0.03))
    p.append(B("jump_back", (0.07, 0.40, 0.42), (8.44, -0.62, 2.36), "cab_seat", 0.03))
    p.append(B("jump_leg", (0.10, 0.10, 0.40), (8.58, -0.62, 1.87), "desk_dark", 0.01))
    for y in (-0.95, 0.95):
        p.append(B("locker", (0.42, 0.62, 1.20), (X_CAB + 0.25, y, 2.28), "desk", 0.015))
    p.append(B("cabdoor", (0.03, 0.62, 1.50), (X_CAB + 0.045, 0.0, 2.44), "partition", 0.01))
    p.append(B("cabdoor_window", (0.006, 0.34, 0.42), (X_CAB + 0.064, 0.0, 2.78), "gap", 0.002))
    return bl.join(p, "Cab")


def build(sh, coll, M):
    half, full = Soup(), Soup()
    liner(sh, half)
    rooms(sh, half, full)
    # grab rail on the cab roof lining
    tube(full, [(8.0, 0.35, 3.20), (8.0, 0.35, 3.12), (8.0, -0.35, 3.12), (8.0, -0.35, 3.20)], 0.012, "handrail", 8)
    half.merge(half.mirrored()).merge(full)
    lining = half.to_object("Interior", coll, M)
    return [lining, cab(coll, M)] + seats(coll, M)
