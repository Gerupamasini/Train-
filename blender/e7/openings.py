"""Parts that fill the openings of the E7 shell, all conforming to the
curved skin: passenger windows (glass + black frame), plug doors with
their windows and seals, windscreen and cab side windows, the lens-shaped
head/tail light units, the side destination display.

Every part is built in car coordinates on the skin (geom.point / normal),
then moved to a local origin at its mounting point on the outer surface.
"""
import math

import bmesh
import numpy as np

from lib import bl, parts
from e7 import body as B
from e7 import geom as G
from e7 import spec as S

GAP = 0.006           # door gap
SEAL_IN = 0.008       # door seal set back from the surface


# ---------------------------------------------------------------------------
# skin mapping of (x, z) outlines
# ---------------------------------------------------------------------------

def skin_xz(x, z, side, d):
    s = G.s_of_z(x, z, side)
    return G.point(x, s) + G.normal(x, s) * d


def outline(x0, x1, z0, z1, r, seg=6, inset=0.0):
    """Rounded rectangle in (x, z), shrunk by `inset`."""
    w, h = (x1 - x0) - 2 * inset, (z1 - z0) - 2 * inset
    return bl.rrect(w, h, max(0.004, r - inset), seg, (x0 + x1) / 2, (z0 + z1) / 2)


