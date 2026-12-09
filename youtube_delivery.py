"""Private, resumable YouTube delivery for reviewed masters. Never publishes publicly."""
from __future__ import annotations
from pathlib import Path
import re
from googleapiclient.http import MediaFileUpload
from delivery_tools import sha256, verify_receipt
from delivery_journal import DeliveryJournal
from production_fulfillment import inspect_project
from subtitles import validate_srt

def _channel(service, expected):
    if not expected or not re.fullmatch(r"UC[A-Za-z0-9_-]{22}",expected):
        raise ValueError("Configure the exact YouTube channel ID first.")
    response=service.channels().list(part="id",mine=True).execute()
    if not any(i.get("id")==expected for i in response.get("items",[])):
        raise ValueError("Authenticated YouTube channel does not match configured channel.")

def _video(service, video_id, channel):
    items=service.videos().list(part="snippet,status,processingDetails",id=video_id).execute().get("items",[])
    row=next((i for i in items if i.get("id")==video_id),None)
    if not row or row.get("snippet",{}).get("channelId")!=channel:
        raise ValueError("Uploaded video is not confirmed on the configured channel.")
    if row.get("status",{}).get("privacyStatus")!="private":
        raise ValueError("Video is not private; reconcile manually.")
    return row

def legacy_upload_guard(project, master, journal, key):
    """Old uploader receipts lack content hashes; preserve them, never guess identity."""
    import json
    import os
    from jinxd_production import default_library_root
    if journal.get(*key):
        return
    configured=os.environ.get("JINXD_LEGACY_UPLOAD_HISTORY")
    candidates=[Path(configured).expanduser()] if configured else [
        default_library_root()/"05_Renders_Captions_And_Upload_Ready"/"youtube_uploaded.json"]
    identity=" ".join(str(v) for v in (project.name,project.case_info.get("episode_id",""),
                    project.case_info.get("episode_name",""),str(project.root)))
    numbers={int(m) for m in re.findall(r"(?i)\bEP[-_ ]?(\d{1,3})(?!\d)",identity)}
    for p in candidates:
        if not p.is_file():
            continue
        history=json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(history,dict):
            raise ValueError("Legacy upload history is invalid; reconcile before uploading.")
        for ep,record in history.items():
            match=re.fullmatch(r"(?i)EP[-_ ]?(\d{1,3})",str(ep))
            if not isinstance(record,dict):
                continue
            if record.get("video_id") and ((match and int(match.group(1)) in numbers)
                                          or record.get("file")==master.name and master.name!="final_video.mp4"):
                raise ValueError("An older upload receipt already exists for this episode. Reconcile its remote ID before creating any new upload.")

def require_managed_editorial_review(project, master):
    """Require the existing independent final review, without granting approval."""
    if not project.case_info.get("managed_newsroom"):
        return
    import json
    from diamond_editorial_integrity import validate
    from datetime import datetime, timezone, timedelta
    if project.case_info.get("private_review_only") or project.case_info.get("publication_hold"):
        raise ValueError("Private research or held projects cannot enter delivery.")
    path = project.root / "editorial_review.json"
    if not path.is_file():
        raise ValueError("Managed newsroom final editorial review missing: editorial_review.json")
    review = json.loads(path.read_text(encoding="utf-8"))
    errors = validate(review, sha256(master))
    if errors:
        raise ValueError("; ".join(errors))
    if review.get("case_id") != str(project.case_info.get("episode", "")):
        raise ValueError("Final editorial review belongs to a different episode.")
    try:
        checked = datetime.fromisoformat(review["case_status_as_of"])
        now = datetime.now(timezone.utc)
        if checked.tzinfo is None or not timedelta(0) <= now-checked <= timedelta(hours=24):
            raise ValueError("Stale or undated review")
    except (TypeError, ValueError):
        raise ValueError("Refresh final case status using an offset-aware timestamp within 24 hours.")
    return

def deliver_private(project, service, channel_id, metadata, progress=None, thumbnail=None):
    """Record remote video ID before captions, never blindly reinsert a video."""
    if project.case_info.get("private_review_only") or project.case_info.get("publication_hold"):
        raise ValueError("Private research or held projects cannot enter delivery.")
    blockers=inspect_project(project)["release_blockers"]+project.public_release_blockers()
    if blockers:
        raise ValueError("; ".join(blockers))
    if not project.case_info.get("captions_reviewed") or metadata.get("reviewed") is not True:
        raise ValueError("Review captions and delivery metadata.")
    master=project.root/"output"/"final_video.mp4"
    verify_receipt(project,master)
    require_managed_editorial_review(project,master)
    captions=project.root/"captions.srt"
    validate_srt(captions.read_text(encoding="utf-8"))
    title=metadata["title"]
    description=metadata["description"]
    tags=metadata["tags"]
    if not isinstance(title,str) or not title.strip() or len(title)>100 or not isinstance(description,str) or len(description)>5000:
        raise ValueError("Invalid YouTube title or description.")
    if not isinstance(tags,list) or not all(isinstance(t,str) for t in tags) or sum(len(t)+3 for t in tags)>500:
        raise ValueError("Invalid YouTube tags.")
    thumb=Path(thumbnail).resolve() if thumbnail else None
    if thumb and (not thumb.is_file() or thumb.suffix.lower() not in {".jpg",".jpeg",".png"} or thumb.stat().st_size>2*1024*1024):
        raise ValueError("Use a reviewed JPEG/PNG thumbnail under 2 MB.")
    # Require a matching local receipt of the previously verified private archive.
    import json
    archive=json.loads((project.root/"output"/"drive_archive"/"manifest.json").read_text(encoding="utf-8"))
    if project.case_info.get("drive_archive_status")!="verified" or not project.case_info.get("private_cloud_archive_confirmed"):
        raise ValueError("Verify the private Drive archive before delivery.")
    if archive.get("archive_folder_id")!=project.case_info.get("drive_archive_folder_id"):
        raise ValueError("Archive folder does not match the project.")
    archived={f["path"]:f["sha256"] for f in archive.get("files",[]) if f.get("id")}
    if archived.get(master.name)!=sha256(master) or archived.get("captions.srt")!=sha256(captions):
        raise ValueError("The current master and captions are not in the verified archive.")
    return _deliver_media(project,service,channel_id,master,captions,metadata,thumb,"youtube_full",progress)

