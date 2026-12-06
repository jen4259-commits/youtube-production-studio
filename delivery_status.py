"""Read-only delivery status for the desktop, CLI, and future tracker sync."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sqlite3
from delivery_tools import sha256, verify_receipt
from delivery_journal import DESTINATIONS
from project_manager import Project

def status(project):
    out=project.root/"output"
    master=out/"final_video.mp4"
    result={"episode":project.name,"master":"missing","archive":"unconfirmed",
            "shorts":[],"podcast":None,"destinations":[],"warnings":[]}
    digest=None
    if master.is_file():
        try:
            info=verify_receipt(project,master)
            digest=sha256(master)
            result.update(master="render_receipt_verified",duration_seconds=info["duration"])
        except Exception as exc:
            result["master"]="unverified"
            result["warnings"].append("Master: "+str(exc))
    if digest and project.case_info.get("drive_archive_status")=="verified":
        try:
            archive=json.loads((out/"drive_archive"/"manifest.json").read_text())
            entries={f["path"]:f for f in archive["files"]}
            if (archive["archive_folder_id"]==project.case_info.get("drive_archive_folder_id")
                and entries[master.name]["sha256"]==digest
                and entries["captions.srt"]["sha256"]==sha256(project.root/"captions.srt")):
                result["archive"]="matching_local_archive_receipt"
        except (OSError,KeyError,ValueError) as exc:
            result["warnings"].append("Archive receipt: "+str(exc))
    for package in sorted((out/"short_candidates"/"exports").glob("*")):
        if not package.is_dir():
            continue
        try:
            receipt=json.loads((package/"receipt.json").read_text())
            candidate=json.loads((package/"candidate.json").read_text())
            if receipt.get("video_sha256")!=sha256(package/"clip.mp4"):
                raise ValueError("Video checksum mismatch")
            if (package/"clip.srt").read_text()!=candidate["captions_srt"]:
                raise ValueError("Caption checksum mismatch")
            result["shorts"].append({"path":str(package/"clip.mp4"),
                "caption_path":str(package/"clip.srt"),"video_sha256":receipt["video_sha256"],"status":"private_review_required",
                "source_url":candidate["source_url"]})
        except (OSError,ValueError,KeyError) as exc:
            result["warnings"].append("Short package "+package.name+": "+str(exc))
    if digest:
        package=out/"podcasts"/digest
        if package.is_dir():
            try:
                receipt=json.loads((package/"receipt.json").read_text())
                if receipt["master_sha256"]!=digest or receipt["audio_sha256"]!=sha256(package/"episode.mp3"):
                    raise ValueError("Podcast checksum mismatch")
                result["podcast"]={"path":str(package/"episode.mp3"),"status":"local_audio_review_required"}
            except (OSError,KeyError,ValueError) as exc:
                result["warnings"].append("Podcast: "+str(exc))
    receipts=[]
    ledger=out/"delivery.sqlite3"
    if ledger.is_file():
        try:
            db=sqlite3.connect(ledger.resolve().as_uri()+"?mode=ro",uri=True)
            try:
                db.row_factory=sqlite3.Row
                receipts=[dict(r) for r in db.execute("SELECT * FROM deliveries")]
            finally:
                db.close()
        except sqlite3.Error as exc:
            result["warnings"].append("Delivery database: "+str(exc))
    for destination in DESTINATIONS:
        hashes={x["video_sha256"] for x in result["shorts"]} if destination in {"youtube_shorts","tiktok","instagram_reels","facebook_reels"} else {digest} if digest else set()
        current=[r for r in receipts if r["destination"]==destination and r["asset_hash"] in hashes]
        if destination in {"youtube_full","youtube_shorts"}:
            state="receipt_recorded" if current else "not_submitted"
        else:
            state="adapter_not_connected"
        result["destinations"].append({"destination":destination,"status":state,
                                      "receipts":current})
    result["publication_confirmed"]=False
    result["cleanup_allowed"]=False
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project")
    args=p.parse_args()
    print(json.dumps(status(Project.load(args.project)),indent=2,ensure_ascii=False))

if __name__=="__main__":
    main()
