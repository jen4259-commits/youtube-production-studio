"""Install double-click Mac shortcuts to the existing studio, without replacing user files."""
from pathlib import Path
import os, shlex, sys, subprocess

ROOT=Path(__file__).resolve().parent
PY=ROOT/".venv/bin/python"
DESKTOP=Path.home()/"Desktop"
SHARED=Path.home()/"Library/CloudStorage/GoogleDrive-jen4259@gmail.com/My Drive/CrUsH-3d"
MARK="# JiN-Xd managed desktop shortcut v1"

def install():
    if not PY.is_file():raise SystemExit("Existing studio virtual environment not found.")
    DESKTOP.mkdir(exist_ok=True)
    q=shlex.quote
    header="#!/bin/bash\n"+MARK+"\nset -e\nexport PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH\ncd "+q(str(ROOT))+"\n"
    env="export CRUSH3D_SHARED_ROOT="+q(str(SHARED))+"\nexport AI_PROVIDER=ollama OLLAMA_MODEL=qwen3:1.7b JINXD_TTS_PROVIDER=local PYTHONUNBUFFERED=1\n"
    commands={
      "JiN-Xd Voice Studio.command":header+env+"exec "+q(str(PY))+" crushd_voice_console.py\n",
      "CrUsH-3d Animation Queue.command":header+"open "+q(str(SHARED/"Director_Queue"))+"\n",
      "JiN-Xd Production Reports.command":header+"open "+q(str(Path.home()/"JiNXd_Diamond_Diagnostics/Launcher/reports"))+"\n",
      "JiN-Xd Supervisor.command":header+env+q(str(PY))+" crushd_local_supervisor.py --summary\n",
      "JiN-Xd Production Repository.command":header+"open https://github.com/jen4259-commits/youtube-production-studio/tree/fix/v136-evidence-first-routing\n",
    }
    for name,source in commands.items():
        p=DESKTOP/name
        if p.exists() and (p.is_symlink() or MARK not in p.read_text(errors="replace")):
            print("Preserved existing shortcut:",p);continue
        p.write_text(source);p.chmod(0o700)
        print("Installed:",p)
if __name__=="__main__":install()
