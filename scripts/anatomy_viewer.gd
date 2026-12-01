extends Node3D
class_name AnatomyViewer

signal structure_selected(key: String)
signal model_status_changed(message: String, ready: bool)

const MODEL_PATHS := {
	"male": "res://assets/anatomy/open_anatomy_3d/anatomy-male.glb",
	"female": "res://assets/anatomy/open_anatomy_3d/anatomy-female.glb"
}
const SYSTEM_IDS := ["skin", "skeleton", "muscles", "organs", "vessels", "nerves", "lymphatic", "sensory", "cardiovascular", "respiratory", "digestive", "urinary", "reproductive", "endocrine"]

var pivot: Node3D
var camera: Camera3D
var current_model: Node3D
var meshes_by_key: Dictionary = {} # clave anatómica -> Array[MeshInstance3D]
var system_nodes: Dictionary = {}
var mesh_systems: Dictionary = {}
var selected_key := ""
var selected_meshes: Array[MeshInstance3D] = []
var previous_overlays: Array[Material] = []
var previous_transparency: Array[float] = []
var visibility_snapshot: Dictionary = {}
var highlight_material: StandardMaterial3D
var yaw := 0.0
var pitch := 0.0
var distance := 2.85
var focus_distance := 2.85
var right_dragging := false
var screen_dragging := false
var catalog_keys: Dictionary = {}
var source_system_by_key: Dictionary = {}
var external_node_to_key: Dictionary = {}
var external_atlas_id := ""

func _ready() -> void:
	_load_catalog_key_index()
	_build_world()
	highlight_material = StandardMaterial3D.new()
	highlight_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	highlight_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	highlight_material.albedo_color = Color(1.0, 0.34, 0.08, 0.42)
	highlight_material.emission_enabled = true
	highlight_material.emission = Color(0.8, 0.13, 0.02)

func _build_world() -> void:
	var environment := Environment.new()
	environment.background_mode = Environment.BG_COLOR
	environment.background_color = Color("#e8f0f4")
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color = Color("#ffffff")
	environment.ambient_light_energy = 0.9
	var world := WorldEnvironment.new()
	world.environment = environment
	add_child(world)

	var key_light := DirectionalLight3D.new()
	key_light.rotation_degrees = Vector3(-32.0, -28.0, 0.0)
	key_light.light_energy = 1.35
	add_child(key_light)

	var fill_light := DirectionalLight3D.new()
	fill_light.rotation_degrees = Vector3(-18.0, 145.0, 0.0)
	fill_light.light_energy = 0.8
	add_child(fill_light)

	pivot = Node3D.new()
	pivot.position = Vector3(0.0, 0.9, 0.0)
	add_child(pivot)

	camera = Camera3D.new()
	camera.position = Vector3(0.0, 0.0, distance)
	camera.current = true
	camera.fov = 38.0
	pivot.add_child(camera)
	camera.look_at(Vector3.ZERO, Vector3.UP)

func load_body(mode: String) -> bool:
	_clear_model()
	external_atlas_id = ""
	external_node_to_key.clear()
	focus_distance = 2.85
	_load_catalog_key_index()
	var path: String = MODEL_PATHS.get(mode, MODEL_PATHS["male"])
	if not ResourceLoader.exists(path):
		model_status_changed.emit(
			"Modelo " + _mode_label(mode) + " aún no descargado. La vista 3D se activará al preparar los recursos licenciados.",
			false
		)
		return false

	var packed := load(path) as PackedScene
	if packed == null:
		model_status_changed.emit("No se pudo importar el modelo 3D: " + path, false)
		return false

	var instance := packed.instantiate()
	if instance is Node3D:
		current_model = instance as Node3D
	else:
		current_model = Node3D.new()
		current_model.add_child(instance)
	current_model.position = Vector3(0.0, -0.9, 0.0)
	pivot.add_child(current_model)

	_index_model()
	model_status_changed.emit(
		"Modelo " + _mode_label(mode) + " cargado. Estructuras con malla: " + str(meshes_by_key.size()),
		true
	)
	return true

