"""KiHa 101 (JR East KiHa 100 series, Aterazawa Line) dimensions.

Sources: published spec (全長 17,000 mm for 101形 incl. couplers, 全幅 2,928 mm,
全高 3,995 mm, 軸距 2,000 mm, 床面高さ 1,175 mm, wheel 860 mm) and positions
measured from reference photographs (perspective corrected). Values that
are estimated from photos are marked (est).

Axes: +X towards end "B" (the end whose driver's cab is on the +Y side),
+Y left side when running towards +X, Z = 0 at top of rail.
The car is point-symmetric: (x, y) -> (-x, -y) maps end B onto end A.
"""
import math

# --- body ---------------------------------------------------------------
BODY_LEN = 16.5            # body length (17.0 m over couplers)
XE = BODY_LEN / 2          # 8.25
W2 = 2.928 / 2             # half width at waist (1.464)
WB = 1.405                 # half width at body bottom (est, slight taper)
ZB = 0.95                  # body bottom / side sill (est)
ZT = 1.32                  # top of lower taper (est)
ZS = 3.28                  # cant edge: top of the vertical side wall (photos)
ZR = 3.625                 # roof top at centre line (est)
# roof cross-section (photos 101-2 front silhouette, 101-6 from above):
# gently cambered top, then a flat ~49 deg shoulder facet down to a crisp
# cant edge on top of the vertical side wall ('屋根肩の面').
ROOF_FY, ROOF_FZ = 1.30, 3.47   # upper edge of the shoulder facet (y, z)
CANT_R = 0.025             # cant edge radius (side wall -> facet): crisp
FACET_R = 0.07             # facet -> roof top radius
ROOF_K = (ZR - ROOF_FZ) / ROOF_FY ** 2   # parabolic camber of the roof top
ZF = 1.175                 # floor height
WALL = 0.05                # side structure 50 mm
END_WALL = 0.13            # cab end wall thickness (reinforced)
ROOF_N = 3.0               # superellipse exponent for roof corners

COUPLER_FACE = 8.50        # 17.0 m over couplers
COUPLER_Z = 0.88

# --- bogies -------------------------------------------------------------
BOGIE_X = 5.75             # bogie centre from car centre (est)
WHEELBASE = 2.0
WHEEL_R = 0.43
GAUGE = 1.067

# --- side openings (defined for +Y side, mirrored by point symmetry) ----
# distances are given as X coordinates on the +Y side.
SIDE_OPEN = {
    # name: (x0, x1, z0, z1, corner_r)
    "cab_window": (7.73, 8.05, 2.07, 2.93, 0.09),
    "crew_door": (6.95, 7.55, 1.12, 3.00, 0.05),
    "door_b": (5.15, 6.15, 0.99, 2.95, 0.035),     # passenger door near B end
    "door_a": (-7.45, -6.45, 0.99, 2.95, 0.035),   # passenger door near A end
    "small_window": (-8.05, -7.67, 2.45, 2.95, 0.08),
}
WIN_X0, WIN_X1 = -5.10, 3.20   # window block on +Y side
WIN_N = 6
WIN_W = 1.20
WIN_Z0, WIN_Z1 = 1.96, 2.88
WIN_R = 0.07
BLACK_Z0, BLACK_Z1 = 1.915, 2.925   # black window band (livery)

# livery bands
BLUE_Z0, BLUE_Z1 = 1.40, 3.22
BLUE_END = 0.22            # blue starts this far from the body end

