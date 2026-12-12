"""Blender-only USD still preview worker; no external dependencies or network calls."""
import sys
import bpy
from pathlib import Path

stage, output = sys.argv[sys.argv.index("--")+1:]
if Path(output).exists():
    raise FileExistsError(output)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.usd_import(filepath=stage)
scene=bpy.context.scene
cameras=[obj for obj in scene.objects if obj.type=="CAMERA"]
if len(cameras)!=1:
    raise RuntimeError("Expected exactly one authored USD camera")
if not any(obj.type=="MESH" for obj in scene.objects):
    raise RuntimeError("No imported mesh")
scene.camera=cameras[0]
scene.render.engine="CYCLES"
scene.cycles.device="CPU"
scene.cycles.samples=4
scene.cycles.use_denoising=True
scene.render.threads_mode="FIXED"
scene.render.threads=4
scene.render.resolution_x=320
scene.render.resolution_y=180
scene.render.resolution_percentage=100
scene.world=bpy.data.worlds.new("Preview neutral world")
scene.world.use_nodes=True
scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.2,.2,.2,1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value=.5
scene.render.image_settings.file_format="PNG"
scene.render.filepath=output
bpy.ops.render.render(write_still=True)
if not Path(output).is_file() or Path(output).stat().st_size<100:
    raise RuntimeError("No usable preview image")
