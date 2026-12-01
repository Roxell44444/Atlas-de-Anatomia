extends Control

const AnatomyCatalogScript = preload("res://scripts/anatomy_catalog.gd")
const AnatomyViewerScript = preload("res://scripts/anatomy_viewer.gd")
const SAVE_PATH := "user://atlas_progress.cfg"
const TUTOR_BACKEND_URL := ""
const DEPTH_STEPS := [
	{"label": "Piel", "system": "skin", "available": true},
	{"label": "Tejido subcutáneo", "system": "", "available": false},
	{"label": "Músculos", "system": "muscles", "available": true},
	{"label": "Huesos y articulaciones", "system": "skeleton", "available": true},
	{"label": "Órganos", "system": "organs", "available": true},
	{"label": "Vasos sanguíneos", "system": "vessels", "available": true},
	{"label": "Sistema linfático", "system": "lymphatic", "available": true},
	{"label": "Nervios", "system": "nerves", "available": true},
	{"label": "Órganos de los sentidos", "system": "sensory", "available": true},
	{"label": "Sistema cardiovascular", "system": "cardiovascular", "available": true},
	{"label": "Sistema respiratorio", "system": "respiratory", "available": true},
	{"label": "Sistema digestivo", "system": "digestive", "available": true},
	{"label": "Sistema urinario", "system": "urinary", "available": true},
	{"label": "Sistema reproductor", "system": "reproductive", "available": true},
	{"label": "Sistema endocrino", "system": "endocrine", "available": true}
]

var depth_step_index := 0
var depth_status_label: Label
var catalog
var viewer
var mode := "male"
var active_system := "all"
var search_text := ""
var selected_key := ""
var visible_keys: Array[String] = []
var active_atlas_id := "base"
var external_entries: Array[Dictionary] = []
var external_catalog: Dictionary = {}

var item_list: ItemList
var details: RichTextLabel
var model_status: Label
var search_box: LineEdit
var system_dropdown: OptionButton
var atlas_dropdown: OptionButton
var male_button: Button
var female_button: Button
var viewport: SubViewport
var tutor_window: Window
var tutor_input: LineEdit
var tutor_output: RichTextLabel
var tutor_http: HTTPRequest
var layer_controls: Dictionary = {}
var progress := ConfigFile.new()
var ta2_es_by_english: Dictionary = {}
var ta2_es_by_latin: Dictionary = {}
var ontology_enrichment: Dictionary = {}
var mesh_crosswalk: Dictionary = {}

func _ready() -> void:
	catalog = AnatomyCatalogScript.new()
	_load_ta2_spanish_dictionary()
	_load_ontology_enrichment()
	_build_interface()
	_load_progress()
	if not catalog.load_all():
		model_status.text = "Error al cargar el catálogo anatómico local."
		_set_detail_text("No se pudo abrir data/anatomy_catalog_es.json. Revisa los archivos locales del atlas.")
		return
	_load_mesh_crosswalk()
	_populate_system_filter()
	_set_mode(mode, false)
	_apply_depth_step(0)
	_refresh_list()
	_create_tutor_window()

