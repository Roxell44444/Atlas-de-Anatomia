#!/usr/bin/env python3
"""Build an exact, sex-aware crosswalk from local anatomy keys to licensed 3D nodes.

Only ontology-ID or exact English/Latin name matches are accepted. Laterality
must agree. Ambiguous, missing, or composite matches remain explicitly unmapped.
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL_CATALOG = ROOT / "data" / "anatomy_catalog_es.json"
ONTOLOGY = ROOT / "data" / "anatomy_ontology_enrichment.json"
OUTPUT = ROOT / "data" / "anatomy_mesh_crosswalk.json"

ATLAS_PATHS = {
    "z_anatomy_male": ROOT / "data" / "external_atlas_catalog_male_zanatomy.json",
    "hubmap_hra_female": ROOT / "data" / "external_atlas_catalog_female_hra.json",
    "hra_v12_male": ROOT / "data" / "external_atlas_catalog_hra_v12_male.json",
    "hra_v12_female": ROOT / "data" / "external_atlas_catalog_hra_v12_female.json",
    "visible_human_female_bones": ROOT / "data" / "external_atlas_catalog_visible_human_female_bones.json",
    "visible_human_female_lower_limb_muscles": ROOT / "data" / "external_atlas_catalog_visible_human_female_lower_limb_muscles.json",
    "visible_human_male_bones": ROOT / "data" / "external_atlas_catalog_visible_human_male_bones.json",
    "hra_v15_female": ROOT / "data" / "external_atlas_catalog_hra_v15_female.json",
}
ALLOWED_LICENSES = {"CC BY 4.0", "CC BY-SA 4.0", "CC0 1.0", "Public Domain"}


def read_json(path: Path):
    if not path.is_file():
        raise RuntimeError(f"Falta el archivo necesario para el cruce 3D: {path.relative_to(ROOT)}")
    return json.loads(path.read_text(encoding="utf-8"))


def normalize(value: str) -> str:
    value = unicodedata.normalize("NFKD", value or "")
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = value.lower()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def side_hint(values: list[str]) -> str:
    sides: set[str] = set()
    for value in values:
        raw = str(value or "").strip().lower()
        if not raw:
            continue
        if re.search(r"(^|[^a-z])left([^a-z]|$)", raw) or re.search(r"(?:^|[_\s])l$", raw):
            sides.add("left")
        if re.search(r"(^|[^a-z])right([^a-z]|$)", raw) or re.search(r"(?:^|[_\s])r$", raw):
            sides.add("right")
    return next(iter(sides)) if len(sides) == 1 else ""


def aliases(item: dict) -> set[str]:
    names = item.get("names", {}) if isinstance(item.get("names"), dict) else {}
    values = [
        names.get("en", ""),
        names.get("la", ""),
        item.get("label", ""),
        item.get("name_en", ""),
        item.get("ta2_latin", ""),
    ]
    return {normalize(str(value)) for value in values if normalize(str(value))}


def sex_allowed(item: dict, sex: str) -> bool:
    return str(item.get("sex", "both")) in {"both", sex}


def source_entries(path: Path) -> tuple[dict, list[dict]]:
    data = read_json(path)
    if not isinstance(data, dict):
        raise RuntimeError(f"El catálogo externo no es un objeto JSON: {path.name}")
    entries = data.get("structures", data.get("organs", []))
    if not isinstance(entries, list):
        raise RuntimeError(f"El catálogo externo no contiene una lista de estructuras: {path.name}")
    return data, [row for row in entries if isinstance(row, dict)]


def build() -> dict:
    catalog = read_json(LOCAL_CATALOG)
    ontology = read_json(ONTOLOGY)
    local_keys = {str(row.get("key", "")) for row in catalog if row.get("key")}
    atlas_records = ontology.get("atlas_records", {})
    if not isinstance(atlas_records, dict):
        raise RuntimeError("El índice de ontología no contiene atlas_records.")

    local_by_sex: dict[str, list[dict]] = {
        "male": [row for row in catalog if sex_allowed(row, "male")],
        "female": [row for row in catalog if sex_allowed(row, "female")],
    }
    local_ontology = {
        "male": atlas_records.get("local_male", {}),
        "female": atlas_records.get("local_female", {}),
    }
    for sex in ("male", "female"):
        if not isinstance(local_ontology[sex], dict):
            raise RuntimeError(f"Falta la cobertura de ontología local para {sex}.")
        if not local_ontology[sex]:
            raise RuntimeError(f"El cruce UBERON local está vacío para {sex}.")

    external_to_local: dict[str, dict[str, dict]] = {}
    local_to_external: dict[str, dict[str, list[dict]]] = {"male": {}, "female": {}}
    coverage: dict[str, dict[str, dict]] = {"male": {}, "female": {}}
    atlas_summaries: dict[str, dict] = {}

    for sex in ("male", "female"):
        for local in local_by_sex[sex]:
            key = str(local["key"])
            coverage[sex][key] = {
                "status": "not_mapped",
                "matches": [],
                "local_uberon_id": str(local_ontology[sex].get(key, {}).get("uberon_id", "")),
                "reason": "No se encontró un nodo 3D de fuente abierta con identidad anatómica y lateralidad inequívocas.",
            }

    for atlas_id, path in ATLAS_PATHS.items():
        data, entries = source_entries(path)
        atlas_sex = str(data.get("sex", ""))
        if atlas_sex not in {"male", "female"}:
            atlas_sex = "male" if atlas_id.endswith("_male") else "female"
        model_license = str(data.get("model_license", data.get("license", "")))
        if model_license not in ALLOWED_LICENSES:
            raise RuntimeError(f"Licencia no permitida para el atlas {atlas_id}: {model_license}")
        source_ontology = atlas_records.get(atlas_id, {})
        if not isinstance(source_ontology, dict):
            source_ontology = {}

        local_rows = local_by_sex[atlas_sex]
        local_records = local_ontology[atlas_sex]
        local_by_uberon: dict[str, list[dict]] = defaultdict(list)
        local_by_alias: dict[str, list[dict]] = defaultdict(list)
        for local in local_rows:
            key = str(local["key"])
            record = local_records.get(key, {})
            uberon_id = str(record.get("uberon_id", ""))
            if uberon_id:
                local_by_uberon[uberon_id].append(local)
            for alias in aliases(local):
                local_by_alias[alias].append(local)

        atlas_map: dict[str, dict] = {}
        linked_local_keys: set[str] = set()
        linked_entries = 0
        ambiguous_entries = 0
        no_identity_entries = 0
        for external in entries:
            external_key = str(external.get("key", external.get("organ_id", ""))).strip()
            node_name = str(external.get("node_name", external.get("node", ""))).strip()
            mesh_file = str(external.get("mesh_file", "")).strip()
            if not external_key or not node_name or not mesh_file:
                no_identity_entries += 1
                continue

            external_names = external.get("names", {}) if isinstance(external.get("names"), dict) else {}
            external_record = source_ontology.get(external_key, {})
            external_uberon = str(external_record.get("uberon_id", ""))
            external_side = side_hint([
                external_key, node_name, str(external_names.get("en", "")),
                str(external_names.get("la", "")), str(external.get("label", "")),
            ])

            candidates: list[dict] = []
            method = ""
            if external_uberon:
                candidates = list(local_by_uberon.get(external_uberon, []))
                method = "exact_uberon_id"
            if not candidates:
                external_aliases = {
                    normalize(str(value))
                    for value in [
                        external_names.get("en", ""),
                        external_names.get("la", ""),
                        external.get("label", ""),
                    ]
                    if normalize(str(value))
                }
                if external_aliases:
                    exact = {
                        str(local["key"]): local
                        for alias in external_aliases
                        for local in local_by_alias.get(alias, [])
                    }
                    candidates = list(exact.values())
                    method = "exact_english_or_latin_label"

            filtered = []
            for local in candidates:
                local_key = str(local["key"])
                local_names = local.get("names", {}) if isinstance(local.get("names"), dict) else {}
                local_side = side_hint([
                    local_key, str(local_names.get("en", "")),
                    str(local_names.get("es", "")), str(local_names.get("la", "")),
                ])
                if local_side and local_side != external_side:
                    continue
                if external_side and not local_side:
                    # A non-lateralized local concept may represent both sides,
                    # but only when the local catalog has no side-specific sibling.
                    related = local_by_uberon.get(external_uberon, [])
                    has_lateral_siblings = any(
                        side_hint([
                            str(candidate.get("key", "")),
                            str((candidate.get("names", {}) or {}).get("en", "")),
                            str((candidate.get("names", {}) or {}).get("la", "")),
                        ])
                        for candidate in related
                        if str(candidate.get("key", "")) != local_key
                    )
                    if has_lateral_siblings:
                        continue
                filtered.append(local)

            if len(filtered) != 1:
                if len(filtered) > 1:
                    ambiguous_entries += 1
                continue

            local = filtered[0]
            local_key = str(local["key"])
            record = {
                "local_key": local_key,
                "external_key": external_key,
                "node_name": node_name,
                "mesh_file": mesh_file,
                "uberon_id": external_uberon or str(local_records.get(local_key, {}).get("uberon_id", "")),
                "match_method": method,
                "model_license": model_license,
                "atlas_sex": atlas_sex,
            }
            atlas_map[external_key] = record
            match_record = {
                "atlas_id": atlas_id,
                "external_key": external_key,
                "node_name": node_name,
                "mesh_file": mesh_file,
                "uberon_id": record["uberon_id"],
                "match_method": method,
                "model_license": model_license,
            }
            local_to_external[atlas_sex].setdefault(local_key, []).append(match_record)
            coverage[atlas_sex][local_key]["matches"].append(match_record)
            coverage[atlas_sex][local_key]["status"] = "mapped"
            coverage[atlas_sex][local_key]["reason"] = ""
            linked_local_keys.add(local_key)
            linked_entries += 1

        external_to_local[atlas_id] = atlas_map
        atlas_summaries[atlas_id] = {
            "sex": atlas_sex,
            "license": model_license,
            "catalog_mesh_entries": len(entries),
            "linked_external_nodes": linked_entries,
            "unique_local_keys_covered": len(linked_local_keys),
            "ambiguous_external_nodes": ambiguous_entries,
            "nodes_without_mesh_identity": no_identity_entries,
        }

    system_summaries: dict[str, dict] = {}
    for sex in ("male", "female"):
        for local in local_by_sex[sex]:
            system_id = str(local.get("atlas_system_id", "unknown"))
            row = system_summaries.setdefault(sex, {}).setdefault(
                system_id, {"catalog_entries": 0, "mapped_entries": 0}
            )
            row["catalog_entries"] += 1
            if coverage[sex][str(local["key"])]["status"] == "mapped":
                row["mapped_entries"] += 1

    return {
        "schema_version": 1,
        "purpose": "Verified crosswalk from local anatomy catalogue keys to actual mesh-bearing nodes in separate licensed 3D atlases.",
        "mapping_basis": [
            "Exact UBERON ontology identifier shared by local structure and external atlas node.",
            "Exact English or Latin anatomical label only when ontology identity is unavailable.",
            "Laterality and atlas sex must agree; ambiguous relationships are left unmapped.",
        ],
        "coordinate_policy": "External atlas coordinate spaces remain separate. The crosswalk does not merge or transform source meshes.",
        "source_ontology": {
            "name": ontology.get("source", ""),
            "version": ontology.get("source_version", ""),
            "url": ontology.get("source_url", ""),
            "license": ontology.get("license", ""),
        },
        "external_to_local": external_to_local,
        "local_to_external": local_to_external,
        "coverage": coverage,
        "atlas_summaries": atlas_summaries,
        "system_summaries": system_summaries,
        "note": "A mapped entry means a real source mesh node and a local catalogue structure share a verified identity. An unmapped entry is not assigned invented geometry; it requires another licensed model, a validated segmentation, or explicit manual review.",
    }


def main() -> None:
    result = build()
    local_total = {sex: len(result["coverage"][sex]) for sex in ("male", "female")}
    mapped_total = {
        sex: sum(1 for row in result["coverage"][sex].values() if row["status"] == "mapped")
        for sex in ("male", "female")
    }
    result["summary"] = {
        "local_structures_by_sex": local_total,
        "local_structures_with_external_mesh_by_sex": mapped_total,
        "local_structures_without_verified_external_mesh_by_sex": {
            sex: local_total[sex] - mapped_total[sex] for sex in ("male", "female")
        },
    }
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(json.dumps({
        "output": str(OUTPUT.relative_to(ROOT)),
        "summary": result["summary"],
        "atlases": result["atlas_summaries"],
        "by_system": result["system_summaries"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR construyendo el cruce de mallas 3D: {exc}", file=sys.stderr)
        raise
