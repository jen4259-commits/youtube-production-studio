"""Sample decoded video pixels against the renderer's caption glyphs.

This verifies visible burn-in at representative cue times, not wording or
every frame. A missing/empty track or absent glyphs is a technical hold.
"""
from pathlib import Path
import subprocess
import numpy as np
from subtitles import parse_srt

def verify(video,srt,width,height,*,notice_end=0,samples=12):
    from render import _caption_overlay
    cues=parse_srt(Path(srt).read_text(encoding="utf-8"))
    eligible=[c for c in cues if c["end"]-max(c["start"],notice_end)>.25]
    if not eligible:raise ValueError("No caption cues outside approved opening.")
    indices=sorted(set(round(i*(len(eligible)-1)/max(1,samples-1)) for i in range(min(samples,len(eligible)))))
    rows=[]
    for i in indices:
        cue=eligible[i]
        t=(max(cue["start"],notice_end)+cue["end"])/2
        black=np.zeros((height,width,3),dtype=np.uint8)
        white=np.full_like(black,255)
        expected=_caption_overlay(black,t,cues)
        against_white=_caption_overlay(white,t,cues)
        glyph=(expected.min(axis=2)>230)
        backing=(against_white.max(axis=2)<15)
        if glyph.sum()<8 or backing.sum()<20:raise ValueError("Caption mask unavailable.")
        raw=subprocess.check_output(["ffmpeg","-nostdin","-v","error","-ss",str(t),"-i",str(video),
            "-map","0:v:0","-frames:v","1","-vf",f"scale={width}:{height}",
            "-pix_fmt","rgb24","-f","rawvideo","-"],timeout=45)
        if len(raw)!=width*height*3:raise ValueError("Cannot decode caption sample.")
        frame=np.frombuffer(raw,dtype=np.uint8).reshape(height,width,3)
        bright=float((frame.min(axis=2)[glyph]>165).mean())
        dark=float((frame.max(axis=2)[backing]<65).mean())
        rows.append({"time":t,"glyph_match":round(bright,3),"backing_match":round(dark,3),
                     "passed":bright>=.75 and dark>=.8})
    return {"status":"sampled_visible" if all(r["passed"] for r in rows) else "caption_visibility_hold",
            "samples":rows,"wording_verified":False,"every_frame_verified":False}
