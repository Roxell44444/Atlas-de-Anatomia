#!/usr/bin/env python3
"""Validate every mapping from a local anatomy key to a real external 3D node."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CROSSWALK = ROOT / "data" / "anatomy_mesh_crosswalk.json"
LOCAL = ROOT / "data" / "anatomy_catalog_es.json"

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


def load(path: Path):
    if not path.is_file():
        raise SystemExit(f"FALLO: falta {path.relative_to(ROOT)}")
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    data = load(CROSSWALK)
    local = load(LOCAL)
    local_keys = {str(row["key"]) for row in local}
    external_catalogs = {}
    atlas_licenses = {}
    for atlas_id, path in ATLAS_PATHS.items():
        catalog = load(path)
        rows = catalog.get("structures", catalog.get("organs", []))
        external_catalogs[atlas_id] = {
            str(row.get("key", row.get("organ_id", ""))): row
            for row in rows if isinstance(row, dict)
        }
        atlas_licenses[atlas_id] = str(catalog.get("model_license", catalog.get("license", "")))

    assert data.get("schema_version") == 1
    assert data.get("source_ontology", {}).get("license") == "CC BY 3.0"
    assert set(data.get("external_to_local", {})) == set(ATLAS_PATHS)
    assert set(data.get("local_to_external", {})) == {"male", "female"}
    assert set(data.get("coverage", {})) == {"male", "female"}

    validated_links = 0
    for atlas_id, links in data["external_to_local"].items():
        assert set(links).issubset(external_catalogs[atlas_id])
        assert atlas_licenses[atlas_id] in {"CC BY 4.0", "CC BY-SA 4.0", "CC0 1.0", "Public Domain"}
        for external_key, row in links.items():
            local_key = str(row.get("local_key", ""))
            assert local_key in local_keys, f"Clave local inexistente: {local_key}"
            source = external_catalogs[atlas_id][external_key]
            assert str(row.get("node_name", "")) == str(source.get("node_name", source.get("node", "")))
            assert str(row.get("mesh_file", "")) == str(source.get("mesh_file", ""))
            assert row.get("match_method") in {"exact_uberon_id", "exact_english_or_latin_label"}
            assert row.get("model_license") == atlas_licenses[atlas_id]
            assert row.get("node_name") and row.get("mesh_file")
            validated_links += 1

    for sex in ("male", "female"):
        assert set(data["coverage"][sex]).issubset(local_keys)
        for key, row in data["coverage"][sex].items():
            matches = row.get("matches", [])
            assert row.get("status") in {"mapped", "not_mapped"}
            assert (row["status"] == "mapped") == bool(matches)
            for match in matches:
                atlas_id = str(match["atlas_id"])
                assert atlas_id in ATLAS_PATHS
                assert match["external_key"] in data["external_to_local"][atlas_id]
                assert data["external_to_local"][atlas_id][match["external_key"]]["local_key"] == key

    assert validated_links > 0, "El cruce no asoció ninguna estructura local con una malla real."
    summary = data.get("summary", {})
    for sex in ("male", "female"):
        total = int(summary.get("local_structures_by_sex", {}).get(sex, -1))
        mapped = int(summary.get("local_structures_with_external_mesh_by_sex", {}).get(sex, -1))
        missing = int(summary.get("local_structures_without_verified_external_mesh_by_sex", {}).get(sex, -1))
        assert total == len(data["coverage"][sex])
        assert mapped + missing == total
    print(
        "VALIDACIÓN DEL CRUCE 3D CORRECTA: "
        f"{validated_links} vínculos hacia nodos de malla verificados; "
        f"cobertura por sexo {summary.get('local_structures_with_external_mesh_by_sex', {})}. "
        "Los casos sin identidad inequívoca permanecen sin mapear."
    )


if __name__ == "__main__":
    main()
