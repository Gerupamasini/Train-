"""Build static, editable exterior display meshes; no interior or working parts."""
import os,sys
HERE=os.path.dirname(os.path.abspath(__file__))
for p in (HERE,os.path.dirname(HERE)):
    if p not in sys.path: sys.path.insert(0,p)
import bpy
from lib import bl
from spec import load_forms, GRAY, DARK, CANVAS
import housing,details

def build(key="a",lite=False,form=None,detail=True):
    sc=bl.reset_scene()
    form=form or load_forms()[key]
    root=bl.collection("IJN127_"+key.upper())
    cols={k:bl.collection(f"COL_{k}",root) for k in ["Housing","Base","DisplayTubes","Face","Sides","Roof"]}
    m={
        "paint":bl.principled("NavalGrey",GRAY,rough=.62,metal=.12,srgb=True),
        "trim":bl.principled("GreyFrames",(89,96,99),rough=.6,metal=.16,srgb=True),
        "dark":bl.principled("DarkRelief",DARK,rough=.78,srgb=True),
        "glass":bl.principled("SightDark",(35,42,46),rough=.35,metal=.05,srgb=True),
        "canvas":bl.principled("CanvasShroud",CANVAS,rough=.92,srgb=True),
        "canvas_dark":bl.principled("CanvasSeams",(109,109,101),rough=.92,srgb=True),
        "base":bl.principled("DeckRing",(82,91,94),rough=.75,metal=.12,srgb=True),
    }
    shell=housing.shell("Gunhouse_Exterior",cols["Housing"],form,m["paint"],steps=5 if lite else 9)
    housing.plinth(key,cols["Base"],form,m["base"],lite)
    if detail:
        details.fake_barrel(cols["DisplayTubes"],key,form,m,lite)
        details.face_details(cols["Face"],key,form,m,lite)
        details.side_details(cols["Sides"],key,form,m,lite)
        details.roof_details(cols["Roof"],key,form,m,lite)
    # Static visual asset: origin deck center; deliberately no working mechanism.
    root["historical_variant"]=key
    root["scale_note"]="Nominal viewer proportions, not measured dimensions."
    root["asset_scope"]="Solid cosmetic exterior display model."
    return sc,root,shell

if __name__=="__main__":
    build()
