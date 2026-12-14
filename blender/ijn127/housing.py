"""Exterior fairing and solid display plinth, independently editable."""
import bpy,bmesh
from lib import bl
from spec import rings

def shell(name, coll, form, mat, steps=8):
    rr=rings(form,steps)
    bm=bmesh.new()
    v=[[bm.verts.new(p) for p in row] for row in rr]
    n=len(v[0])
    bm.faces.new(v[0][::-1]); bm.faces.new(v[-1])
    for j in range(len(v)-1):
        for i in range(n):
            k=(i+1)%n
            bm.faces.new([v[j][i],v[j][k],v[j+1][k],v[j+1][i]])
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
    # Curved corners are faceted by sufficiently fine stations; flat roof retained.
    return bl.from_bm(name,bm,coll,mat,32)

def plinth(key,coll,f,m,lite=False):
    # Exterior visual outline only, no bearing or mounting geometry.
    if key=="a":
        r=f.length*.53
        return bl.cyl("DisplayTurntable",coll,r,f.base*.72,(.06,0,f.base*.36),seg=40 if lite else 64,mat=m,bevel=.02)
    return bl.cyl("DisplayFoot",coll,f.width*.48,f.base*.84,(-.15,0,f.base*.42),seg=32 if lite else 48,mat=m,bevel=.015)
