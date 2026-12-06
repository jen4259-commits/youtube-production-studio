"""Bounded private voice diagnosis; never download a model or delete media."""
from __future__ import annotations
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import traceback

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("workspace",type=Path)
    args=p.parse_args()
    root=Path.home()/"JiNXd_Diamond_Diagnostics"/"Launcher"/"reports"
    workspace=args.workspace.expanduser().resolve()
    if workspace.parent!=(root/"workspaces").resolve() or not workspace.name.startswith("case_batch_"):
        raise SystemExit("Select an existing private batch workspace.")
    from project_manager import Project
    from legacy_production_bridge import preflight, load_legacy, file_hash, HOST_MEDIA_RELATIVE
    from production_fulfillment import digest,probe
    from narration import split_tts_text
    with (root/"studio_job.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SystemExit("A Diamond job is active. No voice probe started.")
        project=Project.load(str(workspace))
        if project.case_info.get("private_review_only") is not True or project.case_info.get("publication_hold") is not True:
            raise SystemExit("Only private review workspace supported.")
        config=preflight()
        free=shutil.disk_usage(workspace).free
        print("FREE GB NOW:",round(free/1e9,2),flush=True)
        print("Saved scenes:",len(project.scenes),flush=True)
        print("Original host samples:",config["voice_samples_present"],flush=True)
        print("Local voice runtime exists:",config["voice_runtime_present"],flush=True)
        for cmd in (["/usr/sbin/sysctl","vm.swapusage"],["ollama","ps"]):
            if not shutil.which(cmd[0]):continue
            try:
                result=subprocess.run(cmd,capture_output=True,text=True,timeout=10)
                print(result.stdout.strip() or "Runtime status unavailable",flush=True)
            except (OSError,subprocess.TimeoutExpired):pass
        if not config["voice_runtime_present"]:raise SystemExit("Original MLX voice Python is missing.")
        # Check installed imports in a separate short process, without loading weights.
        env={**os.environ,"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","JINXD_TTS_PROVIDER":"local"}
        result=subprocess.run([config["voice_python"],"-c",
            "import importlib.metadata as m; import mlx; import mlx_audio; print('MLX and MLX Audio imports OK'); print('mlx',m.version('mlx')); print('mlx-audio',m.version('mlx-audio'))"],
            env=env,capture_output=True,text=True,timeout=45)
        print(result.stdout.strip(),flush=True)
        if result.returncode:
            print(result.stderr[-3500:],flush=True)
            raise SystemExit("Voice runtime import failed; no generation attempted.")
        if free<18_000_000_000:
            raise SystemExit("Voice generation deferred: free at least 18 GB before this diagnostic. No files deleted or models downloaded.")
        voices=load_legacy(Path(config["scripts"]),"runway_narration")
        voices.HOST=Path(config["library"])/HOST_MEDIA_RELATIVE
        voices.VOICE_PYTHON=Path(config["voice_python"])
        print("Local voice model:",voices.QWEN_TTS_MODEL,flush=True)
        folder=workspace/"auto_voice_cache";folder.mkdir(exist_ok=True)
        needed=0;valid=0;job=None
        for scene in project.scenes:
            for turn in scene.get("dialogue",[]):
                role=turn["speaker"]
                sample=Path(config["voice_samples"][role])
                if not sample.is_file():raise SystemExit("Original voice sample missing: "+role)
                for text in split_tts_text(turn["text"]):
                    needed+=1
                    clean=re.sub(r"\s*///\s*"," … ",text).strip()
                    clean=re.sub(r"\bJiN-Xd\b","Jinxed",clean,flags=re.I)
                    key=hashlib.sha256((role+digest(text)+file_hash(sample)+voices.QWEN_TTS_MODEL).encode()).hexdigest()[:24]
                    path=folder/(key+".mp3")
                    if path.exists():
                        try:probe(path,"audio");valid+=1
                        except Exception:print("Existing invalid voice part preserved:",path.name,flush=True)
                        continue
                    if job is None:job=(clean,role,path)
        print("Exact saved-script audio parts:",valid,"of",needed,flush=True)
        if job is None:
            if valid==needed and needed>0:print("All expected voice files are present and measurable.")
            else:raise SystemExit("No missing-path job available; invalid existing files require review.")
            return
        os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",JINXD_TTS_PROVIDER="local")
        print("Testing ONE missing original host voice part:",job[1],flush=True)
        try:
            voices.generate_batch_clones([job])
            seconds=probe(job[2],"audio")
            print("VOICE PROBE PASSED:",job[2].name,"seconds:",round(seconds,2),flush=True)
        except Exception as exc:
            print("VOICE PROBE FAILED:",type(exc).__name__,flush=True)
            for attr in ("stdout","stderr"):
                value=getattr(exc,attr,None)
                if value:
                    if isinstance(value,bytes):value=value.decode(errors="replace")
                    print(attr.upper()+":",str(value)[-5000:],flush=True)
            traceback.print_exc()
            raise SystemExit(2)
        finally:
            print("FREE GB AFTER:",round(shutil.disk_usage(workspace).free/1e9,2),flush=True)
if __name__=="__main__":main()