func _build_interface() -> void:
	# Mobile-first portrait interface: one vertical reading flow, large touch targets.
	var app_theme := Theme.new()
	app_theme.default_font_size = 16
	app_theme.set_color("font_color", "Label", Color("#183247"))
	theme = app_theme

	var background := ColorRect.new()
	background.color = Color("#eef3f7")
	background.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	background.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(background)

	var margin := MarginContainer.new()
	margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	margin.add_theme_constant_override("margin_left", 16)
	margin.add_theme_constant_override("margin_top", 14)
	margin.add_theme_constant_override("margin_right", 16)
	margin.add_theme_constant_override("margin_bottom", 18)
	add_child(margin)

	var scroll := ScrollContainer.new()
	scroll.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	margin.add_child(scroll)

	var layout := VBoxContainer.new()
	layout.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	layout.add_theme_constant_override("separation", 12)
	scroll.add_child(layout)

	# Brand row with the new launcher mark.
	var header := HBoxContainer.new()
	header.add_theme_constant_override("separation", 10)
	layout.add_child(header)
	var app_icon := TextureRect.new()
	if ResourceLoader.exists("res://assets/app_icon.svg"):
		app_icon.texture = load("res://assets/app_icon.svg") as Texture2D
	app_icon.custom_minimum_size = Vector2(48, 48)
	app_icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	app_icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	header.add_child(app_icon)

	var brand := VBoxContainer.new()
	brand.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	brand.add_theme_constant_override("separation", 1)
	header.add_child(brand)
	var title := Label.new()
	title.text = "ATLAS DE ANATOMÍA"
	title.add_theme_font_size_override("font_size", 20)
	title.add_theme_color_override("font_color", Color("#15364a"))
	brand.add_child(title)
	var subtitle := Label.new()
	subtitle.text = "Explora el cuerpo humano en 3D"
	subtitle.add_theme_font_size_override("font_size", 12)
	subtitle.add_theme_color_override("font_color", Color("#597285"))
	brand.add_child(subtitle)

	var tutor_button := Button.new()
	tutor_button.text = "Tutor"
	tutor_button.custom_minimum_size = Vector2(68, 44)
	_style_button(tutor_button, true)
	tutor_button.pressed.connect(_open_tutor)
	header.add_child(tutor_button)

	var about_button := Button.new()
	about_button.text = "⋯"
	about_button.tooltip_text = "Información"
	about_button.custom_minimum_size = Vector2(44, 44)
	_style_button(about_button, false)
	about_button.pressed.connect(_show_about)
	header.add_child(about_button)

	# Two clear, equally sized body-mode tabs.
	var mode_row := HBoxContainer.new()
	mode_row.add_theme_constant_override("separation", 8)
	layout.add_child(mode_row)
	male_button = Button.new()
	male_button.text = "Masculino"
	male_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	male_button.custom_minimum_size.y = 46
	_style_button(male_button, true)
	male_button.pressed.connect(func(): _set_mode("male", true))
	mode_row.add_child(male_button)
	female_button = Button.new()
	female_button.text = "Femenino"
	female_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	female_button.custom_minimum_size.y = 46
	_style_button(female_button, false)
	female_button.pressed.connect(func(): _set_mode("female", true))
	mode_row.add_child(female_button)

	atlas_dropdown = OptionButton.new()
	atlas_dropdown.custom_minimum_size = Vector2(0, 46)
	atlas_dropdown.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	atlas_dropdown.add_theme_color_override("font_color", Color("#183247"))
	atlas_dropdown.add_theme_stylebox_override("normal", _make_card_style(Color.WHITE, Color("#d7e1e8"), 12))
	atlas_dropdown.add_item("Modelo anatómico base")
	atlas_dropdown.set_item_metadata(0, "base")
	atlas_dropdown.add_item("Z-Anatomy · atlas masculino")
	atlas_dropdown.set_item_metadata(1, "z_anatomy_male")
	atlas_dropdown.add_item("HuBMAP · órganos femeninos")
	atlas_dropdown.set_item_metadata(2, "hubmap_hra_female")
	atlas_dropdown.add_item("HRA v1.2 · referencia masculina")
	atlas_dropdown.set_item_metadata(3, "hra_v12_male")
	atlas_dropdown.add_item("HRA v1.2 · referencia femenina")
	atlas_dropdown.set_item_metadata(4, "hra_v12_female")
	atlas_dropdown.add_item("Visible Human · huesos femeninos")
	atlas_dropdown.set_item_metadata(5, "visible_human_female_bones")
	atlas_dropdown.add_item("Visible Human · músculos de piernas")
	atlas_dropdown.set_item_metadata(6, "visible_human_female_lower_limb_muscles")
	atlas_dropdown.add_item("Visible Human · huesos masculinos")
	atlas_dropdown.set_item_metadata(7, "visible_human_male_bones")
	atlas_dropdown.add_item("HuBMAP / HRA v1.5 · femenino")
	atlas_dropdown.set_item_metadata(8, "hra_v15_female")
	atlas_dropdown.item_selected.connect(_on_atlas_changed)
	layout.add_child(atlas_dropdown)

	search_box = LineEdit.new()
	search_box.placeholder_text = "Buscar órgano, hueso, músculo…"
	search_box.custom_minimum_size = Vector2(0, 48)
	search_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	search_box.add_theme_font_size_override("font_size", 15)
	search_box.add_theme_color_override("font_color", Color("#183247"))
	search_box.add_theme_color_override("font_placeholder_color", Color("#74899a"))
	search_box.add_theme_stylebox_override("normal", _make_card_style(Color.WHITE, Color("#d7e1e8"), 13))
	search_box.text_changed.connect(_on_search_changed)
	layout.add_child(search_box)

	var filter_row := HBoxContainer.new()
	filter_row.add_theme_constant_override("separation", 8)
	layout.add_child(filter_row)
	system_dropdown = OptionButton.new()
	system_dropdown.custom_minimum_size = Vector2(0, 44)
	system_dropdown.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	system_dropdown.add_theme_color_override("font_color", Color("#183247"))
	system_dropdown.add_theme_stylebox_override("normal", _make_card_style(Color.WHITE, Color("#d7e1e8"), 12))
	system_dropdown.item_selected.connect(_on_system_changed)
	filter_row.add_child(system_dropdown)

	var focus_button := Button.new()
	focus_button.text = "Centrar 3D"
	focus_button.custom_minimum_size = Vector2(112, 44)
	_style_button(focus_button, false)
	focus_button.pressed.connect(func():
		if viewer != null:
			viewer.focus_body()
	)
	filter_row.add_child(focus_button)

	# Large, dedicated anatomy viewport card.
	var viewer_card := PanelContainer.new()
	viewer_card.add_theme_stylebox_override("panel", _make_card_style(Color.WHITE, Color("#d9e4eb"), 18))
	layout.add_child(viewer_card)
	var viewer_box := VBoxContainer.new()
	viewer_box.add_theme_constant_override("separation", 5)
	viewer_card.add_child(viewer_box)

	var viewer_header := HBoxContainer.new()
	viewer_box.add_child(viewer_header)
	var viewer_title := Label.new()
	viewer_title.text = "MODELO ANATÓMICO 3D"
	viewer_title.add_theme_font_size_override("font_size", 13)
	viewer_title.add_theme_color_override("font_color", Color("#22465a"))
	viewer_header.add_child(viewer_title)
	var viewer_hint := Label.new()
	viewer_hint.text = "Arrastra para girar 360°"
	viewer_hint.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	viewer_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	viewer_hint.add_theme_font_size_override("font_size", 11)
	viewer_hint.add_theme_color_override("font_color", Color("#6a8292"))
	viewer_header.add_child(viewer_hint)

	viewport = SubViewport.new()
	viewport.size = Vector2i(720, 840)
	viewport.own_world_3d = true
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	var viewport_container := SubViewportContainer.new()
	viewport_container.custom_minimum_size = Vector2(0, 470)
	viewport_container.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	viewport_container.stretch = true
	viewport_container.clip_contents = true
	viewport_container.add_child(viewport)
	viewer_box.add_child(viewport_container)

	# Tissue/system controls scroll horizontally, never squeeze into tiny labels.
	var layers_scroll := ScrollContainer.new()
	layers_scroll.custom_minimum_size = Vector2(0, 48)
	layers_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
	layers_scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	layout.add_child(layers_scroll)
	var layers_bar := HBoxContainer.new()
	layers_bar.add_theme_constant_override("separation", 8)
	layers_scroll.add_child(layers_bar)
	var layer_specs := [
		["skin", "Piel", true],
		["skeleton", "Huesos", false],
		["muscles", "Músculos", false],
		["organs", "Órganos", false],
		["vessels", "Vasos", false],
		["lymphatic", "Linfático", false],
		["nerves", "Nervios", false],
		["sensory", "Sentidos", false],
		["cardiovascular", "Cardiovascular", false],
		["respiratory", "Respiratorio", false],
		["digestive", "Digestivo", false],
		["urinary", "Urinario", false],
		["reproductive", "Reproductor", false],
		["endocrine", "Endocrino", false]
	]
	for spec in layer_specs:
		var toggle := CheckButton.new()
		toggle.text = spec[1]
		toggle.button_pressed = spec[2]
		toggle.custom_minimum_size = Vector2(96, 42)
		toggle.add_theme_color_override("font_color", Color("#24465a"))
		toggle.add_theme_color_override("font_pressed_color", Color("#0f766e"))
		var system_id: String = spec[0]
		toggle.toggled.connect(func(enabled: bool):
			if viewer != null:
				viewer.set_system_visibility(system_id, enabled)
		)
		layer_controls[system_id] = toggle
		layers_bar.add_child(toggle)

	# Direct controls for studying an individual anatomical structure.
	var anatomy_actions := HBoxContainer.new()
	anatomy_actions.add_theme_constant_override("separation", 8)
	layout.add_child(anatomy_actions)
	var hide_selected_button := Button.new()
	hide_selected_button.text = "Ocultar"
	hide_selected_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	hide_selected_button.custom_minimum_size.y = 44
	_style_button(hide_selected_button, false)
	hide_selected_button.pressed.connect(func():
		if viewer != null and viewer.hide_selected_structure():
			model_status.text = "Estructura ocultada. Usa Restaurar para recuperar la vista."
	)
	anatomy_actions.add_child(hide_selected_button)
	var isolate_button := Button.new()
	isolate_button.text = "Aislar"
	isolate_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	isolate_button.custom_minimum_size.y = 44
	_style_button(isolate_button, true)
	isolate_button.pressed.connect(func():
		if viewer != null and not selected_key.is_empty():
			if viewer.isolate_structure(selected_key):
				model_status.text = "Mostrando únicamente la estructura seleccionada."
	)
	anatomy_actions.add_child(isolate_button)
	var restore_button := Button.new()
	restore_button.text = "Restaurar"
	restore_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	restore_button.custom_minimum_size.y = 44
	_style_button(restore_button, false)
	restore_button.pressed.connect(func():
		if viewer != null:
			viewer.restore_structure_visibility()
			model_status.text = "Se restauró la visibilidad anterior de las estructuras."
	)
	anatomy_actions.add_child(restore_button)

	var transparency_row := HBoxContainer.new()
	transparency_row.add_theme_constant_override("separation", 10)
	layout.add_child(transparency_row)
	var transparency_label := Label.new()
	transparency_label.text = "Transparencia de selección"
	transparency_label.custom_minimum_size.x = 168
	transparency_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	transparency_row.add_child(transparency_label)
	var transparency_slider := HSlider.new()
	transparency_slider.min_value = 0.0
	transparency_slider.max_value = 0.85
	transparency_slider.step = 0.05
	transparency_slider.value = 0.0
	transparency_slider.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	transparency_slider.custom_minimum_size.y = 30
	transparency_slider.value_changed.connect(func(value: float):
		if viewer != null:
			viewer.set_selected_transparency(value)
	)
	transparency_row.add_child(transparency_slider)

	var depth_panel := PanelContainer.new()
	depth_panel.add_theme_stylebox_override("panel", _make_card_style(Color.WHITE, Color("#d9e4eb"), 14))
	layout.add_child(depth_panel)
	var depth_box := VBoxContainer.new()
	depth_box.add_theme_constant_override("separation", 7)
	depth_panel.add_child(depth_box)
	var depth_title := Label.new()
	depth_title.text = "EXPLORACIÓN POR PROFUNDIDAD"
	depth_title.add_theme_font_size_override("font_size", 12)
	depth_title.add_theme_color_override("font_color", Color("#22465a"))
	depth_box.add_child(depth_title)
	var depth_controls := HBoxContainer.new()
	depth_controls.add_theme_constant_override("separation", 8)
	depth_box.add_child(depth_controls)
	var depth_previous := Button.new()
	depth_previous.text = "Anterior"
	depth_previous.custom_minimum_size = Vector2(88, 42)
	_style_button(depth_previous, false)
	depth_previous.pressed.connect(func(): _apply_depth_step(depth_step_index - 1))
	depth_controls.add_child(depth_previous)
	depth_status_label = Label.new()
	depth_status_label.text = "Capa 1 de 15 · Piel"
	depth_status_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	depth_status_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	depth_status_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	depth_status_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	depth_controls.add_child(depth_status_label)
	var depth_next := Button.new()
	depth_next.text = "Siguiente"
	depth_next.custom_minimum_size = Vector2(88, 42)
	_style_button(depth_next, true)
	depth_next.pressed.connect(func(): _apply_depth_step(depth_step_index + 1))
	depth_controls.add_child(depth_next)

	viewer = AnatomyViewerScript.new()
	viewer.structure_selected.connect(_on_viewer_structure_selected)
	viewer.model_status_changed.connect(_on_model_status_changed)
	viewport.add_child(viewer)

	# Detail card appears before the catalogue: selection feedback stays visible.
	var detail_panel := PanelContainer.new()
	detail_panel.add_theme_stylebox_override("panel", _make_card_style(Color.WHITE, Color("#d9e4eb"), 16))
	layout.add_child(detail_panel)
	var detail_box := VBoxContainer.new()
	detail_box.add_theme_constant_override("separation", 6)
	detail_panel.add_child(detail_box)
	var detail_heading := Label.new()
	detail_heading.text = "FICHA ANATÓMICA"
	detail_heading.add_theme_font_size_override("font_size", 13)
	detail_heading.add_theme_color_override("font_color", Color("#22465a"))
	detail_box.add_child(detail_heading)
	details = RichTextLabel.new()
	details.bbcode_enabled = true
	details.fit_content = true
	details.scroll_active = false
	details.custom_minimum_size = Vector2(0, 120)
	details.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	details.add_theme_color_override("default_color", Color("#324e60"))
	details.meta_clicked.connect(_on_details_meta_clicked)
	detail_box.add_child(details)

	# Searchable catalogue list with a useful touch height.
	var list_panel := PanelContainer.new()
	list_panel.add_theme_stylebox_override("panel", _make_card_style(Color.WHITE, Color("#d9e4eb"), 16))
	layout.add_child(list_panel)
	var list_box := VBoxContainer.new()
	list_box.add_theme_constant_override("separation", 6)
	list_panel.add_child(list_box)
	var list_title := Label.new()
	list_title.text = "ESTRUCTURAS"
	list_title.add_theme_font_size_override("font_size", 13)
	list_title.add_theme_color_override("font_color", Color("#22465a"))
	list_box.add_child(list_title)
	item_list = ItemList.new()
	item_list.custom_minimum_size = Vector2(0, 230)
	item_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	item_list.add_theme_constant_override("icon_margin", 8)
	item_list.add_theme_color_override("font_color", Color("#244256"))
	item_list.add_theme_color_override("font_selected_color", Color.WHITE)
	item_list.add_theme_stylebox_override("panel", _make_card_style(Color("#f7fafc"), Color("#e1e9ee"), 10))
	item_list.item_selected.connect(_on_item_selected)
	list_box.add_child(item_list)

	model_status = Label.new()
	model_status.text = "Preparando el atlas…"
	model_status.add_theme_font_size_override("font_size", 11)
	model_status.add_theme_color_override("font_color", Color("#527284"))
	layout.add_child(model_status)

