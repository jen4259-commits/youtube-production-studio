"""Receipt-driven production belt, using actual batch checkpoint and log files."""
from pathlib import Path
import re
from crushd_voice_studio import REPORTS, read_json

STATIONS=("Intake","Evidence","Writing","Legal review","Host voices","Assembly","Quality control","Private review")
STAGES={
 "preflight":0,"load_runtime":0,"code_validation":0,"signature_opening_boundaries":0,
 "source_acquisition":1,"source_first_planning":1,"source_first_planning_complete":1,
 "case_documentary_draft":2,"footage_grounded_draft":2,"short_candidate_planning":2,
 "legal_integrity_review":3,"pre_narration_editorial_gate":3,"narration":4,
 "private_render":5,"finished":7}
def tail(path):
    try:
        with path.open("rb") as f:
            f.seek(0,2);f.seek(max(0,f.tell()-48000))
            return f.read().decode(errors="replace").splitlines()
    except OSError:return []
def snapshot(studio):
    out={"label":getattr(studio,"label","") or "Production line","state":"idle","stage":None,
         "stations":STATIONS,"events":[],"output":False,"report_status":"","animation":""}
    proc=getattr(studio,"proc",None);folder=getattr(studio,"folder",None)
    loglines=[]
    if folder is None:
        # A prior voice-console process may have launched a detached job.
        # Show its observed log/checkpoint, but do not claim its PID is live.
        logs=sorted((REPORTS/"voice_jobs").glob("*/job.log"),key=lambda p:p.stat().st_mtime,reverse=True)
        if logs:
            folder=logs[0].parent
            out["state"]="previous job · process unconfirmed"
    if folder:
        loglines=tail(folder/"job.log")
        out["events"]=[l.strip()[:240] for l in loglines if l.strip() and not l.lstrip().startswith(("{","}","[","]",'"'))][-8:]
    active=proc is not None and proc.poll() is None
    if proc is not None:out["state"]="running" if active else ("finished" if proc.returncode==0 else "stopped")
    workspace=None
    for line in reversed(loglines):
        if line.startswith(("PRIVATE 30-MINUTE TARGET: ","Resuming private workspace and existing transcripts: ")):
            p=Path(line.split(": ",1)[1]).resolve()
            if p.parent==(REPORTS/"workspaces").resolve() and p.name.startswith("case_batch_"):workspace=p;break
    if workspace is None and not active:
        # Only display a previously saved batch, explicitly labelled historical.
        for p in sorted(REPORTS.glob("batch_*.json"),key=lambda p:p.stat().st_mtime,reverse=True):
            r=read_json(p);w=Path(r.get("project") or "/nonexistent").resolve()
            if w.parent==(REPORTS/"workspaces").resolve() and w.is_dir():
                workspace=w
                if proc is None:
                    out["label"]=str(r.get("episode",""))+" · "+str(r.get("case",""))
                    out["state"]="last saved batch"
                break
    if workspace:
        if proc is None:
            project=read_json(workspace/"project.json")
            info=project.get("case_info",{})
            if isinstance(info,dict) and info.get("case_name"):
                out["label"]=str(info.get("episode",""))+" · "+str(info["case_name"])
        paths=sorted(workspace.glob("auto_builds/*/build_report.json"),key=lambda p:p.stat().st_mtime,reverse=True)
        if paths:
            r=read_json(paths[0]);stage=r.get("stage","")
            out["stage"]=STAGES.get(stage)
            out["report_status"]=str(r.get("status","unconfirmed")).replace("_"," ")
            if stage=="private_render" and any("Automatic quality validation" in l for l in loglines):out["stage"]=6
            if r.get("status")=="incomplete":out["state"]="blocked"
            p=Path(r.get("output") or "/nonexistent").resolve()
            out["output"]=p.is_relative_to(workspace) and p.is_file() and p.suffix.lower()==".mp4"
            # "finished" may mean research-only, partial or blocked, never mark a private video done unless present.
            if stage=="finished" and not out["output"]:out["stage"]=None
            handoff=r.get("crush3d_handoff") or {}
            if isinstance(handoff,dict):out["animation"]=str(handoff.get("status",""))
    return out
