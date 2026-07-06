from __future__ import annotations

import json
from pathlib import Path

from company_hunt.models import CatalogRecord


def create_empty_catalog() -> CatalogRecord:
    return {
        "companies": [],
        "scraped_pages": [],
        "jobs": [],
        "target_profiles": [],
        "embeddings": [],
    }


def load_catalog(catalog_path: Path) -> CatalogRecord:
    if not catalog_path.exists():
        return create_empty_catalog()

    with catalog_path.open("r", encoding="utf-8") as file_handle:
        raw_catalog = json.load(file_handle)

    return {
        "companies": list(raw_catalog.get("companies", [])),
        "scraped_pages": list(raw_catalog.get("scraped_pages", [])),
        "jobs": list(raw_catalog.get("jobs", [])),
        "target_profiles": list(raw_catalog.get("target_profiles", [])),
        "embeddings": list(raw_catalog.get("embeddings", [])),
    }


def save_catalog(catalog_path: Path, catalog: CatalogRecord) -> None:
    catalog_path.parent.mkdir(parents=True, exist_ok=True)
    with catalog_path.open("w", encoding="utf-8") as file_handle:
        json.dump(catalog, file_handle, indent=2, sort_keys=True)
        file_handle.write("\n")
