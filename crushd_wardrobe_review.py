"""Private wardrobe contact sheets from existing host assets; no originals changed."""
from __future__ import annotations
import io
import json
import shutil
import subprocess
import textwrap
from pathlib import Path
from uuid import uuid4

CANDIDATES = (
    "03_trio_roundtable_pause.mp4", "breakin_trio_pause.mp4",
    "groupwelcome_back.mp4", "groupstay_tuned.mp4",
    "10_trio_warm_outro.mp4", "Hosts_introducing_production_studio_ab1209dc_1080p.mp4",
    "Karma_Studio_Frame.png", "00_karma_intro_2 sides.mp4",
    "breakin_karma_timeline.mp4", "breakin_karma_alt_blazer.mp4",
    "karma_lookC_watch_closely.mp4", "karma_briefing_terminal_tracker.mp4",
    "06_anon_to_justice.mp4", "breakin_anon_contradiction.mp4",
    "breakin_anon_alt_desk.mp4", "justice.png",
    "07_justice_legal_standard.mp4", "breakin_justice_standard.mp4",
    "breakin_justice_alt_blazer.mp4", "justice_briefing_legal_handoff.mp4",
    "justicehandoff.mp4",
)

def candidates(root):
    root=Path(root)
    paths=[root/name for name in CANDIDATES]
    paths.extend(sorted((root/"MediaHostsGOthrough").glob("*")))
    return [p for p in paths if p.is_file() and p.suffix.lower() in {".png",".jpg",".jpeg",".webp",".mp4",".mov"}]

def thumbnail(path, ffmpeg):
    from PIL import Image, ImageOps
    if path.suffix.lower() in {".mp4",".mov"}:
        for offset in ("1.0","0"):
            run=subprocess.run([ffmpeg,"-nostdin","-v","error","-ss",offset,"-i",str(path),
                                "-frames:v","1","-vf","scale=640:360:force_original_aspect_ratio=decrease",
                                "-f","image2pipe","-vcodec","png","pipe:1"],
                               capture_output=True,timeout=30)
            if run.returncode==0 and run.stdout:
                with Image.open(io.BytesIO(run.stdout)) as im:
                    return im.convert("RGB")
        raise ValueError("No readable frame")
    with Image.open(path) as im:
        result=ImageOps.exif_transpose(im).convert("RGB")
        result.thumbnail((640,360))
        return result

def main():
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    from legacy_production_bridge import preflight
    from jinxd_production import HOST_MEDIA_RELATIVE
    root=Path(preflight()["library"])/HOST_MEDIA_RELATIVE
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg:raise SystemExit("FFmpeg is required.")
    paths=candidates(root)
    if not paths:raise SystemExit("No candidate host assets found.")
    out=Path.home()/"Desktop"/("CrUsH-3d_Wardrobe_Review_"+uuid4().hex[:8])
    out.mkdir(exist_ok=False)
    font=ImageFont.load_default(size=15)
    header=ImageFont.load_default(size=23)
    rows=[]
    for offset in range(0,len(paths),12):
        group=paths[offset:offset+12]
        sheet=Image.new("RGB",(1280,104+((len(group)+2)//3)*264),"#15121c")
        draw=ImageDraw.Draw(sheet)
        draw.text((20,16),"CrUsH-3d | Wardrobe continuity review",font=header,fill="#eee7ff")
        draw.text((20,54),"Candidate frames only. Match faces, hair, outfits and studio across angles.",font=font,fill="#c9b5e8")
        for index,p in enumerate(group):
            n=offset+index+1
            x=18+(index%3)*420
            y=94+(index//3)*264
            row={"number":n,"path":str(p),"status":"unreviewed"}
            try:
                im=ImageOps.contain(thumbnail(p,ffmpeg),(400,205))
                sheet.paste(im,(x+(400-im.width)//2,y+(205-im.height)//2))
            except Exception as exc:
                row["status"]="frame_unavailable"
                row["error"]=str(exc)[:250]
                draw.text((x+8,y+70),"Frame unavailable",font=font,fill="#ffbaba")
            label=str(n).zfill(2)+"  "+str(p.relative_to(root))
            draw.multiline_text((x,y+210),"\n".join(textwrap.wrap(label,44)[:3]),font=font,fill="#f5efff",spacing=2)
            rows.append(row)
        sheet.save(out/("Wardrobe_%02d.jpg"%(offset//12+1)),quality=92)
    (out/"candidate_index.json").write_text(json.dumps({"approved":False,"candidates":rows},indent=2),encoding="utf-8")
    print(str(out),flush=True)
    subprocess.run(["open",str(out)],check=False)
if __name__=="__main__":main()
