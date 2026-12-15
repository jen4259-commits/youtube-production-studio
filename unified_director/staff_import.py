"""Import approved identity bundles without granting operational authority."""
import hashlib,json,re,zipfile
from pathlib import Path
def import_bundle(bundle, roster):
    expected={r["id"]:r for r in roster}
    with zipfile.ZipFile(bundle) as z:
        if len(z.namelist())!=len(set(z.namelist())): raise ValueError("Duplicate archive entries")
        records=json.loads(z.read("staff_identities.json"))
        if len(records)!=len(expected) or {r["id"] for r in records}!=set(expected): raise ValueError("Roster mismatch")
        for r in records:
            base=expected[r["id"]]
            if r["department"]!=base["department"] or r["role"]!=base["role"]: raise ValueError("Role mismatch")
            identity=r["identity"]
            if not identity["name"].strip(): raise ValueError("Missing name")
            portrait=identity["portrait"]
            if not re.fullmatch(r"portraits/"+re.escape(r["id"])+r"\.jpeg",portrait): raise ValueError("Invalid portrait path")
            if hashlib.sha256(z.read(portrait)).hexdigest()!=identity["portrait_sha256"]: raise ValueError("Portrait mismatch")
        return [{**expected[r["id"]],"identity":r["identity"],"status":"IDENTITY_REGISTERED","operational":False,"permissions":[],"tools":[]} for r in records]