func _make_card_style(fill: Color, outline: Color, corner: int) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = fill
	style.border_color = outline
	style.set_border_width_all(1)
	style.set_corner_radius_all(corner)
	style.content_margin_left = 12
	style.content_margin_top = 10
	style.content_margin_right = 12
	style.content_margin_bottom = 10
	return style

func _style_button(button: Button, primary: bool) -> void:
	var fill := Color("#0e7c78") if primary else Color("#e6eef3")
	var text_color := Color.WHITE if primary else Color("#24465a")
	var border := Color("#0e7c78") if primary else Color("#d2dfe7")
	var normal := _make_card_style(fill, border, 12)
	var hover := _make_card_style(fill.lightened(0.08), border, 12)
	var pressed := _make_card_style(fill.darkened(0.08), border, 12)
	button.add_theme_stylebox_override("normal", normal)
	button.add_theme_stylebox_override("hover", hover)
	button.add_theme_stylebox_override("pressed", pressed)
	button.add_theme_stylebox_override("focus", normal)
	button.add_theme_color_override("font_color", text_color)
	button.add_theme_color_override("font_hover_color", text_color)
	button.add_theme_color_override("font_pressed_color", text_color)
	button.add_theme_font_size_override("font_size", 14)
func _populate_system_filter() -> void:
	system_dropdown.clear()
	system_dropdown.add_item("Todos los sistemas")
	system_dropdown.set_item_metadata(0, "all")
	if active_atlas_id != "base":
		for system in external_catalog.get("systems", []):
			var system_id := str(system.get("system", ""))
			system_dropdown.add_item(_external_system_label(system_id))
			system_dropdown.set_item_metadata(system_dropdown.item_count - 1, system_id)
	else:
		for system in catalog.systems:
			var system_id := str(system.get("id", ""))
			system_dropdown.add_item(str(system.get("name_es", system_id)))
			system_dropdown.set_item_metadata(system_dropdown.item_count - 1, system_id)
	system_dropdown.select(0)
	active_system = "all"

func _external_system_label(system_id: String) -> String:
	var labels := {
		"articular": "Articulaciones",
		"cardiovascular": "Vasos y corazón",
		"circulatory": "Sistema circulatorio",
		"digestive": "Sistema digestivo",
		"endocrine": "Sistema endocrino",
		"integumentary": "Piel",
		"lymphatic": "Sistema linfático",
		"muscular": "Músculos",
		"nervous": "Sistema nervioso",
		"renal": "Sistema urinario",
		"urinary": "Sistema urinario",
		"organs": "Órganos internos",
		"reproductive": "Sistema reproductor",
		"respiratory": "Sistema respiratorio",
		"sensory": "Órganos de los sentidos",
		"skeletal": "Esqueleto",
		"visceral": "Órganos internos",
		"hematologic": "Sistema sanguíneo",
		"lymphatic_immune": "Sistema linfático e inmunitario"
	}
	return str(labels.get(system_id, system_id.capitalize()))

func _on_atlas_changed(index: int) -> void:
	var atlas_id := str(atlas_dropdown.get_item_metadata(index))
	if atlas_id == active_atlas_id:
		return
	_load_selected_atlas(atlas_id)

