extends SceneTree

# Comprueba los paquetes dentro de res://, es decir, dentro de la APK exportada.
# No hay peticiones HTTP: toda la prueba se ejecuta con los archivos locales.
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
	}
]

func _initialize() -> void:
	call_deferred("_run")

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
		if structures.size() != int(pack["expected_structures"]):
			push_error("FALLO: recuento de estructuras incorrecto en " + pack_id)
			quit(1)
			return

		var expected_files: Dictionary = {}
		for entry in structures:
			var filename := str(entry.get("mesh_file", "")).replace(".glb", ".godot.glb")
			if filename.is_empty():
				push_error("FALLO: estructura sin archivo GLB en " + pack_id)
				quit(1)
				return
			expected_files[filename] = true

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
		if expected_files.size() != int(pack["expected_models"]):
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

		var output_dir := "user://offline_pack_validation/" + pack_id + "/"
		DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(output_dir))
		var validated_meshes := 0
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
			var mesh_count := scene.find_children("*", "MeshInstance3D", true, false).size()
			scene.free()
			if mesh_count < 1:
				reader.close()
				push_error("FALLO: GLB sin mallas renderizables " + str(filename))
				quit(1)
				return
			validated_meshes += mesh_count

		reader.close()
		print("OK paquete integrado ", pack_id, ": ", expected_files.size(), " modelos, ", validated_meshes, " mallas reconstruidas, ", structures.size(), " estructuras indexadas y licencias incluidas.")

	print("VALIDACIÓN OFFLINE CORRECTA: Z-Anatomy y HuBMAP están empaquetados y se abren sin internet.")
	quit(0)