def loop_solid(name, coll, loops, mat=None, smooth=None):
    """Closed ring-shaped solid through a cyclic sequence of loops (each an
    (n, 3) array, same n): loop k is joined to loop k+1, the last to the
    first -- e.g. [outer@front, inner@front, inner@back, outer@back]."""
    bm = bmesh.new()
    V = [[bm.verts.new(tuple(p)) for p in lp] for lp in loops]
    n = len(loops[0])
    for a, b in zip(V, V[1:] + V[:1]):
        for k in range(n):
            k1 = (k + 1) % n
            bm.faces.new((a[k], a[k1], b[k1], b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bl.from_bm(name, bm, coll, mat, smooth)


def frame_ring(name, coll, outl_o, outl_i, side, d0, d1, mat, smooth=30.0):
    """Frame between two (x, z) outlines on the skin, from depth d0 to d1
    (negative = inside)."""
    def lp(ol, d):
        return np.array([skin_xz(x, z, side, d) for x, z in ol])
    return loop_solid(name, coll, [lp(outl_o, d0), lp(outl_i, d0), lp(outl_i, d1), lp(outl_o, d1)], mat, smooth)


def pane(name, coll, x0, x1, z0, z1, r, side, d0, d1, mat, nx=16, ns=10, grow=0.0):
    """Skin-conforming slab over a rounded rectangle given in (x, z)."""
    lim = B.side_limits(x0, x1, z0, z1, r, side, grow)
    return B.skin_solid(name, coll, x0 - grow, x1 + grow, lim, nx, ns, d0, d1, mat, 30.0)


# ---------------------------------------------------------------------------
# passenger windows (one shared part: the section is constant there)
# ---------------------------------------------------------------------------

FRAME_W = 0.018


def window_part(coll, M):
    """Window at x = 0 on the +Y side: black frame lining the reveal and
    the double glazed pane set 14 mm in.  Returns (pieces, origin)."""
    w, h, r = S.WIN_W, S.WIN_H, S.WIN_R
    x0, x1, z0, z1 = -w / 2, w / 2, S.WIN_ZC - h / 2, S.WIN_ZC + h / 2
    o = outline(x0, x1, z0, z1, r, 6)
    i = outline(x0, x1, z0, z1, r, 6, FRAME_W)
    fr = frame_ring("win_frame", coll, o, i, 1, -0.002, -0.050, M["gasket"])
    gl = pane("win_glass", coll, x0 + FRAME_W * 0.5, x1 - FRAME_W * 0.5, z0 + FRAME_W * 0.5, z1 - FRAME_W * 0.5,
              r - FRAME_W * 0.5, 1, -0.014, -0.020, M["glass_side"], 10, 8)
    origin = skin_xz(0.0, S.WIN_ZC, 1, 0.0)
    return [fr, gl], origin


def windows(car):
    pieces, org = window_part(car.coll("windows"), car.M)
    m0 = parts.localize(pieces, org)
    src = None
    for i, xc in enumerate(S.window_xs()):
        ml = parts.at((xc, org[1], org[2]))
        if src is None:
            src = car.part(f"Window{i + 1:02d}_L", pieces, "windows", ml, kind="E7_Window")
        else:
            car.copy(src, f"Window{i + 1:02d}_L", ml)
        car.copy(src, f"Window{i + 1:02d}_R", parts.point_sym(parts.at((-xc, org[1], org[2]))))
    del m0
    return src


# ---------------------------------------------------------------------------
# plug doors
# ---------------------------------------------------------------------------

def door(car, key, side, sd):
    """Door leaf (painted, flush), its window, and the seal in the gap."""
    M, C = car.M, car.coll("doors")
    x0, x1, z0, z1, r = S.SIDE_OPEN[key]
    nx = max(12, int((x1 - x0) / 0.04))
    leaf = pane(f"leaf_{key}", C, x0 + GAP, x1 - GAP, z0 + GAP, z1 - GAP, r - GAP, side, 0.0, -0.042, M["body"],
                nx, max(24, int((z1 - z0) / 0.05)))
    wx0, wx1, wz0, wz1, wr = S.DOOR_WIN[key]
    pts = bl.rrect(wx1 - wx0, wz1 - wz0, wr, 6, (wx0 + wx1) / 2, (wz0 + wz1) / 2)
    y0, y1 = (1.2, 2.2) if side > 0 else (-2.2, -1.2)
    cut = bl.prism("cut", C, pts, "XZ", y0, y1, M["body"], smooth=0)
    bl.boolean(leaf, [cut], "DIFFERENCE")
    B.project_uv(leaf, None, M["body"].name)
    bl.shade(leaf, 30.0)
    o = outline(wx0, wx1, wz0, wz1, wr, 6)
    i = outline(wx0, wx1, wz0, wz1, wr, 6, 0.014)
    fr = frame_ring("dwin_frame", C, o, i, side, -0.001, -0.040, M["gasket"])
    gl = pane("dwin_glass", C, wx0 + 0.008, wx1 - 0.008, wz0 + 0.008, wz1 - 0.008, wr - 0.008, side, -0.010, -0.016,
              M["glass_door"], 8, 10)
    # seal: fills the door gap a little below the surface
    so = outline(x0, x1, z0, z1, r, 6)
    si = outline(x0, x1, z0, z1, r, 6, GAP)
    seal = frame_ring("seal", C, so, si, side, -SEAL_IN, -0.045, M["rubber"])
    xc, zc = (x0 + x1) / 2, (z0 + z1) / 2
    org = skin_xz(xc, zc, side, 0.0)
    nm = {"door_f": "Door_Front", "door_r": "Door_Rear", "crew_door": "CrewDoor"}[key]
    ml = parts.localize([leaf, fr, gl, seal], org)
    # leaf (with its window) and the fixed seal are separate parts
    lf = car.part(f"{nm}_{sd}", [leaf, fr, gl], "doors", ml, kind=f"E7_{nm}_{sd}", uv=False, door=True)
    car.part(f"{nm}_Seal_{sd}", [seal], "doors", ml.copy(), kind=f"E7_{nm}_Seal_{sd}")
    return lf


def doors(car):
    out = []
    for side, sd in ((1, "L"), (-1, "R")):
        for key in ("door_f", "door_r", "crew_door"):
            out.append(door(car, key, side, sd))
        grab_handles(car, side, sd)
    return out


def grab_handles(car, side, sd):
    """Stainless grab handle beside the crew door and the step below it."""
    M, C = car.M, car.coll("side")
    x0, x1, z0, z1, r = S.SIDE_OPEN["crew_door"]
    xh = x0 - 0.075
    za, zb = z0 + 0.25, z0 + 1.05
    pa, pb = skin_xz(xh, za, side, 0.0), skin_xz(xh, zb, side, 0.0)
    na, nb = skin_xz(xh, za, side, 0.055), skin_xz(xh, zb, side, 0.055)
    pts = [pa - (na - pa) * 0.2, na, nb, pb - (nb - pb) * 0.2]
    rod = bl.curve_mesh("grab", C, [tuple(p) for p in pts], 0.0125, M["stainless"], res=8)
    org = (pa + pb) / 2
    ml = parts.localize([rod], org)
    car.part(f"GrabHandle_CrewDoor_{sd}", [rod], "side", ml, kind=f"E7_GrabHandle_{sd}")
    # kick step: a recessed stainless tread in the skirt line below the door
    xs = (x0 + x1) / 2
    zs = 1.20
    p = skin_xz(xs, zs, side, 0.0)
    st = bl.box("step", C, (0.30, 0.09, 0.025), (xs, p[1] - side * 0.035, zs), M["stainless"], bevel=0.004)
    ml = parts.localize([st], (xs, p[1], zs))
    car.part(f"Step_CrewDoor_{sd}", [st], "side", ml, kind="E7_CrewStep")


# ---------------------------------------------------------------------------
# cab glazing
# ---------------------------------------------------------------------------

def windscreen(car):
    M, C = car.M, car.coll("windows")
    x0, x1 = S.WINDSCREEN_X
    g = B.skin_solid("windscreen", C, x0, x1, B.windscreen_limits(), 40, 28, -0.004, -0.020, M["glass_front"], 30.0)
    org = G.point((x0 + x1) / 2, 0.0)
    ml = parts.localize([g], org)
    ws = car.part("Windscreen", [g], "windows", ml, kind="E7_Windscreen")
    # two wipers parked along the lower edge
    for k, side in enumerate((1, -1)):
        xw = x0 + 0.42
        lo, hi = B.windscreen_limits()(xw)
        s_piv = (hi - 0.08) * side
        p0 = G.point(xw, s_piv) + G.normal(xw, s_piv) * 0.010
        p1 = G.point(xw - 0.16, s_piv * 0.08) + G.normal(xw - 0.16, s_piv * 0.08) * 0.010
        arm = bl.curve_mesh("wiper", C, [tuple(p0), tuple(p1)], 0.008, M["black_plastic"], res=6)
        piv = bl.cyl("pivot", C, 0.022, 0.03, tuple(p0), "Z", 16, M["black_plastic"])
        ml = parts.localize([arm, piv], p0)
        car.part(f"Wiper_{'L' if side > 0 else 'R'}", [arm, piv], "front", ml, kind=f"E7_Wiper_{k}")
    return ws


def cab_side_windows(car):
    M, C = car.M, car.coll("windows")
    x0, x1 = S.CAB_SIDE_WIN_X
    for side, sd in ((1, "L"), (-1, "R")):
        g = B.skin_solid("cabwin", C, x0, x1, B.cab_side_limits(side), 28, 10, -0.004, -0.016, M["glass_front"], 30.0)
        xm = (x0 + x1) / 2
        lo, hi = B.cab_side_limits(side)(xm)
        org = G.point(xm, (lo + hi) / 2)
        ml = parts.localize([g], org)
        car.part(f"CabSideWindow_{sd}", [g], "windows", ml, kind=f"E7_CabSideWindow_{sd}")


# ---------------------------------------------------------------------------
# head / tail light units
# ---------------------------------------------------------------------------

def _frame_at(x, s, side):
    """(origin, x-tangent, s-tangent, normal) on the skin."""
    p = G.point(x, s)
    n = G.normal(x, s)
    tx = G.point(x + 0.01, s) - G.point(x - 0.01, s)
    tx /= np.linalg.norm(tx)
    ts = np.cross(n, tx)
    return p, tx, ts, n


def _lamp(C, M, p, n, tx, r, depth, emit, name):
    """Round projector lamp: chrome reflector cup + emitting lens, its axis
    along the skin normal (local frame from the skin, then tilted towards
    the direction of travel)."""
    from mathutils import Matrix, Vector
    ax = Vector(n * 0.55 + np.array([1.0, 0.0, 0.0]) * 0.45).normalized()
    up = Vector(np.cross(ax, tx)).normalized()
    side_v = ax.cross(up)
    rot = Matrix((side_v, up, ax)).transposed().to_4x4()
    prof = [(0.010, 0.0), (r * 0.55, depth * 0.18), (r, depth * 0.85), (r * 1.06, depth), (r * 1.0, depth),
            (r * 0.94, depth * 0.86), (r * 0.50, depth * 0.24), (0.010, 0.004)]
    cup = bl.revolve(name + "_cup", C, prof, (0, 0, 0), "Z", 32, M["reflector"], 30.0)
    lens = bl.cyl(name + "_lens", C, r * 0.62, 0.012, (0, 0, depth * 0.55), "Z", 32, emit)
    ring = bl.ring_prism(name + "_ring", C, bl.rrect(2 * r * 1.06, 2 * r * 1.06, r * 1.06, 8),
                         bl.rrect(2 * r * 0.98, 2 * r * 0.98, r * 0.98, 8), "XY", depth - 0.004, depth, M["chrome"])
    out = []
    for o in (cup, lens, ring):
        o.data.transform(Matrix.Translation(Vector(p) - ax * (depth + 0.012)) @ rot)
        out.append(o)
    return out


def headlights(car):
    """Lens-shaped units on both flanks: black housing filling the recess,
    two LED projector head lamps, a red tail lamp strip at the rear end of
    the lens, and the clear outer cover flush with the skin."""
    M, C = car.M, car.coll("front")
    (xa, da), (xb, db) = S.HEADLIGHT
    for side, sd in ((1, "L"), (-1, "R")):
        lim = B.headlight_limits(side)
        housing = B.skin_solid("hl_housing", C, xb, xa, lim, 40, 8, -0.030, -0.070, M["housing"], 30.0)
        cover = B.skin_solid("hl_cover", C, xb, xa, lim, 48, 10, -0.002, -0.010, M["headlight_lens"], 30.0)
        pieces = [housing, cover]
        for k, xl in enumerate((11.95, 11.55)):
            lo, hi = lim(xl)
            sc = (lo + hi) / 2
            p, tx, ts, n = _frame_at(xl, sc, side)
            pieces += _lamp(C, M, p, n, tx, 0.052, 0.034, M["headlight_emit"], f"hl{k}")
        # tail lamp: LED strip in the narrow rear part of the lens
        xt0, xt1 = 10.93, 11.28
        tl = B.skin_solid("tail", C, xt0, xt1, B.headlight_limits(side, -0.022), 12, 4, -0.026, -0.034,
                          M["taillight"], 30.0)
        pieces.append(tl)
        xm = (xa + xb) / 2
        lo, hi = lim(xm)
        org = G.point(xm, (lo + hi) / 2)
        ml = parts.localize(pieces, org)
        car.part(f"HeadLight_{sd}", pieces, "front", ml, kind=f"E7_HeadLight_{sd}", uv=True)


def side_led(car):
    """Destination / car number LED display next to the rear door."""
    M, C = car.M, car.coll("side")
    x0, x1, z0, z1 = S.SIDE_LED
    for side, sd in ((1, "L"), (-1, "R")):
        frm = frame_ring("led_frame", C, outline(x0, x1, z0, z1, 0.015, 3, -0.010),
                         outline(x0, x1, z0, z1, 0.015, 3), side, 0.002, -0.004, M["black_plastic"])
        pn = pane("led", C, x0, x1, z0, z1, 0.015, side, 0.001, -0.003, M["dest_led_side"], 8, 4)
        _uv_rect(pn, x0, x1, z0, z1, side)
        org = skin_xz((x0 + x1) / 2, (z0 + z1) / 2, side, 0.0)
        ml = parts.localize([frm, pn], org)
        car.part(f"SideLED_{sd}", [frm, pn], "side", ml, kind=f"E7_SideLED_{sd}", uv=False)


def _uv_rect(ob, x0, x1, z0, z1, side):
    """Planar UV over the display face, readable from outside."""
    me = ob.data
    uvl = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            u = (co.x - x0) / (x1 - x0)
            if side > 0:
                u = 1.0 - u
            uvl.data[li].uv = (u, (co.z - z0) / (z1 - z0))


def build(car):
    windows(car)
    doors(car)
    windscreen(car)
    cab_side_windows(car)
    headlights(car)
    side_led(car)


_ = math