func _load_selected_atlas(atlas_id: String) -> void:
	active_atlas_id = atlas_id
	selected_key = ""
	external_entries.clear()
	external_catalog.clear()
	if atlas_id == "base":
		_populate_system_filter()
		if viewer != null:
			viewer.load_body(mode)
		_apply_depth_step(0)
		_refresh_list()
		return
	if (atlas_id in ["z_anatomy_male", "hra_v12_male"] and mode != "male") or (atlas_id in ["hubmap_hra_female", "hra_v12_female", "visible_human_female_bones", "visible_human_female_lower_limb_muscles", "hra_v15_female"] and mode != "female"):
		active_atlas_id = "base"
		atlas_dropdown.select(0)
		_populate_system_filter()
		if viewer != null:
			viewer.load_body(mode)
		_apply_depth_step(0)
		_refresh_list()
		return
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
		model_status.text = "Atlas anatómico desconocido."
		return
	var path := str(catalog_paths[atlas_id])
	if not FileAccess.file_exists(path):
		model_status.text = "El índice del atlas externo no está disponible."
		return
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not parsed is Dictionary:
		model_status.text = "No se pudo leer el índice del atlas externo."
		return
	external_catalog = parsed
	for source_entry in parsed.get("structures", []):
		if not source_entry is Dictionary:
			continue
		var names: Dictionary = {
			"es": str(source_entry.get("names", {}).get("es", "")),
			"en": str(source_entry.get("names", {}).get("en", source_entry.get("name_en", ""))),
			"la": str(source_entry.get("names", {}).get("la", source_entry.get("ta2_latin", "")))
		}
		var translation_status := str(source_entry.get("translation_status", ""))
		if names["es"].is_empty():
			names["es"] = _translate_ta2_name(str(names["en"]), str(names["la"]))
			translation_status = "ta2_cc_by_sa_4_0" if not names["es"].is_empty() else "latin_or_english_fallback"
		elif translation_status.is_empty():
			translation_status = "source_spanish"
		if names["es"].is_empty():
			names["es"] = str(names["la"]) if not str(names["la"]).is_empty() else str(names["en"])
		var display_name := str(names["es"])
		var external_key := str(source_entry.get("key", source_entry.get("organ_id", "")))
		var base_detail_key := _find_matching_local_detail_key(names, atlas_id, external_key)
		external_entries.append({
			"key": str(source_entry.get("key", source_entry.get("organ_id", ""))),
			"names": names,
			"label": display_name,
			"translation_status": translation_status,
			"base_detail_key": base_detail_key,
			"system": str(source_entry.get("system_id", source_entry.get("system", ""))),
			"atlas_system_id": str(source_entry.get("system_id", source_entry.get("system", ""))),
			"sex": mode,
			"external_mesh_file": str(source_entry.get("mesh_file", "")),
			"external_node_name": str(source_entry.get("node_name", source_entry.get("node", ""))),
			"source_description": str(source_entry.get("source_description", "")),
			"fma_id": str(source_entry.get("fma_id", "")),
			"hierarchy_path": source_entry.get("path", []),
			"ontology_id": str(source_entry.get("ontology_id", "")),
			"representation_of": str(source_entry.get("representation_of", "")),
			"parent_node": str(source_entry.get("parent_node", "")),
			"source_group": str(source_entry.get("source_group", "")),
			"ta2_id": str(source_entry.get("ta2_id", "")),
			"external_atlas_id": atlas_id,
			"limitations": str(source_entry.get("limitations", parsed.get("limitations", ""))),
			"source_path": str(source_entry.get("source_path", "")),
			"source_sha256": str(source_entry.get("source_sha256", ""))
		})
	_populate_system_filter()
	if viewer != null:
		viewer.load_external_atlas(atlas_id)
	_apply_depth_step(0)
	_refresh_list()

func _normalized_name_tokens(value: String) -> String:
	var normalized := value.to_lower()
	for character in ["(", ")", "[", "]", ",", ".", "-", "_", "/"]:
		normalized = normalized.replace(character, " ")
	while normalized.contains("  "):
		normalized = normalized.replace("  ", " ")
	var tokens := normalized.strip_edges().split(" ", false)
	tokens.sort()
	return " ".join(PackedStringArray(tokens))

func _load_mesh_crosswalk() -> void:
	mesh_crosswalk.clear()
	var path := "res://data/anatomy_mesh_crosswalk.json"
	if not FileAccess.file_exists(path):
		push_warning("No está disponible el cruce de mallas 3D. Se utilizará la búsqueda nominal.")
		return
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if parsed is Dictionary:
		mesh_crosswalk = parsed
	else:
		push_warning("El cruce de mallas 3D no tiene un formato válido.")

func _find_matching_local_detail_key(names: Dictionary, atlas_id: String = "", external_key: String = "") -> String:
	if catalog == null:
		return ""
	# Prefer the validated ontology crosswalk over approximate name matching.
	var all_atlases: Dictionary = mesh_crosswalk.get("external_to_local", {})
	var atlas_map: Dictionary = all_atlases.get(atlas_id, {})
	var mapped_record: Dictionary = atlas_map.get(external_key, {})
	var mapped_key := str(mapped_record.get("local_key", ""))
	if not mapped_key.is_empty() and not catalog.get_detail(mapped_key).is_empty():
		return mapped_key

	# Legacy exact-name fallback for external nodes not yet linked by ontology.
	var candidates := [
		str(names.get("en", "")),
		str(names.get("es", "")),
		str(names.get("la", ""))
	]
	for candidate in candidates:
		var normalized_candidate := _normalized_name_tokens(candidate)
		if normalized_candidate.is_empty():
			continue
		for local_entry in catalog.entries:
			var local_names: Dictionary = local_entry.get("names", {})
			for local_name in [
				str(local_names.get("en", "")),
				str(local_names.get("es", "")),
				str(local_names.get("la", ""))
			]:
				if normalized_candidate == _normalized_name_tokens(local_name):
					var local_key := str(local_entry.get("key", ""))
					if not catalog.get_detail(local_key).is_empty():
						return local_key
	return ""

func _external_mesh_options(local_key: String) -> Array:
	var by_sex: Dictionary = mesh_crosswalk.get("local_to_external", {})
	var current_sex: Dictionary = by_sex.get(mode, {})
	var options: Variant = current_sex.get(local_key, [])
	return options if options is Array else []

func _external_atlas_label(atlas_id: String) -> String:
	var labels := {
		"z_anatomy_male": "Z-Anatomy masculino",
		"hubmap_hra_female": "Human Reference Atlas femenino",
		"hra_v12_male": "HRA v1.2 masculino",
		"hra_v12_female": "HRA v1.2 femenino",
		"visible_human_female_bones": "Visible Human femenino · huesos individuales",
		"visible_human_female_lower_limb_muscles": "Visible Human femenino · músculos de miembro inferior",
		"visible_human_male_bones": "Visible Human masculino · huesos individuales"
	}
	return str(labels.get(atlas_id, atlas_id))

func _find_external_entry(key: String) -> Dictionary:
	for entry in external_entries:
		if str(entry.get("key", "")) == key:
			return entry
	return {}

func _load_progress() -> void:
	if progress.load(SAVE_PATH) == OK:
		mode = str(progress.get_value("atlas", "mode", "male"))
		selected_key = str(progress.get_value("atlas", "selected_key", ""))

func _save_progress() -> void:
	progress.set_value("atlas", "mode", mode)
	progress.set_value("atlas", "selected_key", selected_key)
	progress.save(SAVE_PATH)

func _set_mode(next_mode: String, save: bool) -> void:
	mode = next_mode
	male_button.text = "✓ Masculino" if mode == "male" else "Masculino"
	female_button.text = "✓ Femenino" if mode == "female" else "Femenino"
	atlas_dropdown.set_item_disabled(1, mode != "male")
	atlas_dropdown.set_item_disabled(2, mode != "female")
	atlas_dropdown.set_item_disabled(3, mode != "male")
	atlas_dropdown.set_item_disabled(4, mode != "female")
	atlas_dropdown.set_item_disabled(5, mode != "female")
	atlas_dropdown.set_item_disabled(6, mode != "female")
	atlas_dropdown.set_item_disabled(7, mode != "male")
	atlas_dropdown.set_item_disabled(8, mode != "female")
	if active_atlas_id in ["z_anatomy_male", "hra_v12_male", "visible_human_male_bones"] and mode != "male":
		active_atlas_id = "base"
		atlas_dropdown.select(0)
	if active_atlas_id in ["hubmap_hra_female", "hra_v12_female", "visible_human_female_bones", "visible_human_female_lower_limb_muscles", "hra_v15_female"] and mode != "female":
		active_atlas_id = "base"
		atlas_dropdown.select(0)
	if viewer != null:
		if active_atlas_id == "base":
			viewer.load_body(mode)
		else:
			viewer.load_external_atlas(active_atlas_id)
		_apply_default_layers()
		_apply_depth_step(0)
	_populate_system_filter()
	_refresh_list()
	if selected_key in visible_keys:
		if viewer != null:
			viewer.select_structure(selected_key)
		else:
			_update_detail(catalog.get_entry(selected_key))
	else:
		selected_key = ""
		_save_progress()
	if save:
		_save_progress()

