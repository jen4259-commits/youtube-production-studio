# CrUsH-3D easy navigation preview

This Godot 4.8 SceneTree script layers controls over the approved private V06 Ryan Desk Integration preview pack, without replacing the scene, artwork, or saved desk conversation. It keeps the current arrow and joystick handling. The persistent floor menu accepts clicks outside the elevator and remembers that local destination until the cabin is boarded; it does not teleport players. The existing elevator controller still owns the door animation, carriage movement, and landing interlocks.

Launch with a local verified copy of the approved pack:

    godot --main-pack CrUsH3D-Campus.pck --script /absolute/path/easy_navigation.gd

Isolated smoke test (changes only the test scene in memory):

    godot --headless --resolution 640x440 --main-pack CrUsH3D-Campus.pck --script /absolute/path/easy_navigation.gd -- --campus-ui-qa

The test drives the floor selection, approach and arrival doors, held/reopened threshold, 100 synthetic occupancy markers, and click-to-seat labels. The legacy campus engine may still log pre-existing resource cleanup warnings on exit. This is a local preview only; 100 concurrent remote players, NPC movement, queue authority, and building-wide door automation are not verified. Nodes in the existing player group or explicit lift_door_occupant group can hold the threshold in this instance.
