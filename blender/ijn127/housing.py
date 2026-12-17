"""Closed cosmetic shell using distinct multi-section contours."""
import bpy, bmesh, math
from lib import bl
from spec import outline, interpolate

def loft(name,coll,rings,mat,smooth=48):
    n=len(rings[0]); verts=sum(rings,[])
    faces=[tuple(reversed(range(n)))]
    for j in range(len(rings)-1):
        for i in range(n):
            k=(i+1)%n; faces.append((j*n+i,j*n+k,(j+1)*n+k,(j+1)*n+i))
    faces.append(tuple(range((len(rings)-1)*n,len(rings)*n)))
    me=bpy.data.meshes.new(name); me.from_pydata(verts,[],faces); me.update()
    ob=bpy.data.objects.new(name,me);coll.objects.link(ob);me.materials.append(mat)
    bl.shade(ob,smooth)
    return ob

def shell(key,coll,v,m,lite=False,stage=3):
    n=5 if lite else 14
    lo=v.lower
    up=v.upper
    if stage==0:
        # initial control geometry, deliberately more box-like
        lo=tuple((z,r,f,w,rf*.52,rr*.7) for z,r,f,w,rf,rr in lo)
    if stage<=1 and key!='a':
        up=tuple((z,r,f+.22,w+.13,rf,rr) for z,r,f,w,rf,rr in up)
    lower=loft('Lower rounded exterior skirt',coll,[outline(r,n) for r in lo],m['paint'])
    upper=loft('Separate raked upper exterior shield',coll,[outline(r,n) for r in up],m['paint'])
    if key=='a':
        bl.cyl('Thin deck rim - decorative',coll,v.ring,.07,(0,0,.055),seg=40 if lite else 80,mat=m['base'])
        bl.cyl('Low circular skirt',coll,1.58,.17,(0,0,.14),seg=40 if lite else 80,mat=m['base'])
    else:
        for z,r,h in [( .10,v.ring,.17),(.22,v.ring*.99,.12),(.30,v.ring*.96,.10)]:
            bl.cyl('Visible plinth band',coll,r,h,(0,0,z),seg=36 if lite else 72,mat=m['base'],bevel=.025)
    return lower

def contour_strip(name,coll,rows,z,offset,height,m,lite=False):
    row=interpolate(rows,z); _,r,f,w,rf,rr=row
    n=5 if lite else 12
    inner=(z-height/2,r+.012,f-.012,w-.012,rf,rr)
    outer=(z-height/2,r-offset,f+offset,w+offset,rf+offset,rr+offset)
    outertop=(z+height/2,*outer[1:])
    innertop=(z+height/2,*inner[1:])
    # contour strip is an exterior relief ring; solid narrow local band.
    return loft(name,coll,[outline(inner,n),outline(outer,n),outline(outertop,n),outline(innertop,n)],m,50)
