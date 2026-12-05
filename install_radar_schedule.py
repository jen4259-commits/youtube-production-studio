"""Opt-in local macOS launch agent; writes only its own config; no publication."""
from pathlib import Path
import os
import plistlib
import subprocess
import sys

def main():
    if sys.platform != "darwin": raise SystemExit("This scheduler is for macOS only.")
    root = Path(__file__).resolve().parent
    python = root/".venv"/"bin"/"python"
    if not python.is_file(): raise SystemExit("Existing project virtual environment required.")
    logs = root/"radar"
    logs.mkdir(exist_ok=True)
    label = "com.jinxd.editorial-radar"
    agents = Path.home()/"Library"/"LaunchAgents"
    agents.mkdir(parents=True, exist_ok=True)
    path = agents/(label+".plist")
    if path.exists():
        raise SystemExit(f"Existing scheduler left untouched: {path}")
    cfg = {"Label":label,"ProgramArguments":[str(python),str(root/"radar_job.py")],
           "WorkingDirectory":str(root),"StartCalendarInterval":[{"Hour":7,"Minute":0},{"Hour":18,"Minute":0}],
           "StandardOutPath":str(logs/"scheduled.log"),"StandardErrorPath":str(logs/"scheduled_error.log"),
           "EnvironmentVariables":{"AI_PROVIDER":"ollama","OLLAMA_MODEL":os.getenv("OLLAMA_MODEL","qwen3:1.7b"),
                                  "OLLAMA_NUM_CTX":os.getenv("OLLAMA_NUM_CTX","8192"),
                                  "PYTHONUNBUFFERED":"1"}}
    with path.open("xb") as stream: plistlib.dump(cfg,stream)
    try:
        subprocess.run(["launchctl","bootstrap",f"gui/{os.getuid()}",str(path)],check=True)
    except subprocess.CalledProcessError:
        print(f"Agent file created but not loaded: {path}")
        raise
    print(f"Loaded morning/evening local radar: {path}. Mac must be available and Ollama running.")
if __name__=="__main__": main()
