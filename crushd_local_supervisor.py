"""Read-only local supervisor. One audit at a time; no production or publishing."""
from __future__ import annotations
import argparse, fcntl, hashlib, json, os, plistlib, shutil, subprocess, sys, time
from pathlib import Path
from datetime import datetime, timezone
ROOT=Path(__file__).resolve().parent
REPORTS=Path.home()/"JiNXd_Diamond_Diagnostics"/"Launcher"/"reports"
DEST=REPORTS/"supervisor"
LABEL="com.jinxd.studio-supervisor"

def read(p):
    try:
        p=Path(p)
        if not p.is_file() or p.is_symlink() or p.stat().st_size>12_000_000:return {}
        r=json.loads(p.read_text())
        return r if isinstance(r,dict) else {}
    except (OSError,ValueError):return {}

def save(p,data):
    tmp=p.with_suffix(".pending")
    tmp.write_text(json.dumps(data,indent=2,default=str))
    tmp.replace(p)

def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):h.update(block)
    return h.hexdigest()

def audit():
    DEST.mkdir(parents=True,exist_ok=True)
    with (DEST/"audit.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return read(DEST/"latest.json")
        return audit_locked()

def audit_locked():
    from legacy_production_bridge import preflight
    try:
        config=preflight()
        voices=config["voice_samples_present"]
    except Exception:
        voices={}
    tasks=[]
    for role in ("karma","anon","justice"):
        if not voices.get(role):tasks.append({"priority":1,"department":"Cast","task":"Verify approved "+role+" voice reference"})
    free=shutil.disk_usage(ROOT).free/1e9
    if free<18:tasks.append({"priority":1,"department":"Operations","task":"Review free disk reserve before production"})
    rows=[]; seen=set(); candidates=[]
    for p in sorted(REPORTS.glob("batch_*.json"),key=lambda x:x.stat().st_mtime,reverse=True):
        r=read(p);project=str(r.get("project") or "");ep=str(r.get("episode") or "")
        if not ep or (ep,project) in seen:continue
        seen.add((ep,project))
        e=read(r.get("engine_report") or "/nonexistent")
        state=str(r.get("status","unconfirmed"))
        output=Path(r.get("output") or "/nonexistent").resolve()
        workspace=Path(project or "/nonexistent").resolve()
        exists=bool(workspace.is_relative_to((REPORTS/"workspaces").resolve()) and output.is_relative_to(workspace) and output.suffix.lower()==".mp4" and output.is_file())
        row={"episode":ep,"case":r.get("case"),"status":state,"report":str(p),"video_present":exists,"publication_approved":False}
        if not exists:tasks.append({"priority":2,"department":"Production","episode":ep,"task":"Review blocked or incomplete batch; inspect evidence and render report","source":str(p)})
        if r.get("captions",{}).get("status")!="parsed" if isinstance(r.get("captions"),dict) else True:
            tasks.append({"priority":2,"department":"Captions","episode":ep,"task":"Verify source-linked captions"})
        if e.get("omitted_scene_ids"):tasks.append({"priority":2,"department":"Evidence","episode":ep,"task":"Resolve omitted scenes; do not insert unrelated footage"})
        legal=e.get("legal_integrity") or {}
        if isinstance(legal,dict) and legal.get("path"):legal=read(legal["path"])
        checks=legal.get("checks",{}) if isinstance(legal,dict) else {}
        row["legal_categories_with_leads"]=sum(bool(v.get("leads")) for v in checks.values() if isinstance(v,dict))
        tasks.append({"priority":2,"department":"Legal Integrity","episode":ep,"task":"Independently verify claims, legal authority, rights and competing positions"})
        if exists:candidates.append((row,r,e,output))
        rows.append(row)
        if len(rows)>=40:break
    # Check one changed render each pass, only while the main production lock is idle.
    cache=read(DEST/"qc_cache.json");checked=0
    with (REPORTS/"studio_job.lock").open("a") as busy:
        try:fcntl.flock(busy,fcntl.LOCK_EX|fcntl.LOCK_NB);idle=True
        except BlockingIOError:idle=False
        for row,r,e,output in candidates:
            stat=output.stat();key=str(output);cached=cache.get(key,{})
            fingerprint=[stat.st_size,stat.st_mtime_ns]
            if cached.get("fingerprint")!=fingerprint:
                if not idle or checked>=1:
                    row["technical_qc"]="pending";continue
                checked+=1
                try:
                    from project_manager import Project
                    from production_validation import inspect_master
                    review=Project.load(str(output.parent/"review"))
                    expected=float(review.total_duration())
                    if expected<=0:raise ValueError("No independent review timeline")
                    qc=inspect_master(output,expected,notice_seconds=float(e.get("opening_seconds") or 6))
                    cached={"fingerprint":fingerprint,"status":qc["status"],"warnings":qc.get("warnings",[]),"sha256":qc["sha256"]}
                except Exception as exc:cached={"fingerprint":fingerprint,"status":"review_required","warnings":[str(exc)[:400]]}
                cache[key]=cached
            row["technical_qc"]=cached.get("status","unconfirmed")
            for warning in cached.get("warnings",[]):tasks.append({"priority":1,"department":"Quality Control","episode":row["episode"],"task":warning})
            tasks.append({"priority":3,"department":"Quality Control","episode":row["episode"],"task":"Review original context, lip sync, identities and captions by watching the private cut"})
    save(DEST/"qc_cache.json",cache)
    tasks.sort(key=lambda t:t["priority"])
    result={"checked_at":datetime.now(timezone.utc).isoformat(),"voices":voices,"free_gb":round(free,2),
            "batch_count":len(rows),"batches":rows,"tasks":tasks,"publication_approved":False,
            "scope":"Local batch receipts and existing private outputs only; online trend radar is a separate ChatGPT automation."}
    save(DEST/"latest.json",result)
    return result

def summary():
    data=read(DEST/"latest.json")
    if not data:return "The local supervisor has not saved its first audit yet."
    tasks=data.get("tasks",[])
    voices=data.get("voices",{})
    return (f"Last local audit: {data.get('checked_at','unknown')}. Reviewed {data.get('batch_count',0)} saved batches. "
            f"{len(tasks)} follow-up tasks. Approved voices present: "+(", ".join(k for k,v in voices.items() if v) or "none confirmed")+
            ". Top priorities: "+("; ".join(str(t.get("episode",""))+" "+t["task"] for t in tasks[:3]) or "none identified")+
            ". Publication remains off.")

def install():
    DEST.mkdir(parents=True,exist_ok=True)
    agents=Path.home()/"Library/LaunchAgents";agents.mkdir(parents=True,exist_ok=True)
    path=agents/(LABEL+".plist")
    env={"PATH":"/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin","JINXD_TTS_PROVIDER":"local","HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1"}
    plist={"Label":LABEL,"ProgramArguments":[sys.executable,str(Path(__file__).resolve())],"WorkingDirectory":str(ROOT),"EnvironmentVariables":env,
           "RunAtLoad":True,"StartInterval":1800,"StandardOutPath":str(DEST/"supervisor.log"),"StandardErrorPath":str(DEST/"supervisor-error.log")}
    raw=plistlib.dumps(plist)
    domain="gui/"+str(os.getuid())
    if path.exists() and path.read_bytes()!=raw:raise RuntimeError("Existing supervisor launch agent differs; preserved.")
    if not path.exists():path.write_bytes(raw)
    if subprocess.run(["launchctl","print",domain+"/"+LABEL],capture_output=True).returncode!=0:
        subprocess.run(["launchctl","bootstrap",domain,str(path)],check=True)
    subprocess.run(["launchctl","print",domain+"/"+LABEL],check=True,capture_output=True)
    print("Local supervisor launch agent loaded; first audit receipt pending.")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--install",action="store_true");p.add_argument("--summary",action="store_true")
    a=p.parse_args()
    if a.install:install()
    elif a.summary:print(summary())
    else:print(json.dumps(audit(),indent=2,default=str))