func _apply_depth_step(next_index: int) -> void:
	if DEPTH_STEPS.is_empty():
		return
	depth_step_index = clampi(next_index, 0, DEPTH_STEPS.size() - 1)
	var step: Dictionary = DEPTH_STEPS[depth_step_index]
	var active_layer := str(step.get("system", ""))
	var is_available := bool(step.get("available", false))
	for system_id in layer_controls:
		var enabled := is_available and str(system_id) == active_layer
		var control := layer_controls[system_id] as CheckButton
		control.set_pressed_no_signal(enabled)
		if viewer != null:
			viewer.set_system_visibility(str(system_id), enabled)
	depth_status_label.text = "Capa " + str(depth_step_index + 1) + " de " + str(DEPTH_STEPS.size()) + " · " + str(step.get("label", ""))
	if not is_available:
		model_status.text = "La fuente 3D actual no proporciona una malla independiente del tejido subcutáneo. No se sustituye por geometría inventada."
	elif viewer != null:
		model_status.text = "Explorando capa: " + str(step.get("label", "")) + "."

func _apply_default_layers() -> void:
	var defaults := {
		"skin": true,
		"skeleton": false,
		"muscles": false,
		"organs": false,
		"vessels": false,
		"lymphatic": false,
		"nerves": false,
		"sensory": false,
		"cardiovascular": false,
		"respiratory": false,
		"digestive": false,
		"urinary": false,
		"reproductive": false,
		"endocrine": false
	}
	for system_id in defaults:
		var enabled: bool = defaults[system_id]
		if layer_controls.has(system_id):
			(layer_controls[system_id] as CheckButton).button_pressed = enabled
		if viewer != null:
			viewer.set_system_visibility(system_id, enabled)

func _on_model_status_changed(message: String, ready: bool) -> void:
	model_status.text = message
	model_status.add_theme_color_override(
		"font_color",
		Color("#79d6ad") if ready else Color("#f0bd72")
	)

func _on_search_changed(value: String) -> void:
	search_text = value
	_refresh_list()

func _on_system_changed(index: int) -> void:
	active_system = str(system_dropdown.get_item_metadata(index))
	_refresh_list()

func _refresh_list() -> void:
	if item_list == null or catalog == null:
		return
	item_list.clear()
	visible_keys.clear()
	var matches: Array[Dictionary] = []
	if active_atlas_id == "base":
		if catalog.entries.is_empty():
			return
		matches = catalog.filter_entries(mode, active_system, search_text)
	else:
		var needle := search_text.strip_edges().to_lower()
		for entry in external_entries:
			if active_system != "all" and str(entry.get("system", "")) != active_system:
				continue
			var names: Dictionary = entry.get("names", {})
			var haystack := (str(entry.get("key", "")) + " " + str(names.get("es", "")) + " " + str(names.get("en", "")) + " " + str(names.get("la", ""))).to_lower()
			if not needle.is_empty() and not haystack.contains(needle):
				continue
			matches.append(entry)
	for entry in matches:
		var key := str(entry.get("key", ""))
		var display: String = catalog.get_name(entry)
		if str(entry.get("model_mapping_status", "")) == "info_only_no_mesh":
			display += "  ·  sin malla 3D"
		elif str(entry.get("system", "")) == "joints":
			display += "  ·  punto de referencia"
		item_list.add_item(display)
		item_list.set_item_metadata(item_list.item_count - 1, key)
		visible_keys.append(key)
	if selected_key in visible_keys:
		var index := visible_keys.find(selected_key)
		item_list.select(index)
		_update_detail(catalog.get_entry(selected_key) if active_atlas_id == "base" else _find_external_entry(selected_key))
	elif active_atlas_id != "base":
		var atlas_name := _external_atlas_label(active_atlas_id)
		_set_detail_text("[b]" + atlas_name + "[/b]\n\n" + str(matches.size()) + " estructuras en el filtro actual. Selecciona una para ver su nombre, sistema, nodo 3D y atribución.")
	elif active_system == "all":
		_set_detail_text("Selecciona una estructura en la lista o tócala en el modelo 3D.\n\nEl índice local contiene " + str(catalog.entries.size()) + " entradas, entre estructuras de los modelos y entradas informativas sin malla 3D.")
	else:
		_show_system_overview(active_system)

func _show_system_overview(system_id: String) -> void:
	for system in catalog.systems:
		if str(system.get("id", "")) != system_id:
			continue
		var title := str(system.get("name_es", system_id))
		var description := str(system.get("description", ""))
		var count := int(system.get("catalog_entries", 0))
		var mesh_count := int(system.get("mesh_entries", 0))
		var info_count := int(system.get("info_only_entries", 0))
		var detail_count := int(system.get("detailed_entries", 0))
		var text_value := "[font_size=19][b]" + _escape_bbcode(title) + "[/b][/font_size]\n"
		text_value += _escape_bbcode(description) + "\n\n"
		text_value += "[b]Entradas indexadas:[/b] " + str(count) + "\n"
		text_value += "[b]Estructuras con malla de origen:[/b] " + str(mesh_count) + "\n"
		text_value += "[b]Entradas informativas sin malla:[/b] " + str(info_count) + "\n"
		text_value += "[b]Fichas profundas aprobadas:[/b] " + str(detail_count) + "\n\n"
		text_value += "[color=#e6bd76]La cobertura es parcial. Las entradas sin malla no se pueden seleccionar en 3D, y las fichas profundas deben completarse con fuentes y licencias verificadas.[/color]"
		_set_detail_text(text_value)
		return
	_set_detail_text("No se encontró información del sistema seleccionado.")

func _on_item_selected(index: int) -> void:
	var key := str(item_list.get_item_metadata(index))
	_select_structure(key, true)

func _on_viewer_structure_selected(key: String) -> void:
	if key.is_empty():
		return
	_select_structure(key, false)

func _select_structure(key: String, update_viewer: bool) -> void:
	var entry: Dictionary = catalog.get_entry(key) if active_atlas_id == "base" else _find_external_entry(key)
	if entry.is_empty():
		return
	selected_key = key
	if update_viewer and viewer != null:
		viewer.select_structure(key)
	_update_detail(entry)
	if key in visible_keys:
		item_list.select(visible_keys.find(key))
	_save_progress()

