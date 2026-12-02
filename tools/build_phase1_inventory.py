#!/usr/bin/env python3
"""Build a reproducible Phase 1 anatomy coverage inventory (catalog vs meshes vs fiches)."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DOCS = ROOT / "docs"

ATLAS_FILES = {
    "z_anatomy_male": "external_atlas_catalog_male_zanatomy.json",
    "hubmap_hra_female": "external_atlas_catalog_female_hra.json",
    "hra_v12_male": "external_atlas_catalog_hra_v12_male.json",
    "hra_v12_female": "external_atlas_catalog_hra_v12_female.json",
    "visible_human_male_bones": "external_atlas_catalog_visible_human_male_bones.json",
    "visible_human_female_bones": "external_atlas_catalog_visible_human_female_bones.json",
    "visible_human_female_lower_limb_muscles": "external_atlas_catalog_visible_human_female_lower_limb_muscles.json",
    "hra_v15_female": "external_atlas_catalog_hra_v15_female.json",
}


def read_json(path: Path):
    if not path.is_file():
        raise SystemExit(f"FALLO: falta el archivo requerido: {path.relative_to(ROOT)}")
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    source = read_json(DATA / "open_anatomy_3d_catalog.json")
    localized = read_json(DATA / "anatomy_catalog_es.json")
    details = read_json(DATA / "anatomy_entries.json")
    source_registry = read_json(DATA / "third_party_anatomy_sources.json")
    source_by_id = {row["id"]: row for row in source_registry["sources"]}
    source_keys = {str(row["key"]) for row in source}
    detail_keys = set(details) - {"_metadata"}
    local_rows = {str(row["key"]): row for row in localized}

    # Freeze the currently audited baseline so a source/catalog change cannot
    # silently make the published coverage report look healthier or worse.
    expected_counts = {
        "source_catalog": 147,
        "localized_catalog": 263,
        "deep_fiches": 249,
        "information_only": 116,
        "information_only_with_fiche": 103,
        "information_only_pending_fiche": 13,
        "catalog_without_fiche": 14,
    }
    info_only_keys = {
        str(row["key"]) for row in localized
        if row.get("model_mapping_status") == "info_only_no_mesh"
    }
    missing_fiche_keys = set(local_rows) - detail_keys
    info_only_with_fiche = info_only_keys & detail_keys
    info_only_pending = info_only_keys - detail_keys
    observed_counts = {
        "source_catalog": len(source),
        "localized_catalog": len(localized),
        "deep_fiches": len(detail_keys),
        "information_only": len(info_only_keys),
        "information_only_with_fiche": len(info_only_with_fiche),
        "information_only_pending_fiche": len(info_only_pending),
        "catalog_without_fiche": len(missing_fiche_keys),
    }
    if observed_counts != expected_counts:
        raise SystemExit(
            "FALLO: cambió la cobertura auditada del catálogo/fichas. "
            f"Esperado={expected_counts}; observado={observed_counts}"
        )
    if not info_only_pending <= missing_fiche_keys or len(missing_fiche_keys - info_only_pending) != 1:
        raise SystemExit(
            "FALLO: la distribución de las 14 fichas pendientes cambió; "
            "se esperaban 13 entradas informativas y 1 entrada de la fuente base."
        )

    expected_base_meshes = {"male": 128, "female": 133}
    sex_report = {}
    system_report = {}
    crosswalk = read_json(DATA / "anatomy_mesh_crosswalk.json")
    for sex in ("male", "female"):
        rows = [
            row for row in localized
            if str(row.get("sex", "both")) in {"both", sex}
        ]
        source_mesh_rows = [
            row for row in rows
            if row["key"] in source_keys
            and row.get("model_mapping_status") not in {
                "info_only_no_mesh", "anchor_only_no_independent_mesh"
            }
        ]
        info_only = [row for row in rows if row.get("model_mapping_status") == "info_only_no_mesh"]
        anchors = [row for row in rows if row.get("model_mapping_status") == "anchor_only_no_independent_mesh"]
        fiche_rows = [row for row in rows if row["key"] in detail_keys]
        verified = crosswalk.get("coverage", {}).get(sex, {})
        mapped = sum(1 for item in verified.values() if item.get("status") == "mapped")
        unmapped = sum(1 for item in verified.values() if item.get("status") == "not_mapped")
        assert len(source_mesh_rows) == expected_base_meshes[sex], (
            f"Conteo base {sex}: {len(source_mesh_rows)}; esperado {expected_base_meshes[sex]}"
        )
        assert mapped + unmapped == len(verified) and len(verified) > 0, (
            f"Cobertura externa no verificable para {sex}"
        )
        sex_report[sex] = {
            "catalog_entries_in_scope": len(rows),
            "base_model_selectable_meshes": len(source_mesh_rows),
            "information_only_without_mesh": len(info_only),
            "anatomical_anchors_without_independent_mesh": len(anchors),
            "deep_fiches_linked_by_local_key": len(fiche_rows),
            "catalog_entries_without_deep_fiche": len(rows) - len(fiche_rows),
            "structures_with_verified_external_mesh": mapped,
            "structures_without_verified_external_mesh": unmapped,
            "external_mesh_coverage_percent": round(100 * mapped / max(1, len(verified)), 1),
        }
        by_system = {}
        for row in rows:
            system = str(row.get("atlas_system_id", row.get("system", "unclassified")))
            group = by_system.setdefault(system, {
                "catalog_entries": 0,
                "base_meshes": 0,
                "information_only": 0,
                "anchors_without_mesh": 0,
                "deep_fiches": 0,
            })
            group["catalog_entries"] += 1
            if row["key"] in source_keys and row.get("model_mapping_status") not in {
                "info_only_no_mesh", "anchor_only_no_independent_mesh"
            }:
                group["base_meshes"] += 1
            if row.get("model_mapping_status") == "info_only_no_mesh":
                group["information_only"] += 1
            if row.get("model_mapping_status") == "anchor_only_no_independent_mesh":
                group["anchors_without_mesh"] += 1
            if row["key"] in detail_keys:
                group["deep_fiches"] += 1
        system_report[sex] = dict(sorted(by_system.items()))

    atlas_report = {}
    for atlas_id, filename in ATLAS_FILES.items():
        path = DATA / filename
        if not path.is_file():
            raise SystemExit(f"FALLO: catálogo externo no generado: {filename}")
        catalog = read_json(path)
        structures = catalog.get("structures", catalog.get("organs", []))
        registered = source_by_id.get(atlas_id, {})
        declared_count = registered.get("structures")
        if declared_count is not None and len(structures) != int(declared_count):
            raise SystemExit(
                f"FALLO: {atlas_id} contiene {len(structures)} estructuras; "
                f"el registro declara {declared_count}"
            )
        atlas_report[atlas_id] = {
            "name": registered.get("name", catalog.get("name", atlas_id)),
            "sex": registered.get("sex", catalog.get("sex", "not_declared")),
            "structures_with_catalog_entry": len(structures),
            "license": registered.get("license", catalog.get("license", catalog.get("model_license", "not_declared"))),
            "coverage": registered.get("coverage", catalog.get("coverage", "Referencia anatómica independiente")),
            "limitations": registered.get("limitations", catalog.get("limitations", "")),
            "models": len(catalog.get("models", [])),
        }

    inventory = {
        "schema_version": 1,
        "report_type": "phase_1_anatomy_coverage",
        "principle": "Do not add counts across independent atlases; subjects and coordinate frames may differ.",
        "base_catalog": {
            "source_entries": len(source),
            "localized_catalog_entries": len(localized),
            "extra_information_entries": len(localized) - len(source),
            "deep_fiches": len(detail_keys),
            "systems": 13,
        },
        "by_sex": sex_report,
        "by_system": system_report,
        "independent_external_atlases": atlas_report,
        "quality_gates": {
            "male_and_female_base_models_separately_counted": True,
            "external_mesh_counts_checked_against_source_registry": True,
            "atlas_coordinate_frames_kept_separate": True,
            "catalog_presence_is_not_equivalent_to_mesh_presence": True,
            "deep_fiche_presence_is_not_equivalent_to_mesh_presence": True,
        },
        "known_gaps": [
            "The base model has 128 selectable meshes in male mode and 133 in female mode; this is not full human anatomy coverage.",
            "Information-only catalog entries and anchor points are not independent selectable 3D meshes.",
            "The 76 female lower-limb muscle meshes cover hip, thigh and leg only; they do not complete female musculature.",
            "BoneHub male/female bone atlases are independent reference specimens and retain source-specific anatomical limitations.",
            "VOXEL-MAN has 232 labeled volume objects but is not yet a surface-mesh atlas integrated into the viewer.",
            "A source atlas entry, ontology term or fiche does not prove that the corresponding structure has a selectable mesh in every body model.",
            "No combined total is reported across atlases because some depict different specimens and coordinate systems."
        ],
    }
    (DATA / "phase1_anatomy_inventory.json").write_text(
        json.dumps(inventory, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    lines = [
        "# Inventario anatómico — Fase 1",
        "",
        "> Informe generado automáticamente por `tools/build_phase1_inventory.py` durante CI. "
        "Los recuentos describen catálogos y mallas de fuentes concretas; no equivalen a una "
        "declaración de anatomía humana completa.",
        "",
        "## Catálogo base",
        "",
        f"- Entradas de la fuente Open Anatomy 3D: **{len(source)}**.",
        f"- Entradas del catálogo localizado: **{len(localized)}**.",
        f"- Entradas informativas adicionales: **{len(localized) - len(source)}**.",
        f"- Fichas anatómicas profundas con fuente: **{len(detail_keys)}**.",
        "",
        "## Cobertura por modelo base",
        "",
        "| Indicador | Masculino | Femenino |",
        "|---|---:|---:|",
    ]
    fields = [
        ("Entradas de catálogo en alcance", "catalog_entries_in_scope"),
        ("Mallas seleccionables del modelo base", "base_model_selectable_meshes"),
        ("Entradas informativas sin malla", "information_only_without_mesh"),
        ("Puntos de referencia sin malla propia", "anatomical_anchors_without_independent_mesh"),
        ("Fichas profundas vinculadas por clave", "deep_fiches_linked_by_local_key"),
        ("Entradas sin ficha profunda", "catalog_entries_without_deep_fiche"),
        ("Estructuras con malla externa verificada", "structures_with_verified_external_mesh"),
        ("Estructuras sin malla externa verificada", "structures_without_verified_external_mesh"),
        ("Cobertura externa verificada (%)", "external_mesh_coverage_percent"),
    ]
    for label, key in fields:
        lines.append(f"| {label} | {sex_report['male'][key]} | {sex_report['female'][key]} |")
    lines += [
        "",
        "## Catálogos por sistema",
        "",
        "| Sistema | Sexo | Entradas | Mallas base | Informativas | Anclas | Fichas profundas |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    all_systems = sorted(set(system_report["male"]) | set(system_report["female"]))
    for system in all_systems:
        for sex in ("male", "female"):
            group = system_report[sex].get(system, {})
            lines.append(
                f"| {system} | {sex} | {group.get('catalog_entries', 0)} | "
                f"{group.get('base_meshes', 0)} | {group.get('information_only', 0)} | "
                f"{group.get('anchors_without_mesh', 0)} | {group.get('deep_fiches', 0)} |"
            )
    lines += [
        "",
        "## Atlas externos independientes",
        "",
        "| Atlas | Sexo | Estructuras con registro | Modelos GLB | Licencia |",
        "|---|---|---:|---:|---|",
    ]
    for atlas_id, row in atlas_report.items():
        lines.append(
            f"| {row['name']} (`{atlas_id}`) | {row['sex']} | "
            f"{row['structures_with_catalog_entry']} | {row['models']} | {row['license']} |"
        )
        if row["limitations"]:
            lines.append(f"  - Limitaciones: {row['limitations']}")
    lines += [
        "",
        "## Brechas conocidas",
        "",
    ]
    lines.extend(f"- {gap}" for gap in inventory["known_gaps"])
    lines += [
        "",
        "## Criterio de lectura",
        "",
        "- **Catálogo**: la estructura está indexada y puede tener una ficha informativa.",
        "- **Malla**: existe geometría 3D en una fuente concreta.",
        "- **Seleccionable**: el runtime ha verificado que el nodo de esa malla se puede localizar y seleccionar.",
        "- **Ficha profunda**: existe contenido anatómico estructurado con fuente y atribución.",
        "- Estos estados se validan por separado. No se extrapola la presencia de una estructura entre sexos ni entre atlas independientes.",
        "",
        "## Registro de fuentes y licencias",
        "",
        "Las atribuciones completas y restricciones de cada fuente se mantienen en "
        "`data/third_party_anatomy_sources.json` y `docs/LICENCIAS_Y_MODELOS_3D_EXTERNOS.md`. "
        "Este informe no sustituye esos avisos.",
        "",
    ]
    (DOCS / "INVENTARIO_ANATOMICO_FASE1.md").write_text("\n".join(lines), encoding="utf-8")
    print(
        "INVENTARIO FASE 1 CORRECTO: "
        f"catálogo {len(localized)}, fichas profundas {len(detail_keys)}, "
        f"mallas base masculino/femenino {expected_base_meshes}, "
        f"{len(atlas_report)} atlas externos verificados."
    )


if __name__ == "__main__":
    main()
