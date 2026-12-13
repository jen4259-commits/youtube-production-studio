import platform
import subprocess
import time


def run_local_09() -> dict:
    t0 = time.time()
    subprocess.run(
        ["ollama", "run", "llama3.2:3b", "Reply with OK."],
        capture_output=True,
        text=True,
    )
    return {
        "arch": platform.machine(),
        "ollama_latency_sec": round(time.time() - t0, 3),
    }


if __name__ == "__main__":
    print(run_local_09())
