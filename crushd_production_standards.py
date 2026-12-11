"""Versioned house standards. Automated checks are advisory, not editorial clearance."""
from __future__ import annotations
import json,re
from pathlib import Path
from datetime import datetime,timezone

STANDARDS={
"operations":"Local-first, free tools, no duplicate jobs, preserve originals, caches and approved assets; enforce storage reserve.",
"research":"Match case, incident, jurisdiction and current status; prioritize original records and recordings; verify provenance and rights.",
"trend_radar":"Dated trend signals and duplicate-case check; no invented metrics.",
"evidence":"Original footage/audio and timecoded sources; distinguish allegations, arguments, testimony and findings; no repeated clips as padding.",
"writing":"28–32 second hook, meaningful new sourced beats, concise evidence bridges, no repeated facts or filler; Finished episodes require at least 30 minutes. Under 10 minutes of distinct raw footage or under 30 minutes of measured episode runtime triggers further source acquisition, roundtable and short CrUsH-3d explanatory scenes, respecting assigned cast. If insufficient substantive material, keep a private incomplete cut or propose complementary stories; never pad.",
"victim_story":"Investigate the person beyond the incident: documented life, relationships, interests, community, family impact and aftermath. Use only appropriate public, source-linked material; respect privacy, consent and dignity. Do not speculate or make tragedy an engagement device. If unavailable, state the limitation.",
"ripple_effect":"Examine documented consequences for affected people, victims and their families, accused people or officers and their families, colleagues and communities, when relevant. Do not assign collective blame or equate unequal harms. Respect private individuals, minors, consent and dignity; never seek private contact details, identify uninvolved relatives unnecessarily, infer emotions or invent consequences. Include missing perspectives as limitations, not fabricated balance.",
"roundtable":"Karma asks the audience's hard questions and constructive actions. Anon is a fictional retired officer who supports the badge and ethical policing, retired after witnessing too much misconduct, and explains both good police work and documented failures, actual conduct, policy and alternatives. Justice is a fictional defense attorney who defends the law and due process, not necessarily the client's conduct; she examines actual defense and prosecution positions, wrongful convictions and rights, including accused officers. Fictional editorial hosts; no predetermined conclusions.",
"legal_freshness":"Before narration and again immediately before release, independently check jurisdiction-specific law at the incident date and currently effective law, statutory amendments and effective dates, controlling precedent and subsequent treatment, procedural rules and material policy changes. Record search date, authoritative citations, limits, and affected dialogue. Distinguish binding law, persuasive authority, disputed interpretations and public opinion. Never infer unchanged law from unchanged case pages or failed searches.",
"legal":"All fourteen legal-desk categories and five recurring segments when applicable and supported; respect victims, public defenders and constitutional due process. A court case, charge, verdict or sentence is not a coverage prerequisite.",
"conclusion":"Every episode needs a meaningful evidence-grounded conclusion, not necessarily adjudication. Distinguish documented court outcomes, administrative decisions, non-prosecution decisions, unresolved status and unavailable records. State what was checked and as of when; absence of a retrieved record is not proof of no action. Clearly distinguish host opinion from factual or legal findings.",
"editorial":"Independent source-linked review of exact script; check fairness, case status, continuity and progression; no self-approval.",
"retention":"Earn attention with an accurate opening promise, early substantive evidence, genuine questions and evidence-grounded answers, purposeful visual variation and clear conclusions. Review actual first 30 seconds and measured edit-map analytics; never invent performance numbers or manipulate evidence for attention.",
"direction":"Natural responsive dialogue, interrupted by evidence only where useful; cinematic opening, reaction shots, clear-glass HUDs, purposeful transitions; not a slideshow.",
"visual_effects":"Original footage first; rights-reviewed B-roll, labeled generic illustrations, Blender and FFmpeg where available. CrUsH-3d approved cast animation; no invented testimony or specific incident actions.",
"sound":"Exact approved host voices, protect evidence audio, verify loudness and lip sync; no music implying guilt.",
"captions":"Burned captions and separate SRT; sample decoded visibility, check wording, timing and readability.",
"assembly_qc":"Actual measured media, complete edit, full decode and caption validation; target 1080p delivery, preview is not delivery certification.",
"marketing":"Truthful case-specific titles, non-graphic thumbnails, supported metadata, chapters, captions and source notes; respectful subscribe and comment invitations; constructive case-specific viewer action; direct viewers only to verified approved public tracker or source pages, never private workspace links. No unsupported claims or invented URLs.",
"distribution":"Private review only until independent editorial, rights and publication approval.",
"sales_accounting":"Actual cost receipts, sponsor disclosures, explicit spending approval; no invented revenue or outreach."
}
WRITER_STANDARD=(
    "Karma voices the hard audience questions: what happened, why a documented decision occurred, what accountability options exist, and what constructive lawful action viewers can take. "
    "Do not presume anyone got away with misconduct; ask what the actual record establishes. A court case or legal disposition is not required. Close with documented status, unanswered questions, accountability implications and clearly identified editorial opinion when appropriate; distinguish unknown from a verified absence of action. "
    "Anon is a fictional retired officer who supports the badge and ethical policing; his fictional reason for retirement is having witnessed too much misconduct. Represent the full policing perspective, recognizing sound work and legitimate challenges where supported, and exposing documented failures. Never invent personal experience of the featured case, presume misconduct, or excuse it. Examine actual evidence, policy and lawful alternatives. "
    "Justice is a fictional defense attorney: she defends the law and everyone's right to representation, not necessarily the client's conduct. Apply due process even to accused officers, distinguish advocacy from endorsement, recognize the prosecution's strongest documented position, and never invent client relationships or private legal advice. "
    "Let hosts respond, qualify, disagree and ask genuine follow-ups rather than narrate disconnected essays. Examine the ripple effect on all affected families and communities, including uninvolved loved ones of accused people or officers, only from appropriate public evidence. Do not assign collective blame, imply equal harms, speculate about feelings or expose private details. Integrate these perspectives naturally where supported. "
    "Use a 28–32 second opening hook with specific sourced stakes and an evidence lead. Treat victims as people, not plot devices: investigate their documented life, interests, relationships, community, family impact and aftermath across the story, where appropriate public records support it. Never invent personal details or expose private information. "
    "Close with a verified, constructive, non-harassing action, such as reviewing official records or established public oversight processes. Include a natural invitation to subscribe and suggest the next case in the comments. Mention a public evidence tracker only when an approved public destination is supplied; do not promise access to a private tracker. "
    "Distinguish law applicable on the incident date from current law, including jurisdiction, amendments, effective dates, controlling precedent and later treatment. Do not present a disputed interpretation or public perception as binding law. Flag any uncertain authority for independent review. "
    "Do not invent contact details or direct viewers to target individuals. Reference earlier episodes only when their facts and relevance are independently established."
)
DIRECTOR_STANDARD=(
    "Plan a cinematic documentary, not a slide show. Use clear-glass source labels, brief purposeful graphics, natural reaction shots and restrained motion. "
    "Keep approved opening and host identities intact. Never substitute illustration for original evidence; label illustrative settings on-screen. "
    "Protect evidence audio and caption readability. Do not make up a camera position, quote, reenactment action or effect that is not supported."
)
def audit(project,work):
    scenes=project.scenes
    from crushd_show_direction import episode_direction_audit
    from staged_documentary import repeated_sentence_keys,scene_similarity,estimate_seconds
    checks=[];seen=set();prior=[]
    for scene in scenes:
        dialogue=scene.get("dialogue",[])
        duplicate,seen=repeated_sentence_keys(dialogue,seen)
        body=" ".join(t["text"] for t in dialogue)
        if duplicate or scene_similarity(body,prior):
            checks.append({"check":"dialogue_continuity","scene":scene.get("id"),"status":"review_required"})
        prior.append(body)
    roles=episode_direction_audit(scenes)
    checks.extend({"check":"roundtable","status":"review_required","detail":x} for x in roles["issues"])
    hook=next((s for s in scenes if s.get("section_type")=="why_watch_hook"),None)
    sec=estimate_seconds(hook.get("dialogue",[])) if hook else 0
    checks.append({"check":"hook_estimate","seconds":sec,"status":"candidate_pass" if 28<=sec<=32 else "review_required"})
    for section in ("recognition","public_questions","closing_resources"):
        checks.append({"check":section,"status":"candidate_present" if any(s.get("section_type")==section for s in scenes) else "review_required"})
    result={"checked_at":datetime.now(timezone.utc).isoformat(),"standards":STANDARDS,"checks":checks,
            "scope":"automated draft triage only","publication_approved":False,"editorial_clearance":False}
    path=Path(work)/"department_standards_audit.json"
    with path.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2)
    return {"path":str(path),"review_items":sum(x["status"]=="review_required" for x in checks),"publication_approved":False}
