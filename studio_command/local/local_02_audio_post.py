import os
import subprocess


def run_local_02(text: str, out_wav: str = "local_master_lufs14.wav") -> str:
    subprocess.run(["say", "-v", "Alex", "-o", "temp.aiff", text], check=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            "temp.aiff",
            "-af",
            "loudnorm=I=-14:TP=-1.5:LRA=11",
            "-ar",
            "48000",
            "-ac",
            "1",
            out_wav,
        ],
        check=True,
    )
    os.remove("temp.aiff")
    return out_wav


if __name__ == "__main__":
    print(run_local_02("Every document in this room was sealed for forty years."))
