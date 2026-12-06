"""Local inventory only. Never move, delete, upload, render or hydrate cloud files."""
import collections
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from datetime import datetime
from uuid import uuid4

MARK = re.compile(r"jin[\s_-]*xd|jinxed|youtube.production.studio|diamond[_ -](?:studio|launcher|autopilot|review|diagnostics)|(?:^|[^a-z0-9])ep[-_ ]?\d{1,3}(?!\d)|host_media|raw_clips|cut_list|construction_agent|studio_actions|(?:karma|anon|justice)[ _-](?:intro|outro|voice|sample|seated|standing)",re.I)
EP = re.compile(r"(?:^|[^a-z0-9])ep[-_ ]?0*(\d{1,3})(?!\d)",re.I)
MEDIA = set(".mp4 .mov .mkv .webm .m4v .avi .wav .mp3 .m4a .aac .flac .aiff .png .jpg .jpeg .webp .heic .srt .vtt .ass .fcpxml .xml .edl .otio .prproj .drp .procreate".split())
DOCS = set(".py .swift .command .sh .md .txt .csv .tsv .json .pdf .docx .xlsx .pptx .zip .tar .gz .plist .sqlite .sqlite3 .db .pbxproj".split())
SKIP = {"node_modules","__pycache__","venv","DerivedData","Caches","Cache","Code Cache","GPUCache","Logs","Keychains","Cookies","Mail","Messages","Safari","MobileSync","Trash","asset_inventory","site-packages","models","weights"}
SECRET = re.compile(r"(?:^|[_ .-])(?:credentials?|client[_-]?secret|passwords?|tokens?|api[_-]?keys?|oauth|keychain|private[_-]?key)(?:$|[_ .-])",re.I)
def excluded(p):
    return p.name.startswith(".") or p.name in SKIP or bool(SECRET.search(p.name)) or p.suffix.lower() in {".pem",".key",".p12",".pfx",".pyc"}
def kind(p):
    s=p.name.lower(); e=p.suffix.lower()
    if "blueprint" in s or "cut_list" in s or "teleprompter" in s:return "planning"
    if e in {".srt",".vtt",".ass"}:return "captions"
    if "voice" in s or "narrat" in s:return "voice"
    if e in {".py",".swift",".sh",".command",".pbxproj"}:return "code"
    if e in {".zip",".tar",".gz"}:return "archive"
    if any(x in s for x in ("master","final","render","review")) and e in MEDIA:return "possible_render"
    if e in {".mp4",".mov",".mkv",".webm",".m4v",".avi"}:return "video"
    if e in {".wav",".mp3",".m4a",".aac",".flac",".aiff"}:return "audio"
    return "other_asset"

