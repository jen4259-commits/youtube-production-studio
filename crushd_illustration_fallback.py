"""Source-linked, zero-cost illustrative cutaways, never literal crime footage.

The free renderer makes neutral silhouettes/settings, not an evidentiary
reenactment. It never fills missing source audio or creates testimony.
"""
from __future__ import annotations
import math
import re
from pathlib import Path

PRESET_TERMS={
    "silhouette":("person","individual","witness","interview","statement"),
    "courtroom":("courtroom","court hearing","trial","court proceedings"),
    "corridor":("corridor","hallway"),
    "interview":("interview","questioning","interrogation"),
    "records":("court record","document","court order","motion","filing","report"),
    "street":("street","roadway","sidewalk","public road"),
}
STAGES={"case_breakdown","evidence_pause","legal_analysis",
        "defense_perspective","law_enforcement_perspective"}

def choose(scene,sources,records,evidence_urls,parts):
    """Choose one brief generic cutaway only for a cited, retrieved setting."""
    if scene.get("section_type") not in STAGES:
        return None
    request=(scene.get("direction") or {}).get("illustration") or {}
    preset=request.get("preset")
    if not isinstance(preset,str) or preset not in PRESET_TERMS:
        return None
    cited={s["url"] for s in sources if s.get("id") in scene.get("source_ids",[]) and s.get("url")}
    if not cited or cited.intersection(evidence_urls):
        return None
    matches=[]
    for record in records:
        if record.get("url") not in cited or not str(record.get("content","")).strip():
            continue
        body=str(record["content"]).casefold()
        if any(re.search(r"\b"+re.escape(t)+r"\b",body) for t in PRESET_TERMS[preset]):
            matches.append(record)
    if not matches:
        return None
    for part in parts:
        duration=float(part["duration"])
        if math.isfinite(duration) and 3<=duration<=12:
            return {"preset":preset,"source_url":matches[0]["url"],"duration":duration,
                    "scene_id":scene["id"],"turn":part["turn"],"part":part["part"],
                    "kind":"generic_illustration","never_primary_evidence":True,
                    "publication_approved":False,
                    "scene_note":"Neutral source-linked setting only; not a reconstruction of specific actions."}
    return None

def generate(root,episode,request):
    from diamond_creative_tools import illustration,probe,digest
    from moviepy.video.io.ffmpeg_reader import ffmpeg_parse_infos
    root=Path(root)
    # Round up to cover the entire measured narration window.
    duration=min(12,math.ceil(request["duration"]*30)/30)
    result=illustration(root,episode,request["preset"],request["source_url"],
                        request["scene_note"],duration)
    path=Path(result["output"])
    measured=min(probe(path)["duration"],float(ffmpeg_parse_infos(str(path))["duration"]))
    if measured+0.0001<request["duration"] or digest(path)!=result["sha256"]:
        raise ValueError("Illustration too short or changed; retain private host reference")
    if result.get("never_primary_evidence") is not True or result.get("publication_approved") is not False:
        raise ValueError("Invalid illustration receipt")
    return dict(result,measured_duration=measured,request=request)
