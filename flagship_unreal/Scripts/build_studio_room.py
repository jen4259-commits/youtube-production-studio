import unreal
import json
path="/Game/Flagship/Maps/StudioRoom"
if unreal.EditorAssetLibrary.does_asset_exist(path):
    raise RuntimeError("StudioRoom already exists")
levels=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
if not levels.new_level(path):
    raise RuntimeError("Map creation failed")
def spawn(cls,label,xyz,rot=(0,0,0)):
    a=actors.spawn_actor_from_class(cls,unreal.Vector(*xyz),unreal.Rotator(*rot))
    if not a: raise RuntimeError(label)
    a.set_actor_label(label)
    return a
cube=unreal.load_asset("/Engine/BasicShapes/Cube.Cube")
def block(label,xyz,scale):
    a=spawn(unreal.StaticMeshActor,label,xyz)
    a.static_mesh_component.set_static_mesh(cube)
    a.set_actor_scale3d(unreal.Vector(*scale))
block("Floor",(0,0,-10),(8,6,.2))
block("BackWall",(400,0,150),(.2,6,3))
block("LeftWall",(0,-300,150),(8,.2,3))
block("RightWall",(0,300,150),(8,.2,3))
registry=unreal.AssetRegistryHelpers.get_asset_registry()
registry.scan_paths_synchronous(["/Game/Flagship/Backlot"])
positions={"bar_chair_round_01_1k":(100,-150,0),"chinese_armchair_1k":(150,150,0),"coffee_table_round_01_1k":(0,0,0),"desk_lamp_arm_01_1k":(0,0,50)}
placed=[]
for name,xyz in positions.items():
    meshes=[d.get_asset() for d in registry.get_assets_by_path("/Game/Flagship/Backlot/"+name,recursive=True)]
    meshes=[m for m in meshes if isinstance(m,unreal.StaticMesh)]
    if not meshes: raise RuntimeError("Missing mesh "+name)
    for i,m in enumerate(meshes):
        a=spawn(unreal.StaticMeshActor,name+"_"+str(i),xyz)
        a.static_mesh_component.set_static_mesh(m)
        placed.append(m.get_path_name())
for label,xyz,color in [("BlueKey",(-150,-180,230),(90,150,255)),("PurpleFill",(200,180,230),(180,90,255)),("WhiteFill",(-200,0,250),(255,255,255))]:
    a=spawn(unreal.PointLight,label,xyz)
    a.light_component.set_intensity(5000.0)
    a.light_component.set_light_color(unreal.LinearColor(*(v/255 for v in color),1.0))
spawn(unreal.CineCameraActor,"StudioCamera",(-650,0,160))
if not levels.save_current_level(): raise RuntimeError("Save failed")
if not unreal.EditorAssetLibrary.does_asset_exist(path): raise RuntimeError("Map missing")
unreal.log("FLAGSHIP_STUDIO_ROOM_SAVED: "+json.dumps(placed))
