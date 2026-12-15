"""Trusted operator-configured media runner with lease renewal and staged outputs."""
import subprocess,time,os
from pathlib import Path
from .artifact_lock import artifact_lock
from .media_validation import validate_media
from .decode_gate import verify

def run_media(queue, claim, registry, root, lease=30, timeout=120):
    job,task,token=claim
    command=registry[task]
    root=Path(root).resolve()
    root.mkdir(parents=True,exist_ok=True)
    staged=root/(job+"-"+token+".mp4")
    final=root/(job+".mp4")
    queue.heartbeat(job,token,lease)
    with artifact_lock(final):
        if final.exists() or staged.exists(): raise FileExistsError(final)
        with subprocess.Popen([*command,str(staged)],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as p:
            start=time.monotonic()
            try:
                while p.poll() is None:
                    if time.monotonic()-start>timeout: raise TimeoutError(task)
                    queue.heartbeat(job,token,lease)
                    time.sleep(min(lease/4,0.25))
                if p.returncode: raise RuntimeError("Worker failed")
                receipt=validate_media(staged)
                decoded=verify(staged,receipt['sha256'])
                receipt.update(full_decode=decoded['full_decode'],visual_sync_verified=False)
                queue.heartbeat(job,token,lease)
                os.link(staged,final)
                queue.finish(job,token)
                return {**receipt,"path":str(final)}
            finally:
                if p.poll() is None:
                    p.kill();p.wait()
                staged.unlink(missing_ok=True)
