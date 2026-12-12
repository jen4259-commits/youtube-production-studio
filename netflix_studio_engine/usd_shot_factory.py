"""Private, checksum-bound OpenUSD shot factory. No voice synthesis, publication or paid calls."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import re
import shutil
import subprocess
from pathlib import Path
from .enterprise_foundation import sha256_file, media_proof
from .script_appearance import compile_script
from .studio_controls import dependency_order

ID=re.compile(r"[A-Za-z0-9_-]{1,100}")
def checked(path,digest):
    p=Path(path).resolve(strict=True)
    if not p.is_file() or not re.fullmatch(r"[a-f0-9]{64}",digest) or sha256_file(p)!=digest:
        raise ValueError("Asset missing or checksum mismatch")
    return p

def run(args,timeout=600):
    return subprocess.run([str(a) for a in args],check=True,capture_output=True,text=True,timeout=timeout)

def make_scene(plan,registry,destination):
    """Compose only explicit, approved self-contained USD assets. No synthetic stand-ins."""
    from pxr import Usd,UsdGeom,UsdLux,Sdf,Gf
    root=Path(destination).resolve()
    if root.exists(): raise FileExistsError(root)
    if plan.get("status")!="PLAN_ONLY" or not plan.get("shots"): raise ValueError("Expected compiled plan")
    dependency_order()
    shots=[]
    # Validate inputs before writing any stage.
    for shot in plan["shots"]:
        if not ID.fullmatch(shot["shot_id"]): raise ValueError("Invalid shot ID")
        actors=[]
        for role,appearance in shot["appearance_overrides"].items():
            asset=registry["cast"][role]
            if asset.get("owner_approved") is not True: raise ValueError("Unapproved cast asset")
            path=checked(asset["path"],asset["sha256"])
            st=Usd.Stage.Open(str(path))
            if not st or not st.GetDefaultPrim(): raise ValueError("USD default prim missing")
            if len(st.GetUsedLayers())!=2: # root plus anonymous session; reject external composition
                raise ValueError("Asset requires unsupported external layers")
            for prim in st.TraverseAll():
                for attr in prim.GetAttributes():
                    if attr.GetTypeName() in (Sdf.ValueTypeNames.Asset,Sdf.ValueTypeNames.AssetArray):
                        raise ValueError("External asset-valued attribute requires dependency validation")
            variants=st.GetDefaultPrim().GetVariantSets()
            for category,value in appearance.items():
                if category not in variants.GetNames() or value not in variants.GetVariantSet(category).GetVariantNames():
                    raise ValueError("Unapproved or absent appearance variant: "+category)
            pos=asset["position"]
            if len(pos)!=3 or any(not isinstance(v,(float,int)) or not math.isfinite(v) or abs(v)>10000 for v in pos):
                raise ValueError("Invalid actor position")
            actors.append((role,path,asset["sha256"],appearance,pos))
        cam=registry["cameras"][shot["camera"]["rig"]]
        for key in ("position","target"):
            if len(cam[key])!=3 or any(not isinstance(v,(int,float)) or not math.isfinite(v) or abs(v)>10000 for v in cam[key]):
                raise ValueError("Invalid camera")
        if cam["position"]==cam["target"]: raise ValueError("Degenerate camera")
        light=registry["lighting"][shot["lighting"]]
        if not isinstance(light,(float,int)) or not math.isfinite(light) or not 0<light<=100000:
            raise ValueError("Invalid lighting")
        shots.append((shot,actors,cam,light))
    root.mkdir(parents=True)
    receipts=[]
    for shot,actors,cam,light in shots:
        folder=root/shot["shot_id"];folder.mkdir()
        base=Usd.Stage.CreateNew(str(folder/"base.usda"))
        world=UsdGeom.Xform.Define(base,"/World")
        base.SetDefaultPrim(world.GetPrim())
        UsdGeom.SetStageUpAxis(base,UsdGeom.Tokens.y);UsdGeom.SetStageMetersPerUnit(base,1)
        for i,(role,path,digest,appearance,pos) in enumerate(actors):
            # Copy verified bytes so the shot bundle is portable and independent of source paths.
            local=folder/(digest+path.suffix.lower())
            if not local.exists(): shutil.copyfile(path,local)
            checked(local,digest)
            x=UsdGeom.Xform.Define(base,f"/World/Actor_{i}")
            x.AddTranslateOp().Set(Gf.Vec3d(*pos))
            actor=base.DefinePrim(f"/World/Actor_{i}/Character")
            actor.GetReferences().AddReference("./"+local.name)
            actor.SetCustomDataByKey("studioRole",role)
        base.GetRootLayer().Save()
        layer=Sdf.Layer.CreateNew(str(folder/"shot.usda"))
        layer.subLayerPaths=["./base.usda"]
        st=Usd.Stage.Open(layer)
        for i,(_,_,_,appearance,_) in enumerate(actors):
            prim=st.GetPrimAtPath(f"/World/Actor_{i}/Character")
            for category,value in appearance.items():
                if not prim.GetVariantSets().GetVariantSet(category).SetVariantSelection(value):
                    raise ValueError("Variant authoring failed")
        camera=UsdGeom.Camera.Define(st,"/World/Camera")
        camera.GetFocalLengthAttr().Set(float(shot["camera"]["focal_length_mm"]))
        camera.AddTransformOp().Set(Gf.Matrix4d().SetLookAt(Gf.Vec3d(*cam["position"]),Gf.Vec3d(*cam["target"]),Gf.Vec3d(0,1,0)).GetInverse())
        lamp=UsdLux.SphereLight.Define(st,"/World/Key")
        lamp.GetIntensityAttr().Set(float(light))
        lamp.AddTranslateOp().Set(Gf.Vec3d(3,5,4))
        st.GetRootLayer().Save()
        reopened=Usd.Stage.Open(str(folder/"shot.usda"))
        if not reopened or not reopened.GetPrimAtPath("/World/Camera"): raise RuntimeError("USD reopen failed")
        for i,(_,_,_,appearance,_) in enumerate(actors):
            p=reopened.GetPrimAtPath(f"/World/Actor_{i}/Character")
            for category,value in appearance.items():
                if p.GetVariantSets().GetVariantSet(category).GetVariantSelection()!=value:
                    raise RuntimeError("Variant verification failed")
        files={p.name:sha256_file(p) for p in folder.iterdir() if p.is_file()}
        receipts.append({"shot_id":shot["shot_id"],"stage":str(folder/"shot.usda"),"files":files,
                         "status":"USD_COMPOSED","speech_timing":shot["speech_timing"]})
    result={"status":"USD_COMPOSED_ONLY","publication_authorized":False,"paid_credits_used":0,
            "shots":receipts,"script_sha256":plan["script_sha256"]}
    (root/"receipt.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("script",type=Path);p.add_argument("--episode",required=True)
    p.add_argument("--voices",type=Path,required=True);p.add_argument("--registry",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    plan=compile_script(a.script.read_text(),a.episode,json.loads(a.voices.read_text()))
    print(json.dumps(make_scene(plan,json.loads(a.registry.read_text()),a.out),indent=2))
    return 0
if __name__=="__main__":
    raise SystemExit(main())
