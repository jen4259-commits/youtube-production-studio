"""Private inventory audit. Never declare source authenticity or delete media."""
from __future__ import annotations
import json
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from crushd_transcript_review import review_transcripts

YT_ID = re.compile(r"[A-Za-z0-9_-]{11}\Z")
def video_id(url):
    p=urlsplit(str(url or ""))
    if p.scheme not in {"http","https"}:return None
    if p.hostname in {"youtube.com","www.youtube.com","m.youtube.com"} and p.path=="/watch":
        values=parse_qs(p.query).get("v",[])
        value=values[0] if len(values)==1 else ""
    elif p.hostname=="youtu.be":
        value=p.path.strip("/")
    else:return None
    return value if YT_ID.fullmatch(value) else None

def filename_hint(path):
    name=Path(path).stem
    m=re.fullmatch(r"(?:.+_)?([A-Za-z0-9_-]{11})",name)
    return m[1] if m else None

def inventory(media):
    result=[]; groups={}; hashes={}
    transcript=review_transcripts(media)
    for i,row in enumerate(media,1):
        url=row.get("url") or ""
        vid=video_id(url)
        hint=filename_hint(row.get("path","")) if not url else None
        flags=transcript["sources"][i-1]["flags"]
        item={"id":i,"title":row.get("title",""),"path":row.get("path",""),
              "url":url,"sha256":row.get("sha256"),"duration":row.get("duration"),
              "youtube_id_from_url":vid,"youtube_id_filename_hint":hint,
              "provenance_status":"source_url_recorded_unverified" if url else "missing_source_url",
              "transcript_review_flag_count":len(flags),
              "source_type_review_required":True,"rights_review_required":True,
              "publication_approved":False}
        result.append(item)
        if vid or hint:groups.setdefault(vid or hint,[]).append(i)
        if row.get("sha256"):hashes.setdefault(row["sha256"],[]).append(i)
    return {"status":"private_inventory_review_required","publication_approved":False,
            "recording_count":len(result),"recordings":result,
            "possible_same_upload_groups":[{"youtube_id_hint":key,"recording_ids":ids}
                for key,ids in groups.items() if len(ids)>1],
            "exact_hash_groups":[{"sha256":key,"recording_ids":ids}
                for key,ids in hashes.items() if len(ids)>1],
            "transcript_review":transcript,
            "limits":["Filename hints are not verified provenance.",
                      "Matching video IDs suggest a shared upload, not identical edits or bytes.",
                      "Hash matches reflect recorded hashes; rehash files before any storage action.",
                      "No footage is authorized for publication by this inventory."]}

def from_report(path):
    data=json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
    result=inventory(data["media"])
    result["case"]=data.get("case")
    result["report"]=str(Path(path).expanduser().resolve())
    return result

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("report")
    a=p.parse_args()
    print(json.dumps(from_report(a.report),indent=2,ensure_ascii=False))
