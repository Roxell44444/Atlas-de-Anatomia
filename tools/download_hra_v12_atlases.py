#!/usr/bin/env python3
"""Build offline HRA v1.2 catalogs and sex-specific, license-preserving model packs.

The official ASCT+B 3D mapping is used to associate anatomy labels and node names
with the GLB that actually contains each structure. Allen Institute brain objects
are excluded because their per-object metadata specifies separate terms of use.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "hra_v12_assets_manifest.json"
MAPPING = ROOT / "data" / "hra_v12_model_mapping.csv"
TA2 = ROOT / "data" / "ta2_spanish_terms.json"
LICENSE_PATH = ROOT / "build" / "hra_v12" / "LICENSE"
WORK = ROOT / "build" / "hra_v12"
PACKS = ROOT / "build" / "model-packs"
RUNTIME_DIR = ROOT / "assets" / "hra_v12_models"

SYSTEM_LABELS = {
    "integumentary": "Sistema tegumentario",
    "sensory": "Órganos de los sentidos",
    "nervous": "Sistema nervioso",
    "muscular": "Sistema muscular",
    "skeletal": "Sistema esquelético",
    "cardiovascular": "Sistema cardiovascular",
    "lymphatic": "Sistema linfático e inmunitario",
    "respiratory": "Sistema respiratorio",
    "digestive": "Sistema digestivo",
    "urinary": "Sistema urinario",
    "reproductive": "Sistema reproductor",
    "organs": "Órganos internos",
}


def fetch(url: str, timeout: int = 300) -> bytes:
    request = urllib.request.Request(
        url, headers={"User-Agent": "Atlas-de-Anatomia/1.0 (HRA v1.2 offline pack builder)"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def git_blob_sha1(data: bytes) -> str:
    header = b"blob " + str(len(data)).encode("ascii") + bytes([0])
    return hashlib.sha1(header + data).hexdigest()


def normalize_node(value: str) -> str:
    value = (value or "").lower()
    return re.sub(r"[ ._+'(),/\\-]", "", value)


def normalize_term(value: str) -> str:
    value = (value or "").lower().strip()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def validate_glb(data: bytes, label: str) -> dict:
    if len(data) < 20:
        raise RuntimeError(f"GLB demasiado pequeño: {label}")
    magic, version, declared = __import__("struct").unpack_from("<4sII", data, 0)
    if magic != b"glTF" or version != 2 or declared != len(data):
        raise RuntimeError(f"Cabecera GLB no válida: {label}")
    offset = 12
    while offset + 8 <= len(data):
        length, kind = __import__("struct").unpack_from("<I4s", data, offset)
        offset += 8
        chunk = data[offset:offset + length]
        if len(chunk) != length:
            raise RuntimeError(f"Chunk truncado: {label}")
        if kind == b"JSON":
            return json.loads(chunk.decode("utf-8").rstrip())
        offset += length
    raise RuntimeError(f"No se encontró el chunk JSON: {label}")


def node_mesh_index(document: dict) -> tuple[dict[str, int], dict[int, bool]]:
    nodes = document.get("nodes", [])
    name_candidates: dict[str, list[int]] = {}
    children = {i: node.get("children", []) for i, node in enumerate(nodes)}
    own_mesh = {i: "mesh" in node for i, node in enumerate(nodes)}
    for i, node in enumerate(nodes):
        name = normalize_node(str(node.get("name", "")))
        if name:
            name_candidates.setdefault(name, []).append(i)

    memo: dict[int, bool] = {}

    def has_mesh(index: int, visiting: set[int] | None = None) -> bool:
        if index in memo:
            return memo[index]
        if own_mesh.get(index, False):
            memo[index] = True
            return True
        if visiting is None:
            visiting = set()
        if index in visiting:
            return False
        visiting.add(index)
        result = any(has_mesh(int(child), visiting) for child in children.get(index, []))
        visiting.remove(index)
        memo[index] = result
        return result

    for index in range(len(nodes)):
        has_mesh(index)

    # Prefer the same-name node that actually has a mesh or mesh descendants.
    # Some GLBs repeat a semantic label at more than one hierarchy level.
    by_name: dict[str, int] = {}
    for name, candidates in name_candidates.items():
        by_name[name] = next((idx for idx in candidates if memo.get(idx, False)), candidates[0])
    return by_name, memo


def infer_system(model_name: str, node_name: str, label: str) -> str:
    value = f"{model_name} {node_name} {label}".lower()
    if any(x in value for x in ("skin", "integument", "dermis", "epiderm")):
        return "integumentary"
    if any(x in value for x in ("blood_vasculature", "heart", "arter", "vein", "aorta", "cardiac")):
        return "cardiovascular"
    if any(x in value for x in ("lymph", "spleen", "thymus")):
        return "lymphatic"
    if any(x in value for x in ("lung", "bronch", "pulmonary")):
        return "respiratory"
    if any(x in value for x in ("kidney", "ureter", "urethra", "urinary_bladder", "renal")):
        return "urinary"
    if any(x in value for x in ("uterus", "ovary", "fallopian", "vagina", "prostate", "placenta")):
        return "reproductive"
    if any(x in value for x in ("intestin", "colon", "liver", "pancrea", "biliary", "gallbladder", "duoden", "digestive")):
        return "digestive"
    if any(x in value for x in ("spinal_cord", "nerv", "brain", "cerebr")):
        return "nervous"
    if any(x in value for x in ("eye", "retina", "optic", "cornea", "eyelid", "orbit")):
        return "sensory"
    if any(x in value for x in ("muscle", "muscular")):
        return "muscular"
    if any(x in value for x in ("knee", "ligament", "vertebra", "pelvis", "skeletal", "bone", "cartilage")):
        return "skeletal"
    return "organs"


def load_ta2() -> tuple[dict[str, dict], dict[str, dict]]:
    data = json.loads(TA2.read_text(encoding="utf-8"))
    by_english: dict[str, dict] = {}
    by_latin: dict[str, dict] = {}
    for row in data.get("rows", []):
        if row.get("en") and row.get("es"):
            by_english[normalize_term(row["en"])] = row
        if row.get("la") and row.get("es"):
            by_latin.setdefault(normalize_term(row["la"]), row)
    return by_english, by_latin


def find_ta2_entry(label: str, by_english: dict[str, dict], by_latin: dict[str, dict]) -> tuple[dict | None, str]:
    """Resolve exact TA2 labels and common left/right variants without guessing."""
    direct = normalize_term(label)
    entry = by_english.get(direct) or by_latin.get(direct)
    if entry:
        return entry, ""

    variants = [
        (" (left)", "left"),
        (" left", "left"),
        (", left", "left"),
        (" (right)", "right"),
        (" right", "right"),
        (", right", "right"),
        (" (l)", "left"),
        (" (r)", "right"),
    ]
    lowered = label.lower().strip()
    for suffix, side in variants:
        if lowered.endswith(suffix):
            base = lowered[:-len(suffix)].strip()
            entry = by_english.get(normalize_term(base)) or by_latin.get(normalize_term(base))
            if entry:
                return entry, side

    for prefix, side in (("left ", "left"), ("right ", "right")):
        if lowered.startswith(prefix):
            base = lowered[len(prefix):].strip()
            entry = by_english.get(normalize_term(base)) or by_latin.get(normalize_term(base))
            if entry:
                return entry, side
    return None, ""


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    models = manifest.get("models", [])
    if len(models) != int(manifest.get("model_count", -1)):
        raise RuntimeError("El manifiesto HRA v1.2 no coincide con su recuento de modelos.")

    WORK.mkdir(parents=True, exist_ok=True)
    PACKS.mkdir(parents=True, exist_ok=True)
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)

    mapping = MAPPING.read_bytes()
    mapping_meta = manifest["mapping_source"]
    if len(mapping) != int(mapping_meta["size_bytes"]) or git_blob_sha1(mapping) != mapping_meta["git_blob_sha1"]:
        raise RuntimeError("El CSV de mapeo ASCT+B v1.2 no coincide con el tamaño/hash oficial esperado.")

    license_meta = manifest["license_file"]
    license_data = fetch(license_meta["url"])
    if len(license_data) != int(license_meta["size_bytes"]) or git_blob_sha1(license_data) != license_meta["git_blob_sha1"]:
        raise RuntimeError("El archivo LICENSE del repositorio HRA no coincide con su hash oficial.")
    LICENSE_PATH.parent.mkdir(parents=True, exist_ok=True)
    LICENSE_PATH.write_bytes(license_data)

    source_files: dict[str, dict] = {}
    node_maps: dict[str, dict[str, int]] = {}
    mesh_flags: dict[str, dict[int, bool]] = {}
    decoded_files: dict[str, Path] = {}
    used_model_bytes = 0

    for model in models:
        model_name = str(model["model_name"])
        url = str(model["source_url"])
        raw = fetch(url)
        if len(raw) != int(model["source_bytes"]) or git_blob_sha1(raw) != model["git_blob_sha1"]:
            raise RuntimeError(f"Tamaño/hash de origen incorrecto para {model_name}.")

        if model.get("archive"):
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                candidates = [name for name in archive.namelist() if name.lower().endswith(".glb")]
                if len(candidates) != 1:
                    raise RuntimeError(f"{model_name}: se esperaba un GLB dentro del ZIP y se encontraron {len(candidates)}.")
                glb_data = archive.read(candidates[0])
        else:
            glb_data = raw

        source_doc = validate_glb(glb_data, model_name)
        raw_path = WORK / f"{model_name}.source.glb"
        decoded_path = WORK / f"{model_name}.godot.glb"
        raw_path.write_bytes(glb_data)
        subprocess.run(
            ["node", str(ROOT / "tools" / "decode_glb.mjs"), str(raw_path), str(decoded_path), "0"],
            cwd=ROOT,
            check=True,
        )
        decoded_data = decoded_path.read_bytes()
        decoded_doc = validate_glb(decoded_data, model_name + ".godot.glb")
        node_map, has_mesh = node_mesh_index(decoded_doc)
        source_files[model_name] = model
        node_maps[model_name] = node_map
        mesh_flags[model_name] = has_mesh
        decoded_files[model_name] = decoded_path
        used_model_bytes += len(decoded_data)
        print(f"MODELO HRA v1.2 {model_name}: {len(decoded_doc.get('nodes', []))} nodos; {len(decoded_doc.get('meshes', []))} mallas; {len(decoded_data)} bytes preparados.")

    mapping_text = mapping.decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(mapping_text)))
    header_index = next(
        (i for i, row in enumerate(rows) if "node_name" in row and "glb file of single organs" in row),
        -1,
    )
    if header_index < 0:
        raise RuntimeError("No se encontró la cabecera oficial del CSV de mapeo HRA v1.2.")
    headers = rows[header_index]
    source_rows = [
        dict(zip(headers, row))
        for row in rows[header_index + 1:]
        if any(str(value).strip() for value in row)
    ]

    ta2_en, ta2_la = load_ta2()
    catalogs: dict[str, list[dict]] = {"male": [], "female": []}
    seen_nodes: dict[str, dict[str, str]] = {"male": {}, "female": {}}
    skipped = {"wrong_sex": 0, "excluded_model": 0, "missing_node": 0, "no_mesh": 0, "blank_label": 0, "duplicate_node": 0}

    for row in source_rows:
        node_name = str(row.get("node_name", "")).strip()
        label = str(row.get("label", "")).strip()
        model_name = str(row.get("glb file of single organs", "")).strip()
        if node_name.startswith("VH_F"):
            sex = "female"
        elif node_name.startswith("VH_M"):
            sex = "male"
        else:
            skipped["wrong_sex"] += 1
            continue
        if not label or label == "-" or node_name in {"VH_F", "VH_M"}:
            skipped["blank_label"] += 1
            continue
        if model_name.startswith("Allen_") or model_name not in source_files:
            skipped["excluded_model"] += 1
            continue

        normalized_node = normalize_node(node_name)
        # Prefer the sex-matched unified reference GLB if it contains this
        # semantic node. This prevents duplicate organ surfaces from being
        # rendered over a second copy of the same structure from the single-
        # organ collection. Fall back to the individual GLB only if absent.
        unified_model = "VH_F_United" if sex == "female" else "VH_M_United"
        selected_model_name = model_name
        selected_node_index = node_maps[model_name].get(normalized_node)
        unified_node_index = node_maps.get(unified_model, {}).get(normalized_node)
        if unified_node_index is not None and mesh_flags.get(unified_model, {}).get(unified_node_index, False):
            selected_model_name = unified_model
            selected_node_index = unified_node_index

        if selected_node_index is None:
            skipped["missing_node"] += 1
            continue
        if not mesh_flags[selected_model_name].get(selected_node_index, False):
            skipped["no_mesh"] += 1
            continue
        if node_name in seen_nodes[sex]:
            skipped["duplicate_node"] += 1
            continue
        seen_nodes[sex][node_name] = selected_model_name

        ta2, side = find_ta2_entry(label, ta2_en, ta2_la)
        english = label
        spanish = str(ta2.get("es", "")) if ta2 else ""
        latin = str(ta2.get("la", "")) if ta2 else ""
        if spanish and side == "left":
            spanish += " (lado izquierdo)"
        elif spanish and side == "right":
            spanish += " (lado derecho)"
        system_id = infer_system(model_name, node_name, label)
        key = f"hra_v12_{sex}_{normalized_node}"
        catalogs[sex].append({
            "key": key,
            "names": {"es": spanish, "en": english, "la": latin},
            "label": spanish or latin or english,
            "system_id": system_id,
            "mesh_file": selected_model_name + ".glb",
            "source_model_in_mapping": model_name + ".glb",
            "node_name": node_name,
            "ontology_id": str(row.get("OntologyID", "")).strip(),
            "representation_of": str(row.get("representation_of", "")).strip(),
            "parent_node": str(row.get("anatomical_structure_of", "")).strip(),
            "source_group": str(row.get("source_spatial_entity", "")).strip(),
            "ta2_id": str(ta2.get("id", "")) if ta2 else "",
            "translation_status": "ta2_cc_by_sa_4_0" if spanish else "english_fallback",
        })

    notice = (
        "HuBMAP CCF 3D Reference Object Library v1.2. Models from the Visible Human Male/Female "
        "and other credited contributors. Source library and included models: CC BY 4.0. "
        "Structure mapping: ASCT+B 3D Models Mapping v1.2, Ellen M. Quardokus, Heidi Schlehlein, "
        "Bruce W. Herr II and Katy Börner, DOI 10.48539/HBM858.DNFV.736, CC BY 4.0. "
        "Where present, Spanish terminology labels are cross-referenced from Z-Anatomy Terminologia Anatomica 2 "
        "(TA2.csv), licensed CC BY-SA 4.0; see data/ta2_spanish_terms.json for its separate attribution. "
        "Allen Institute brain assets are excluded because their object metadata specifies separate terms of use. "
        "No original coordinate spaces have been merged; each GLB remains a source object in its own coordinate space."
    )

    for sex, atlas_id in (("male", "hra_v12_male"), ("female", "hra_v12_female")):
        entries = catalogs[sex]
        if not entries:
            raise RuntimeError(f"No se pudo construir un catálogo HRA v1.2 para {sex}.")
        systems_count: dict[str, int] = {}
        for entry in entries:
            systems_count[entry["system_id"]] = systems_count.get(entry["system_id"], 0) + 1
        catalog = {
            "schema_version": 1,
            "atlas_id": atlas_id,
            "version": "1.2",
            "sex": sex,
            "license": "CC BY 4.0",
            "model_license": "CC BY 4.0",
            "mapping_license": "CC BY 4.0",
            "terminology_license": "CC BY-SA 4.0 (applies only to Spanish labels derived from TA2)",
            "terminology_source": "Z-Anatomy Terminologia Anatomica 2 (TA2.csv)",
            "terminology_attribution": "Spanish anatomical terms cross-referenced from TA2.csv, Z-Anatomy, under CC BY-SA 4.0; see data/ta2_spanish_terms.json.",
            "attribution": notice,
            "mapping_doi": mapping_meta["doi"],
            "source_repository": manifest["source_repository"],
            "structures": entries,
            "systems": [
                {"system": system_id, "count": count}
                for system_id, count in sorted(systems_count.items())
            ],
            "models": sorted({entry["mesh_file"] for entry in entries}),
        }
        catalog_path = ROOT / "data" / f"external_atlas_catalog_{atlas_id}.json"
        catalog_path.write_text(json.dumps(catalog, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

        used = sorted({str(entry["mesh_file"]).removesuffix(".glb") for entry in entries})
        pack_path = PACKS / f"{atlas_id}.zip"
        with zipfile.ZipFile(pack_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
            for model_name in used:
                archive.write(decoded_files[model_name], arcname=model_name + ".godot.glb")
            archive.writestr("LICENSE", license_data)
            archive.writestr("NOTICE", notice)
            archive.writestr("ASCT-B_3D_Models_Mapping.csv", mapping)
        print(
            f"ATLAS {atlas_id}: {len(entries)} estructuras con malla; {len(used)} GLB; "
            f"{pack_path.stat().st_size} bytes; sistema/cobertura {systems_count}"
        )

    print(json.dumps({
        "source_models": len(models),
        "decoded_model_bytes": used_model_bytes,
        "mapping_rows": len(source_rows),
        "male_structures": len(catalogs["male"]),
        "female_structures": len(catalogs["female"]),
        "skipped": skipped,
        "atlas_packs": {
            "male": (PACKS / "hra_v12_male.zip").stat().st_size,
            "female": (PACKS / "hra_v12_female.zip").stat().st_size,
        },
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR construyendo atlas HRA v1.2 offline: {exc}", file=sys.stderr)
        raise
