"""Rev 2: independent exterior visual reconstruction from model photographs.
Coordinates are nominal artistic units, not measured engineering dimensions.
+X forward, +Z up. Ring definitions describe external skin only.
"""
from dataclasses import dataclass
import math
@dataclass(frozen=True)
class Variant:
    name: str
    # each row: z, rear x, front x, half width, front corner, rear corner
    lower: tuple
    upper: tuple
    ring: float
    top: float
    tube_z: float
    spacing: float

V = {
 'a': Variant('A型', (
    (.18,-2.03,2.16,1.72,.70,.33),(.24,-2.07,2.20,1.77,.72,.34),
    (.70,-2.08,2.09,1.75,.68,.34),(1.31,-2.07,1.95,1.71,.62,.34),
    (1.39,-2.05,1.94,1.70,.62,.34)),
    ((1.32,-2.05,1.94,1.70,.62,.34),(1.70,-2.03,1.78,1.69,.58,.34),
     (2.11,-1.94,1.51,1.57,.44,.33),(2.24,-1.84,1.32,1.43,.28,.27)),
     2.0,2.24,1.78,.76),
 'b2': Variant('B型改二',(
    (.32,-2.13,2.15,1.83,.90,.60),(.39,-2.17,2.21,1.87,.93,.63),
    (.81,-2.17,2.14,1.87,.92,.63),(1.33,-2.14,1.99,1.84,.86,.61),
    (1.71,-2.10,1.89,1.79,.81,.58)),
    ((1.36,-2.10,1.27,1.58,.48,.52),(1.74,-2.09,1.24,1.59,.46,.52),
     (2.28,-2.00,.91,1.52,.34,.51),(2.33,-1.90,.78,1.45,.26,.43)),
     1.67,2.33,1.94,.83),
 'c': Variant('C型',(
    (.32,-2.10,2.19,1.85,.96,.63),(.39,-2.16,2.24,1.88,.98,.66),
    (.86,-2.16,2.15,1.87,.92,.66),(1.35,-2.12,2.00,1.83,.85,.62),
    (1.68,-2.07,1.92,1.80,.80,.60)),
    ((1.35,-2.07,1.34,1.58,.47,.55),(1.69,-2.07,1.24,1.58,.45,.55),
     (2.16,-2.03,.92,1.55,.31,.51),(2.21,-1.94,.78,1.48,.24,.46)),
     1.70,2.21,1.91,.85),
}
LABELS={k:v.name for k,v in V.items()}
CAMERA=(1.40,1.45,.27)
GRAY=(133,136,137); TRIM=(111,115,116); DARK=(38,43,46)
CANVAS=(198,192,172); BASE=(70,75,78)

def outline(row, n=10):
    z, rear, front, w, rf, rr = row
    p=[]
    for cx,cy,r,a0 in [(front-rf,w-rf,rf,0),(rear+rr,w-rr,rr,90),
                      (rear+rr,-w+rr,rr,180),(front-rf,-w+rf,rf,270)]:
        for i in range(n+1):
            a=math.radians(a0+i*90/n)
            p.append((cx+r*math.cos(a),cy+r*math.sin(a),z))
    return p

def interpolate(rows,z):
    for a,b in zip(rows,rows[1:]):
        if a[0]<=z<=b[0]:
            t=(z-a[0])/(b[0]-a[0])
            return tuple(x*(1-t)+y*t for x,y in zip(a,b))
    return rows[0] if z<rows[0][0] else rows[-1]
