import unreal
import json
registry = unreal.AssetRegistryHelpers.get_asset_registry()
results = []
for data in registry.get_assets_by_path("/Game/Characters", recursive=True):
    asset = data.get_asset()
    if isinstance(asset, unreal.SkeletalMesh):
        skeleton = asset.get_editor_property("skeleton")
        results.append({"mesh": asset.get_path_name(), "skeleton": skeleton.get_path_name() if skeleton else None})
unreal.log("FLAGSHIP_CHARACTER_INVENTORY: " + json.dumps(results))
if not results:
    unreal.log_warning("No skeletal character assets imported")
