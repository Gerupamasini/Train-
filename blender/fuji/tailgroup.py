"""Centre wing and tail surfaces of the Fuji.

  centre wing : the H8K2 wing root section (wing.section(0)) carried straight
                across between the hull centre lines (no dihedral), so it
                meets each outer wing (the H8K2 wing half) in the same section
  fins        : one per hull, straight swept leading edge, near-vertical
                trailing edge, square tip with rounded corners (cover); a
                vertical rudder hinge
  tailplane   : one surface bridging the two fins over the hull tops, with a
                single elevator between the fin-root fairings
"""
import math

import numpy as np

import fspec as F
import wing as W
import airframe as A
from geom import P, symmetric_airfoil
import mk


# ---------------------------------------------------------------------------
# centre wing
# ---------------------------------------------------------------------------

def centre_wing(coll, mat):
    sec = W.section(0.0)
    yo = F.HULL_Y + F.CENTRE_OVERLAP        # ends overlap the outer wing roots inside the hulls
    ys = np.linspace(-yo, yo, F.CENTRE_STATIONS)
    rings = [[P(s, y, z) for s, z in sec] for y in ys]
    return mk.solid_loft("Wing_Centre", coll, rings, mat, cap0="flat", cap1="flat",
                         vparam=(ys + yo) / (2 * yo), smooth=30.0)


# ---------------------------------------------------------------------------
# fins and rudders
# ---------------------------------------------------------------------------

def fin_span(z):
    """(le, te) of the fin at height z, with the rounded tip corners."""
    Fi = F.FIN
    le, te = F.fin_le(z), F.fin_te(z)
    zc = Fi["z_top"] - Fi["corner"]
    if z > zc:
        r = Fi["corner"]
        d = r - math.sqrt(max(0.0, r * r - (z - zc) ** 2))
        le, te = le + d, te - d
    return le, te


def fin(coll, mat, name="Fin"):
    Fi = F.FIN
    z0, zt, zc = Fi["z0"], Fi["z_top"], Fi["z_top"] - Fi["corner"]
    zs = list(np.linspace(z0, zc, 18)) + [zc + Fi["corner"] * math.sin(0.5 * math.pi * i / 10) for i in range(1, 10)]
    zs.append(zt - 0.003)
    rings = []
    for z in zs:
        le, te = fin_span(z)
        c = te - le
        f = (z - z0) / (zt - z0)
        tc = Fi["tc_root"] + (Fi["tc_top"] - Fi["tc_root"]) * f
        foil = symmetric_airfoil(40, t=tc, te_thick=0.006)
        rings.append([P(le + x * c, -y * c, z) for x, y in foil])
    tip = P(sum(fin_span(zt - 0.003)) / 2, 0, zt)
    return mk.solid_loft(name, coll, rings, mat, cap0="flat", cap1="fan", tip1=tip,
                         vparam=(np.array(zs) - z0) / (zt - z0), smooth=30.0)


def split_rudder(fin_ob, coll, name="Rudder"):
    Fi = F.FIN
    h, z0 = Fi["hinge"], Fi["rudder_z0"]
    g = 0.012

    def rpoly(d):
        return [(h + d, z0 + d), (h + d, 10.5), (29.5, 10.5), (29.5, z0 + d)]
    return A.split_surface(fin_ob, coll, rpoly(+g), rpoly(-g), name, A.side_prism)


# ---------------------------------------------------------------------------
# tailplane (one piece between the fins) and elevator
# ---------------------------------------------------------------------------

def tailplane(coll, mat, game=True):
    T = F.TAILPLANE
    ys = np.linspace(-F.HULL_Y, F.HULL_Y, 25)
    c = T["s_te"] - T["s_le"]
    foil = symmetric_airfoil(40, t=T["tc"], te_thick=0.006)
    rings = [[P(T["s_le"] + x * c, y, T["z"] + zf * c) for x, zf in foil] for y in ys]
    tp = mk.solid_loft("Tailplane", coll, rings, mat, cap0="flat", cap1="flat",
                       vparam=(ys + F.HULL_Y) / (2 * F.HULL_Y), smooth=30.0)
    if not game:
        return {"Tailplane": tp}
    g = 0.012
    ye = T["elev_y"]

    def epoly(d):
        return [(T["hinge"] - d, -ye - d), (T["hinge"] - d, ye + d), (29.5, ye + d), (29.5, -ye - d)]
    elev = A.split_surface(tp, coll, epoly(-g), epoly(+g), "Elevator",
                           lambda n, cc, p: A.plan_prism(n, cc, p, 1, T["z"] - 0.8, T["z"] + 0.8))
    return {"Tailplane": tp, "Elevator": elev}


# ---------------------------------------------------------------------------

def build(coll, mats, game=True):
    """Centre wing, fins/rudders (one per hull), tailplane/elevator and the
    fin-root fairings.  Hull-relative parts are built at y = 0 and moved."""
    from lib import bl
    out = {"Wing_Centre": centre_wing(coll, mats["wing"])}
    out.update(tailplane(coll, mats["skin"], game))
    f0 = fin(coll, mats["skin"], "Fin_P")
    r0 = split_rudder(f0, coll, "Rudder_P") if game else None
    fair0 = A.tail_fairing(coll, mats["skin"])
    fair0.name = "TailFairing_P"
    fair0.location.z += F.TAILPLANE["z"] - 4.84     # H8K2 fairing round z 4.80
    sets = {"P": (f0, r0, fair0),
            "S": (bl.duplicate(f0, "Fin_S", coll, linked=True),
                  bl.duplicate(r0, "Rudder_S", coll, linked=True) if r0 is not None else None,
                  bl.duplicate(fair0, "TailFairing_S", coll, linked=True))}
    for tag, sign in F.HULLS:
        for o in sets[tag]:
            if o is not None:
                o.location.x += sign * F.HULL_Y
                out[o.name] = o
    return out
