"""Local read-only storage audit. No deletions, moves, cloud downloads or cache purges."""
from __future__ import annotations
import json, os, shutil, stat, subprocess
from datetime import datetime
from pathlib import Path
from uuid import uuid4

GB=1_000_000_000
REVIEW_FOLDERS={
    "opening_reviews":"opening_receipt.json",
    "opening_seam_reviews":"seam_receipt.json",
    "opening_music_reviews":"music_receipt.json",
    "opening_continuity_reviews":"continuity_receipt.json",
    "opening_clean_source_reviews":"clean_source_receipt.json",
    "opening_final_audio_reviews":"audio_finish_receipt.json",
    "opening_bridge_reviews":"bridge_receipt.json",
    "private_assemblies":"assembly_receipt.json",
}
SCRATCH_NAMES={"OPENING_REMIX.wav","OPENING_CONTINUITY_MIX.wav",
               "OPENING_DIRECT_SOURCE_AUDIO.wav","TITLE_MUSIC_CONTINUITY.wav",
               "MUSIC_BRIDGE.wav"}
def local_file(p):
    try:
        s=p.lstat()
        return stat.S_ISREG(s.st_mode) and not getattr(s,"st_flags",0)&0x40000000 and (not s.st_size or getattr(s,"st_blocks",1))
    except OSError:return False
def allocated(p):
    return p.lstat().st_blocks*512
def gb(n):return round(n/GB,3)
def du(p):
    if not p.exists() or p.is_symlink():return None
    try:
        result=subprocess.run(["du","-skx",str(p)],capture_output=True,text=True,timeout=18)
        if not result.stdout.strip():return None
        return {"allocated_gb_estimate":round(int(result.stdout.splitlines()[-1].split()[0])*1024/GB,3),
                "partial":result.returncode!=0}
    except (OSError,ValueError,subprocess.SubprocessError):return None
