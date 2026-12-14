"""Visual proportions of three historical *exterior display* assets.

The sketches are perspective illustrations, not dimensioned engineering drawings.
The model is a solid cosmetic shell (no working parts); units are nominal viewer
units, not measured physical dimensions. Reference points are manually traced
from the displayed Ishibashi illustrations; no source image is redistributed.
+X front, +Y near side in the illustration, +Z up.
"""
from dataclasses import dataclass, replace
import math

@dataclass(frozen=True)
class Form:
    length: float
    width: float
    height: float
    rake: float
    corner: float
    rear_corner: float
    spacing: float
    projection: float
    base: float

# Rough starting proportions prior to matching silhouettes.
INITIAL = {
    "a": Form(4.3, 3.8, 2.30, .70, .35, .48, .88, 3.65, .18),
    "b2": Form(4.8, 3.9, 2.35, 1.05, .45, .60, 1.18, 3.60, .15),
    "c": Form(4.8, 3.9, 2.12, 1.15, .49, .65, 1.18, 3.70, .15),
}
LABELS = {"a": "A型", "b2": "B型改二", "c": "C型"}
# Points are manual rough traces at native browser screenshot coordinates;
# only shield, not platform, guns, text, protruding rails. Approximate outer form.
TRACE = {
    "a": [(877,203),(968,225),(1035,262),(1068,293),(1071,458),
          (1030,503),(856,580),(705,642),(642,648),(565,625),(511,568),
          (495,514),(507,453),(525,398),(542,350),(566,325),(650,282),(801,224)],
    "b2": [(850,156),(937,174),(1008,217),(1045,264),(1040,417),(999,474),
           (856,592),(675,673),(593,695),(534,683),(439,625),(343,549),
           (313,494),(312,447),(350,379),(418,326),(505,253),(660,200),(795,164)],
    "c": [(840,268),(903,273),(978,308),(1024,352),(1032,390),(1029,548),
          (994,576),(850,651),(699,713),(638,727),(577,700),(511,643),
          (438,569),(416,526),(414,472),(433,437),(500,385),(600,336),(681,308)],
}
# Viewing direction toward the front+near side; orthographic approximation.
CAMERA = (1.1, 1.65, 1.18)
# Neutral historical grey; B&W photos cannot establish exact paint.
GRAY = (121, 127, 131)
DARK = (59, 64, 67)
CANVAS = (125, 125, 116)

def footprint(rear, front, half_width, rf, rr, steps=5):
    """Rounded footprint; front/rear independent radii, CCW in XY."""
    rf=min(rf,half_width*.97,(front-rear)*.47)
    rr=min(rr,half_width*.97,(front-rear)*.47)
    out=[]
    for cx,cy,r,start in [
        (front-rf,half_width-rf,rf,0),
        (rear+rr,half_width-rr,rr,90),
        (rear+rr,-half_width+rr,rr,180),
        (front-rf,-half_width+rf,rf,270),
    ]:
        for k in range(steps+1):
            a=math.radians(start+90*k/steps)
            out.append((cx+r*math.cos(a),cy+r*math.sin(a)))
    return out

def rings(form, steps=5):
    # Bottom lip, vertical side, raked upper face, softly eased roof cap.
    L,W,H,R=form.length,form.width,form.height,form.rake
    back=-L/2; front=L/2
    data=[
      (form.base,back+.025,front-.02,W/2-.02,form.corner,form.rear_corner),
      (form.base+.055,back,front,W/2,form.corner,form.rear_corner),
      (form.base+H*.43,back,front,W/2,form.corner,form.rear_corner),
      (form.base+H*.82,back+.025,front-R*.68,W/2-.015,form.corner*.86,form.rear_corner),
      (form.base+H-.045,back+.04,front-R,W/2-.025,form.corner*.83,form.rear_corner),
      (form.base+H,back+.085,front-R-.035,W/2-.075,form.corner*.78,form.rear_corner*.97)]
    return [[(x,y,z) for x,y in footprint(x0,x1,w,rf,rr,steps)] for z,x0,x1,w,rf,rr in data]

def load_forms():
    import json
    from pathlib import Path
    p=Path(__file__).with_name("fit.json")
    if not p.exists():
        return INITIAL
    return {k:Form(**v) for k,v in json.loads(p.read_text())["final"].items()}