# --- front (end B, at x = +XE). y given for the face --------------------
# (re-measured on straight-on photos of 101-2 / 101-6 / 101-10, scaled by the
#  2.93 m body width and the 2.675 m sill-to-roof height)
# front windows: square-cornered openings, black frame inside them reaching
# almost to the corner chamfer (outside) and to the centre band (inside)
FRONT_WIN = [(-1.40, -0.525), (0.525, 1.40)]
FRONT_WIN_Z = (2.02, 3.15)          # photo 101-2: bottom 1.05 m above the body bottom
FRONT_WIN_R = 0.012
FRONT_FRAME_W = 0.045                # black window frame width
COLUMN_HW = 0.50                     # centre band (gangway + headlights), 1.0 m wide
BAND_D = 0.12                        # the band stands this far proud of the window panels
BAND_Z0 = 1.12                       # band bottom (= gangway frame bottom)
# hood: roof-to-front rounding over the window panels, slightly elliptical
# (photos 101-2 / 101-6 / 101-7: ~0.19 m flat panel above the windows,
# the rounding reaches ~0.28 m back over the roof)
TOP_RZ = 0.20
TOP_RX = 0.28
COLUMN_R = 0.11                      # front-top edge radius of the centre band
COLUMN_TOP = ZR                      # band top follows the roof camber
# front corners (plan view): a flat chamfer facet with crisp edges, the
# side wall turns in END_CH_W over the last END_CH_D (photos 101-2 / 101-7)
END_CH_D = 0.20
END_CH_W = 0.045
END_CH_F = 0.012
GANG_OUT = (0.47, 1.13, 3.20)       # half width, z0, z1 of the stainless gangway frame
GANG_IN = (0.37, 1.18, 3.11)         # frame inner opening / body cut-out (photo 101-2)
GANG_DOOR = (0.35, 1.19, 3.09)
GANG_WIN = (0.22, 2.03, 2.95)        # half width, z0, z1 of the gangway door window
HEADLIGHT = (0.255, 3.285, 3.495)    # stainless bezel: half width, z0, z1
HEADLIGHT_LAMP = (0.115, 0.19, 0.135)  # lamp centre |y|, width, height (rect. sealed beam)
SKIRT_Y = (0.62, 1.30)
SKIRT_Z = (0.42, 0.95)


def roof_z(y):
    """Roof surface height at lateral position y (|y| <= W2), edges sharp."""
    a = abs(y)
    if a <= ROOF_FY:
        return ZR - ROOF_K * a * a
    if a >= W2:
        return ZS
    return ROOF_FZ + (ZS - ROOF_FZ) * (a - ROOF_FY) / (W2 - ROOF_FY)


def side_y(z):
    """Half width of the body side at height z (outer surface)."""
    if z >= ZS:
        if z <= ROOF_FZ:
            return ROOF_FY + (W2 - ROOF_FY) * (z - ROOF_FZ) / (ZS - ROOF_FZ)
        return math.sqrt(max(0.0, (ZR - z) / ROOF_K))
    if z >= ZT:
        return W2
    rb = 0.03
    if z <= ZB + rb:
        return WB
    t = (z - ZB - rb) / (ZT - ZB - rb)
    return WB + (W2 - WB) * math.sin(math.pi / 2 * t)


def _fillet(c, d1, d2, r, n):
    """Points of a radius-r arc rounding the polyline corner c, coming in
    along direction d1 and leaving along d2 (2D, n points incl. ends)."""
    l1, l2 = math.hypot(*d1), math.hypot(*d2)
    a = (d1[0] / l1, d1[1] / l1)
    b = (d2[0] / l2, d2[1] / l2)
    cosang = max(-1.0, min(1.0, a[0] * b[0] + a[1] * b[1]))
    turn = math.acos(cosang)
    t = r * math.tan(turn / 2)
    p0 = (c[0] - a[0] * t, c[1] - a[1] * t)
    p1 = (c[0] + b[0] * t, c[1] + b[1] * t)
    out = []
    for i in range(n):
        u = i / (n - 1)
        # rational quadratic Bezier = exact circular arc
        w = math.cos(turn / 2)
        b0, b1, b2 = (1 - u) ** 2, 2 * u * (1 - u) * w, u * u
        den = b0 + b1 + b2
        out.append(((b0 * p0[0] + b1 * c[0] + b2 * p1[0]) / den, (b0 * p0[1] + b1 * c[1] + b2 * p1[1]) / den))
    return out


