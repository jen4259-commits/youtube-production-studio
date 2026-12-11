"""Import a source-linked external draft into the private production pipeline.

The writer can be ChatGPT, Codex, or a human editor. Exact text locators and
clip identity are checked here; this is NOT independent editorial approval.
"""
from __future__ import annotations
import hashlib,json
from pathlib import Path
from crushd_show_direction import direction_for_scene,episode_direction_audit
from staged_documentary import normalize_draft_dialogue,estimate_seconds,words,substantial_repetition,repeated_sentence_keys,scene_similarity,unsupported_percentages
from project_manager import SCENE_SECTION_TYPES
from crushd_evidence_flow import anchor_index

def compile_draft(payload,project,sources,plan,media):
    info=project.case_info
    if payload.get("case")!=info.get("case_name") or payload.get("episode")!=info.get("episode"):
        raise ValueError("External draft belongs to a different case or episode.")
    if payload.get("private_only") is not True or payload.get("publication_approved") is not False:
        raise ValueError("External draft must be private and unapproved.")
    if payload.get("approved_for_narration") is True:
        raise ValueError("A writer cannot approve its own draft.")
    by_url={s.url:s for s in sources}
    paths={str(Path(r["path"]).resolve()):r for r in media}
    windows=[]
    for c in (plan or {}).get("selected_cuts",[]):
        row=paths.get(str(Path(c["path"]).resolve()),{})
        windows.append({"source_url":row.get("url"),"source_sha256":c["sha256"],"source_start":c["source_start"],"duration":c["duration"]})
    scenes=[];seen=set();prior=[];issues=[]
    for raw in payload.get("scenes",[]):
        kind=raw.get("section_type")
        if kind not in SCENE_SECTION_TYPES:raise ValueError("Unknown section type: "+str(kind))
        original=raw.get("dialogue",[])
        dialogue=normalize_draft_dialogue(original)
        if len(dialogue)!=len(original):raise ValueError("External draft must contain explicit speaker turns.")
        all_support=[]
        for turn,source_turn in zip(dialogue,original):
            text=turn["text"]
            if not text.strip() or text.lower().startswith(("karma:","anon:","anonymous:","justice:")):
                raise ValueError("Spoken role label or empty dialogue.")
            support=source_turn.get("support")
            if not isinstance(support,list) or not support:raise ValueError("Every turn requires source context.")
            for ref in support:
                url=ref.get("url");excerpt=ref.get("excerpt")
                if url not in by_url or not isinstance(excerpt,str) or len(excerpt.strip())<20:
                    raise ValueError("Unknown source or missing exact supporting excerpt.")
                content=str(by_url[url].content)
                start=content.find(excerpt)
                if start<0:raise ValueError("Supporting passage unavailable in retrieved source: "+url)
                all_support.append({"speaker":turn["speaker"],"url":url,"excerpt":excerpt,"retrieved_text_offsets":[start,start+len(excerpt)],"retrieved_text_sha256":hashlib.sha256(content.encode()).hexdigest(),"verified":False})
        text=" ".join(t["text"] for t in dialogue)
        if words(text)<12 or substantial_repetition(dialogue,seen) or scene_similarity(text,prior):
            raise ValueError("Repeated or insufficient external dialogue.")
        if unsupported_percentages(text,all_support):raise ValueError("Unsupported percentage in external dialogue.")
        urls=list(dict.fromkeys(r["url"] for r in all_support))
        direction=direction_for_scene(kind,dialogue,raw.get("direction"),urls)
        anchor=raw.get("evidence_anchor")
        if anchor is not None:
            if anchor_index(anchor,windows) is None or anchor.get("source_url") not in urls:
                raise ValueError("External writer clip anchor changed or is uncited.")
            direction["evidence_anchor"]=dict(anchor,requires_editorial_review=True)
        direction["research_handoff"]={"records":all_support,"verified":False,"external_writer":True}
        duration=estimate_seconds(dialogue)
        scenes.append({"title":str(raw.get("title") or kind)[:180],"section_type":kind,"duration":duration,
                       "dialogue":dialogue,"source_urls":urls,"cue":str(raw.get("cue",""))[:300],
                       "notes":"External source-linked draft; independently review exact claims, context and rights. "+str(raw.get("notes",""))[:500],
                       "asset_id":None,"direction":direction})
        _,seen=repeated_sentence_keys(dialogue,seen);prior.append(text)
    if not scenes:raise ValueError("No externally drafted scenes.")
    issues.extend(episode_direction_audit(scenes)["issues"])
    combined=sum(s["duration"] for s in scenes)+float((plan or {}).get("planned_source_seconds",0))
    if combined<1560:issues.append(f"Estimated evidence and host dialogue: {combined/60:.1f} minutes before opening/outro. Insufficient substantive coverage for 30-minute target; do not pad.")
    return scenes,issues

def load_draft(path,project,sources,plan,media):
    path=Path(path).expanduser().resolve(strict=True)
    if not path.is_relative_to(project.root.resolve()):
        raise ValueError("External writer draft must be in its own private episode workspace.")
    raw=path.read_bytes()
    scenes,issues=compile_draft(json.loads(raw),project,sources,plan,media)
    return scenes,issues,{"path":str(path),"sha256":hashlib.sha256(raw).hexdigest(),"writer":"external_source_bound","scene_count":len(scenes),"independent_review_required":True,"publication_approved":False}