func load_external_atlas(atlas_id: String) -> bool:
	_clear_model()
	external_atlas_id = atlas_id
	catalog_keys.clear()
	source_system_by_key.clear()
	external_node_to_key.clear()
	var catalog_paths := {
		"z_anatomy_male": "res://data/external_atlas_catalog_male_zanatomy.json",
		"hubmap_hra_female": "res://data/external_atlas_catalog_female_hra.json",
		"hra_v12_male": "res://data/external_atlas_catalog_hra_v12_male.json",
		"hra_v12_female": "res://data/external_atlas_catalog_hra_v12_female.json",
		"visible_human_female_bones": "res://data/external_atlas_catalog_visible_human_female_bones.json",
		"visible_human_female_lower_limb_muscles": "res://data/external_atlas_catalog_visible_human_female_lower_limb_muscles.json",
		"visible_human_male_bones": "res://data/external_atlas_catalog_visible_human_male_bones.json",
		"hra_v15_female": "res://data/external_atlas_catalog_hra_v15_female.json"
	}
	if not catalog_paths.has(atlas_id):
		model_status_changed.emit("No se reconoce el identificador del atlas externo.", false)
		return false
	var catalog_path := str(catalog_paths[atlas_id])
	if not FileAccess.file_exists(catalog_path):
		model_status_changed.emit("No se encontró el índice del atlas externo.", false)
		return false
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(catalog_path))
	if not parsed is Dictionary:
		model_status_changed.emit("El índice del atlas externo está dañado.", false)
		return false
	var structures: Array = parsed.get("structures", [])
	var model_files: Dictionary = {}
	for item in structures:
		if not item is Dictionary:
			continue
		var key := str(item.get("key", ""))
		var node_name := str(item.get("node_name", ""))
		if key.is_empty() or node_name.is_empty():
			continue
		catalog_keys[key] = true
		external_node_to_key[_normalize_node_name(node_name)] = key
		source_system_by_key[key] = _external_layer_id(str(item.get("system_id", "")))
		var mesh_file := str(item.get("mesh_file", ""))
		if not mesh_file.is_empty():
			model_files[mesh_file] = true
	var runtime_directory := "user://external_atlases/" + atlas_id + "/"
	var missing_runtime_files := false
	for filename in model_files:
		var runtime_path := runtime_directory + str(filename).replace(".glb", ".godot.glb")
		if not FileAccess.file_exists(runtime_path):
			missing_runtime_files = true
			break
	if missing_runtime_files and not _extract_bundled_external_pack(atlas_id):
		model_status_changed.emit("El paquete offline de este atlas no está incluido o no se pudo extraer. Reinstala una compilación completa del atlas.", false)
		return false
	for filename in model_files:
		var required_path := runtime_directory + str(filename).replace(".glb", ".godot.glb")
		if not FileAccess.file_exists(required_path):
			model_status_changed.emit("Falta una malla del paquete offline: " + str(filename), false)
			return false
	current_model = Node3D.new()
	current_model.name = "ExternalAtlas_" + atlas_id
	pivot.add_child(current_model)
	var loaded_count := 0
	for filename in model_files:
		var path := runtime_directory + str(filename).replace(".glb", ".godot.glb")
		var gltf_document := GLTFDocument.new()
		var gltf_state := GLTFState.new()
		var load_error := gltf_document.append_from_file(path, gltf_state)
		if load_error != OK:
			model_status_changed.emit("No se pudo leer el modelo local " + str(filename) + ".", false)
			_clear_model()
			return false
		var instance := gltf_document.generate_scene(gltf_state)
		if instance == null:
			model_status_changed.emit("No se pudo reconstruir la geometría de " + str(filename) + ".", false)
			_clear_model()
			return false
		current_model.add_child(instance)
		loaded_count += 1
	_index_model(false)
	_fit_external_model_to_camera()
	var atlas_names := {
		"z_anatomy_male": "Z-Anatomy",
		"hubmap_hra_female": "Human Reference Atlas femenino",
		"hra_v12_male": "HRA v1.2 masculino",
		"hra_v12_female": "HRA v1.2 femenino",
		"visible_human_female_bones": "Visible Human Female · huesos individuales",
		"visible_human_female_lower_limb_muscles": "Visible Human Female · músculos de miembro inferior",
		"visible_human_male_bones": "Visible Human Male · huesos individuales",
		"hra_v15_female": "HuBMAP / HRA v1.5 · modelo femenino"
	}
	model_status_changed.emit("Atlas " + str(atlas_names.get(atlas_id, atlas_id)) + " cargado sin conexión: " + str(meshes_by_key.size()) + " estructuras indexadas en " + str(loaded_count) + " modelos.", true)
	return true

