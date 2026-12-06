"""Batch consolidation acceptance. No originals moved, cloud uploads, scheduler changes or rendering."""
from __future__ import annotations
import argparse
import ast
import collections
import csv
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime
from uuid import uuid4

def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):h.update(block)
    return h.hexdigest()

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def yes(value):return str(value).casefold()=="true"

def relative_safe(path,root):
    return path.is_absolute() and path.resolve()==path and path.is_relative_to(root)

def latest(folder,filename):
    paths=sorted(folder.glob("*/"+filename))
    if not paths:raise FileNotFoundError(str(folder/filename))
    return paths[-1]

def bucket(row):
    name=Path(row["path"]).name.casefold()
    context=row["path"].casefold()
    if row["kind"]=="code":return "historical_code"
    if re.search(r"host_media|karma|anonymous|justice|roundtable|anon_clean",context):
        if re.search(r"sample|voice|narrat",name):return "host_voice_candidate"
        return "host_media_candidate"
    if re.search(r"music|soundtrack|instrumental|underscore|theme|intro.bed|bgm",name):return "music_candidate"
    if row["episode"]:return "episode_"+row["kind"]
    return "unassigned_"+row["kind"]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workspace",type=Path)
    a=p.parse_args()
    home=Path.home()
    root=(home/"Desktop"/"JiN-Xd_Production_Library").resolve(strict=True)
    studio=root/"08_Diamond_Studio"
    config=read_json(studio/"consolidation_pending.json")
    if config.get("production_enabled") is not False or Path(config["library"]).resolve()!=root:raise ValueError("Expected staged inactive consolidation.")
    engine=Path(config["checkout"]).resolve(strict=True)
    native=Path(config["native_source"]).resolve(strict=True)
    if not engine.is_relative_to(root) or not native.is_relative_to(root):raise ValueError("Noncanonical staged source")
    if Path(__file__).resolve().parent!=engine:raise ValueError("Run batch from the staged canonical engine.")
    out=studio/"consolidation_batches"/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6])
    out.mkdir(parents=True)
    summary={"status":"review_required","production_enabled":False,"publication_approved":False,"paid_services":False,
             "library":str(root),"batch":str(out),"asset_moves":0,"asset_deletions":0,"blockers":[]}
    print("1/5 Verify canonical native source and runtime paths",flush=True)
    mismatches=[]
    for name,expected in config["native_source_hashes"].items():
        path=native/name
        if not relative_safe(path,native) or not path.is_file() or digest(path)!=expected:mismatches.append(name)
    summary["native_source_hash_mismatches"]=mismatches
    summary["engine_commit"]=subprocess.check_output(["git","-C",str(engine),"rev-parse","HEAD"],text=True).strip()
    summary["engine_clean"]=not subprocess.check_output(["git","-C",str(engine),"status","--porcelain"],text=True).strip()
    summary["runtime_paths"]={k:Path(config[k]).is_file() for k in ("python","voice_python","whisper_python")}
    if mismatches:summary["blockers"].append("Native source differs from staged snapshot.")
    if not all(summary["runtime_paths"].values()):summary["blockers"].append("Runtime path missing.")
    bridge=native/"studio_actions.py"
    if bridge.is_file():
        tree=ast.parse(bridge.read_text(encoding="utf-8"))
        summary["native_action_functions"]=[n.name for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))]
        summary["native_duration_literals"]=sorted({n.value for n in ast.walk(tree) if isinstance(n,ast.Constant) and type(n.value) is int and n.value in {600,1800}})
    summary["blockers"].append("Native app not rebuilt or connected to evidence-first assembly.")
    print("2/5 Reconcile verified recovery copies and original index",flush=True)
    registry=latest(studio/"asset_registry","master_asset_index.csv").parent
    receipts=sorted(registry.glob("local_recovery_*.csv"))
    if not receipts:raise ValueError("No local recovery receipt.")
    with (registry/"master_asset_index.csv").open(encoding="utf-8",newline="") as f:rows=list(csv.DictReader(f))
    with receipts[-1].open(encoding="utf-8",newline="") as f:recovery=list(csv.DictReader(f))
    receipts_by_source={r["source"]:r for r in recovery}
    verified={};invalid=[];counts=collections.Counter();locations=[]
    for item in recovery:
        if item["status"] not in {"recovered_private_copy","already_recovered","exact_bytes_already_in_library","same_bytes_as_recovery_candidate"}:continue
        path=Path(item["canonical_location"])
        expected=item["sha256"]
        if not expected or not relative_safe(path,root) or not path.is_file():
            invalid.append(item["source"]);continue
        try:
            if str(path) not in verified:
                s=path.stat()
                if getattr(s,"st_flags",0)&0x40000000 or (s.st_size and not getattr(s,"st_blocks",1)):raise ValueError("offline")
                verified[str(path)]=digest(path)
            if verified[str(path)]!=expected:raise ValueError("changed")
        except (OSError,ValueError):invalid.append(item["source"])
    for row in rows:
        r=receipts_by_source.get(row["path"],{})
        preferred=""
        state=row["recovery_status"]
        if r and row["path"] not in invalid and r.get("canonical_location") in verified and verified[r["canonical_location"]]==r.get("sha256"):
            preferred=r["canonical_location"]
            state="verified_private_recovery" if Path(preferred).is_relative_to(studio/"Recovery_Inbox") else "verified_canonical_duplicate"
        elif yes(row["canonical"]):
            path=Path(row["path"])
            if relative_safe(path,root) and path.is_file():
                s=path.stat()
                if s.st_size==int(row["bytes"]) and s.st_mtime_ns==int(row["modified_ns"]) and not yes(row["placeholder"]) and not yes(row["cloud_mount"]):
                    preferred=str(path);state="canonical_snapshot_present"
                else:state="canonical_review_required"
            else:state="canonical_missing_or_changed"
        elif r:state=r["status"]
        group=bucket(row)
        counts[group]+=1
        locations.append({"original_path":row["path"],"episode_hint":row["episode"],"kind":row["kind"],"classification":group,
                          "preferred_path":preferred,"state":state,"sha256":r.get("sha256") or row["sha256"],
                          "active_evidence":False})
    fields=("original_path","episode_hint","kind","classification","preferred_path","state","sha256","active_evidence")
    with (out/"asset_catalog.csv").open("x",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(locations)
    with sqlite3.connect(out/"asset_catalog.sqlite3") as db:
        db.execute("CREATE TABLE assets ("+", ".join(k+" TEXT" for k in fields)+")")
        db.executemany("INSERT INTO assets VALUES ("+",".join("?" for _ in fields)+")",([str(r[k]) for k in fields] for r in locations))
        for k in ("episode_hint","classification","state","sha256"):db.execute(f"CREATE INDEX {k}_idx ON assets({k})")
    summary["asset_rows"]=len(locations)
    summary["classification"]=dict(counts)
    summary["asset_states"]=dict(collections.Counter(r["state"] for r in locations))
    summary["verified_recovery_destinations"]=len(verified)
    summary["invalid_recovery_references"]=len(invalid)
    if invalid:summary["blockers"].append("Some recovery receipts do not match current files.")
    summary["catalog"]=str(out/"asset_catalog.sqlite3")
    print("3/5 Audit old workspace and scheduler references",flush=True)
    schedule=home/"Library"/"LaunchAgents"/"com.jinxd.studio.diamond.daily.plist"
    if schedule.is_file():
        argv=plistlib.loads(schedule.read_bytes()).get("ProgramArguments",[])
        summary["schedule_references_canonical_engine"]=any(str(engine) in arg for arg in argv)
        if not summary["schedule_references_canonical_engine"]:summary["blockers"].append("Daily schedule still targets an older engine.")
    old=Path(config["existing_output"])
    workspace_dir=old/"workspaces"
    summary["existing_workspace_count"]=len(list(workspace_dir.glob("*/project.json")))
    summary["blockers"].append("Existing absolute workspace paths retained until migration validation.")
    print("4/5 Check the existing private source-first edit",flush=True)
    if a.workspace:
        workspace=a.workspace.resolve(strict=True)
        if workspace.parent!=workspace_dir.resolve() or not workspace.name.startswith("case_batch_"):raise ValueError("Expected existing private batch workspace.")
        data=read_json(workspace/"project.json")
        info=data["case_info"]
        if not all(info.get(k) is True for k in ("private_review_only","publication_hold","local_first_batch","local_only")):raise ValueError("Unsafe workspace.")
        plans=sorted((workspace/"auto_builds").glob("*/source_first_timeline.json"))
        if plans:
            plan=read_json(plans[-1])
            cuts=plan.get("selected_cuts",[])
            summary["source_plan"]={"path":str(plans[-1]),"selected_cuts":len(cuts),"source_seconds":plan.get("planned_source_seconds"),"status":"historical_candidates_only"}
            # Reuse the exact existing plan, with the media metadata from the same
            # build report. No research, voice generation or clip render.
            report_path=plans[-1].parent/"build_report.json"
            if not report_path.is_file():
                matches=[]
                for report in plans[-1].parent.glob("*.json"):
                    if report.stat().st_size>25_000_000:continue
                    try:
                        obj=read_json(report)
                        if isinstance(obj,dict) and isinstance(obj.get("media"),list) and obj.get("source_first_timeline")==str(plans[-1]):matches.append(report)
                    except (OSError,ValueError):continue
                if len(matches)==1:report_path=matches[0]
            if report_path.is_file() and cuts:
                try:
                    report=read_json(report_path)
                    if report.get("source_first_timeline")!=str(plans[-1]):raise ValueError("Report does not match plan.")
                    media=report["media"]
                    for cut in cuts:
                        source=Path(cut["path"])
                        s=source.stat()
                        if getattr(s,"st_flags",0)&0x40000000 or (s.st_size and not getattr(s,"st_blocks",1)):raise ValueError("Source offline")
                        if digest(source)!=cut["sha256"]:raise ValueError("Source hash changed")
                    from project_manager import Project
                    from diamond_source_edit import prepare_source_edit
                    edit=prepare_source_edit(Project.load(str(workspace)),plan,media,out/"source_edit")
                    summary["source_edit"]={"project":edit["project"],"source_seconds":edit["source_seconds"],"caption_cue_count":edit["caption_cue_count"],"render_status":"not_started"}
                except (OSError,ValueError,KeyError,ImportError,TypeError) as e:
                    summary["blockers"].append("Private edit preparation blocked: "+str(e)[:350])
            else:summary["blockers"].append("Matching measured media report unavailable; no edit generated.")
        else:summary["blockers"].append("No prior source plan.")
    summary["blockers"].append("Complete evidence-first host assembly and editorial review pending.")
    print("5/5 Record remaining cloud review and activation gates",flush=True)
    summary["cloud_review_count"]=sum(r["state"]=="cloud_review_required" for r in locations)
    summary["cloud_status"]="Cloud roots identified in connected accounts; no cloud copies, sharing changes or migration executed."
    summary["free_disk_bytes"]=shutil.disk_usage(root).free
    summary["blockers"].append("Cloud reconciliation and verification incomplete.")
    (out/"batch_summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    # A single catalog pointer, not an activation configuration.
    pointer=studio/"asset_catalog_current.json"
    tmp=studio/(".asset_catalog_current_"+uuid4().hex+".json")
    tmp.write_text(json.dumps({"catalog":summary["catalog"],"batch":str(out),"production_enabled":False},indent=2),encoding="utf-8")
    os.replace(tmp,pointer)
    print(json.dumps(summary,indent=2),flush=True)
    print("BATCH SUMMARY:",out/"batch_summary.json",flush=True)
if __name__=="__main__":main()
