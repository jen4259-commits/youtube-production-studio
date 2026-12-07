"""Fresh source-first private edit planning. No claims of factual clearance."""
from __future__ import annotations
import hashlib
import json
import math
import re
from pathlib import Path
from diamond_source_map import source_blocks

ORIGINAL_HINT = re.compile(r"body[ -]?(?:cam(?:era)?|worn)|dash[ -]?cam|surveillance|interrogation|court (?:hearing|trial|recording)|(?:full|raw|unedited|original) (?:video|footage|recording)|press conference|booking (?:video|cctv)",re.I)
EDITED_HINT = re.compile(r"news report|news at |compilation|reaction|commentary|podcast|highlights|explained|recap",re.I)

def plan_fresh(project, media):
    """Use newly acquired candidate recordings, not inherited historical ranges.
    Source hints are not proof of originality, identity, chronology or rights.
    """
    cap=max(0,min(1620,float(project.target_duration or 1800)-180))
    selected=[];catalog=[];seen=set();seconds=0.
    for row in media:
        path=Path(row["path"]).resolve()
        sha=row.get("sha256")
        title=str(row.get("title",""))
        label=title+" "+path.name
        # Local candidates lack this acquisition metadata; retain in inventory only.
        candidate=bool(row.get("discovery_lane") and row.get("url") and sha and
                       row.get("has_audio") is True and ORIGINAL_HINT.search(label)
                       and not EDITED_HINT.search(label))
        blocks=source_blocks(row)
        catalog.append({"path":str(path),"sha256":sha,"candidate":candidate,
                        "blocks":blocks,"visual_review_required":True})
        if not candidate or sha in seen:continue
        seen.add(sha)
        end_previous=0.
        for block in blocks:
            start=max(end_previous,float(block["source_start"]))
            end=float(block["source_end"])
            if not math.isfinite(start+end) or end-start<5:continue
            if end-start>cap-seconds:continue
            # Keep entire transcript blocks and surrounding context; no arbitrary
            # partial sentence just to fill a target. Order within each source is preserved.
            cues=[c for c in block["cues"] if start<=c["start"]<c["end"]<=end]
            if not cues:continue
            selected.append({"path":str(path),"sha256":sha,"source_start":start,
                             "source_end":end,"duration":end-start,"transcript_cues":cues,
                             "source_audio_available":True,"requires_visual_review":True,
                             "publication_approved":False,"origin":"fresh_candidate_transcript_block"})
            seconds+=end-start;end_previous=end
            if cap-seconds<5:break
        if cap-seconds<5:break
    result={"status":"fresh_candidates_planned" if selected else "source_catalog_only",
            "case":project.case_info.get("case_name"),"episode":project.case_info.get("episode"),
            "private_only":True,"publication_approved":False,"selected_cuts":selected,
            "planned_source_seconds":seconds,"known_audio_source_seconds":seconds,
            "source_catalog":catalog,"requires_editorial_review":True,
            "limitations":["Recording type and incident identity are unverified.",
                           "Source ordering is acquisition order, not a claimed event chronology.",
                           "Machine transcripts and rights require review; no release clearance."]}
    result["plan_sha256"]=hashlib.sha256(json.dumps(result,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    return result
