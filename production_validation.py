"""Local, automatic production validation. No network, uploads or paid services."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

def validate_code(root, output):
    root=Path(root).resolve(); output=Path(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    env={**os.environ,"QT_QPA_PLATFORM":"offscreen","PYTHONUNBUFFERED":"1"}
    # Run every local unit test, once per production request. Use the same
    # interpreter and installed dependencies as the actual application.
    with output.open("w",encoding="utf-8") as log:
        result=subprocess.run([sys.executable,"-m","unittest","discover","-s","tests","-v"],
             cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=600)
    if result.returncode:
        # Include failed test names, but keep full exception details in the
        # local log (which may include machine-specific paths).
        lines=output.read_text(encoding="utf-8",errors="replace").splitlines()
        failed=[line for line in lines if line.startswith(("FAIL: ","ERROR: ","FAILED ("))]
        raise RuntimeError("Automatic unit validation failed. "+"; ".join(failed[-12:])+" Full results: "+str(output))
    return {"status":"passed","log":str(output)}

def validate_render(path, expected_seconds, *, notice_seconds=6):
    from delivery_tools import media_info
    path=Path(path)
    info=media_info(path)
    if abs(float(info["duration"])-float(expected_seconds))>1.5:
        raise ValueError("Render duration differs from timeline.")
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg:raise RuntimeError("FFmpeg unavailable for automatic decode validation.")
    # Decode all video and audio. No transcoding, no additional media copy.
    p=subprocess.run([ffmpeg,"-hide_banner","-nostats","-v","info","-xerror","-i",str(path),
       "-map","0:v:0","-map","0:a:0","-vf","blackdetect=d=1:pix_th=0.10",
       "-af","silencedetect=n=-50dB:d=2","-f","null","-"],
       capture_output=True,text=True,timeout=max(180,int(expected_seconds*3)))
    if p.returncode:raise RuntimeError("Media decode failed: "+p.stderr[-1500:])
    black=[]
    for m in re.finditer(r"black_start:([\d.]+)\s+black_end:([\d.]+)",p.stderr):
        a,z=map(float,m.groups())
        if z>notice_seconds+1:black.append({"start":max(a,notice_seconds),"end":z})
    silence=[];start=None
    for m in re.finditer(r"silence_(start|end):\s*(-?[\d.]+)",p.stderr):
        value=float(m.group(2))
        if m.group(1)=="start":start=value
        elif start is not None:
            if value>notice_seconds+2:silence.append({"start":max(start,notice_seconds),"end":value})
            start=None
    if start is not None and info["duration"]-start>2:
        silence.append({"start":max(start,notice_seconds),"end":info["duration"]})
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):h.update(block)
    warnings=[]
    if black:warnings.append("Black intervals outside opening advisory detected; inspect before release.")
    if silence:warnings.append("Silent intervals detected; inspect against expected source audio.")
    if any(x["end"]-x["start"]>=max(1,info["duration"]-notice_seconds-1) for x in silence):
        raise ValueError("No meaningful audio after the opening advisory.")
    return {"status":"decoded_with_review_flags" if warnings else "decoded",
        "media":info,"sha256":h.hexdigest(),"black_intervals":black,"silent_intervals":silence,
        "warnings":warnings,"publication_clearance":False}
