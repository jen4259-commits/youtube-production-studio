"""Private opening seam repair. Only the short join window is retimed.
The existing mixed audio stream is copied without re-encoding.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
from datetime import datetime
from uuid import uuid4

def digest(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()

def probe(p,ffprobe):
    return json.loads(subprocess.check_output([ffprobe,"-v","error","-show_entries","format=duration:stream=codec_type,r_frame_rate,avg_frame_rate,nb_frames,duration","-of","json",str(p)],text=True))

def audio_hash(p,ffmpeg):
    return subprocess.check_output([ffmpeg,"-nostdin","-v","error","-i",str(p),"-map","0:a:0","-c:a","copy","-f","hash","-hash","sha256","-"],text=True).strip()

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--skip-frames",type=int,default=3)
    ap.add_argument("--offset-frames",type=int,default=0)
    args=ap.parse_args()
    if not 1<=args.skip_frames<=6 or not -3<=args.offset_frames<=15:
        raise ValueError("Use a small seam adjustment only.")
    studio=Path.home()/"Desktop"/"JiN-Xd_Production_Library"/"08_Diamond_Studio"
    reviews=studio/"opening_reviews"
    receipts=sorted(reviews.glob("*/opening_receipt.json"))
    if not receipts:raise FileNotFoundError("No completed opening preview receipt.")
    receipt_path=receipts[-1]
    receipt=json.loads(receipt_path.read_text(encoding="utf-8"))
    source=Path(receipt["output"]).resolve(strict=True)
    if source.parent!=receipt_path.parent.resolve() or source.name!="THE_OTHER_SIDE_OPENING_REVIEW.mp4":
        raise ValueError("Expected original private opening preview.")
    if receipt.get("publication_approved") is not False or digest(source)!=receipt["sha256"]:
        raise ValueError("Opening preview changed or is not private.")
    if len(receipt["segments"])!=4:raise ValueError("Expected four original opening segments.")
    ffmpeg=shutil.which("ffmpeg");ffprobe=shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:raise ValueError("FFmpeg and ffprobe required.")
    metadata=probe(source,ffprobe)
    v=next(s for s in metadata["streams"] if s["codec_type"]=="video")
    if v["avg_frame_rate"]!="30/1" or v["r_frame_rate"]!="30/1":
        raise ValueError("Expected the 30 fps opening preview.")
    fps=30
    join=sum(float(s["duration"]) for s in receipt["segments"][:2])
    if not 22<=join<=25:raise ValueError("Unexpected circle/title seam position.")
    first=round(join*fps)+args.offset_frames
    skip=args.skip_frames
    # Remove only the initial reverse-motion frames. Return to the exact original
    # timeline over 24 frames (0.8s), so the audio need not be cut or stretched.
    window=24
    last=first+window
    title_end=sum(float(s["duration"]) for s in receipt["segments"][:3])
    if last/fps>=title_end-.5:raise ValueError("Repair window intersects title fade.")
    total=float(metadata["format"]["duration"])
    if shutil.disk_usage(studio).free<16_000_000_000:
        raise ValueError("Insufficient disk reserve.")
    out=studio/"opening_seam_reviews"/(datetime.now().strftime("%Y%m%d_%H%M%S")+"_"+uuid4().hex[:6])
    out.mkdir(parents=True)
    result=out/"THE_OTHER_SIDE_SEAM_REVIEW.mp4"
    speed=window/(window-skip)
    filters=(
        "[0:v]split=3[a][b][c];"
        f"[a]trim=end_frame={first},setpts=N/(30*TB)[before];"
        f"[b]trim=start_frame={first+skip}:end_frame={last},setpts=(PTS-STARTPTS)*{speed:.10f},"
        f"fps=30:round=near,tpad=stop_mode=clone:stop_duration=0.25,trim=end_frame={window},setpts=N/(30*TB)[seam];"
        f"[c]trim=start_frame={last},setpts=N/(30*TB)[after];"
        "[before][seam][after]concat=n=3:v=1:a=0,setpts=N/(30*TB)[video]"
    )
    print(f"Circle/title join: {join:.3f}s. Removing {skip} frames at {first/fps:.3f}s; preserving original mixed audio.",flush=True)
    original_audio=audio_hash(source,ffmpeg)
    subprocess.run([ffmpeg,"-nostdin","-v","error","-n","-i",str(source),"-filter_complex",filters,
                    "-map","[video]","-map","0:a:0","-c:v","libx264","-preset","fast","-crf","16",
                    "-pix_fmt","yuv420p","-c:a","copy","-movflags","+faststart",str(result)],check=True)
    after=probe(result,ffprobe)
    actual=float(after["format"]["duration"])
    if abs(actual-total)>.07:raise ValueError("Unexpected duration change.")
    out_v=next(s for s in after["streams"] if s["codec_type"]=="video")
    if v.get("nb_frames") and out_v.get("nb_frames") and int(v["nb_frames"])!=int(out_v["nb_frames"]):
        raise ValueError("Unexpected frame-count change.")
    if audio_hash(result,ffmpeg)!=original_audio:
        raise ValueError("Audio stream changed; do not approve this preview.")
    subprocess.run([ffmpeg,"-nostdin","-v","error","-xerror","-i",str(result),"-f","null","-"],check=True)
    report={"status":"private_seam_preview","output":str(result),"sha256":digest(result),
            "source_receipt":str(receipt_path),"source_sha256":receipt["sha256"],"join_seconds":join,
            "skipped_frames":skip,"visual_repair_start_seconds":first/fps,"visual_repair_end_seconds":last/fps,
            "duration_seconds":actual,"mixed_audio_packet_hash_unchanged":True,
            "original_warning_and_title_timing_preserved":True,"publication_approved":False,"active_opening_changed":False,
            "limits":"Visual-only micro-trim with a short local retime. Camera continuity and lip sync require playback review; direction reversal may need a different frame offset."}
    (out/"seam_receipt.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2),flush=True)
    subprocess.run(["open",str(result)],check=True)

if __name__=="__main__":main()
