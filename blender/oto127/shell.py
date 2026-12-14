"""Gunhouse shell: the GRP shield of the 127/54 Compact.

The solid is the intersection of measured surfaces, each with its own table
or number in spec.py, joined by rounded edges of given radii:

  plan     lower plan: half circle R_FRONT about the training axis, straight
           sides tangent to it running back to the rear corners (REAR_HW at
           F_REAR), rear corners rounded RC_PLAN.  Above the belt seam the
           sides lean in by TUMBLE_DEG.  In front of the axis the plan is a
           superellipse quarter with reach FRONT_A(z) on the centre line, so
           the front face slopes back (vertical -> ~70 deg -> ~50 deg)
  top      highest behind F_TOP_KNEE, falling forward at TOP_SLOPE_DEG
  corner   superellipse quarter (REAR_CORNER_A x REAR_CORNER_B, exponent
           REAR_CORNER_N: a chamfer with rounded ends) between the vertical
           rear face and the top
  bottom   lower edge Z_SHELL; under the bustle it rises (BUSTLE_BOT)

The surface is meshed with rays from SHELL_CENTRE (implicit.star_grid), so
the mesh is the measured shape itself, not a combination of primitives.
"""
import math

import numpy as np

import spec as S
from frame import to_bl
from lib import bl
from lib import implicit as I
from lib.interp import sigmoid, softplus, table

FA = table(S.FRONT_A)
FN = table(S.FRONT_N)
ZB = table(S.BUSTLE_BOT)
TAN_T = math.tan(S.rad(S.TUMBLE_DEG))
TAN_TOP = math.tan(S.rad(S.TOP_SLOPE_DEG))
CENTRE = np.array(S.SHELL_CENTRE, float)


def _tangent():
    """Side line: through the rear corner point, tangent to the front circle."""
    qf, qs = S.F_REAR, S.REAR_HW
    d = math.hypot(qf, qs)
    ang = math.atan2(qs, qf) - math.acos(S.R_FRONT / d)
    tf, ts = S.R_FRONT * math.cos(ang), S.R_FRONT * math.sin(ang)
    return tf, ts, (qs - ts) / (qf - tf)


TF, TS, SLOPE = _tangent()      # tangent point (f, s) and ds/df of the side


# ---------------------------------------------------------------------------
# profiles
# ---------------------------------------------------------------------------

def hw_base(f):
    """Half-width of the lower plan behind the training axis (f <= 0)."""
    f = np.asarray(f, float)
    circ = np.sqrt(np.maximum(S.R_FRONT ** 2 - f * f, 1e-9))
    return np.where(f >= TF, circ, TS + SLOPE * (f - TF))


def hw_base_d(f):
    f = np.asarray(f, float)
    circ = -f / np.sqrt(np.maximum(S.R_FRONT ** 2 - f * f, 1e-9))
    return np.where(f >= TF, circ, SLOPE)


def tumble(z):
    """Inset of the sides above the belt seam."""
    return TAN_T * softplus(np.asarray(z, float) - S.Z_SEAM, S.TUMBLE_KNEE)


def tumble_d(z):
    return TAN_T * sigmoid(np.asarray(z, float) - S.Z_SEAM, S.TUMBLE_KNEE)


def z_top(f):
    return S.Z_TOP - TAN_TOP * softplus(np.asarray(f, float) - S.F_TOP_KNEE, S.TOP_KNEE_W)


def z_top_d(f):
    return -TAN_TOP * sigmoid(np.asarray(f, float) - S.F_TOP_KNEE, S.TOP_KNEE_W)


# ---------------------------------------------------------------------------
# distance functions (gun frame, P = (N, 3) of f, s, z)
# ---------------------------------------------------------------------------

def _front_F(P):
    f, s, z = P[:, 0], np.abs(P[:, 1]), P[:, 2]
    a = np.maximum(FA(z), 1e-3)
    w = S.R_FRONT - tumble(z)
    n = FN(z)
    fp = np.maximum(f, 0.0)
    rho = ((fp / a) ** n + (s / w) ** n) ** (1.0 / n)
    return rho - 1.0


_front = I.normalized(_front_F, h=2e-4)


