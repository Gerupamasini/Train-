"""Decorative exterior surface features, generated as solid geometry.
No internal parts or operative mechanism."""
import math
from lib import bl
from spec import outline,interpolate
from housing import loft,contour_strip

def bar(name,c,a,b,r,m,lite=False):
    return bl.curve_mesh(name,c,[a,b],r,m,res=3 if lite else 6)
def line(name,c,p,r,m,lite=False,closed=False):
    return bl.curve_mesh(name,c,p,r,m,res=3 if lite else 6,closed=closed)

def plate(c,name,x,y,z,w,h,m,rot=0):
    return bl.box(name,c,(.055,w,h),(x,y,z),m,bevel=.018,rot=(0,rot,0))

def cosmetic_tubes(c,key,v,m,lite=False,stage=3):
    seg=16 if lite else 36
    for s in [-1,1]:
        y=s*v.spacing; z=v.tube_z
        if key=='a': root=1.60
        else: root=1.32
        # Sculpted cloth silhouette: oval tall root narrows into a solid stub.
        # Only exterior appearance; end faces are opaque, no through bore.
        data=[(root-.12,.32,.46,z+.03),(root+.12,.36,.49,z-.015),
              (root+.36,.35,.41,z-.065),(root+.58,.29,.30,z-.085),
              (root+.83,.21,.21,z-.045),(root+1.0,.17,.17,z-.035)]
        if stage<2: data=[(x,w*.77,h*.65,cz) for x,w,h,cz in data]
        rings=[]
        for j,(x,w,h,cz) in enumerate(data):
            pts=[]
            for i in range(seg):
                a=i*math.tau/seg
                f=1+(.019 if lite else .035)*math.sin(a*7+j*.9)
                pts.append((x,y+w*math.cos(a)*f,cz+h*math.sin(a)*f))
            rings.append(pts)
        loft('Pale sculpted weather cover',c,rings,m['canvas'],65)
        start=root+.78
        # Solid decorative projection, visually capped dark tip.
        end=5.44 if key=='a' else 5.65
        prof=[(start,.181),(start+.22,.177),(start+.35,.154),(end-.20,.111),(end,.111)]
        rs=[]
        for x,r in prof:
            rs.append([(x,y+r*math.cos(i*math.tau/seg),z-.035+r*math.sin(i*math.tau/seg)) for i in range(seg)])
        loft('Solid decorative barrel silhouette',c,rs,m['trim'],60)
        bl.cyl('Opaque dark end cap',c,.081,.008,(end+.003,y,z-.035),axis='X',seg=seg,mat=m['dark'])

def band_path(c,key,v,m,lite):
    # Two substantial ribs traverse roof and continue down the near/far side.
    # Raised crown instead of flat parallel scratches from the rejected model.
    for x in (-.14,.12,.38):
        bl.prism("Solid raised A reinforcement cap",c,[(-1.48,2.21),(-1.19,2.47),(1.19,2.47),(1.48,2.21)],"YZ",x-.045,x+.045,m["paint"],bevel=.018)
        pts=[(x,-1.76,.25),(x,-1.73,1.28),(x,-1.68,1.78),
             (x,-1.43,2.27),(x,-1.17,2.47),(x,1.17,2.47),
             (x,1.43,2.27),(x,1.68,1.78),(x,1.73,1.28),(x,1.76,.25)]
        line('A raised transverse reinforcement',c,pts,.045,m['trim'],lite)

