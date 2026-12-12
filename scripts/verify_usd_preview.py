"""Real media smoke test; deliberately non-evidentiary synthetic fixture."""
import json
import sys
from pathlib import Path
from pxr import Usd, UsdGeom, Sdf, Gf
from netflix_studio_engine.enterprise_foundation import sha256_file
from netflix_studio_engine.script_appearance import compile_script
from netflix_studio_engine.usd_shot_factory import make_scene
from netflix_studio_engine.lights_out_preview import enqueue, work_once, dashboard
from crushd_operations_queue import Queue

def main(root):
    root=Path(root).resolve()
    root.mkdir(parents=True,exist_ok=False)
    p=root/"actor.usda"
    stage=Usd.Stage.CreateNew(str(p))
    actor=UsdGeom.Xform.Define(stage,"/Actor")
    stage.SetDefaultPrim(actor.GetPrim())
    UsdGeom.SetStageUpAxis(stage,UsdGeom.Tokens.y)
    UsdGeom.SetStageMetersPerUnit(stage,1)
    shape=UsdGeom.Sphere.Define(stage,"/Actor/Fixture")
    shape.AddTranslateOp().Set(Gf.Vec3d(0,1,0))
    for name,values in {"wardrobe":["navy","coat"],"hair":["bun"],"makeup":["clean"]}.items():
        vs=actor.GetPrim().GetVariantSets().AddVariantSet(name)
        for value in values:
            vs.AddVariant(value);vs.SetVariantSelection(value)
            with vs.GetVariantEditContext():
                actor.GetPrim().CreateAttribute("appearance:"+name,Sdf.ValueTypeNames.String).Set(value)
                if name=="wardrobe":
                    shape.CreateDisplayColorAttr().Set([Gf.Vec3f(.1,.25,.8) if value=="navy" else Gf.Vec3f(.7,.15,.08)])
        vs.SetVariantSelection(values[0])
    stage.GetRootLayer().Save()
    digest=sha256_file(p)
    script='''INT. TEST SET - DAY 1 - MORNING
[[LIGHTING: studio]]
[[CAST_STATE: HOST_A(wardrobe="navy", hair="bun", makeup="clean")]]
HOST A
[[CAM: MEDIUM | LENS: 50mm]]
Synthetic test.
---
INT. TEST SET - DAY 2 - NIGHT
[[LIGHTING: studio]]
[[CAST_STATE: HOST_A(wardrobe="coat")]]
HOST A
[[CAM: MEDIUM | LENS: 85mm]]
Second test.
'''
    registry={"cast":{"HOST_A":{"owner_approved":True,"path":str(p),"sha256":digest,"position":[0,0,0]}},
              "cameras":{"MEDIUM":{"position":[0,2,6],"target":[0,1,0]}},"lighting":{"studio":800}}
    make_scene(compile_script(script,"TEST",{"HOST_A":"synthetic_fixture_no_voice"}),registry,root/"stages")
    q=Queue(root/"queue.sqlite3")
    try:
        job=enqueue(q,root/"stages/receipt.json",root/"preview")
        result=work_once(q)
        if result["status"]!="VERIFIED_STILL_PREVIEW":raise RuntimeError(json.dumps(result))
        if result["frames"][0]["sha256"]==result["frames"][1]["sha256"]:raise RuntimeError("Identical preview frames")
        if sha256_file(p)!=digest:raise RuntimeError("Source changed")
        if q.status()["jobs"][0]["state"]!="complete":raise RuntimeError("Queue completion missing")
        dashboard(q,root/"dashboard.html")
        print(json.dumps({"fixture":"synthetic_only","job_id":job,**result,"dashboard":str(root/"dashboard.html")},indent=2))
    finally:q.close()
if __name__=="__main__":
    main(sys.argv[1])
