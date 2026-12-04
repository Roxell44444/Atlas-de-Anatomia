#!/usr/bin/env python3
"""Build a female Visible Human full-skeleton atlas from BoneHub CC BY 4.0 STLs.

The atlas stays in its own coordinate space and is packaged separately from the
Open Anatomy, Z-Anatomy and HuBMAP scenes. No male meshes are reused.
"""
from __future__ import annotations

import hashlib
import io
import json
import subprocess
import sys
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[1]
REPO_ID = "BoneHub/visible-human-3d-models"
MESH_PATH = "visible_human_3d_models/CT/Mesh/02_Female"
ATLAS_ID = "visible_human_female_bones"
MODEL_FILE = "visible_human_female_bones.glb"
EXPECTED_MESHES = 143
WORK = Path("build") / "visible-human-female-bones"
RUNTIME = ROOT / "assets" / "external_atlases" / ATLAS_ID
CATALOG = ROOT / "data" / "external_atlas_catalog_visible_human_female_bones.json"
PACK = ROOT / "build" / "model-packs" / f"{ATLAS_ID}.zip"
API_ROOT = "https://huggingface.co/api/datasets/" + REPO_ID
FILE_ROOT = "https://huggingface.co/datasets/" + REPO_ID + "/resolve/"
ATTRIBUTION = (
    "Visible-Human-3d-Models, Seyed Hamidreza Alavi and Malte Asseln (2026), "
    "BoneHub, DOI 10.57967/hf/10464, CC BY 4.0; derived from the NLM Visible Human "
    "Project and aligned CT data published by the University of Denver Center for "
    "Orthopaedic Biomechanics. Also cite Andreassen et al. (2023), "
    "DOI 10.1038/s41597-022-01905-2. No male geometry is reused."
)
LIMITATIONS = (
    "La fuente tiene limitaciones anatómicas documentadas: región del codo incompleta "
    "(extremo distal del húmero y extremos proximales de radio/cúbito truncados); "
    "falanges agrupadas por dedo; cráneo y maxilar en una sola malla; sacro y cóccix "
    "agrupados; esternón sin separar en manubrio/cuerpo/apófisis xifoides; hioides y "
    "sesamoideos distintos de la rótula ausentes; cartílagos costales no incluidos."
)


def fetch(url: str, timeout: int = 300) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "ATLAS-DE-ANATOMIA/1.0 (offline educational atlas builder)"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def fetch_json(url: str) -> dict | list:
    return json.loads(fetch(url).decode("utf-8"))


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalize_name(stem: str) -> tuple[str, str]:
    words = stem.lower().split("_")
    side = words[-1] if words and words[-1] in {"left", "right"} else ""
    if side:
        words = words[:-1]
    english = " ".join(words).replace("  ", " ").strip().title()
    return english, side


def stl_coordinate_system(data: bytes) -> str:
    # Slicer records SPACE=RAS/LPS in the 80-byte STL header. Its documented
    # default for STL without that marker is LPS; the source meshes were
    # exported from 3D Slicer and subsequently cleaned while retaining geometry.
    header = data[:80].decode("ascii", errors="ignore").upper()
    if "SPACE=RAS" in header:
        return "RAS"
    if "SPACE=LPS" in header:
        return "LPS"
    return "LPS"


