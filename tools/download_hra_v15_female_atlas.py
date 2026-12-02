#!/usr/bin/env python3
"""Build a selectable-node atlas from the genuine HuBMAP/HRA female v1.5 model.

Only explicitly named female reference meshes are exposed. Source catalog records
with blank names/IDs are reported and excluded rather than assigned fabricated
anatomical identities.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "zer01dollars/female-body-atlas"
REVISION = "df09cbf3ef8b62dd9ec3d41571d03b86080b08f6"
MODEL_PATH = "public/models/female-atlas.glb"
CATALOG_PATH = "src/data/mesh-catalog.ts"
MODEL_GIT_SHA1 = "453700a20924984f9424be8a35b0f928f54a03ae"
CATALOG_GIT_SHA1 = "f75852397ae002417eb1eeb7d81a686c1ea91dff"
MODEL_SIZE = 31_548_720
EXPECTED_SOURCE_ENTRIES = 888
EXPECTED_SELECTABLE = 866
EXPECTED_UNNAMED = 22
ATLAS_ID = "hra_v15_female"
MODEL_FILE = "hra_v15_female.glb"
RUNTIME = ROOT / "assets" / "external_atlases" / ATLAS_ID
CATALOG = ROOT / "data" / "external_atlas_catalog_hra_v15_female.json"
WORK = ROOT / "build" / "hra-v15-female"
PACK = ROOT / "build" / "model-packs" / f"{ATLAS_ID}.zip"
BASE_URL = f"https://raw.githubusercontent.com/{REPOSITORY}/{REVISION}"
ATTRIBUTION = (
    "Geometry: HuBMAP Consortium / Human Reference Atlas, 3D Reference Organ Set "
    "for Female v1.5, united female GLB, DOI 10.48539/HBM352.BTSQ.586, CC BY 4.0. "
    "Redistributed as an optimized, meshopt-compressed GLB by Femora Atlas "
    "(zer01dollars/female-body-atlas, revision df09cbf3ef8b62dd9ec3d41571d03b86080b08f6); "
    "the geometry is decoded for offline Godot use without further mesh simplification. "
    "BodyParts3D/FMA is used only for nomenclature enrichment; no BodyParts3D male "
    "polygon geometry is included. Source model and catalog are attributed to HuBMAP "
    "and Human Reference Atlas."
)
LIMITATIONS = (
    "Referencia femenina HuBMAP/HRA v1.5, no representa todas las variaciones humanas. "
    "El catálogo derivado contiene 888 registros, pero 22 carecen de identificador y "
    "nombre anatómico utilizables; se excluyen del catálogo seleccionable y no se les "
    "inventan nombres. Las estructuras se presentan con los nombres y grupos de sistema "
    "de la fuente; las fichas locales detalladas se enlazan únicamente cuando la "
    "correspondencia anatómica está verificada. Es un atlas complementario independiente "
    "del HRA v1.2 y del esqueleto/músculos Visible Human de otros especímenes."
)


def fetch(url: str, timeout: int = 300) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "ATLAS-DE-ANATOMIA/1.0 (educational anatomy atlas builder)"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def git_blob_sha1(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_glb_json(path: Path) -> dict:
    data = path.read_bytes()
    if len(data) < 20 or data[:4] != b"glTF":
        raise RuntimeError(f"El archivo no tiene cabecera GLB válida: {path}")
    version = int.from_bytes(data[4:8], "little")
    total = int.from_bytes(data[8:12], "little")
    if version != 2 or total != len(data):
        raise RuntimeError(f"Cabecera GLB inesperada: versión={version}, length={total}, bytes={len(data)}")
    offset = 12
    while offset + 8 <= len(data):
        length = int.from_bytes(data[offset:offset + 4], "little")
        kind = int.from_bytes(data[offset + 4:offset + 8], "little")
        start = offset + 8
        end = start + length
        if end > len(data):
            raise RuntimeError("Chunk GLB truncado.")
        if kind == 0x4E4F534A:
            return json.loads(data[start:end].decode("utf-8").rstrip(" \t\r\n\0"))
        offset = end
    raise RuntimeError("GLB sin chunk JSON.")


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    RUNTIME.mkdir(parents=True, exist_ok=True)
    PACK.parent.mkdir(parents=True, exist_ok=True)

    model_raw = fetch(f"{BASE_URL}/{MODEL_PATH}")
    if len(model_raw) != MODEL_SIZE:
        raise RuntimeError(f"Tamaño del modelo HRA v1.5 inesperado: {len(model_raw)} bytes.")
    if git_blob_sha1(model_raw) != MODEL_GIT_SHA1:
        raise RuntimeError("El hash Git blob del modelo HRA v1.5 no coincide con la revisión fijada.")
    # Keep the upstream compressed source outside the Godot project tree.
    # Otherwise Godot's editor importer scans it and emits unsupported-extension
    # errors even though the decoded runtime GLB is valid.
    with tempfile.TemporaryDirectory(prefix="atlas-hra-v15-") as temp_dir:
        source_glb = Path(temp_dir) / "female-atlas-source.glb"
        source_glb.write_bytes(model_raw)

    catalog_raw = fetch(f"{BASE_URL}/{CATALOG_PATH}")
    if git_blob_sha1(catalog_raw) != CATALOG_GIT_SHA1:
        raise RuntimeError("El hash Git blob del catálogo HRA v1.5 no coincide con la revisión fijada.")
    source_text = catalog_raw.decode("utf-8")
    match = re.search(
        r"export\s+const\s+MESH_CATALOG\s*:\s*AnatomyPart\[\]\s*=\s*(\[.*\])\s*;?\s*$",
        source_text,
        flags=re.DOTALL,
    )
    if not match:
        raise RuntimeError("No se pudo extraer el catálogo JSON de la fuente fijada.")
    source_entries = json.loads(match.group(1))
    if len(source_entries) != EXPECTED_SOURCE_ENTRIES:
        raise RuntimeError(f"Se esperaban {EXPECTED_SOURCE_ENTRIES} registros fuente, no {len(source_entries)}.")

    usable = [
        item for item in source_entries
        if isinstance(item, dict) and str(item.get("id", "")).strip() and str(item.get("name", "")).strip()
    ]
    unnamed = len(source_entries) - len(usable)
    if len(usable) != EXPECTED_SELECTABLE or unnamed != EXPECTED_UNNAMED:
        raise RuntimeError(
            f"Catálogo fuente inesperado: {len(usable)} registros nombrados / {unnamed} sin nombre."
        )
    ids = [str(item["id"]).strip() for item in usable]
    if len(ids) != len(set(ids)):
        raise RuntimeError("Hay IDs anatómicos duplicados en el catálogo fuente.")

    source_nodes = read_glb_json(source_glb)
    source_mesh_node_names = {
        str(node.get("name", "")).strip()
        for node in source_nodes.get("nodes", [])
        if isinstance(node, dict) and "mesh" in node and str(node.get("name", "")).strip()
    }
    absent = sorted(set(ids) - source_mesh_node_names)
    if absent:
        raise RuntimeError(
            f"{len(absent)} IDs de catálogo no apuntan a nodos con malla reales; "
            f"ejemplos: {absent[:12]}"
        )
    matched = [item for item in usable if str(item["id"]).strip() in source_mesh_node_names]
    if len(matched) != EXPECTED_SELECTABLE:
        raise RuntimeError("No se validaron todos los nodos seleccionables.")

    decoded_glb = RUNTIME / MODEL_FILE.replace(".glb", ".godot.glb")
    # Preserve the upstream simplification and decode only meshopt/quantization.
    subprocess.run(
        [
            "node",
            str(ROOT / "tools" / "decode_glb.mjs"),
            str(source_glb),
            str(decoded_glb),
            "0",
        ],
        cwd=ROOT,
        check=True,
    )
    decoded_nodes = read_glb_json(decoded_glb)
    decoded_names = {
        str(node.get("name", "")).strip()
        for node in decoded_nodes.get("nodes", [])
        if isinstance(node, dict) and "mesh" in node and str(node.get("name", "")).strip()
    }
    absent_decoded = sorted(set(ids) - decoded_names)
    if absent_decoded:
        raise RuntimeError(f"La decodificación perdió nodos anatómicos: {absent_decoded[:12]}")

    structures = []
    systems = Counter()
    for item in usable:
        key = str(item["id"]).strip()
        english = str(item["name"]).strip()
        system = str(item["system"]).strip()
        if not system:
            raise RuntimeError(f"Falta sistema anatómico en {key}.")
        systems[system] += 1
        structures.append({
            "key": "hra_v15_female_" + re.sub(r"[^a-z0-9]+", "_", key.lower()).strip("_"),
            "names": {"es": "", "en": english, "la": ""},
            "label": english,
            "system_id": system,
            "mesh_file": MODEL_FILE,
            "node_name": key,
            "sex": "female",
            "ontology_id": "",
            "fma_id": str(item.get("fmaId") or ""),
            "source_id": key,
            "source_description": str(item.get("description", "")),
            "representation_of": "",
            "limitations": LIMITATIONS,
            "translation_status": "english_fallback",
        })

    with zipfile.ZipFile(PACK, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        archive.write(decoded_glb, arcname=MODEL_FILE.replace(".glb", ".godot.glb"))
        archive.writestr(
            "NOTICE",
            ATTRIBUTION + "\n\n"
            "Source model: https://cdn.humanatlas.io/digital-objects/ref-organ/united-female/v1.5/assets/3d-vh-f-united.glb\n"
            "Source DOI: https://doi.org/10.48539/HBM352.BTSQ.586\n"
            "Derived files: https://github.com/" + REPOSITORY + "/tree/" + REVISION + "\n"
            "Source repository revision: " + REVISION + "\n"
            "License: CC BY 4.0. Changes: decoded meshopt compression/quantized attributes for offline Godot use; no further simplification.\n"
            "The 22 source catalog records with blank IDs/names are not exposed as selectable anatomy.\n"
            "Limitations: " + LIMITATIONS + "\n",
        )
        archive.writestr(
            "LICENSE",
            "Creative Commons Attribution 4.0 International (CC BY 4.0)\n"
            "https://creativecommons.org/licenses/by/4.0/legalcode\n",
        )
        archive.writestr("SOURCE_MANIFEST.json", json.dumps({
            "repository": REPOSITORY,
            "revision": REVISION,
            "model_path": MODEL_PATH,
            "model_git_blob_sha1": MODEL_GIT_SHA1,
            "model_sha256": sha256(model_raw),
            "catalog_path": CATALOG_PATH,
            "catalog_git_blob_sha1": CATALOG_GIT_SHA1,
            "license": "CC BY 4.0",
            "source_doi": "https://doi.org/10.48539/HBM352.BTSQ.586",
            "attribution": ATTRIBUTION,
            "source_catalog_entries": len(source_entries),
            "selectable_named_meshes": len(structures),
            "unnamed_source_records_excluded": unnamed,
            "system_counts": dict(sorted(systems.items())),
            "structures": [{
                "id": s["source_id"],
                "node_name": s["node_name"],
                "system": s["system_id"],
                "fma_id": s["fma_id"],
                "source_description": s["source_description"],
            } for s in structures],
        }, ensure_ascii=False, separators=(",", ":")))

    catalog = {
        "schema_version": 1,
        "atlas_id": ATLAS_ID,
        "name": "HuBMAP / Human Reference Atlas Female v1.5",
        "sex": "female",
        "license": "CC BY 4.0",
        "model_license": "CC BY 4.0",
        "attribution": ATTRIBUTION,
        "source_repository": "https://github.com/" + REPOSITORY,
        "source_revision": REVISION,
        "source_model": "https://cdn.humanatlas.io/digital-objects/ref-organ/united-female/v1.5/assets/3d-vh-f-united.glb",
        "source_doi": "https://doi.org/10.48539/HBM352.BTSQ.586",
        "coordinate_space": "HuBMAP HRA v1.5 female reference GLB; metres, Y-up; preserved from source",
        "source_catalog_records": len(source_entries),
        "unnamed_source_records_excluded": unnamed,
        "limitations": LIMITATIONS,
        "models": [MODEL_FILE],
        "systems": [{"system": system, "count": count} for system, count in sorted(systems.items())],
        "structures": structures,
    }
    CATALOG.write_text(json.dumps(catalog, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (ROOT / "build" / "hra-v15-female-source-manifest.json").write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({
        "atlas_id": ATLAS_ID,
        "source_revision": REVISION,
        "source_entries": len(source_entries),
        "selectable_structures": len(structures),
        "unnamed_source_records_excluded": unnamed,
        "systems": dict(sorted(systems.items())),
        "models": 1,
        "model_source_bytes": len(model_raw),
        "decoded_glb_bytes": decoded_glb.stat().st_size,
        "offline_pack_bytes": PACK.stat().st_size,
        "license": "CC BY 4.0",
        "catalog": str(CATALOG.relative_to(ROOT)),
        "pack": str(PACK.relative_to(ROOT)),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR preparando atlas HRA femenino v1.5: {exc}", file=sys.stderr)
        raise
