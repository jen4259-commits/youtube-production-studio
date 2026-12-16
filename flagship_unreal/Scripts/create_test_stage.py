"""Run inside Unreal Editor Python. Creates a dedicated test map; no existing map is overwritten."""
import unreal

PATH = "/Game/Flagship/Maps/AutomationTest"
if unreal.EditorAssetLibrary.does_asset_exist(PATH):
    raise RuntimeError("Test map already exists; refusing overwrite")
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if not levels.new_level(PATH):
    raise RuntimeError("Could not create test map")

def spawn(cls, xyz, rotation=(0,0,0)):
    actor = actors.spawn_actor_from_class(cls, unreal.Vector(*xyz), unreal.Rotator(*rotation))
    if not actor:
        raise RuntimeError("Actor creation failed")
    return actor

cube = spawn(unreal.StaticMeshActor, (0,0,100))
mesh = unreal.load_asset("/Engine/BasicShapes/Cube.Cube")
if not mesh:
    raise RuntimeError("Engine cube missing")
cube.static_mesh_component.set_static_mesh(mesh)
cube.set_actor_label("Flagship_Motion_Test")
camera = spawn(unreal.CineCameraActor, (-500,0,180))
camera.set_actor_label("Flagship_Test_Camera")
light = spawn(unreal.PointLight, (-150,100,350))
light.light_component.set_intensity(5000.0)
light.set_actor_label("Flagship_Key")
if not levels.save_current_level():
    raise RuntimeError("Map save failed")
if not unreal.EditorAssetLibrary.does_asset_exist(PATH):
    raise RuntimeError("Saved map not found")
unreal.log("FLAGSHIP_MAP_SAVED: " + PATH)
