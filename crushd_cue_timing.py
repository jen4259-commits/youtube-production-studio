"""Bind directing requests to measured narration, without inventing media or approving release."""
from __future__ import annotations
import math

def bind_scene_timing(scene, voice_parts, start, evidence_duration=0.0):
    """Return absolute edit anchors. Actual visual/SFX assets still require binding."""
    start=float(start)
    evidence_duration=float(evidence_duration)
    if not math.isfinite(start) or start<0 or not math.isfinite(evidence_duration) or evidence_duration<0:
        raise ValueError("Invalid scene timing.")
    dialogue=scene.get("dialogue",[])
    if not dialogue:
        raise ValueError("No dialogue to synchronize.")
    parts={}
    for p in voice_parts:
        if p.get("scene_id")!=scene["id"]:
            continue
        turn,part=p["turn"],p["part"]
        if type(turn) is not int or type(part) is not int or not 1<=turn<=len(dialogue) or part<1:
            raise ValueError("Unexpected narration part.")
        if (turn,part) in parts:
            raise ValueError("Duplicate narration part.")
        if p["speaker"]!=dialogue[turn-1]["speaker"]:
            raise ValueError("Narration speaker does not match dialogue.")
        duration=float(p["duration"])
        if not math.isfinite(duration) or duration<=0:
            raise ValueError("Invalid measured narration duration.")
        parts[(turn,part)]=p
    cursor=start
    windows=[]
    for i,t in enumerate(dialogue,1):
        rows=sorted((k[1],p) for k,p in parts.items() if k[0]==i)
        if not rows or [k for k,p in rows]!=list(range(1,len(rows)+1)):
            raise ValueError("Missing or nonconsecutive voice parts for turn "+str(i))
        begin=cursor
        captions=[]
        for k,p in rows:
            end=cursor+float(p["duration"])
            captions.append({"start":cursor,"end":end,"text":p["text"],"speaker":p["speaker"]})
            cursor=end
        windows.append({"turn":i,"speaker":t["speaker"],"start":begin,"end":cursor,
                        "camera_request":"speaker_closeup" if i==1 or dialogue[i-2]["speaker"]!=t["speaker"] else "hold_speaker",
                        "camera_asset_id":None,"captions":captions})
    d=scene.get("direction") or {}
    anchor=cursor
    return {"scene_id":scene["id"],"status":"timing_bound_assets_pending",
            "start":start,"voice_end":anchor,"end":anchor+evidence_duration,
            "turns":windows,"hud":dict(d.get("hud") or {},at=anchor,render_approved=False),
            "pointer":dict(d.get("pointer") or {},coordinates=None,render_approved=False),
            "breakin":dict(d.get("breakin") or {},at=anchor,asset_id=None,render_approved=False),
            "sound":dict(d.get("sound") or {},at=anchor,asset_id=None,render_approved=False),
            "evidence":{"start":anchor,"end":anchor+evidence_duration,"preserve_original_audio":True},
            "publication_approved":False}
