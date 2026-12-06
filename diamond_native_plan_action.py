"""Native action adapter for private evidence planning only.
The same batch backend and workspace guard are used as the terminal runner.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

def plan_workspace(workspace, output):
    root=Path(output).expanduser().resolve()
    actual=Path.home()/"JiNXd_Diamond_Diagnostics"/"Launcher"/"reports"
    if root!=actual.resolve():raise ValueError("Configured reports root differs from private batch backend root.")
    path=Path(workspace).expanduser().resolve()
    if path.parent!=(root/"workspaces").resolve() or not path.name.startswith("case_batch_"):
        raise ValueError("Choose an existing private batch workspace.")
    data=json.loads((path/"project.json").read_text())
    info=data["case_info"]
    if not all(info.get(k) is True for k in ("private_review_only","local_first_batch","publication_hold","local_only")):
        raise ValueError("The workspace is not an existing local-only private batch.")
    command=[sys.executable,"-u",str(Path(__file__).with_name("diamond_batch_production.py")),
             "--case",info["case_name"],"--episode",info["episode"],"--resume",str(path),"--plan-only"]
    if info.get("recovery_request_id"):command.extend(["--request-id",str(info["recovery_request_id"])])
    env={**os.environ,"JINXD_TTS_PROVIDER":"local","HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1"}
    receipt_path=None
    with subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,
                          encoding="utf-8",errors="replace",env=env) as child:
        for line in child.stdout:
            print(line.rstrip(),flush=True)
            if line.startswith("BATCH REPORT: "):receipt_path=Path(line.partition(": ")[2].strip()).resolve()
        code=child.wait()
    if receipt_path is None or receipt_path.parent!=root or not receipt_path.name.startswith("batch_"):
        raise RuntimeError("No valid private batch receipt was returned.")
    receipt=json.loads(receipt_path.read_text())
    if code!=0 or receipt.get("engine_status") not in {"source_plan_ready_for_review","source_catalog_ready_for_review"}:
        return {"status":"Source planning blocked","reportPath":str(receipt_path),"errors":receipt.get("errors",[])}
    timeline=Path(receipt["source_first_timeline"]).resolve()
    if not timeline.is_relative_to(path/"auto_builds") or not timeline.is_file():
        raise ValueError("Invalid source plan receipt path.")
    edit=receipt.get("source_edit") or {}
    edit_path=edit.get("project")
    if edit_path and (not Path(edit_path).resolve().is_relative_to(path/"auto_builds") or not (Path(edit_path)/"project.json").is_file()):
        raise ValueError("Invalid editable source project receipt.")
    details=[f"Source candidates: {float(receipt.get('planned_source_seconds') or 0)/60:.2f} minutes",
             f"Audio stream coverage: {float(receipt.get('known_audio_source_seconds') or 0)/60:.2f} minutes",
             "Private evidence candidates — visual and editorial review required.",
             "No episode rendering, narration generation or publication performed."]
    return {"status":"Evidence timeline prepared" if edit_path else "Source catalog prepared",
            "reportPath":str(receipt_path),"sourcePlanPath":str(timeline),
            "sourceEditPath":edit_path,"details":details,"errors":[]}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    try:result=plan_workspace(args.workspace,args.output)
    except Exception as exc:result={"status":"Source planning blocked","errors":[str(exc)]}
    print("JINXD_RESULT "+json.dumps(result,ensure_ascii=False),flush=True)

if __name__=="__main__":main()