func _update_detail(entry: Dictionary) -> void:
	if active_atlas_id != "base":
		_update_external_detail(entry)
		return
	var key := str(entry.get("key", ""))
	var names: Dictionary = entry.get("names", {})
	var detail: Dictionary = catalog.get_detail(key)
	var output := "[font_size=19][b]" + _escape_bbcode(catalog.get_name(entry)) + "[/b][/font_size]\n"
	output += "[color=#91a7c3]" + _escape_bbcode(str(names.get("la", ""))) + " · " + _escape_bbcode(str(entry.get("label", ""))) + "[/color]\n\n"
	output += "[b]Sistema:[/b] " + _escape_bbcode(str(entry.get("system_label_es", catalog.get_system_label(str(entry.get("system", ""))))))
	output += "\n[b]Categoría:[/b] " + _escape_bbcode(str(entry.get("category", "Anatomía")))
	output += "\n[b]Clave:[/b] " + _escape_bbcode(key)
	if detail.is_empty():
		output += "\n\n[color=#e6bd76]Ficha ampliada pendiente de documentación anatómica y revisión de licencia.[/color]"
		output += "\nLa estructura está indexada en el catálogo local, pero todavía no se han incorporado aquí sus detalles anatómicos verificados."
	else:
		output += "\n\n[b]Descripción[/b]\n" + _escape_bbcode(str(detail.get("description", "")))
		for section in detail.get("sections", []):
			output += "\n\n[b]" + _escape_bbcode(str(section.get("title", ""))) + "[/b]\n"
			for line in section.get("items", []):
				output += "• " + _escape_bbcode(str(line)) + "\n"
		output += "\n[color=#91a7c3]Fuente: " + _escape_bbcode(str(detail.get("source_title", ""))) + "[/color]"
		output += "\n[color=#91a7c3]Licencia: " + _escape_bbcode(str(detail.get("license", ""))) + "[/color]"
		var source_url := str(detail.get("source_url", ""))
		if source_url.begins_with("https://"):
			output += "\n[url=" + source_url + "]Abrir capítulo de referencia[/url]"
		output += "\n[color=#91a7c3]" + _escape_bbcode(str(detail.get("attribution", ""))) + "[/color]"
		var related_ids: Array = detail.get("related_structures", [])
		if not related_ids.is_empty():
			output += "\n\n[b]Estructuras relacionadas[/b]\n"
			for related_value in related_ids:
				var related_key := str(related_value)
				var related_entry: Dictionary = catalog.get_entry(related_key)
				if not related_entry.is_empty():
					output += "[url=atlas://structure/" + related_key + "]" + _escape_bbcode(catalog.get_name(related_entry)) + "[/url]  "
	var external_mesh_options := _external_mesh_options(key)
	if viewer != null:
		if viewer.has_mesh(key):
			output += "\n\n[color=#79d6ad]Malla 3D localizada en el modelo actual.[/color]"
		elif not external_mesh_options.is_empty():
			output += "\n\n[color=#91a7c3]Esta estructura no tiene malla en el modelo base, pero existen nodos 3D verificados en otros atlas.[/color]"
		elif str(entry.get("model_mapping_status", "")) == "info_only_no_mesh":
			output += "\n\n[color=#e6bd76]Todavía no se ha localizado una malla 3D independiente para esta estructura.[/color]"
		elif str(entry.get("system", "")) == "joints":
			output += "\n\n[color=#91a7c3]La fuente base solo proporciona un punto de referencia; no una malla articular independiente.[/color]"
		else:
			output += "\n\n[color=#e6bd76]La malla no se ha localizado en los modelos cargados.[/color]"
	if not external_mesh_options.is_empty():
		output += "\n\n[b]Modelos 3D alternativos verificados[/b]"
		var shown_options := 0
		for mesh_option in external_mesh_options:
			if shown_options >= 4:
				break
			var atlas_id := str(mesh_option.get("atlas_id", ""))
			var external_key := str(mesh_option.get("external_key", ""))
			if atlas_id.is_empty() or external_key.is_empty():
				continue
			var link := "atlas://mesh/" + atlas_id + "/" + external_key
			output += "\n[url=" + link + "]Abrir modelo 3D en " + _escape_bbcode(_external_atlas_label(atlas_id)) + "[/url]"
			shown_options += 1
	var ontology_record := _get_ontology_record(key)
	output += _ontology_detail_text(ontology_record)
	details.clear()
	details.append_text(output)

func _update_external_detail(entry: Dictionary) -> void:
	var names: Dictionary = entry.get("names", {})
	var title := str(names.get("es", names.get("en", entry.get("key", "Estructura"))))
	var output := "[font_size=19][b]" + _escape_bbcode(title) + "[/b][/font_size]\n"
	output += "[color=#91a7c3]" + _escape_bbcode(str(names.get("la", ""))) + " · " + _escape_bbcode(str(names.get("en", ""))) + "[/color]\n\n"
	output += "[b]Sistema:[/b] " + _escape_bbcode(_external_system_label(str(entry.get("system", "")))) + "\n"
	var atlas_labels := {
		"z_anatomy_male": "Z-Anatomy / BodyParts3D",
		"hubmap_hra_female": "HuBMAP / Human Reference Atlas",
		"hra_v12_male": "HRA 3D Reference Object Library v1.2 · masculino",
		"hra_v12_female": "HRA 3D Reference Object Library v1.2 · femenino",
		"visible_human_female_bones": "Visible Human Female / BoneHub · esqueleto individualizado",
		"visible_human_female_lower_limb_muscles": "Visible Human Female / músculos de cadera y miembro inferior · referencia separada",
		"visible_human_male_bones": "Visible Human Male / BoneHub · esqueleto individualizado",
		"hra_v15_female": "HuBMAP / Human Reference Atlas v1.5 · referencia femenina de 866 mallas nombradas"
	}
	output += "[b]Atlas:[/b] " + _escape_bbcode(str(atlas_labels.get(active_atlas_id, active_atlas_id))) + "\n"
	output += "[b]Clave:[/b] " + _escape_bbcode(str(entry.get("key", ""))) + "\n"
	output += "[b]Nombre original (EN):[/b] " + _escape_bbcode(str(names.get("en", ""))) + "\n"
	var source_description := str(entry.get("source_description", "")).strip_edges()
	if not source_description.is_empty():
		output += "\n[b]Descripción anatómica de la fuente[/b]\n" + _escape_bbcode(source_description) + "\n"
	var fma_id := str(entry.get("fma_id", ""))
	if not fma_id.is_empty():
		output += "[b]Identificador FMA:[/b] " + _escape_bbcode(fma_id) + "\n"
	output += "[b]Nodo 3D:[/b] " + _escape_bbcode(str(entry.get("external_node_name", ""))) + "\n"
	var translation_status := str(entry.get("translation_status", "source_spanish"))
	if translation_status in ["latin_or_english_fallback", "english_fallback"]:
		output += "[color=#e6bd76]Nombre español pendiente de equivalencia verificada; se muestra el término de origen.[/color]\n"
	elif translation_status == "ta2_cc_by_sa_4_0":
		output += "[color=#79d6ad]Nomenclatura española vinculada a Terminologia Anatomica 2.[/color]\n"
	elif translation_status == "source_spanish":
		output += "[color=#79d6ad]Nombre español proporcionado por la fuente.[/color]\n"
	var hierarchy: Array = entry.get("hierarchy_path", [])
	if not hierarchy.is_empty():
		output += "[b]Jerarquía anatómica:[/b] " + _escape_bbcode(" › ".join(PackedStringArray(hierarchy))) + "\n"
	var ontology_id := str(entry.get("ontology_id", ""))
	if not ontology_id.is_empty():
		output += "[b]Identificador ontológico:[/b] " + _escape_bbcode(ontology_id) + "\n"
	var representation := str(entry.get("representation_of", ""))
	if not representation.is_empty():
		output += "[b]Representación de:[/b] " + _escape_bbcode(representation) + "\n"
	var parent_group := str(entry.get("parent_node", ""))
	if not parent_group.is_empty() and parent_group != "-":
		output += "[b]Ancla del mapeo de origen:[/b] " + _escape_bbcode(parent_group) + "\n"
	output += "\n[b]Licencia de los modelos:[/b] " + _escape_bbcode(str(external_catalog.get("model_license", external_catalog.get("license", "")))) + "\n"
	output += "[b]Licencia de la tabla de mapeo:[/b] " + _escape_bbcode(str(external_catalog.get("mapping_license", external_catalog.get("license", "")))) + "\n"
	if not str(external_catalog.get("terminology_license", "")).is_empty():
		output += "[b]Licencia de la nomenclatura española:[/b] " + _escape_bbcode(str(external_catalog.get("terminology_license", ""))) + "\n"
	var ontology_atlases: Dictionary = ontology_enrichment.get("atlas_records", {})
	var source_records: Dictionary = ontology_atlases.get(active_atlas_id, {})
	var ontology_record: Dictionary = source_records.get(str(entry.get("key", "")), {})
	var ontology_definition := str(ontology_record.get("definition_en", ""))
	if not ontology_definition.is_empty():
		output += "\n\n[b]Definición anatómica de referencia (inglés):[/b]\n" + _escape_bbcode(ontology_definition)
	var limitations := str(entry.get("limitations", ""))
	if not limitations.is_empty():
		output += "\n\n[color=#e6bd76][b]Limitaciones documentadas de esta fuente:[/b][/color]\n" + _escape_bbcode(limitations)
	var source_path := str(entry.get("source_path", ""))
	if not source_path.is_empty():
		output += "\n[b]Archivo fuente:[/b] " + _escape_bbcode(source_path)
	var source_sha := str(entry.get("source_sha256", ""))
	if not source_sha.is_empty():
		output += "\n[b]SHA-256 verificado:[/b] " + _escape_bbcode(source_sha)
	var local_detail_key := str(entry.get("base_detail_key", ""))
	if not local_detail_key.is_empty() and catalog != null:
		var local_entry: Dictionary = catalog.get_entry(local_detail_key)
		var local_detail: Dictionary = catalog.get_detail(local_detail_key)
		if not local_entry.is_empty() and not local_detail.is_empty():
			output += "\n\n[color=#79d6ad][b]Ficha anatómica local vinculada por correspondencia verificada[/b][/color]"
			output += "\n[b]Nombre local:[/b] " + _escape_bbcode(catalog.get_name(local_entry))
			output += "\n[b]Descripción[/b]\n" + _escape_bbcode(str(local_detail.get("description", "")))
			for section in local_detail.get("sections", []):
				output += "\n\n[b]" + _escape_bbcode(str(section.get("title", ""))) + "[/b]\n"
				for line in section.get("items", []):
					output += "• " + _escape_bbcode(str(line)) + "\n"
			output += "\n[color=#91a7c3]Fuente de la ficha: " + _escape_bbcode(str(local_detail.get("source_title", ""))) + "[/color]"
	output += "\n[b]Atribución de modelos y mapeo:[/b] " + _escape_bbcode(str(external_catalog.get("attribution", "")))
	if translation_status == "ta2_cc_by_sa_4_0":
		output += "\n[b]Atribución de la nomenclatura TA2:[/b] " + _escape_bbcode(str(external_catalog.get("terminology_attribution", "Z-Anatomy Terminologia Anatomica 2 (TA2.csv), CC BY-SA 4.0.")))
	var local_detail_key := str(entry.get("base_detail_key", ""))
	if local_detail_key.is_empty():
		local_detail_key = str(entry.get("key", ""))
	var local_detail := catalog.get_detail(local_detail_key)
	if not local_detail.is_empty():
		output += "\n\n[b]Ficha anatómica ampliada[/b]\n"
		output += _escape_bbcode(str(local_detail.get("description", "")))
		for section in local_detail.get("sections", []):
			output += "\n\n[b]" + _escape_bbcode(str(section.get("title", ""))) + "[/b]\n"
			for line in section.get("items", []):
				output += "• " + _escape_bbcode(str(line)) + "\n"
	else:
		output += "\n\n[color=#e6bd76]La ficha anatómica profunda de esta estructura todavía necesita documentación específica y revisión. La jerarquía y nomenclatura sí están disponibles offline.[/color]"
	var ontology_record := _get_ontology_record(str(entry.get("key", "")))
	output += _ontology_detail_text(ontology_record)
	details.clear()
	details.append_text(output)

