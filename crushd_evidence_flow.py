"""Evidence-led beat routing; exact candidate clip boundaries, never inferred facts.

The immutable opening and closing stay separate. Interior beats follow the
actual selected evidence, not a fixed sequence of department headings.
"""
from __future__ import annotations
import math
from pathlib import Path

def flow_tasks(plan,media,*,target_seconds=1800,expand_short=False):
    from staged_documentary import STAGES
    goals=dict(STAGES)
    by_path={str(Path(r["path"]).resolve()):r for r in media}
    cuts=plan.get("selected_cuts",[])
    tasks=[("why_watch_hook",goals["why_watch_hook"])]
    contexts=[None]
    group=[]; elapsed=0.; last_boundary=0.
    # The evidence decides the number of beats. Short, substantive recordings
    # allow more analysis; long recordings do not force a fixed host quota.
    total=sum(float(c["duration"]) for c in cuts)
    interval=max(60.,min(180.,total/8.))
    def emit():
        nonlocal group,last_boundary
        if not group:return
        index,cut,row=group[-1]
        url=row.get("url","")
        if not url:
            group=[];return
        # Retain exact cue text and source timestamps from the last selected cut;
        # the writer is not allowed to invent frames or video timestamps.
        cues=cut.get("transcript_cues",[])
        excerpt="\n".join(f"[{c['start']:.2f}-{c['end']:.2f} seconds] {c['text']}" for c in cues)
        # Bounded source window, not a new claimed quote.
        if len(excerpt)>2600:excerpt=excerpt[:1300]+"\n[excerpt omitted]\n"+excerpt[-1300:]
        anchor={"after_cut":index,"source_url":url,"source_sha256":cut["sha256"],
                "source_start":float(cut["source_start"]),"duration":float(cut["duration"]),
                "requires_editorial_review":True}
        # Chapter changes are candidates at natural cut boundaries, never an
        # interruption or invented dramatic event.
        chapter=math.floor(elapsed/480)>math.floor(last_boundary/480)
        kind="host_exchange" if not any(k=="host_exchange" for k,_ in tasks) else "evidence_exchange"
        goal=("Respond naturally to the just-played candidate evidence. Choose the relevant lens: "
              "human story, police procedure, competing accounts, legal standards, missing evidence, "
              "or community aftermath. Add a specific supported observation or a genuine question; "
              "do not repeat the clip or claim visual facts from machine transcript. "
              "Where appropriate, compare it to another supplied record, then return to the evidence.")
        tasks.append((kind,goal))
        contexts.append({"anchor":anchor,"recording_excerpt":excerpt,"title":row.get("title",""),
                         "chapter_change_candidate":chapter,"evidence_elapsed_seconds":round(elapsed,3)})
        last_boundary=elapsed;group=[]
    pending=0.
    for i,cut in enumerate(cuts,1):
        row=by_path.get(str(Path(cut["path"]).resolve()),{})
        elapsed+=float(cut["duration"]);pending+=float(cut["duration"])
        group.append((i,cut,row))
        next_url=by_path.get(str(Path(cuts[i]["path"]).resolve()),{}).get("url") if i<len(cuts) else None
        if pending>=interval or next_url!=row.get("url") or i==len(cuts):
            emit();pending=0.
    from crushd_runtime_expansion import expansion
    if expand_short and expansion(media)["required"]:
        for kind in ("recognition","law_enforcement_perspective","defense_perspective","legal_analysis","ripple_effect","public_questions"):
            tasks.append((kind,goals[kind]+" Add only a distinct supported beat; request a brief approved-host or labeled explanatory visual when useful."))
            contexts.append(None)
    tasks.append(("closing_resources",goals["closing_resources"]));contexts.append(None)
    return tasks,contexts

def hook_candidates(plan,media,limit=5):
    """Shortlist source-grounded moments for review, not automatic sensational edits."""
    import re
    by_path={str(Path(r["path"]).resolve()):r for r in media}
    candidates=[]
    terms=re.compile(r"\b(?:inconsisten\w*|contradict\w*|denied|changed|statement|recording|evidence|testif\w*|court|question|remember)\b",re.I)
    for index,cut in enumerate(plan.get("selected_cuts",[]),1):
        row=by_path.get(str(Path(cut["path"]).resolve()),{})
        if not row.get("url"):continue
        start=float(cut["source_start"]);end=start+float(cut["duration"])
        cues=[c for c in cut.get("transcript_cues",[]) if start<=float(c["start"])<float(c["end"])<=end]
        for i,cue in enumerate(cues):
            window=[c for c in cues[i:] if float(c["end"])-float(cue["start"])<=30]
            if not window:continue
            a=float(window[0]["start"]);z=float(window[-1]["end"])
            if z-a<8:continue
            text=" ".join(str(c["text"]) for c in window)
            score=len(set(m.group(0).casefold() for m in terms.finditer(text)))+min(2,text.count("?"))
            if score:
                candidates.append({"source_url":row["url"],"source_sha256":cut["sha256"],
                    "cut_index":index,"source_start":a,"source_end":z,"candidate_transcript":text[:1400],
                    "navigation_score":score,"visual_context_rights_review_required":True,
                    "publication_approved":False})
    selected=[]
    for c in sorted(candidates,key=lambda c:-c["navigation_score"]):
        if any(c["source_sha256"]==x["source_sha256"] and c["source_start"]<x["source_end"] and c["source_end"]>x["source_start"] for x in selected):continue
        selected.append(c)
        if len(selected)>=limit:break
    return selected

def anchor_index(anchor,windows):
    """Exact verified identity, no fuzzy timestamp or first-URL fallback."""
    if not isinstance(anchor,dict):return None
    n=anchor.get("after_cut")
    if type(n) is not int or not 1<=n<=len(windows):return None
    w=windows[n-1]
    if any(anchor.get(k)!=w.get(k) or not w.get(k) for k in ("source_url","source_sha256")):return None
    try:
        if any(abs(float(anchor[k])-float(w[k]))>.002 or not math.isfinite(float(anchor[k])) for k in ("source_start","duration")):return None
    except (ValueError,TypeError,KeyError):return None
    return n
