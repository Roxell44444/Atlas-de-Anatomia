#!/usr/bin/env python3
"""Build a compact offline crosswalk to UBERON definitions and hierarchy."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UBERON_URL = "https://purl.obolibrary.org/obo/uberon.obo"
OUTPUT = ROOT / "data" / "anatomy_ontology_enrichment.json"
CACHE = ROOT / "build" / "uberon.obo"


def normalize(value: str) -> str:
    value = unicodedata.normalize("NFKD", value or "")
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = value.lower()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def fetch_ontology() -> str:
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(
        UBERON_URL,
        headers={"User-Agent": "Atlas-de-Anatomia/1.0 (offline anatomy reference builder)"},
    )
    with urllib.request.urlopen(request, timeout=300) as response:
        data = response.read()
    if len(data) < 100_000:
        raise RuntimeError(f"Descarga UBERON inesperadamente pequeña: {len(data)} bytes")
    CACHE.write_bytes(data)
    return data.decode("utf-8", errors="replace")


def quoted_value(line: str, prefix: str) -> str:
    match = re.match(r"^" + re.escape(prefix) + r':\s+"((?:\\.|[^"])*)"', line)
    if not match:
        return ""
    raw = match.group(1)
    try:
        return json.loads('"' + raw + '"')
    except json.JSONDecodeError:
        return raw.replace(r"\n", " ").replace(r'\"', '"')


def parse_obo(text: str) -> tuple[dict[str, dict], str, dict[str, str]]:
    terms: dict[str, dict] = {}
    current: dict | None = None
    version = ""

    def save() -> None:
        if not current:
            return
        term_id = current.get("id", "")
        if term_id.startswith("UBERON:") and not current.get("is_obsolete", False):
            terms[term_id] = current.copy()

    for line in text.splitlines():
        if line.startswith("data-version:"):
            version = line.split(":", 1)[1].strip()
        elif line == "[Term]":
            save()
            current = {"synonyms": [], "parents": [], "xrefs": [], "is_obsolete": False}
        elif line.startswith("["):
            save()
            current = None
        elif current is not None:
            if line.startswith("id: "):
                current["id"] = line[4:].strip()
            elif line.startswith("name: "):
                current["name"] = line[6:].strip()
            elif line.startswith("def: "):
                current["definition"] = quoted_value(line, "def")
            elif line.startswith("synonym: "):
                synonym = quoted_value(line, "synonym")
                if synonym:
                    current["synonyms"].append(synonym)
            elif line.startswith("xref: "):
                xref = line[6:].strip().split()[0].replace("_", ":")
                if xref.startswith(("FMA:", "UBERON:")):
                    current["xrefs"].append(xref)
            elif line.startswith("is_a: "):
                parent_id = line[6:].split("!", 1)[0].strip().split()[0]
                if parent_id.startswith("UBERON:"):
                    current["parents"].append({"id": parent_id, "relation": "is_a"})
            elif line.startswith("relationship: "):
                parts = line[len("relationship: "):].split()
                if len(parts) >= 2 and parts[1].startswith("UBERON:"):
                    current["parents"].append({"id": parts[1], "relation": parts[0]})
            elif line.startswith("is_obsolete: true"):
                current["is_obsolete"] = True
    save()

    xref_to_uberon: dict[str, str] = {}
    for term_id, term in terms.items():
        for xref in term.get("xrefs", []):
            xref_to_uberon.setdefault(xref, term_id)
    return terms, version, xref_to_uberon


def build_alias_index(terms: dict[str, dict]) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    primary: dict[str, list[str]] = {}
    synonyms: dict[str, list[str]] = {}

    def add(mapping: dict[str, list[str]], label: str, term_id: str) -> None:
        key = normalize(label)
        if key:
            mapping.setdefault(key, []).append(term_id)

    for term_id, term in terms.items():
        add(primary, term.get("name", ""), term_id)
        for synonym in term.get("synonyms", []):
            add(synonyms, synonym, term_id)
    return primary, synonyms


def resolve_term(labels: list[str], primary: dict[str, list[str]], synonyms: dict[str, list[str]]) -> str:
    for label in labels:
        key = normalize(label)
        if not key:
            continue
        candidates = sorted(set(primary.get(key, [])))
        if len(candidates) == 1:
            return candidates[0]
        if len(candidates) > 1:
            continue
    for label in labels:
        key = normalize(label)
        if not key:
            continue
        candidates = sorted(set(synonyms.get(key, [])))
        if len(candidates) == 1:
            return candidates[0]
    return ""


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def entries_for_source(path: Path) -> list[dict]:
    if not path.exists():
        return []
    data = read_json(path)
    return data if isinstance(data, list) else data.get("structures", [])


def enrich_entries(
    entries: list[dict],
    terms: dict[str, dict],
    primary,
    synonyms,
    xref_to_uberon: dict[str, str],
) -> dict[str, dict]:
    records: dict[str, dict] = {}
    for entry in entries:
        key = str(entry.get("key", entry.get("organ_id", ""))).strip()
        if not key:
            continue
        names = entry.get("names", {}) if isinstance(entry.get("names", {}), dict) else {}
        labels = [
            str(names.get("en", entry.get("name_en", entry.get("label", "")))),
            str(names.get("la", entry.get("ta2_latin", ""))),
        ]
        source_ontology_id = str(entry.get("ontology_id", "")).strip().replace("_", ":")
        source_representation = str(entry.get("representation_of", "")).strip()
        term_id = ""
        match_method = ""
        direct_id = source_ontology_id
        if not direct_id and source_representation:
            match = re.search(r"(UBERON[:_]\d+|FMA[:_]\d+)", source_representation, flags=re.IGNORECASE)
            if match:
                direct_id = match.group(1).replace("_", ":").upper()
        if direct_id.startswith("UBERON:") and direct_id in terms:
            term_id = direct_id
            match_method = "source_ontology_id"
        elif direct_id.startswith("FMA:") and direct_id in xref_to_uberon:
            term_id = xref_to_uberon[direct_id]
            match_method = "fma_xref_to_uberon"
        if not term_id:
            term_id = resolve_term(labels, primary, synonyms)
            if term_id:
                match_method = "exact_label_or_synonym"

        if not term_id:
            continue
        term = terms[term_id]
        parents = []
        for parent in term.get("parents", []):
            parent_term = terms.get(parent["id"], {})
            parents.append({
                "id": parent["id"],
                "name": parent_term.get("name", parent["id"]),
                "relation": parent["relation"],
            })
        records[key] = {
            "uberon_id": term_id,
            "label_en": term.get("name", ""),
            "definition_en": term.get("definition", ""),
            "parents": parents[:12],
            "source_ontology_id": source_ontology_id,
            "match_method": match_method,
        }
    return records


def main() -> None:
    obo_text = fetch_ontology()
    terms, version, xref_to_uberon = parse_obo(obo_text)
    if len(terms) < 10_000:
        raise RuntimeError(f"UBERON contiene un número inesperado de términos activos: {len(terms)}")
    primary, synonyms = build_alias_index(terms)

    sources = {
        "z_anatomy_male": ROOT / "data" / "external_atlas_catalog_male_zanatomy.json",
        "hubmap_hra_female": ROOT / "data" / "external_atlas_catalog_female_hra.json",
        "hra_v12_male": ROOT / "data" / "external_atlas_catalog_hra_v12_male.json",
        "hra_v12_female": ROOT / "data" / "external_atlas_catalog_hra_v12_female.json",
        "visible_human_female_bones": ROOT / "data" / "external_atlas_catalog_visible_human_female_bones.json",
        "visible_human_female_lower_limb_muscles": ROOT / "data" / "external_atlas_catalog_visible_human_female_lower_limb_muscles.json",
        "visible_human_male_bones": ROOT / "data" / "external_atlas_catalog_visible_human_male_bones.json",
        "hra_v15_female": ROOT / "data" / "external_atlas_catalog_hra_v15_female.json",
    }
    atlas_records: dict[str, dict] = {}
    audit: dict[str, dict] = {}
    for atlas_id, path in sources.items():
        entries = entries_for_source(path)
        matched = enrich_entries(entries, terms, primary, synonyms, xref_to_uberon)
        atlas_records[atlas_id] = matched
        audit[atlas_id] = {
            "catalog_entries": len(entries),
            "uberon_matches": len(matched),
            "without_match": len(entries) - len(matched),
        }

    local_entries = read_json(ROOT / "data" / "anatomy_catalog_es.json")
    for atlas_id, sex in (("base_male", "male"), ("base_female", "female")):
        selected = [
            item for item in local_entries
            if str(item.get("sex", "both")) in {"both", sex}
            and item.get("model_mapping_status") not in {
                "info_only_no_mesh", "anchor_only_no_independent_mesh"
            }
        ]
        matched = enrich_entries(selected, terms, primary, synonyms, xref_to_uberon)
        atlas_records[atlas_id] = matched
        audit[atlas_id] = {
            "catalog_entries": len(selected),
            "uberon_matches": len(matched),
            "without_match": len(selected) - len(matched),
        }

    # Separate ontology index for every local catalog entry, including entries
    # that do not yet have a mesh in the primary Open Anatomy body model.
    # This is a terminology cross-reference only, not a geometry assertion.
    for atlas_id, sex in (("local_male", "male"), ("local_female", "female")):
        selected = [
            item for item in local_entries
            if str(item.get("sex", "both")) in {"both", sex}
        ]
        matched = enrich_entries(selected, terms, primary, synonyms, xref_to_uberon)
        atlas_records[atlas_id] = matched
        audit[atlas_id] = {
            "catalog_entries": len(selected),
            "uberon_matches": len(matched),
            "without_match": len(selected) - len(matched),
            "scope": "all_local_catalog_entries_not_a_mesh_availability_assertion",
        }

    payload = {
        "schema_version": 1,
        "source": "Uberon multi-species anatomy ontology",
        "source_url": "https://obofoundry.org/ontology/uberon.html",
        "source_version": version,
        "license": "CC BY 3.0",
        "attribution": "Uberon multi-species anatomy ontology, OBO Foundry, CC BY 3.0. Atlas de Anatomía uses selected term labels, definitions and hierarchical relations as an offline cross-reference. This is a local enrichment, not an official Uberon release.",
        "note": "Definitions remain in their original English. Parent relations are ontology relations, not a complete list of anatomical attachments, vascular supply or innervation.",
        "atlas_records": atlas_records,
        "audit": audit,
    }
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(json.dumps({
        "uberon_terms_loaded": len(terms),
        "source_version": version,
        "output_bytes": OUTPUT.stat().st_size,
        "audit": audit,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR creando el índice UBERON offline: {exc}", file=sys.stderr)
        raise
