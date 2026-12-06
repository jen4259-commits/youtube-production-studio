"""Preserve unique local production assets in a private, non-active recovery inbox.

No source deletion, overwrite, cloud hydration, network calls or publication.
Case labels are inventory hints, not verified evidence attribution.
"""
from __future__ import annotations
import argparse
import collections
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
from datetime import datetime
from uuid import uuid4

MEDIA=set(".mp4 .mov .mkv .webm .m4v .avi .wav .mp3 .m4a .aac .flac .aiff .png .jpg .jpeg .webp .heic .srt .vtt .ass .fcpxml .edl .otio .prproj .drp".split())
PLANS=set(".md .txt .csv .pdf .docx".split())
SECRET=re.compile(r"credential|client.?secret|password|token|api.?key|oauth|keychain|private.?key",re.I)
PROJECT=re.compile(r"^jin[\s_-]*xd(?:[_ -]|$)|^youtube-production-studio$",re.I)
EP=re.compile(r"^EP-\d{2,3}$")
RESERVE=15_000_000_000

def yes(v):return str(v).casefold()=="true"

def local_file(row):
    if yes(row["cloud_mount"]) or yes(row["placeholder"]):raise ValueError("cloud_or_placeholder")
    p=Path(row["path"])
    if not p.is_absolute() or p.resolve()!=p or p.is_symlink():raise ValueError("path_changed")
    if any(SECRET.search(x) for x in p.parts):raise ValueError("sensitive_name")
    s=p.stat()
    if not stat.S_ISREG(s.st_mode) or s.st_size!=int(row["bytes"]) or s.st_mtime_ns!=int(row["modified_ns"]):raise ValueError("snapshot_changed")
    if getattr(s,"st_flags",0)&0x40000000 or (s.st_size and not getattr(s,"st_blocks",1)):raise ValueError("placeholder")
    return p,s

def digest(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):h.update(block)
    return h.hexdigest()

def approved_source(p,home):
    # Only named JiN-Xd project roots and explicitly named downloads.
    # Never assume generic EP-numbered folders elsewhere are production assets.
    try:parts=p.relative_to(home).parts
    except ValueError:return False
    if not parts:return False
    if PROJECT.match(parts[0]):return True
    if parts[0] in {"Desktop","Documents","Downloads","Movies","Pictures","Music"}:
        return len(parts)>1 and bool(PROJECT.match(parts[1]))
    return False

def eligible(row,p):
    if p.suffix.casefold() in MEDIA:return True
    return row["kind"]=="planning" and p.suffix.casefold() in PLANS

def verify(row,cache):
    p,s=local_file(row)
    key=(str(p),s.st_size,s.st_mtime_ns)
    if key not in cache:cache[key]=digest(p)
    h=cache[key]
    local_file(row)
    if row["sha256"] and row["sha256"]!=h:raise ValueError("digest_changed")
    return h

