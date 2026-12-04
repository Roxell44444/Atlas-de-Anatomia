extends SceneTree

# Verifica los paquetes offline y la correspondencia entre los nodos
# del índice de estructuras y las mallas reales de cada GLB.
const PACKS := [
	{
		"id": "z_anatomy_male",
		"catalog": "res://data/external_atlas_catalog_male_zanatomy.json",
		"expected_structures": 3478,
		"expected_models": 13
	},
	{
		"id": "hubmap_hra_female",
		"catalog": "res://data/external_atlas_catalog_female_hra.json",
		"expected_structures": 264,
		"expected_models": 7
	},
	{
		"id": "hra_v12_male",
		"catalog": "res://data/external_atlas_catalog_hra_v12_male.json",
		"minimum_structures": 200
	},
	{
		"id": "hra_v12_female",
		"catalog": "res://data/external_atlas_catalog_hra_v12_female.json",
		"minimum_structures": 200
	},
	{
		"id": "visible_human_female_bones",
		"catalog": "res://data/external_atlas_catalog_visible_human_female_bones.json",
		"expected_structures": 143,
		"expected_models": 1
	},
	{
		"id": "visible_human_female_lower_limb_muscles",
		"catalog": "res://data/external_atlas_catalog_visible_human_female_lower_limb_muscles.json",
		"expected_structures": 76,
		"expected_models": 1
	},
	{
		"id": "visible_human_male_bones",
		"catalog": "res://data/external_atlas_catalog_visible_human_male_bones.json",
		"expected_structures": 142,
		"expected_models": 1
	},
	{
		"id": "hra_v15_female",
		"catalog": "res://data/external_atlas_catalog_hra_v15_female.json",
		"expected_structures": 866,
		"expected_models": 1
	}
]

func _initialize() -> void:
	call_deferred("_run")

func _normalize_node_name(value: String) -> String:
	var normalized := value.to_lower()
	for character in [" ", ".", "_", "-", "+", "'", "(", ")", ",", "/"]:
		normalized = normalized.replace(character, "")
	return normalized