func _extract_bundled_external_pack(atlas_id: String) -> bool:
	# Complete atlases are bundled inside the APK. Extraction is local and never
	# contacts a server, so the first use works in airplane mode.
	var bundled_zip_path := "res://assets/offline_packs/" + atlas_id + ".zip"
	if not FileAccess.file_exists(bundled_zip_path):
		push_error("No se encontró el atlas integrado: " + bundled_zip_path)
		return false
	var reader := ZIPReader.new()
	if reader.open(bundled_zip_path) != OK:
		push_error("El paquete offline no es un ZIP válido: " + bundled_zip_path)
		return false
	var destination := "user://external_atlases/" + atlas_id + "/"
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(destination))
	var extracted_models := 0
	for file_name in reader.get_files():
		var archive_name := str(file_name)
		if not (archive_name.ends_with(".godot.glb") or archive_name.get_file() in ["NOTICE", "LICENSE"]):
			continue
		var data := reader.read_file(file_name)
		if data.is_empty():
			reader.close()
			push_error("Archivo vacío dentro del paquete offline: " + archive_name)
			return false
		var output := FileAccess.open(destination + archive_name.get_file(), FileAccess.WRITE)
		if output == null:
			reader.close()
			push_error("No se pudo extraer un archivo offline: " + archive_name)
			return false
		output.store_buffer(data)
		output.close()
		if archive_name.ends_with(".godot.glb"):
			extracted_models += 1
	reader.close()
	if extracted_models == 0:
		push_error("El paquete offline no contiene modelos GLB preparados: " + bundled_zip_path)
		return false
	return true

func _fit_external_model_to_camera() -> void:
	if current_model == null or camera == null:
		return
	var found := false
	var minimum := Vector3(INF, INF, INF)
	var maximum := Vector3(-INF, -INF, -INF)
	for value in current_model.find_children("*", "MeshInstance3D", true, false):
		var mesh_instance := value as MeshInstance3D
		if mesh_instance.mesh == null:
			continue
		var bounds := mesh_instance.get_aabb()
		var low := bounds.position
		var high := bounds.position + bounds.size
		for x in [low.x, high.x]:
			for y in [low.y, high.y]:
				for z in [low.z, high.z]:
					var point := current_model.to_local(mesh_instance.to_global(Vector3(x, y, z)))
					minimum = minimum.min(point)
					maximum = maximum.max(point)
					found = true
	if not found:
		return
	var center := (minimum + maximum) * 0.5
	var dimensions := maximum - minimum
	current_model.position -= center
	var largest_dimension := maxf(dimensions.x, maxf(dimensions.y, dimensions.z))
	var half_fov := deg_to_rad(camera.fov * 0.5)
	distance = clampf((largest_dimension * 0.5) / tan(half_fov) * 1.22, 1.4, 12.0)
	focus_distance = distance
	camera.position = Vector3(0.0, 0.0, distance)
	camera.look_at(Vector3.ZERO, Vector3.UP)
	yaw = 0.0
	pitch = 0.0
	pivot.rotation = Vector3.ZERO

func _external_layer_id(source_id: String) -> String:
	match source_id:
		"skeletal", "skeletal_system", "articular", "joints":
			return "skeleton"
		"muscular", "muscular_system":
			return "muscles"
		"cardiovascular", "circulatory", "hematologic", "blood":
			return "cardiovascular"
		"vessels", "blood_vessels":
			return "vessels"
		"respiratory", "respiratory_system":
			return "respiratory"
		"digestive", "digestive_system":
			return "digestive"
		"urinary", "urinary_system", "renal":
			return "urinary"
		"reproductive", "reproductive_system":
			return "reproductive"
		"endocrine", "endocrine_system":
			return "endocrine"
		"nervous", "nervous_system":
			return "nerves"
		"sensory", "sensory_system":
			return "sensory"
		"integumentary", "integumentary_system":
			return "skin"
		"lymphatic", "lymphatic_immune", "immune":
			return "lymphatic"
		_:
			return "organs"

func _mode_label(mode: String) -> String:
	return "femenino" if mode == "female" else "masculino"

func _clear_model() -> void:
	_clear_selection()
	visibility_snapshot.clear()
	if is_instance_valid(current_model):
		current_model.queue_free()
	current_model = null
	meshes_by_key.clear()
	system_nodes.clear()
	mesh_systems.clear()

