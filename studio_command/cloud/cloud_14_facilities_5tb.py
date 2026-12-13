import shutil


def run_cloud_14(workspace_path: str = "/content/5tb_workspace") -> dict:
    total, used, free = shutil.disk_usage(workspace_path)
    return {
        "workspace": workspace_path,
        "total_tb": round(total / (1024**4), 2),
        "used_gb": round(used / (1024**3), 2),
        "free_tb": round(free / (1024**4), 2),
    }


if __name__ == "__main__":
    print("Cloud 5TB Telemetry ready.")
