"""Strict tagged-script subset; produces plans, never fabricated timings or voices."""
from __future__ import annotations
import argparse
import copy
import hashlib
import json
import re
from pathlib import Path

SLUG=r"[A-Za-z0-9_-]{1,100}"
CAST=re.compile(r'CAST_STATE:\s*([A-Z][A-Z0-9_ ]*)\((.*)\)')
FIELD=re.compile(r'(wardrobe|hair|makeup)="('+SLUG+r')"')
CAM=re.compile(r'CAM:\s*('+SLUG+r')\s*\|\s*LENS:\s*(\d+(?:\.\d+)?)mm')
SCENE=re.compile(r'^(?:INT\.|EXT\.|INT/EXT\.)\s+(.+?)\s+-\s+DAY\s+(\d+)\s+-\s+([A-Z][A-Z ]*)$')
SPEAKER=re.compile(r'^([A-Z][A-Z0-9_ ]{0,60})(?:\s+\(([^()]*)\))?$')

def compile_script(text, episode, voice_ids):
    if not re.fullmatch(SLUG,episode) or not isinstance(voice_ids,dict) or not voice_ids:
        raise ValueError("Episode and approved voice mapping required")
    if any(not isinstance(k,str) or not isinstance(v,str) or not v.strip() for k,v in voice_ids.items()):
        raise ValueError("Invalid voice mapping")
    voices={k.replace(" ","_"):v for k,v in voice_ids.items()}
    if len(voices)!=len(voice_ids):
        raise ValueError("Ambiguous cast aliases")
    state,shots={},[]
    scene=0; shot=0; day=None; location=None; time_of_day=None; lighting=None
    speaker=None; emotion=None; camera=None; dialogue=[]
    def flush():
        nonlocal speaker, emotion, camera, dialogue, shot
        if speaker is None:
            return
        if not dialogue or camera is None or lighting is None or speaker not in state:
            raise ValueError("Incomplete shot: dialogue, camera, lighting and cast state required")
        shot+=1
        shots.append({"shot_id":f"{episode}_SC{scene:02d}_SH{shot:02d}",
                      "story_day":f"DAY_{day}","location":location,"time_of_day":time_of_day,
                      "speaker":speaker,"dialogue":" ".join(dialogue),
                      "speech_timing":{"approved_voice_id":voices[speaker],"emotion":emotion,
                                       "status":"AWAITING_VERIFIED_AUDIO","duration_seconds":None},
                      "appearance_overrides":copy.deepcopy(state),"camera":camera,"lighting":lighting})
        speaker=None;emotion=None;camera=None;dialogue=[]
    for number,raw in enumerate(text.splitlines(),1):
        line=raw.strip()
        if not line:
            continue
        if line in ("===","---"):
            flush()
            continue
        m=SCENE.fullmatch(line)
        if m:
            flush()
            scene+=1;shot=0
            location,day,time_of_day=m.groups();lighting=None
            continue
        if scene==0:
            if re.match(r"^(Title|Credit|Draft date|Author):",line,re.I):
                continue
            raise ValueError(f"Expected scene heading at line {number}")
        if line.startswith("[[") and line.endswith("]]"):
            tag=line[2:-2].strip()
            if tag.startswith("LIGHTING:"):
                if speaker is not None: raise ValueError("Lighting must precede dialogue")
                value=tag.split(":",1)[1].strip()
                if not re.fullmatch(SLUG,value): raise ValueError("Invalid lighting")
                lighting=value
            elif (m:=CAST.fullmatch(tag)):
                if speaker is not None: raise ValueError("Cast state must precede dialogue")
                who=m[1].strip().replace(" ","_")
                if who not in voices: raise ValueError("Unknown cast")
                parts=[FIELD.fullmatch(x.strip()) for x in m[2].split(",")]
                if not parts or any(x is None for x in parts): raise ValueError("Invalid appearance fields")
                values=dict(x.groups() for x in parts)
                if len(values)!=len(parts): raise ValueError("Duplicate appearance field")
                merged={**state.get(who,{}),**values}
                if set(merged)!={"wardrobe","hair","makeup"}: raise ValueError("Initial appearance incomplete")
                state[who]=merged
            elif (m:=CAM.fullmatch(tag)):
                if speaker is None or camera is not None or dialogue: raise ValueError("Camera must follow speaker and precede dialogue")
                lens=float(m[2])
                if not 8<=lens<=300: raise ValueError("Lens outside supported range")
                camera={"rig":m[1],"focal_length_mm":lens}
            else:
                raise ValueError(f"Unknown metadata at line {number}")
            continue
        m=SPEAKER.fullmatch(line)
        if m:
            who=m[1].strip().replace(" ","_")
            if who in voices:
                flush();speaker=who;emotion=m[2] or "neutral"
                continue
            if speaker is None: raise ValueError(f"Unknown speaker at line {number}")
        if speaker is None or camera is None or "[[" in line or "]]" in line:
            raise ValueError(f"Unexpected dialogue or metadata at line {number}")
        dialogue.append(line)
    flush()
    if not shots: raise ValueError("No executable shots")
    return {"schema_version":1,"episode":episode,"script_sha256":hashlib.sha256(text.encode()).hexdigest(),
            "status":"PLAN_ONLY","publication_authorized":False,"shots":shots}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("script",type=Path);p.add_argument("--episode",required=True)
    p.add_argument("--voices",type=Path,required=True,help="Explicit approved voice ID map")
    args=p.parse_args()
    print(json.dumps(compile_script(args.script.read_text(encoding="utf-8"),args.episode,json.loads(args.voices.read_text(encoding="utf-8"))),indent=2))
    return 0
if __name__=="__main__":
    raise SystemExit(main())
