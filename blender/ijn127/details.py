"""Cosmetic solid exterior details. No working mechanism, bore or interior."""
import math
import bpy,bmesh
from lib import bl
from spec import footprint

def front_x(f,z):
    z=(z-f.base)/f.height
    if z<=.43:return f.length/2
    if z<=.82:return f.length/2-f.rake*.68*(z-.43)/.39
    return f.length/2-f.rake*(.68+.32*min(1,(z-.82)/.18))

def tube(name,coll,points,rad,mat,lite):
    return bl.curve_mesh(name,coll,points,rad,mat,res=4 if lite else 6)

def flange_x(coll,name,x,y,z,rad,depth,mat,lite):
    return bl.cyl(name,coll,rad,depth,(x,y,z),axis="X",seg=12 if lite else 24,mat=mat,bevel=.006)

def fake_barrel(coll,key,f,m,lite):
    z=f.base+f.height*.58
    for i,y in enumerate([-f.spacing/2,f.spacing/2]):
        x=front_x(f,z)-.015
        # Single capped visual mesh with tapered exterior segments; no hollow channel.
        # The dark face is a painted circular badge, not an opening.
        d=f.projection
        seg=12 if lite else 24
        radii=[(0,.19),(.18,.17),(.60,.145),(.66,.13),(1.30,.112),(d-.09,.083),(d,.092)]
        verts=[]
        for a,r in radii:
            for k in range(seg):
                phi=2*math.pi*k/seg
                verts.append((x+a,y+r*math.cos(phi),z+r*math.sin(phi)))
        faces=[tuple(range(seg-1,-1,-1))]
        for j in range(len(radii)-1):
            for k in range(seg):
                kk=(k+1)%seg;faces.append((j*seg+k,j*seg+kk,(j+1)*seg+kk,(j+1)*seg+k))
        faces.append(tuple((len(radii)-1)*seg+k for k in range(seg)))
        me=bpy.data.meshes.new(f"DisplayTube_{i}")
        me.from_pydata(verts,[],faces);me.update()
        bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(me);bm.free()
        ob=bpy.data.objects.new(me.name,me);coll.objects.link(ob);me.materials.append(m["paint"]);bl.shade(ob,35)
        flange_x(coll,f"TipSolid_{i}",x+d+.005,y,z,.074,.012,m["dark"],lite)
        # Decorative sleeve/cloth shroud and seam rings; near the outer panel.
        flange_x(coll,f"Shroud_{i}",x+.02,y,z,.20,.22,m["canvas"],lite)
        if not lite:
            for k in range(3):
                flange_x(coll,f"ShroudSeam_{i}_{k}",x-.055+k*.066,y,z,.205,.018,m["canvas_dark"],lite)

