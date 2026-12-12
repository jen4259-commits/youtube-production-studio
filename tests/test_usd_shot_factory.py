import json
import tempfile
import unittest
from pathlib import Path
from netflix_studio_engine.enterprise_foundation import sha256_file
from netflix_studio_engine.script_appearance import compile_script
from netflix_studio_engine.usd_shot_factory import make_scene
try:
    from pxr import Usd, UsdGeom, Gf
except ImportError:
    Usd=None

SCRIPT='''INT. TEST SET - DAY 1 - MORNING
[[LIGHTING: studio]]
[[CAST_STATE: HOST_A(wardrobe="navy", hair="bun", makeup="clean")]]
HOST A (calm)
[[CAM: MEDIUM | LENS: 50mm]]
Synthetic test line.
---
INT. TEST SET - DAY 2 - NIGHT
[[LIGHTING: studio]]
[[CAST_STATE: HOST_A(wardrobe="coat")]]
HOST A
[[CAM: MEDIUM | LENS: 85mm]]
Another synthetic test line.
'''

@unittest.skipUnless(Usd,"OpenUSD required")
class USDFactoryTests(unittest.TestCase):
    def test_real_layered_variants_and_camera(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"actor.usda"
            st=Usd.Stage.CreateNew(str(p))
            actor=UsdGeom.Xform.Define(st,"/Actor")
            st.SetDefaultPrim(actor.GetPrim())
            UsdGeom.SetStageUpAxis(st,UsdGeom.Tokens.y)
            UsdGeom.SetStageMetersPerUnit(st,1)
            UsdGeom.Sphere.Define(st,"/Actor/Fixture")
            for name,values in {"wardrobe":["navy","coat"],"hair":["bun"],"makeup":["clean"]}.items():
                variants=actor.GetPrim().GetVariantSets().AddVariantSet(name)
                for value in values:
                    variants.AddVariant(value); variants.SetVariantSelection(value)
                    with variants.GetVariantEditContext():
                        actor.GetPrim().CreateAttribute("appearance:"+name, __import__("pxr.Sdf",fromlist=["Sdf"]).ValueTypeNames.String).Set(value)
                variants.SetVariantSelection(values[0])
            st.GetRootLayer().Save()
            digest=sha256_file(p)
            registry={"cast":{"HOST_A":{"owner_approved":True,"path":str(p),"sha256":digest,"position":[0,0,0]}},
                      "cameras":{"MEDIUM":{"position":[0,2,6],"target":[0,1,0]}},"lighting":{"studio":800}}
            plan=compile_script(SCRIPT,"TEST",{"HOST_A":"synthetic_fixture_not_real_cast"})
            r=make_scene(plan,registry,Path(tmp)/"out")
            self.assertFalse(r["publication_authorized"])
            self.assertEqual(len(r["shots"]),2)
            for row,variant,lens in zip(r["shots"],["navy","coat"],[50,85]):
                stage=Usd.Stage.Open(row["stage"])
                self.assertEqual(stage.GetPrimAtPath("/World/Actor_0/Character").GetVariantSet("wardrobe").GetVariantSelection(),variant)
                self.assertEqual(UsdGeom.Camera(stage.GetPrimAtPath("/World/Camera")).GetFocalLengthAttr().Get(),lens)
                for name,d in row["files"].items():
                    self.assertEqual(sha256_file(Path(row["stage"]).parent/name),d)
            self.assertEqual(sha256_file(p),digest)
            registry["cast"]["HOST_A"]["owner_approved"]=False
            with self.assertRaises(ValueError): make_scene(plan,registry,Path(tmp)/"blocked")
