"""Build rev 2 independently: layered rounded skin, front cheeks and weather covers."""
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
import bpy
from lib import bl
from spec import V,GRAY,TRIM,DARK,CANVAS,BASE
import housing,details

def build(key='a',lite=False,stage=3):
    v=V[key]
    sc=bl.reset_scene()
    root=bl.collection('IJN127_V2_'+key.upper())
    cs={n:bl.collection(n,root) for n in ('Exterior shell','Solid visual projections','Surface detail','Roof and rear')}
    m={n:bl.principled(n,x,rough=r,metal=t,srgb=True) for n,x,r,t in [
        ('paint',GRAY,.68,.10),('trim',TRIM,.67,.14),('dark',DARK,.87,0),
        ('canvas',CANVAS,.95,0),('base',BASE,.76,.09)]}
    shell=housing.shell(key,cs['Exterior shell'],v,m,lite,stage)
    details.cosmetic_tubes(cs['Solid visual projections'],key,v,m,lite,stage)
    if stage>=1:
        details.cover_features(cs['Surface detail'],key,v,m,lite,stage)
    if stage>=2:
        details.roof_and_rear(cs['Roof and rear'],key,v,m,lite,stage)
    root['scope']='Solid static non-functional visual model; no working parts.'
    root['basis']='New exterior mesh reconstructed from artwork and model photos; approximate scale.'
    return sc,root,shell
if __name__=='__main__': build()