def stl_mesh(data: bytes, source_name: str, source_space: str) -> trimesh.Trimesh:
    mesh = trimesh.load(io.BytesIO(data), file_type="stl", force="mesh", process=False)
    if not isinstance(mesh, trimesh.Trimesh) or len(mesh.faces) == 0 or len(mesh.vertices) == 0:
        raise RuntimeError(f"STL sin geometría de superficie: {source_name}")
    bounds = np.asarray(mesh.bounds, dtype=np.float64)
    if not np.isfinite(bounds).all() or np.any(bounds[1] <= bounds[0]):
        raise RuntimeError(f"STL con límites inválidos: {source_name}")
    # CT surface coordinates are in millimetres. Convert to metres and map
    # anatomical lateral/superior/posterior axes to the glTF Y-up convention.
    # Both transforms preserve handedness; LPS is the documented Slicer STL
    # default when the header does not explicitly declare SPACE=RAS.
    if source_space == "RAS":
        transform = np.array([
            [0.001, 0.0, 0.0, 0.0],
            [0.0, 0.0, 0.001, 0.0],
            [0.0, -0.001, 0.0, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ], dtype=np.float64)
    else:
        transform = np.array([
            [-0.001, 0.0, 0.0, 0.0],
            [0.0, 0.0, 0.001, 0.0],
            [0.0, 0.001, 0.0, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ], dtype=np.float64)
    mesh.apply_transform(transform)
    return mesh


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    RUNTIME.mkdir(parents=True, exist_ok=True)
    PACK.parent.mkdir(parents=True, exist_ok=True)

    # Resolve and pin the dataset revision for this build.
    info = fetch_json(API_ROOT)
    revision = str(info.get("sha", "")).strip()
    if not revision:
        raise RuntimeError("Hugging Face no devolvió el SHA de revisión de BoneHub.")
    # List the pinned repository tree once, then select only the female STL
    # subtree. Avoid expanded metadata, which reduces the server page limit.
    tree_url = (
        API_ROOT + "/tree/" + urllib.parse.quote(revision, safe="")
        + "?recursive=true&limit=1000"
    )
    tree = fetch_json(tree_url)
    if not isinstance(tree, list):
        raise RuntimeError("La API de BoneHub no devolvió una lista de archivos.")
    folder_prefix = MESH_PATH.rstrip("/") + "/"
    stl_entries = [
        row for row in tree
        if isinstance(row, dict)
        and row.get("type") == "file"
        and str(row.get("path", "")).startswith(folder_prefix)
        and str(row.get("path", "")).lower().endswith(".stl")
    ]
    if len(tree) >= 1000:
        raise RuntimeError("El árbol de BoneHub alcanzó el límite de 1000 entradas; se requiere paginación explícita.")
    stl_entries.sort(key=lambda row: str(row.get("path", "")))
    if len(stl_entries) != EXPECTED_MESHES:
        raise RuntimeError(
            f"El atlas femenino esperaba {EXPECTED_MESHES} mallas STL y la revisión "
            f"{revision[:12]} ofrece {len(stl_entries)}."
        )

    scene = trimesh.Scene()
    source_coordinate_systems: set[str] = set()
    structures: list[dict] = []
    source_manifest: list[dict] = []
    for index, entry in enumerate(stl_entries, start=1):
        path = str(entry["path"])
        name = Path(path).stem
        if not name or name in {"world", "root"}:
            raise RuntimeError(f"Nombre de nodo STL no válido: {path}")
        declared_size = int(entry.get("size", 0))
        url = FILE_ROOT + urllib.parse.quote(revision, safe="") + "/" + urllib.parse.quote(path, safe="/")
        raw = fetch(url)
        if declared_size <= 84 or len(raw) != declared_size:
            raise RuntimeError(f"Tamaño STL incorrecto o vacío: {path}")
        source_hash = sha256(raw)
        lfs = entry.get("lfs", {}) if isinstance(entry.get("lfs"), dict) else {}
        expected_sha = str(lfs.get("oid", "")).removeprefix("sha256:")
        if expected_sha and len(expected_sha) == 64 and source_hash != expected_sha:
            raise RuntimeError(f"SHA-256 no coincide con el registro upstream: {path}")
        source_space = stl_coordinate_system(raw)
        source_coordinate_systems.add(source_space)
        mesh = stl_mesh(raw, name, source_space)
        scene.add_geometry(mesh, node_name=name, geom_name=name)

        english, side = normalize_name(name)
        safe_key = name.lower().replace("-", "_")
        structures.append({
            "key": "bonehub_vhf_" + safe_key,
            "names": {"es": "", "en": english, "la": ""},
            "label": english + (" (" + side.title() + ")" if side else ""),
            "system_id": "skeletal",
            "mesh_file": MODEL_FILE,
            "node_name": name,
            "sex": "female",
            "ontology_id": "",
            "representation_of": "",
            "source_group": Path(path).parent.name,
            "source_path": path,
            "source_sha256": source_hash,
            "source_size_bytes": len(raw),
            "source_coordinate_system": source_space,
            "side": side,
            "limitations": LIMITATIONS,
            "translation_status": "english_fallback",
        })
        source_manifest.append({
            "path": path,
            "node_name": name,
            "sha256": source_hash,
            "size_bytes": len(raw),
            "vertices": int(len(mesh.vertices)),
            "triangles": int(len(mesh.faces)),
        })
        print(f"[{index}/{EXPECTED_MESHES}] Verificada {name}: {len(mesh.faces):,} triángulos.")

    if len(source_coordinate_systems) != 1:
        raise RuntimeError(f"Los STL no comparten un sistema de coordenadas consistente: {sorted(source_coordinate_systems)}")
    source_space = next(iter(source_coordinate_systems))
    bounds = np.asarray(scene.bounds, dtype=np.float64)
    dimensions = bounds[1] - bounds[0]
    if not np.isfinite(dimensions).all() or not (0.4 <= dimensions[1] <= 2.5):
        raise RuntimeError(f"Altura esquelética inesperada tras convertir mm y ejes: {dimensions.tolist()} m")

    source_glb = WORK / MODEL_FILE
    source_bytes = scene.export(file_type="glb")
    source_glb.write_bytes(source_bytes)
    # Meshopt simplification is applied after conversion, while preserving the
    # one-node-per-bone hierarchy for independent selection in Godot.
    decoded_glb = RUNTIME / MODEL_FILE.replace(".glb", ".godot.glb")
    subprocess.run(
        ["node", str(ROOT / "tools" / "decode_glb.mjs"), str(source_glb), str(decoded_glb), "0.35"],
        cwd=ROOT,
        check=True,
    )
    with zipfile.ZipFile(PACK, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        archive.write(decoded_glb, arcname=decoded_glb.name)
        notice = (
            ATTRIBUTION + "\n\n"
            "Fuente de datos y archivos STL: https://huggingface.co/datasets/BoneHub/visible-human-3d-models\n"
            "Licencia: Creative Commons Attribution 4.0 International (CC BY 4.0).\n"
            "DOI del conjunto: https://doi.org/10.57967/hf/10464\n"
            "La geometría se convierte de STL a GLB, se escala de milímetros a metros y se orienta para glTF Y-up; "
            "la simplificación conserva un nodo independiente por hueso. El atlas permanece separado de otros "
            "sistemas de coordenadas y de otros sujetos anatómicos.\n"
            "Limitaciones: " + LIMITATIONS + "\n"
        ).encode("utf-8")
        archive.writestr("NOTICE", notice)
        archive.writestr(
            "LICENSE",
            "Creative Commons Attribution 4.0 International (CC BY 4.0)\n"
            "https://creativecommons.org/licenses/by/4.0/legalcode.txt\n",
        )
        archive.writestr("SOURCE_MANIFEST.json", json.dumps({
            "repository": REPO_ID,
            "revision": revision,
            "license": "CC BY 4.0",
            "attribution": ATTRIBUTION,
            "structures": source_manifest,
        }, ensure_ascii=False, separators=(",", ":")))

    catalog = {
        "schema_version": 1,
        "atlas_id": ATLAS_ID,
        "name": "Visible Human Female — esqueleto individualizado",
        "sex": "female",
        "model_license": "CC BY 4.0",
        "license": "CC BY 4.0",
        "attribution": ATTRIBUTION,
        "source_repository": "https://huggingface.co/datasets/" + REPO_ID,
        "source_revision": revision,
        "source_doi": "https://doi.org/10.57967/hf/10464",
        "source_paper_doi": "https://doi.org/10.1038/s41597-022-01905-2",
        "source_coordinate_convention": source_space,
        "coordinate_space": "Visible Human Female CT-derived STL; source millimetres converted to metres and anatomical axes transformed to glTF Y-up; original specimen coordinate space retained, not registered to other atlases",
        "limitations": LIMITATIONS,
        "models": [MODEL_FILE],
        "systems": [{"system": "skeletal", "count": len(structures)}],
        "structures": structures,
    }
    CATALOG.write_text(json.dumps(catalog, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (ROOT / "build" / "visible-human-female-bones-source-manifest.json").write_text(
        json.dumps({
            "repository": REPO_ID,
            "revision": revision,
            "license": "CC BY 4.0",
            "structures": source_manifest,
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    optimized_bytes = decoded_glb.stat().st_size
    print(json.dumps({
        "atlas_id": ATLAS_ID,
        "source_revision": revision,
        "structures": len(structures),
        "models": 1,
        "source_stl_bytes": sum(row["size_bytes"] for row in source_manifest),
        "source_triangles": sum(row["triangles"] for row in source_manifest),
        "optimized_glb_bytes": optimized_bytes,
        "offline_pack_bytes": PACK.stat().st_size,
        "license": "CC BY 4.0",
        "catalog": str(CATALOG.relative_to(ROOT)),
        "pack": str(PACK.relative_to(ROOT)),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR preparando mallas óseas femeninas Visible Human: {exc}", file=sys.stderr)
        raise
