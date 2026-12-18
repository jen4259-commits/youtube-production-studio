extends SceneTree
## Private campus usability overlay. Loads approved campus pack unchanged.
const NAMES := ["Lobby", "Research & Editorial", "Animation & Voice", "Gaming & Color", "Engineering & Render", "Central Command", "JenX Observatory"]
const ACTIVE := ["moving", "doors_opening", "doors_closing"]
var campus: Node
var hq: Node
var lift: Node3D
var player: CharacterBody3D
var chooser: OptionButton
var note: Label
var choice := -1
var seen_landing := -1
var qa := false
var retry := 0.0
var idle_open := 0.0

func _initialize() -> void:
	call_deferred("_start")

func _start() -> void:
	var path: String = ProjectSettings.get_setting("application/run/main_scene", "")
	if path.is_empty() or change_scene_to_file(path) != OK:
		push_error("Campus preview could not load")
		quit(2)
		return
	await scene_changed
	campus = current_scene
	hq = campus.get_node_or_null("HQ")
	if not is_instance_valid(hq) or not campus.has_method("nearby_landing") or not campus.has_method("request_floor"):
		push_error("Unsupported campus pack; use the preserved original preview.")
		quit(3)
		return
	lift = hq.get("lift")
	player = hq.get("player")
	if not is_instance_valid(lift) or not is_instance_valid(player):
		push_error("Campus elevator or player is missing")
		quit(4)
		return
	if "--campus-ui-qa" in OS.get_cmdline_user_args():
		root.size = Vector2i(640, 440)
	_install()
	if "--campus-ui-qa" in OS.get_cmdline_user_args():
		qa = true
		await process_frame
		qa = false
		await _test()

func _install() -> void:
	var legacy: Button = campus.get("open_button")
	if is_instance_valid(legacy):
		legacy.hide()
		for c in legacy.get_parent().get_children():
			if c is Button and c.text == "Elevator destinations":
				c.hide()
	var previous: Array = campus.get("destination_buttons")
	if not previous.is_empty():
		(previous[0].get_parent() as Control).hide()
	var layer := CanvasLayer.new()
	layer.layer = 15
	campus.add_child(layer)
	var strip := VBoxContainer.new()
	strip.name = "PersistentFloorChooser"
	strip.mouse_filter = Control.MOUSE_FILTER_PASS
	var hud := Control.new()
	hud.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layer.add_child(hud)
	hud.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	hud.add_child(strip)
	strip.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT)
	strip.offset_right = -16
	strip.offset_left = -326
	strip.offset_top = 18
	chooser = OptionButton.new()
	chooser.name = "FloorChooser"
	chooser.custom_minimum_size = Vector2(250, 46)
	chooser.add_theme_font_size_override("font_size", 19)
	chooser.add_item("Choose a floor", -1)
	for floor in range(NAMES.size()):
		chooser.add_item("%d  %s" % [floor, NAMES[floor]], floor)
	chooser.item_selected.connect(_picked)
	strip.add_child(chooser)
	note = Label.new()
	note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	note.custom_minimum_size = Vector2(250, 0)
	note.add_theme_color_override("font_shadow_color", Color.BLACK)
	note.add_theme_constant_override("shadow_offset_x", 1)
	note.add_theme_constant_override("shadow_offset_y", 2)
	note.mouse_filter = Control.MOUSE_FILTER_IGNORE
	strip.add_child(note)
	process_frame.connect(_refresh_chair_labels)
	physics_frame.connect(_drive_access)

func _picked(index: int) -> void:
	chooser.select(0)
	if index < 1 or index > NAMES.size():
		return
	choice = index - 1
	retry = 0.0

func _refresh_chair_labels() -> void:
	if not is_instance_valid(campus):
		return
	var chair: Button = campus.get("chair_button")
	if is_instance_valid(chair):
		var title := "Stand up" if bool(campus.get("seated")) else "Sit at desk"
		if chair.text != title:
			chair.text = title
		chair.tooltip_text = title
	var loc: Label = campus.get("location_note")
	if is_instance_valid(loc):
		loc.hide()

func _threshold_occupied() -> bool:
	var bodies := get_nodes_in_group("player") + get_nodes_in_group("lift_door_occupant")
	for body in bodies:
		if body is Node3D and is_instance_valid(body):
			var p: Vector3 = lift.to_local(body.global_position)
			if absf(p.x) < 1.05 and p.z > 0.8 and p.z < 1.8 and absf(p.y - 0.825) < 1.0:
				return true
	return false

