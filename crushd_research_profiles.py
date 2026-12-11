"""Category-aware research routing. Catalog claims are navigation only."""
from pathlib import Path
import re

PROFILES={
 "interrogation":(r"\b(interrogat\w*|recorded interview|false alibi|confession|lie on tape|deception)\b",
  ("interview","surveillance","court_transcript"),("full recorded interview transcript interrogation","original security camera CCTV exhibit","statement discrepancy corroborating evidence suppression ruling")),
 "bodycam":(r"\b(body[ -]?cam(?:era)?|body worn camera|arrest|police misconduct|use of force)\b",
  ("bodycam","surveillance","incident_records","witness_recording"),("body camera activation policy recording audit missing footage","incident report independent investigation")),
 "shooting":(r"\b(shooting|officer involved shooting|deadly force|fatal force)\b",
  ("bodycam","witness_recording","incident_records","emergency_calls"),("official investigation findings use of force review","charging decision medical examiner public report")),
 "traffic_civil_rights":(r"\b(traffic stop|civil rights|search warrant|unlawful search|first amendment|dashcam)\b",
  ("dashcam","bodycam","witness_recording","incident_records"),("stop justification search authority civil complaint court order",)),
 "courtroom":(r"\b(courtroom|judge|trial|self defense|sentencing|judicial misconduct)\b",
  ("court_transcript","interview"),("hearing transcript exhibits motions judicial disciplinary decision",)),
 "forensic":(r"\b(forensic|dna|cold case|wrongful conviction|exoneration|ballistics)\b",
  ("court_transcript","incident_records","interview"),("expert testimony laboratory report chain of custody exculpatory evidence",)),
 "institutional":(r"\b(corruption|cover up|task force|police department|oversight|planted evidence)\b",
  ("incident_records","court_transcript","bodycam"),("audit internal affairs oversight findings administrative records",)),
}
def select_profile(subject,episode="",repo_root=None):
    from diamond_case_inputs import case_match
    root=Path(repo_root or Path(__file__).resolve().parent)
    text=str(subject); heading=""
    if re.fullmatch(r"EP-\d{2,3}",str(episode)):
        p=root/"data"/"episodes"/episode/"episode_blueprint.md"
        if p.is_file() and not p.is_symlink() and p.stat().st_size<=1_000_000:
            raw=p.read_text(encoding="utf-8")
            first=raw.splitlines()[0] if raw.splitlines() else ""
            if case_match(subject,first):
                heading=first
                # Only title and existing contradiction lead inform routing.
                text+=" "+heading+" "+" ".join(l for l in raw.splitlines() if l.startswith("- Video / forensic contradiction claimed by tracker:"))
    profiles=[name for name,(pattern,_,_) in PROFILES.items() if re.search(pattern,text,re.I)]
    lanes=list(dict.fromkeys(l for name in profiles for l in PROFILES[name][1]))
    terms=list(dict.fromkeys(t for name in profiles for t in PROFILES[name][2]))
    return {"profiles":profiles or ["general"],"priority_lanes":lanes,"specialized_queries":terms,
            "catalog_heading":heading,"case_subject":subject,"verified":False,
            "coverage_rule":"Missing evidence type is a research gap, never an automatic rejection. One substantive recording can suffice. Press and edited commentary are context, not primary evidence."}
def ordered_lanes(items,profile):
    priority=profile.get("priority_lanes",[]) if profile else []
    if not priority:return list(items)
    return sorted(items,key=lambda row:priority.index(row[0]) if row[0] in priority else len(priority))
def video_suffixes(suffixes,profile):
    if not profile or not profile.get("priority_lanes"):return list(suffixes)
    keys=("bodycam","dashcam","surveillance","witness_recording","emergency_calls","interview","court_transcript","auditor")
    if len(keys)!=len(suffixes):return list(suffixes)
    # Priority order, not exclusion: other leads remain discoverable.
    return [suffix for _,suffix in ordered_lanes(list(zip(keys,suffixes)),profile)]
