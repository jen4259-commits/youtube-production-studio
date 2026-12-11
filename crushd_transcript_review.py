"""Transcript review leads, never automatic corrections or factual clearance."""
from __future__ import annotations
import re
from pathlib import Path

def review_transcripts(media):
    sources=[]
    for row in media:
        cues=row.get("cues") or []
        flags=[]
        recent={}
        for cue in cues:
            text=str(cue.get("text",""))
            key=" ".join(re.findall(r"\b\w+\b",text.casefold()))
            start=float(cue["start"])
            end=float(cue["end"])
            if len(key.split())>=5 and key in recent and 0<=start-recent[key]<=30:
                flags.append({"start":start,"end":end,"earlier_start":recent[key],
                              "reason":"Repeated phrase: check original audio; genuine repetition is possible."})
            if key:recent[key]=start
        sources.append({"path":str(row.get("path","")),"source_url":row.get("url",""),
                        "source_sha256":row.get("sha256"),"cue_count":len(cues),
                        "review_status":"machine_transcript_unverified" if cues else "no_transcript_available",
                        "original_audio_review_required":True,
                        "flags":flags})
    return {"status":"review_required","publication_approved":False,
            "verbatim_quotations_verified":False,"sources":sources,
            "limitations":["Flags are review leads, not proof of transcription errors.",
                           "Unflagged text is not verified; check every quoted or consequential passage against original audio.",
                           "Preserve raw transcript and recording; never silently rewrite testimony."]}
