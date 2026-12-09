"""Route exact independently approved scripts to the existing private production queue.
Never creates or changes editorial approvals; never publishes.
"""
from pathlib import Path
import argparse, hashlib, json, sys, os, plistlib, subprocess
from datetime import datetime,timezone
from crushd_script_gate import build_review,validate
from crushd_operations_queue import Queue,default_path
from project_manager import Project

REPORTS=Path.home()/"JiNXd_Diamond_Diagnostics/Launcher/reports"
LABEL="com.jinxd.editorial-handoff"

def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def inspect(workspace,report_path,root=REPORTS):
    root=Path(root).resolve(); w=Path(workspace).resolve(); p=Path(report_path).resolve()
    if w.parent!=root/"workspaces" or not w.name.startswith("case_batch_") or p.name!="build_report.json" or p.parent.parent!=w/"auto_builds":
        raise ValueError("Invalid private workspace/report binding")
    project=Project.load(str(w)); info=project.case_info
    if not all(info.get(k) is True for k in ("private_review_only","publication_hold","local_first_batch","fresh_assignment")) or info.get("local_only") or info.get("latest_private_review"):
        raise ValueError("Not an eligible fresh private assignment")
    r=read(p); gate=r.get("script_editorial_gate",{})
    expected=build_review(project)
    if r.get("private_only") is not True or r.get("fresh_assignment") is not True or r.get("stage")!="pre_narration_editorial_gate" or gate.get("status")!="held" or gate.get("script_sha256")!=expected["script_sha256"] or not r.get("source_edit"):
        raise ValueError("No matching held acquisition and exact script")
    approval=w/"script_editorial_review.json"
    if not approval.is_file() or approval.is_symlink():raise ValueError("Independent editorial approval missing")
    a=read(approval); errors=validate(expected,a)
    if errors:raise ValueError("; ".join(errors[:3]))
    # Conservative age limit; no date-only or future approval accepted.
    stamp=datetime.fromisoformat(a["case_status_as_of"])
    if stamp.tzinfo is None or not 0<=(datetime.now(timezone.utc)-stamp).total_seconds()<=86400:
        raise ValueError("Dated legal/case-status approval must be refreshed within 24 hours")
    return {"workspace":str(w),"report":str(p),"approval_sha256":sha(approval),"script_sha256":expected["script_sha256"],"case":info["case_name"],"episode":info["episode"],"request_id":str(info.get("recovery_request_id",""))}

def verify_reviewed_sources(original,current):
    def hashes(snapshot):
        return {r["url"]:r["content_sha256"] for r in snapshot.get("sources",[])}
    before=hashes(original); after=hashes(current)
    if not before or before!=after or current.get("recovery_incomplete"):
        raise RuntimeError("Reviewed source text changed, new records found, or records unavailable; renewed editorial review required.")

def verify_reviewed_cuts(original,current):
    before=original.get("selected_cuts"); after=current.get("selected_cuts")
    if not before or before!=after:
        raise RuntimeError("Reviewed evidence cut list changed; renewed editorial review required.")

def continuation_args(payload,root=REPORTS):
    current=inspect(payload["workspace"],payload["report"],root)
    if current!=payload:raise ValueError("Approval or production identity changed after queueing")
    # Existing batch runner rechecks live records and the exact script again.
    args=["--case",current["case"],"--episode",current["episode"],"--resume",current["workspace"],"--resume-acquisition",current["report"],"--allow-new-media"]
    if current["request_id"]:args.extend(["--request-id",current["request_id"]])
    return args

def scan(queue,root=REPORTS):
    root=Path(root); results=[]
    seen=set()
    for p in sorted(root.glob("batch_*.json"),key=lambda x:x.stat().st_mtime,reverse=True):
        try:
            r=read(p); w=r.get("project")
            if not w or w in seen:continue
            seen.add(w)
            if r.get("output"):continue
            if not r.get("engine_report"):continue
            e=read(r["engine_report"])
            if e.get("stage")!="pre_narration_editorial_gate":continue
            job=inspect(w,r["engine_report"],root)
            # Never retry the same exact review automatically, even if a new
            # held report was emitted. Explicitly revised approval can proceed.
            with queue.transaction():
                old=[json.loads(x[0]) for x in queue.db.execute("SELECT payload FROM jobs WHERE kind='editorial_continuation'")]
            if any(x.get("workspace")==job["workspace"] and x.get("approval_sha256")==job["approval_sha256"] for x in old):
                results.append({"episode":job["episode"],"status":"already_routed"});continue
            ident=queue.enqueue("editorial_continuation",job,priority=90)
            results.append({"episode":job["episode"],"status":"queued","job":ident})
        except (OSError,ValueError,KeyError,TypeError,AttributeError) as exc:
            results.append({"report":p.name,"status":"held","reason":str(exc)[:300]})
    return results

def install():
    dest=REPORTS/"editorial_handoff";dest.mkdir(parents=True,exist_ok=True)
    agents=Path.home()/"Library/LaunchAgents";agents.mkdir(exist_ok=True)
    p=agents/(LABEL+".plist")
    env={"PATH":"/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin","QT_QPA_PLATFORM":"offscreen","PYTHONUNBUFFERED":"1","JINXD_TTS_PROVIDER":"local","AI_PROVIDER":"ollama","HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","CRUSH3D_SHARED_ROOT":str(Path.home()/"Library/CloudStorage/GoogleDrive-jen4259@gmail.com/My Drive/CrUsH-3d")}
    raw=plistlib.dumps({"Label":LABEL,"ProgramArguments":[sys.executable,str(Path(__file__).resolve()),"--run"],"WorkingDirectory":str(Path(__file__).resolve().parent),"EnvironmentVariables":env,"RunAtLoad":True,"StartInterval":120,"StandardOutPath":str(dest/"handoff.log"),"StandardErrorPath":str(dest/"handoff-error.log")})
    if p.exists() and p.read_bytes()!=raw:raise ValueError("Existing handoff launch agent differs; preserved")
    if not p.exists():p.write_bytes(raw)
    domain="gui/"+str(os.getuid())
    if subprocess.run(["launchctl","print",domain+"/"+LABEL],capture_output=True).returncode:
        subprocess.run(["launchctl","bootstrap",domain,str(p)],check=True)
    subprocess.run(["launchctl","print",domain+"/"+LABEL],check=True,capture_output=True)
    print("Private editorial handoff agent loaded.")

def main():
    p=argparse.ArgumentParser();p.add_argument("--run",action="store_true");p.add_argument("--install",action="store_true")
    a=p.parse_args()
    if a.install:install();return
    q=Queue(default_path())
    try:
        result={"checked_at":datetime.now(timezone.utc).isoformat(),"reviews":scan(q),"publication_approved":False}
        if a.run:
            from crushd_queue_runner import run_once
            result["execution"]=run_once(q,kind="editorial_continuation")
            if result["execution"]["status"]=="idle_or_paused":
                from crushd_editorial_triage import scan as triage_scan
                result["worklist"]=triage_scan(q)
                result["triage_execution"]=run_once(q,kind="correction_review")
        print(json.dumps(result,indent=2))
    finally:q.close()
if __name__=="__main__":main()
