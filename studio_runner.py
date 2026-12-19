"""JiN-Xd local production orchestrator. Private, explicit, receipt-driven stages."""
from __future__ import annotations
import argparse, fcntl, hashlib, json, os, re, shutil, subprocess, sys, urllib.request
from pathlib import Path
from uuid import uuid4
from datetime import datetime, timezone
from crushd_director_bridge import MASTERS, ROOT as SHARED
from crushd_voice_identity import load_role
from crushd_animation_handoff import digest, atomic_json
from cloud_5tb_tier import cloud_tier_status

HERE=Path(__file__).resolve().parent
REPORTS=Path.home()/"JiNXd_Diamond_Diagnostics/Launcher/reports"
CLI=Path.home()/"Library/Application Support/WeftCut/cli/weftcut"
RUNTIME=next((p for p in (HERE/".venv/bin/python",Path.home()/"JiNXd_Live_Test_20261205_042239/.venv/bin/python",Path(sys.executable)) if p.is_file()),Path(sys.executable))
ROLES=("karma","anon","justice")
FULL_RESERVE=18_000_000_000
ENV={"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","JINXD_TTS_PROVIDER":"local","AI_PROVIDER":"ollama","CRUSH3D_SHARED_ROOT":str(SHARED)}

def cast():
    out={}
    for role in ROLES:
        ref,_,identity=load_role(role)
        if digest(ref)!=MASTERS[role]:raise ValueError("Canonical voice mismatch: "+role)
        out[role]={"master_sha256":MASTERS[role],"voice_identity":identity}
    return out

def available(url):
    try:
        with urllib.request.urlopen(url,timeout=2) as r:return r.status==200
    except OSError:return False

def status():
    try:
        voices=cast()
        voice_error=None
    except (OSError, ValueError, KeyError) as exc:
        voices={}
        voice_error=str(exc)
    q=SHARED/"Director_Queue"
    jobs=list(q.glob("*/job.json"))
    return {"free_bytes":shutil.disk_usage(HERE).free,"full_render_reserve":FULL_RESERVE,
        "approved_voices":voices,"voice_preflight_error":voice_error,"weftcut_installed":CLI.is_file(),
        "comfyui_local_api":available("http://127.0.0.1:8188/system_stats"),
        "hyperframes_cli":shutil.which("hyperframes"),"cloud_queue":q.is_dir(),
        "queue_jobs":len(jobs),"rendered_candidates":sum((p.parent/"result.json").exists() for p in jobs),
        "cloud_5tb":cloud_tier_status(include_remote_quota=False),
        "paid_services":False,"publication_approved":False}

def plan(project_file,dest):
    source=Path(project_file).expanduser().resolve()
    if source.is_dir():source=source/"project.json"
    raw=source.read_bytes(); p=json.loads(raw)
    if not p.get("scenes"):raise ValueError("No saved editorial scenes")
    info=p.get("case_info",{})
    if info.get("private_review_only") is not True or info.get("publication_hold") is not True:
        raise ValueError("Select a private editorial project")
    voices=cast(); rows=[]; prompts=[]
    for s in p["scenes"]:
        for n,t in enumerate(s.get("dialogue",[]),1):
            role=t["speaker"]; line=t["text"]
            if role not in ROLES or not isinstance(line,str) or not line.strip():raise ValueError("Invalid host dialogue")
            rows.append({"scene":s["id"],"turn":n,"speaker":role,"text":line,"text_sha256":hashlib.sha256(line.encode()).hexdigest(),**voices[role]})
        prompts.append({"scene":s["id"],"section":s.get("section_type"),"direction":s.get("direction",{}),
            "source_ids":s.get("source_ids",[]),"seed":int(hashlib.sha256((str(info.get("episode"))+s["id"]).encode()).hexdigest()[:8],16),
            "generated_visuals_not_evidence":True,"execution":"review_required"})
    dest=Path(dest);dest.mkdir(parents=True,exist_ok=False)
    for role in ROLES:atomic_json(dest/(role+"_lines.json"),[x for x in rows if x["speaker"]==role])
    atomic_json(dest/"visual_work_orders.json",prompts)
    r={"status":"planned_not_rendered","project":str(source),"project_sha256":hashlib.sha256(raw).hexdigest(),
       "scene_count":len(prompts),"dialogue_turns":len(rows),"voices":voices,"private_only":True,"publication_approved":False,
       "backends":{"voice":"existing local MLX","animation":"CrUsH-3d","editing":"WeftCut","graphics":"HyperFrames or FFmpeg","generative":"ComfyUI when available"}}
    atomic_json(dest/"run_receipt.json",r);return r

def run_saved(source,plan_only=False):
    cast()
    if shutil.disk_usage(HERE).free<FULL_RESERVE and not plan_only:raise RuntimeError("18 GB full-render reserve; no build started")
    p=Path(source).expanduser().resolve()
    if not p.is_dir() or not (p/"project.json").is_file():raise ValueError("Select an existing project folder")
    j=json.loads((p/"project.json").read_text())
    if not all(j.get("case_info",{}).get(k) is True for k in ("private_review_only","publication_hold")):raise ValueError("Private projects only")
    os.environ.update(ENV)
    from legacy_production_bridge import build
    REPORTS.mkdir(parents=True,exist_ok=True)
    with (REPORTS/"studio_job.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return build(p,progress=lambda s:print(s,file=sys.stderr,flush=True),plan_only=plan_only)

def main():
    ap=argparse.ArgumentParser(description=__doc__); sub=ap.add_subparsers(dest="cmd",required=True)
    sub.add_parser("status")
    p=sub.add_parser("plan");p.add_argument("project");p.add_argument("--output",type=Path)
    p=sub.add_parser("build-private");p.add_argument("project");p.add_argument("--plan-only",action="store_true")
    p=sub.add_parser("flagship-preflight", help="Inspect render tools or verify a private media file without building or publishing")
    p.add_argument("--media",type=Path);p.add_argument("--receipt",type=Path)
    sub.add_parser("queue-status")
    sub.add_parser("animate-next")
    a=ap.parse_args()
    if a.cmd=="status":r=status()
    elif a.cmd=="plan":
        dest=a.output or REPORTS/"runner_plans"/(datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")+"-"+uuid4().hex[:8])
        r=plan(a.project,dest);r["output"]=str(dest)
    elif a.cmd=="build-private":r=run_saved(a.project,a.plan_only)
    elif a.cmd=="flagship-preflight":
        from flagship_hybrid_preflight import preflight,receipt
        if bool(a.media)!=bool(a.receipt):ap.error("Provide both --media and --receipt")
        try:r=receipt(a.media,a.receipt) if a.media else preflight()
        except (OSError,ValueError,subprocess.SubprocessError) as e:ap.error(str(e))
    else:
        if a.cmd=="animate-next":cast()
        args=[sys.executable,str(HERE/"crushd_director_bridge.py")]
        if a.cmd=="animate-next":args.append("--next")
        return subprocess.call(args,cwd=HERE,env={**os.environ,**ENV})
    print(json.dumps(r,indent=2,default=str));return 0
if __name__=="__main__":raise SystemExit(main())