func _index_model(preserve_source_materials: bool = false) -> void:
	if current_model == null:
		return
	for system_id in SYSTEM_IDS:
		var system_node := current_model.find_child(system_id, true, false)
		if system_node != null:
			system_nodes[system_id] = system_node

	var mesh_nodes := current_model.find_children("*", "MeshInstance3D", true, false)
	for node in mesh_nodes:
		var mesh_instance := node as MeshInstance3D
		if mesh_instance.mesh == null:
			continue
		# In GLTF a semantic anatomy name can belong to a Node3D parent,
		# while its renderable geometry is stored in one or more child meshes.
		var key := _find_catalog_key(mesh_instance)
		if key.is_empty():
			continue
		var related_meshes: Array = meshes_by_key.get(key, [])
		related_meshes.append(mesh_instance)
		meshes_by_key[key] = related_meshes

		var assigned_system := ""
		for system_id in SYSTEM_IDS:
			if system_nodes.has(system_id) and system_nodes[system_id].is_ancestor_of(mesh_instance):
				assigned_system = system_id
				break
		if assigned_system.is_empty():
			assigned_system = str(source_system_by_key.get(key, ""))
		if not assigned_system.is_empty():
			mesh_systems[key] = assigned_system
		# Preserve meaningful source textures/materials. The current external
		# exports and base GLBs often contain no material or only white material,
		# so assign a tissue-specific educational palette in those cases.
		if not preserve_source_materials and _needs_anatomy_material(mesh_instance):
			mesh_instance.material_override = _anatomy_material(key, assigned_system)

		mesh_instance.create_trimesh_collision()
		for child in mesh_instance.get_children():
			if child is StaticBody3D:
				child.set_meta("anatomy_key", key)
				child.collision_layer = 1
				child.collision_mask = 0

func _needs_anatomy_material(mesh_instance: MeshInstance3D) -> bool:
	if mesh_instance.mesh == null or mesh_instance.mesh.get_surface_count() == 0:
		return true
	var source_material := mesh_instance.get_active_material(0)
	if source_material == null:
		return true
	if source_material is StandardMaterial3D:
		var standard := source_material as StandardMaterial3D
		if standard.albedo_texture != null:
			return false
		var c := standard.albedo_color
		return c.r > 0.88 and c.g > 0.88 and c.b > 0.88
	return false

func _anatomy_material(key: String, system_id: String) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.metallic = 0.0
	material.roughness = 0.72
	var lower_key := key.to_lower()
	var color := Color("#c98078")
	match system_id:
		"skin":
			color = Color("#d6a27e")
			material.roughness = 0.62
		"skeleton":
			color = Color("#e8ddc8")
			material.roughness = 0.88
		"muscles":
			color = Color("#a94750")
			material.roughness = 0.82
		"nerves":
			color = Color("#e7c45c")
			material.roughness = 0.58
		"lymphatic":
			color = Color("#7ea77a")
			material.roughness = 0.68
		"vessels", "cardiovascular":
			if lower_key.contains("vein") or lower_key.contains("vena"):
				color = Color("#426fa8")
			else:
				color = Color("#b83c43")
			material.roughness = 0.48
		"respiratory", "digestive", "urinary", "reproductive", "endocrine":
			color = _organ_color(lower_key)
			material.roughness = 0.66
		"sensory":
			color = Color("#9d8aab")
			material.roughness = 0.6
		"organs":
			color = _organ_color(lower_key)
			material.roughness = 0.66
		_:
			color = Color("#c98078")
	material.albedo_color = color
	return material

func _organ_color(key: String) -> Color:
	if key.contains("heart") or key.contains("ventricle") or key.contains("atrium") or key.contains("myocard"):
		return Color("#a72e3d")
	if key.contains("brain") or key.contains("cerebell") or key.contains("cerebr") or key.contains("mening"):
		return Color("#c78b9b")
	if key.contains("lung") or key.contains("pulmonary") or key.contains("bronch"):
		return Color("#d88991")
	if key.contains("liver") or key.contains("hepatic"):
		return Color("#75453d")
	if key.contains("kidney") or key.contains("renal") or key.contains("nephro"):
		return Color("#91464b")
	if key.contains("stomach") or key.contains("gastric"):
		return Color("#d48b83")
	if key.contains("intestin") or key.contains("colon") or key.contains("rectum") or key.contains("caecum") or key.contains("ileum") or key.contains("jejunum"):
		return Color("#d69a91")
	if key.contains("pancreas"):
		return Color("#d9ad7d")
	if key.contains("spleen"):
		return Color("#76506d")
	if key.contains("bladder") or key.contains("ureter") or key.contains("urethra"):
		return Color("#c9828d")
	if key.contains("thyroid") or key.contains("parathyroid"):
		return Color("#b9655e")
	if key.contains("uterus") or key.contains("ovary") or key.contains("vagina") or key.contains("testis") or key.contains("prostate") or key.contains("reproductive") or key.contains("mammary") or key.contains("breast"):
		return Color("#b96d7f")
	if key.contains("gallbladder") or key.contains("bile") or key.contains("cystic"):
		return Color("#81934c")
	if key.contains("adrenal") or key.contains("pituitary") or key.contains("hypophys"):
		return Color("#c58f69")
	if key.contains("thymus"):
		return Color("#c78c72")
	if key.contains("esophagus") or key.contains("oesophagus"):
		return Color("#c67f72")
	return Color("#c98078")

