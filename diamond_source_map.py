"""Map the original recording context before drafting or rendering.
No new downloads, TTS, uploads or media mutations. Transcript-only candidates
are not visually verified evidence."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
from datetime import datetime
from uuid import uuid4

def source_blocks(row, max_seconds=90.0):
    length=float(row.get("render_duration",row["duration"]))
    cues=sorted((c for c in row.get("cues",[]) if 0<=c["start"]<c["end"]<=length+.05 and str(c["text"]).strip()),key=lambda c:c["start"])
    groups=[];current=[]
    for cue in cues:
        if current and (cue["start"]-current[-1]["end"]>25 or cue["end"]-current[0]["start"]>max_seconds):
            groups.append(current);current=[]
        current.append(cue)
    if current:groups.append(current)
    result=[]
    for group in groups:
        start=max(0,float(group[0]["start"])-.5)
        end=min(length,float(group[-1]["end"])+.5)
        if end<=start:continue
        result.append({"source_start":start,"source_end":end,"duration":end-start,
                       "cues":group,"context_status":"machine transcript; visual context unverified"})
    return result

def main():
    from project_manager import Project
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("workspace",type=Path)
    a=p.parse_args()
    root=a.workspace.expanduser().resolve()
    project=Project.load(str(root))
    report=Path(project.case_info["latest_build_report"]).resolve()
    if not report.is_relative_to(root/"auto_builds"):raise ValueError("Unexpected report location.")
    data=json.loads(report.read_text())
    output=root/"source_maps"/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6])
    output.mkdir(parents=True)
    result={"case":project.case_info.get("case_name"),"sources":[],"private_only":True}
    print("SOURCE MAP — full transcript context before narration")
    for row in data["media"]:
        blocks=source_blocks(row)
        entry={"path":row["path"],"url":row.get("url",""),"duration":row["duration"],
               "blocks":blocks,"requires_visual_analysis":not bool(blocks)}
        result["sources"].append(entry)
        print(f'\n{Path(row["path"]).name} | {row["duration"]/60:.2f} min | {len(blocks)} source blocks')
        if not blocks:print("No speech transcript: separate visual review required.")
        for i,b in enumerate(blocks,1):
            b["id"]=f'{len(result["sources"])}-{i}'
            print(f'\nBLOCK {b["id"]} [{b["source_start"]:.2f}–{b["source_end"]:.2f}]')
            for c in b["cues"]:print(f'{c["start"]:.2f}–{c["end"]:.2f} {c["text"]}')
    path=output/"source_map.json"
    path.write_text(json.dumps(result,indent=2,ensure_ascii=False))
    print("\nSOURCE MAP: "+str(path))
    print("No render started. No existing media changed.")

if __name__=="__main__":main()
