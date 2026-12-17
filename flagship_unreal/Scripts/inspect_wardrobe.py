import unreal
import os
import json
base = unreal.load_asset(os.environ["JINXD_BASE_MESH"])
outfit = unreal.load_asset(os.environ["JINXD_OUTFIT_MESH"])
if not all(isinstance(x, unreal.SkeletalMesh) for x in (base,outfit)):
    raise RuntimeError("Both assets must be skeletal meshes")
a,b = [x.get_editor_property("skeleton") for x in (base,outfit)]
if not a or not b or a.get_path_name()!=b.get_path_name():
    raise RuntimeError("Shared skeleton not verified")
unreal.log("FLAGSHIP_WARDROBE_SKELETON_MATCH: " + json.dumps({"base":base.get_path_name(),"outfit":outfit.get_path_name(),"skeleton":a.get_path_name(),"fit_verified":False}))
