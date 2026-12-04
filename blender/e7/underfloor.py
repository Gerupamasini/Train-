"""E7 underbody: body-colour side skirts with the bottom covers (the
equipment is fully enclosed), intake louvres, gangway bellows (full outer
bellows and the inner gangway), rear semi-permanent coupler, and the two
TR7010 trailer bogies (lib.parts.hsr_bogie)."""
import math

import numpy as np

from lib import bl, parts
from lib.parts import hsr_bogie as HB
from e7 import body as B
from e7 import geom as G
from e7 import spec as S
from e7.openings import loop_solid

SKIRT_Z0 = 0.62
SKIRT_Y = 1.612
# bogie openings (wheel extents + clearance)
OPEN = [(-S.BOGIE_X - 1.90, -S.BOGIE_X + 1.90), (S.BOGIE_X - 1.90, S.X_FAIR)]


def skirt_profile(r=0.10, n=8):
    """Closed (y, z) outline of the skirt + bottom cover, both sides."""
    half = [(0.0, SKIRT_Z0), (SKIRT_Y - r, SKIRT_Z0)]
    for i in range(1, n):
        a = -math.pi / 2 + (math.pi / 2) * i / n
        half.append((SKIRT_Y - r + r * math.cos(a), SKIRT_Z0 + r + r * math.sin(a)))
    half += [(SKIRT_Y, SKIRT_Z0 + r), (SKIRT_Y + 0.006, 0.90), (S.CREASE_Y - 0.004, S.CREASE_Z + 0.004),
             (S.CREASE_Y - 0.08, 1.045), (0.0, 1.045)]
    right = [(-y, z) for y, z in half[::-1]][1:-1]
    return half + right


def skirts(car):
    M, C = car.M, car.coll("underfloor")
    prof = skirt_profile()
    segs = [("Rear", S.X_END + 0.12, OPEN[0][0]), ("Middle", OPEN[0][1], OPEN[1][0])]
    out = []
    for nm, x0, x1 in segs:
        ob = bl.prism("skirt", C, prof, "YZ", x0, x1, M["skirt"], bevel=0.006, seg=2, smooth=40)
        # bottom faces: grey underside paint
        me = ob.data
        me.materials.append(M["under_paint"])
        for p in me.polygons:
            if p.normal.z < -0.5:
                p.material_index = 1
        org = ((x0 + x1) / 2, 0.0, 1.045)
        ml = parts.localize([ob], org)
        out.append(car.part(f"Skirt_{nm}", [ob], "underfloor", ml, kind=f"E7_Skirt_{nm}"))
    louvres(car)
    return out


def louvres(car):
    """Intake louvre on the skirt behind the front door (both sides)."""
    M, C = car.M, car.coll("underfloor")
    x0, x1, z0, z1 = S.LOUVRE
    src = None
    for side, sd in ((1, "L"), (-1, "R")):
        if src is None:
            pcs = [bl.box("louvre_back", C, (x1 - x0, 0.010, z1 - z0), ((x0 + x1) / 2, SKIRT_Y + 0.001, (z0 + z1) / 2),
                          M["black_plastic"], bevel=0.003)]
            n = 11
            for k in range(n):
                z = z0 + 0.015 + (z1 - z0 - 0.03) * k / (n - 1)
                sl = bl.box(f"slat{k}", C, (x1 - x0 - 0.02, 0.006, 0.020), ((x0 + x1) / 2, SKIRT_Y + 0.006, z),
                            M["skirt"], bevel=0.0015)
                sl.data.transform(_rot_x_about(math.radians(-35), ((x0 + x1) / 2, SKIRT_Y + 0.006, z)))
                pcs.append(sl)
            org = ((x0 + x1) / 2, SKIRT_Y, (z0 + z1) / 2)
            ml = parts.localize(pcs, org)
            src = car.part(f"Louvre_{sd}", pcs, "underfloor", ml, kind="E7_Louvre")
        else:
            # same louvre on the -Y side: mirrored position, turned 180 deg
            car.copy(src, f"Louvre_{sd}", parts.at(((x0 + x1) / 2, -SKIRT_Y, (z0 + z1) / 2), 180))


def _rot_x_about(a, c):
    from mathutils import Matrix, Vector
    return Matrix.Translation(Vector(c)) @ Matrix.Rotation(a, 4, "X") @ Matrix.Translation(-Vector(c))


# ---------------------------------------------------------------------------
# gangway
# ---------------------------------------------------------------------------

def _pleat(x, x0, x1, n, amp):
    t = (x - x0) / (x1 - x0)
    return amp * (0.5 - 0.5 * math.cos(2 * math.pi * n * t))


