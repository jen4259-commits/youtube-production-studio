import unreal
import json
import os
path = os.environ["JINXD_SKELETAL_MESH"]
mesh = unreal.load_asset(path)
if not isinstance(mesh, unreal.SkeletalMesh):
    raise RuntimeError("Expected skeletal mesh")
skeleton = mesh.get_editor_property("skeleton")
if not skeleton:
    raise RuntimeError("Skeleton missing")
morphs = mesh.get_editor_property("morph_targets")
unreal.log("FLAGSHIP_RIG_INVENTORY: " + json.dumps({"mesh":path,"skeleton":skeleton.get_path_name(),"morph_targets":[m.get_name() for m in morphs]}))
