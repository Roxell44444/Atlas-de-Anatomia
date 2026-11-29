#!/usr/bin/env python3
"""Verify the compressed anatomy packs are physically embedded in the exported APK."""
from __future__ import annotations

import hashlib
import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {
    "z_anatomy_male": 13,
    "hubmap_hra_female": 7,
}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    apk_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build" / "atlas-anatomia-debug.apk"
    if not apk_path.is_file():
        raise SystemExit(f"APK no encontrado: {apk_path}")

    total_embedded = 0
    with zipfile.ZipFile(apk_path) as apk:
        names = apk.namelist()
        for atlas_id, expected_models in EXPECTED.items():
            archive_name = atlas_id + ".zip"
            expected_path = ROOT / "build" / "model-packs" / archive_name
            if not expected_path.is_file():
                raise SystemExit(f"Paquete de compilación ausente: {expected_path}")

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
                models = [name for name in files if name.endswith(".godot.glb")]
                if len(models) != expected_models:
                    raise SystemExit(
                        f"FALLO: {archive_name} contiene {len(models)} modelos, "
                        f"se esperaban {expected_models}"
                    )
                if not {"NOTICE", "LICENSE"}.issubset(files):
                    raise SystemExit(f"FALLO: faltan avisos de licencia en {archive_name}")
                if pack.testzip() is not None:
                    raise SystemExit(f"FALLO: ZIP dañado dentro del APK: {archive_name}")

            total_embedded += len(embedded)
            print(
                f"OK APK {archive_name}: {len(embedded):,} bytes, "
                f"{len(models)} GLB, NOTICE y LICENSE incluidos; SHA-256 verificado."
            )

    apk_size = apk_path.stat().st_size
    if total_embedded < 100_000_000:
        raise SystemExit(f"FALLO: carga offline integrada inesperadamente pequeña: {total_embedded:,} bytes")
    print(
        f"VALIDACIÓN APK OFFLINE CORRECTA: {total_embedded:,} bytes de atlas externos "
        f"están físicamente dentro del APK de {apk_size:,} bytes."
    )


if __name__ == "__main__":
    try:
        main()
    except (OSError, zipfile.BadZipFile, KeyError) as exc:
        print(f"ERROR validando APK offline: {exc}", file=sys.stderr)
        raise SystemExit(1)
