"""python3 blender/ijn127/export.py
Also works via blender -b --python blender/ijn127/export.py (embedded bpy).
"""
import sys,os,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
import bpy
from build import build
from render import setup_render
from spec import CAMERA
OUT=HERE.parents[1]/"models"/"ijn127"

def export():
    bpy.context.preferences.filepaths.save_version=0
    report={}
    (OUT/"game").mkdir(parents=True,exist_ok=True)
    for key in ("a","b2","c"):
        for lite in (False,True):
            sc,root,shell=build(key,lite)
            objects=[o for o in sc.objects if o.type=="MESH"]
            for o in objects:o.select_set(True)
            name=f"ijn127_{key}"+("_lod1" if lite else "")
            file=OUT/"game"/(name+".glb")
            bpy.ops.export_scene.gltf(filepath=str(file),export_format="GLB",use_selection=True,
                                       export_cameras=False,export_lights=False,export_apply=True)
            counts=0
            for o in objects:
                o.data.calc_loop_triangles(); counts+=len(o.data.loop_triangles)
            report[name]={"bytes":file.stat().st_size,"mesh_objects":len(objects),"triangles":counts}
            if not lite:
                setup_render(sc,CAMERA,(1.5,0,1.1),8.85)
                bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(name+".blend")),compress=True)
    (OUT/"review"/"asset_stats.json").write_text(json.dumps(report,indent=2)+"\n")
if __name__=="__main__":export()