def cover_features(c,key,v,m,lite=False,stage=3):
    N=8 if lite else 16
    if key=='a':
        for s in [-1,1]:
            y=s*1.30
            plate(c,'A inspection sash exterior',1.87,y,1.57,.33,.36,m['trim'],rot=-.42)
            plate(c,'A dark sash face',1.93,y,1.59,.24,.27,m['dark'],rot=-.42)
        band_path(c,key,v,m,lite)
        # Front skirt panel break and two short sweeping ribs, visible in independent CG artwork.
        for s in [-1,1]:
            line('A front skirt panel seam',c,[(2.14,s*.70,.26),(2.08,s*.70,.72),(1.97,s*.70,1.30)],.026,m['trim'],lite)
            line('A front cheek rubbing rail',c,[(2.12,s*.93,.74),(2.07,s*1.18,.74),(1.89,s*1.49,.74)],.034,m['trim'],lite)
        for s in [-1,1]:
            for x in (-1.48,-.95,-.42):
                bl.cyl('A round side cover',c,.12,.04,(x,s*1.63,1.91),axis='Y',seg=N,mat=m['trim'])
                bl.cyl('A dark circular relief',c,.075,.043,(x,s*1.65,1.91),axis='Y',seg=N,mat=m['dark'])
            for z in (.60,1.24):
                row=interpolate(v.lower,z);_,r,f,w,rf,rr=row
                pts=[(1.85,s*1.12,z),(1.44,s*1.60,z),(.86,s*(w+.02),z),(-1.62,s*(w+.02),z)]
                line('A side rubbing strip',c,pts,.027,m['trim'],lite)
        return
    # Raised cheeks with narrow relief slits around front corner. No apertures.
    for s in [-1,1]:
        y=s*1.19
        # B2 has slightly taller angular bonnet than C; C has flatter rounded lid.
        h=.73 if key=='b2' else .61
        x=1.03 if key=='b2' else 1.09
        bl.box('Shoulder inspection bonnet',c,(.86,.69,h),(x,y,v.top-h/2+.08),m['paint'],bevel=.075 if key=='b2' else .12,seg=2 if lite else 3)
        plate(c,'Bonnet front door',x+.452,y,v.top-h*.49+.07,.59,h*.72,m['trim'])
        plate(c,'Bonnet front panel',x+.485,y,v.top-h*.49+.07,.48,h*.58,m['paint'])
        # Shelf ahead of the bonnet, fitted to top of lower shell.
        bl.box('Overhanging front cheek ledge',c,(.68,.69,.065),(1.62,y,1.71 if key=='b2' else 1.68),m['paint'],bevel=.06)
        # Curved slit row painted on lower shield surface, not cut through.
        row=interpolate(v.lower,1.56)
        z,r,f,w,rf,rr=row
        for i,a in enumerate([10,26,42,58,74,90]):
            a=math.radians(a)
            px=f-rf+(rf+.025)*math.cos(a); py=s*(w-rf+(rf+.025)*math.sin(a))
            angle=s*a
            bl.box('Dark oval cheek relief',c,(.035,.135,.062),(px,py,z),m['dark'],bevel=.027,seg=3,rot=(0,0,angle))
        for z in (.78,1.24):
            row=interpolate(v.lower,z);_,r,f,w,rf,rr=row
            pts=[(f-rf+(rf+.035)*math.cos(math.radians(a)),s*(w-rf+(rf+.035)*math.sin(math.radians(a))),z)
                 for a in range(30,91,10)]
            pts+=[(-1.75,s*(w+.035),z)]
            line('Curved lower side reinforcement',c,pts,.026,m['trim'],lite)
        for x in (-.6,-1.25,-1.77):
            if key=='b2':
                bl.box('B2 square side scuttle cover',c,(.19,.045,.16),(x,s*1.58,1.94),m['trim'],bevel=.013)
                bl.box('B2 dark square relief',c,(.115,.05,.09),(x,s*1.604,1.94),m['dark'],bevel=.013)
            else:
                bl.cyl('C round side scuttle cover',c,.10,.055,(x,s*1.575,1.93),axis='Y',seg=N,mat=m['trim'])
                bl.cyl('C dark round relief',c,.064,.058,(x,s*1.60,1.93),axis='Y',seg=N,mat=m['dark'])
        # small fixed foot-shaped exterior decoration beneath cheeks
        bl.cyl('Skirt foot relief',c,.10,.22,(1.15,s*1.25,.31),seg=N,mat=m['trim'])
    # Central front outlined apron, not a working opening or mechanism.
    for x,z,w,h in [(2.08,.99,1.42,.87),(2.12,.99,1.34,.73)]:
        plate(c,'Central front apron',x,0,z,w,h,m['paint'],rot=-.10)
    for s in [-1,1]:
        bar('Apron side flange',c,(2.20,s*.69,.62),(2.105,s*.69,1.48),.046,m['trim'],lite)
    for z in [.63,1.07,1.48]:
        bar('Apron horizontal flange',c,(2.19 if z<1.2 else 2.105,-.69,z),(2.19 if z<1.2 else 2.105,.69,z),.043,m['trim'],lite)

def roof_and_rear(c,key,v,m,lite=False,stage=3):
    seg=10 if lite else 20
    # Closed low-profile ventilation caps and hatches.
    for y in [-.53,.53]:
        bl.cyl('Roof vent exterior cap',c,.16,.075,(-.22,y,v.top+.036),seg=seg,mat=m['trim'],bevel=.022)
        bl.box('Roof flush hatch',c,(.46,.39,.045),(-1.20,y,v.top+.017),m['trim'],bevel=.025)
    for y in [-.72,.72]:
        bl.box('Rear hatch exterior',c,(.05,.55,.83),(-2.08,y,1.13),m['trim'],bevel=.04)
        bl.box('Rear hatch face',c,(.055,.45,.72),(-2.115,y,1.13),m['paint'],bevel=.028)
    if key!='a':
        for s in [-1,1]:
            # Follow outer roof, preserving open panoramic silhouette.
            p=[(1.29,s*1.41,v.top+.12),(.65,s*1.49,v.top+.16),(-1.53,s*1.50,v.top+.16),(-1.90,s*1.32,v.top+.15)]
            line('Roof edge handrail',c,p,.019,m['trim'],lite)
            for x,y,z in p:
                bar('Handrail stanchion',c,(x,y,z),(x,y,v.top-.035),.018,m['trim'],lite)
            bar('Bonnet upright detail',c,(1.40,s*1.48,1.73),(1.30,s*1.48,v.top+.12),.017,m['trim'],lite)
    if not lite and stage>=3:
        # Modest surface fastener relief: macro appearance, not engineering patterns.
        for s in [-1,1]:
            for x in (-1.65,-.95,-.25,.50):
                row=interpolate(v.lower,1.23)
                bl.cyl('Surface rivet impression',c,.023,.022,(x,s*(row[3]+.014),1.23),axis='Y',seg=8,mat=m['trim'])
        for y in (-.65,.65):
            for z in (.79,1.45):
                bl.cyl('Rear door hinge relief',c,.035,.04,(-2.13,y,z),axis='X',seg=10,mat=m['trim'])