def main():
    home=Path.home()
    canonical=(home/"Desktop"/"JiN-Xd_Production_Library").resolve(strict=True)
    out=canonical/"08_Diamond_Studio"/"asset_inventory"/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6])
    out.mkdir(parents=True)
    roots=[p for p in home.iterdir() if p.is_dir() and not p.is_symlink() and p.name not in {"Library","Applications","Public"} and not excluded(p)]
    roots += [home/"Library"/"Mobile Documents"/"com~apple~CloudDocs",home/"Library"/"CloudStorage",home/"Library"/"Application Support"/"JiN-Xd Studio",home/"Library"/"Application Support"/"CapCut",home/"Library"/"Application Support"/"com.lemon.lvoverseas"]
    volumes=Path("/Volumes")
    if volumes.is_dir():
        roots += [p for p in volumes.iterdir() if p.is_dir() and not p.is_symlink() and not excluded(p) and not os.path.samefile(p,"/") and not (p/"System"/"Library").is_dir() and not (p/"Users").is_dir()]
    rows=[]; seen=set(); errors=[]; scanned=[]
    def error(e):errors.append(str(e)[:500])
    for root in roots:
        if not root.is_dir():continue
        scanned.append(str(root))
        print("Scanning:",root.name,flush=True)
        for directory,dirs,files in os.walk(root,followlinks=False,onerror=error):
            folder=Path(directory)
            dirs[:]=[d for d in dirs if not excluded(folder/d) and not (folder/d).is_symlink() and not d.endswith((".app",".photoslibrary",".musiclibrary"))]
            for name in files:
                p=folder/name
                if excluded(p) or p.is_symlink() or p.suffix.lower() not in MEDIA|DOCS:continue
                try:
                    relative=str(p.relative_to(home)) if p.is_relative_to(home) else str(p)
                    matched=bool(MARK.search(relative))
                    # Broadly inventory media outside named projects as unassigned
                    # candidates; don't assume unrelated personal media belongs to JiN-Xd.
                    if not matched and p.suffix.lower() not in MEDIA:continue
                    s=p.stat()
                    if not stat.S_ISREG(s.st_mode):continue
                    path=str(p.resolve())
                    if path in seen:continue
                    seen.add(path)
                    cloud=any(x in path for x in ("Mobile Documents","CloudStorage","Google Drive","GoogleDrive","OneDrive","Dropbox"))
                    placeholder=bool(getattr(s,"st_flags",0)&0x40000000) or (s.st_size>0 and getattr(s,"st_blocks",1)==0) or p.suffix.lower()==".icloud"
                    ep=EP.search(relative) if matched else None
                    rows.append({"path":path,"name":name,"bytes":s.st_size,"modified_ns":s.st_mtime_ns,
                                 "episode":f"EP-{int(ep.group(1)):02d}" if ep else "",
                                 "kind":kind(p),"match":"project_candidate" if matched else "unassigned_media",
                                 "canonical":p.resolve().is_relative_to(canonical),"cloud_mount":cloud,
                                 "placeholder":placeholder,"sha256":"","status":"metadata_only"})
                except (OSError,ValueError) as e:error(e)
    # Hash only same-size project candidates on ordinary local storage. Do not
    # read cloud-managed files, even if they appear locally available.
    sizes=collections.Counter(r["bytes"] for r in rows if r["match"]=="project_candidate" and not r["cloud_mount"] and not r["placeholder"] and r["bytes"]>0)
    for r in rows:
        if r["match"]!="project_candidate" or r["cloud_mount"] or r["placeholder"] or sizes[r["bytes"]]<2:continue
        try:
            p=Path(r["path"]); before=p.stat()
            h=hashlib.sha256()
            with p.open("rb") as f:
                for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
            after=p.stat()
            if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError("File changed during hash")
            r["sha256"]=h.hexdigest();r["status"]="hashed"
        except (OSError,ValueError) as e:error(e)
    groups=collections.defaultdict(list)
    for r in rows:
        if r["sha256"]:groups[r["sha256"]].append(r)
    duplicates=[g for g in groups.values() if len(g)>1]
    fields=list(rows[0]) if rows else ["path"]
    with (out/"assets.csv").open("x",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    (out/"duplicate_candidates.json").write_text(json.dumps(duplicates,indent=2))
    (out/"scan_errors.json").write_text(json.dumps(errors,indent=2))
    summary={"project_candidates":sum(r["match"]=="project_candidate" for r in rows),
             "unassigned_media":sum(r["match"]=="unassigned_media" for r in rows),
             "outside_canonical":sum(r["match"]=="project_candidate" and not r["canonical"] for r in rows),
             "episode_ids":sorted({r["episode"] for r in rows if r["episode"]}),
             "by_kind":dict(collections.Counter(r["kind"] for r in rows if r["match"]=="project_candidate")),
             "exact_local_duplicate_groups":len(duplicates),"cloud_candidates":sum(r["cloud_mount"] and r["match"]=="project_candidate" for r in rows),
             "errors":len(errors),"roots_scanned":len(scanned),"asset_moves":0,
             "limitations":"Named project candidates are not verified case assets. Unassigned personal media remains separate. Protected and inaccessible locations, app bundles, cloud-only content and nonmounted drives are not fully inventoried."}
    (out/"summary.json").write_text(json.dumps(summary,indent=2))
    (out/"roots.json").write_text(json.dumps(scanned,indent=2))
    print(json.dumps(summary,indent=2))
    print("LOCAL INVENTORY:",out)
    print("No originals moved or removed. Review detailed private reports locally.")
if __name__=="__main__":main()
