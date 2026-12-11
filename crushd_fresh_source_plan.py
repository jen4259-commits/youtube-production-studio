"""Fresh source-first private edit planning. No claims of factual clearance."""
from __future__ import annotations
import hashlib
import json
import math
import re
from pathlib import Path
from diamond_source_map import source_blocks

from crushd_evidence_priority import category, PRIMARY, repository_rank

def plan_fresh(project, media):
    """Use newly acquired candidate recordings, not inherited historical ranges.
    Source hints are not proof of originality, identity, chronology or rights.
    """
    cap=max(0,min(1620,float(project.target_duration or 1800)-180))
    selected=[];catalog=[];seen=set();seconds=0.
    eligible=[]
    from crushd_case_scope import scope_for,recording_matches
    scope=scope_for(project.case_info.get("case_name",""),project.case_info.get("catalog_episode_id",""))
    mixed=set((scope or {}).get("mixed_upload_urls",()))
    for row in media:
        path=Path(row["path"]).resolve()
        sha=row.get("sha256")
        kind=category(row)
        # Local candidates lack this acquisition metadata; retain in inventory only.
        candidate=bool(row.get("url") not in mixed and recording_matches(scope,row) and row.get("discovery_lane") and row.get("url") and sha and
                       row.get("has_audio") is True and kind in PRIMARY)
        blocks=source_blocks(row)
        catalog.append({"path":str(path),"sha256":sha,"candidate":candidate,
                        "blocks":blocks,"category":kind,"visual_review_required":True,
                        "mixed_publisher_upload":row.get("url") in mixed,
                        "exclusion_reason":"Mixed third-party narration and recording; isolate original segments with context and rights review." if row.get("url") in mixed else ""})
        if candidate:eligible.append((row,path,sha,kind,blocks))
    # Round-robin across distinct recordings, rather than fill the whole
    # documentary with the first long source. All candidates remain cataloged.
    ordered=[]
    buckets={k:[] for k in PRIMARY}
    for entry in sorted(eligible,key=lambda e:repository_rank(e[0])):
        if entry[2] not in seen:
            seen.add(entry[2]);buckets[entry[3]].append(entry)
    while any(buckets.values()):
        for kind in PRIMARY:
            if buckets[kind]:ordered.append(buckets[kind].pop(0))
    for row,path,sha,kind,blocks in ordered:
        # A first pass gives each distinct recording a fair share of the budget.
        per_source=cap/max(1,len(ordered))
        source_seconds=0.
        end_previous=0.
        for block in blocks:
            start=max(end_previous,float(block["source_start"]))
            end=float(block["source_end"])
            if not math.isfinite(start+end) or end-start<5:continue
            if end-start>cap-seconds or end-start>per_source-source_seconds:continue
            # Keep entire transcript blocks and surrounding context; no arbitrary
            # partial sentence just to fill a target. Order within each source is preserved.
            cues=[c for c in block["cues"] if start<=c["start"]<c["end"]<=end]
            if not cues:continue
            selected.append({"path":str(path),"sha256":sha,"source_start":start,
                             "source_end":end,"duration":end-start,"transcript_cues":cues,
                             "source_audio_available":True,"requires_visual_review":True,
                             "publication_approved":False,"origin":"fresh_candidate_transcript_block","category":kind})
            seconds+=end-start;source_seconds+=end-start;end_previous=end
            if cap-seconds<5:break
        if cap-seconds<5:break
    result={"status":"fresh_candidates_planned" if selected else "source_catalog_only",
            "case":project.case_info.get("case_name"),"episode":project.case_info.get("episode"),
            "private_only":True,"publication_approved":False,"selected_cuts":selected,
            "planned_source_seconds":seconds,"known_audio_source_seconds":seconds,
            "source_catalog":catalog,"requires_editorial_review":True,
            "limitations":["Recording type and incident identity are unverified.",
                           "Primary source categories are prioritized; order is not a verified event chronology. Press conferences and edited news excluded.",
                           "Machine transcripts and rights require review; no release clearance."]}
    result["plan_sha256"]=hashlib.sha256(json.dumps(result,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    return result
