"""Direct-source opening continuity audition. No prior stitched video is an edit source."""
from __future__ import annotations
import hashlib,json,math,os,shutil,subprocess,wave
from datetime import datetime
from pathlib import Path
from uuid import uuid4
import numpy as np

RATE=48000
FPS=30
def read(p):return json.loads(p.read_text(encoding="utf-8"))
def hash_file(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def checked(p,h):
    p=Path(p).resolve(strict=True)
    if hash_file(p)!=h:raise ValueError("Original changed: "+p.name)
    return p
def frames(t):return round(t*FPS)
def seconds(n):return n/FPS
def samples(t):return round(t*RATE)
def pcm(p,ffmpeg):
    return np.frombuffer(subprocess.check_output([ffmpeg,"-nostdin","-v","error","-i",str(p),"-vn","-ac","2","-ar",str(RATE),"-f","f32le","-"],timeout=90),dtype="<f4").reshape(-1,2).copy()
def fit(x,n):
    return np.pad(x[:n],((0,max(0,n-len(x))),(0,0)))
def window(x,start,duration):
    n=samples(duration);return fit(x[samples(start):samples(start)+n],n)
def probe(p,ffprobe):
    r=json.loads(subprocess.check_output([ffprobe,"-v","error","-show_entries","format=duration:stream=codec_type","-of","json",str(p)],text=True))
    if not {"audio","video"}<={s["codec_type"] for s in r["streams"]}:raise ValueError("Expected synced video: "+p.name)
    d=float(r["format"]["duration"])
    if not math.isfinite(d) or d<=0:raise ValueError("Invalid duration.")
    return d
def transcribe_local(cfg,paths,out):
    # Optional local-only word timing, using the already installed model.
    # Never download an alternate model or substitute generated speech.
    script="""import json,sys,os
from faster_whisper import WhisperModel
m=WhisperModel(os.environ.get('JINXD_WHISPER_MODEL','small'),device='cpu',compute_type='int8',local_files_only=True)
result={}
for p in sys.argv[1:]:
    segments,_=m.transcribe(p,word_timestamps=True,language='en',vad_filter=False)
    result[p]=[{'start':w.start,'end':w.end,'word':w.word} for s in segments for w in (s.words or [])]
print(json.dumps(result))
"""
    try:
        env={**os.environ,"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1"}
        r=subprocess.run([cfg["whisper_python"],"-c",script,*map(str,paths)],env=env,capture_output=True,text=True,timeout=300,check=True)
        data=json.loads(r.stdout.strip().splitlines()[-1])
        (out/"word_timings.json").write_text(json.dumps(data,indent=2))
        return data
    except (OSError,ValueError,subprocess.SubprocessError):
        return {}

def main():
    home=Path.home();studio=home/"Desktop"/"JiN-Xd_Production_Library"/"08_Diamond_Studio"
    cfg=read(studio/"consolidation_pending.json")
    openings=sorted((studio/"opening_reviews").glob("*/opening_receipt.json"))
    replacements=sorted((studio/"opening_continuity_reviews").glob("*/continuity_receipt.json"))
    if not openings or not replacements:raise ValueError("Previous source receipts required.")
    r=read(openings[-1]);a=read(replacements[-1])
    if r.get("publication_approved") is not False or a.get("publication_approved") is not False:raise ValueError("Expected private previews.")
    seg=r["segments"]
    if len(seg)!=4:raise ValueError("Unexpected opening sequence.")
    v5=checked(seg[0]["path"],seg[0]["sha256"])
    if seg[0]["sha256"]!="ff99b29d6b7600bd4e8953f46866a5fe3f9d628dfcf87f756f8f6e9cbd7a5ed2":raise ValueError("V5 identity mismatch.")
    circle=checked(seg[1]["path"],seg[1]["sha256"])
    title=checked(r["title_extension"],r["title_extension_sha256"])
    anon=checked(a["replacement_saved"],a["replacement_sha256"])
    ffmpeg=shutil.which("ffmpeg");ffprobe=shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:raise ValueError("FFmpeg required.")
    if shutil.disk_usage(studio).free<16_000_000_000:raise ValueError("Insufficient disk reserve.")
    out=studio/"opening_clean_source_reviews"/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6])
    out.mkdir(parents=True)
    print("Analyzing original speech boundaries locally.",flush=True)
    words=transcribe_local(cfg,[circle,title,anon],out)
    # These safe shot boundaries deliberately exclude the old Anonymous shot.
    # No frames from the old mixed preview enter the output.
    karma_end=seconds(frames(5.40))
    justice_start=seconds(math.ceil(11.60*FPS))
    justice_audio_start=10.67
    warning_start=float(seg[3]["start"])
    justice_frames=math.floor((warning_start-justice_start)*FPS)
    if justice_frames<=0:raise ValueError("Unexpected Justice source window.")
    anon_frames=math.floor(probe(anon,ffprobe)*FPS)
    circle_frames=math.floor(float(seg[1]["duration"])*FPS)
    circle_start=float(seg[1]["start"])
    circle_video_end=circle_start+seconds(circle_frames)
    # Use one uninterrupted slice of original audio; never append a second
    # separately decoded 'law' syllable. Retain a modest tail only when
    # the local word timestamps indicate that it is needed.
    law=[w for w in words.get(str(circle),[]) if w["word"].strip(" .,!?:;").lower()=="law"]
    requested_end=max(circle_video_end, float(law[-1]["end"])+.06) if law else circle_video_end+.10
    end=min(circle_video_end+.20,requested_end,probe(circle,ffprobe)-.04)
    circle_hold=max(0,math.ceil((end-circle_video_end)*FPS))
    circle_total=seconds(circle_frames+circle_hold)
    title_frames=math.floor(probe(title,ffprobe)*FPS)
    warning_frames=math.floor(float(seg[3]["duration"])*FPS)
    # Original Justice starts before her visual cut: place the pre-roll
    # over the new Anon reaction, never over a frame of the old book shot.
    j_pre=math.ceil((justice_start-justice_audio_start)*FPS)
    j_pre_seconds=seconds(j_pre)
    v5_audio=pcm(v5,ffmpeg)
    new_anon=window(pcm(anon,ffmpeg),0,seconds(anon_frames))
    new_circle=window(pcm(circle,ffmpeg),circle_start,circle_total)
    new_title=window(pcm(title,ffmpeg),0,seconds(title_frames))
    warn=window(v5_audio,warning_start,seconds(warning_frames))
    bed_path=openings[-1].parent/"CONTINUITY_BED_PREVIEW.wav"
    bed=pcm(bed_path,ffmpeg) if bed_path.is_file() else np.zeros((0,2),np.float32)
    lengths=[karma_end,seconds(anon_frames),j_pre_seconds+seconds(justice_frames),circle_total,seconds(title_frames),seconds(warning_frames)]
    offsets=np.cumsum([0.]+lengths[:-1])
    def music(at,length,gain=.19):
        n=samples(length)
        if not len(bed):return np.zeros((n,2),np.float32)
        return bed[(np.arange(n)+samples(at))%len(bed)]*gain
    karma=window(v5_audio,0,karma_end)
    # Last Karma cue ended at 4.78; the old Anonymous voice is excluded.
    cut=samples(4.78)
    karma[cut:]=music(4.78,karma_end-4.78)[:len(karma)-cut]
    justice=window(v5_audio,justice_start-j_pre_seconds,lengths[2])
    # If Flow repeated the previous line before 'welcome', remove only the
    # clearly recognized leading duplicate, without trimming the picture.
    tw=words.get(str(title),[])
    welcome=next((w for w in tw if w["word"].strip(" .,!?:;").lower()=="welcome"),None)
    duplicate_prefix=[w for w in tw if welcome and w["end"]<=welcome["start"] and w["word"].strip(" .,!?:;").lower() in {"law","aw","the","bring"}]
    removed=0.
    if duplicate_prefix and welcome and welcome["start"]<=1.6 and all(w["end"]<=welcome["start"] for w in duplicate_prefix):
        removed=max(0,min(float(welcome["start"])-.06,max(float(w["end"]) for w in duplicate_prefix)+.03))
        n=samples(removed);new_title[:n]=0
    # Add the existing continuous bed at the actual new timeline positions.
    new_anon+=music(offsets[1],lengths[1])
    justice+=music(offsets[2],lengths[2])
    new_circle+=music(offsets[3],lengths[3],.10)
    new_title+=music(offsets[4],lengths[4],.13)
    parts=[karma,new_anon,justice,new_circle,new_title,warn]
    # Only a few milliseconds at joins; no overlap or duplication of words.
    for x in parts:
        k=min(samples(.006),len(x)//2)
        if k:
            ramp=np.linspace(0,1,k)[:,None];x[:k]*=ramp;x[-k:]*=ramp[::-1]
    mixed=np.concatenate(parts)
    peak=float(np.max(np.abs(mixed)))
    if peak>.98:mixed*=.98/peak
    wav=out/"OPENING_DIRECT_SOURCE_AUDIO.wav"
    with wave.open(str(wav),"wb") as f:
        f.setnchannels(2);f.setsampwidth(2);f.setframerate(RATE);f.writeframes((mixed*32767).astype("<i2").tobytes())
    command=[ffmpeg,"-nostdin","-v","error","-n","-i",str(v5),"-i",str(anon),"-i",str(circle),"-i",str(title),"-i",str(wav)]
    norm="scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p"
    filters=[
        f"[0:v]{norm},split=3[k][j][w]",
        f"[k]trim=end_frame={frames(karma_end)},setpts=N/(30*TB)[karma]",
        f"[1:v]{norm},trim=end_frame={anon_frames},setpts=N/(30*TB),tpad=stop_mode=clone:stop={j_pre}[anon]",
        f"[j]trim=start_frame={frames(justice_start)}:end_frame={frames(justice_start)+justice_frames},setpts=N/(30*TB)[justice]",
        f"[2:v]{norm},trim=start_frame={frames(circle_start)}:end_frame={frames(circle_start)+circle_frames},setpts=N/(30*TB),tpad=stop_mode=clone:stop={circle_hold}[circle]",
        f"[3:v]{norm},trim=end_frame={title_frames},setpts=N/(30*TB),fade=t=out:st={seconds(title_frames)-.4:.6f}:d=0.4[title]",
        f"[w]trim=start_frame={frames(warning_start)}:end_frame={frames(warning_start)+warning_frames},setpts=N/(30*TB)[warning]",
        "[karma][anon][justice][circle][title][warning]concat=n=6:v=1:a=0,setpts=N/(30*TB)[video]"
    ]
    video=out/"THE_OTHER_SIDE_CLEAN_SOURCE_REVIEW.mp4"
    print("Rendering only original Karma, new Anonymous, original Justice, original circle, original title and warning.",flush=True)
    subprocess.run(command+["-filter_complex",";".join(filters),"-map","[video]","-map","4:a:0","-c:v","libx264","-preset","fast","-crf","16","-c:a","aac","-b:a","256k","-movflags","+faststart",str(video)],check=True)
    duration=probe(video,ffprobe)
    if abs(duration-len(mixed)/RATE)>.12:raise ValueError("Audio/video duration mismatch.")
    subprocess.run([ffmpeg,"-nostdin","-v","error","-xerror","-i",str(video),"-f","null","-"],check=True)
    report={"status":"private_direct_source_review","output":str(video),"sha256":hash_file(video),"old_anon_shot_excluded":True,"old_anon_video_interval_excluded":[karma_end,justice_start],"circle_source":str(circle),"circle_audio_single_contiguous_slice":True,"circle_hold_seconds":seconds(circle_hold),"justice_preroll_seconds":j_pre_seconds,"word_timing_available":bool(words),"leading_title_duplicate_removed_seconds":removed,"duration_seconds":duration,"active_opening_changed":False,"publication_approved":False,"limits":"Source timing and new clip require visual and listening review. Original camera shots are preserved; a brief Anon reaction hold covers Justice pre-roll. Source-baked score or speech artifacts may remain; music is not an isolated verified stem."}
    (out/"clean_source_receipt.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2),flush=True)
    subprocess.run(["open",str(video)],check=True)
if __name__=="__main__":main()
