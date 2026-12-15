"""Retrieve a verified package into a fresh working directory."""
import hashlib,json,subprocess,tempfile
from pathlib import Path,PurePosixPath
ROOT="gdrive5tb:JiNXd_Studio_5TB/Tools_And_Enhancements/Digital_Backlot"
def retrieve(asset,workspace):
 if not asset or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for c in asset): raise ValueError("invalid asset")
 remote=ROOT+"/"+asset
 receipt=json.loads(subprocess.check_output(["rclone","cat",remote+"/PACKAGE_RECEIPT.json"]))
 if receipt.get("asset")!=asset or receipt.get("package_checksum_verified") is not True or not receipt.get("files"): raise ValueError("invalid receipt")
 stage=Path(tempfile.mkdtemp(prefix=asset+"-",dir=workspace))
 for item in receipt["files"]:
  rel=PurePosixPath(item["path"])
  if rel.is_absolute() or ".." in rel.parts: raise ValueError("unsafe path")
  dst=stage.joinpath(*rel.parts); dst.parent.mkdir(parents=True,exist_ok=True)
  subprocess.run(["rclone","copyto",remote+"/"+str(rel),str(dst)],check=True)
  with dst.open("rb") as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
  if digest!=item["sha256"] or dst.stat().st_size!=item["bytes"]: raise ValueError("integrity mismatch")
 return {"path":str(stage),"checksum_verified":True,"engine_import_verified":False}
