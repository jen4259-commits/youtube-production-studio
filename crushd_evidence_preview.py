"""Render a bounded, watermarked local evidence preview from a saved private edit."""
from __future__ import annotations
import argparse
import math
import shutil
from pathlib import Path
from uuid import uuid4

def preview(project_path, seconds=60):
    from project_manager import Project
    from render import render_project
    seconds=float(seconds)
    if not math.isfinite(seconds) or not 1<=seconds<=120:
        raise ValueError("Preview duration must be between 1 and 120 seconds.")
    root=Path(project_path).expanduser().resolve()
    project=Project.load(str(root))
    if project.case_info.get("private_review_only") is not True or project.case_info.get("publication_hold") is not True or project.case_info.get("source_first_edit") is not True:
        raise ValueError("Expected a saved private evidence-only edit.")
    if shutil.disk_usage(root).free<15_000_000_000:
        raise RuntimeError("15 GB free-space reserve; preview deferred.")
    timeline=[]
    for item in project.timeline:
        start=float(item["start"])
        duration=min(float(item["duration"]),seconds-start)
        if duration>0:
            timeline.append(dict(item,duration=duration))
    if not timeline:raise ValueError("Empty preview sequence.")
    project.timeline=timeline
    project.case_info["partial_private_review"]=True
    folder=root/"private_previews"/uuid4().hex[:12]
    folder.mkdir(parents=True,exist_ok=False)
    output=folder/"EVIDENCE_PREVIEW_NOT_FOR_PUBLICATION.mp4"
    print("Rendering private evidence preview; captions are unverified.",flush=True)
    render_project(project,str(output),width=960,height=540,fps=24)
    print("PREVIEW: "+str(output),flush=True)
    return output

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project")
    p.add_argument("--seconds",type=float,default=60)
    args=p.parse_args()
    preview(args.project,args.seconds)
