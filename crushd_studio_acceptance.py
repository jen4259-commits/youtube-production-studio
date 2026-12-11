"""Read-only studio acceptance check: exact backend, existing native sources,
private storage and production tools. No installs, downloads or publication.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from datetime import datetime,timezone
from uuid import uuid4

ROOT=Path(__file__).resolve().parent
NATIVE=Path.home()/"JiNXd_Diamond_Diagnostics"/"Autopilot_Source"/"diamond_autopilot"
REQUIRED=("ContentView.swift","PipelineRunner.swift")
def command(args,timeout=15):
    try:
        p=subprocess.run(args,cwd=ROOT,text=True,capture_output=True,timeout=timeout)
        return {"returncode":p.returncode,"output":p.stdout.strip()[:3000]}
    except (OSError,subprocess.SubprocessError) as exc:
        return {"returncode":None,"error":str(exc)[:250]}
def native_audit(root):
    root=Path(root).expanduser()
    files={}
    for name in REQUIRED:
        p=root/"Sources"/name
        if p.is_file():
            with p.open("rb") as f: h=hashlib.file_digest(f,"sha256").hexdigest()
            files[name]={"present":True,"sha256":h}
        else:files[name]={"present":False}
    actions=root/"studio_actions.py"
    return {"source_root":str(root),"swift_sources":files,"actions_present":actions.is_file(),
            "launcher_integration_verified":False}
def audit(native=NATIVE,tests=False):
    from diamond_capability_audit import audit as capabilities
    from production_validation import validate_code
    from jinxd_production import default_library_root
    from diamond_register_approved_opening import load_registered
    library=default_library_root()
    root=Path.home()/"JiNXd_Diamond_Diagnostics"/"Launcher"/"reports"/"acceptance"
    root.mkdir(parents=True,exist_ok=True)
    run=root/(datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"_"+uuid4().hex[:8])
    run.mkdir()
    report={"checked_at":datetime.now(timezone.utc).isoformat(),"platform":platform.platform(),
            "python":sys.executable,"checkout":str(ROOT),
            "commit":command(["git","rev-parse","HEAD"]),
            "working_tree":command(["git","status","--porcelain","--untracked-files=no"]),
            "native":native_audit(native),"publication_approved":False,
            "additional_spend_authorized":False,"full_episode_verified":False,
            "free_bytes":shutil.disk_usage(run).free,"checks":{}}
    for name,fn in [
        ("runtime_capabilities",capabilities),
        ("approved_opening",lambda:load_registered(Path(library)/"08_Diamond_Studio")),
        ("wardrobe",lambda:__import__("crushd_wardrobe").choose("EP-01")),
        ("legacy_runtime",lambda:__import__("legacy_production_bridge").preflight()),
    ]:
        try:
            data=fn()
            report["checks"][name]={"status":"observed" if data else "missing","result":data}
        except Exception as exc:
            report["checks"][name]={"status":"blocked","error":str(exc)[:500]}
    shared=os.environ.get("CRUSH3D_SHARED_ROOT","")
    report["shared_queue"]={"configured":bool(shared),
        "exists":bool(shared and (Path(shared).expanduser()/"Director_Queue").is_dir()),
        "gpu_render_verified":False}
    if tests:
        try:report["checks"]["regression"]=validate_code(ROOT,run/"unit_tests.log")
        except Exception as exc:report["checks"]["regression"]={"status":"failed","error":str(exc)[:600]}
    else:report["checks"]["regression"]={"status":"not_run"}
    report["report_path"]=str(run/"acceptance.json")
    (run/"acceptance.json").write_text(json.dumps(report,indent=2,default=str))
    return report
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--native-source",type=Path,default=NATIVE)
    p.add_argument("--tests",action="store_true")
    a=p.parse_args()
    print(json.dumps(audit(a.native_source,a.tests),indent=2,default=str))
if __name__=="__main__":main()
