"""Private legal desk: exact source excerpts, gap flags and review tasks.
Lexical matches are leads only, never legal findings or factual verification.
"""
from __future__ import annotations
import hashlib
import re
from datetime import datetime,timezone

REQUIREMENTS={
"LI01":("Defense arguments",r"\b(defense counsel|defence counsel|defendant argues|defendant contends|motion to suppress|defense argument|defense brief)\b"),
"LI02":("Prosecution arguments",r"\b(prosecutor|prosecution|state argues|government argues|district attorney|state's response)\b"),
"LI03":("Material competing positions",None),
"LI04":("Presumption and procedural posture",r"\b(presumption of innocence|charged|indictment|acquitted|convicted|civil complaint|plea)\b"),
"LI05":("Constitutional issues and authority",r"\b(constitution|fourth amendment|fifth amendment|sixth amendment|fourteenth amendment|due process|statute|precedent)\b"),
"LI06":("Motions and rulings",r"\b(motion|opposition|granted|denied|ruling|court order|appeal)\b"),
"LI07":("Admissibility",r"\b(admissib\w*|suppression|excluded evidence|admitted into evidence|hearsay)\b"),
"LI08":("Allegations versus findings",r"\b(alleg\w*|testified|argued|court found|jury found|held that|according to)\b"),
"LI09":("Documented attorney conduct",r"\b(counsel|attorney|cross-examination|objection)\b"),
"LI10":("Outcome and current status",r"\b(verdict|sentence|sentencing|appeal|retrial|dismissed|acquitted|judgment)\b"),
"LI11":("Corrections and subsequent changes",r"\b(correction|retraction|amended order|reversed|vacated|remanded)\b"),
"LI12":("Editorial bias and unsupported claims",None),
"LI13":("Legal audience research",None),
"LI14":("Respectful outreach preparation",None),
}
SEGMENTS={"The Defense Desk":("LI01","LI02"),"Burden of Proof":("LI04","LI05"),
"Know Your Rights":("LI05",),"Beyond Reasonable Doubt":("LI07","LI08"),
"Objection Sustained":("LI06","LI07")}
LOADED=re.compile(r"\b(obviously guilty|clearly guilty|born criminal|evil lawyer|crooked lawyer|got away with murder|guilty until proven innocent)\b",re.I)

def audit(project,records):
    allowed={s["url"]:s["id"] for s in project.sources if s.get("url") and s.get("id")}
    checks={}
    for code,(title,pattern) in REQUIREMENTS.items():
        leads=[]
        if pattern:
            for row in records:
                url=row.get("url")
                if url not in allowed:continue
                content=str(row.get("content",""))
                for m in list(re.finditer(pattern,content,re.I))[:2]:
                    a=max(0,m.start()-100);b=min(len(content),m.end()+100)
                    leads.append({"source_id":allowed[url],"url":url,"excerpt":content[a:b],
                                  "excerpt_offsets":[a,b],"retrieved_text_sha256":hashlib.sha256(content.encode()).hexdigest(),
                                  "locator_kind":"retrieved_text_character_offsets_not_document_page",
                                  "reviewed":False})
                    if len(leads)>=8:break
                if len(leads)>=8:break
        checks[code]={"requirement":title,"status":"candidate_leads" if leads else "review_required",
                      "leads":leads,"verified":False}
    scenes=[]
    for scene in project.scenes:
        text=" ".join(t["text"] for t in scene.get("dialogue",[]))
        flags=[]
        ids=scene.get("source_ids",[])
        if not ids or any(i not in allowed.values() for i in ids):flags.append("missing_or_unknown_source")
        if LOADED.search(text):flags.append("potential_loaded_language_requires_context_review")
        scenes.append({"scene_id":scene["id"],"source_ids":ids,"flags":flags,
                       "dialogue_sha256":hashlib.sha256(text.encode()).hexdigest(),
                       "claim_verification":"pending"})
    return {"case":project.case_info.get("case_name"),"checked_at":datetime.now(timezone.utc).isoformat(),
            "checks":checks,"scene_reviews":scenes,
            "segments":{title:{"status":"candidate" if all(checks[k]["leads"] for k in codes) else "insufficient_retrieved_leads",
                               "requirements":list(codes),"approved":False} for title,codes in SEGMENTS.items()},
            "editorial_clearance":False,"case_status_verified":False,"publication_approved":False,
            "limitations":"Lexical triage only. Independent review of claims, original legal authorities, procedural posture and both parties' actual positions remains mandatory."}