def half_profile():
    """Outer cross-section, half (y >= 0) from bottom centre to roof centre."""
    pts = [(0.0, ZB)]
    rb = 0.03
    pts.append((WB - rb, ZB))
    for i in range(1, 4):
        a = math.radians(-90 + 90 * i / 3)
        pts.append((WB - rb + rb * math.cos(a), ZB + rb + rb * math.sin(a)))
    for i in range(1, 8):
        t = i / 7
        pts.append((WB + (W2 - WB) * math.sin(math.pi / 2 * t), ZB + rb + (ZT - ZB - rb) * t))
    for z in (1.8, 2.4, 2.95):
        pts.append((W2, z))
    # cant edge (side wall -> shoulder facet) and facet -> roof top edge
    fd = (ROOF_FY - W2, ROOF_FZ - ZS)
    pts += _fillet((W2, ZS), (0.0, 1.0), fd, CANT_R, 4)
    top_dir = (-1.0, 2 * ROOF_K * ROOF_FY)
    pts += _fillet((ROOF_FY, ROOF_FZ), fd, top_dir, FACET_R, 5)
    y_end = pts[-1][0]
    # cambered top, with extra points where the centre band meets the hood
    ys = [y_end - (y_end - 0.0) * i / 9 for i in range(1, 9)]
    extra = (COLUMN_HW + 0.035, COLUMN_HW + 0.012, COLUMN_HW, COLUMN_HW - 0.25)
    ys = [y for y in ys if min(abs(y - yc) for yc in extra) > 0.03] + list(extra)
    for y in sorted(ys, reverse=True):
        pts.append((y, ZR - ROOF_K * y * y))
    pts.append((0.0, ZR))
    return pts


def full_profile():
    h = half_profile()
    loop = list(h)
    for (y, z) in reversed(h[1:-1]):
        loop.append((-y, z))
    return loop


def inward_normals(loop, centre=(0.0, 2.3)):
    n = len(loop)
    out = []
    for i in range(n):
        p0, p1 = loop[i - 1], loop[(i + 1) % n]
        ty, tz = p1[0] - p0[0], p1[1] - p0[1]
        l = math.hypot(ty, tz) or 1.0
        ny, nz = -tz / l, ty / l
        cy, cz = centre[0] - loop[i][0], centre[1] - loop[i][1]
        if ny * cy + nz * cz < 0:
            ny, nz = -ny, -nz
        out.append((ny, nz))
    return out


def offset_loop(loop, d):
    ns = inward_normals(loop)
    if callable(d):
        return [(p[0] + n[0] * d(p), p[1] + n[1] * d(p)) for p, n in zip(loop, ns)]
    return [(p[0] + n[0] * d, p[1] + n[1] * d) for p, n in zip(loop, ns)]


END_K = 8   # samples across every end-edge shape (same for all, so rings match)


def _uv_round(a, b, k=END_K):
    """Quarter ellipse: (u inset across the surface, v set-back from the end
    plane) from (0, a) on the body surface to (b, 0) on the end plane."""
    out = []
    for i in range(k + 1):
        th = math.radians(90.0 * i / k)
        out.append((b * (1 - math.cos(th)), a * (1 - math.sin(th))))
    return out


def _uv_chamfer(a, b, f, k=END_K):
    """Flat chamfer from (0, a) to (b, 0) with radius-f fillets at both edges."""
    assert k == 8
    pa = _fillet((0.0, a), (0.0, -1.0), (b, -a), f, 3)
    pc = _fillet((b, 0.0), (b, -a), (1.0, 0.0), f, 3)
    mid = [(pa[-1][0] + (pc[0][0] - pa[-1][0]) * t, pa[-1][1] + (pc[0][1] - pa[-1][1]) * t)
           for t in (0.25, 0.5, 0.75)]
    return pa + mid + pc


def _chamfer_inner(a, b, wall, end_wall):
    """Chamfer of the cavity keeping `wall` to the outer chamfer."""
    sq = math.sqrt(1 / (b * b) + 1 / (a * a))
    ai = a * (1 + wall * sq - wall / b) - end_wall
    bi = b * (1 + wall * sq - end_wall / a) - wall
    return max(ai, 0.006), max(bi, 0.006)


