"""Read-only Mac-local audit. Does not render, publish, install or spend credits."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
from jinxd_production import default_library_root, HOST_MEDIA_RELATIVE, approved_episode_opening

def audit(library=None):
    root=Path(library).expanduser().resolve() if library else default_library_root().resolve()
    scripts=root/"04_Scripts_Assemblers_And_Workflows"
    runtime=Path.home()/"Library"/"Application Support"/"JiN-Xd Studio"
    host=root/HOST_MEDIA_RELATIVE
    tools={n:shutil.which(n) for n in ("ffmpeg","ffprobe","yt-dlp","swift","ollama","git")}
    output={"system":platform.system(),"architecture":platform.machine(),"library":str(root),
            "tools":tools,"scripts":{},"host_media":{},"tracker":{},"episodes":{},
            "blockers":[],"publication":"disabled","paid_services":"disabled"}
    for name in ("studio_runtime.py","jinxd_construction_agent_v13_hardened.py","runway_narration.py","faster_whisper_runner.py"):
        p=scripts/name
        output["scripts"][name]=p.is_file() and p.stat().st_size>0
    for name in ("voice","whisper"):
        output["scripts"][name+"_runtime"]=(runtime/name/"bin"/"python").is_file()
    try:
        opening=approved_episode_opening(host)
        output["host_media"]["approved_opening"]=str(opening)
    except Exception as exc:
        output["blockers"].append("Approved opening: "+str(exc))
    # The renderer loads pinned references for all three hosts. Do not
    # substitute a legacy filename check for the same identity validation.
    from crushd_voice_identity import load_role
    output["voice_identities"]={}
    for role in ("karma","anon","justice"):
        key=role+"_approved_reference"
        try:
            _,_,identity=load_role(role)
            output["host_media"][key]=True
            output["voice_identities"][role]={"status":"registered_reference_verified","identity":identity}
        except (OSError,ValueError,KeyError,TypeError) as exc:
            output["host_media"][key]=False
            output["voice_identities"][role]={"status":"blocked","reason":str(exc)}
    output["justice_voice_identity"]=output["voice_identities"]["justice"]
    tracker=root/"07_Neon_Case_Tracker_WebApp"
    output["tracker"]={"directory":tracker.is_dir(),"builder":(tracker/"build_tracker_data.py").is_file(),
                       "firebase_config":(tracker/"firebase.json").is_file()}
    sources=[root/"01_Episodes_Master_EP01-EP100",root/"01_Episodes_Master_EP101-EP200"]
    import re
    for p in sorted(p for source in sources for p in source.glob("EP-*")):
        m=re.match(r"EP-(\d{1,3})(?:_|$)",p.name)
        if not p.is_dir() or not m:
            continue
        ep=f"EP-{int(m[1]):02d}"
        output["episodes"].setdefault(ep,[]).append({"folder":p.name,"raw_video_count":sum(
            1 for f in (p/"RAW_CLIPS").glob("*") if f.is_file() and f.suffix.lower() in
            {".mp4",".mov",".webm",".mkv"} and f.stat().st_size>0)})
    output["planned_episode_ids_missing_directory"]=[f"EP-{i:02d}" for i in range(1,201) if f"EP-{i:02d}" not in output["episodes"]]
    output["duplicate_episode_ids"]=[k for k,v in output["episodes"].items() if len(v)>1]
    # Catalog entries are assignments, not prebuilt evidence packages.
    output["episode_catalog"]={"purpose":"production_assignments","local_raw_media_required":False,
        "evidence_policy":"Acquire and verify current case records and relevant media at production time.",
        "unique_assignment_count":sum(len(v)==1 for v in output["episodes"].values()),
        "duplicate_ids_require_resolution":output["duplicate_episode_ids"],
        "missing_directory_ids_are_inventory_only":True}
    for ep,rows in output["episodes"].items():
        for row in rows:
            row["assignment_status"]="ambiguous_assignment" if len(rows)>1 else "assignment_present"
            row["local_raw_media_status"]="candidate_media_present" if row["raw_video_count"] else "not_staged_expected"
            row["case_evidence_verified"]=False
    for n in ("ffmpeg","ffprobe","yt-dlp","ollama"):
        if not tools[n]:
            output["blockers"].append("Missing tool: "+n)
    for n,ok in output["scripts"].items():
        if not ok:
            output["blockers"].append("Missing runtime component: "+n)
    for n,ok in output["host_media"].items():
        if not ok:
            output["blockers"].append("Missing host asset: "+n)
    if root.is_dir():
        output["free_disk_gb"]=round(shutil.disk_usage(root).free/1e9,2)
    else:
        output["blockers"].append("Production library is missing.")
    if platform.system()!="Darwin":
        output["blockers"].append("This is not the target Mac.")
    output["local_preflight_passed"]=not output["blockers"]
    output["end_to_end_production_verified"]=False
    return output

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--library")
    args=p.parse_args()
    result=audit(args.library)
    print(json.dumps(result,indent=2,ensure_ascii=False))
    raise SystemExit(0 if result["local_preflight_passed"] else 1)
