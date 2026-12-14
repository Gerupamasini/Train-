"""Fit normalized projected exterior silhouettes to manually traced sketches.
Requires numpy/scipy/Pillow (no bpy); error is NOT an as-built tolerance.
"""
import itertools,json
from dataclasses import asdict, replace
from pathlib import Path
import numpy as np
from scipy.spatial import ConvexHull
from PIL import Image, ImageDraw
from spec import CAMERA, INITIAL, TRACE, rings

HERE=Path(__file__).parent
N=320
view=np.array(CAMERA,dtype=float); view/=np.linalg.norm(view)
right=np.cross([0,0,1],view); right/=np.linalg.norm(right)
up=np.cross(view,right)

def project(form):
    p=np.array([v for ring in rings(form) for v in ring])
    p2=np.stack([p@right,-p@up],1)
    return p2[ConvexHull(p2).vertices]

def normalized(p):
    p=np.asarray(p,float)
    box=p.max(0)-p.min(0)
    return (p-(p.max(0)+p.min(0))/2)*(N*.86/box[0])+N/2

def mask(p):
    im=Image.new("1",(N,N)); ImageDraw.Draw(im).polygon([tuple(x) for x in normalized(p)],fill=1)
    return np.asarray(im,bool)

def iou(a,b):
    return float((a&b).sum()/(a|b).sum())

def fit():
    report={}; final={}; stages={}
    for k,initial in INITIAL.items():
        target=mask(TRACE[k]); f=initial
        history=[{"stage":0,"params":asdict(f),"iou":iou(mask(project(f)),target)}]
        # Three distinct revisions with camera fixed; search limited to exterior proportions.
        for stage, axes in enumerate([
            {"width":[.83,.92,1,1.08,1.17],"height":[.82,.91,1,1.09,1.18]},
            {"rake":[.60,.80,1,1.20,1.40],"corner":[.65,.85,1,1.15,1.35],"rear_corner":[.75,1,1.25]},
            {"width":[.94,1,1.06],"height":[.94,1,1.06],"rake":[.90,1,1.10],"rear_corner":[.90,1,1.10]},
        ],1):
            candidates=(replace(f,**{a:getattr(f,a)*v for a,v in zip(axes,vs)})
                         for vs in itertools.product(*axes.values()))
            f=max(candidates,key=lambda c:iou(mask(project(c)),target))
            history.append({"stage":stage,"params":asdict(f),"iou":iou(mask(project(f)),target)})
        report[k]=history; final[k]=asdict(f)
    return {"method":"rough manual trace; width-normalized silhouette, fixed approximate orthographic view",
            "camera":CAMERA,"history":report,"final":final}

if __name__=="__main__":
    data=fit()
    (HERE/"fit.json").write_text(json.dumps(data,indent=2)+"\n")
    for k,h in data["history"].items(): print(k, [round(x["iou"],4) for x in h], data["final"][k])
