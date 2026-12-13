import os
import sys
import json
import subprocess
import bpy

def configure_metal_guardrails():
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.render.threads_mode = 'FIXED'
    scene.render.threads = 3
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.fps = 24
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'

    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for device in prefs.devices:
        device.use = True
    scene.cycles.device = 'GPU'

def build_cinema_stage(glb_path, preset="netflix"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    configure_metal_guardrails()
    scene = bpy.context.scene

    # Import GLB Character/Scene
    if glb_path and os.path.exists(glb_path):
        bpy.ops.import_scene.gltf(filepath=glb_path)

    # Studio Cyclorama Floor
    bpy.ops.mesh.primitive_plane_add(size=20, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.name = "Studio_Floor"
    mat = bpy.data.materials.new("CycloramaMat")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.04, 0.045, 0.055, 1.0) if preset == "netflix" else (0.18, 0.2, 0.24, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.65
    floor.data.materials.append(mat)

    # Three-Point Cinema Lighting
    def add_area_light(name, loc, rot, energy, color, size=2.5):
        bpy.ops.object.light_add(type='AREA', location=loc, rotation=rot)
        l = bpy.context.active_object
        l.name = name
        l.data.energy = energy
        l.data.color = color
        l.data.size = size
        return l

    if preset == "netflix":
        add_area_light("Key_Light", (2.5, -2.5, 2.8), (1.05, 0, 0.78), 320, (1.0, 0.88, 0.75))
        add_area_light("Fill_Light", (-2.8, -2.0, 1.8), (1.2, 0, -0.85), 60, (0.35, 0.55, 0.85), size=4.0)
        add_area_light("Rim_Light", (0.0, 2.8, 2.6), (-1.0, 0, 0), 450, (0.2, 0.75, 1.0), size=1.8)
    else:
        add_area_light("Key_Light", (2.5, -2.5, 2.8), (1.05, 0, 0.78), 420, (1.0, 0.94, 0.86))
        add_area_light("Fill_Light", (-2.5, -2.2, 2.0), (1.15, 0, -0.8), 180, (0.75, 0.85, 1.0), size=4.0)
        add_area_light("Rim_Light", (0.0, 2.6, 2.5), (-1.05, 0, 0), 380, (1.0, 0.96, 0.88), size=2.0)

    # Cinema Camera with 50mm Depth of Field
    bpy.ops.object.camera_add(location=(0.0, -3.2, 1.35), rotation=(1.48, 0, 0))
    cam = bpy.context.active_object
    cam.name = "Cinema_Cam"
    cam.data.lens = 50
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = 3.2
    cam.data.dof.aperture_fstop = 2.8
    scene.camera = cam

    # Subtle Retention Push-In Move (Frames 1 to 72 = 3 Seconds @ 24fps)
    scene.frame_start = 1
    scene.frame_end = 72
    scene.frame_set(1)
    cam.location = (0.0, -3.4, 1.35)
    cam.keyframe_insert(data_path="location", frame=1)
    scene.frame_set(72)
    cam.location = (0.0, -2.75, 1.38)
    cam.keyframe_insert(data_path="location", frame=72)

def main():
    argv = sys.argv
    args = argv[argv.index("--") + 1:] if "--" in argv else []
    glb_path = args[0] if len(args) > 0 else os.path.expanduser("~/Desktop/ready_glb_assets/Starter_Hero_Wave.glb")
    out_mp4 = args[1] if len(args) > 1 else os.path.expanduser("~/Desktop/animation app/renders/final_shot.mp4")
    preset = args[2] if len(args) > 2 else "netflix"

    os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
    frames_dir = os.path.join(os.path.dirname(out_mp4), "_tmp_frames")
    os.makedirs(frames_dir, exist_ok=True)

    build_cinema_stage(glb_path, preset=preset)
    bpy.context.scene.render.filepath = os.path.join(frames_dir, "frame_")
    bpy.context.scene.render.image_settings.file_format = 'PNG'

    print("[CINEMA ENGINE] Rendering 72 frames @ 1080p on Apple Silicon Metal...")
    bpy.ops.render.render(animation=True)

    ffmpeg_cmd = [
        "/opt/homebrew/bin/ffmpeg", "-y",
        "-framerate", "24",
        "-i", os.path.join(frames_dir, "frame_%04d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
        out_mp4
    ]
    subprocess.run(ffmpeg_cmd, check=True)
    print(f"[CINEMA ENGINE] Finished Netflix/Pixar-grade MP4: {out_mp4}")

if __name__ == "__main__":
    main()
