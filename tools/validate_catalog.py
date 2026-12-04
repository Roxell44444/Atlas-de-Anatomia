#!/usr/bin/env python3
"""Valida integridad del catálogo offline y las fichas anatómicas versionadas."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read_json(relative: str):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def main() -> None:
    source = read_json("data/open_anatomy_3d_catalog.json")
    localized = read_json("data/anatomy_catalog_es.json")
    details = read_json("data/anatomy_entries.json")
    manifest = read_json("data/open_anatomy_3d_manifest.json")
    ta2 = read_json("data/ta2_spanish_terms.json")

    assert ta2.get("dataset") == "Terminologia Anatomica 2 (TA2)"
    assert ta2.get("license") == "CC BY-SA 4.0"
    assert ta2.get("source_url", "").startswith("https://")
    ta2_rows = ta2.get("rows", [])
    assert len(ta2_rows) >= 7000, f"TA2 español incompleto: {len(ta2_rows)} términos"
    ta2_en = {str(row.get("en", "")).strip().lower(): str(row.get("es", "")).strip()
              for row in ta2_rows if str(row.get("en", "")).strip() and str(row.get("es", "")).strip()}
    ta2_la = {str(row.get("la", "")).strip().lower(): str(row.get("es", "")).strip()
              for row in ta2_rows if str(row.get("la", "")).strip() and str(row.get("es", "")).strip()}

    def normalized_term(value: str) -> str:
        import re
        import unicodedata
        value = unicodedata.normalize("NFKD", value or "")
        value = "".join(ch for ch in value if not unicodedata.combining(ch))
        return " ".join(re.sub(r"[^a-z0-9]+", " ", value.lower()).split())

    ta2_en_norm = {normalized_term(k): v for k, v in ta2_en.items()}
    ta2_la_norm = {normalized_term(k): v for k, v in ta2_la.items()}
    for atlas_id, catalog_path, expected in (
        ("z_anatomy_male", "data/external_atlas_catalog_male_zanatomy.json", 3478),
        ("hubmap_hra_female", "data/external_atlas_catalog_female_hra.json", 264),
    ):
        atlas = read_json(catalog_path)
        structures = atlas.get("structures", [])
        assert len(structures) == expected, f"Recuento distinto en {atlas_id}: {len(structures)}"
        matched = 0
        for item in structures:
            names = item.get("names", {})
            english = str(names.get("en", item.get("name_en", "")))
            latin = str(names.get("la", item.get("ta2_latin", "")))
            if ta2_en_norm.get(normalized_term(english)) or ta2_la_norm.get(normalized_term(latin)):
                matched += 1
        coverage = matched / max(1, len(structures))
        print(f"TA2 español {atlas_id}: {matched}/{len(structures)} ({coverage:.1%})")
        if atlas_id == "hubmap_hra_female":
            assert matched == 264, "El atlas HuBMAP femenino debe tener equivalente español TA2 en sus 264 entradas."
        else:
            assert coverage >= 0.80, "La cobertura de nomenclatura española TA2 de Z-Anatomy es inesperadamente baja."

    # HRA v1.2 uses the official ASCT+B mapping table to connect each node name
    # to the GLB that contains it. Catalogs are built immediately before this test.
    for sex in ("male", "female"):
        atlas_id = f"hra_v12_{sex}"
        atlas_path = f"data/external_atlas_catalog_{atlas_id}.json"
        atlas = read_json(atlas_path)
        structures = atlas.get("structures", [])
        models = atlas.get("models", [])
        model_names = set(models)
        assert atlas.get("license") == "CC BY 4.0"
        assert len(structures) >= 200, f"Catálogo HRA v1.2 inesperadamente pequeño: {atlas_id} ({len(structures)})"
        assert len(models) >= 1, f"Falta el modelo unificado de referencia HRA v1.2: {atlas_id}"
        unified_name = "VH_F_United.glb" if sex == "female" else "VH_M_United.glb"
        assert unified_name in model_names, f"No se está usando el cuerpo de referencia unificado {unified_name}"
        keys = [str(item.get("key", "")) for item in structures]
        assert all(keys), f"Hay claves vacías en {atlas_id}"
        assert len(keys) == len(set(keys)), f"Claves repetidas en {atlas_id}"
        assert all(str(item.get("mesh_file", "")) in model_names for item in structures), (
            f"Una estructura de {atlas_id} apunta a un GLB que no está en el paquete."
        )
        translated = sum(1 for item in structures if str(item.get("names", {}).get("es", "")).strip())
        translation_coverage = translated / len(structures)
        print(f"TA2 español {atlas_id}: {translated}/{len(structures)} ({translation_coverage:.1%})")
        assert translation_coverage >= 0.40, f"La cobertura española TA2 de {atlas_id} es demasiado baja; las equivalencias no verificadas permanecen marcadas como pendientes."
        assert all(str(item.get("node_name", "")).strip() for item in structures)
        print(f"HRA v1.2 {atlas_id}: {len(structures)} estructuras; {len(models)} modelos GLB registrados.")

    external_sources = read_json("data/third_party_anatomy_sources.json")
    source_by_id = {item["id"]: item for item in external_sources["sources"]}
    expected_external_sources = {
        "z_anatomy_male",
        "hubmap_hra_female",
        "voxel_man_sio",
        "visible_human_male_bones",
        "visible_human_female_bones",
        "visible_human_female_lower_limb_muscles",
        "hra_v15_female",
    }
    assert set(source_by_id) == expected_external_sources, (
        f"El registro de atlas externos no coincide: {sorted(source_by_id)}"
    )
    for source_id, expected_sex, expected_count in (
        ("visible_human_male_bones", "male", 142),
        ("visible_human_female_bones", "female", 143),
        ("visible_human_female_lower_limb_muscles", "female", 76),
    ):
        item = source_by_id[source_id]
        assert item["license"] == "CC BY 4.0", f"Licencia inesperada en {source_id}"
        assert item["sex"] == expected_sex, f"Sexo incorrecto en {source_id}"
        assert item["structures"] == expected_count, f"Recuento incorrecto en {source_id}"
        assert item.get("source_repository"), f"Falta la procedencia en {source_id}"
        assert item.get("attribution"), f"Falta la atribución en {source_id}"
        assert item.get("limitations"), f"Faltan las limitaciones en {source_id}"
    hra15 = source_by_id["hra_v15_female"]
    assert hra15["license"] == "CC BY 4.0"
    assert hra15["sex"] == "female"
    assert hra15["structures"] == 866
    assert "10.48539/HBM352.BTSQ.586" in hra15["source_doi"]
    assert "22" in hra15["limitations"]
    assert source_by_id["z_anatomy_male"]["license"] == "CC BY-SA 4.0"
    assert len(source_by_id["z_anatomy_male"]["models"]) == 13
    assert source_by_id["hubmap_hra_female"]["license"] == "CC BY 4.0"
    assert source_by_id["hubmap_hra_female"]["structures"] == 264
    assert len(source_by_id["hubmap_hra_female"]["models"]) == 7
    assert source_by_id["voxel_man_sio"]["license"] == "CC BY 4.0"
    assert source_by_id["voxel_man_sio"]["structures"] == 232
    assert "TIFF" in source_by_id["voxel_man_sio"]["format"]

    project_settings = (ROOT / "project.godot").read_text(encoding="utf-8")
    android_preset = (ROOT / "export_presets.cfg").read_text(encoding="utf-8")
    assert "window/handheld/orientation=1" in project_settings, (
        "La aplicación debe iniciar en orientación vertical (Portrait)."
    )
    assert "window/size/viewport_width=720" in project_settings
    assert "window/size/viewport_height=1280" in project_settings
    assert 'config/icon="res://assets/app_icon.svg"' in project_settings
    assert "screen/orientation=1" in android_preset, (
        "El preset Android debe forzar orientación vertical."
    )
    assert "launcher_icons/main_192x192=" in android_preset
    assert "launcher_icons/adaptive_foreground_432x432=" in android_preset
    for icon_name in (
        "app_icon.svg",
        "app_icon_foreground.svg",
        "app_icon_background.svg",
        "app_icon_monochrome.svg",
    ):
        assert (ROOT / "assets" / icon_name).is_file(), f"Falta el icono {icon_name}"

    source_keys = [item["key"] for item in source]
    localized_keys = [item["key"] for item in localized]
    assert len(source) == 147, f"El catálogo de origen cambió: {len(source)} entradas"
    assert len(source_keys) == len(set(source_keys)), "Claves repetidas en catálogo fuente"
    assert len(localized_keys) == len(set(localized_keys)), "Claves repetidas en catálogo ES"
    assert set(source_keys).issubset(set(localized_keys)), "Faltan claves de la fuente en el catálogo español"
    catalog_keys = set(localized_keys)
    detail_keys = set(details) - {"_metadata"}
    orphan_detail_keys = detail_keys - catalog_keys
    assert not orphan_detail_keys, (
        "Hay fichas anatómicas sin una estructura correspondiente en el catálogo: "
        + ", ".join(sorted(orphan_detail_keys))
    )
    assert all(str(key).strip() for key in detail_keys), "Hay fichas con claves vacías"
    assert len(detail_keys) >= 249, (
        f"Se esperaba conservar al menos 249 fichas anatómicas profundas; hay {len(detail_keys)}"
    )
    catalog_by_key = {str(item["key"]): item for item in localized}
    for detail_key in detail_keys:
        scoped_sex = str(catalog_by_key[detail_key].get("sex", "both"))
        assert scoped_sex in {"both", "male", "female"}, (
            f"Ámbito sexual no válido para la ficha {detail_key}: {scoped_sex}"
        )
    extras = set(localized_keys) - set(source_keys)
    for item in localized:
        if item["key"] in extras:
            assert item.get("model_mapping_status") == "info_only_no_mesh", (
                f"Extra debe declararse sin malla 3D: {item['key']}"
            )
            detail = details.get(item["key"])
            if detail:
                assert item.get("content_status") == "reviewed_educational_sample", (
                    f"Extra con ficha debe declararla como contenido revisado: {item['key']}"
                )
                assert item.get("review_status") == "educational_content_reviewed", (
                    f"Extra con ficha debe separar revisión educativa de disponibilidad de malla: {item['key']}"
                )
                assert detail.get("review_status") == "approved_for_distribution", (
                    f"Ficha informativa sin malla con revisión incompleta: {item['key']}"
                )
            else:
                assert item.get("content_status") == "planned_needs_research", (
                    f"Extra sin ficha debe declarar contenido pendiente: {item['key']}"
                )
                assert item.get("review_status") == "nomenclature_seed_only", (
                    f"Extra sin ficha debe indicar que solo se revisó la nomenclatura: {item['key']}"
                )

    expected_systems = {
        "integumentary", "skeletal", "muscular", "nervous", "endocrine",
        "cardiovascular", "lymphatic_immune", "respiratory", "digestive",
        "urinary", "reproductive", "sensory", "hematologic"
    }
    for item in localized:
        assert item.get("names", {}).get("es", "").strip(), f"Falta traducción: {item['key']}"
        assert item.get("names", {}).get("en", "").strip(), f"Falta nombre inglés: {item['key']}"
        assert item.get("system_label_es", "").strip(), f"Falta sistema traducido: {item['key']}"
        assert item.get("atlas_system_id") in expected_systems, f"Sistema desconocido: {item['key']}"
        assert set(item.get("secondary_system_ids", [])).issubset(expected_systems), (
            f"Sistema secundario desconocido: {item['key']}"
        )
        if item.get("system") == "joints" and item["key"] in set(source_keys):
            assert item["model_mapping_status"] == "anchor_only_no_independent_mesh"
    assert expected_systems.issubset({item["atlas_system_id"] for item in localized}), "Falta un sistema en el índice"
    mesh_entries = [
        item for item in localized
        if item.get("model_mapping_status") not in {
            "info_only_no_mesh", "anchor_only_no_independent_mesh"
        } and item["key"] in set(source_keys)
    ]
    expected_by_sex = {
        sex: sum(1 for item in mesh_entries
                 if item.get("sex", "both") in {"both", sex})
        for sex in ("male", "female")
    }
    assert expected_by_sex == {"male": 128, "female": 133}, (
        f"Conteo inesperado de mallas seleccionables por modelo: {expected_by_sex}"
    )
    assert len(extras) == 116, f"Número inesperado de entradas informativas: {len(extras)}"


    required_expanded_fiches = {
        "lung_r",
        "lung_l",
        "trachea",
        "bronchi",
        "stomach",
        "esophagus",
        "colon",
        "spleen",
        "thymus",
        "brain",
        "brainstem",
        "cerebellum",
        "spinal_cord",
        "skull",
        "spine_cervical",
        "spine_thoracic",
        "spine_lumbar",
        "humerus_l",
        "humerus_r"
    }
    missing_expanded_fiches = required_expanded_fiches - set(details)
    assert not missing_expanded_fiches, (
        "Faltan fichas de la ampliación anatómica: " + ", ".join(sorted(missing_expanded_fiches))
    )
    assert len(details) - 1 >= 44, (
        f"Se esperaban al menos 44 fichas profundas; hay {len(details) - 1}"
    )


    required_muscular_and_sensory_fiches = {
        "abdominal_muscles",
        "back_muscles_l",
        "back_muscles_r",
        "calf_l",
        "calf_r",
        "chest_muscles_l",
        "chest_muscles_r",
        "deltoid_l",
        "deltoid_r",
        "diaphragm",
        "foot_muscles_l",
        "foot_muscles_r",
        "forearm_muscles_l",
        "forearm_muscles_r",
        "gluteal_l",
        "gluteal_r",
        "hamstrings_l",
        "hamstrings_r",
        "hand_muscles_l",
        "hand_muscles_r",
        "iliopsoas_l",
        "iliopsoas_r",
        "adductors_l",
        "adductors_r",
        "intercostals_l",
        "intercostals_r",
        "neck_muscles_l",
        "neck_muscles_r",
        "quadriceps_l",
        "quadriceps_r",
        "rotator_cuff_l",
        "rotator_cuff_r",
        "shin_muscles_l",
        "shin_muscles_r",
        "shoulder_muscles_l",
        "shoulder_muscles_r",
        "trapezius_l",
        "trapezius_r",
        "upper_arm_muscles_l",
        "upper_arm_muscles_r",
        "biceps_brachii_l",
        "biceps_brachii_r",
        "triceps_brachii_l",
        "triceps_brachii_r",
        "gastrocnemius_l",
        "gastrocnemius_r",
        "soleus_l",
        "soleus_r",
        "sternocleidomastoid_l",
        "sternocleidomastoid_r",
        "eye_l",
        "eye_r",
        "retina",
        "cornea",
        "crystalline_lens",
        "cochlea",
        "vestibular_apparatus",
        "olfactory_epithelium",
        "taste_buds"
    }
    missing_muscular_and_sensory_fiches = required_muscular_and_sensory_fiches - set(details)
    assert not missing_muscular_and_sensory_fiches, (
        "Faltan fichas musculares o sensoriales: "
        + ", ".join(sorted(missing_muscular_and_sensory_fiches))
    )
    required_cardio_urinary_endocrine_lymphatic_reproductive_fiches = {
        "aorta",
        "arteries_thorax",
        "arteries_abdomen",
        "arteries_head",
        "arteries_arm_l",
        "arteries_arm_r",
        "arteries_leg_l",
        "arteries_leg_r",
        "arteries_pelvis",
        "carotid_l",
        "carotid_r",
        "coronary_arteries",
        "vena_cava_inferior",
        "pulmonary_vessels",
        "vena_cava_superior",
        "veins_abdomen",
        "veins_thorax",
        "veins_arm_l",
        "veins_arm_r",
        "veins_leg_l",
        "veins_leg_r",
        "veins_pelvis",
        "arterioles",
        "venules",
        "capillaries",
        "hepatic_portal_vein",
        "pulmonary_artery",
        "pulmonary_veins",
        "coronary_veins",
        "lymph",
        "lymphatic_vessels",
        "thoracic_duct",
        "right_lymphatic_duct",
        "palatine_tonsils",
        "pharyngeal_tonsil",
        "peyer_patches",
        "parathyroid_glands",
        "pineal_gland",
        "islets_of_langerhans",
        "endocrine_pancreas",
        "ureter_l",
        "ureter_r",
        "bladder",
        "renal_cortex",
        "renal_medulla",
        "renal_pelvis",
        "nephron",
        "glomerulus",
        "urethra_male",
        "urethra_female",
        "breast_l",
        "breast_r",
        "fallopian_tubes",
        "prostate",
        "epididymis_l",
        "ductus_deferens_l",
        "seminal_vesicle_l",
        "epididymis_r",
        "ductus_deferens_r",
        "seminal_vesicle_r",
        "ejaculatory_ducts",
        "penis",
        "scrotum",
        "cervix",
        "vulva",
        "labia_majora",
        "labia_minora",
        "mammary_gland"
    }
    missing_system_expansion_fiches = required_cardio_urinary_endocrine_lymphatic_reproductive_fiches - set(details)
    assert not missing_system_expansion_fiches, (
        "Faltan fichas de la ampliación cardiovascular, urinaria, endocrina, linfática o reproductiva: "
        + ", ".join(sorted(missing_system_expansion_fiches))
    )
    required_nervous_skeletal_respiratory_digestive_fiches = {
        "cranial_nerves",
        "hypothalamus",
        "cerebrum",
        "thalamus",
        "midbrain",
        "pons",
        "medulla_oblongata",
        "corpus_callosum",
        "spinal_nerves",
        "sciatic_nerve_l",
        "sciatic_nerve_r",
        "brachial_plexus",
        "ankle_l",
        "ankle_r",
        "elbow_l",
        "elbow_r",
        "knee_l",
        "knee_r",
        "shoulder_l",
        "shoulder_r",
        "wrist_l",
        "wrist_r",
        "hip_r",
        "clavicle_l",
        "clavicle_r",
        "scapula_l",
        "scapula_r",
        "forearm_l",
        "forearm_r",
        "hand_l",
        "hand_r",
        "mandible",
        "patella_l",
        "patella_r",
        "pelvis",
        "ribs_l",
        "ribs_r",
        "lower_leg_l",
        "lower_leg_r",
        "radius_l",
        "radius_r",
        "ulna_l",
        "ulna_r",
        "tibia_l",
        "tibia_r",
        "fibula_l",
        "fibula_r",
        "carpal_bones_l",
        "carpal_bones_r",
        "foot_l",
        "foot_r",
        "tarsal_bones_l",
        "tarsal_bones_r",
        "teeth",
        "sternum",
        "larynx",
        "nasal_cavity",
        "paranasal_sinuses",
        "bronchioles",
        "pulmonary_alveoli",
        "pleura",
        "epiglottis",
        "respiratory_mucosa",
        "appendix",
        "pharynx",
        "salivary_glands",
        "tongue",
        "oral_cavity",
        "duodenum",
        "jejunum",
        "ileum",
        "cecum",
        "rectum",
        "anal_canal",
        "mesentery",
        "greater_omentum",
        "lesser_omentum",
        "bile_duct"
    }
    missing_anatomy_system_fiches = required_nervous_skeletal_respiratory_digestive_fiches - set(details)
    assert not missing_anatomy_system_fiches, (
        "Faltan fichas nerviosas, esqueléticas, respiratorias o digestivas: "
        + ", ".join(sorted(missing_anatomy_system_fiches))
    )
    assert len(details) - 1 >= 249, (
        f"Se esperaban al menos 249 fichas profundas; hay {len(details) - 1}"
    )

    metadata = details.get("_metadata", {})
    assert metadata.get("commercial_use_clearance_required") is True, (
        "El catálogo de fichas debe exigir revisión de licencia antes de distribución."
    )
    allowed_licenses = {"CC BY 4.0", "CC0 1.0", "Public Domain"}
    for key, detail in details.items():
        if key == "_metadata":
            continue
        assert key == detail.get("id"), f"ID interno incorrecto en {key}"
        assert detail.get("description", "").strip(), f"Falta descripción en {key}"
        assert detail.get("source_url", "").startswith("https://"), f"Falta fuente en {key}"
        assert detail.get("license") in allowed_licenses, f"Licencia no aprobada: {key}"
        assert detail.get("sections"), f"Ficha sin apartados: {key}"
        assert detail.get("review_status") == "approved_for_distribution", (
            f"Ficha pendiente de revisión: {key}"
        )
        assert detail.get("source_license") == "CC BY 4.0", (
            f"Fuente con licencia no aprobada: {key}"
        )
        source_edition = detail.get("source_edition", "")
        if "Douglas College Human Anatomy & Physiology" in source_edition or "Douglas College Human Anatomy and Physiology" in source_edition:
            assert "Download for free at https://pressbooks.bccampus.ca/dcbiol" in detail.get("attribution", ""), (
                f"Falta atribución digital obligatoria de Douglas College: {key}"
            )
        elif "Journal of Anatomy" in source_edition:
            assert key == "pelvic_floor", f"Fuente científica adicional no registrada para esta ficha: {key}"
            assert "10.1111/joa.13968" in source_edition and "PMC10862148" in detail.get("source_url", ""), (
                f"Referencia bibliográfica no verificada para {key}"
            )
            assert "Muro S" in detail.get("attribution", "") and "CC BY 4.0" in detail.get("attribution", ""), (
                f"Falta atribución CC BY 4.0 de la fuente científica: {key}"
            )
        else:
            raise AssertionError(f"Fuente educativa no autorizada o sin perfil de licencia: {key}")
        assert detail.get("content_origin") == "original_spanish_paraphrase", (
            f"Origen del contenido no declarado: {key}"
        )

    assert len(manifest.get("models", [])) == 2, "Deben existir modelos masculino y femenino"
    for model in manifest["models"]:
        assert model["license"] == "CC BY 4.0"
        assert model["download_url"].startswith("https://")
        assert model["upstream_git_blob_sha1"]

    print(
        "VALIDACIÓN CORRECTA: "
        f"{len(source)} mallas/hotspots de origen, {len(localized)} entradas indexadas "
        f"({len(extras)} informativas sin malla), 13 sistemas, "
        f"{len(details) - 1} fichas educativas con fuentes, 2 modelos declarados."
    )


if __name__ == "__main__":
    main()
