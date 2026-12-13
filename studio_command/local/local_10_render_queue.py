import glob
import os
import subprocess


def run_local_10(queue_dir: str = "./local_render_queue") -> int:
    os.makedirs(queue_dir, exist_ok=True)
    jobs = sorted(glob.glob(os.path.join(queue_dir, "*.blend")))
    for blend in jobs:
        subprocess.run(
            ["blender", "-b", blend, "-P", "local_06_vfx_blender.py"], check=True
        )
    return len(jobs)


if __name__ == "__main__":
    print("Local jobs rendered:", run_local_10())
