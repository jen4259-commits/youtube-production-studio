"""Local creative tools; stock and evidence remain separate. No paid services."""
from __future__ import annotations
import argparse, csv, hashlib, json, math, os, re, shutil, stat, subprocess
from pathlib import Path
from datetime import datetime
from uuid import uuid4
from urllib.parse import urlsplit
from PIL import Image, ImageDraw, ImageFont, ImageFilter

TOPICS={
"01_Police_Cruisers_And_Lights":("police cruiser","patrol car","emergency lights"),
"02_Courthouse_And_Legal_Records":("courtroom","courthouse","legal document","court record"),
"03_Crime_Scene_And_Evidence":("investigation","forensics","evidence"),
"04_Dark_Atmosphere_And_Transitions":("corridor","hallway","transition"),
"05_Traffic_Stops_And_Night_Roads":("road","traffic","highway"),
"06_Case_Specific_Arson_Fire":("fire","arson","smoke"),
"07_Case_Specific_CCTV_And_Home":("residential","house","home"),
"08_Rural_Forest_And_Water_Cases":("forest","river","rural","lake"),
}
PRESETS=("courtroom","corridor","interview","records","street","silhouette")
VIDEO={".mp4",".mov",".mkv",".webm",".m4v"}
def read(p):return json.loads(Path(p).read_text(encoding="utf-8"))
def local(p):
    try:
        s=p.lstat()
        return stat.S_ISREG(s.st_mode) and not getattr(s,"st_flags",0)&0x40000000 and s.st_size>0 and s.st_blocks>0
    except OSError:return False
def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def public_url(s):
    u=urlsplit(str(s))
    return u.scheme in ("http","https") and bool(u.hostname) and not u.username and not u.password
def probe(p):
    d=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration:stream=codec_type,width,height","-of","json",str(p)],text=True,timeout=15))
    v=next(s for s in d["streams"] if s["codec_type"]=="video")
    return {"width":v["width"],"height":v["height"],"duration":float(d["format"]["duration"])}
def stock_catalog(root):
    base=root/"03_Host_Media_Intros_Outros_And_BRoll"/"03_Raw_Clips_And_BRoll"/"b roll reusable"
    rows=[]
    for topic,terms in TOPICS.items():
        folder=base/topic
        if not folder.is_dir() or folder.is_symlink():continue
        for p in sorted(folder.iterdir()):
            if p.suffix.lower() not in VIDEO or not local(p):continue
            try:
                meta=probe(p);h=digest(p)
                side=p.with_suffix(p.suffix+".json")
                data=read(side) if local(side) and side.stat().st_size<128000 else {}
                if not isinstance(data,dict):data={}
                approved=(data.get("approved_for_illustrative_use") is True and data.get("sha256")==h and public_url(data.get("source_url")) and public_url(data.get("license_url")) and bool(data.get("description")))
                rows.append({"path":str(p),"sha256":h,"topic":topic,"keywords":list(terms),
                "description":str(data.get("description","")),"source_url":str(data.get("source_url","")),
                "creator":str(data.get("creator","")),"license_url":str(data.get("license_url","")),
                "approved":bool(approved),"never_primary_evidence":True,**meta})
            except (OSError,ValueError,KeyError,StopIteration,subprocess.SubprocessError):continue
    return rows
def choose_stock(rows,description,used=()):
    """Only producer-reviewed illustrative clips, no generic random filler."""
    text=description.casefold()
    ranked=[]
    for r in rows:
        if not r["approved"] or r["sha256"] in used or abs(r["width"]/r["height"]-16/9)>.08:continue
        # Require matching producer description, not only the folder name.
        keys=[k for k in r["keywords"] if re.search(r"\b"+re.escape(k)+r"\b",text) and k in r["description"].casefold()]
        if keys:ranked.append((len(keys),r["sha256"],r))
    return max(ranked,key=lambda x:(x[0],x[1]))[2] if ranked else None
def font(n):
    for p in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf","/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if Path(p).is_file():return ImageFont.truetype(p,n)
    raise RuntimeError("No suitable local font for illustration label")