func _load_ta2_spanish_dictionary() -> void:
	ta2_es_by_english.clear()
	ta2_es_by_latin.clear()
	var path := "res://data/ta2_spanish_terms.json"
	if not FileAccess.file_exists(path):
		push_warning("No está disponible el diccionario español TA2 offline.")
		return
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not parsed is Dictionary:
		push_warning("El diccionario TA2 tiene un formato no válido.")
		return
	for row in parsed.get("rows", []):
		if not row is Dictionary:
			continue
		var spanish := str(row.get("es", "")).strip_edges()
		if spanish.is_empty():
			continue
		var english_key := _normalize_term_key(str(row.get("en", "")))
		var latin_key := _normalize_term_key(str(row.get("la", "")))
		if not english_key.is_empty():
			ta2_es_by_english[english_key] = spanish
		if not latin_key.is_empty() and not ta2_es_by_latin.has(latin_key):
			ta2_es_by_latin[latin_key] = spanish

func _normalize_term_key(value: String) -> String:
	var normalized := value.to_lower().strip_edges()
	for character in [".", ",", ";", ":", "-", "_", "(", ")", "[", "]", "'", "/", "\\"]:
		normalized = normalized.replace(character, " ")
	while normalized.contains("  "):
		normalized = normalized.replace("  ", " ")
	return normalized.strip_edges()

func _translate_ta2_name(english: String, latin: String) -> String:
	var result := str(ta2_es_by_english.get(_normalize_term_key(english), ""))
	if result.is_empty():
		result = str(ta2_es_by_latin.get(_normalize_term_key(latin), ""))
	if result.is_empty():
		return ""
	var lower_english := english.to_lower()
	if lower_english.contains("(left)") or lower_english.ends_with(" left"):
		result += " (lado izquierdo)"
	elif lower_english.contains("(right)") or lower_english.ends_with(" right"):
		result += " (lado derecho)"
	return result

func _load_ontology_enrichment() -> void:
	ontology_enrichment.clear()
	var path := "res://data/anatomy_ontology_enrichment.json"
	if not FileAccess.file_exists(path):
		return
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if parsed is Dictionary:
		ontology_enrichment = parsed.get("atlas_records", {})

func _get_ontology_record(key: String) -> Dictionary:
	var atlas_key := active_atlas_id
	if active_atlas_id == "base":
		atlas_key = "base_male" if mode == "male" else "base_female"
	var atlas_records: Dictionary = ontology_enrichment.get(atlas_key, {})
	var record: Variant = atlas_records.get(key, {})
	return record if record is Dictionary else {}

func _ontology_detail_text(record: Dictionary) -> String:
	if record.is_empty():
		return ""
	var output := "\n\n[b]Referencia anatómica UBERON[/b]\n"
	output += "[b]ID:[/b] " + _escape_bbcode(str(record.get("uberon_id", ""))) + "\n"
	var definition := str(record.get("definition_en", ""))
	if not definition.is_empty():
		output += "[b]Definición original (EN):[/b] " + _escape_bbcode(definition) + "\n"
	var parents: Array = record.get("parents", [])
	if not parents.is_empty():
		output += "[b]Relaciones jerárquicas verificadas:[/b]\n"
		for parent in parents.slice(0, 6):
			output += "• " + _escape_bbcode(str(parent.get("relation", "is_a"))) + ": "
			output += _escape_bbcode(str(parent.get("name", parent.get("id", "")))) + "\n"
	output += "[color=#91a7c3]Fuente: Uberon multi-species anatomy ontology · CC BY 3.0. La definición se conserva en su idioma original; no se presenta como traducción española revisada.[/color]"
	return output

func _set_detail_text(text_value: String) -> void:
	if details == null:
		return
	details.clear()
	details.append_text(text_value)

func _escape_bbcode(value: String) -> String:
	return value.replace("[", "[lb]").replace("]", "[rb]")

func _on_details_meta_clicked(meta: Variant) -> void:
	var url := str(meta)
	if url.begins_with("https://"):
		OS.shell_open(url)
	elif url.begins_with("atlas://structure/"):
		var key := url.trim_prefix("atlas://structure/")
		_select_structure(key, true)
	elif url.begins_with("atlas://mesh/"):
		var route := url.trim_prefix("atlas://mesh/").split("/", false)
		if route.size() == 2:
			_activate_external_mesh(route[0], route[1])

func _activate_external_mesh(atlas_id: String, external_key: String) -> void:
	for index in range(atlas_dropdown.get_item_count()):
		if str(atlas_dropdown.get_item_metadata(index)) != atlas_id:
			continue
		if atlas_dropdown.is_item_disabled(index):
			model_status.text = "Ese atlas 3D no corresponde al modelo anatómico seleccionado."
			return
		atlas_dropdown.select(index)
		_load_selected_atlas(atlas_id)
		if viewer == null or not viewer.has_mesh(external_key):
			model_status.text = "El atlas reconoce la estructura, pero no pudo cargar su malla 3D."
			return
		_select_structure(external_key, true)
		return
	model_status.text = "No se encontró un atlas 3D compatible para esta estructura."