func _run() -> void:
	for pack in PACKS:
		var pack_id := str(pack["id"])
		var zip_path := "res://assets/offline_packs/" + pack_id + ".zip"
		if not FileAccess.file_exists(zip_path):
			push_error("FALLO: el paquete no está incluido en la instalación: " + zip_path)
			quit(1)
			return

		var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(str(pack["catalog"])))
		if not parsed is Dictionary:
			push_error("FALLO: catálogo externo ilegible para " + pack_id)
			quit(1)
			return
		var structures: Array = parsed.get("structures", [])
		if pack.has("expected_structures") and structures.size() != int(pack["expected_structures"]):
			push_error("FALLO: recuento de estructuras incorrecto en " + pack_id)
			quit(1)
			return
		if structures.size() < int(pack.get("minimum_structures", 1)):
			push_error("FALLO: catálogo demasiado pequeño en " + pack_id + ": " + str(structures.size()))
			quit(1)
			return

		var expected_files: Dictionary = {}
		var seen_structure_keys: Dictionary = {}
		# Runtime indexes external GLTF nodes by normalized name across the
		# whole atlas, so names must be unique across all model files in a pack.
		var seen_runtime_node_names: Dictionary = {}
		for entry in structures:
			var structure_key := str(entry.get("key", "")).strip_edges()
			var node_name := str(entry.get("node_name", "")).strip_edges()
			var filename := str(entry.get("mesh_file", "")).replace(".glb", ".godot.glb")
			if structure_key.is_empty() or node_name.is_empty():
				push_error("FALLO: estructura sin clave o nombre de nodo 3D en " + pack_id)
				quit(1)
				return
			if seen_structure_keys.has(structure_key):
				push_error("FALLO: clave anatómica duplicada " + structure_key + " en " + pack_id)
				quit(1)
				return
			seen_structure_keys[structure_key] = true
			if filename.is_empty() or filename == ".godot.glb":
				push_error("FALLO: estructura sin archivo GLB en " + pack_id)
				quit(1)
			var normalized_node := _normalize_node_name(node_name)
			if seen_runtime_node_names.has(normalized_node):
				push_error("FALLO: nombre de nodo GLB duplicado en el atlas: " + node_name + " (" + filename + ")")
				quit(1)
				return
			seen_runtime_node_names[normalized_node] = filename
			expected_files[filename] = true

		var models_metadata: Array = parsed.get("models", [])
		if not models_metadata.is_empty():
			var declared_models: Dictionary = {}
			for model_name in models_metadata:
				declared_models[str(model_name).replace(".glb", ".godot.glb")] = true
			if declared_models.size() != expected_files.size() or not declared_models.keys().all(func(k): return expected_files.has(k)):
				push_error("FALLO: lista de modelos y estructuras no coinciden en " + pack_id)
				quit(1)
				return

		var reader := ZIPReader.new()
		if reader.open(zip_path) != OK:
			push_error("FALLO: ZIP integrado ilegible: " + pack_id)
			quit(1)
			return
		var archive_files: Dictionary = {}
		for filename in reader.get_files():
			archive_files[str(filename)] = true
		if not archive_files.has("NOTICE") or not archive_files.has("LICENSE"):
			reader.close()
			push_error("FALLO: faltan los avisos de licencia en " + pack_id)
			quit(1)
			return
		if pack.has("expected_models") and expected_files.size() != int(pack["expected_models"]):
			reader.close()
			push_error("FALLO: el catálogo referencia un número inesperado de modelos en " + pack_id)
			quit(1)
			return
		for filename in expected_files:
			if not archive_files.has(filename):
				reader.close()
				push_error("FALLO: falta " + str(filename) + " dentro de " + pack_id)
				quit(1)
				return

		var node_mappings_by_file: Dictionary = {}
		for entry in structures:
			var filename := str(entry.get("mesh_file", "")).replace(".glb", ".godot.glb")
			var values: Array = node_mappings_by_file.get(filename, [])
			values.append(entry)
			node_mappings_by_file[filename] = values

		var output_dir := "user://offline_pack_validation/" + pack_id + "/"
		DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(output_dir))
		var validated_meshes := 0
		var validated_nodes := 0
		for filename in expected_files:
			var bytes := reader.read_file(str(filename))
			if bytes.is_empty():
				reader.close()
				push_error("FALLO: GLB vacío en paquete offline: " + str(filename))
				quit(1)
				return
			var output_path := output_dir + str(filename)
			var output := FileAccess.open(output_path, FileAccess.WRITE)
			if output == null:
				reader.close()
				push_error("FALLO: no se pudo extraer localmente " + str(filename))
				quit(1)
				return
			output.store_buffer(bytes)
			output.close()

			var document := GLTFDocument.new()
			var state := GLTFState.new()
			if document.append_from_file(output_path, state) != OK:
				reader.close()
				push_error("FALLO: Godot no pudo leer el GLB offline " + str(filename))
				quit(1)
				return
			var scene: Node3D = document.generate_scene(state)
			if scene == null:
				reader.close()
				push_error("FALLO: no se reconstruyó la escena " + str(filename))
				quit(1)
				return
			var mesh_nodes := scene.find_children("*", "MeshInstance3D", true, false)
			if scene is MeshInstance3D:
				mesh_nodes.append(scene)
			if mesh_nodes.is_empty():
				reader.close()
				push_error("FALLO: GLB sin mallas renderizables " + str(filename))
				quit(1)
				return
			validated_meshes += mesh_nodes.size()

			var node_index: Dictionary = {}
			var stack: Array[Node] = [scene]
			while not stack.is_empty():
				var current: Node = stack.pop_back()
				var node_key := _normalize_node_name(str(current.name))
				var candidates: Array = node_index.get(node_key, [])
				candidates.append(current)
				node_index[node_key] = candidates
				for child in current.get_children():
					stack.append(child)
			for entry in node_mappings_by_file.get(filename, []):
				var node_name := str(entry.get("node_name", ""))
				var node_key := _normalize_node_name(node_name)
				var found_geometry := false
				for candidate_value in node_index.get(node_key, []):
					var anatomy_node := candidate_value as Node
					var anatomy_meshes := anatomy_node.find_children("*", "MeshInstance3D", true, false)
					if anatomy_node is MeshInstance3D:
						anatomy_meshes.append(anatomy_node)
					if not anatomy_meshes.is_empty():
						found_geometry = true
						break
				if not found_geometry:
					scene.free()
					reader.close()
					push_error("FALLO: nodo del mapeo ausente o sin geometría " + node_name + " en " + str(filename))
					quit(1)
					return
				validated_nodes += 1

			scene.free()

		reader.close()
		print("OK paquete ", pack_id, ": ", expected_files.size(), " GLB; ", validated_meshes, " MeshInstance3D; ", validated_nodes, " nodos de mapeo con geometría; ", structures.size(), " estructuras; licencias incluidas.")

	print("VALIDACIÓN OFFLINE CORRECTA: todos los atlas están empaquetados y sus mallas/nodos se reconstruyen sin internet.")
	quit(0)