func _drive_access() -> void:
	if qa or not is_instance_valid(chooser):
		return
	var state := str(lift.get("state"))
	var current := int(lift.get("current_floor"))
	var riders: Array = lift.get("riders")
	var riding := player in riders
	var landing := int(campus.call("nearby_landing"))
	retry = maxf(0.0, retry - 1.0 / float(Engine.physics_ticks_per_second))
	if state == "doors_closing" and _threshold_occupied():
		var interrupted := int(lift.get("target_floor"))
		if riding and interrupted != current:
			choice = interrupted
		lift.set("target_floor", current)
		var opened := clampf(float(lift.get("door_open_amount")), 0.0, 1.0)
		# Invert the existing smoothstep to resume opening from here.
		var lo := 0.0
		var hi := 1.0
		for i in range(12):
			var mid := (lo + hi) * 0.5
			if mid * mid * (3.0 - 2.0 * mid) < opened:
				lo = mid
			else:
				hi = mid
		var cfg: Dictionary = lift.get("cfg")
		lift.call("_open_doors")
		lift.set("door_t", lo * float(cfg.get("motion", {}).get("door_open_seconds", 1.15)))
		note.text = "Doors held open. Please clear the doorway."
		return
	if landing < 0 and not riding:
		seen_landing = -1
	if state == "doors_open" and landing < 0 and riders.is_empty() and not _threshold_occupied():
		idle_open += 1.0 / float(Engine.physics_ticks_per_second)
		if idle_open >= 5.0:
			lift.set("target_floor", current)
			lift.call("_close_doors")
			idle_open = 0.0
	else:
		idle_open = 0.0
	if riding:
		seen_landing = current
		if state in ACTIVE:
			note.text = "Elevator in motion. Please wait."
		elif choice >= 0:
			if choice != current and _threshold_occupied():
				note.text = "Waiting for the doorway to clear."
			else:
				var target := choice
				campus.call("request_floor", target)
				if int(lift.get("target_floor")) == target:
					choice = -1
				note.text = "Destination: " + NAMES[target]
		else:
			note.text = "Choose a floor, or step out at " + NAMES[current] + "."
	elif landing >= 0:
		if state == "doors_open" and current == landing:
			seen_landing = landing
			note.text = "Doors open. Walk in" + (" for " + NAMES[choice] if choice >= 0 else "") + "."
		elif state in ACTIVE or (not riders.is_empty() and current != landing):
			note.text = "Waiting for the elevator."
		elif seen_landing != landing and retry <= 0.0:
			if bool(lift.call("call_floor", landing)):
				seen_landing = landing
			retry = 1.0
			note.text = "Elevator called automatically."
	else:
		note.text = "Walk to the elevator. Doors open automatically." if choice < 0 else "Walk to the elevator for " + NAMES[choice] + "."

func _test() -> void:
	qa = true
	var original_floor := int(lift.get("current_floor"))
	var target := (original_floor + 1) % NAMES.size()
	if not chooser.is_visible_in_tree() or chooser.item_count != 8 or not root.get_visible_rect().encloses(chooser.get_global_rect()):
		push_error("Floor selector outside viewport: %s vs %s" % [chooser.get_global_rect(), root.get_visible_rect()])
		quit(10)
		return
	_picked(target + 1)
	if choice != target:
		quit(11)
		return
	var y: float = lift.call("floor_y", original_floor)
	player.global_position = Vector3(0.0, y + 0.825, 2.6)
	lift.set("state", "idle")
	lift.set("door_open_amount", 0.0)
	qa = false
	_drive_access()
	qa = true
	if lift.get("state") != "doors_opening" or seen_landing != original_floor:
		push_error("Approach did not trigger existing door motion")
		quit(12)
		return
	for i in range(1600):
		lift.call("_process", 0.025)
		if lift.get("state") == "doors_open":
			break
	if float(lift.get("door_open_amount")) < 0.99:
		quit(13)
		return
	player.global_position = lift.to_global(Vector3(0.0, 0.825, 1.25))
	lift.call("_on_rider_enter", player)
	if not _threshold_occupied():
		quit(14)
		return
	qa = false
	_drive_access()
	qa = true
	if lift.get("state") != "doors_open" or choice != target:
		quit(15)
		return
	player.global_position = lift.to_global(Vector3(0.0, 0.825, 0.3))
	qa = false
	_drive_access()
	qa = true
	if int(lift.get("target_floor")) != target or lift.get("state") != "doors_closing":
		quit(16)
		return
	var mock_people: Array[Node3D] = []
	for i in range(100):
		var occupant := Node3D.new()
		campus.add_child(occupant)
		occupant.add_to_group("lift_door_occupant")
		occupant.global_position = lift.to_global(Vector3(3.0, 0.825, 3.0))
		mock_people.append(occupant)
	mock_people[99].global_position = lift.to_global(Vector3(0.1, 0.825, 1.25))
	lift.call("_process", 0.25)
	qa = false
	_drive_access()
	qa = true
	if lift.get("state") != "doors_opening" or choice != target:
		push_error("Late arrival did not reopen the doors")
		quit(19)
		return
	for i in range(100):
		lift.call("_process", 0.025)
		if lift.get("state") == "doors_open":
			break
	qa = false
	_drive_access()
	qa = true
	if lift.get("state") != "doors_open" or choice != target:
		quit(20)
		return
	for person in mock_people:
		person.free()
	qa = false
	_drive_access()
	qa = true
	if lift.get("state") != "doors_closing" or int(lift.get("target_floor")) != target:
		quit(21)
		return
	for i in range(3000):
		lift.call("_process", 0.025)
		if lift.get("state") == "doors_open" and int(lift.get("current_floor")) == target:
			break
	if int(lift.get("current_floor")) != target or lift.get("state") != "doors_open":
		quit(17)
		return
	var chair: Button = campus.get("chair_button")
	campus.set("seated", true)
	_refresh_chair_labels()
	if not is_instance_valid(chair) or chair.text != "Stand up":
		quit(18)
		return
	print("PASS: persistent floor selector, automatic approach and arrival doors, threshold hold and reopening with 100 synthetic occupants, pointer seat labels")
	quit(0)
