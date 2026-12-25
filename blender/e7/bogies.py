"""TR7010A / TR7010 trailer bogies: parts of lib.parts.hsr_bogie placed under
the car.  The leading bogie carries the signal pickup; both have wheel mounted
discs and one disc on each axle."""

import spec as S
from lib import bl, parts
from lib.parts import hsr_bogie as HB


class _Car:
    """The small part of a car interface that hsr_bogie.build needs."""

    def __init__(self, coll, mats):
        self.c, self.M = coll, mats

    def coll(self, cat):
        return self.c

    def part(self, name, pieces, cat, matrix, kind="", parent=None, **meta):
        ob = parts.make(name, pieces, self.c, matrix, kind)
        if parent is not None:
            bl.parent(ob, parent)
        return ob

    def copy(self, src, name, matrix, parent=None, **meta):
        ob = parts.instance(src, name, matrix, self.c)
        ob.parent = None
        ob.matrix_world = matrix
        if parent is not None:
            bl.parent(ob, parent)
        return ob


def build(coll, M):
    car = _Car(coll, M)
    P = HB.params(gauge=S.GAUGE, wheel_r=S.WHEEL_R, wheelbase=S.WHEELBASE, axle_discs=(0.0,), yaw_z=0.43, yaw_y=1.40)
    src = {}
    out = []
    for name, x, rot, atc, kind in (("BogieF", S.BOGIE_X, 0, True, "TR7010A"), ("BogieR", -S.BOGIE_X, 180, False, "TR7010")):
        out.append(HB.build(car, name, parts.at((x, 0, 0), rot), P, src, powered=False, atc=atc, kind=kind))
    return out