def make_image(preset):
    im=Image.new("RGB",(1920,1080),"#080a10")
    d=ImageDraw.Draw(im);d.ellipse((280,-450,1650,1030),fill="#293654")
    im=im.filter(ImageFilter.GaussianBlur(150));d=ImageDraw.Draw(im)
    def rect(b,fill="#10141e"):d.rectangle(b,fill=fill,outline="#404a60",width=3)
    if preset=="courtroom":
        for x in (300,610,920,1230,1540):rect((x,110,x+55,670))
        rect((580,420,1340,630));rect((510,605,1410,690))
        for y in (760,900):
            for x in (90,1090):rect((x,y,x+740,y+65))
    elif preset=="corridor":
        d.polygon([(0,0),(770,370),(770,710),(0,1080)],fill="#10141e")
        d.polygon([(1920,0),(1150,370),(1150,710),(1920,1080)],fill="#131925")
        rect((770,370,1150,710))
        for x,y in ((300,180),(1420,180),(570,290),(1240,290)):rect((x,y,x+130,840-y//3))
    elif preset=="interview":
        rect((540,140,1380,500),"#192233")
        for x in (640,1280):
            d.ellipse((x-65,360,x+65,490),fill="#080a10")
            d.rounded_rectangle((x-120,495,x+120,830),radius=65,fill="#080a10",outline="#30384c",width=4)
        rect((420,760,1500,850))
    elif preset=="silhouette":
        # Deliberately anonymous, neutral pose; no incident action or likeness.
        d.ellipse((865,285,1055,475),fill="#080a10",outline="#36445c",width=3)
        d.rounded_rectangle((765,490,1155,1040),radius=150,fill="#080a10",outline="#36445c",width=3)
    elif preset=="records":
        rect((180,240,1740,920),"#121621")
        for x,y in ((540,360),(990,430)):
            rect((x,y,x+390,y+420),"#778094")
            for dy in range(65,360,35):d.line((x+40,y+dy,x+330,y+dy),fill="#343d50",width=5)
    else:
        for x,w,h in ((0,340,440),(360,300,330),(1400,520,480)):rect((x,750-h,x+w,750))
        d.polygon([(0,1080),(760,690),(1160,690),(1920,1080)],fill="#111723")
    d.rounded_rectangle((100,100,880,175),radius=12,fill="#080a10",outline="#68768e",width=2)
    d.text((120,115),"ILLUSTRATION - NOT ACTUAL FOOTAGE",font=font(30),fill="#e8eaf0")
    return im
def illustration(studio,episode,preset,source_url,scene_note,duration=6):
    if preset not in PRESETS or not math.isfinite(duration) or not 3<=duration<=12:raise ValueError("Invalid preset/duration")
    if not public_url(source_url) or not episode.strip() or not scene_note.strip():raise ValueError("Case source and scene note required")
    if shutil.disk_usage(studio).free<18_000_000_000:raise ValueError("18 GB render reserve")
    out=studio/"illustration_candidates"/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6]);out.mkdir(parents=True)
    still=out/"illustration.png"
    renderer="ffmpeg_2d_illustration"
    blender=shutil.which("blender")
    if not blender and Path("/Applications/Blender.app/Contents/MacOS/Blender").is_file():
        blender="/Applications/Blender.app/Contents/MacOS/Blender"
    if blender:
        candidate=out/"blender_scene.png"
        try:
            with (out/"blender.log").open("wb") as log:
                subprocess.run([blender,"--background","--factory-startup","--python-exit-code","1","--python",
                                str(Path(__file__).with_name("crushd_blender_scene.py")),"--",preset,str(candidate)],
                               stdout=log,stderr=subprocess.STDOUT,check=True,timeout=180)
            with Image.open(candidate) as image:
                canvas=image.convert("RGB")
            if canvas.size!=(1920,1080):raise ValueError("Unexpected 3D resolution")
            d=ImageDraw.Draw(canvas)
            d.rounded_rectangle((100,100,880,175),radius=12,fill="#080a10",outline="#68768e",width=2)
            d.text((120,115),"ILLUSTRATION - NOT ACTUAL FOOTAGE",font=font(30),fill="#e8eaf0")
            canvas.save(still)
            renderer="blender_3d_still_ffmpeg_motion"
        except (OSError,ValueError,subprocess.SubprocessError) as exc:
            (out/"blender_fallback.txt").write_text(str(exc)[:500])
    if renderer=="ffmpeg_2d_illustration":make_image(preset).save(still)
    video=out/"illustration.mp4";frames=round(duration*30)
    subprocess.run(["ffmpeg","-nostdin","-v","error","-n","-i",str(still),"-vf",f"zoompan=z='1+0.00010*on':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={frames}:s=1920x1080:fps=30","-frames:v",str(frames),"-an","-c:v","libx264","-preset","fast","-crf","18","-pix_fmt","yuv420p",str(video)],check=True)
    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(video),"-f","null","-"],check=True)
    r={"episode":episode,"renderer":renderer,"preset":preset,"source_url":source_url,"scene_note":scene_note,"output":str(video),"sha256":digest(video),"duration":frames/30,"rights_status":"owned","visual_label":"ILLUSTRATION - NOT ACTUAL FOOTAGE","source_verified":False,"editorial_review_required":True,"never_primary_evidence":True,"publication_approved":False,"limits":"Generic illustration, not a literal recreation of the incident."}
    (out/"receipt.json").write_text(json.dumps(r,indent=2));return r
def audio_qc(p):
    """Measure rather than normalize evidence or the locked opening."""
    r=subprocess.run(["ffmpeg","-nostdin","-hide_banner","-nostats","-i",str(p),"-map","0:a:0","-af","loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json","-f","null","-"],capture_output=True,text=True,check=True,timeout=1800)
    matches=re.findall(r'\{\s*"input_i".*?\}',r.stderr,re.S)
    if not matches:raise ValueError("No loudness measurement")
    return {"path":str(p),"measurement":json.loads(matches[-1]),"note":"Measured only; target is a house online-video reference, not Netflix certification."}
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--qc",type=Path)
    ap.add_argument("--illustration",choices=PRESETS)
    ap.add_argument("--episode",default="EP-01")
    ap.add_argument("--source-url",default="")
    ap.add_argument("--scene-note",default="")
    a=ap.parse_args()
    root=(Path.home()/"Desktop"/"JiN-Xd_Production_Library").resolve(strict=True);studio=root/"08_Diamond_Studio"
    if a.qc:
        print(json.dumps(audio_qc(a.qc.resolve(strict=True)),indent=2));return
    if a.illustration:
        print(json.dumps(illustration(studio,a.episode,a.illustration,a.source_url,a.scene_note),indent=2));return
    rows=stock_catalog(root);out=studio/"creative_catalogs"/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6]);out.mkdir(parents=True)
    (out/"broll.json").write_text(json.dumps(rows,indent=2))
    print(json.dumps({"catalog":str(out/"broll.json"),"stock_candidates":len(rows),"reviewed_stock":sum(r["approved"] for r in rows),"needs_review":sum(not r["approved"] for r in rows),"illustration_presets":PRESETS,"notes":"Manual-only and vertical folders excluded. No new files downloaded; no source footage altered. Sidecar approval requires source, license, description and matching hash. Native app and timeline wiring still required."},indent=2))
if __name__=="__main__":main()
