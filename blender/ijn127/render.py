"""Workhorse render review: multiple view directions and per-stage shell checks."""
import os,sys,math,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
import bpy
from mathutils import Vector
from spec import CAMERA, V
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
    ("drawing",CAMERA,(1.5,0,1.10),8.85),
    ("side",(0,1,0),(1.5,0,1.12),9.3),
    ("front",(1,0,.03),(.8,0,1.15),4.95),
    ("rear",(-1,1,.52),(1.1,0,1.0),9.0),
    ("top",(0,.001,1),(1.5,0,1.0),9.3),
    ("high",(1.1,1.45,.9),(1.5,0,1.0),9.3),
]
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    for key in V:
        for stage in range(4):
            sc,root,shell=build(key,stage=stage)
            render(sc,CAMERA,(1.5,0,1.1),OUT/f"{key}_stage{stage}.png",scale=8.85,size=470)
        sc,root,shell=build(key)
        for name,direction,look,scale in VIEWS:
            render(sc,direction,look,OUT/f"{key}_{name}.png",scale=scale,size=660)
if __name__=="__main__":main()