def main():
    home=Path.home()
    root=(home/"Desktop"/"JiN-Xd_Production_Library").resolve(strict=True)
    studio=root/"08_Diamond_Studio"
    if not studio.is_dir():raise ValueError("Expected production studio directory.")
    free=shutil.disk_usage(studio)
    print(f"FREE SPACE: {gb(free.free)} GB / {gb(free.total)} GB",flush=True)
    report={"free_disk_gb":gb(free.free),"total_disk_gb":gb(free.total),"target_free_gb":40,
            "read_only":True,"cloud_files_hydrated":False,"deletions":0,"folder_estimates":[],
            "generated_previews":[], "generated_scratch_audio":[], "large_downloads_review_only":[]}
    # Size reporting only. Never traverse Google Drive/iCloud/OneDrive roots,
    # Photos libraries, credential folders, or AI model caches for cleanup.
    candidates=[root,studio,home/"youtube-production-studio",
                home/"JiNXd_Diamond_Diagnostics",home/"Downloads",
                home/"Library"/"Caches",home/"Library"/"Application Support"/"CapCut",
                home/"Library"/"Application Support"/"JiN-Xd Studio",
                home/".ollama"/"models",home/".cache"/"huggingface",home/".cache"/"torch"]
    candidates += [root/name for name in (
        "01_Master_Episodes_EP01-EP100","03_Host_Media_Intros_Outros_And_BRoll",
        "04_Scripts_Assemblers_And_Workflows","05_Render_Outputs","99_Archive")]
    for p in candidates:
        if not p.exists() or p.is_symlink():continue
        # Do not follow redirected folders into a cloud mount.
        resolved=p.resolve()
        if any(x in str(resolved) for x in ("CloudStorage","Mobile Documents","GoogleDrive","Google Drive","OneDrive","Dropbox")):continue
        print("Measuring:",str(p.relative_to(home)) if p.is_relative_to(home) else p.name,flush=True)
        size=du(p)
        if size:report["folder_estimates"].append({"path":str(p),**size})
    # Identify completed generated files, never classify source recordings or
    # original uploads as disposable based on filename or age.
    for folder,receipt_name in REVIEW_FOLDERS.items():
        parent=studio/folder
        if not parent.is_dir() or parent.is_symlink():continue
        receipts=sorted(parent.glob("*/"+receipt_name))
        for rp in receipts:
            try:
                if rp.is_symlink() or rp.parent.is_symlink():continue
                r=json.loads(rp.read_text(encoding="utf-8"))
                if r.get("publication_approved") is not False:continue
                if not r.get("output"):continue
                p=Path(r["output"])
                if p.parent.resolve()!=rp.parent.resolve() or not local_file(p):continue
                status="keep_latest_preview" if rp==receipts[-1] else "older_generated_preview_review_only"
                if folder in {"opening_bridge_reviews","opening_clean_source_reviews","private_assemblies"}:
                    status="protected_master_or_episode_review"
                report["generated_previews"].append({"path":str(p),"allocated_gb":gb(allocated(p)),"bytes":p.stat().st_size,"status":status})
                # These are known generated mix intermediates. Keep all until
                # the approved master is registered and producer reviews list.
                for f in rp.parent.iterdir():
                    if f.name in SCRATCH_NAMES and local_file(f):
                        report["generated_scratch_audio"].append({"path":str(f),"allocated_gb":gb(allocated(f)),"bytes":f.stat().st_size,"status":"review_for_cleanup_after_master_lock"})
            except (OSError,ValueError,TypeError,KeyError):continue
    dl=home/"Downloads"
    if dl.is_dir() and not dl.is_symlink():
        for p in dl.iterdir():
            try:
                if not local_file(p) or allocated(p)<100_000_000:continue
                if p.suffix.lower() not in {".mp4",".mov",".m4v",".zip",".dmg",".pkg",".wav",".iso",".tar",".gz"}:continue
                report["large_downloads_review_only"].append({"name":p.name,"allocated_gb":gb(allocated(p))})
            except OSError:continue
    report["large_downloads_review_only"].sort(key=lambda r:r["allocated_gb"],reverse=True)
    report["large_downloads_review_only"]=report["large_downloads_review_only"][:25]
    report["folder_estimates"].sort(key=lambda r:r["allocated_gb_estimate"],reverse=True)
    report["generated_previews"].sort(key=lambda r:r["allocated_gb"],reverse=True)
    report["note"]="Folder totals overlap; do not add them. APFS clones, hardlinks, snapshots and purgeable storage can change actual recovered bytes. All candidates need verification before deletion. The latest bridge preview and original media are protected. No files have been removed."
    out=studio/"storage_audits"
    out.mkdir(exist_ok=True)
    path=out/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6]+".json")
    with path.open("x",encoding="utf-8") as f:json.dump(report,f,indent=2)
    print("\nLARGEST FOLDERS (overlapping totals, not additive):",flush=True)
    for r in report["folder_estimates"]:print(f'{r["allocated_gb_estimate"]:9.3f} GB  {r["path"]}'+(" [partial]" if r["partial"] else ""))
    older=[r for r in report["generated_previews"] if r["status"]=="older_generated_preview_review_only"]
    print(f"\nOlder generated preview candidates: {len(older)}; estimated {sum(r['allocated_gb'] for r in older):.3f} GB")
    print("Generated scratch audio candidates:",len(report["generated_scratch_audio"]),
          f"({sum(r['allocated_gb'] for r in report['generated_scratch_audio']):.3f} GB estimated)")
    for r in older[:15]:print(f'{r["allocated_gb"]:.3f} GB  {r["path"]}')
    print("\nLARGE DOWNLOADS (review only):")
    for r in report["large_downloads_review_only"]:print(f'{r["allocated_gb"]:.3f} GB  {r["name"]}')
    print("\nNo deletions or cache purges performed. STORAGE AUDIT:",path,flush=True)
if __name__=="__main__":main()
