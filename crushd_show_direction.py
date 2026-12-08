"""Structured directing plans for The Other Side. Draft cues are never render clearance."""
from __future__ import annotations

from crushd_production_standards import DIRECTOR_STANDARD

HOSTS = ("karma", "anon", "justice")
EXCHANGE_STAGES = {"host_exchange", "competing_perspectives"}
DIRECTION_PROMPT = (
    "Direct an actual three-host show, not alternating essays. Karma asks pointed human/accountability questions; "
    "Anonymous answers with evidence and investigative context; Justice responds with precise legal distinctions and dry wit. "
    "In host_exchange and competing_perspectives, use at least three conversational turns across all three hosts when supported: "
    "question, direct answer, challenge or qualification. Each response must address the preceding thought. "
    "Do not force every host into every scene. Use brief natural reactions, never jokes at victims' expense. "
    "Separate spoken text from production cues. Add a direction object per scene with "
    'hud_title (short label), hud_text (source-grounded label), focus (specific object or passage to locate), '
    'breakin ("none", "evidence", "host", or "verified_update"), sfx ("none", "glass_tick", "transition", or "update_sting"). '
    'illustration ("none", "silhouette", "courtroom", "corridor", "interview", "records", or "street") only when a cited record supports the setting and actual footage is unavailable; otherwise none. '
    "These are generic illustrative settings, not literal depictions of a person, crime, testimony, or event. Never reconstruct an action from an unverified claim. "
    "These are requests only, not actual clip IDs or timings. Never invent a location, quote, arrow coordinate or update. "
    "Protect uninterrupted evidence audio. Do not use dramatic stings to imply guilt."
)
DIRECTION_PROMPT += " " + DIRECTOR_STANDARD
SFX = {"none", "glass_tick", "transition", "update_sting"}
BREAKINS = {"none", "evidence", "host", "verified_update"}

def direction_for_scene(kind, dialogue, draft, source_urls):
    """Compile stable turn anchors and bounded unverified direction requests."""
    d = draft if isinstance(draft, dict) else {}
    def label(key, limit):
        value = d.get(key)
        return value.strip()[:limit] if isinstance(value, str) else ""
    roles = [turn["speaker"] for turn in dialogue]
    turns = []
    for i, role in enumerate(roles):
        turns.append({"turn": i+1, "speaker": role,
                      "camera": "speaker_closeup" if i == 0 or roles[i-1] != role else "hold_speaker",
                      "responds_to_turn": i if i and roles[i-1] != role else None,
                      "reaction_shot_candidate": roles[i-1] if i and roles[i-1] != role else None,
                      "timing": "resolve_from_measured_voice"})
    issues = []
    if kind in EXCHANGE_STAGES and (set(roles) != set(HOSTS) or len(roles)<3 or any(a==b for a,b in zip(roles,roles[1:]))):
        issues.append("Roundtable exchange needs a genuine response from all three hosts.")
    b = d.get("breakin")
    s = d.get("sfx")
    b = b if isinstance(b,str) and b in BREAKINS else "none"
    s = s if isinstance(s,str) and s in SFX else "none"
    if s == "update_sting" and b != "verified_update":
        s = "none"
    title, body, focus = label("hud_title",60), label("hud_text",140), label("focus",200)
    illustration=d.get("illustration")
    if not isinstance(illustration,str) or illustration not in {"silhouette","courtroom","corridor","interview","records","street"}:
        illustration="none"
    return {"schema_version":1,"status":"draft_unbound","private_only":True,
            "turns":turns,"source_urls":list(source_urls),
            "illustration":{"preset":illustration,"kind":"generic_non_evidentiary","requires_source_review":True},
            "hud":{"style":"clear_glass","title":title,"text":body,"anchor":"after_last_turn",
                   "requires_source_verification":True},
            "pointer":{"target_description":focus,"coordinates":None,"requires_visual_verification":True},
            "breakin":{"kind":b,"anchor":"after_last_turn","asset_id":None,"requires_verified_asset":True},
            "sound":{"kind":s,"anchor":"after_last_turn","asset_id":None,"protect_source_audio":True},
            "captions":{"mode":"measured_voice_and_source_audio","speaker_labels":True},
            "issues":issues}

def episode_direction_audit(scenes):
    roles={turn["speaker"] for scene in scenes for turn in scene.get("dialogue",[])}
    issues=[]
    missing=[r for r in HOSTS if r not in roles]
    if missing:issues.append("Three-host show missing: "+", ".join(missing))
    if not any(s.get("section_type") in EXCHANGE_STAGES and
               set(t["speaker"] for t in s.get("dialogue",[]))==set(HOSTS) and
               not any(a["speaker"]==b["speaker"] for a,b in zip(s["dialogue"],s["dialogue"][1:]))
               for s in scenes):
        issues.append("No qualifying three-host roundtable exchange.")
    for scene in scenes:
        issues.extend(scene.get("direction",{}).get("issues",[]))
    return {"status":"draft_needs_review","hosts_present":sorted(roles),"issues":issues,
            "release_approved":False,"render_cues_bound":False}
