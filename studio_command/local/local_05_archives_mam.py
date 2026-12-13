import datetime
import json
import os


def run_local_05(workspace_dir: str = ".") -> str:
    catalog = []
    for root, _, files in os.walk(workspace_dir):
        for f in sorted(files):
            p = os.path.join(root, f)
            catalog.append({
                "file": p,
                "bytes": os.path.getsize(p),
                "indexed_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            })
    with open("local_mam_index.json", "w") as out:
        json.dump(catalog, out, indent=2)
    return "local_mam_index.json"


if __name__ == "__main__":
    print(run_local_05())
