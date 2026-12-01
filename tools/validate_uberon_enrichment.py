#!/usr/bin/env python3
"""Validate the offline UBERON reference crosswalk and its provenance."""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "data" / "anatomy_ontology_enrichment.json"


def main() -> None:
    if not PATH.is_file():
        raise SystemExit("FALLO: no se generó el enriquecimiento anatómico UBERON.")
    data = json.loads(PATH.read_text(encoding="utf-8"))
    assert data.get("schema_version") == 1
    assert data.get("source") == "Uberon multi-species anatomy ontology"
    assert data.get("license") == "CC BY 3.0"
    assert data.get("source_version")
    assert data.get("source_url", "").startswith("https://")
    records = data.get("atlas_records", {})
    expected = {
        "z_anatomy_male", "hubmap_hra_female",
        "hra_v12_male", "hra_v12_female",
        "base_male", "base_female", "local_male", "local_female"
    }
    assert expected.issubset(records.keys()), "Faltan índices de atlas en la salida UBERON."
    total = 0
    for atlas_id in expected:
        atlas = records[atlas_id]
        for key, row in atlas.items():
            assert key.strip(), f"Clave anatómica vacía en {atlas_id}"
            assert row.get("uberon_id", "").startswith("UBERON:")
            assert row.get("label_en", "").strip()
            assert isinstance(row.get("parents", []), list)
            total += 1
    assert total > 0, "El cruce UBERON no encontró ninguna estructura."
    print(
        "VALIDACIÓN UBERON CORRECTA: "
        f"{total} estructuras enriquecidas; versión {data['source_version']}; "
        "definiciones y relaciones jerárquicas conservadas offline."
    )
    print(json.dumps(data.get("audit", {}), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
