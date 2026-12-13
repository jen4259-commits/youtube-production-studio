import subprocess


def run_cloud_05(
    source_dir: str = "/content/5tb_workspace",
    remote_vault: str = "studio5tb:master_archive/",
) -> str:
    subprocess.run(
        [
            "rclone",
            "sync",
            source_dir,
            remote_vault,
            "--checksum",
            "--transfers",
            "16",
            "--fast-list",
            "--progress",
        ],
        check=True,
    )
    return f"Synced {source_dir} -> {remote_vault}"


if __name__ == "__main__":
    print("Cloud 5TB High-Throughput Rclone Archive ready.")
