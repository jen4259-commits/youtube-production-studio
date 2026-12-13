import glob
import os
import subprocess


def run_cloud_10(
    queue_dir: str = "/content/5tb_workspace/render_queue",
    out_dir: str = "/content/5tb_workspace/renders_4k",
) -> int:
    os.makedirs(queue_dir, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)
    blends = sorted(glob.glob(os.path.join(queue_dir, "*.blend")))
    for b in blends:
        out_frame = os.path.join(
            out_dir, os.path.basename(b).replace(".blend", "_####")
        )
        subprocess.run(
            [
                "blender",
                "-b",
                b,
                "-E",
                "CYCLES",
                "-o",
                out_frame,
                "-F",
                "PNG",
                "-a",
                "--",
                "--cycles-device",
                "CUDA",
            ],
            check=True,
        )
    return len(blends)


if __name__ == "__main__":
    print("Cloud 4K Cycles Render Farm ready.")