def recover(root,registry,home,apply=False):
    root=root.resolve(strict=True)
    home=home.resolve(strict=True)
    registry=registry.resolve(strict=True)
    studio=root/"08_Diamond_Studio"
    if not registry.is_relative_to(studio/"asset_registry"):raise ValueError("Select the existing canonical asset registry.")
    with (registry/"master_asset_index.csv").open(encoding="utf-8",newline="") as f:rows=list(csv.DictReader(f))
    canonical=collections.defaultdict(list)
    for r in rows:
        if yes(r["canonical"]) and not yes(r["cloud_mount"]) and not yes(r["placeholder"]):
            canonical[r["bytes"]].append(r)
    inbox=studio/"Recovery_Inbox"
    if inbox.exists() and (inbox.is_symlink() or inbox.resolve()!=inbox):raise ValueError("Unsafe inbox path")
    cache={};stored={};actions=[];counts=collections.Counter();copied_bytes=0
    def record(r,status,target="",sha=""):
        counts[status]+=1
        actions.append({"source":r["path"],"episode_hint":r["episode"],"kind":r["kind"],"bytes":r["bytes"],"status":status,"canonical_location":str(target),"sha256":sha})
    for r in rows:
        if yes(r["canonical"]):continue
        if yes(r["cloud_mount"]) or yes(r["placeholder"]):
            record(r,"cloud_review_required");continue
        p=Path(r["path"])
        if not approved_source(p,home) or not eligible(r,p):
            record(r,"manual_classification_required");continue
        try:
            h=verify(r,cache)
            matched=None
            for candidate in canonical[r["bytes"]]:
                # If the original scan measured a different digest, no need to reopen it.
                if candidate["sha256"] and candidate["sha256"]!=h:continue
                try:
                    if verify(candidate,cache)==h:
                        matched=candidate["path"];break
                except (OSError,ValueError):continue
            if matched:
                record(r,"exact_bytes_already_in_library",matched,h);continue
            if h in stored:
                record(r,"same_bytes_as_recovery_candidate",stored[h],h);continue
            ep=r["episode"] if EP.fullmatch(r["episode"]) else "UNASSIGNED"
            kind=re.sub(r"[^a-z0-9_]+","_",r["kind"].casefold())[:40] or "other"
            name=re.sub(r"[^a-zA-Z0-9._ -]","_",p.name)[:150]
            target=inbox/ep/kind/(h+"__"+name)
            if target.resolve()!=target or not target.is_relative_to(inbox):raise ValueError("unsafe_target")
            if target.exists():
                if not target.is_file() or target.is_symlink() or digest(target)!=h:raise ValueError("existing_inbox_conflict")
                stored[h]=str(target);record(r,"already_recovered",target,h);continue
            if not apply:
                stored[h]=str(target);record(r,"planned_private_recovery",target,h);continue
            if shutil.disk_usage(studio).free-int(r["bytes"])<RESERVE:
                record(r,"deferred_disk_reserve","",h);continue
            target.parent.mkdir(parents=True,exist_ok=True)
            tmp=target.parent/(".recovery_"+uuid4().hex+".part")
            try:
                local_file(r)
                with p.open("rb") as src,tmp.open("xb") as dst:
                    shutil.copyfileobj(src,dst,1024*1024)
                local_file(r)
                if digest(tmp)!=h:raise ValueError("copied_digest_mismatch")
                # Publish only into private inbox; atomic no-overwrite placement.
                os.link(tmp,target)
                copied_bytes+=int(r["bytes"])
            finally:
                if tmp.exists():tmp.unlink()
            stored[h]=str(target);record(r,"recovered_private_copy",target,h)
        except (OSError,ValueError) as exc:
            record(r,"blocked_"+type(exc).__name__)
    out=registry/("local_recovery_"+datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6]+".csv")
    with out.open("x",encoding="utf-8",newline="") as f:
        fields=("source","episode_hint","kind","bytes","status","canonical_location","sha256")
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(actions)
    summary={"status":"private_inbox_recovery" if apply else "recovery_preview","counts":dict(counts),
             "copied_bytes":copied_bytes,"free_disk_bytes":shutil.disk_usage(studio).free,
             "receipt":str(out),"inbox":str(inbox),"originals_moved":0,"originals_deleted":0,
             "production_enabled":False,"publication_approved":False,
             "limitations":"Only explicitly named local project sources and allowlisted media/plans. No cloud reads or unrelated media imports. Recovery copies are not active evidence; review case identity, rights, context and duplicates before production."}
    out.with_suffix(".json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    return summary

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("registry",type=Path)
    p.add_argument("--apply",action="store_true",help="Copy unique local project assets into the private recovery inbox, keeping all originals.")
    a=p.parse_args()
    home=Path.home()
    print(json.dumps(recover(home/"Desktop"/"JiN-Xd_Production_Library",a.registry,home,a.apply),indent=2))
if __name__=="__main__":main()
