"""Verify GLB structure, buffers, triangle reduction, and Blender reimport."""
import json,struct,sys
from pathlib import Path
here=Path(__file__).resolve().parent
out=here.parents[1]/"models"/"ijn127"
def inspect(p):
    b=p.read_bytes()
    magic,version,total=struct.unpack_from("<4sII",b)
    assert (magic,version,total)==(b"glTF",2,len(b))
    size,kind=struct.unpack_from("<I4s",b,12)
    assert kind==b"JSON"
    d=json.loads(b[20:20+size]); off=20+size
    blen,btype=struct.unpack_from("<I4s",b,off)
    assert btype==b"BIN\x00" and off+8+blen==len(b)
    assert d["buffers"][0]["byteLength"]<=blen
    for bv in d.get("bufferViews",[]):
        assert bv.get("byteOffset",0)+bv["byteLength"]<=blen
    assert d["asset"]["version"]=="2.0"
    triangles=0
    for mesh in d["meshes"]:
        for pr in mesh["primitives"]:
            assert pr.get("mode",4)==4
            assert "POSITION" in pr["attributes"]
            a=d["accessors"][pr["indices"]]
            assert a["count"]%3==0
            triangles+=a["count"]//3
    assert triangles>0
    return {"triangles":triangles,"bytes":len(b),"materials":len(d.get("materials",[])),"nodes":len(d.get("nodes",[]))}
def main():
    report={}
    for key in ("a","b2","c"):
        full=out/"game"/f"ijn127_{key}.glb";lite=out/"game"/f"ijn127_{key}_lod1.glb"
        a,b=inspect(full),inspect(lite)
        assert a["triangles"]>b["triangles"] and a["bytes"]>b["bytes"]
        report[full.name]=a;report[lite.name]=b
    try:
        import bpy
    except ImportError:
        bpy=None
    if bpy:
        for p in sorted((out/"game").glob("*.glb")):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.import_scene.gltf(filepath=str(p))
            meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
            assert meshes and all(o.data.vertices for o in meshes)
            report[p.name]["blender_reimport"]="PASS"
        for p in sorted(out.glob("*.blend")):
            bpy.ops.wm.open_mainfile(filepath=str(p))
            assert any(o.type=="MESH" for o in bpy.context.scene.objects)
            report[p.name]={"blender_reopen":"PASS"}
    (out/"review"/"validation.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
