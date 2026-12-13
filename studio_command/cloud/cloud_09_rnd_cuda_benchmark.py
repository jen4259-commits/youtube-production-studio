import time
import torch


def run_cloud_09() -> dict:
    if not torch.cuda.is_available():
        return {"gpu": "NONE", "status": "NO_CUDA"}
    gpu_name = torch.cuda.get_device_name(0)
    vram_gb = round(torch.cuda.get_device_properties(0).total_memory / (1024**3), 2)
    x = torch.randn((16384, 16384), device="cuda", dtype=torch.float16)
    torch.cuda.synchronize()
    t0 = time.time()
    for _ in range(10):
        _ = torch.matmul(x, x)
    torch.cuda.synchronize()
    return {
        "gpu": gpu_name,
        "vram_gb": vram_gb,
        "fp16_10x_sec": round(time.time() - t0, 4),
    }


if __name__ == "__main__":
    print(run_cloud_09())