func _create_tutor_window() -> void:
	tutor_window = Window.new()
	tutor_window.title = "Tutor de anatomía"
	tutor_window.size = Vector2i(360, 620)
	tutor_window.visible = false
	tutor_window.close_requested.connect(func(): tutor_window.hide())
	add_child(tutor_window)

	var box := VBoxContainer.new()
	box.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	box.add_theme_constant_override("separation", 10)
	var margins := MarginContainer.new()
	margins.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	margins.add_theme_constant_override("margin_left", 16)
	margins.add_theme_constant_override("margin_top", 16)
	margins.add_theme_constant_override("margin_right", 16)
	margins.add_theme_constant_override("margin_bottom", 16)
	tutor_window.add_child(margins)
	margins.add_child(box)

	var explanation := Label.new()
	explanation.text = "Pregunta sobre anatomía. Sin conexión, el tutor consulta el catálogo local."
	explanation.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	box.add_child(explanation)
	tutor_input = LineEdit.new()
	tutor_input.placeholder_text = "Ej.: ¿Qué partes tiene el corazón?"
	box.add_child(tutor_input)
	var ask := Button.new()
	ask.text = "Consultar"
	ask.pressed.connect(_ask_tutor)
	box.add_child(ask)
	tutor_output = RichTextLabel.new()
	tutor_output.bbcode_enabled = true
	tutor_output.size_flags_vertical = Control.SIZE_EXPAND_FILL
	box.add_child(tutor_output)
	tutor_http = HTTPRequest.new()
	tutor_http.timeout = 18.0
	tutor_http.request_completed.connect(_on_tutor_http_completed)
	box.add_child(tutor_http)

func _open_tutor() -> void:
	if tutor_window != null:
		tutor_window.popup_centered(Vector2i(360, 620))

func _ask_tutor() -> void:
	var question := tutor_input.text.strip_edges()
	if question.is_empty():
		return
	var selected: Dictionary = catalog.get_entry(selected_key) if active_atlas_id == "base" else _find_external_entry(selected_key)
	var payload := {
		"question": question,
		"selected_structure": selected,
		"local_detail": catalog.get_detail(selected_key),
		"atlas_id": active_atlas_id,
		"language": "es"
	}
	if not TUTOR_BACKEND_URL.is_empty():
		var headers := PackedStringArray(["Content-Type: application/json"])
		var err := tutor_http.request(
			TUTOR_BACKEND_URL,
			headers,
			HTTPClient.METHOD_POST,
			JSON.stringify(payload)
		)
		if err == OK:
			tutor_output.text = "Consultando al tutor…"
			return
	_show_local_tutor_answer(question)

func _on_tutor_http_completed(result: int, response_code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	if result != HTTPRequest.RESULT_SUCCESS or response_code < 200 or response_code >= 300:
		_show_local_tutor_answer(tutor_input.text)
		return
	var response: Variant = JSON.parse_string(body.get_string_from_utf8())
	if response is Dictionary and response.has("answer"):
		tutor_output.text = str(response["answer"])
	else:
		_show_local_tutor_answer(tutor_input.text)

func _show_local_tutor_answer(question: String) -> void:
	# Offline tutor: search local names first, then quote only reviewed local
	# fiche content. It never fabricates missing anatomical facts.
	var stop_words := ["que", "qué", "como", "cómo", "tiene", "son", "del", "las", "los", "una", "uno", "para", "sobre", "partes", "funcion", "función", "donde", "dónde", "esta", "está", "cual", "cuál"]
	var normalized := question.to_lower().replace("¿", "").replace("?", "").replace(",", "").replace(".", "")
	var tokens := normalized.split(" ", false)
	var matches: Array[Dictionary] = []
	var seen: Dictionary = {}
	for token in tokens:
		var term := str(token).strip_edges()
		if term.length() < 3 or stop_words.has(term):
			continue
		for entry in catalog.filter_entries(mode, "all", term):
			var key := str(entry.get("key", ""))
			if not seen.has(key):
				seen[key] = true
				matches.append(entry)

	var answer := "[b]Tutor local · modo sin conexión[/b]\n"
	if not selected_key.is_empty():
		var selected_entry: Dictionary = catalog.get_entry(selected_key) if active_atlas_id == "base" else _find_external_entry(selected_key)
		var selected_names: Dictionary = selected_entry.get("names", {})
		var selected_title := catalog.get_name(selected_entry) if active_atlas_id == "base" else str(selected_names.get("es", selected_names.get("en", selected_key)))
		answer += "Estructura seleccionada: [b]" + _escape_bbcode(selected_title) + "[/b].\n"
		var selected_detail := catalog.get_detail(selected_key)
		if not selected_detail.is_empty():
			answer += "\n" + _escape_bbcode(str(selected_detail.get("description", ""))) + "\n"
			for section in selected_detail.get("sections", []):
				answer += "\n[b]" + _escape_bbcode(str(section.get("title", ""))) + "[/b]\n"
				for line in section.get("items", []):
					answer += "• " + _escape_bbcode(str(line)) + "\n"

	var detailed_results := 0
	for entry in matches:
		if detailed_results >= 5:
			break
		var key := str(entry.get("key", ""))
		var detail := catalog.get_detail(key)
		if detail.is_empty():
			continue
		if key == selected_key:
			continue
		answer += "\n[b]" + _escape_bbcode(catalog.get_name(entry)) + "[/b]\n"
		answer += _escape_bbcode(str(detail.get("description", ""))) + "\n"
		for section in detail.get("sections", []):
			answer += "[b]" + _escape_bbcode(str(section.get("title", ""))) + ":[/b] "
			answer += _escape_bbcode(" · ".join(PackedStringArray(section.get("items", [])))) + "\n"
		detailed_results += 1

	if detailed_results == 0 and selected_key.is_empty():
		if not matches.is_empty():
			answer += "\nEncontré estas estructuras en el índice local, pero todavía no tienen una ficha profunda revisada:\n"
			for entry in matches.slice(0, 8):
				answer += "• " + _escape_bbcode(catalog.get_name(entry)) + " (" + _escape_bbcode(str(entry.get("system_label_es", ""))) + ")\n"
		else:
			answer += "\nNo encontré información coincidente en el contenido local. Prueba con el nombre de una estructura o sistema."
	answer += "\n\n[color=#dcb979]El tutor sin conexión solo utiliza fichas revisadas que están guardadas en el dispositivo. Las respuestas generativas de Gemini requieren conexión y un servicio seguro.[/color]"
	tutor_output.text = answer

func _show_about() -> void:
	var dialog := AcceptDialog.new()
	dialog.title = "Información de la aplicación"
	dialog.dialog_text = "ATLAS DE ANATOMÍA\n\npara amorcito de parte de motito que te ama mucho\n\nAtlas educativo en desarrollo. No diagnostica ni sustituye una evaluación profesional.\n\nModelos base Open Anatomy 3D: BodyParts3D © DBCLS (CC BY 4.0); órganos femeninos HRA/HuBMAP (CC BY 4.0); superficie MakeHuman (CC0). Z-Anatomy / BodyParts3D: CC BY-SA 4.0. HRA CCF Reference Object Library v1.2 y su mapeo ASCT+B: CC BY 4.0. Nomenclatura española TA2: Z-Anatomy, CC BY-SA 4.0. Definiciones y relaciones de Uberon: CC BY 3.0. Cada conjunto conserva su licencia y atribución por separado."
	add_child(dialog)
	dialog.confirmed.connect(func(): dialog.queue_free())
	dialog.close_requested.connect(func(): dialog.queue_free())
	dialog.popup_centered()
