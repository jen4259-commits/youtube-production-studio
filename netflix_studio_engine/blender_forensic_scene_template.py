"""Headless Blender Forensic Spatial Layout Template (Rule 16 Compliant).
Run headless: blender --background --python blender_forensic_scene_template.py
Every rendered frame MUST carry burned-in 'ILLUSTRATION - NOT ACTUAL FOOTAGE' via FFmpeg.
"""
try:
    import bpy
except ImportError:
    bpy = None

def build_scene():
    if bpy is None:
        return {"status": "TEMPLATE_READY_RUN_INSIDE_BLENDER", "disclosure": "ILLUSTRATION - NOT ACTUAL FOOTAGE"}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.view_settings.view_transform = "AgX"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, 0))
    bpy.ops.object.camera_add(location=(6, -6, 3.5), rotation=(1.1, 0, 0.78))
    scene.camera = bpy.context.active_object
    return {"status": "SCENE_BUILT", "disclosure": "ILLUSTRATION - NOT ACTUAL FOOTAGE"}

if __name__ == "__main__":
    print(build_scene())
