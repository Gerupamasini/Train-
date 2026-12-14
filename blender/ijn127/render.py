"""Workhorse render review: multiple view directions and per-stage shell checks."""
import os,sys,math,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
import bpy
from mathutils import Vector
from spec import CAMERA, Form, load_forms
from build import build

OUT=HERE.parents[1]/"models"/"ijn127"/"review"

def setup_render(sc,direction,look,scale=8.8,size=620):
    sc.render.engine="BLENDER_WORKBENCH"
    sc.render.resolution_x=size;sc.render.resolution_y=size;sc.render.resolution_percentage=100
    sc.render.image_settings.file_format="PNG"
    ds=sc.display.shading
    ds.light="STUDIO";ds.studio_light="paint.sl";ds.color_type="MATERIAL"
    ds.show_shadows=True;ds.show_cavity=True;ds.cavity_type="BOTH"
    ds.curvature_ridge_factor=1.1;ds.curvature_valley_factor=.85
    ds.show_specular_highlight=True;ds.background_type="WORLD"
    sc.world=bpy.data.worlds.new("StudioWorld") if not sc.world else sc.world
    sc.world.color=(.82,.82,.82)
    cam=bpy.data.objects.new("ReviewCamera",bpy.data.cameras.new("ReviewCamera"))
    sc.collection.objects.link(cam)
    loc=Vector(look)+Vector(direction).normalized()*20
    cam.location=loc;cam.rotation_euler=(Vector(look)-loc).to_track_quat("-Z","Y").to_euler()
    cam.data.type="ORTHO";cam.data.ortho_scale=scale
    sc.camera=cam
    return cam

def render(sc,direction,look,filename,scale=8.8,size=620):
    cam=setup_render(sc,direction,look,scale,size)
    sc.render.filepath=str(filename)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam,do_unlink=True)

VIEWS=[
    ("drawing",CAMERA,(1.45,0,.9),9.4),
    ("side",(0,1,.08),(1.6,0,.9),9.6),
    ("front",(1,0,.12),(.8,0,.9),5.3),
    ("rear",(-1,1,.65),(1.45,0,.9),9.4),
    ("top",(0,.01,1),(1.6,0,.8),9.6)
]

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    # Output final in five views. Iteration shell views are stored in scratch folder
    # during checking, and collated in the review contact sheet.
    fit=json.loads((HERE/"fit.json").read_text())
    for key,history in fit["history"].items():
        for step in history:
            f=Form(**step["params"])
            sc,root,shell=build(key,form=f,detail=False)
            render(sc,CAMERA,(0,0,f.base+f.height*.5),OUT/f"{key}_stage{step['stage']}.png",scale=6.25,size=360)
        sc,root,shell=build(key)
        for name,direction,look,scale in VIEWS:
            render(sc,direction,look,OUT/f"{key}_{name}.png",scale=scale,size=620)
if __name__=="__main__":main()
