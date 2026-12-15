"""CPU-safe Blender scene assembly from explicitly supplied model packages."""
import bpy,sys,json
from pathlib import Path
args=sys.argv[sys.argv.index("--")+1:]
spec=json.loads(Path(args[0]).read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
for item in spec["objects"]:
 path=Path(item["blend"]).resolve()
 if not path.is_file(): raise FileNotFoundError(path)
 with bpy.data.libraries.load(str(path),link=False) as (src,dst):
  dst.objects=src.objects
 objects=[o for o in dst.objects if o is not None]
 if not any(o.type=="MESH" for o in objects): raise ValueError("missing mesh")
 for o in objects:
  bpy.context.scene.collection.objects.link(o)
  if o.parent is None: o.location+=__import__("mathutils").Vector(item["position"])
bpy.ops.wm.save_as_mainfile(filepath=str(Path(args[1]).resolve()))
print("SCENE_SAVED")
