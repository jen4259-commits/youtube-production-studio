import subprocess


def run_cloud_08(
    media_file: str,
    out_dir: str = "/content/5tb_workspace/subtitles",
    language: str = "en",
) -> str:
    subprocess.run(
        [
            "whisper",
            media_file,
            "--model",
            "large-v3",
            "--device",
            "cuda",
            "--language",
            language,
            "--output_format",
            "all",
            "--output_dir",
            out_dir,
        ],
        check=True,
    )
    return out_dir


if __name__ == "__main__":
    print("Cloud CUDA Whisper Large-v3 ready.")
