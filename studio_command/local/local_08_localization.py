import subprocess


def run_local_08(audio_file: str, out_dir: str = "./local_subs") -> str:
    subprocess.run(
        [
            "whisper",
            audio_file,
            "--model",
            "base",
            "--output_format",
            "srt",
            "--output_dir",
            out_dir,
        ],
        check=True,
    )
    return out_dir


if __name__ == "__main__":
    print("Local Whisper base ready.")
