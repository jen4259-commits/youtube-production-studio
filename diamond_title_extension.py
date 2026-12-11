"""Join the local Flow extension to the exact previous signature opening."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
from datetime import datetime
from uuid import uuid4

def digest(p):
    s=p.stat()
    if not p.is_file() or getattr(s,"st_flags",0)&0x40000000 or (s.st_size and not getattr(s,"st_blocks",1)):
        raise ValueError("Local media unavailable: "+str(p))
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()

def probe(p,ffprobe):
    data=json.loads(subprocess.check_output([ffprobe,"-v","error","-show_entries","format=duration:stream=codec_type","-of","json",str(p)],text=True))
    if not {"audio","video"}<={s["codec_type"] for s in data["streams"]}:raise ValueError("Expected synced audio and video: "+p.name)
    d=float(data["format"]["duration"])
    if not math.isfinite(d) or d<=0:raise ValueError("Invalid duration")
    return d


def music_candidates(studio):
    import csv
    include=re.compile(r"music|instrumental|soundtrack|underscore|theme|score|bgm|music.bed",re.I)
    exclude=re.compile(r"voice|dialogue|speech|narrat|voiceover|caption",re.I)
    extensions={".wav",".mp3",".m4a",".aac",".flac",".aiff"}
    seen=set()
    catalogs=sorted((studio/"consolidation_batches").glob("*/asset_catalog.csv"))
    if catalogs:
        with catalogs[-1].open(encoding="utf-8",newline="") as f:
            for row in csv.DictReader(f):
                for value in (row.get("preferred_path"),row.get("original_path")):
                    if not value:continue
                    p=Path(value)
                    if p.suffix.lower() not in extensions or not include.search(p.stem) or exclude.search(p.stem):continue
                    if any(x in str(p) for x in ("CloudStorage","Mobile Documents","GoogleDrive","Google Drive","OneDrive","Dropbox")):continue
                    if p in seen:continue
                    seen.add(p)
                    try:
                        s=p.stat()
                        if p.is_file() and not p.is_symlink() and not getattr(s,"st_flags",0)&0x40000000 and (not s.st_size or getattr(s,"st_blocks",1)):yield p
                    except OSError:continue

def pcm(p,ffmpeg,rate=8000,channels=1,start=0,duration=180):
    import numpy as np
    command=[ffmpeg,"-nostdin","-v","error","-ss",str(start),"-i",str(p),"-t",str(duration),"-vn","-ar",str(rate),"-ac",str(channels),"-f","f32le","-"]
    data=subprocess.check_output(command,timeout=60)
    return np.frombuffer(data,dtype="<f4").reshape(-1,channels).copy()

def find_music(studio,source,ffmpeg,explicit=None):
    """Audio correlation to locate the original cue, not just a similar filename."""
    import numpy as np
    reference=pcm(source,ffmpeg,duration=1.75)[:,0]
    reference=reference-reference.mean()
    n=len(reference)
    ref_power=float(np.dot(reference,reference))
    if n<8000 or ref_power/n<1e-6:return None,[]
    matches=[]
    for p in ([explicit] if explicit else list(music_candidates(studio))[:40]):
        try:
            x=pcm(p,ffmpeg)[:,0].astype(np.float64)
            if len(x)<n:continue
            size=1<<(len(x)+n-1).bit_length()
            conv=np.fft.irfft(np.fft.rfft(x,size)*np.fft.rfft(reference[::-1],size),size)[n-1:len(x)]
            squares=np.r_[0.,np.cumsum(x*x)]
            sums=np.r_[0.,np.cumsum(x)]
            power=np.maximum(squares[n:]-squares[:-n]-(sums[n:]-sums[:-n])**2/n,1e-12)
            corr=conv/np.sqrt(power*ref_power)
            index=int(np.argmax(corr));score=float(corr[index])
            matches.append({"path":str(p),"correlation":round(score,4),"offset_seconds":index/8000})
        except (OSError,ValueError,subprocess.SubprocessError):continue
    matches.sort(key=lambda m:m["correlation"],reverse=True)
    if matches and matches[0]["correlation"]>=.80:return matches[0],matches[:10]
    return None,matches[:10]

def make_bed(studio,source,ffmpeg,out,duration,explicit=None):
    """A matched music candidate is preferred; a short original lead-in is an
    audition-only fallback, not a verified clean stem."""
    import numpy as np
    import wave
    match,matches=find_music(studio,source,ffmpeg,explicit)
    if match:
        audio=pcm(Path(match["path"]),ffmpeg,48000,2,match["offset_seconds"],duration+.2)
        status="matched_music_candidate"
        origin=match["path"]
    else:
        # Transcript inspection put the first spoken line at 2.22s. Do not use
        # the spoken sections to construct the bed. Lead-in still needs listening.
        audio=pcm(source,ffmpeg,48000,2,.10,1.85)
        status="temporary_original_lead_in_loop_review_required"
        origin=str(source)
    if len(audio)<24000 or float(np.sqrt(np.mean(audio**2)))<.002:
        return None,{"status":"no_usable_music_bed","matches":matches}
    samples=int(math.ceil(duration*48000))
    if len(audio)<samples:
        # Equal-power is not used here: correlated music can peak at overlaps.
        # Linear crossfade retains a continuous, conservative level.
        overlap=min(12000,len(audio)//4)
        result=audio.copy()
        ramp=np.linspace(0,1,overlap,dtype=np.float32)[:,None]
        while len(result)<samples:
            result=np.concatenate([result[:-overlap],result[-overlap:]*(1-ramp)+audio[:overlap]*ramp,audio[overlap:]])
        audio=result
        if match:status="matched_music_candidate_looped_review_required"
    audio=audio[:samples]
    rms=float(np.sqrt(np.mean(audio**2)))
    audio=audio*min(2.,.14/max(rms,.001))
    bed=out/"CONTINUITY_BED_PREVIEW.wav"
    with wave.open(str(bed),"wb") as f:
        f.setnchannels(2);f.setsampwidth(2);f.setframerate(48000)
        f.writeframes((np.clip(audio,-.98,.98)*32767).astype("<i2").tobytes())
    return bed,{"status":status,"source":origin,"match":match,"matches":matches,
                "note":"Matched audio is not proof of an isolated music stem. Listen for voice leakage, repetition or overlapping scores before locking."}

def inspect_join(circle,extension,cut,ffmpeg):
    import numpy as np
    def frame(p,t):
        result=subprocess.check_output([ffmpeg,"-nostdin","-v","error","-ss",str(max(0,t)),"-i",str(p),"-frames:v","1","-vf","scale=160:90,format=rgb24","-f","rawvideo","-"],timeout=15)
        return np.frombuffer(result,dtype=np.uint8).astype(np.float32)
    try:
        last=frame(circle,cut-.045);first=frame(extension,0.)
        if len(last)!=len(first) or not len(last):return {"status":"unavailable"}
        delta=float(np.mean(np.abs(last-first)))
        return {"mean_absolute_rgb_difference":round(delta,2),"status":"visual_review_required","note":"Frame difference measures discontinuity, not whether camera movement is natural. No speech or video automatically trimmed."}
    except (OSError,ValueError,subprocess.SubprocessError):return {"status":"unavailable"}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extension",type=Path)
    parser.add_argument("--music",type=Path,help="Optional known local clean original music stem")
    a=parser.parse_args()
    home=Path.home()
    studio=home/"Desktop"/"JiN-Xd_Production_Library"/"08_Diamond_Studio"
    base=studio/"private_assemblies"/"20261206_144228_38c59c"
    data=json.loads((base/"project.json").read_text())
    if data["case_info"].get("publication_hold") is not True:raise ValueError("Expected private project")
    rows=sorted(data["timeline"],key=lambda r:r["start"])
    assets={r["id"]:r for r in data["assets"]}
    opening=rows[:3]
    if len(opening)!=3 or not opening[2].get("embedded_opening_notice") or any(r["role"]!="production_interstitial" for r in opening):raise ValueError("Unexpected approved opening sequence")
    clips=[]
    for r in opening:
        asset=assets[r["asset_id"]]
        p=Path(asset["path"])
        h=digest(p)
        if h!=asset.get("sha256"):raise ValueError("Original opening source changed")
        clips.append((p,float(r["source_start"]),float(r["duration"]),h))
    if clips[0][0]!=clips[2][0] or clips[0][3]!="ff99b29d6b7600bd4e8953f46866a5fe3f9d628dfcf87f756f8f6e9cbd7a5ed2":raise ValueError("Original V5 opening mismatch")
    if a.extension:
        extension=a.extension.expanduser().resolve(strict=True)
    else:
        matches=[p for p in (home/"Downloads").iterdir() if p.is_file() and p.suffix.casefold() in {".mp4",".mov",".m4v",".webm"} and re.fullmatch(r"2ndhalf(?:\d+)?",re.sub(r"[^a-z0-9]","",p.stem.casefold()))]
        if len(matches)!=1:raise ValueError("Expected exactly one Downloads clip named 2ndhalf. Matches: "+", ".join(p.name for p in matches))
        extension=matches[0].resolve()
    ffmpeg=shutil.which("ffmpeg");ffprobe=shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:raise ValueError("FFmpeg and ffprobe required")
    h=digest(extension);duration=probe(extension,ffprobe)
    if not 1<=duration<=45:raise ValueError("Unexpected extension duration; inspect the clip.")
    out=studio/"opening_reviews"/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6])
    if shutil.disk_usage(studio).free<16_000_000_000:raise ValueError("Insufficient disk reserve")
    out.mkdir(parents=True)
    saved=out/("2ndhalf_original"+extension.suffix.lower())
    shutil.copy2(extension,saved)
    if digest(saved)!=h:raise ValueError("Extension copy verification failed")
    sequence=[clips[0],clips[1],(saved,0.,duration,h),clips[2]]
    command=[ffmpeg,"-nostdin","-v","error","-n"]
    title_end=sum(s[2] for s in sequence[:3])
    bed,bed_report=make_bed(studio,clips[0][0],ffmpeg,out,title_end,a.music)
    join_report=inspect_join(clips[1][0],saved,clips[1][1]+clips[1][2],ffmpeg)
    filters=[];labels=[]
    fade=min(.40,duration/4)
    for i,(p,start,length,sha) in enumerate(sequence):
        measured=probe(p,ffprobe)
        if start<0 or length<=0 or start+length>measured+.05:raise ValueError("Source window out of bounds")
        command += ["-ss",str(start),"-t",str(length),"-i",str(p)]
        vf="scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p,setpts=PTS-STARTPTS"
        if i==2:vf+=f",fade=t=out:st={length-fade:.6f}:d={fade:.6f}"
        filters.append(f"[{i}:v]{vf}[v{i}]")
        filters.append(f"[{i}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,apad,atrim=duration={length:.6f},asetpts=PTS-STARTPTS,afade=t=in:d=0.012,afade=t=out:st={max(0,length-.012):.6f}:d=0.012[a{i}]")
        labels.append(f"[v{i}][a{i}]")
    filters.append("".join(labels)+"concat=n=4:v=1:a=1[v][original]")
    if bed:
        command += ["-i",str(bed)]
        # Keep original opening music, then fade in the separate bed just before Justice.
        # Duck it under original speech and swell gently into the title, fading at warning.
        start=10.65
        rise=f"min(1,max(0,(t-{start})/0.9))"
        swell=f"(0.22+0.16*min(1,max(0,(t-{max(start,title_end-1.6):.6f})/0.8)))"
        filters += [f"[4:a]volume=\'{rise}*{swell}\':eval=frame,afade=t=out:st={title_end-fade:.6f}:d={fade:.6f}[bed]",
                    "[original]asplit=2[dialogue][key]",
                    "[bed][key]sidechaincompress=threshold=0.045:ratio=5:attack=15:release=220[ducked]",
                    "[dialogue][ducked]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95:level=0:latency=1[a]"]
    else:filters.append("[original]anull[a]")
    video=out/"THE_OTHER_SIDE_OPENING_REVIEW.mp4"
    command += ["-filter_complex",";".join(filters),"-map","[v]","-map","[a]","-c:v","libx264","-preset","fast","-crf","18","-c:a","aac","-b:a","192k","-movflags","+faststart",str(video)]
    print("Joining original host introductions, circle, Flow title, soft fade and original warning.",flush=True)
    subprocess.run(command,check=True)
    expected=sum(s[2] for s in sequence)
    actual=probe(video,ffprobe)
    if abs(expected-actual)>.3:raise ValueError("Opening duration mismatch")
    subprocess.run([ffmpeg,"-nostdin","-v","error","-xerror","-i",str(video),"-f","null","-"],check=True)
    receipt={"status":"private_opening_preview","output":str(video),"duration_seconds":actual,"sha256":digest(video),"title_extension":str(saved),"title_extension_sha256":h,"fade_seconds":fade,"segments":[{"path":str(p),"start":s,"duration":d,"sha256":h} for p,s,d,h in sequence],"publication_approved":False,"active_opening_changed":False,"music_continuity":bed_report,"circle_join":join_report,"audio_seam_declick_seconds":0.012,"review_required":["visual continuity at circle join","natural title delivery","music continuity","title legibility","fade into original warning"]}
    (out/"opening_receipt.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
    print(json.dumps(receipt,indent=2),flush=True)
    subprocess.run(["open",str(video)],check=True)
if __name__=="__main__":main()