func _find_catalog_key(node: Node) -> String:
	var cursor: Node = node
	while cursor != null:
		var candidate := _normalize_node_name(str(cursor.name))
		if external_node_to_key.has(candidate):
			return str(external_node_to_key[candidate])
		if _is_catalog_structure(candidate):
			return candidate
		if cursor == current_model:
			break
		cursor = cursor.get_parent()
	return ""

func _load_catalog_key_index() -> void:
	catalog_keys.clear()
	source_system_by_key.clear()
	var file := FileAccess.open("res://data/anatomy_catalog_es.json", FileAccess.READ)
	if file == null:
		push_error("No se pudo abrir el índice local de estructuras.")
		return
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if not parsed is Array:
		push_error("El índice local de estructuras no tiene formato de lista.")
		return
	for item in parsed:
		if item is Dictionary:
			var key := str(item.get("key", ""))
			catalog_keys[key] = true
			var model_mapping := str(item.get("model_mapping_status", ""))
			if model_mapping != "info_only_no_mesh" and model_mapping != "anchor_only_no_independent_mesh":
				source_system_by_key[key] = _external_layer_id(str(item.get("atlas_system_id", item.get("system", ""))))

func _normalize_node_name(value: String) -> String:
	var normalized := value.to_lower()
	for character in [" ", ".", "_", "-", "+", "'", "(", ")", ",", "/"]:
		normalized = normalized.replace(character, "")
	return normalized

func _is_catalog_structure(key: String) -> bool:
	return catalog_keys.has(key)

func has_mesh(key: String) -> bool:
	return meshes_by_key.has(key) and not (meshes_by_key[key] as Array).is_empty()

func select_structure(key: String) -> void:
	_restore_selected_meshes()
	selected_key = key
	var related_meshes: Array = meshes_by_key.get(key, [])
	for value in related_meshes:
		var mesh_instance := value as MeshInstance3D
		if mesh_instance == null or not is_instance_valid(mesh_instance):
			continue
		selected_meshes.append(mesh_instance)
		previous_overlays.append(mesh_instance.material_overlay)
		previous_transparency.append(mesh_instance.transparency)
		mesh_instance.material_overlay = highlight_material
	structure_selected.emit(key)

func _restore_selected_meshes() -> void:
	for index in range(selected_meshes.size()):
		var mesh_instance := selected_meshes[index]
		if is_instance_valid(mesh_instance):
			mesh_instance.material_overlay = previous_overlays[index]
			if index < previous_transparency.size():
				mesh_instance.transparency = previous_transparency[index]
	selected_meshes.clear()
	previous_overlays.clear()
	previous_transparency.clear()

func _clear_selection() -> void:
	_restore_selected_meshes()
	selected_key = ""

func set_system_visibility(system_id: String, enabled: bool) -> void:
	# Toggle every renderable child belonging to an anatomical structure.
	for key in mesh_systems:
		if mesh_systems[key] != system_id or not meshes_by_key.has(key):
			continue
		for value in meshes_by_key[key]:
			var mesh_instance := value as MeshInstance3D
			if mesh_instance == null:
				continue
			mesh_instance.visible = enabled
			for child in mesh_instance.get_children():
				if child is StaticBody3D:
					(child as StaticBody3D).collision_layer = 1 if enabled else 0

func hide_selected_structure() -> bool:
	if selected_key.is_empty() or not meshes_by_key.has(selected_key):
		return false
	restore_structure_visibility()
	visibility_snapshot.clear()
	for value in meshes_by_key[selected_key]:
		var mesh_instance := value as MeshInstance3D
		if mesh_instance == null or not is_instance_valid(mesh_instance):
			continue
		visibility_snapshot[mesh_instance.get_instance_id()] = {
			"mesh": mesh_instance,
			"visible": mesh_instance.visible
		}
	_restore_selected_meshes()
	for value in meshes_by_key[selected_key]:
		var mesh_instance := value as MeshInstance3D
		if mesh_instance == null:
			continue
		mesh_instance.visible = false
		for child in mesh_instance.get_children():
			if child is StaticBody3D:
				(child as StaticBody3D).collision_layer = 0
	return true

