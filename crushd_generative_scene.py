"""Prepare provider-independent, private generative scene jobs; no uploads or spending."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from uuid import uuid4
from crushd_wardrobe import choose, verify_set, digest
from crushd_host_animation import measure

ROLES=("karma","anon","justice")
def scene_job(episode, role, audio, direction):
    if role not in ROLES: raise ValueError("Unknown cast member.")
    wardrobe=choose(episode)
    row=wardrobe.get("selected_set")
    if not row: raise ValueError("Approved references required.")
    verify_set(row)
    audio=Path(audio).expanduser().resolve()
    info=measure(audio)
    if not info["audio"] or info["duration"]>30: raise ValueError("Expected speech part up to 30 seconds.")
    if not direction.strip(): raise ValueError("Acting direction required.")
    refs={k:dict(row["assets"][k]) for k in ("wide",role)}
    for ref in refs.values():
        if Path(ref["path"]).suffix.lower() not in {".png",".jpg",".jpeg",".webp"}:
            raise ValueError("Expected still image reference.")
    return {
        "schema_version":1,"job_id":uuid4().hex,"episode":wardrobe["episode"],
        "kind":"reference_conditioned_new_video","speaker":role,"wardrobe":row["id"],
        "references":refs,"speech":{"path":str(audio),"sha256":digest(audio),"duration":info["duration"]},
        "direction":direction.strip(),
        "prompt":(
            f"Generate a completely new photorealistic television performance, not a warped still photograph. "
            f"Use the {role} reference for identity, wardrobe, hair and accessories; the wide reference for the studio. "
            "Preserve the exact established character and set. Create believable full upper-body acting, "
            "subtle natural gestures, blinking, breathing and emotionally appropriate expression. "
            "Use the supplied speech recording as the intended exact dialogue and timing; no additional dialogue. "
            "Maintain the existing camera and lighting continuity. No text, extra people or music. "
            "16:9 cinematic medium close-up. " + direction.strip()
        ),
        "output_requirements":{"ratio":"16:9","target_resolution":"1080p",
            "speech_preservation_required":True,"identity_review_required":True,
            "natural_motion_review_required":True,"technical_review_required":True},
        "provider":None,"status":"prepared_not_submitted","authorized_spend":0,
        "external_upload_authorized":False,"publication_approved":False,
        "fallback":"private_evidence_with_voiceover_no_fake_speaking_visual"
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--episode",default="EP-01")
    p.add_argument("--role",choices=ROLES,required=True)
    p.add_argument("--audio",required=True)
    p.add_argument("--direction",default="Engage the viewer with a restrained, confident delivery and natural hand movement.")
    a=p.parse_args()
    job=scene_job(a.episode,a.role,a.audio,a.direction)
    root=Path.home()/"Library/Application Support/CrUsH-3d/scene_jobs"
    root.mkdir(parents=True,exist_ok=True)
    path=root/(job["job_id"]+".json")
    with path.open("x",encoding="utf-8") as f: json.dump(job,f,indent=2)
    print(path)
    print(job["prompt"])
    print("Prepared only. No external upload, generation, or credits used.")
if __name__=="__main__":main()