def d_plan(P):
    f, s, z = P[:, 0], np.abs(P[:, 1]), P[:, 2]
    hw = hw_base(np.minimum(f, 0.0)) - tumble(z)
    g = np.sqrt(1.0 + hw_base_d(np.minimum(f, 0.0)) ** 2 + tumble_d(z) ** 2)
    d = (s - hw) / g
    m = f > 0
    if m.any():
        d[m] = _front(P[m])
    return I.round_max(d, S.F_REAR - f, S.RC_PLAN)


def d_top(P):
    f, z = P[:, 0], P[:, 2]
    return (z - z_top(f)) / np.sqrt(1.0 + z_top_d(f) ** 2)


def d_rear_corner(P):
    """Solid inside the rear-top corner: the rear face and the top meet in a
    superellipse quarter, A along f and B along z, exponent N (2 = ellipse,
    1 = straight chamfer): a unit round_max_n in coordinates scaled by the
    semi-axes."""
    a, b, n = S.REAR_CORNER_A, S.REAR_CORNER_B, S.REAR_CORNER_N
    f, z = P[:, 0], P[:, 2]
    return min(a, b) * I.round_max_n((S.F_REAR - f) / a, (z - z_top(f)) / b, 1.0, n)


def d_bottom(P):
    f, z = P[:, 0], P[:, 2]
    return (ZB(f) - z) / np.sqrt(1.0 + ZB.deriv(f) ** 2)


def sdf(P):
    P = np.asarray(P, float)
    f, z = P[:, 0], P[:, 2]
    r_top = S.R_TOP_SIDE + (S.R_TOP_FRONT - S.R_TOP_SIDE) * sigmoid(f - 0.3, 0.15)
    d = I.round_max(d_plan(P), d_top(P), r_top)
    d = np.maximum(d, d_rear_corner(P))
    r_b = S.R_BOTTOM + (S.R_BUSTLE - S.R_BOTTOM) * sigmoid(-(f + 2.9), 0.1)
    return I.round_max(d, d_bottom(P), r_b)


# ---------------------------------------------------------------------------
# helpers for parts that sit on the shell
# ---------------------------------------------------------------------------

def hit(origin, direction):
    """Surface point and normal on the ray from an inside point."""
    o = np.asarray(origin, float)
    d = np.asarray(direction, float)
    d = d / np.linalg.norm(d)
    P, N = I.project(sdf, o, [o + d])
    return P[0], N[0]


def side_point(f, z, side=1):
    return hit((f, 0.0, z), (0.0, side, 0.0))


def top_point(f, s):
    return hit((f, s, 2.4), (0.0, 0.0, 1.0))


def plane_profile(s0, phi0, phi1, n=600, origin_f=-0.4, origin_z=2.3):
    """Surface curve in the vertical plane s = s0, from rays in that plane
    (phi = angle from straight up towards +f).  Returns points and normals."""
    o = np.array([origin_f, s0, origin_z])
    ph = np.linspace(math.radians(phi0), math.radians(phi1), n)
    D = np.stack([np.sin(ph), np.zeros(n), np.cos(ph)], axis=1)
    t = I.raycast(sdf, o, D)
    P = o + D * t[:, None]
    return P, I.normals(sdf, P)


def level_loop(z, n=720, origin_f=-0.7):
    """Horizontal section of the shell at height z (closed, from the rear)."""
    o = np.array([origin_f, 0.0, z])
    th = math.pi + np.linspace(0, 2 * math.pi, n, endpoint=False)
    D = np.stack([np.cos(th), np.sin(th), np.zeros(n)], axis=1)
    t = I.raycast(sdf, o, D)
    P = o + D * t[:, None]
    return P, I.normals(sdf, P)


# ---------------------------------------------------------------------------
# build
# ---------------------------------------------------------------------------

def build(coll, mat, nu=320, nv=160):
    P, _, _ = I.star_grid(sdf, CENTRE, nu=nu, nv=nv)
    bm = I.grid_bmesh(P, to_bl)
    ob = bl.from_bm("Shell", bm, coll, mat)
    bl.shade(ob, 40.0)
    return ob
