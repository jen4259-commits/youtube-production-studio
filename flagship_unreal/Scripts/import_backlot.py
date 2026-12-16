import os
import glob
import unreal
import json

source = os.environ["JINXD_FBX_DIR"]
files = sorted(glob.glob(os.path.join(source, "*.fbx")))
if len(files) != 4:
    raise RuntimeError("Expected four furniture FBX files")
root = "/Game/Flagship/Backlot"
if unreal.EditorAssetLibrary.does_directory_exist(root):
    raise RuntimeError("Backlot already exists; refusing overwrite")
results = []
for file in files:
    name = os.path.splitext(os.path.basename(file))[0]
    options = unreal.FbxImportUI()
    options.set_editor_property("import_as_skeletal", False)
    options.set_editor_property("import_mesh", True)
    options.set_editor_property("import_materials", True)
    options.set_editor_property("import_textures", True)
    options.static_mesh_import_data.set_editor_property("combine_meshes", True)
    task = unreal.AssetImportTask()
    for k,v in {"filename":file,"destination_path":root+"/"+name,"automated":True,"replace_existing":False,"save":True,"options":options}.items():
        task.set_editor_property(k,v)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    meshes = []
    for path in task.imported_object_paths:
        asset = unreal.load_asset(path)
        if isinstance(asset, unreal.StaticMesh):
            if not unreal.EditorAssetLibrary.save_loaded_asset(asset):
                raise RuntimeError("Mesh save failed")
            meshes.append(path)
    if not meshes:
        raise RuntimeError("No static mesh imported: "+name)
    results.append({"source":name,"meshes":meshes})
unreal.log("FLAGSHIP_BACKLOT_IMPORTED: "+json.dumps(results))
