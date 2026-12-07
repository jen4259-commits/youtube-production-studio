"""CrUsH-3d wardrobe continuity. Select only owner-approved, checksum-pinned cast sets.

Selects references, not generated clothing or verified animated footage.
No network calls, paid services, or modification of original host assets.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
from pathlib import Path
from uuid import uuid4

ANGLES=("wide","karma","anon","justice")
SUFFIXES={".png",".jpg",".jpeg",".webp",".mp4",".mov",".m4v",".mkv"}
LOOKS={
    "01_signature": {"karma":"Signature black studio outfit; preserve approved jewelry and tattoo visibility.",
                     "anon":"Signature dark studio outfit; preserve approved accessories.",
                     "justice":"Tailored black attorney outfit; preserve signature jewelry."},
    "02_midnight": {"karma":"Midnight-blue fitted jacket over black top.",
                    "anon":"Charcoal collared shirt with dark jacket.",
                    "justice":"Deep navy tailored blazer over black blouse."},
    "03_amethyst": {"karma":"Muted plum jacket with black base layer.",
                    "anon":"Black overshirt with charcoal base layer.",
                    "justice":"Deep aubergine blazer with understated black blouse."},
    "04_platinum": {"karma":"Black jacket with subtle silver details.",
                    "anon":"Slate-gray button-up under black jacket.",
                    "justice":"Charcoal tailored blazer and ivory blouse."},
}
IDENTITY_RULES=("Preserve exact approved faces, skin tone, body proportions, tattoos and signature accessories. "
                "Karma and Justice may wear their existing hair up or down; preserve color, texture, length and hairline. "
                "Anonymous keeps his established shaved-head appearance. No complete hairstyle or identity changes. "
                "Keep the same studio, lighting palette and character voices. "
                "Maintain matching outfits and hair arrangement across every camera angle and scene in one episode. "
                "Never label a generated still or silent clip as synchronized speaking footage.")
def digest(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def registry_path():
    return Path.home()/"Library/Application Support/CrUsH-3d/wardrobe.json"

def episode_number(episode):
    m=re.fullmatch(r"(?:EP[-_ ]?)?0*([1-9][0-9]*)",str(episode).strip(),re.I)
    if not m:raise ValueError("Expected explicit episode number.")
    return int(m.group(1))

def load_registry(path=None):
    path=Path(path) if path is not None else registry_path()
    if not path.exists():return []
    data=json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema_version")!=1 or not isinstance(data.get("sets"),list):
        raise ValueError("Invalid wardrobe registry.")
    ids=set()
    for row in data["sets"]:
        if row["id"] not in LOOKS or row["id"] in ids or row.get("owner_approved") is not True:
            raise ValueError("Duplicate, unrecognized or unapproved wardrobe set.")
        ids.add(row["id"])
    return data["sets"]

def verify_set(row):
    if set(row.get("assets",{}))!=set(ANGLES):
        raise ValueError("All four matching camera references are required.")
    if row.get("owner_approved") is not True or row.get("id") not in LOOKS:
        raise ValueError("Unapproved wardrobe reference set.")
    for angle,asset in row["assets"].items():
        p=Path(asset["path"])
        if not p.is_file() or p.suffix.lower() not in SUFFIXES or digest(p)!=asset["sha256"]:
            raise ValueError("Wardrobe reference missing or changed: "+angle)
    return row

def choose(episode, path=None):
    n=episode_number(episode)
    rows=sorted(load_registry(path),key=lambda r:r["id"])
    if not rows:
        return {"episode":n,"status":"awaiting_approved_wardrobe_assets",
                "selected_set":None,"proposed_look":list(LOOKS)[(n-1)%len(LOOKS)],
                "identity_rules":IDENTITY_RULES,"private_only":True}
    selected=verify_set(rows[(n-1)%len(rows)])
    return {"episode":n,"status":"approved_references_selected","selected_set":selected,
            "identity_rules":IDENTITY_RULES,"private_only":True}

def pin_for_episode(case_info, episode, path=None):
    """Preserve existing episode choice; never silently rotate a resumed edit."""
    old=case_info.get("wardrobe")
    if old is not None:
        if old["episode"]!=episode_number(episode):
            raise ValueError("Saved wardrobe belongs to a different episode.")
        if old.get("selected_set") is not None:
            verify_set(old["selected_set"])
            return old
        # A pending plan may acquire its first approved references.
    result=choose(episode,path)
    case_info["wardrobe"]=result
    return result

def register(look_id, assets, *, karma_hair, justice_hair, approved=False, path=None):
    if not approved:raise ValueError("Review all angles for identity and outfit continuity before approval.")
    if karma_hair not in {"up","down"} or justice_hair not in {"up","down"}:
        raise ValueError("Hair must be up or down, with established color, texture and length.")
    if look_id not in LOOKS or set(assets)!=set(ANGLES):
        raise ValueError("Select a defined look and all four camera references.")
    path=Path(path) if path is not None else registry_path()
    rows=load_registry(path)
    if any(r["id"]==look_id for r in rows):
        raise FileExistsError("Wardrobe set already registered; original approval preserved.")
    refs={}
    for angle,raw in assets.items():
        p=Path(raw).expanduser().resolve()
        if not p.is_file() or p.suffix.lower() not in SUFFIXES:
            raise ValueError("Invalid reference for "+angle)
        refs[angle]={"path":str(p),"sha256":digest(p)}
    if len({r["sha256"] for r in refs.values()})!=len(ANGLES):
        raise ValueError("Provide distinct wide and individual camera references.")
    row={"id":look_id,"owner_approved":True,"styles":LOOKS[look_id],"assets":refs,
         "hair":{"karma":karma_hair,"justice":justice_hair,"anon":"shaved"},
         "approval_scope":"visual reference only; not speaking-footage clearance"}
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(path.name+"."+uuid4().hex+".pending")
    tmp.write_text(json.dumps({"schema_version":1,"sets":rows+[row]},indent=2),encoding="utf-8")
    tmp.chmod(0o600)
    tmp.replace(path)
    return row

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("looks")
    q=sub.add_parser("select");q.add_argument("episode")
    q=sub.add_parser("register");q.add_argument("look",choices=LOOKS)
    for angle in ANGLES:q.add_argument("--"+angle,required=True)
    q.add_argument("--karma-hair",choices=["up","down"],required=True)
    q.add_argument("--justice-hair",choices=["up","down"],required=True)
    q.add_argument("--approved",action="store_true")
    a=p.parse_args()
    if a.cmd=="looks":result={"identity_rules":IDENTITY_RULES,"looks":LOOKS}
    elif a.cmd=="select":result=choose(a.episode)
    else:result=register(a.look,{k:getattr(a,k) for k in ANGLES},karma_hair=a.karma_hair,justice_hair=a.justice_hair,approved=a.approved)
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
