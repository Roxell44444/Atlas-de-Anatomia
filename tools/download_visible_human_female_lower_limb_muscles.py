#!/usr/bin/env python3
"""Build a standalone atlas of 76 female Visible Human lower-limb muscles.

The geometries are extracted from the CC BY 4.0 derived Human-Atlas data release.
They remain a separate reference atlas: they are not registered to the BoneHub
skeleton or to this project's HRA v1.2 scene.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "slorksmo/Human-Atlas"
REVISION = "5bb5713aab18d7fe9380c3339eb09f173491ea06"
BASE_URL = f"https://raw.githubusercontent.com/{REPOSITORY}/{REVISION}/public/models"
ATLAS_ID = "visible_human_female_lower_limb_muscles"
MODEL_FILE = "visible_human_female_lower_limb_muscles.glb"
EXPECTED_MUSCLES = 76
MANIFEST_FILE = "atlas-female.json"
EXPECTED_GIT_BLOBS = {
    MANIFEST_FILE: "e7ee7a5067f232e54a4afd5d8d689eedb291e106",
    "female-13.bin": "d3013f45082064717ce561ff2356060e00f29fbb",
    "female-14.bin": "5ce12869a3673d02a04b72c43a5e26b6359038b2",
}
RUNTIME = ROOT / "assets" / "external_atlases" / ATLAS_ID
CATALOG = ROOT / "data" / "external_atlas_catalog_visible_human_female_lower_limb_muscles.json"
WORK = ROOT / "build" / "visible-human-female-lower-limb-muscles"
PACK = ROOT / "build" / "model-packs" / f"{ATLAS_ID}.zip"
ATTRIBUTION = (
    "Original geometry: Andreassen, T. E., Hume, D. R., Hamilton, L. D., Walker, K. E., "
    "Higinbotham, S. E., and Shelburne, K. B. (2023), Three Dimensional Lower Extremity "
    "Musculoskeletal Geometry of the Visible Human Female and Male, Scientific Data 10, "
    "34, DOI 10.1038/s41597-022-01905-2, CC BY 4.0. The 76 female lower-limb muscle "
    "meshes are redistributed here from the derived Human-Atlas release by slorksmo "
    "(repository revision 5bb5713aab18d7fe9380c3339eb09f173491ea06), which documents "
    "the source dataset and its transformations in public/ATTRIBUTION.md. This atlas "
    "contains geometry only; no Human-Atlas application code is reused."
)
LIMITATIONS = (
    "Conjunto limitado a 76 músculos de cadera, muslo y pierna de una referencia femenina. "
    "No incluye musculatura de miembro superior, tórax ni abdomen. La fuente derivada "
    "registró estas superficies a un modelo HRA femenino v1.10 mediante transformaciones "
    "de escala, rotación y traslación. Se muestran como atlas independiente y no se "
    "superponen con los huesos BoneHub ni con HRA v1.2 porque esos marcos de coordenadas "
    "no están registrados entre sí. No representa una musculatura femenina universal."
)


def fetch(url: str, timeout: int = 300) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "ATLAS-DE-ANATOMIA/1.0 (educational anatomy asset builder)"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def git_blob_sha1(data: bytes) -> str:
    payload = f"blob {len(data)}\0".encode("ascii") + data
    return hashlib.sha1(payload).hexdigest()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verified_download(name: str) -> bytes:
    data = fetch(f"{BASE_URL}/{name}")
    expected = EXPECTED_GIT_BLOBS[name]
    actual = git_blob_sha1(data)
    if actual != expected:
        raise RuntimeError(f"Git blob SHA-1 incorrecto para {name}: {actual} != {expected}")
    print(f"Verificado {name}: {len(data):,} bytes, Git blob SHA-1 {actual}")
    return data


def read_part_mesh(part: dict, chunks: dict[int, bytes]) -> trimesh.Trimesh:
    chunk_id = int(part["chunk"])
    if chunk_id not in chunks:
        raise RuntimeError(f"Falta el chunk {chunk_id} requerido por {part['id']}.")
    data = chunks[chunk_id]
    vertex_count = int(part["vertexCount"])
    index_count = int(part["indexCount"])
    if vertex_count < 3 or index_count < 3 or index_count % 3:
        raise RuntimeError(f"Conteos no válidos en {part['id']}.")

    position_bytes = np.frombuffer(
        data, dtype="<f4", count=vertex_count * 3, offset=int(part["positions"])
    ).reshape((vertex_count, 3)).copy()
    normal_bytes = np.frombuffer(
        data, dtype="<i2", count=vertex_count * 3, offset=int(part["normals"])
    ).reshape((vertex_count, 3)).astype(np.float32)
    faces = np.frombuffer(
        data, dtype="<u4", count=index_count, offset=int(part["indices"])
    ).reshape((-1, 3)).copy()
    normals = normal_bytes / 32767.0

    if not np.isfinite(position_bytes).all() or not np.isfinite(normals).all():
        raise RuntimeError(f"Valores no finitos en {part['id']}.")
    if int(faces.max()) >= vertex_count:
        raise RuntimeError(f"Índice fuera de rango en {part['id']}.")
    if np.any(np.ptp(position_bytes, axis=0) <= 0):
        raise RuntimeError(f"Malla sin volumen en {part['id']}.")

    mesh = trimesh.Trimesh(
        vertices=position_bytes,
        faces=faces,
        vertex_normals=normals,
        process=False,
    )
    if len(mesh.faces) != index_count // 3 or len(mesh.vertices) != vertex_count:
        raise RuntimeError(f"Trimesh alteró los conteos de {part['id']}.")
    return mesh


def split_name(value: str) -> tuple[str, str]:
    match = re.match(r"^(.*?)\s+\((left|right)\)$", value, flags=re.IGNORECASE)
    if not match:
        raise RuntimeError(f"No se puede determinar la lateralidad de {value!r}.")
    return match.group(1).strip(), match.group(2).lower()


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    RUNTIME.mkdir(parents=True, exist_ok=True)
    PACK.parent.mkdir(parents=True, exist_ok=True)

    manifest_bytes = verified_download(MANIFEST_FILE)
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    if manifest.get("version") != "Human Reference Atlas female v1.10" or manifest.get("sex") != "female":
        raise RuntimeError("El manifiesto fijado no corresponde al atlas femenino HRA v1.10.")

    muscles = [
        part for part in manifest.get("parts", [])
        if isinstance(part, dict) and part.get("system") == "donor-muscle"
    ]
    muscles.sort(key=lambda part: str(part.get("id", "")))
    if len(muscles) != EXPECTED_MUSCLES:
        raise RuntimeError(
            f"Se esperaban {EXPECTED_MUSCLES} músculos femeninos y el manifiesto ofrece {len(muscles)}."
        )
    chunk_ids = sorted({int(part["chunk"]) for part in muscles})
    if chunk_ids != [13, 14]:
        raise RuntimeError(f"Los chunks de músculo cambiaron: {chunk_ids}")

    chunk_names = {chunk_id: f"female-{chunk_id}.bin" for chunk_id in chunk_ids}
    chunks = {chunk_id: verified_download(chunk_names[chunk_id]) for chunk_id in chunk_ids}

    scene = trimesh.Scene()
    structures: list[dict] = []
    geometry_manifest: list[dict] = []
    for part in muscles:
        name = str(part["name"])
        english, side = split_name(name)
        mesh = read_part_mesh(part, chunks)
        scene.add_geometry(mesh, node_name=name, geom_name=name)

        # Hash the exact stored vertex, normal and triangle slices for audit.
        chunk = chunks[int(part["chunk"])]
        vc = int(part["vertexCount"])
        ic = int(part["indexCount"])
        slices = (
            chunk[int(part["positions"]): int(part["positions"]) + vc * 12]
            + chunk[int(part["normals"]): int(part["normals"]) + vc * 6]
            + chunk[int(part["indices"]): int(part["indices"]) + ic * 4]
        )
        mesh_hash = sha256(slices)
        concept = str(part.get("conceptId", part["id"]))
        token = re.sub(r"[^a-z0-9]+", "_", concept.lower()).strip("_")
        structures.append({
            "key": "humanatlas_vhf_" + token,
            "names": {"es": "", "en": english, "la": ""},
            "label": name,
            "system_id": "muscular",
            "mesh_file": MODEL_FILE,
            "node_name": name,
            "sex": "female",
            "ontology_id": "",
            "representation_of": "",
            "source_id": str(part["id"]),
            "source_concept_id": concept,
            "source_system": str(part["system"]),
            "source_chunk": chunk_names[int(part["chunk"])],
            "source_sha256": mesh_hash,
            "side": side,
            "limitations": LIMITATIONS,
            "translation_status": "english_fallback",
        })
        geometry_manifest.append({
            "id": str(part["id"]),
            "name": name,
            "concept_id": concept,
            "chunk": chunk_names[int(part["chunk"])],
            "vertices": vc,
            "triangles": ic // 3,
            "geometry_sha256": mesh_hash,
            "bounds_m": part.get("bounds", []),
        })
        print(f"Preparado {name}: {len(mesh.vertices):,} vértices, {len(mesh.faces):,} triángulos.")

    source_glb = WORK / MODEL_FILE
    source_glb.write_bytes(scene.export(file_type="glb"))
    decoded_glb = RUNTIME / MODEL_FILE.replace(".glb", ".godot.glb")
    # Source meshes are already simplified with a documented 0.2% per-structure
    # relative error limit. Do not apply a second lossy simplification.
    subprocess.run(
        ["node", str(ROOT / "tools" / "decode_glb.mjs"), str(source_glb), str(decoded_glb), "0"],
        cwd=ROOT,
        check=True,
    )

    with zipfile.ZipFile(PACK, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        archive.write(decoded_glb, arcname=decoded_glb.name)
        archive.writestr(
            "NOTICE",
            ATTRIBUTION + "\n\n"
            "Dataset page: https://digitalcommons.du.edu/visiblehuman/1/\n"
            "Derived source manifest: https://github.com/" + REPOSITORY + "/blob/" + REVISION + "/public/models/atlas-female.json\n"
            "License: Creative Commons Attribution 4.0 International (CC BY 4.0).\n"
            "The extracted geometry remains in its published metre/Y-up coordinate frame.\n"
            "Limitations: " + LIMITATIONS + "\n",
        )
        archive.writestr(
            "LICENSE",
            "Creative Commons Attribution 4.0 International (CC BY 4.0)\n"
            "https://creativecommons.org/licenses/by/4.0/legalcode.txt\n",
        )
        archive.writestr("SOURCE_MANIFEST.json", json.dumps({
            "repository": REPOSITORY,
            "revision": REVISION,
            "source_manifest_sha1": EXPECTED_GIT_BLOBS[MANIFEST_FILE],
            "source_chunk_sha1": {
                chunk_names[chunk_id]: EXPECTED_GIT_BLOBS[chunk_names[chunk_id]]
                for chunk_id in chunk_ids
            },
            "license": "CC BY 4.0",
            "attribution": ATTRIBUTION,
            "structures": geometry_manifest,
        }, ensure_ascii=False, separators=(",", ":")))

    catalog = {
        "schema_version": 1,
        "atlas_id": ATLAS_ID,
        "name": "Visible Human Female — músculos del miembro inferior",
        "sex": "female",
        "model_license": "CC BY 4.0",
        "license": "CC BY 4.0",
        "attribution": ATTRIBUTION,
        "source_repository": "https://github.com/" + REPOSITORY,
        "source_revision": REVISION,
        "source_dataset": "https://digitalcommons.du.edu/visiblehuman/1/",
        "source_paper_doi": "https://doi.org/10.1038/s41597-022-01905-2",
        "coordinate_space": "Published HRA v1.10 female reference frame; metres; glTF Y-up; prior lower-limb registration documented by source project; not registered to BoneHub skeleton or HRA v1.2",
        "limitations": LIMITATIONS,
        "models": [MODEL_FILE],
        "systems": [{"system": "muscular", "count": len(structures)}],
        "structures": structures,
    }
    CATALOG.write_text(json.dumps(catalog, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (ROOT / "build" / "visible-human-female-lower-limb-muscles-source-manifest.json").write_text(
        json.dumps({
            "repository": REPOSITORY,
            "revision": REVISION,
            "source_manifest_sha1": EXPECTED_GIT_BLOBS[MANIFEST_FILE],
            "source_chunk_sha1": {
                chunk_names[chunk_id]: EXPECTED_GIT_BLOBS[chunk_names[chunk_id]]
                for chunk_id in chunk_ids
            },
            "license": "CC BY 4.0",
            "structures": geometry_manifest,
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps({
        "atlas_id": ATLAS_ID,
        "source_revision": REVISION,
        "structures": len(structures),
        "models": 1,
        "vertices": sum(row["vertices"] for row in geometry_manifest),
        "triangles": sum(row["triangles"] for row in geometry_manifest),
        "offline_pack_bytes": PACK.stat().st_size,
        "license": "CC BY 4.0",
        "catalog": str(CATALOG.relative_to(ROOT)),
        "pack": str(PACK.relative_to(ROOT)),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR preparando músculos femeninos del miembro inferior: {exc}", file=sys.stderr)
        raise
