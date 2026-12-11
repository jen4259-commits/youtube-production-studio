"""Generate one short, non-case-specific sample per approved host voice locally.

No downloads, paid services, release, or changes to the saved evidence edit.
"""
from __future__ import annotations
import argparse
import fcntl
import json
import shutil
from pathlib import Path
from uuid import uuid4

LINES=(
    ("karma","Every story has another side."),
    ("anon","Let's look at the evidence in context."),
    ("justice","An allegation is not the same as a finding."),
)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("workspace",type=Path)
    args=p.parse_args()
    workspace=args.workspace.expanduser().resolve()
    reports=Path.home()/"JiNXd_Diamond_Diagnostics"/"Launcher"/"reports"
    if workspace.parent!=(reports/"workspaces").resolve() or not workspace.name.startswith("case_batch_"):
        raise ValueError("Select an existing private case workspace.")
    from project_manager import Project
    from legacy_production_bridge import preflight,load_legacy,synthesize
    with (reports/"studio_job.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SystemExit("A production job is active; host probe deferred.")
        original=Project.load(str(workspace))
        if not all(original.case_info.get(k) is True for k in ("private_review_only","publication_hold")):
            raise ValueError("Expected private workspace.")
        free=shutil.disk_usage(workspace).free
        print("Free GB:",round(free/1e9,2),flush=True)
        if free<18_000_000_000:raise SystemExit("18 GB free-space reserve; no generation attempted.")
        config=preflight()
        if not config["voice_runtime_present"] or not all(config["voice_samples_present"].values()):
            raise SystemExit("Original voice runtime or samples missing. No replacement voices selected.")
        root=workspace/"host_voice_tests"/uuid4().hex[:12]
        root.mkdir(parents=True,exist_ok=False)
        project=Project("CrUsH-3d host voice test",str(root))
        project.case_info={"private_review_only":True,"publication_hold":True}
        project.scenes=[{"id":"host_voice_test","dialogue":[{"speaker":role,"text":line} for role,line in LINES]}]
        voices=load_legacy(Path(config["scripts"]),"runway_narration")
        print("Testing approved host voices with short editorial lines.",flush=True)
        try:
            parts=synthesize(project,config,voices,lambda s:print(s,flush=True))
        except Exception as exc:
            (root/"voice_test_failure.json").write_text(json.dumps({"status":"failed","error":str(exc),"publication_approved":False},indent=2),encoding="utf-8")
            raise
        result={"status":"host_samples_generated","publication_approved":False,
                "voice_identity_and_playback_review_required":True,"parts":parts}
        (root/"voice_test_receipt.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
        print(json.dumps(result,indent=2),flush=True)

if __name__=="__main__":main()
