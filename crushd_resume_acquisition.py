"""Resume a private fresh assignment from its own completed acquisition report."""
from pathlib import Path
import json
import hashlib
from source_research import SourceResearchEngine
from crushd_source_freshness import capture,text_hash,write_new

def recover(project, prior_path, work, progress):
    prior_path=Path(prior_path).expanduser().resolve(strict=True)
    root=project.root.resolve()
    if prior_path.name!="build_report.json" or prior_path.parent.parent!=root/"auto_builds":
        raise ValueError("Recovery requires a build report from this exact private workspace.")
    prior=json.loads(prior_path.read_text())
    if prior.get("fresh_assignment") is not True or not prior.get("source_edit") or prior.get("private_only") is not True:
        raise ValueError("Prior fresh acquisition and saved evidence edit required.")
    old_snapshot=Path(prior["source_snapshot"]).resolve(strict=True)
    if old_snapshot.parent!=prior_path.parent:
        raise ValueError("Source snapshot is not from this build.")
    original=json.loads(old_snapshot.read_text())
    subject=project.case_info["case_name"]
    if original.get("case_name")!=subject:
        raise ValueError("Source snapshot case mismatch.")
    media=[]
    for row in prior["media"]:
        if not row.get("discovery_lane") or not row.get("cues"):
            continue
        path=Path(row["path"]).resolve(strict=True)
        if not path.is_relative_to(root/"auto_source_cache"):
            raise ValueError("Acquired media must belong to the current workspace cache.")
        with path.open("rb") as handle:
            actual=hashlib.file_digest(handle,"sha256").hexdigest()
        if actual!=row.get("sha256"):
            raise ValueError("Saved acquired media changed: "+path.name)
        media.append(row)
    if not media:
        raise ValueError("No previously acquired transcribed media remains.")
    records=[];errors=[]
    with SourceResearchEngine(cache_path=root/"research_cache.sqlite3",cache_ttl_seconds=0) as engine:
        for old in original.get("sources",[]):
            url=old["url"]
            try:
                src=engine.fetch(url,force=True)
                if not src.content.strip() or not src.fetched_at:
                    raise ValueError("No newly retrieved text.")
                records.append({"url":url,"title":src.title,"publisher":src.publisher,
                    "content":src.content[:18000],"published_at":src.published_at,
                    "fetched_at":src.fetched_at,"content_sha256":text_hash(src.content),
                    "image_leads":[]})
            except Exception as exc:
                errors.append({"url":url,"error":str(exc)[:250]})
    snapshot=capture(subject,records,errors)
    # An incomplete recheck must not grant permission to render.
    if errors or len(records)!=len(original.get("sources",[])):
        snapshot["recovery_incomplete"]=True
    path=Path(work)/"fresh_source_snapshot.json"
    write_new(path,snapshot)
    progress(f"Recovered {len(media)} hash-checked recordings and existing transcripts; refreshed {len(records)} source records, {len(errors)} unavailable.")
    return media,records,path