func isolate_structure(key: String) -> bool:
	if key.is_empty() or not meshes_by_key.has(key):
		return false
	restore_structure_visibility()
	visibility_snapshot.clear()
	for mesh_key in meshes_by_key:
		for value in meshes_by_key[mesh_key]:
			var mesh_instance := value as MeshInstance3D
			if mesh_instance == null or not is_instance_valid(mesh_instance):
				continue
			var instance_id := mesh_instance.get_instance_id()
			if visibility_snapshot.has(instance_id):
				continue
			visibility_snapshot[instance_id] = {
				"mesh": mesh_instance,
				"visible": mesh_instance.visible
			}
			var show_mesh := str(mesh_key) == key
			mesh_instance.visible = show_mesh
			for child in mesh_instance.get_children():
				if child is StaticBody3D:
					(child as StaticBody3D).collision_layer = 1 if show_mesh else 0
	select_structure(key)
	return true

func restore_structure_visibility() -> void:
	for instance_id in visibility_snapshot:
		var snapshot: Dictionary = visibility_snapshot[instance_id]
		var mesh_instance := snapshot.get("mesh") as MeshInstance3D
		if mesh_instance == null or not is_instance_valid(mesh_instance):
			continue
		var was_visible := bool(snapshot.get("visible", true))
		mesh_instance.visible = was_visible
		for child in mesh_instance.get_children():
			if child is StaticBody3D:
				(child as StaticBody3D).collision_layer = 1 if was_visible else 0
	visibility_snapshot.clear()

func set_selected_transparency(amount: float) -> void:
	var alpha := clampf(amount, 0.0, 0.85)
	for mesh_instance in selected_meshes:
		if is_instance_valid(mesh_instance):
			mesh_instance.transparency = alpha

func _unhandled_input(event: InputEvent) -> void:
	if camera == null or current_model == null:
		return

	if event is InputEventMouseButton:
		var mouse_event := event as InputEventMouseButton
		if mouse_event.button_index == MOUSE_BUTTON_RIGHT:
			right_dragging = mouse_event.pressed
		elif mouse_event.pressed and mouse_event.button_index == MOUSE_BUTTON_LEFT:
			_pick(mouse_event.position)
		elif mouse_event.pressed and mouse_event.button_index == MOUSE_BUTTON_WHEEL_UP:
			_zoom(-0.25)
		elif mouse_event.pressed and mouse_event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			_zoom(0.25)
	elif event is InputEventMouseMotion:
		var motion := event as InputEventMouseMotion
		if right_dragging:
			_orbit(motion.relative)
	elif event is InputEventScreenTouch:
		var touch := event as InputEventScreenTouch
		if touch.pressed:
			screen_dragging = false
		elif not screen_dragging:
			_pick(touch.position)
	elif event is InputEventScreenDrag:
		var drag := event as InputEventScreenDrag
		screen_dragging = true
		_orbit(drag.relative)
	elif event is InputEventMagnifyGesture:
		var magnify := event as InputEventMagnifyGesture
		_zoom(-(magnify.factor - 1.0) * 1.6)

func _orbit(delta: Vector2) -> void:
	yaw -= delta.x * 0.008
	pitch = clampf(pitch - delta.y * 0.006, -1.38, 1.38)
	pivot.rotation = Vector3(pitch, yaw, 0.0)

func _zoom(amount: float) -> void:
	distance = clampf(distance + amount, 2.0, 8.0)
	camera.position.z = distance

func _pick(screen_position: Vector2) -> void:
	var origin := camera.project_ray_origin(screen_position)
	var direction := camera.project_ray_normal(screen_position)
	var query := PhysicsRayQueryParameters3D.create(origin, origin + direction * 20.0)
	query.collision_mask = 1
	var hit := get_world_3d().direct_space_state.intersect_ray(query)
	if hit.is_empty():
		return
	var collider := hit.get("collider") as Node
	while collider != null:
		if collider.has_meta("anatomy_key"):
			select_structure(str(collider.get_meta("anatomy_key")))
			return
		collider = collider.get_parent()

func focus_body() -> void:
	yaw = 0.0
	pitch = 0.0
	distance = focus_distance
	pivot.rotation = Vector3.ZERO
	camera.position.z = distance
