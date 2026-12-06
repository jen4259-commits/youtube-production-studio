"""Season-one production preflight. Local metadata and tool tests only.
No media deletion, upload, model download, paid operation or publication.
"""
from __future__ import annotations
import collections,csv,hashlib,json,os,re,shutil,stat,subprocess
from datetime import datetime
from pathlib import Path
from uuid import uuid4

VIDEO={".mp4",".mov",".mkv",".m4v",".webm",".avi"}
TOPICS={
"01_Police_Cruisers_And_Lights":"Generic law enforcement establishing shots",
"02_Courthouse_And_Legal_Records":"Generic legal setting and document illustrations",
"03_Crime_Scene_And_Evidence":"Generic investigative illustrations, not actual evidence",
"04_Dark_Atmosphere_And_Transitions":"Atmosphere and transitions",
"05_Traffic_Stops_And_Night_Roads":"Generic road and vehicle establishing shots",
"06_Case_Specific_Arson_Fire":"Illustrative fire scenes; confirm contextual suitability",
"07_Case_Specific_CCTV_And_Home":"Illustrative residential settings; never claim stock is actual CCTV",
"08_Rural_Forest_And_Water_Cases":"Generic outdoor locations",
}
def read(p):return json.loads(p.read_text(encoding="utf-8"))
def local(p):
    try:
        s=p.lstat()
        return stat.S_ISREG(s.st_mode) and not getattr(s,"st_flags",0)&0x40000000 and s.st_size>0 and s.st_blocks>0
    except OSError:return False
def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def inspect(p,ffprobe):
    data=json.loads(subprocess.check_output([ffprobe,"-v","error","-show_entries","format=duration:stream=codec_type,width,height,avg_frame_rate","-of","json",str(p)],text=True,stderr=subprocess.DEVNULL,timeout=12))
    v=next((s for s in data["streams"] if s.get("codec_type")=="video"),None)
    if not v:raise ValueError("No video stream")
    return {"duration_seconds":float(data["format"]["duration"]),"width":v.get("width"),"height":v.get("height"),"fps":v.get("avg_frame_rate"),"audio":any(s.get("codec_type")=="audio" for s in data["streams"])}
def walk(base):
    if not base.is_dir() or base.is_symlink():return
    for parent,dirs,files in os.walk(base,followlinks=False):
        dirs[:]=[d for d in dirs if not d.startswith(".") and not (Path(parent)/d).is_symlink()]
        for name in sorted(files):
            p=Path(parent)/name
            if p.suffix.lower() in VIDEO:yield p
def classify_host(p):
    name=p.stem.casefold()
    if "outro" in name or "closing" in name:return "outro_candidate"
    if "handoff" in name or "breakin" in name:return "handoff_candidate"
    if "roundtable" in name or "hosts_introduc" in name:return "roundtable_candidate"
    if "intro" in name or "opening" in name:return "intro_candidate"
    return "host_media_review"
def smoke(ffmpeg,encoder):
    try:
        r=subprocess.run([ffmpeg,"-nostdin","-hide_banner","-v","error","-f","lavfi","-i","color=c=black:s=1920x1080:r=30:d=0.3","-c:v",encoder,"-f","null","-"],capture_output=True,text=True,timeout=30)
        return {"passed":r.returncode==0,"error":r.stderr[-400:] if r.returncode else ""}
    except (OSError,subprocess.SubprocessError) as e:return {"passed":False,"error":str(e)[:300]}
