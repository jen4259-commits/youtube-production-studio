import hashlib
import json
from pathlib import Path
from unified_director.media_validation import validate_media

def fingerprint(inputs, settings, revision):
    if not revision or not inputs:
        raise ValueError("Missing provenance")
    hashes={}
    for name,path in sorted(inputs.items()):
        p=Path(path)
        if p.is_symlink() or not p.is_file():
            raise ValueError("Invalid input")
        with p.open("rb") as f:
            hashes[name]=hashlib.file_digest(f,"sha256").hexdigest()
    payload=json.dumps({"inputs":hashes,"settings":settings,"revision":revision},sort_keys=True,allow_nan=False,separators=(",",":"))
    return hashlib.sha256(payload.encode()).hexdigest()

def reusable(path, receipt, expected_key):
    if receipt.get("key")!=expected_key or receipt.get("approved") is not True:
        return False
    p=Path(path)
    if p.is_symlink() or not p.is_file():
        return False
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()==receipt.get("sha256")