def _deliver_media(project,service,channel_id,master,captions,metadata,thumb,destination,progress):
    title,description,tags=metadata["title"],metadata["description"],metadata["tags"]
    if not isinstance(title,str) or not title.strip() or len(title)>100 or not isinstance(description,str) or len(description)>5000:
        raise ValueError("Invalid YouTube title or description.")
    if not isinstance(tags,list) or not all(isinstance(t,str) for t in tags) or sum(len(t)+3 for t in tags)>500:
        raise ValueError("Invalid YouTube tags.")
    _channel(service,channel_id)
    journal=DeliveryJournal(project.root/"output"/"delivery.sqlite3")
    digest=sha256(master)
    key=(destination,channel_id,digest)
    approved={"title":title,"description":description,"tags":tags,"categoryId":str(metadata.get("categoryId","25")),
              "caption_sha256":sha256(captions),"thumbnail_sha256":sha256(thumb) if thumb else None}
    if destination == "youtube_full":
        legacy_upload_guard(project,master,journal,key)
    row=journal.claim(*key,approved)
    if row is None:
        body={"snippet":{k:approved[k] for k in ("title","description","tags","categoryId")},
              "status":{"privacyStatus":"private","selfDeclaredMadeForKids":False}}
        request=service.videos().insert(part="snippet,status",body=body,
            media_body=MediaFileUpload(str(master),mimetype="video/mp4",chunksize=8*1024*1024,resumable=True))
        response=None
        while response is None:
            status,response=request.next_chunk(num_retries=3)
            if status is not None and progress:
                progress(status.progress())
        journal.submitted(*key,response["id"])
        row=journal.get(*key)
    video_id=row["remote_id"]
    remote=_video(service,video_id,channel_id)
    status=remote.get("status",{}).get("uploadStatus")
    processing=remote.get("processingDetails",{}).get("processingStatus")
    if status!="processed" or processing not in (None,"succeeded"):
        return {**row,"processing_status":processing or status,"video_url":"https://youtu.be/"+video_id}
    # Reconcile a previously created track by its content-specific name.
    name="English (JiN-Xd "+approved["caption_sha256"][:12]+")"
    tracks=service.captions().list(part="snippet",videoId=video_id).execute().get("items",[])
    matches=[t for t in tracks if t.get("snippet",{}).get("name")==name and t.get("snippet",{}).get("language")=="en"]
    if len(matches)>1:
        raise ValueError("Multiple matching remote captions; reconcile manually.")
    if not matches:
        if row.get("caption_id"):
            raise ValueError("Recorded remote caption no longer exists; reconcile manually.")
        journal.claim_caption(*key)
        inserted=service.captions().insert(part="snippet",
            body={"snippet":{"videoId":video_id,"language":"en","name":name,"isDraft":False}},
            media_body=MediaFileUpload(str(captions),mimetype="application/octet-stream")).execute()
        journal.caption(*key,inserted["id"])
        return {**journal.get(*key),"caption_processing":True}
    track=matches[0]
    if row.get("caption_id") and row["caption_id"]!=track["id"]:
        raise ValueError("Remote caption identity differs from receipt.")
    journal.caption(*key,track["id"])
    if track.get("snippet",{}).get("status")!="serving":
        return {**journal.get(*key),"caption_processing":True}
    if thumb and not row["thumbnail_verified"]:
        service.thumbnails().set(videoId=video_id,media_body=MediaFileUpload(str(thumb),
            mimetype="image/png" if thumb.suffix.lower()==".png" else "image/jpeg")).execute()
        journal.thumbnail(*key)
    journal.verify_private(*key)
    return {**journal.get(*key),"video_url":"https://youtu.be/"+video_id}

def deliver_private_short(project, service, channel_id, package, approval, progress=None):
    """Upload an explicitly reviewed derivative privately; never upload raw research candidates blindly."""
    from distribution_package import reviewed_short
    require_managed_editorial_review(project,project.root/"output"/"final_video.mp4")
    master,captions,metadata=reviewed_short(project,package,approval)
    return _deliver_media(project,service,channel_id,master,captions,metadata,None,"youtube_shorts",progress)