def surface_patch(coll,name,f,center_y,zc,w,h,mat,offset=.018,n=14):
    # Flat painted relief following the raked outer surface; no cutout.
    pts=bl.rrect(w,h,min(w*.42,h*.22),seg=max(2,n//4),cx=center_y,cy=zc)
    verts=[(front_x(f,z)+offset,y,z) for y,z in pts]
    me=bpy.data.meshes.new(name);me.from_pydata(verts,[],[list(range(len(verts)))]);me.update()
    ob=bpy.data.objects.new(name,me);coll.objects.link(ob);me.materials.append(mat)
    return ob

def face_details(coll,key,f,m,lite):
    z=f.base+f.height*.61
    for i,y in enumerate([-f.spacing/2,f.spacing/2]):
        # Recess-like colour relief with surrounding grey rim.
        w=.48 if key=="a" else .59;h=f.height*(.56 if key=="a" else .71)
        zc=f.base+f.height*.59
        surface_patch(coll,f"PortRim_{i}",f,y,zc,w,h,m["trim"],.035)
        surface_patch(coll,f"PortShadow_{i}",f,y,zc,w*.76,h*.87,m["dark"],.046)
    # A-type smaller frontal sight plates, B2 characteristic raised curved hoods,
    # C-type low ledges and paired shutter faces.
    for s in [-1,1]:
        y=s*(f.width/2-.40);x=f.length/2
        if key=="a":
            surface_patch(coll,f"FrontSight_{s}",f,y,f.base+f.height*.59,.31,.44,m["trim"],.05)
            surface_patch(coll,f"SightPane_{s}",f,y,f.base+f.height*.59,.23,.34,m["glass"],.065)
        elif key=="b2":
            # Brow towards the front, broad slightly raised box blending into roof.
            zt=f.base+f.height
            pts=[(x-f.rake-.55,zt-.18),(x-f.rake-.5,zt+.10),(x-f.rake+.33,zt+.10),
                 (x-f.rake+.55,zt-.03),(x-f.rake+.71,zt-.28),(x-.16,f.base+f.height*.45),
                 (x-.43,f.base+f.height*.42),(x-f.rake-.42,zt-.23)]
            bl.prism(f"RaisedSightHood_{s}",coll,pts,"XZ",y-.30,y+.30,m["paint"],bevel=.025)
            # dark sight relief facing forward, angled with brow.
            xx=x-f.rake+.78; zz=zt-.23
            bl.box(f"SightFrame_{s}",coll,(.075,.45,.35),(xx,y,zz),m["trim"],bevel=.015,rot=(0,-.38,0))
            bl.box(f"SightPane_{s}",coll,(.08,.34,.25),(xx+.025,y,zz),m["glass"],bevel=.012,rot=(0,-.38,0))
            bl.box(f"SightShutter_{s}",coll,(.30,.43,.045),(xx+.14,y,zz-.22),m["paint"],bevel=.016)
        else:
            zt=f.base+f.height
            xx=x-f.rake+.30; zz=zt-.30
            bl.box(f"SightPlatform_{s}",coll,(.62,.60,.09),(xx+.07,y,zz-.20),m["paint"],bevel=.035)
            bl.box(f"SightFrame_{s}",coll,(.09,.45,.41),(xx,y,zz),m["trim"],bevel=.022,rot=(0,-.38,0))
            bl.box(f"SightPane_{s}",coll,(.096,.34,.30),(xx+.03,y,zz),m["glass"],bevel=.013,rot=(0,-.38,0))
            if not lite:
                bl.box(f"SightShutter_{s}",coll,(.26,.45,.04),(xx+.13,y,zz-.22),m["paint"],bevel=.012)

def side_details(coll,key,f,m,lite):
    half=f.width/2;L=f.length;z0=f.base;H=f.height
    for s in [-1,1]:
        y=s*(half+.008)
        # Closed side hatches: circular A/C, rectangular B2.
        for i,x in enumerate([-L*.31,-L*.06,L*.20]):
            z=z0+H*.67
            if key=="b2":
                bl.box(f"WindowFrame_{s}_{i}",coll,(.34,.045,.23),(x,y,z),m["trim"],bevel=.035)
                bl.box(f"WindowCover_{s}_{i}",coll,(.28,.058,.18),(x,y+s*.026,z),m["paint"],bevel=.026)
            else:
                bl.cyl(f"WindowFrame_{s}_{i}",coll,.135,.042,(x,y,z),axis="Y",seg=16 if lite else 24,mat=m["trim"],bevel=.007)
                bl.cyl(f"WindowCover_{s}_{i}",coll,.108,.058,(x,y+s*.024,z),axis="Y",seg=16 if lite else 24,mat=m["paint"],bevel=.007)
            if not lite:
                bl.box(f"WindowHinge_{s}_{i}",coll,(.13,.045,.035),(x,y+s*.041,z+.14),m["trim"],bevel=.006)
        # Side bands: A has vertical transverse belts; B2/C two longitudinal frames.
        if key=="a":
            for j,x in enumerate([-.22,.12,.41]):
                bl.box(f"TransverseBandSide_{s}_{j}",coll,(.075,.055,H*.91),(x,y,z0+H*.47),m["trim"],bevel=.007)
        else:
            for j,z in enumerate([z0+H*.24,z0+H*.47]):
                path=[(front_x(f,z)-.06,s*(half-.30),z),(front_x(f,z)-.16,s*(half-.09),z),(L*.30,y+s*.035,z),(-L*.27,y+s*.035,z),(-L*.39,s*(half-.1),z)]
                tube(f"SideFrame_{s}_{j}",coll,path,.024,m["trim"],lite)
        if not lite:
            # Fine steel handrail and short stanchions.
            z=z0+H*.56
            path=[(L*.30,y+s*.065,z),(-L*.40,y+s*.065,z)]
            tube(f"SideHandrail_{s}",coll,path,.014,m["trim"],lite)
            for i in range(6):
                x=L*.29-i*L*.135
                tube(f"RailStanchion_{s}_{i}",coll,[(x,y,z),(x,y+s*.07,z)],.012,m["trim"],lite)
            # Rear steps; based on the visible aft ladder in A drawing, inferred on others.
            if key=="a":
                for j in range(5):
                    zz=z0+.22+j*H*.15
                    x=-L*.39
                    tube(f"AftStep_{s}_{j}",coll,[(x-.12,y,zz),(x-.12,y+s*.11,zz),(x+.12,y+s*.11,zz),(x+.12,y,zz)],.014,m["trim"],lite)
    if key=="a":
        for j,x in enumerate([-.22,.12,.41]):
            if x< f.length/2-f.rake-.04:
                bl.box(f"TransverseRoofBand_{j}",coll,(.075,f.width-.10,.045),(x,0,z0+H+.008),m["trim"],bevel=.007)

def roof_details(coll,key,f,m,lite):
    z=f.base+f.height
    L=f.length; W=f.width
    if key=="a":
        locs=[(-.86,-.65),(-.77,.68),(-1.53,.02)]
    elif key=="b2":
        locs=[(-1.65,-.66),(-1.65,.66),(-.65,-.68),(-.65,.68),(.15,-.7),(.15,.70)]
    else:
        locs=[(-1.55,-.70),(-1.55,.70),(-.55,-.72),(-.55,.72),(.42,-.75),(.42,.75)]
    for i,(x,y) in enumerate(locs):
        bl.cyl(f"VentBase_{i}",coll,.12,.045,(x,y,z+.02),seg=12 if lite else 24,mat=m["trim"],bevel=.007)
        bl.cyl(f"VentCap_{i}",coll,.095,.029,(x,y,z+.053),seg=12 if lite else 24,mat=m["paint"],bevel=.009)
    if key!="a" and not lite:
        # Rail along the rear and longitudinal roof edges, ending clear of the front slope.
        pts=footprint(-L/2+.10,L/2-f.rake-.11,W/2-.1,f.corner*.8,f.rear_corner*.93,steps=5)
        # Rim is deliberately interrupted at forward side.
        rail=[(x,y,z+.09) for x,y in pts if x < L/2-f.rake-.20]
        if len(rail)>2:tube("RoofPerimeterRail",coll,rail,.014,m["trim"],False)
        for i,(x,y,_) in enumerate(rail[::3]):
            tube(f"RoofRailStanchion_{i}",coll,[(x,y,z+.01),(x,y,z+.09)],.012,m["trim"],False)
        for s in [-1,1]:
            tube(f"RoofCanopySupport_{s}",coll,[(-1.20,s*.55,z),(-1.20,s*.55,z+.12),(-.24,s*.55,z+.12),(-.24,s*.55,z)],.016,m["trim"],False)
