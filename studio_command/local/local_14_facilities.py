import os
import shutil
import tempfile


def run_local_14() -> dict:
    tmp = tempfile.gettempdir()
    removed = 0
    for item in os.listdir(tmp):
        if item.startswith("blender_") or item.endswith(".tmp"):
            p = os.path.join(tmp, item)
            try:
                shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
                removed += 1
            except OSError:
                pass
    _, _, free = shutil.disk_usage("/")
    return {"cleaned": removed, "free_gb": round(free / (1024**3), 2)}


if __name__ == "__main__":
    print(run_local_14())
