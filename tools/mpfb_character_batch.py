"""Run using the MPFB MCP virtualenv while Blender bridge is listening.
Input: JSON array of explicitly approved character specifications.
Prototype exports only; never certifies production readiness.
"""
import argparse
import hashlib
import json
from pathlib import Path

def run(spec, send):
    def call(command, params, flag):
        response = send(command, params=params)
        result = response.get("result", {})
        if response.get("status") != "ok" or result.get(flag) is not True:
            raise RuntimeError(f"{command}: {response}")
        return result
    name = spec["name"]
    body = call("create_human", {"macro_detail_dict": spec["macro_detail_dict"], "scale": 0.1}, "performed")
    subject = body.get("object_name") or body.get("basemesh_name") or body.get("name")
    if not subject:
        raise RuntimeError(f"Cannot resolve created body: {body}")
    rig = call("add_rig", {"name": subject, "identifier": "rigify.human", "import_weights": True}, "performed")
    for asset in spec["assets"]:
        call("add_asset", {"name": subject, "fragment": asset["fragment"], "object_type": asset["object_type"]}, "performed")
    call("set_skin", {"name": subject, "fragment": spec["skin"], "skin_type": "GAMEENGINE"}, "applied")
    generated = call("generate_rigify_rig", {"name": subject, "generated_rig_name": name+"_Rig", "meta_rig_action":"hide"}, "generated")
    export = call("export_character", {"name":generated["rig_object_name"], "export_name":name, "format":"gltf", "target_engine":"godot", "overwrite":False}, "exported")
    path = Path(export["path"])
    if not path.is_file() or path.stat().st_size != export["size_bytes"]:
        raise RuntimeError("Export file missing or size mismatch")
    with path.open("rb") as f:
        if f.read(4) != b"glTF":
            raise RuntimeError("Invalid GLB magic")
    with path.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    return {"name":name,"path":str(path),"sha256":digest,"bytes":path.stat().st_size,"status":"PROTOTYPE_ONLY","production_ready":False,"pending":["Godot import","visual QA","visemes","animation","identity approval"]}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("spec",type=Path)
    parser.add_argument("receipts",type=Path)
    args=parser.parse_args()
    from mpfbmcp import backend
    specs=json.loads(args.spec.read_text())
    if not isinstance(specs,list) or not specs:
        raise ValueError("Expected nonempty approved specification list")
    names=[s["name"] for s in specs]
    if len(set(names)) != len(names):
        raise ValueError("Duplicate names")
    with args.receipts.open("x") as receipts:
        for spec in specs:
            try:
                receipt=run(spec,backend.send)
            except Exception as exc:
                receipts.write(json.dumps({"name":spec["name"],"status":"BLOCKED","error":str(exc)})+"\n")
                receipts.flush()
                raise
            receipts.write(json.dumps(receipt)+"\n")
            receipts.flush()

if __name__=="__main__":
    main()
