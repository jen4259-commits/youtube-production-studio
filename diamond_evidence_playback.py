"""Footage-first private editorial candidates, never automatic release clearance."""
from __future__ import annotations
import re

def terms(text):
    stop={"that","this","with","from","have","were","they","there","what","when","which","about","would","could","should","record","evidence","case","report","statement","these","their","said","been","into","then","them","some","more","than","just","your","here","know","does","will"}
    return {w for w in re.findall(r"[a-z0-9]+",str(text).lower()) if len(w)>=4 and w not in stop}

def free_ranges(duration,used):
    cursor=0.0
    result=[]
    for a,b in sorted((max(0,float(a)),min(duration,float(b))) for a,b in used):
        if b<=a:continue
        if a>cursor:result.append((cursor,a))
        cursor=max(cursor,b)
    if cursor<duration:result.append((cursor,duration))
    return result

def candidates(scene,media,used,*,max_seconds=180.0):
    """Contiguous spoken context; no repeated intervals, no silent CCTV inference."""
    if scene.get("section_type") in {"recognition","victim_tribute","closing_resources"}:return []
    query=terms(" ".join(t["text"] for t in scene.get("dialogue",[])))
    if not query:return []
    output=[]
    from crushd_evidence_priority import category
    for row in media:
        if category(row) in {"press_context","edited_context"}:continue
        duration=min(float(row["duration"]),float(row.get("render_duration",row["duration"])))
        cues=sorted((c for c in row.get("cues",[]) if c["end"]>c["start"]),key=lambda c:c["start"])
        if not cues:continue
        for left,right in free_ranges(duration,used.get(row["path"],[])):
            inside=[c for c in cues if c["start"]>=left and c["end"]<=right]
            groups=[]
            group=[]
            for cue in inside:
                if group and (cue["start"]-group[-1]["end"]>18 or cue["end"]-group[0]["start"]>max_seconds):
                    groups.append(group);group=[]
                group.append(cue)
            if group:groups.append(group)
            for group in groups:
                start=max(left,group[0]["start"]-.5)
                end=min(right,group[-1]["end"]+.5)
                if end-start<8 or end-start>max_seconds+1:continue
                matched=set()
                matching_cues=0
                for cue in group:
                    overlap=query&terms(cue["text"])
                    if overlap:matching_cues+=1;matched.update(overlap)
                if len(matched)<2 or matching_cues<2:continue
                # Longer passages remain whole, but require multiple actual
                # relevant speech cues; never infer unseen visuals from words.
                score=len(matched)*2+matching_cues
                output.append({"path":row["path"],"url":row.get("url",""),"type":"video","source_start":start,"duration":end-start,
                    "matching_terms":sorted(matched),"matching_cues":matching_cues,"score":score,"reviewed":False,
                    "original_audio":True,"context":"Transcript-linked candidate; check visual relevance and original source context."})
    return sorted(output,key=lambda x:(-x["score"],x["path"],x["source_start"]))

def allocate(scene_rows,media,used,budget):
    """Distribute real speech blocks across editorial beats, not a per-scene 30s cap."""
    remaining=max(0,float(budget))
    result={scene["id"]:[] for scene in scene_rows}
    while remaining>=8:
        progress=False
        for scene in scene_rows:
            if remaining<8:break
            options=candidates(scene,media,used,max_seconds=min(180,remaining))
            option=next((x for x in options if x["duration"]<=remaining+.001),None)
            if not option:continue
            result[scene["id"]].append(option)
            a=option["source_start"];b=a+option["duration"]
            used.setdefault(option["path"],[]).append((a,b))
            remaining-=option["duration"];progress=True
        if not progress:break
    for clips in result.values():clips.sort(key=lambda x:(x["path"],x["source_start"]))
    return result
