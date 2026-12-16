"""Import an explicitly selected FBX into a fresh Unreal character namespace."""
import os
import re
import hashlib
import unreal

source = os.environ["JINXD_CHARACTER_FBX"]
expected = os.environ["JINXD_CHARACTER_SHA256"].lower()
name = os.environ["JINXD_CHARACTER_ID"]
if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", name):
    raise RuntimeError("Invalid character ID")
if not os.path.isfile(source) or not source.lower().endswith(".fbx"):
    raise RuntimeError("Missing FBX")
with open(source, "rb") as stream:
    actual = hashlib.file_digest(stream, "sha256").hexdigest()
if actual != expected:
    raise RuntimeError("Character checksum mismatch")
destination = "/Game/Characters/" + name
if unreal.EditorAssetLibrary.does_directory_exist(destination):
    raise RuntimeError("Character namespace exists")
options = unreal.FbxImportUI()
options.set_editor_property("import_mesh", True)
options.set_editor_property("import_as_skeletal", True)
options.set_editor_property("import_animations", False)
options.skeletal_mesh_import_data.set_editor_property("import_morph_targets", True)
task = unreal.AssetImportTask()
for key, value in {"filename":source,"destination_path":destination,"automated":True,"replace_existing":False,"save":True,"options":options}.items():
    task.set_editor_property(key,value)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
meshes = []
for path in task.imported_object_paths:
    asset = unreal.load_asset(path)
    if isinstance(asset, unreal.SkeletalMesh) and asset.get_editor_property("skeleton"):
        meshes.append(path)
if not meshes:
    raise RuntimeError("No skeletal mesh with skeleton imported")
unreal.log("FLAGSHIP_CHARACTER_IMPORT: " + str(meshes))
