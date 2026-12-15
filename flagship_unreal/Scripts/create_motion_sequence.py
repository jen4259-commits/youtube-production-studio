"""Unreal Editor Python: create a five-second motion sequence in the test map."""
import unreal

folder = "/Game/Flagship/Sequences"
name = "MotionTest"
path = folder + "/" + name
if unreal.EditorAssetLibrary.does_asset_exist(path):
    raise RuntimeError("Sequence exists; refusing overwrite")
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
if not levels.load_level("/Game/Flagship/Maps/AutomationTest"):
    raise RuntimeError("Test map unavailable")
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
by_label = {a.get_actor_label(): a for a in actors.get_all_level_actors()}
cube = by_label["Flagship_Motion_Test"]
camera = by_label["Flagship_Test_Camera"]
seq = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
    name, folder, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
if not seq:
    raise RuntimeError("Sequence creation failed")
seq.set_display_rate(unreal.FrameRate(24, 1))
seq.set_playback_start(0)
seq.set_playback_end(120)

def animate(actor, keys):
    binding = seq.add_possessable(actor)
    track = binding.add_track(unreal.MovieScene3DTransformTrack)
    section = track.add_section()
    section.set_range(0, 120)
    channels = section.get_all_channels()
    if len(channels) < 3:
        raise RuntimeError("Missing transform channels")
    for frame, xyz in keys:
        for channel, value in zip(channels[:3], xyz):
            channel.add_key(unreal.FrameNumber(frame), float(value))
    return binding

animate(cube, [(0,(0,0,100)), (60,(0,150,150)), (119,(0,0,100))])
cam = animate(camera, [(0,(-500,0,180)), (119,(-650,0,180))])
cut = seq.add_track(unreal.MovieSceneCameraCutTrack).add_section()
cut.set_range(0,120)
binding_id = unreal.MovieSceneObjectBindingID()
binding_id.set_editor_property("guid", cam.get_id())
cut.set_camera_binding_id(binding_id)
if not unreal.EditorAssetLibrary.save_loaded_asset(seq):
    raise RuntimeError("Sequence save failed")
unreal.log("FLAGSHIP_SEQUENCE_SAVED: " + path)
