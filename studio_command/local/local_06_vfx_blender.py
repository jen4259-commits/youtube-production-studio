import bpy


def run_local_06(out_mp4: str = "/tmp/local_metal_preview.mp4") -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.samples = 32
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.filepath = out_mp4
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    run_local_06()