def outer_bellows(car, n_pleat=7):
    """Full outer bellows: a U-shaped pleated rubber tube following the body
    outline over the roof and down the sides to the skirt bottom."""
    M, C = car.M, car.coll("body")
    x = S.X_END + 0.25
    a, idx = G.section(x)
    i1 = idx["crease"]
    half = a[:i1 + 1]
    # down the skirt below the crease
    tail = np.array([[SKIRT_Y + 0.004, z] for z in np.linspace(S.CREASE_Z - 0.06, SKIRT_Z0 + 0.06, 6)])
    half = np.concatenate([half, tail])
    # resample by arc length
    d = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(half, axis=0), axis=1))])
    ss = np.linspace(0, d[-1], 90)
    hy, hz = np.interp(ss, d, half[:, 0]), np.interp(ss, d, half[:, 1])
    path = np.concatenate([np.stack([-hy[::-1], hz[::-1]], 1)[:-1], np.stack([hy, hz], 1)])
    t = np.gradient(path, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    nrm = np.stack([t[:, 1], -t[:, 0]], 1)          # inward for this (left -> over the roof -> right) path
    xs = np.linspace(S.X_END + 0.002, S.X_COUPLER_R + 0.004, 4 * n_pleat + 1)
    g_out = np.zeros((len(xs), len(path), 3))
    g_in = np.zeros_like(g_out)
    for i, xx in enumerate(xs):
        dp = 0.018 + _pleat(xx, xs[0], xs[-1], n_pleat, 0.022)
        g_out[i, :, 0] = g_in[i, :, 0] = xx
        g_out[i, :, 1:] = path + nrm * dp
        g_in[i, :, 1:] = path + nrm * 0.115
    ob = B.grid_solid("bellows", C, g_out, g_in, M["gangway_bellows"], 40.0)
    org = (S.X_END, 0.0, S.ZR)
    ml = parts.localize([ob], org)
    return car.part("Gangway_OuterBellows", [ob], "body", ml, kind="E7_OuterBellows")


def inner_gangway(car, n_pleat=6):
    """Inner gangway bellows round the end door opening and the foot plate."""
    M, C = car.M, car.coll("body")
    zc = S.ZF + 0.98
    xs = np.linspace(S.X_END + 0.06, S.X_COUPLER_R + 0.004, 4 * n_pleat + 1)
    loops_o, loops_i = [], []
    for xx in xs:
        g = _pleat(xx, xs[0], xs[-1], n_pleat, 0.03)
        o = bl.rrect(1.30 + 2 * g, 2.22 + 2 * g, 0.16, 6, 0.0, zc)
        loops_o.append(np.array([(xx, y, z) for y, z in o]))
        i = bl.rrect(1.02, 2.00, 0.12, 6, 0.0, zc)
        loops_i.append(np.array([(xx, y, z) for y, z in i]))
    ob = loop_solid("inner_bellows", C, loops_o + loops_i[::-1], M["gangway_bellows"], 40.0)
    plate = bl.box("footplate", C, (abs(S.X_COUPLER_R - S.X_END) + 0.05, 0.90, 0.02),
                   ((S.X_END + S.X_COUPLER_R) / 2, 0.0, S.ZF - 0.01), M["stainless"], bevel=0.003)
    org = (S.X_END, 0.0, S.ZF)
    ml = parts.localize([ob, plate], org)
    return car.part("Gangway_Inner", [ob, plate], "body", ml, kind="E7_InnerGangway")


def coupler(car):
    """Semi-permanent bar coupler half at the rear end with draft gear."""
    M, C = car.M, car.coll("underfloor")
    zc = 0.93
    pcs = [bl.box("draftgear", C, (0.62, 0.36, 0.20), (S.X_END + 0.25, 0.0, zc + 0.02), M["coupler"], bevel=0.02),
           bl.cyl("bar", C, 0.055, 0.52, (S.X_END - 0.06, 0.0, zc), "X", 24, M["coupler"], bevel=0.005),
           bl.box("flange", C, (0.05, 0.26, 0.24), (S.X_COUPLER_R + 0.025, 0.0, zc), M["coupler"], bevel=0.01)]
    for dy in (-0.09, 0.09):
        for dz in (-0.09, 0.09):
            pcs.append(bl.cyl("bolt", C, 0.014, 0.06, (S.X_COUPLER_R + 0.03, dy, zc + dz), "X", 12, M["steel_dark"]))
    org = (S.X_END, 0.0, zc)
    ml = parts.localize(pcs, org)
    return car.part("Coupler_Rear", pcs, "underfloor", ml, kind="E7_SemiPermanentCoupler")


def bogies(car):
    P = HB.params(wheel_r=S.WHEEL_R, wheelbase=S.WHEELBASE, journal_y=S.JOURNAL_Y)
    src = {}
    f = HB.build(car, "Bogie_F", parts.at((S.BOGIE_X, 0.0, 0.0)), P, src, atc=True, kind="TR7010",
                 body_z=S.ZB_BODY)
    r = HB.build(car, "Bogie_R", parts.at((-S.BOGIE_X, 0.0, 0.0), 180), P, src, kind="TR7010", body_z=S.ZB_BODY)
    return f, r


def build(car):
    skirts(car)
    outer_bellows(car)
    inner_gangway(car)
    coupler(car)
    bogies(car)
