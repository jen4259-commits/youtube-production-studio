"""Collect a private, local-only diagnostic bundle; never upload or run legacy code."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from datetime import datetime
from uuid import uuid4
import zipfile

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def swift_inventory(roots):
    seen=set()
    for root in roots:
        if not root.is_dir():continue
        for current,dirs,files in os.walk(root,followlinks=False):
            dirs[:]=[d for d in dirs if not d.startswith((".", "build-", "case_")) and d not in {"reports","node_modules","DerivedData","Checkouts","Vendor","Pods","Frameworks","Resources","auto_builds"} and not d.endswith(".app")]
            for name in files:
                if not name.endswith(".swift"):continue
                p=Path(current)/name
                if p.is_symlink() or p.stat().st_size>1_000_000 or p.resolve() in seen:continue
                seen.add(p.resolve())
                yield root,p
                if len(seen)>=120:return

def contact_sheet(ffmpeg,clip,output):
    # Sparse samples of the historically chosen ranges, not a substitute for
    # watching the complete footage. No face identification or semantic labels.
    duration=clip["duration"]
    count=min(12,max(3,int(duration/12)+1))
    offsets=[clip["source_start"]+duration*(i+.5)/count for i in range(count)]
    from PIL import Image,ImageDraw
    from io import BytesIO
    w,h=320,200
    sheet=Image.new("RGB",(w*3,h*((count+2)//3)),(15,15,15))
    draw=ImageDraw.Draw(sheet)
    for i,t in enumerate(offsets):
        run=subprocess.run([ffmpeg,"-v","error","-nostdin","-ss",f"{t:.3f}","-i",clip["path"],
                            "-frames:v","1","-vf","scale=320:180:force_original_aspect_ratio=decrease",
                            "-f","image2pipe","-vcodec","mjpeg","-"],capture_output=True,timeout=30)
        if run.returncode or not run.stdout:continue
        with Image.open(BytesIO(run.stdout)) as frame:
            frame=frame.convert("RGB")
            x=(i%3)*w;y=(i//3)*h
            sheet.paste(frame,(x+(w-frame.width)//2,y))
            draw.text((x+8,y+182),f"Source {int(t//60):02d}:{t%60:06.3f}",fill=(255,255,255))
    sheet.save(output,quality=82)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("workspace",type=Path)
    a=p.parse_args();root=a.workspace.resolve()
    plans=sorted((root/"auto_builds").glob("*/source_first_timeline.json"),key=lambda x:x.stat().st_mtime,reverse=True)
    if not plans:raise SystemExit("No recovered source plan found. Run --plan-only first.")
    plan_path=plans[0];plan=json.loads(plan_path.read_text())
    out=root/"recovery_bundles"/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6]);out.mkdir(parents=True)
    home=Path.home()
    launcher=home/"JiNXd_Diamond_Diagnostics"/"Launcher"
    roots=[launcher,home/"Desktop"/"JiNXdV13Studio",home/"Documents"/"JiNXdV13Studio",Path(__file__).resolve().parent]
    swift=[];skipped=[]
    ffmpeg=shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    destination=out/"DIAMOND_RECOVERY_REVIEW.zip"
    with zipfile.ZipFile(destination,"x",compression=zipfile.ZIP_DEFLATED) as z:
        z.write(plan_path,"source_first_timeline.json")
        for base,path in swift_inventory(roots):
            source=path.read_text(encoding="utf-8",errors="replace")
            # Avoid bundling obvious hardcoded secrets; inventory remains local.
            if re.search(r'(?im)(api[_-]?key|password|secret|access[_-]?token)\s*[:=]\s*["\'][^"\'\n]{8,}["\']',source):
                skipped.append(str(path));continue
            target=f"swift/{roots.index(base)}/{path.relative_to(base)}"
            z.write(path,target)
            swift.append({"path":str(path),"archive_path":target,"sha256":digest(path)})
        visual=[]
        for i,clip in enumerate(plan.get("selected_cuts",[]),1):
            if clip.get("transcript_cues"):continue
            if not Path(clip["path"]).is_file():continue
            pic=out/f"source_candidate_{i:02d}.jpg"
            try:
                contact_sheet(ffmpeg,clip,pic)
                z.write(pic,"visual_candidates/"+pic.name)
                visual.append({"cut":i,"filename":clip["filename"],"start":clip["source_start"],"duration":clip["duration"],"image":pic.name})
            except Exception as exc:
                visual.append({"cut":i,"error":str(exc)[:150]})
        receipt={"source_plan":str(plan_path),"source_seconds":plan["planned_source_seconds"],
                 "audio_stream_source_seconds":plan["known_audio_source_seconds"],"swift_files":swift,"skipped_suspected_secret":skipped,
                 "visual_samples":visual,"limitations":"Private source code and sampled evidence frames; inspect archive before sharing. No semantic verification or media clearance."}
        z.writestr("review_receipt.json",json.dumps(receipt,indent=2))
    print(f"Historical evidence candidates: {plan['planned_source_seconds']/60:.2f} minutes")
    print(f"Swift files collected: {len(swift)}; suspected secret-bearing files excluded: {len(skipped)}")
    print("Private review bundle: "+str(destination))
    print("No upload, source modification, voice generation or episode rendering.")
if __name__=="__main__":main()
