"""Pinned approved voice reference for Justice; local only, no fallback."""
from pathlib import Path
import json
import hashlib
import os

def hash_file(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def registry():
    return Path(os.environ.get("CRUSH3D_VOICE_REGISTRY", str(Path.home()/"Library/Application Support/CrUsH-3d/voices"))).expanduser()/"justice.json"

def load_justice():
    path=registry()
    if not path.is_file():
        raise ValueError("Justice's refined approved voice is not registered. Do not reuse the old sample.")
    row=json.loads(path.read_text(encoding="utf-8"))
    ref=Path(row["reference"]).expanduser()
    text=row["reference_text"]
    if row.get("approved") is not True or not isinstance(text,str) or not text.strip():
        raise ValueError("Justice reference and exact transcript approval required.")
    if not ref.is_file() or hash_file(ref)!=row["reference_sha256"]:
        raise ValueError("Justice approved reference is missing or changed.")
    identity=hashlib.sha256((row["reference_sha256"]+"\n"+text).encode()).hexdigest()
    return ref,text,identity

def register(reference,transcript,*,approved=False):
    ref=Path(reference).expanduser().resolve(strict=True)
    text=Path(transcript).expanduser().read_text(encoding="utf-8").strip()
    if not approved or not text or ref.suffix.lower()!=".wav":
        raise ValueError("Exact spoken reference transcript and explicit approval required.")
    p=registry();p.parent.mkdir(parents=True,exist_ok=True)
    row={"reference":str(ref),"reference_text":text,"reference_sha256":hash_file(ref),"approved":True}
    with p.open("x",encoding="utf-8") as f:json.dump(row,f,indent=2)
    return {"registered":True,"role":"justice","reference_sha256":row["reference_sha256"]}

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference");p.add_argument("transcript")
    p.add_argument("--approved",action="store_true",required=True)
    a=p.parse_args()
    print(json.dumps(register(a.reference,a.transcript,approved=a.approved),indent=2))

# Approved master library: one exact reference and transcript per host.
def load_role(role):
    if role not in {"karma","anon","justice"}:
        raise ValueError("Unknown host role")
    p=registry().with_name(role+".json")
    row=json.loads(p.read_text(encoding="utf-8"))
    ref=Path(row["reference"]).expanduser()
    text=row["reference_text"]
    if row.get("approved") is not True or not isinstance(text,str) or not text.strip():
        raise ValueError("Approved reference and exact transcript required: "+role)
    if not ref.is_file() or hash_file(ref)!=row["reference_sha256"]:
        raise ValueError("Approved reference missing or changed: "+role)
    ident=hashlib.sha256((row["reference_sha256"]+"\n"+text).encode()).hexdigest()
    return ref,text,ident
