#!/usr/bin/env python3
"""Verify all offline anatomy atlas archives are physically embedded in the APK."""
from __future__ import annotations

import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {
    "z_anatomy_male": {"models": 13, "catalog": "data/external_atlas_catalog_male_zanatomy.json", "minimum_structures": 3000},
    "hubmap_hra_female": {"models": 7, "catalog": "data/external_atlas_catalog_female_hra.json", "minimum_structures": 250},
    "hra_v12_male": {"models": None, "catalog": "data/external_atlas_catalog_hra_v12_male.json", "minimum_structures": 200},
    "hra_v12_female": {"models": None, "catalog": "data/external_atlas_catalog_hra_v12_female.json", "minimum_structures": 200},
}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    apk_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build" / "atlas-anatomia-debug.apk"
    if not apk_path.is_file():
        raise SystemExit(f"APK no encontrado: {apk_path}")

    total_embedded = 0
    total_models = 0
    with zipfile.ZipFile(apk_path) as apk:
        names = apk.namelist()
        for atlas_id, metadata in EXPECTED.items():
            archive_name = atlas_id + ".zip"
            expected_path = ROOT / "build" / "model-packs" / archive_name
            catalog_path = ROOT / metadata["catalog"]
            if not expected_path.is_file() or not catalog_path.is_file():
                raise SystemExit(f"Paquete o catálogo ausente para {atlas_id}")
            catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
            structures = catalog.get("structures", [])
            expected_files = {
                str(item.get("mesh_file", "")).replace(".glb", ".godot.glb")
                for item in structures
            }
            if len(structures) < metadata["minimum_structures"]:
                raise SystemExit(f"FALLO: catálogo {atlas_id} demasiado pequeño ({len(structures)} estructuras)")
            if metadata["models"] is not None and len(expected_files) != metadata["models"]:
                raise SystemExit(f"FALLO: {atlas_id} referencia {len(expected_files)} modelos; se esperaban {metadata['models']}")
            if metadata["models"] is None:
                unified = "VH_F_United.godot.glb" if atlas_id.endswith("_female") else "VH_M_United.godot.glb"
                if unified not in expected_files:
                    raise SystemExit(f"FALLO: falta el modelo HRA unificado {unified} en {atlas_id}")

            candidates = [
                name for name in names
                if name.endswith("/offline_packs/" + archive_name)
            ]
            if len(candidates) != 1:
                raise SystemExit(
                    f"FALLO: {archive_name} no aparece exactamente una vez dentro del APK "
                    f"(coincidencias: {candidates})"
                )

            embedded = apk.read(candidates[0])
            expected = expected_path.read_bytes()
            if sha256(embedded) != sha256(expected):
                raise SystemExit(f"FALLO: el paquete embebido no coincide con {archive_name}")

            with zipfile.ZipFile(io.BytesIO(embedded)) as pack:
                files = set(pack.namelist())
                models = {name for name in files if name.endswith(".godot.glb")}
                if models != expected_files:
                    missing = sorted(expected_files - models)
                    extra = sorted(models - expected_files)
                    raise SystemExit(f"FALLO: modelos ZIP no coinciden en {atlas_id}; faltan={missing[:8]}, sobran={extra[:8]}")
                if not {"NOTICE", "LICENSE"}.issubset(files):
                    raise SystemExit(f"FALLO: faltan avisos de licencia en {archive_name}")
                if pack.testzip() is not None:
                    raise SystemExit(f"FALLO: ZIP dañado dentro del APK: {archive_name}")
                if atlas_id.startswith("hra_v12_") and "ASCT-B_3D_Models_Mapping.csv" not in files:
                    raise SystemExit(f"FALLO: falta la tabla de correspondencia HRA v1.2 en {archive_name}")

            total_models += len(models)
            total_embedded += len(embedded)
            print(
                f"OK APK {archive_name}: {len(embedded):,} bytes; "
                f"{len(models)} GLB; {len(structures)} estructuras; LICENSE y NOTICE; SHA-256 verificado."
            )

    apk_size = apk_path.stat().st_size
    print(
        f"VALIDACIÓN APK OFFLINE CORRECTA: {total_models} modelos GLB y "
        f"{total_embedded:,} bytes de atlas externos están físicamente dentro "
        f"del APK de {apk_size:,} bytes."
    )


if __name__ == "__main__":
    try:
        main()
    except (OSError, zipfile.BadZipFile, KeyError) as exc:
        print(f"ERROR validando APK offline: {exc}", file=sys.stderr)
        raise SystemExit(1)
