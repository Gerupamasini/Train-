"""TR7004A 付随台車（先頭車はモーターのない車）。共通の新幹線台車部品 (lib.parts.hsr_bogie) を E2 系の寸法で置く。

車輪径 860 mm・軸距 2,500 mm と、付随軸の 1 軸 2 枚の軸ディスクは公表値。軸箱まわりの形は共通部品のままで、
床下カバーにほとんど隠れる。
"""
import spec as S
from lib import bl, parts
from lib.parts import hsr_bogie as HB


class _Car:
    """hsr_bogie.build が使う最小限の口"""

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
    P = HB.params(gauge=S.GAUGE, wheel_r=S.WHEEL_R, wheelbase=S.WHEELBASE, axle_discs=(-0.26, 0.26), yaw_z=0.43, yaw_y=1.40)
    src, out = {}, []
    for name, d, rot, atc in (("BogieF", S.BOGIE_D[0], 0, True), ("BogieR", S.BOGIE_D[1], 180, False)):
        out.append(HB.build(car, name, parts.at((S.X_TIP - d, 0, 0), rot), P, src, powered=False, atc=atc, kind="TR7004A"))
    return out
