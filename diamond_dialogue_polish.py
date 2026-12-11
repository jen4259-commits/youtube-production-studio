"""Private editorial polish. Original narration and source recordings are immutable."""
from __future__ import annotations
import math
from pathlib import Path
import re
import subprocess
import shutil

# Remove only unmistakable leading editorial labels, not natural questions
# in the middle of dialogue or factual source text.
LABEL = re.compile(r"^\s*(?:\*\*|\[)?(?:why[_ ]watch(?: this)?(?:[_ ]hook)?\??|the case|case breakdown|case background|recognition|host exchange|evidence pause|closing resources|closing remarks|section\s+\d+)(?:\*\*|\])?\s*[:—–]\s*",re.I)
SPEAKER = re.compile(r"^\s*(?:\*\*)?(?:karma|anon(?:ymous)?|justice)(?:\*\*)?\s*:\s*",re.I)

def spoken_text(text):
    original=str(text).strip()
    clean=original
    for _ in range(3):
        next_text=LABEL.sub("",SPEAKER.sub("",clean)).strip()
        next_text=re.sub(r"^\s*(?:K[,:]\s*)?Why watch(?: this)?\?\s+(?=\S)", "", next_text, flags=re.I).strip()
        if next_text==clean:break
        clean=next_text
    # Never silently discard an entire turn.
    return clean or original

def clean_saved_dialogue(project):
    changes=[]
    for scene in project.scenes:
        for number,turn in enumerate(scene.get("dialogue",[]),1):
            before=turn["text"]; after=spoken_text(before)
            if before!=after:
                turn["text"]=after
                changes.append({"scene_id":scene["id"],"turn":number,"before":before,"after":after})
    return changes

def edge_window(log,duration):
    """Return safe speech-edge window. Keep breaths and all internal pauses."""
    duration=float(duration)
    if not math.isfinite(duration) or duration<=0:raise ValueError("Invalid narration duration.")
    intervals=[];start=None
    for event,value in re.findall(r"silence_(start|end):\s*(-?\d+(?:\.\d+)?)",log):
        value=max(0,min(duration,float(value)))
        if event=="start":start=value
        elif start is not None:
            intervals.append((start,value));start=None
    if start is not None:intervals.append((start,duration))
    # All-silence clips are review blockers, never erased.
    if any(a<=.025 and b>=duration-.05 for a,b in intervals):
        raise ValueError("Narration contains no detected speech; inspect original.")
    head=0.0;tail=duration
    for a,b in intervals:
        if a<=.025 and b-a>=.25:head=max(head,b-.10)
        if b>=duration-.05 and b-a>=.25:tail=min(tail,a+.15)
    if tail-head<.25:raise ValueError("Narration edge detection is ambiguous; inspect original.")
    return head,tail

def polish_voice_parts(parts,folder,progress):
    from production_fulfillment import probe
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg:raise ValueError("FFmpeg required for narration polish.")
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    result=[];report=[]
    for index,part in enumerate(parts,1):
        path=Path(part["path"]); duration=float(part["duration"])
        run=subprocess.run([ffmpeg,"-hide_banner","-nostdin","-i",str(path),"-af","silencedetect=noise=-45dB:d=0.20","-vn","-f","null","-"],capture_output=True,text=True,timeout=90,check=True)
        head,tail=edge_window(run.stderr,duration)
        row=dict(part)
        if head>0.01 or duration-tail>0.01:
            output=folder/f"voice_{index:03d}_{path.stem}.wav"
            subprocess.run([ffmpeg,"-v","error","-nostdin","-n","-ss",f"{head:.6f}","-i",str(path),"-t",f"{tail-head:.6f}","-vn","-af",f"afade=t=in:d=0.008,afade=t=out:st={max(0,tail-head-.012):.6f}:d=0.012","-c:a","pcm_s16le",str(output)],capture_output=True,text=True,timeout=90,check=True)
            row.update(path=str(output),duration=probe(output,"audio"))
        report.append({"original":str(path),"polished":row["path"],"leading_trim_seconds":round(head,3),"trailing_trim_seconds":round(duration-tail,3),"duration":row["duration"]})
        result.append(row)
    progress("Narration polish · removed "+str(round(sum(r["leading_trim_seconds"]+r["trailing_trim_seconds"] for r in report),2))+" seconds of detected edge silence; internal pauses retained.")
    return result,report

def register_roundtable(project,path):
    """Explicit producer selection, pinned by checksum for subsequent review."""
    from jinxd_production import probe_video
    from legacy_production_bridge import file_hash
    path=Path(path).expanduser().resolve()
    if not path.is_file() or path.suffix.lower() not in {".mp4",".mov",".m4v",".mkv"}:
        raise ValueError("Select the existing rotating roundtable video file.")
    info=probe_video(path)
    if not info["has_audio"]:
        raise ValueError("Selected roundtable has no synced audio; select the complete original.")
    project.case_info["signature_roundtable_candidate"]={"path":str(path),"sha256":file_hash(path),"duration":info["duration"],"producer_selected":True}
    project.save()

def selected_roundtable(project):
    from legacy_production_bridge import file_hash
    row=project.case_info.get("signature_roundtable_candidate")
    if not row:return None
    path=Path(row["path"])
    if row.get("producer_selected") is not True or not path.is_file() or file_hash(path)!=row.get("sha256"):
        raise ValueError("Selected rotating roundtable changed or is unavailable; choose the original again.")
    return path