def main():
    home=Path.home();root=(home/"Desktop"/"JiN-Xd_Production_Library").resolve(strict=True)
    studio=root/"08_Diamond_Studio"
    cfg=read(studio/"consolidation_pending.json")
    out=studio/"season_preflight"/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6]);out.mkdir(parents=True)
    ffmpeg=shutil.which("ffmpeg");ffprobe=shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:raise ValueError("FFmpeg and ffprobe required")
    report={"publication_approved":False,"production_enabled":False,"disk_free_gb":round(shutil.disk_usage(root).free/1e9,3),"target_free_gb":40,"blockers":[],"checks":{}}
    # Validate the master independently of the registered file's description.
    registry=studio/"approved_opening.json"
    if registry.is_file():
        r=read(registry);p=Path(r["path"]).resolve(strict=True)
        if p.is_relative_to(studio/"approved_openings") and local(p) and r.get("producer_approved") is True and r.get("approved_for_private_assembly") is True and r.get("publication_approved") is False and digest(p)==r["sha256"]:
            report["checks"]["approved_opening"]={"path":str(p),"sha256":r["sha256"],**inspect(p,ffprobe)}
        else:report["blockers"].append("Approved opening registry failed integrity check")
    else:report["blockers"].append("Approved opening not registered")
    print("Testing actual 1080p encoder availability (short synthetic test only).",flush=True)
    report["checks"]["encoders"]={e:smoke(ffmpeg,e) for e in ("libx264","h264_videotoolbox")}
    if not report["checks"]["encoders"]["libx264"]["passed"]:report["blockers"].append("Software H.264 encoder test failed")
    if report["disk_free_gb"]<18:report["blockers"].append("Below 18 GB rendering reserve")
    # Catalog actual current folders, no new copies. A metadata sidecar beside
    # a stock clip is explicitly separate from evidence provenance.
    broll=root/"03_Host_Media_Intros_Outros_And_BRoll"/"03_Raw_Clips_And_BRoll"/"b roll reusable"
    host=Path(cfg["host_media"])
    items=[];errors=[]
    print("Refreshing existing topic folders and host media.",flush=True)
    for base,kind in ((broll,"broll"),(host,"host")):
        for p in walk(base):
            if not local(p):continue
            try:
                rel=p.relative_to(base)
                topic=rel.parts[0] if len(rel.parts)>1 else ""
                role=TOPICS.get(topic,"unclassified_stock_review") if kind=="broll" else classify_host(p)
                sidecar=p.with_suffix(p.suffix+".json")
                data={}
                if local(sidecar) and sidecar.stat().st_size<128000:
                    try:data=read(sidecar)
                    except (ValueError,OSError):pass
                if not isinstance(data,dict):data={}
                source=str(data.get("source_url") or "")
                license_url=str(data.get("license_url") or "")
                creator=str(data.get("creator") or "")
                verified=bool(source and license_url and data.get("sha256") and data.get("sha256")==digest(p))
                m=inspect(p,ffprobe)
                items.append({"path":str(p),"category":kind,"topic":topic,"intended_use":role,
                    "source_url":source,"creator":creator,"license_url":license_url,
                    "provenance_status":"sidecar_hash_matched_review_required" if verified else "unconfirmed",
                    "visual_review_required":True,"automatic_use_approved":False,
                    "never_use_as_case_evidence":kind=="broll","bytes":p.stat().st_size,**m})
            except (OSError,ValueError,KeyError,subprocess.SubprocessError) as exc:
                errors.append({"path":str(p),"error":str(exc)[:160]})
    fields=("path","category","topic","intended_use","source_url","creator","license_url","provenance_status","visual_review_required","automatic_use_approved","never_use_as_case_evidence","bytes","duration_seconds","width","height","fps","audio")
    inventory=out/"media_inventory.csv"
    with inventory.open("x",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(items)
    report["media_inventory"]={"path":str(inventory),"counts":dict(collections.Counter(r["category"] for r in items)),"topic_counts":dict(collections.Counter(r["topic"] for r in items if r["category"]=="broll")),"unconfirmed_provenance":sum(r["category"]=="broll" and r["provenance_status"]=="unconfirmed" for r in items),"probe_errors":errors}
    report["missing_stock_topics"]=[k for k in TOPICS if not any(r["topic"]==k and r["category"]=="broll" for r in items)]
    # Inspect cache sizes only, no purge. Existing AI model and media directories
    # must not be treated as cache-cleaning candidates.
    caches=home/"Library"/"Caches";sizes=[]
    print("Measuring top-level application caches, without cleaning them.",flush=True)
    if caches.is_dir() and not caches.is_symlink():
        for p in sorted(caches.iterdir()):
            if p.is_symlink() or not p.is_dir():continue
            try:
                result=subprocess.run(["du","-skx",str(p)],capture_output=True,text=True,timeout=5)
                if result.stdout.strip():
                    size=int(result.stdout.splitlines()[-1].split()[0])*1024
                    if size>=100_000_000:sizes.append({"name":p.name,"allocated_gb":round(size/1e9,3),"partial":result.returncode!=0})
            except (OSError,ValueError,subprocess.SubprocessError):continue
    report["cache_review_candidates"]=sorted(sizes,key=lambda r:r["allocated_gb"],reverse=True)
    report["editorial_gates_pending"]=["Review source identity and original-versus-commentary footage","Check all case facts, legal authorities and competing perspectives","Confirm stock provenance, relevance and rights; no automatic clearance from filename","Connect media routing and optional stock search to scene planning","Validate host voice synthesis, handoffs, caption coverage and complete 30-minute edit","Native app integration and full-HD final master playback","Measure final program loudness/true peak, check black frames, silence and lip sync","Producer approves publication"]
    report["note"]="Preflight only. No final episode, source licenses or actual Netflix compliance are certified. No files moved, deleted, uploaded or downloaded."
    path=out/"season_readiness.json";path.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2),flush=True)
    print("SEASON PREFLIGHT:",path,flush=True)
if __name__=="__main__":main()
