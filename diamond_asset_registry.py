"""Index the existing inventory, without moving or reading any source media."""
from __future__ import annotations
import argparse
import collections
import csv
import json
from pathlib import Path
import re
import sqlite3
from datetime import datetime
from uuid import uuid4

EP = re.compile(r"^EP[-_ ]?0*(\d{1,3})[_ -]+(.+)$",re.I)
LIB = re.compile(r"0[12]_Episodes_Master_EP\d+-EP\d+",re.I)
ALLOWED = {
    "raw_clips": {".mp4",".mov",".mkv",".webm",".m4v",".avi",".wav",".mp3"},
    "06_raw_clips": {".mp4",".mov",".mkv",".webm",".m4v",".avi",".wav",".mp3"},
    "captions": {".srt",".vtt",".ass"},
    "subtitles": {".srt",".vtt",".ass"},
    "voiceovers": {".wav",".mp3",".m4a",".flac"},
    "voiceover_v136": {".wav",".mp3",".m4a",".flac"},
    "blueprints": {".md",".txt",".csv",".pdf",".docx"},
    "research": {".md",".txt",".csv",".pdf",".docx"},
    "evidence": {".md",".txt",".csv",".pdf",".docx"},
}
FIELDS=("path","name","bytes","modified_ns","episode","kind","match","canonical","cloud_mount","placeholder","sha256","status")
def yes(value):
    return str(value).casefold()=="true"

def identity(folder):
    m=EP.fullmatch(folder.name)
    if m:return int(m[1]),re.sub(r"[^a-z0-9]+"," ",m[2].casefold()).strip()
    return None

def target_for(row,root,folders):
    if yes(row["canonical"]):return None,"already_in_library"
    if yes(row["cloud_mount"]) or yes(row["placeholder"]):return None,"cloud_review_required"
    p=Path(row["path"])
    if not p.is_absolute():return None,"unexpected_path"
    if row["kind"]=="code":return None,"historical_code_review"
    ancestors=[a for a in p.parents if identity(a)]
    if len(ancestors)!=1:return None,"episode_identity_review"
    episode=ancestors[0]
    if not any(LIB.fullmatch(a.name) for a in episode.parents):return None,"source_library_review"
    matches=folders.get(identity(episode),[])
    if len(matches)!=1:return None,"destination_case_review"
    rel=p.relative_to(episode)
    if len(rel.parts)<2:return None,"asset_category_review"
    category=rel.parts[0].casefold()
    if rel.suffix.casefold() not in ALLOWED.get(category,set()):return None,"asset_category_review"
    if category=="06_raw_clips":rel=Path("RAW_CLIPS",*rel.parts[1:])
    target=matches[0]/rel
    if not target.is_relative_to(root) or target.resolve()!=target:return None,"unsafe_destination"
    if target.exists():return target,"existing_destination_review"
    return target,"missing_candidate_review"

def build(root,inventory):
    root=root.resolve(strict=True)
    studio=root/"08_Diamond_Studio"
    inventory=inventory.resolve(strict=True)
    if not inventory.is_relative_to(studio/"asset_inventory"):raise ValueError("Select an existing canonical inventory report.")
    folders=collections.defaultdict(list)
    for base in root.iterdir():
        if not LIB.fullmatch(base.name) or not base.is_dir() or base.is_symlink():continue
        for p in base.iterdir():
            if p.is_dir() and not p.is_symlink() and identity(p):folders[identity(p)].append(p)
    with (inventory/"assets.csv").open(encoding="utf-8",newline="") as stream:
        reader=csv.DictReader(stream)
        if not set(FIELDS)<=set(reader.fieldnames or []):raise ValueError("Unexpected inventory format")
        rows=[{k:r[k] for k in FIELDS} for r in reader if r["match"]=="project_candidate"]
    out=studio/"asset_registry"/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6])
    out.mkdir(parents=True)
    plan=[]
    for r in rows:
        target,status=target_for(r,root,folders)
        plan.append({**r,"destination":str(target or ""),"recovery_status":status})
    by_dest=collections.defaultdict(list)
    for r in plan:
        if r["recovery_status"]=="missing_candidate_review":by_dest[r["destination"]].append(r)
    for matches in by_dest.values():
        hashes={r["sha256"] for r in matches}
        if len(matches)>1 and ("" in hashes or len(hashes)!=1):
            for r in matches:r["recovery_status"]="conflicting_or_unhashed_sources"
    # Only catalog records; these are not verified production inputs.
    columns=(*FIELDS,"destination","recovery_status")
    with (out/"master_asset_index.csv").open("x",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=columns);writer.writeheader();writer.writerows(plan)
    with sqlite3.connect(out/"master_asset_index.sqlite3") as db:
        db.execute("CREATE TABLE assets ("+", ".join(c+" TEXT" for c in columns)+")")
        db.executemany("INSERT INTO assets VALUES ("+",".join("?" for _ in columns)+")",([r[c] for c in columns] for r in plan))
        db.execute("CREATE INDEX episode_idx ON assets(episode)")
        db.execute("CREATE INDEX sha_idx ON assets(sha256)")
        db.execute("CREATE INDEX recovery_idx ON assets(recovery_status)")
    pending=[r for r in plan if r["recovery_status"]=="missing_candidate_review"]
    with (out/"missing_local_candidates.csv").open("x",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=columns);writer.writeheader();writer.writerows(pending)
    summary={"status":"indexed_review_required","source_inventory":str(inventory),"registry":str(out),
             "indexed_project_candidates":len(plan),
             "by_recovery_status":dict(collections.Counter(r["recovery_status"] for r in plan)),
             "unique_missing_destinations":len({r["destination"] for r in pending}),
             "missing_candidate_logical_bytes":sum(max(int(r["bytes"]) for r in pending if r["destination"]==d) for d in {r["destination"] for r in pending}),
             "duplicate_case_folder_identities":sum(len(v)>1 for v in folders.values()),
             "asset_moves":0,"asset_copies":0,"publication_approved":False,
             "limitations":"Snapshot index; not verified asset provenance or a complete cloud inventory. Proposed destinations require source byte and case review before import."}
    (out/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    return summary

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("inventory",type=Path)
    a=p.parse_args()
    root=Path.home()/"Desktop"/"JiN-Xd_Production_Library"
    print(json.dumps(build(root,a.inventory),indent=2))
    print("Catalog and recovery plan created. No originals moved, copied, deleted or uploaded.")
if __name__=="__main__":main()
