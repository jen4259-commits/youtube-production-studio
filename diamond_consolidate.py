"""Stage canonical V13 Diamond paths. No render, publish, install, deletion or scheduler changes."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
from uuid import uuid4

def git(root,*args):
    return subprocess.check_output(["git","-C",str(root),*args],text=True,stderr=subprocess.STDOUT).strip()

def stage(checkout,commit,home):
    home=Path(home).resolve()
    checkout=Path(checkout).resolve(strict=True)
    if not re.fullmatch(r"[0-9a-f]{40}",commit):raise ValueError("An exact reviewed commit is required.")
    if git(checkout,"rev-parse",commit)!=commit:raise ValueError("Commit unavailable in the existing checkout.")
    if git(checkout,"status","--porcelain"):raise ValueError("Existing checkout has local changes; preserve them before consolidation.")
    root=(home/"Desktop"/"JiN-Xd_Production_Library").resolve(strict=True)
    scripts=root/"04_Scripts_Assemblers_And_Workflows"
    studio=root/"08_Diamond_Studio"
    engine=scripts/"Diamond_Engine"
    native=scripts/"Diamond_Native_Source"
    original=home/"JiNXd_Diamond_Diagnostics"/"Autopilot_Source"/"diamond_autopilot"
    old_reports=home/"JiNXd_Diamond_Diagnostics"/"Launcher"/"reports"
    old_projects=home/"youtube-production-studio"/"projects"
    runtime=home/"Library"/"Application Support"/"JiN-Xd Studio"
    python=home/"youtube-production-studio"/".venv"/"bin"/"python"
    required=[scripts,original/"Sources",old_reports,python]
    for path in required:
        if not path.exists():raise FileNotFoundError(str(path))
    native_names=("PipelineRunner.swift","ContentView.swift","StudioApp.swift","EpisodeModels.swift")
    bridge_names=("studio_actions.py","launcher_bridge.py","autopilot.py","project_inspector.py","build_review.command","install_schedule.py","test_autopilot.py","test_studio_actions.py")
    native_files=[original/"Sources"/name for name in native_names]
    native_files.extend(original/name for name in bridge_names)
    missing=[str(p) for p in native_files if not p.is_file() or p.is_symlink()]
    if missing:raise ValueError("Missing original native source files: "+", ".join(missing))
    if engine.exists() or native.exists():
        raise FileExistsError("Canonical engine or native source already exists; refusing to overwrite.")
    # Copy only the allowlisted original code, never OAuth or credential files.
    studio.mkdir(exist_ok=True)
    manifest=studio/"consolidation_pending.json"
    if manifest.exists():raise FileExistsError("Existing consolidation manifest preserved.")
    suffix=uuid4().hex[:8]
    stage_engine=scripts/(".Diamond_Engine_pending_"+suffix)
    stage_native=scripts/(".Diamond_Native_pending_"+suffix)
    subprocess.run(["git","clone","--local","--no-hardlinks","--no-checkout",str(checkout),str(stage_engine)],check=True)
    git(stage_engine,"checkout","--detach",commit)
    git(stage_engine,"remote","set-url","origin","https://github.com/jen4259-commits/youtube-production-studio.git")
    stage_native.mkdir()
    (stage_native/"Sources").mkdir()
    hashes={}
    for p in native_files:
        rel=p.relative_to(original)
        dest=stage_native/rel
        shutil.copy2(p,dest)
        hashes[str(rel)]=hashlib.sha256(dest.read_bytes()).hexdigest()
    if git(stage_engine,"rev-parse","HEAD")!=commit:raise ValueError("Staged engine commit mismatch.")
    if engine.exists() or native.exists():raise FileExistsError("Destination appeared during staging.")
    stage_engine.rename(engine)
    stage_native.rename(native)
    # All old references remain live until the reviewed migration and app build.
    # Do not move reports: project.json contains absolute source/cache paths.
    schedule=home/"Library"/"LaunchAgents"/"com.jinxd.studio.diamond.daily.plist"
    schedule_entry={"exists":schedule.is_file(),"changed":False}
    if schedule.is_file():
        cfg=plistlib.loads(schedule.read_bytes())
        argv=cfg.get("ProgramArguments",[])
        schedule_entry["script"]=argv[2] if len(argv)>2 else None
    record={"status":"staged_not_active","library":str(root),"checkout":str(engine),
            "engine_commit":commit,"native_source":str(native),"native_source_hashes":hashes,
            "native_source_status":"original Autopilot snapshot; integration pending",
            "app":str(studio/"JiN-Xd Diamond Studio.app"),
            "desired_output":str(studio/"reports"),
            "existing_output":str(old_reports),"existing_projects":str(old_projects),
            "python":str(python),"voice_python":str(runtime/"voice"/"bin"/"python"),
            "whisper_python":str(runtime/"whisper"/"bin"/"python"),
            "tracker":str(root/"00_Trackers_And_Blueprints"),
            "episodes":str(root/"01_Episodes_Master_EP01-EP100"),
            "host_media":str(root/"03_Host_Media_Intros_Outros_And_BRoll"/"01_Host_Media_And_Intros"/"HOST_MEDIA"),
            "render_outputs":str(root/"05_Renders_Captions_And_Upload_Ready"),
            "archive":str(root/"99_Archive_Duplicates_And_Old_Versions"),
            "existing_schedule":schedule_entry,
            "production_enabled":False,"publication_approved":False,"paid_services":False,
            "remaining":["Finish source-first assembly and native integration.",
                         "Validate and migrate absolute workspace references without duplicate media.",
                         "Build and verify the canonical app and shared configuration.",
                         "Redirect existing daily schedule only after acceptance; retire obsolete launchers without deleting originals."]}
    with manifest.open("x",encoding="utf-8") as stream:json.dump(record,stream,indent=2)
    return record,manifest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--checkout",required=True,type=Path)
    p.add_argument("--commit",required=True)
    args=p.parse_args()
    record,manifest=stage(args.checkout,args.commit,Path.home())
    print(json.dumps(record,indent=2))
    print("CONSOLIDATION MANIFEST: "+str(manifest))
    print("STAGED ONLY — no old paths, installed app, scheduler, media or credentials changed.")
if __name__=="__main__":main()
