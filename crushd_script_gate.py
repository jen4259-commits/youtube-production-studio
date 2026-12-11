"""Pre-narration editorial checkpoint, not a substitute for independent fact-checking.

A review is bound to the exact script and source IDs. No model may approve
its own draft. The gate checks review completeness, not factual truth.
"""
from __future__ import annotations
import hashlib
import json
import re
from pathlib import Path

CHECKS=("claim_support","procedural_posture","material_competing_positions",
        "victim_dignity","no_false_equivalence","source_context",
        "legal_authorities_and_outcomes","current_case_status",
        "law_at_incident_date","current_law_and_precedent","material_changes_and_interpretations")
RISK_PATTERNS={
    "unsupported_endorsement":r"\b(?:the (?:defense|defence|prosecution|police|officers?) (?:is|are|was|were) (?:correct|right|justified|innocent|guilty))\b",
    "possible_police_justification_overclaim":r"\b(?:officers?|police|the deputy|the trooper)\s+(?:(?:really|simply|just|obviously|clearly)\s+)*(?:had no choice|had to|did what (?:they|he|she) had to|were just doing their job|was just doing (?:his|her) job|acted appropriately|acted lawfully|were justified|was justified|used reasonable force)\b",
    "possible_inferred_officer_motive":r"\b(?:officers?|police|the deputy|the trooper)\s+(?:must have (?:feared|believed|thought)|(?:were|was) understandably (?:afraid|scared)|(?:feared|believed|thought) for (?:their|his|her) (?:life|lives|safety))\b",
    "absence_of_evidence_overclaim":r"\b(?:absence of evidence|no evidence|no allegations|no proof|(?:records?|footage|video) (?:do not|does not|don't|doesn't) show)\b",
    "visual_inference":r"\b(?:confirmed|proven|established) by (?:the )?(?:video|footage|recording)\b",
}

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,
                                     separators=(",",":")).encode()).hexdigest()

def build_review(project):
    sources={s["id"]:s["url"] for s in project.sources}
    turns=[]
    for scene in project.scenes:
        for n,turn in enumerate(scene.get("dialogue",[]),1):
            text=turn["text"]
            ids=list(scene.get("source_ids",[]))
            flags=[k for k,v in RISK_PATTERNS.items() if re.search(v,text,re.I)]
            if not ids or any(i not in sources for i in ids):flags.append("missing_source_binding")
            turns.append({"scene_id":scene["id"],"turn":n,"speaker":turn["speaker"],
                          "text":text,"source_ids":ids,"risk_flags":flags,
                          "status":"pending","reviewer_notes":"","support":[]})
    identity={"case":project.case_info.get("case_name"),"episode":project.case_info.get("episode"),
              "sources":sources,"turns":[{k:t[k] for k in ("scene_id","turn","speaker","text","source_ids")} for t in turns]}
    return {"schema_version":1,"script_sha256":digest(identity),"case":identity["case"],
            "episode":identity["episode"],"sources":sources,"turns":turns,
            "checks":{k:{"status":"pending","rationale":"","source_refs":[]} for k in CHECKS},
            "reviewer":"","independent_of_draft":False,"case_status_as_of":"",
            "approved_for_narration":False,"publication_approved":False}

def validate(expected,review):
    if not isinstance(review,dict):return ["Independent script review missing."]
    errors=[]
    if review.get("script_sha256")!=expected["script_sha256"]:
        errors.append("Script or source bindings changed after review.")
    if not review.get("reviewer") or review.get("independent_of_draft") is not True or review.get("approved_for_narration") is not True or not review.get("case_status_as_of"):
        errors.append("Independent editor, dated case-status check and narration approval required.")
    checks=review.get("checks") or {}
    for k in CHECKS:
        item=checks.get(k) or {}
        if item.get("status")!="passed" or not str(item.get("rationale","")).strip() or not item.get("source_refs"):
            errors.append("Unresolved editorial check: "+k)
    rows=review.get("turns") or []
    by_key={(t.get("scene_id"),t.get("turn")):t for t in rows if isinstance(t,dict)}
    if len(by_key)!=len(rows) or len(rows)!=len(expected["turns"]):
        errors.append("Review must cover each exact dialogue turn once.")
    if not expected["turns"]:errors.append("No dialogue to review.")
    for t in expected["turns"]:
        r=by_key.get((t["scene_id"],t["turn"])) or {}
        label=f'{t["scene_id"]} turn {t["turn"]}'
        if any(r.get(k)!=t[k] for k in ("speaker","text","source_ids")) or r.get("status")!="passed" or not str(r.get("reviewer_notes","")).strip():
            errors.append(label+": exact dialogue and independent rationale required.")
        if "missing_source_binding" in t["risk_flags"]:errors.append(label+": missing source binding.")
        support=r.get("support") or []
        if not support or any(not isinstance(s,dict) or s.get("source_id") not in t["source_ids"] or not str(s.get("locator","")).strip() or not str(s.get("excerpt","")).strip() for s in support):
            errors.append(label+": source excerpts and document/time locators required.")
    return errors

def checkpoint(project,work):
    expected=build_review(project)
    path=Path(work)/"script_review_pending.json"
    with path.open("x",encoding="utf-8") as f:json.dump(expected,f,indent=2,ensure_ascii=False)
    approved=project.root/"script_editorial_review.json"
    try:
        review=json.loads(approved.read_text(encoding="utf-8")) if approved.is_file() else None
        errors=validate(expected,review)
    except (OSError,ValueError,TypeError,AttributeError) as exc:
        errors=["Invalid independent script review: "+str(exc)[:200]]
    from studio_engine_bridge import audit_project_pre_tts
    fortune500_audit=audit_project_pre_tts(project,work_dir=work,strict_runtime=False)
    return {"status":"held" if errors else "review_record_complete",
            "review_template":str(path),"script_sha256":expected["script_sha256"],
            "flagged_turns":sum(bool(t["risk_flags"]) for t in expected["turns"]),
            "errors":errors,"publication_approved":False,
            "fact_verification_performed_by_gate":False,
            "fortune500_audit":{
                "status":fortune500_audit["status"],
                "clear_hud_locked":fortune500_audit["clear_hud_locked"],
                "audit_path":fortune500_audit.get("audit_path"),
                "build_receipt_path":fortune500_audit.get("build_receipt_path"),
                "failures":fortune500_audit["retention_lint"]["failures"],
                "warnings":fortune500_audit["retention_lint"]["warnings"],
            }}
