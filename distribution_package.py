"""Private derivative handoff. No public posting, external hosting or paid API calls."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from delivery_tools import sha256, verify_receipt, media_info
from production_fulfillment import inspect_project
from subtitles import validate_srt

SHORT_DESTINATIONS=("youtube_shorts","tiktok","instagram_reels","facebook_reels")
def _metadata(approval):
    m=approval.get("metadata")
    if not isinstance(m,dict) or m.get("reviewed") is not True:
        raise ValueError("Review derivative metadata first.")
    if not isinstance(m.get("title"),str) or not m["title"].strip() or not isinstance(m.get("description"),str) or not isinstance(m.get("tags"),list) or not all(isinstance(t,str) for t in m["tags"]):
        raise ValueError("Derivative metadata requires title, description and tags.")
    return m

def _release(project):
    if project.case_info.get("private_review_only") or project.case_info.get("publication_hold"):
        raise ValueError("Held project cannot enter distribution.")
    blockers=inspect_project(project)["release_blockers"]+project.public_release_blockers()
    if blockers:
        raise ValueError("; ".join(blockers))
    master=project.root/"output"/"final_video.mp4"
    verify_receipt(project,master)
    if not project.case_info.get("captions_reviewed"):
        raise ValueError("Review master captions.")
    if project.case_info.get("drive_archive_status")!="verified" or not project.case_info.get("private_cloud_archive_confirmed"):
        raise ValueError("Verify the private Drive archive.")
    archive=json.loads((project.root/"output"/"drive_archive"/"manifest.json").read_text())
    if archive.get("archive_folder_id")!=project.case_info.get("drive_archive_folder_id"):
        raise ValueError("Wrong archive folder.")
    entries={f["path"]:f["sha256"] for f in archive["files"] if f.get("id")}
    if entries.get(master.name)!=sha256(master) or entries.get("captions.srt")!=sha256(project.root/"captions.srt"):
        raise ValueError("Archive does not match the current master.")
    return master, entries

def reviewed_short(project, package, approval):
    master,entries=_release(project)
    package=Path(package).resolve()
    root=(project.root/"output"/"short_candidates"/"exports").resolve()
    if package.parent!=root:
        raise ValueError("Expected an exported package within the current project.")
    video,captions=package/"clip.mp4",package/"clip.srt"
    receipt=json.loads((package/"receipt.json").read_text())
    candidate=json.loads((package/"candidate.json").read_text())
    identity=hashlib.sha256(json.dumps(candidate,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    if package.name!=identity or receipt.get("candidate_sha256")!=identity or receipt.get("video_sha256")!=sha256(video):
        raise ValueError("Short package identity mismatch.")
    srt=captions.read_text(encoding="utf-8")
    validate_srt(srt)
    if srt!=candidate["captions_srt"] or receipt.get("source_sha256")!=candidate.get("source_sha256"):
        raise ValueError("Source or captions do not match candidate.")
    if not all(approval.get(k) is True for k in ("rights_reviewed","editorial_reviewed","caption_reviewed","privacy_reviewed","private_upload_approved")):
        raise ValueError("Explicit derivative-specific review required.")
    if approval.get("video_sha256")!=sha256(video) or approval.get("caption_sha256")!=sha256(captions) or approval.get("master_sha256")!=sha256(master):
        raise ValueError("Approval does not match exact derivative and master.")
    if not any(s.get("verified") is True and s.get("url")==candidate["source_url"] for s in project.sources):
        raise ValueError("Review this derivative's original source in the project ledger.")
    if entries.get("short_"+identity+"_clip.mp4")!=sha256(video) or entries.get("short_"+identity+"_clip.srt")!=sha256(captions):
        raise ValueError("Archive the exact short package before delivery.")
    media=media_info(video)
    if not 14.9<=media["duration"]<=60.1 or not any(s.get("width")==1080 and s.get("height")==1920 for s in media["streams"]):
        raise ValueError("Short dimensions or duration invalid.")
    return video,captions,_metadata(approval)

def queue_short(project,package,approval,accounts):
    video,captions,m=reviewed_short(project,package,approval)
    return {"kind":"short","video":str(video),"captions":str(captions),"video_sha256":sha256(video),
            "caption_sha256":sha256(captions),"metadata":m,"publication_approved":False,
            "destinations":[{"destination":d,"account":accounts.get(d),
                "state":"private_adapter_available" if d=="youtube_shorts" and accounts.get(d) else
                        "adapter_not_connected" if accounts.get(d) else "account_not_configured"}
                for d in SHORT_DESTINATIONS]}
