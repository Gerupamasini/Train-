"""Training base under the gunhouse: the rotating carriage skirt (a cone with
vertical stiffening ribs, D1 side view) and the fixed stand ring on the
mounting surface with its bolt circle."""
import math

from mathutils import Matrix

from lib import bl

MM = 0.001


def skirt(coll, mat, B):
    r0, r1 = B["skirt_r"]
    z0, z1 = B["skirt_z"]
    prof = [(r0 * MM, z0 * MM), (r1 * MM, (z1 - 30.0) * MM), (r1 * MM, z1 * MM),
            ((r1 - 120.0) * MM, z1 * MM), ((r0 - 120.0) * MM, z0 * MM)]
    ob = bl.revolve("CarriageSkirt", coll, prof, (0, 0, 0), axis="Z", seg=64, mat=mat, smooth=30.0)
    ribs = []
    n = B["ribs"]
    for k in range(n):
        a = 2 * math.pi * (k + 0.5) / n
        # a thin radial plate following the cone
        pts = [(r0 * MM, z0 * MM), ((r1 + 0) * MM, (z1 - 30.0) * MM), ((r1 + 25.0) * MM, (z1 - 30.0) * MM),
               ((r0 + 25.0) * MM, z0 * MM)]
        rib = bl.prism("rib", coll, pts, "XZ", -0.012, 0.012, mat, smooth=0.0)
        bl.transform_mesh(rib, Matrix.Rotation(a, 4, "Z"))
        ribs.append(rib)
    return bl.join([ob] + ribs, "CarriageSkirt")


def stand(coll, mat, B):
    r = B["ring_r"] * MM
    z0, z1 = (v * MM for v in B["ring_z"])
    prof = [(r - 0.18, z0), (r + 0.06, z0), (r + 0.06, z0 + 0.03), (r, z0 + 0.04), (r, z1), (r - 0.18, z1)]
    ob = bl.revolve("StandRing", coll, prof, (0, 0, 0), axis="Z", seg=72, mat=mat, smooth=30.0)
    bolts = []
    for k in range(48):
        a = 2 * math.pi * k / 48
        rr = r + 0.03
        bolts.append(bl.cyl("bolt", coll, 0.014, 0.022, (rr * math.cos(a), rr * math.sin(a), z0 + 0.041), seg=6,
                            mat=mat))
    return bl.join([ob] + bolts, "StandRing")


def build(coll_train, coll_fixed, mat, B):
    return {"CarriageSkirt": skirt(coll_train, mat, B), "StandRing": stand(coll_fixed, mat, B)}
