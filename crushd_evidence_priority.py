"""Classify research leads conservatively; never treat a title as verified evidence."""
import re
from pathlib import Path
from urllib.parse import urlsplit

PATTERNS={
    "bodycam":r"\b(?:body[ -]?(?:cam(?:era)?|worn)|bwc)\b",
    "dashcam":r"\b(?:dash[ -]?cam(?:era)?|in.car camera)\b",
    "surveillance":r"\b(?:surveillance|cctv|booking(?: room)? (?:video|footage|camera)|security camera)\b",
    "witness":r"\b(?:bystander|witness video|citizen recording|cell[ -]?phone video|civilian recording)\b",
    "emergency":r"\b(?:9[ -]?1[ -]?1|emergency call|dispatch audio|radio traffic|dispatch recording)\b",
    "interview":r"\b(?:interrogation|recorded interview|police interview)\b",
    "court":r"\b(?:court hearing|trial recording|court recording|courtroom footage|sentencing hearing)\b",
    "raw_recording":r"\b(?:raw (?:video|footage|recording|interview)|uncut (?:video|footage|recording|interview)|unedited (?:video|footage|recording|interview))\b",
    "record":r"\b(?:court transcript|court order|judgment|complaint|affidavit|incident report|use.of.force report|docket|motion|plea agreement|court filing)\b",
}
PRIMARY=tuple(k for k in PATTERNS if k!="record")
EDITED=re.compile(r"\b(?:news report|news at |compilation|reaction|commentary|podcast|highlights|explained|recap|news package)\b",re.I)
PRESS=re.compile(r"\b(?:press conference|news conference|media briefing|press briefing|official video statement|media availability|press availability|news briefing|media conference|press conference remarks|press statement|media statement|media update|news media update)\b",re.I)
def raw_recording_label(title):
    """Explicit recording label, not proof of provenance or permission."""
    label=re.sub(r"[_-]+"," ",str(title))
    return bool(not PRESS.search(label) and not EDITED.search(label)
                and re.search(PATTERNS["raw_recording"],label,re.I))

def category(row):
    label=re.sub(r"[_-]+"," ",str(row.get("title",""))+" "+Path(str(row.get("path",""))).name)
    # Explicit press labels take precedence over mentions of bodycam evidence.
    if PRESS.search(label):return "press_context"
    if EDITED.search(label):return "edited_context"
    for key,pattern in PATTERNS.items():
        if re.search(pattern,label,re.I):return key
    return "unclassified"

def repository_rank(row):
    host=(urlsplit(str(row.get("parent_source") or row.get("url",""))).hostname or "").lower()
    for i,domain in enumerate(("muckrock.com","archive.org","documentcloud.org")):
        if host==domain or host.endswith("."+domain):return i
    if host.endswith((".gov",".mil")):return 3
    return 4

def media_leads(rows,limit=12):
    """Reserve slots across candidate recording categories; exclude edited news and press context."""
    buckets={k:[] for k in PRIMARY}
    for row in sorted(rows,key=repository_rank):
        kind=category(row)
        if kind in buckets:buckets[kind].append(row)
    out=[]
    while any(buckets.values()) and len(out)<limit:
        for kind in PRIMARY:
            if buckets[kind] and len(out)<limit:
                out.append(buckets[kind].pop(0))
    return out

def coverage(media,records):
    rows=list(media)+list(records)
    return {kind:{"status":"candidate_found" if any(category(r)==kind for r in rows) else "not_found_or_not_released",
                  "verified":False} for kind in PATTERNS}

def audit_selected_cuts(cuts, media):
    """Hold a press-conference-led cut; never claim footage type is verified."""
    from math import isfinite
    rows={str(Path(r["path"]).resolve()):r for r in media}
    seconds={}
    for cut in cuts:
        duration=float(cut["duration"])
        if not isfinite(duration) or duration<=0:
            raise ValueError("Invalid selected evidence duration")
        row=rows.get(str(Path(cut["path"]).resolve()),cut)
        kind=category(row)
        seconds[kind]=seconds.get(kind,0.)+duration
    total=sum(seconds.values())
    press=seconds.get("press_context",0.)
    return {"status":"press_context_dominates" if total and press>total/2 else "requires_editorial_review",
            "seconds_by_candidate_category":seconds,"total_seconds":total,
            "press_context_seconds":press,"verified":False,
            "publication_approved":False}