END_SIGMA = 0.10    # arc-length smoothing of the end-edge offset directions (m)


def _arclen(loop, closed=True):
    s = [0.0]
    for a, b in zip(loop[:-1], loop[1:]):
        s.append(s[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    total = s[-1] + (math.hypot(loop[0][0] - loop[-1][0], loop[0][1] - loop[-1][1]) if closed else 0.0)
    return s, total


def smoothed_normals(loop, sigma=END_SIGMA):
    """Inward normals averaged (Gaussian over arc length) round the closed
    loop.  Offsetting along these never folds over at the sharp cant /
    shoulder corners, and gives the end outline the rounded top corners
    seen from the front (photo 100-46)."""
    ns = inward_normals(loop)
    s, total = _arclen(loop)
    n = len(loop)
    seg = [0.5 * (math.hypot(*_sub(loop[(i + 1) % n], loop[i])) + math.hypot(*_sub(loop[i], loop[i - 1])))
           for i in range(n)]
    out = []
    for i in range(n):
        sy = sz = 0.0
        for j in range(n):
            d = abs(s[i] - s[j])
            d = min(d, total - d)
            if d > 4 * sigma:
                continue
            w = math.exp(-0.5 * (d / sigma) ** 2) * seg[j]
            sy += w * ns[j][0]
            sz += w * ns[j][1]
        l = math.hypot(sy, sz)
        out.append((sy / l, sz / l))
    return out


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def _hood_weights(half):
    """Per half-profile point weight of the hood shape (vs the corner
    chamfer), by arc length: 0 up to just below the cant edge, 1 from a
    little way onto the cambered roof top."""
    s, _ = _arclen(half, closed=False)

    def s_near(c):
        return s[min(range(len(half)), key=lambda i: math.hypot(*_sub(half[i], c)))]
    s0 = s_near((W2, ZS)) - 0.04
    s1 = s_near((ROOF_FY, ROOF_FZ)) + 0.30
    out = []
    for si in s:
        t = min(1.0, max(0.0, (si - s0) / (s1 - s0)))
        out.append(t * t * (3 - 2 * t))
    return out


def _edge_uv(p, w_hood, wall=None, end_wall=None):
    """END_K+1 (u, v) samples of the end edge at profile point p."""
    z = p[1]
    ch = ("chamfer", END_CH_D, END_CH_W)
    if z <= ZB + 0.001:
        mix = [(1.0, "round", 0.03, 0.03)]
    elif z < ZB + 0.04:
        t = (z - ZB) / 0.04
        mix = [(1 - t, "round", 0.03, 0.03), (t, *ch)]
    else:
        mix = [(1 - w_hood, *ch), (w_hood, "round", TOP_RX, TOP_RZ)]
    acc = [[0.0, 0.0] for _ in range(END_K + 1)]
    for w, kind, a, b in mix:
        if w <= 0.0:
            continue
        if kind == "chamfer":
            if wall is not None:
                a, b = _chamfer_inner(a, b, wall, end_wall)
                uv = _uv_chamfer(a, b, 0.004)
            else:
                uv = _uv_chamfer(a, b, END_CH_F)
        else:
            if wall is not None:
                a, b = max(a - wall, 0.01), max(b - wall, 0.01)
            uv = _uv_round(a, b)
        for i, (u, v) in enumerate(uv):
            acc[i][0] += w * u
            acc[i][1] += w * v
    return [tuple(q) for q in acc]


def end_samples(wall=None, end_wall=None):
    """For every point of full_profile(): (offset direction, [(u, v)] * (END_K+1)).
    u is measured along the direction, v is the set-back from the end plane.
    With wall / end_wall: the matching shape for the cavity."""
    half = half_profile()
    loop = full_profile()
    wh = _hood_weights(half)
    wl = list(wh) + [wh[i] for i in range(len(half) - 2, 0, -1)]
    dirs = smoothed_normals(loop)
    return [(d, _edge_uv(p, w, wall, end_wall)) for p, d, w in zip(loop, dirs, wl)]


def point_sym(x, y):
    return -x, -y
